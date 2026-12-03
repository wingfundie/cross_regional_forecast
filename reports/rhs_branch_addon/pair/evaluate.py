"""Evaluate forecasts for the Basslink Raise 60 dispatch branch on a frozen chronology."""

import hashlib
import json
from collections import deque

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

from extract_dispatch import ABLE, CACHE, DIAGNOSTICS, OUT, ROOT, UNABLE

TRAIN_END = pd.Timestamp("2025-09-30 23:55")
CALIBRATION_START = pd.Timestamp("2025-12-01 00:00")
CALIBRATION_END = pd.Timestamp("2025-12-31 23:55")
EVALUATION_START = pd.Timestamp("2026-03-01 00:00")
FIRST = "2024-09-01 00:05"
LAST = "2026-08-31 23:55"
HORIZONS = (8, 10, 14, 21, 28, 42, 56)
MATURATION_DAYS = 1
THRESHOLD = -5_000.0
RHS_SHIFT = 10_000.0
IC = ROOT / "data/line_outage_risk_v1/ic_T-V-MNSP1.parquet"


def native_branch(rhs: pd.DataFrame):
    able = rhs[ABLE].gt(THRESHOLD)
    unable = rhs[UNABLE].gt(THRESHOLD)
    valid = rhs[[ABLE, UNABLE]].notna().all(axis=1) & able.ne(unable)
    return able.astype(float).where(valid)


def stats(outcome, pred, threshold=0.5):
    actual = outcome.astype(bool)
    expected = pred >= threshold
    tp = int((actual & expected).sum())
    tn = int((~actual & ~expected).sum())
    fp = int((~actual & expected).sum())
    fn = int((actual & ~expected).sum())
    return dict(
        n=len(outcome), able_count=tp + fn, tp=tp, tn=tn, fp=fp, fn=fn,
        accuracy=(tp + tn) / len(outcome), recall=tp / (tp + fn) if tp + fn else float("nan"),
        precision=tp / (tp + fp) if tp + fp else float("nan"),
        false_activation_rate=fp / (fp + tn) if fp + tn else float("nan"), brier=np.mean((outcome - pred) ** 2),
        average_precision=average_precision_score(actual, pred) if actual.nunique() == 2 else float("nan"),
        roc_auc=roc_auc_score(actual, pred) if actual.nunique() == 2 else float("nan"),
    )


def timeline():
    files = sorted(CACHE.glob("dispatch_*.parquet"))
    assert len(files) == 24
    raw = pd.concat([pd.read_parquet(path) for path in files]).sort_values("time")
    intervals = pd.date_range(FIRST, LAST, freq="5min")
    rhs = raw.pivot(index="time", columns="CONSTRAINTID", values="RHS").reindex(intervals)
    rhs.index.name = "time"
    rhs["branch"] = native_branch(rhs)
    return raw, rhs


def score_flows(rhs):
    cols = ["METEREDMWFLOW", "MWFLOW", "time"]
    flow = pd.read_parquet(IC, columns=cols).set_index("time", verify_integrity=True).reindex(rhs.index)
    previous_target = flow.MWFLOW.shift()
    y = rhs.branch
    known = y.notna() & flow.METEREDMWFLOW.notna() & previous_target.notna()
    no_go = flow.METEREDMWFLOW.abs().gt(50) & previous_target.abs().gt(50)
    metrics = stats(y[known], no_go[known].astype(float))
    return metrics, pd.DataFrame({"flow": flow.METEREDMWFLOW, "previous_target": previous_target, "no_go": ~no_go})


def at(source, keys, index):
    return pd.Series(source.reindex(keys).to_numpy(), index=index)


def make_features(y, horizon):
    issue = y.index - pd.Timedelta(days=horizon)
    available = issue - pd.Timedelta(days=MATURATION_DAYS)
    slot = y.index.hour * 12 + y.index.minute // 5
    weeks = [
        at(y, available - pd.Timedelta(days=(lag + (6 - horizon) % 7)), y.index)
        for lag in (0, 7, 14, 21)
    ]
    analogues = pd.concat(weeks, axis=1)
    time_of_day = 2 * np.pi * slot / 288
    trailing = y.rolling("28D", min_periods=288 * 14).mean()
    return pd.DataFrame({
        "origin_persistence": at(y, available, y.index),
        "same_week_slot": analogues.iloc[:, 0],
        "recent_same_slot_rate": analogues.mean(axis=1).where(analogues.notna().all(axis=1)),
        "recent_28d_rate": at(trailing, available, y.index),
        "daily_sine": np.sin(time_of_day),
        "daily_cosine": np.cos(time_of_day),
        "weekend": (y.index.weekday >= 5).astype(int),
    }, index=y.index)


def threshold_for_coverage(actual, predicted, level):
    score = np.where(actual.eq(1), predicted, 1 - predicted)
    return min(0.5, float(np.quantile(score, 1 - level, method="lower")))


def scenario_sets(probability, threshold):
    able = probability.ge(threshold)
    unable = probability.le(1 - threshold)
    return able, unable


def transition_times(branch):
    prev = branch.shift()
    consecutive = branch.index.to_series().diff().eq(pd.Timedelta(minutes=5))
    return branch.loc[branch.notna() & prev.notna() & branch.ne(prev) & consecutive]


def score_transitions(actual, predicted, minutes):
    wanted = transition_times(actual)
    offered = transition_times(predicted)
    tolerance = pd.Timedelta(minutes=minutes)
    offsets = []
    for state in (0, 1):
        opportunities = deque(offered.index[offered.eq(state)])
        for event in wanted.index[wanted.eq(state)]:
            while opportunities and opportunities[0] < event - tolerance:
                opportunities.popleft()
            if opportunities and opportunities[0] <= event + tolerance:
                offsets.append((opportunities.popleft() - event).total_seconds() / 60)
    return dict(
        tolerance_minutes=minutes, actual_transitions=len(wanted), predicted_transitions=len(offered),
        matched_transitions=len(offsets), transition_recall=len(offsets) / len(wanted),
        transition_precision=len(offsets) / len(offered) if len(offered) else float("nan"),
        median_signed_timing_error_minutes=float(np.median(offsets)) if offsets else float("nan"),
    )


def eval_lead(rhs, horizon):
    y = rhs.branch
    X = make_features(y, horizon)
    eligible = X.notna().all(axis=1) & y.notna()
    training = eligible & (y.index <= TRAIN_END)
    calibration = eligible & (y.index >= CALIBRATION_START) & (y.index <= CALIBRATION_END)
    test = eligible & (y.index >= EVALUATION_START)
    assert y.index[calibration][0] - pd.Timedelta(days=horizon + MATURATION_DAYS) > TRAIN_END
    assert y.index[test][0] - pd.Timedelta(days=horizon + MATURATION_DAYS) > CALIBRATION_END
    slot = pd.Series(y.index.hour, index=y.index)
    weekday = pd.Series(y.index.weekday >= 5, index=y.index)
    seasonal_fit = y[training].groupby([slot, weekday]).mean()
    seasonal = pd.Series(seasonal_fit.reindex(pd.MultiIndex.from_arrays([slot, weekday])).to_numpy(), index=y.index)
    predictors = ["recent_same_slot_rate", "recent_28d_rate", "daily_sine", "daily_cosine", "weekend"]
    model = LogisticRegression(max_iter=500).fit(X.loc[training, predictors], y[training])
    forecast = pd.Series(model.predict_proba(X.fillna(0)[predictors])[:, 1], index=y.index)
    probabilities = {
        "always_able": pd.Series(1.0, index=y.index),
        "always_unable": pd.Series(0.0, index=y.index),
        "training_prevalence": pd.Series(y[training].mean(), index=y.index),
        "seasonal_hour_weekend": seasonal,
        "origin_persistence": X.origin_persistence,
        "same_slot_weekly_persistence": X.same_week_slot,
        "trailing_28day_prevalence": X.recent_28d_rate,
        "calendar_and_history_logistic": forecast,
    }
    actual = y[test]
    branch_score = []
    timing = []
    for name, pred in probabilities.items():
        branch_score.append(dict(horizon_days=horizon, model=name, **stats(actual, pred[test])))
        for tolerance in (0, 15):
            timing.append(dict(horizon_days=horizon, model=name, **score_transitions(actual, pred[test].ge(0.5), tolerance)))
    example = rhs.loc[test, [UNABLE, ABLE]].copy()
    actual_low = example.min(axis=1)
    actual_high = example.max(axis=1)
    train_payload = rhs.loc[training, [UNABLE, ABLE]].copy()
    raw_bounds = {
        int(state): group.quantile([0.025, 0.5, 0.975])
        for state, group in train_payload.groupby(y[training])
    }
    seasonal_rhs = rhs.loc[training, [UNABLE, ABLE]].groupby(slot[training]).median().reindex(slot[test]).set_axis(actual.index)
    scenarios = []
    for name, pred in {"seasonal": seasonal, "logistic": forecast}.items():
        cutoffs = {"point": 0.5, "both": 0.0}
        cutoffs.update({f"calibrated_{int(level * 100)}": threshold_for_coverage(y[calibration], pred[calibration], level)
                        for level in (0.8, 0.9)})
        for label, cutoff in cutoffs.items():
            p = pred[test]
            able, unable = scenario_sets(p, cutoff)
            if label == "point":
                able, unable = p.ge(0.5), p.lt(0.5)
            covered = able & actual.eq(1) | unable & actual.eq(0)
            abstain = able & unable
            chosen_ability = (able & ~unable).astype(int)
            within = {}
            for branch, bounds in raw_bounds.items():
                within[branch] = example.ge(bounds.loc[0.025]).all(axis=1) & example.le(bounds.loc[0.975]).all(axis=1)
            joint_rhs = able & actual.eq(1) & within[1] | unable & actual.eq(0) & within[0]
            means = pd.DataFrame(
                np.where(chosen_ability.to_numpy()[:, None], raw_bounds[1].loc[0.5], raw_bounds[0].loc[0.5]),
                index=actual.index, columns=[UNABLE, ABLE],
            )
            complete = ~abstain
            expect = np.where(abstain, 2, 1)
            payload_widths = {}
            for equation in [UNABLE, ABLE]:
                min_rhs = np.minimum(raw_bounds[0].loc[0.025, equation], raw_bounds[1].loc[0.025, equation])
                max_rhs = np.maximum(raw_bounds[0].loc[0.975, equation], raw_bounds[1].loc[0.975, equation])
                singleton0 = raw_bounds[0].loc[0.975, equation] - raw_bounds[0].loc[0.025, equation]
                singleton1 = raw_bounds[1].loc[0.975, equation] - raw_bounds[1].loc[0.025, equation]
                payload_widths[equation] = float(np.mean(np.where(abstain, max_rhs - min_rhs,
                                                                  np.where(able, singleton1, singleton0))))
            scenarios.append(dict(
                horizon_days=horizon, model=name, policy=label, probability_threshold=cutoff,
                calibration_n=int(calibration.sum()), n=len(actual), covered_count=int(covered.sum()),
                branch_coverage=float(covered.mean()), joint_both_rhs_coverage=float(joint_rhs.mean()),
                single_branch_count=int(complete.sum()), abstention_rate=float(abstain.mean()),
                singleton_branch_accuracy=float(covered[complete].mean()) if complete.any() else float("nan"),
                able_only_false_activation=int((able & ~unable & actual.eq(0)).sum()),
                unable_only_false_activation=int((unable & ~able & actual.eq(1)).sum()),
                average_scenarios=float(expect.mean()), average_switch_component_width_mw=float(abstain.mean() * RHS_SHIFT),
                mean_on_rhs_envelope_width_mw=payload_widths[ABLE], mean_off_rhs_envelope_width_mw=payload_widths[UNABLE],
                seasonal_rhs_point_mae_mw=float((seasonal_rhs - example).abs().to_numpy().mean()),
                branch_conditional_point_mae_mw=float((means[complete] - example[complete]).abs().to_numpy().mean())
                    if complete.any() else float("nan"),
                native_pair_mean_rhs_gap_mw=float((actual_high - actual_low).mean()),
            ))
    coverage = dict(
        horizon_days=horizon, train_n=int(training.sum()), cal_n=int(calibration.sum()), eval_n=int(test.sum()),
        earliest_issue=(y.index[test][0] - pd.Timedelta(days=horizon)).isoformat(),
        latest_issue=(y.index[test][-1] - pd.Timedelta(days=horizon)).isoformat(),
        last_eligible_publication_safety_days=MATURATION_DAYS,
    )
    monthly = []
    for month, rows in actual.groupby(actual.index.strftime("%Y-%m")):
        for name in ("seasonal_hour_weekend", "origin_persistence", "calendar_and_history_logistic"):
            monthly.append(dict(horizon_days=horizon, month=month, model=name, **stats(rows, probabilities[name].loc[rows.index])))
    return branch_score, timing, scenarios, coverage, monthly


def main():
    raw, rhs = timeline()
    flow_score, flow = score_flows(rhs)
    transitions = transition_times(rhs.branch)
    evidence = rhs.join(flow).loc[transitions.index].reset_index()
    evidence["time"] = evidence.time.dt.tz_localize("Etc/GMT-10")
    evidence.to_csv(CACHE / "historical_transitions.csv", index=False, lineterminator="\n")
    month = rhs.index.strftime("%Y-%m")
    by_month = rhs.assign(transition=rhs.index.isin(transitions.index)).groupby(month).agg(
        intervals=("branch", "size"), usable=("branch", "count"), able=("branch", "sum"), transitions=("transition", "sum")
    )
    by_month.rename_axis("month").to_csv(OUT / "cohort_months.csv", lineterminator="\n")
    counts = raw.groupby(["CONSTRAINTID", "GENCONID_EFFECTIVEDATE", "GENCONID_VERSIONNO"]).size()
    counts.rename("native_rows").to_csv(OUT / "version_coverage.csv", lineterminator="\n")
    paired_diagnostics = rhs.dropna(subset=[UNABLE, ABLE, *DIAGNOSTICS])
    diagnostics_off, diagnostics_on = (paired_diagnostics[key] - 20_000 for key in DIAGNOSTICS)
    diagnostics_residual = (paired_diagnostics[ABLE] - paired_diagnostics[UNABLE]
                            - (diagnostics_on - diagnostics_off)).abs()
    diag_eligible = paired_diagnostics.branch.notna()
    diagnostics_match = diagnostics_on.gt(THRESHOLD).eq(paired_diagnostics.branch.astype(bool)) & (
        diagnostics_off.gt(THRESHOLD).ne(paired_diagnostics.branch.astype(bool))
    )
    with IC.open("rb") as stream:
        ic_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    summary = dict(
        interval_count=len(rhs), usable=int(rhs.branch.count()), both_live=int((rhs[[UNABLE, ABLE]].gt(THRESHOLD).sum(axis=1) == 2).sum()),
        both_swamped=int((rhs[[UNABLE, ABLE]].lt(THRESHOLD).sum(axis=1) == 2).sum()),
        native_missing_one_or_both=int(rhs[[UNABLE, ABLE]].isna().any(axis=1).sum()),
        eligible_first=rhs.branch.first_valid_index().isoformat(), eligible_last=rhs.branch.last_valid_index().isoformat(),
        five_minute_transitions=len(transitions), able=float(rhs.branch.mean()),
        diagnostics_paired_rows=len(paired_diagnostics),
        diagnostics_paired_first=paired_diagnostics.index.min().isoformat(),
        diagnostics_paired_last=paired_diagnostics.index.max().isoformat(),
        diagnostics_delta_within_0_00005_mw=int(diagnostics_residual.le(0.00005).sum()),
        diagnostics_delta_max_absolute_difference_mw=float(diagnostics_residual.max()),
        diagnostics_binary_match=int(diagnostics_match[diag_eligible].sum()),
        diagnostics_binary_eligible=int(diag_eligible.sum()),
        able_minus_unable_rhs_min_mw=float((rhs[ABLE] - rhs[UNABLE]).min()),
        able_minus_unable_rhs_max_mw=float((rhs[ABLE] - rhs[UNABLE]).max()),
        smallest_published_live_rhs_mw=float(rhs[[ABLE, UNABLE]].where(rhs[[ABLE, UNABLE]].gt(THRESHOLD)).min().min()),
        largest_published_swamped_rhs_mw=float(rhs[[ABLE, UNABLE]].where(rhs[[ABLE, UNABLE]].lt(THRESHOLD)).max().max()),
        previous_and_current_no_go_proxy=flow_score, ic_source=IC.relative_to(ROOT).as_posix(),
        ic_sha256=ic_sha, fit_end=TRAIN_END.isoformat(), calibration_start=CALIBRATION_START.isoformat(),
        calibration_end=CALIBRATION_END.isoformat(),
        evaluation_start=EVALUATION_START.isoformat(),
    )
    results = [eval_lead(rhs, h) for h in HORIZONS]
    for column, name in enumerate(("branch_scores", "transition_scores", "scenario_scores", "retained_counts", "monthly_scores")):
        combined = [result[column] for result in results]
        records = combined if column == 3 else [row for items in combined for row in items]
        pd.DataFrame(records).to_csv(OUT / f"{name}.csv", index=False, lineterminator="\n")
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
