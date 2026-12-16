"""Score shared complete half-hours and allocate interaction effects over all six orders."""

import numpy as np
import pandas as pd
from q3_dispatch import GRID, ORDER, FACTORS, MARKET_DAY, CACHE, OUT


def hh(x):
    return x.groupby(GRID.ceil("30min")).mean()


def write(name, rows):
    pd.DataFrame(rows).to_csv(OUT / (name + ".csv"), index=False, float_format="%.10g")


def evaluate(tag):
    physical = pd.read_parquet(CACHE / f"{tag}_physical.parquet")
    results = pd.read_parquet(CACHE / f"{tag}_dispatch.parquet")
    assert results.index.equals(GRID) and physical.index.equals(GRID)
    actual = physical[["nsw", "qld", "flow", "vni", "n_target", "q_target"]].rename(
        columns={"n_target": "nsw_output", "q_target": "qld_output"}
    )
    actual["spread"] = actual.nsw - actual.qld
    labels = list(results.columns.levels[0])
    fields = ["flow", "nsw", "qld", "spread", "nsw_output", "qld_output"]
    ok = results.xs("slack", level=1, axis=1) <= 1e-5
    assert ok.observed_inputs.all()
    control = (results["observed_inputs"][fields[:3]] - actual[fields[:3]]).abs()
    valid = (control <= [35, 10, 10]).all(axis=1)
    complete = hh(ok) == 1
    day = pd.DatetimeIndex(MARKET_DAY[::6])
    y = hh(actual)
    y["date"] = day
    y["pass_all_six"] = hh(valid) == 1
    y["common"] = complete[ORDER].all(axis=1)
    y["common_all"] = complete.all(axis=1)
    y["crossed_bounds"] = hh((physical.tl > physical.tu) | (physical.ql > physical.qu)) > 0
    by_case = {}
    coverage = []
    for case in labels:
        raw = results[case].copy()
        raw["spread"] = raw.nsw - raw.qld
        pred = hh(raw)
        pred.loc[~complete[case], fields + ["nsw_battery", "qld_battery", "variable_bid_cost"]] = np.nan
        by_case[case] = pred
        coverage.append(
            dict(
                model=tag,
                case=case,
                attempts=len(raw),
                infeasible=(~ok[case]).sum(),
                imbalance_mwh=raw.slack.sum() / 12,
                max_gap_mw=raw.slack.max(),
                complete_hh=complete[case].sum(),
                nsw_below_minus900=(raw.nsw < -900).sum(),
                nsw_above1000=(raw.nsw > 1000).sum(),
                historical_gate_5min=valid.sum(),
                historical_gate_hh=y.pass_all_six.sum(),
                crossed_5min=((physical.tl > physical.tu) | (physical.ql > physical.qu)).sum(),
            )
        )
    summary, alloc, pairs = [], [], []
    base_inds = {
        "main": y.common,
        "screened": y.common & y.pass_all_six,
        "all_scenarios": y.common_all,
        "screened_all": y.common_all & y.pass_all_six,
        "unconditional_control": y.common | ~y.common,
    }
    periods = {
        "Q3": np.ones(len(y), bool),
        "Jul": day.month == 7,
        "Aug": day.month == 8,
        "Sep": day.month == 9,
        "16-21": ((y.index.hour * 60 + y.index.minute) > 960)
        & ((y.index.hour * 60 + y.index.minute) <= 1260),
    }
    for sample, condition in base_inds.items():
        chosen = (
            ORDER + ["observed_inputs"]
            if sample in ("main", "screened")
            else (["observed_inputs"] if sample == "unconditional_control" else labels)
        )
        for period, pmask in periods.items():
            mask = condition & pmask
            truths = y.loc[mask, fields]
            frames = {case: by_case[case].loc[mask] for case in chosen}
            scores = {}
            for case, z in frames.items():
                assert z[fields].notna().all().all()
                err = z[fields] - truths
                ae = err.abs()
                scores[case] = ae
                row = dict(
                    model=tag,
                    sample=sample,
                    period=period,
                    case=case,
                    n=len(err),
                    bound_share=z.bound.mean(),
                    nsw_simulated=z.nsw.mean(),
                    qld_simulated=z.qld.mean(),
                    nsw_actual=truths.nsw.mean(),
                    qld_actual=truths.qld.mean(),
                )
                for f in fields:
                    row.update(
                        {
                            f + "_mae": ae[f].mean(),
                            f + "_bias": err[f].mean(),
                            f + "_medae": ae[f].median(),
                            f + "_p95": ae[f].quantile(0.95),
                        }
                    )
                for f in ("nsw", "qld"):
                    hits = (truths[f] > 300) & (z[f] > 300)
                    row.update(
                        {
                            f + "_actual_gt300": (truths[f] > 300).sum(),
                            f + "_hits": hits.sum(),
                            f + "_false_gt300": ((truths[f] <= 300) & (z[f] > 300)).sum(),
                            f + "_top1pct_error_share": ae[f].nlargest(int(np.ceil(len(z) * 0.01))).sum()
                            / ae[f].sum(),
                        }
                    )
                summary.append(row)
            if len(chosen) == 1:
                continue
            for factor, bit in zip(FACTORS, [1, 2, 4]):
                delta = np.zeros((len(truths), len(fields)))
                for n in range(8):
                    if n & bit:
                        continue
                    a, b = ORDER[n], ORDER[n | bit]
                    weight = 1 / 3 if n in (0, 7 - bit) else 1 / 6
                    delta += weight * (scores[b] - scores[a]).to_numpy()
                rec = dict(model=tag, sample=sample, period=period, factor=factor, n=len(truths))
                for i, f in enumerate(fields):
                    rec[f + "_mae_delta"] = delta[:, i].mean()
                if period == "Q3":
                    sums = (
                        pd.DataFrame(delta, index=day[mask], columns=fields)
                        .assign(count=1)
                        .groupby(level=0)
                        .sum()
                        .reindex(day.unique(), fill_value=0)
                    )
                    rng = np.random.default_rng(20260701)
                    ix = (rng.integers(0, 92, (2000, 14, 1)) + np.arange(7)) % 92
                    boot = sums.to_numpy()[ix.reshape(2000, -1)[:, :92]].sum(axis=1)
                    for i, f in enumerate(fields):
                        rec[f + "_lo"], rec[f + "_hi"] = np.quantile(
                            boot[:, i] / boot[:, -1], [0.025, 0.975]
                        )
                alloc.append(rec)
            for a, b in [
                ("P", "ALL"),
                ("P", "Q"),
                ("P", "T"),
                ("P", "V"),
                ("TV", "ALL"),
                ("QV", "ALL"),
                ("QT", "ALL"),
            ] + [("ALL", c) for c in chosen if c not in ORDER]:
                change = frames[b] - frames[a]
                record = dict(model=tag, sample=sample, period=period, before=a, after=b, n=len(truths))
                for f in fields + ["vni", "nsw_battery", "qld_battery"]:
                    record[f + "_mean_abs_change"] = change[f].abs().mean()
                    record[f + "_mean_change"] = change[f].mean()
                    record[f + "_share_changed"] = change[f].abs().gt(0.01).mean()
                    if f in fields:
                        record[f + "_mae_delta"] = (scores[b][f] - scores[a][f]).mean()
                pairs.append(record)
    wide = pd.concat({"actual": y, **by_case}, axis=1)
    wide.columns = [".".join(c) for c in wide.columns]
    wide.index.name = "interval_end_nem"
    wide.to_parquet(CACHE / f"{tag}_half_hours.parquet")
    cols = [
        c
        for c in wide
        if c.split(".")[1]
        in fields
        + [
            "date",
            "common",
            "common_all",
            "pass_all_six",
            "crossed_bounds",
            "slack",
            "vni",
            "nsw_battery",
            "qld_battery",
        ]
    ]
    write("half_hours" if tag == "flex" else "fixed_half_hours", wide[cols].reset_index())
    return summary, alloc, pairs, coverage


if __name__ == "__main__":
    gathered = [evaluate(tag) for tag in ["flex", "fixed"]]
    for name, sections in zip(["metrics", "attribution", "changes", "coverage"], zip(*gathered)):
        frame = pd.DataFrame([row for group in sections for row in group])
        write(name, frame)
        if name == "attribution":
            print(
                frame.query("period=='Q3' and sample in ['main','screened']")[
                    [
                        "model",
                        "sample",
                        "factor",
                        "n",
                        "flow_mae_delta",
                        "nsw_mae_delta",
                        "qld_mae_delta",
                        "nsw_output_mae_delta",
                        "flow_lo",
                        "flow_hi",
                    ]
                ]
                .round(2)
                .to_string(index=False)
            )
