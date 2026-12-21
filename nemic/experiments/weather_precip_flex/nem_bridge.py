"""Phase 4. Conditional ERA5 demand response and archival NEM vintage comparisons.

Run with python -m nemic.experiments.weather_precip_flex.nem_bridge.
All clock windows are (start, end] in fixed AEST. Never splice forecast runs.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from .config import AEST, HOME, OUT
from .events import DATE, LABELS, MODELS, RESULTS, digest

TIME = "valid_time_aest"
ISSUE = "report_created_aest"
DAY = ["region", DATE]
KEY = DAY + ["window"]
WINDOWS = {"afternoon": (12, 16), "evening": (17, 20)}
WEATHER = [
    "site",
    "model",
    "lead_days",
    "tmax_c",
    "elev_p85",
    "elev_hot30",
    "warm_season",
    "delta_d0_c",
    "d0_attribution",
    "d0_delta_precip_peak_mm",
    "delta_era5_c",
    "era5_delta_precip_peak_mm",
    "era5_attribution",
    "bust_era5_3c",
]
ACTUAL = "nem_actual_demand_30min"
ERA = "era5_hourly_2021_2026"
EVENT = "daily_event_panel_2024_2026"
PD = "nem_predispatch_demand"
ST = "nem_stpasa_demand"
SEED = 42026
DRAWS = 1000


def inputs(meta):
    ingest = json.loads((HOME / "ingest_manifest.json").read_text())
    phase1 = json.loads((RESULTS / "phase1_events_and_trends.json").read_text())
    meta["inputs"] = {}

    def load(name):
        path = OUT / (name + ".parquet")
        ref = phase1["panels"][name] if name == EVENT else ingest["outputs"][path.name]
        sha = digest(path)
        if sha != ref["sha256"]:
            raise ValueError(f"Changed upstream input {name}")
        x = pd.read_parquet(path)
        x[DATE] = pd.to_datetime(x[DATE])
        info = meta["inputs"][path.name] = dict(
            sha256=sha, rows=len(x), first=str(x[DATE].min().date()), last=str(x[DATE].max().date())
        )
        if name == EVENT:
            return x.loc[x.model.isin(MODELS[:2]) & x.scoreable, DAY + WEATHER].copy()
        local = x.valid_time_utc.dt.tz_convert(AEST)
        if not (
            local.eq(x[TIME])
            & local.dt.floor("30min").eq(local)
            & local.dt.tz_localize(None).dt.normalize().eq(x[DATE])
        ).all():
            raise ValueError("Off-grid or inconsistent AEST labels")
        x["end_min"] = local.dt.hour * 60 + local.dt.minute
        keys = ["site" if name == ERA else "region", TIME]
        if name in (PD, ST):
            keys.append(ISSUE)
            created = x[ISSUE]
            if not created.eq(x.report_created_utc.dt.tz_convert(AEST)).all():
                raise ValueError("Inconsistent creation stamps")
            info.update(
                runs=x.source_member.nunique(),
                issue_days=created.dt.date.nunique(),
                first_issue=str(created.min()),
                last_issue=str(created.max()),
                receipt_rows=int(x.historical_receipt_utc.notna().sum()),
                issue_days_by_month=created.dt.normalize()
                .drop_duplicates()
                .dt.strftime("%Y-%m")
                .value_counts()
                .sort_index()
                .to_dict(),
            )
        if x.duplicated(keys).any():
            raise ValueError(f"Duplicate delivery keys in {name}")
        return x

    return load


def actuals(a):
    for col in ("TOTALDEMAND", "RRP"):
        a.loc[a["n5_" + col] != 6, col] = np.nan
    return a


def hourly(a, weather):
    return hourly_through(a, weather, "2026-12-31")


def hourly_through(a, weather, last):
    # Equal duration 30-minute means, including the previous 23:30 at midnight.
    a = a.assign(end=a[TIME].dt.ceil("h"))
    g = a.groupby(["region", "end"]).TOTALDEMAND.agg(["count", "mean"])
    y = g.loc[g["count"].eq(2), "mean"].rename("mw")
    fields = ["temperature_2m", "dew_point_2m", "shortwave_radiation"]
    w = weather.set_index(["region", TIME, "role"])[fields].unstack("role")
    w.columns = ["_".join(c) for c in w.columns]
    w.index.names = y.index.names
    x = w.join(y, how="inner").dropna().reset_index()
    t = x.end.dt.tz_localize(None)
    x[DATE] = t.dt.normalize()
    x["hour"] = t.dt.hour
    x["year"] = t.dt.year
    x["trend"] = (t - pd.Timestamp("2026-01-01")) / pd.Timedelta(days=365.25)
    x["dew"] = (x.dew_point_2m_coastal + x.dew_point_2m_inland) / 2
    x["sw"] = (x.shortwave_radiation_coastal + x.shortwave_radiation_inland) / 2
    x["lag_7d"] = y.reindex(
        pd.MultiIndex.from_arrays([x.region, x.end - pd.Timedelta(days=7)])
    ).to_numpy()
    x["seasonal"] = (
        x.mw.where(t.dt.year < 2026)
        .groupby([x.region, x.hour, t.dt.month, t.dt.dayofweek >= 5])
        .transform("median")
    )
    x["block"] = "other"
    for label, (lo, hi) in WINDOWS.items():
        x.loc[x.hour.between(lo + 1, hi), "block"] = label
    return x.loc[x[DATE].between("2023-09-01", last)]


def thermal(t, dew):
    return np.column_stack(
        [np.maximum(t - k, 0) for k in (22, 26, 30, 34)]
        + [np.maximum(18 - t, 0), dew * np.maximum(t - 24, 0) / 20]
    )


def calendar(x):
    angle = 2 * np.pi * x.trend.to_numpy()
    h = np.eye(24)[x.hour]
    weekday = np.eye(7)[x[DATE].dt.dayofweek]
    season = np.column_stack([f(k * angle) for k in (1, 2) for f in (np.sin, np.cos)])
    # Hour-specific intercepts, weekends and annual harmonics.
    sw = x.sw.to_numpy() / 100
    return np.column_stack(
        [
            sw,
            sw * x.trend,
            x.trend,
            weekday,
            season,
            h,
            h * weekday[:, 5:].sum(1)[:, None],
            h * season[:, :1],
            h * season[:, 1:2],
        ]
    )


def design(x, fixed, weight):
    t = x.temperature_2m_coastal.to_numpy() * (1 - weight) + x.temperature_2m_inland.to_numpy() * weight
    z = thermal(t, x.dew.to_numpy())
    return t, np.column_stack([z, fixed])


def fit(X, y, train):
    # Physical feature scaling shrinks sparse high-temperature slope increments.
    return Ridge(alpha=60, solver="cholesky").fit(X[train], y[train])


def metrics(y, forecast):
    err = y - forecast
    return dict(n_test=len(y), mae_mw=np.abs(err).mean(), r2=1 - err @ err / np.sum((y - y.mean()) ** 2))


def benchmarks(b, pred):
    result = {}
    for col in ("lag_7d", "seasonal"):
        ok = b[col].notna().to_numpy()
        actual = b.mw.to_numpy()[ok]
        baseline = np.abs(actual - b[col].to_numpy()[ok]).mean()
        result[col + "_n"] = int(ok.sum())
        result[col + "_mae_mw"] = baseline
        result[col + "_skill"] = 1 - np.abs(actual - pred[ok]).mean() / baseline
    return result


def response(block, t, beta, train):
    # Evaluate at a training-only humidity reference and 1 January 2026 capacity.
    hot = train & (t >= 26)
    dew = float(block.dew[hot].median()) if hot.any() else float(block.dew[train].median())

    def load(temp):
        return float((thermal(np.array([temp]), dew) @ beta[:6])[0])

    solar = -beta[6] / 100
    reference_sw = block.sw[train & block[DATE].dt.month.isin([10, 11, 12, 1, 2, 3])].to_numpy()
    info = dict(
        reference_dew_c=dew,
        train_above34=int((train & (t > 34)).sum()),
        train_max_c=t[train].max(),
        cloud_300_mw=300 * solar,
        cloud_300_daylight_limited_mw=solar * np.minimum(300, reference_sw).mean(),
        solar_trend_mw_per_100wm2_year=beta[7],
    )
    for temp in (28, 32, 36):
        info[f"mw_per_c_{temp}"] = load(temp + 0.5) - load(temp - 0.5)
    return info, load, solar


def sensitivities(panel, meta):
    rows, matrix = [], []
    meta["weight_selection"] = []
    for region, data in panel.groupby("region"):
        for label, x in data.groupby("block"):
            # Keep non-window fits hour-specific to recover the diurnal curve.
            groups = x.groupby("hour") if label == "other" else [(label, x)]
            for name, b in groups:
                fixed, y = calendar(b), b.mw.to_numpy()
                pre, val, test = [
                    (b.year.to_numpy() < 2025),
                    (b.year.to_numpy() == 2025),
                    (b.year.to_numpy() == 2026),
                ]
                train = pre | val
                losses = []
                grid = np.linspace(0, 1, 21)
                for w in grid:
                    _, X = design(b, fixed, w)
                    pred = fit(X, y, pre).predict(X[val])
                    losses.append(float(np.abs(pred - y[val]).mean()))
                best = int(np.argmin(losses))
                scope = label if label != "other" else f"HE{name:02}"
                meta["weight_selection"].append(
                    dict(
                        region=region,
                        window=scope,
                        validation_mae_grid_mw=losses,
                        inland_weight=grid[best],
                    )
                )
                for style, weight in [("coastal", 0.0), ("equal", 0.5), ("optimized", grid[best])]:
                    t, X = design(b, fixed, weight)
                    model = fit(X, y, train)
                    pred = model.predict(X[test])
                    base = dict(
                        region=region,
                        composite=style,
                        inland_weight=weight,
                        coastal_weight=1 - weight,
                        validation_mae_mw=losses[round(20 * weight)],
                    )
                    for span, mask in [(scope, np.ones(len(b), dtype=bool))] + (
                        []
                        if label == "other"
                        else [(f"HE{h:02}", b.hour.to_numpy() == h) for h in sorted(b.hour.unique())]
                    ):
                        use = test & mask
                        info, load, solar = response(b, t, model.coef_, train & mask)
                        rows.append(
                            dict(
                                **base,
                                window=span,
                                n_train=int((train & mask).sum()),
                                first_test=str(b.end[use].min()),
                                last_test=str(b.end[use].max()),
                                **metrics(y[use], pred[mask[test]]),
                                **benchmarks(b[use], pred[mask[test]]),
                                **info,
                            )
                        )
                        if style != "optimized" or span not in WINDOWS:
                            continue
                        for start in (28, 32, 36):
                            for delta in (-3, -5, -8, -10):
                                for case in ("dry", "storm"):
                                    shock = -250 if case == "storm" and span == "afternoon" else 0
                                    cooling = load(start + delta) - load(start)
                                    matrix.append(
                                        dict(
                                            region=region,
                                            window=span,
                                            scenario=case,
                                            start_c=start,
                                            delta_c=delta,
                                            end_c=start + delta,
                                            dew_c=info["reference_dew_c"],
                                            shortwave_delta_w_m2=shock,
                                            thermal_mw=cooling,
                                            cloud_mw=-solar * shock,
                                            net_mw=cooling - solar * shock,
                                            above_training_max=start > info["train_max_c"],
                                        )
                                    )
    return pd.DataFrame(rows), pd.DataFrame(matrix)


def window(x, limits):
    lo, hi = limits
    return x.loc[x.end_min.between(60 * lo + 1, 60 * hi)].copy()


def peaks(a, limits):
    expected = 2 * (limits[1] - limits[0])
    g = window(a, limits).groupby(DAY)[["TOTALDEMAND", "RRP"]]
    p = g.max().where(g.count() == expected)
    return p.rename(columns={"TOTALDEMAND": "actual_mw", "RRP": "peak_rrp"})


def daily(a):
    full = peaks(a, (12, 20)).rename(columns={"actual_mw": "peak_mw"})
    ev = peaks(a, WINDOWS["evening"]).actual_mw.rename("evening_mw")
    x = full.join(ev).reset_index().sort_values(DAY)
    x["month"] = x[DATE].dt.month
    x["weekend"] = x[DATE].dt.dayofweek >= 5
    x["year"] = x[DATE].dt.year
    for col in ("peak_mw", "evening_mw"):
        # Freeze at prior December, including for all of the 2026 holdout.
        x["excess_" + col] = np.nan
        for yr in (2024, 2025, 2026):
            keys = ["region", "month", "weekend"]
            baseline = x[x.year < yr].groupby(keys)[col].median()
            idx = x.year.eq(yr)
            reference = baseline.reindex(pd.MultiIndex.from_frame(x.loc[idx, keys])).to_numpy()
            x.loc[idx, "excess_" + col] = x.loc[idx, col].to_numpy() - reference
    return x


def representative(events, hottest=False):
    # Forecast-only ranking avoids selecting on revision, realised rain or load.
    distance = (events.tmax_c - events.groupby(DAY).tmax_c.transform("median")).abs().round(5)
    return (
        events.assign(rank_key=-events.tmax_c if hottest else distance)
        .sort_values(["rank_key", "lead_days", "model", "site"])
        .drop_duplicates(DAY)
        .drop(columns="rank_key")
    )


def bootstrap_stats(x, rng):
    # Resample whole Monday-Sunday clusters independently within warm seasons.
    names = ["peak_mw", "evening_mw", "excess_peak_mw", "excess_evening_mw", "peak_rrp"]
    a = x[names].to_numpy(dtype=float)
    weights = np.ones((DRAWS + 1, len(x)), dtype=int)
    blocks = 0
    for _, g in x.groupby("season"):
        codes, weeks = pd.factorize(g[DATE].dt.to_period("W-SUN"))
        n = len(weeks)
        blocks += n
        weights[1:, x.index.get_indexer(g.index)] = rng.multinomial(n, np.full(n, 1 / n), DRAWS)[
            :, codes
        ]
    result = dict(
        n_days=len(x),
        n_weeks=blocks,
        n_price=int(x.peak_rrp.count()),
        n_baseline=int(x.excess_peak_mw.count()),
    )

    def summarize(name, values, q=None):
        ok = np.isfinite(values)
        w, v = weights[:, ok], values[ok]
        if not len(v):
            return
        size = w.sum(1)
        if q is None:
            s = (w @ v) / np.maximum(1, size)
        else:
            order = np.argsort(v)
            cum = np.cumsum(w[:, order], axis=1)
            pos = q * (np.maximum(size, 1) - 1)
            left = (cum <= np.floor(pos)[:, None]).sum(1).clip(max=len(v) - 1)
            right = (cum <= np.ceil(pos)[:, None]).sum(1).clip(max=len(v) - 1)
            s = v[order[left]] + (pos % 1) * (v[order[right]] - v[order[left]])
        result[name] = s[0]
        draws = s[1:][size[1:] > 0]
        if len(draws) >= 900 and x.loc[ok, DATE].dt.to_period("W-SUN").nunique() >= 2:
            result[name + "_lo95"], result[name + "_hi95"] = np.quantile(draws, [0.025, 0.975])

    for i, col in enumerate(names):
        summarize("median_" + col, a[:, i], 0.5)
        if col != "peak_rrp":
            summarize("mean_" + col, a[:, i])
    summarize("p90_peak_rrp", a[:, 4], 0.9)
    for cap in (150, 300):
        summarize(f"rate_ge_{cap}", np.where(np.isfinite(a[:, 4]), a[:, 4] >= cap, np.nan))
    return result


def matched_difference(bust, verified, rng):
    """Difference to same warm-season verified mean, weighting by bust dates."""
    result = {}
    for col in ["peak_mw", "evening_mw", "excess_peak_mw", "peak_rrp", "rate_ge_150", "rate_ge_300"]:
        numerator = np.zeros(DRAWS + 1)
        denominator = np.zeros(DRAWS + 1)
        for season, b in bust.groupby("season"):
            v = verified[verified.season.eq(season)]
            b, v = b.dropna(subset=[col]), v.dropna(subset=[col])
            if b.empty or v.empty:
                continue
            x = pd.concat([b, v])
            codes, weeks = pd.factorize(x[DATE].dt.to_period("W-SUN"))
            n = len(weeks)
            w = np.vstack([np.ones(n), rng.multinomial(n, np.full(n, 1 / n), DRAWS)])[:, codes]
            wb, wv = w[:, : len(b)], w[:, len(b) :]
            count = wv.sum(1)
            avg = (wv @ v[col].to_numpy()) / np.maximum(count, 1)
            numerator += np.where(count > 0, wb @ b[col].to_numpy() - wb.sum(1) * avg, 0)
            denominator += np.where(count > 0, wb.sum(1), 0)
        if denominator[0]:
            delta = numerator[denominator > 0] / denominator[denominator > 0]
            key = "matched_diff_mean_" + col
            result[key], result["matched_n_" + col] = delta[0], int(denominator[0])
            if len(delta) >= 901 and denominator[0] > 1:
                result[key + "_lo95"], result[key + "_hi95"] = np.quantile(delta[1:], [0.025, 0.975])
    return result


def washouts(events, a):
    rng, rows = np.random.default_rng(SEED), []
    actual = daily(a)
    warm = events[events.warm_season]
    for flag, eligible in [
        ("either", warm.elev_p85 | warm.elev_hot30),
        ("elev_p85", warm.elev_p85),
        ("elev_hot30", warm.elev_hot30),
        ("either_hottest", warm.elev_p85 | warm.elev_hot30),
    ]:
        x = representative(warm[eligible], flag == "either_hottest").merge(
            actual, on=DAY, validate="1:1"
        )
        x = x.dropna(subset=["peak_mw", "evening_mw"]).copy()
        x["season"] = x.year + (x.month >= 10)
        for cap in (150, 300):
            x[f"rate_ge_{cap}"] = (x.peak_rrp >= cap).astype(float).where(x.peak_rrp.notna())
        for region, g in x.groupby("region"):
            verified = g[g.delta_era5_c > -1.5]
            bust = g[g.bust_era5_3c.fillna(False)]
            for outcome, z in [
                ("Hot Forecast Verified", verified),
                ("Precip-Timing Bust", bust[bust.era5_attribution.isin(LABELS[:2])]),
                ("Dry/Cloud Cool Bust", bust[bust.era5_attribution.eq(LABELS[2])]),
                ("Shifted/new peak precip only", bust[bust.era5_attribution.eq(LABELS[0])]),
            ]:
                if z.empty:
                    rows.append(dict(region=region, elevation=flag, outcome=outcome, n_days=0))
                    continue
                contrast = {} if z is verified else matched_difference(z, verified, rng)
                rows.append(
                    dict(
                        region=region,
                        elevation=flag,
                        outcome=outcome,
                        **bootstrap_stats(z, rng),
                        **contrast,
                    )
                )
    return pd.DataFrame(rows)


def snapshots(f, limits, fields):
    """Only complete single-run paths for the same six/eight half-hours."""
    x = window(f, limits)
    expected = int(2 * (limits[1] - limits[0]))
    keys = DAY + [ISSUE]
    g = x.groupby(keys)
    ok = g[fields].count().eq(expected).all(axis=1)
    keep = ["source_member", "source_archive"]
    keep += ["run_time_aest"] if "run_time_aest" in x else ["PREDISPATCHSEQNO", "RUNNO"]
    p = g[fields].max().join(g[keep].first())
    if (g.source_member.nunique() > 1).any():
        raise ValueError("Mixed reports in snapshot")
    p["min_lead_h"] = g.hours_from_creation.min()
    p["max_lead_h"] = g.hours_from_creation.max()
    return p.loc[ok].reset_index()


def choose(p, valid, prefix, earliest=False):
    x = p.loc[valid].sort_values(ISSUE).drop_duplicates(DAY, keep="first" if earliest else "last")
    if x.groupby(DATE)[ISSUE].nunique().gt(1).any():
        raise ValueError("Inconsistent regional vintages")
    return x.set_index(DAY).add_prefix(prefix + "_")


def predispatch(f, a):
    frames = []
    for label, limits in {**WINDOWS, "afternoon_strict_13_16": (13, 16)}.items():
        p = snapshots(f, limits, ["TOTALDEMAND"]).rename(columns={"TOTALDEMAND": "mw"})
        # Full afternoon begins at 12:30. Prior-day publication is just after
        # 12:30, so retain a separately labelled near-24h proxy, never backfill.
        if label == "afternoon":
            early = choose(
                p, p.min_lead_h.between(23.75, 24) & (p.max_lead_h <= 36), "early", earliest=True
            )
            late = choose(p, p.min_lead_h.between(1, 4), "late")
        else:
            early = choose(p, (p.min_lead_h >= 24) & (p.max_lead_h <= 36), "early")
            late = choose(p, (p.min_lead_h >= 1) & (p.max_lead_h <= 4), "late")
        z = early.join(late, how="outer").join(peaks(a, limits)).reset_index()
        z["window"] = label
        z["strict_all_intervals"] = (
            (z.early_min_lead_h >= 24)
            & (z.early_max_lead_h <= 36)
            & (z.late_min_lead_h >= 1)
            & (z.late_max_lead_h <= 4)
        )
        z["revision_mw"] = z.late_mw - z.early_mw
        z["actual_minus_early_mw"] = z.actual_mw - z.early_mw
        z["actual_minus_late_mw"] = z.actual_mw - z.late_mw
        frames.append(z)
    return pd.concat(frames, ignore_index=True)


def stpasa(f, a, meta):
    frames = []
    fields = ["DEMAND10", "DEMAND50", "DEMAND90"]
    if not ((f.DEMAND10 >= f.DEMAND50) & (f.DEMAND50 >= f.DEMAND90)).all():
        raise ValueError("Unexpected native ST PASA ordering")
    meta["stpasa_same_day_intervals"] = int(f.run_time_aest.dt.date.eq(f[TIME].dt.date).sum())
    for label, limits in WINDOWS.items():
        p = snapshots(f, limits, fields)
        lag = (p[DATE] - p.run_time_aest.dt.tz_localize(None).dt.normalize()).dt.days
        z = pd.concat(
            [choose(p, lag.eq(i) & (p.min_lead_h > 0), f"d{i}") for i in (0, 1, 2, 3, 5)], axis=1
        )
        z = z.dropna(subset=[f"d{i}_DEMAND50" for i in (0, 1, 2, 3)], how="all")
        z = z.join(peaks(a, limits)).reset_index()
        z["window"] = label
        for i in (0, 1, 2, 3, 5):
            prefix = f"d{i}_"
            mid = z[prefix + "DEMAND50"]
            lo, hi = z[prefix + "DEMAND90"], z[prefix + "DEMAND10"]
            known = z.actual_mw.notna() & mid.notna()
            z[prefix + "above10"] = (z.actual_mw > hi).astype("boolean").where(known)
            z[prefix + "below90"] = (z.actual_mw < lo).astype("boolean").where(known)
            z[prefix + "actual_band_position"] = (z.actual_mw - lo) / (hi - lo).replace(0, np.nan)
            z[prefix + "actual_minus_50_mw"] = z.actual_mw - mid
            if i > 0:
                z[f"d0_minus_d{i}_mw"] = z.d0_DEMAND50 - mid
            if i > 1:
                z[f"d1_minus_d{i}_mw"] = z.d1_DEMAND50 - mid
                z[f"d1_in_d{i}_band"] = (z.d1_DEMAND50 - lo) / (hi - lo).replace(0, np.nan)
        frames.append(z)
    return pd.concat(frames, ignore_index=True)


def join_weather(table, primary):
    """Keep the general and event-specific matches side by side, never stack days."""
    for prefix, data in [
        ("", primary),
        ("pd_event_", primary[primary.d0_attribution.isin(LABELS[:2])]),
        ("st_event_", primary[primary.era5_attribution.isin(LABELS[:2])]),
    ]:
        picked = representative(data).rename(columns={k: prefix + k for k in WEATHER})
        table = table.merge(picked, on=DAY, how="left", validate="m:1")
    return table


def event_view(table, prefix):
    return table.drop(columns=WEATHER).rename(columns={prefix + k: k for k in WEATHER})


def describe_pd(table):
    rows = []
    for (region, label), g in table.groupby(["region", "window"]):
        r = event_view(g, "pd_event_")
        b = event_view(g, "st_event_")
        for subset, cohort in [
            ("all", g),
            ("precip", r[r.d0_attribution.notna()]),
            ("shifted_new", r[r.d0_attribution.eq(LABELS[0])]),
            ("precip_elevated", r[r.elev_p85 | r.elev_hot30]),
            ("era5_precip_bust", b[b.era5_attribution.notna()]),
        ]:
            x = cohort.dropna(subset=["revision_mw", "delta_d0_c"])
            d, y = x.delta_d0_c, x.revision_mw
            ok = len(x) >= 3 and d.nunique() > 1 and y.nunique() > 1
            rows.append(
                dict(
                    region=region,
                    window=label,
                    subset=subset,
                    n=len(x),
                    n_actual=int(x.actual_mw.count()),
                    mean_revision_mw=y.mean(),
                    median_revision_mw=y.median(),
                    mean_delta_d0_c=d.mean(),
                    share_revised_down=(y < 0).mean(),
                    mean_actual_minus_early_mw=x.actual_minus_early_mw.mean(),
                    mean_actual_minus_late_mw=x.actual_minus_late_mw.mean(),
                    corr=d.corr(y) if ok else None,
                    slope_mw_per_c=d.cov(y) / d.var() if ok else None,
                )
            )
    return pd.DataFrame(rows)


def describe_st(table):
    rows = []
    for (region, label), g in table.groupby(["region", "window"]):
        for subset, z in [
            ("all", g),
            ("era5_precip_bust", g[g.st_event_site.notna()]),
            ("d0_precip", g[g.pd_event_site.notna()]),
        ]:
            for i in (1, 2, 3):
                x = z.dropna(subset=[f"d{i}_DEMAND50"])
                change = x.d1_DEMAND50 - x[f"d{i}_DEMAND50"]
                rows.append(
                    dict(
                        region=region,
                        window=label,
                        subset=subset,
                        lead_days=i,
                        n=len(x),
                        n_d0=int(x.d0_DEMAND50.count()),
                        n_actual=int(x.actual_mw.count()),
                        n_d1=int(change.count()),
                        d1_minus_early_mw=change.mean(),
                        actual_minus_early_mw=x[f"d{i}_actual_minus_50_mw"].mean(),
                        above10=x[f"d{i}_above10"].sum(min_count=1),
                        below90=x[f"d{i}_below90"].sum(min_count=1),
                    )
                )
    return pd.DataFrame(rows)


def cases(pd_table, st_table, events):
    pd_fields = [
        "early_mw",
        "late_mw",
        "revision_mw",
        "actual_minus_early_mw",
        "strict_all_intervals",
        "early_report_created_aest",
        "late_report_created_aest",
    ]
    st_fields = [f"d{i}_DEMAND{p}" for i in (5, 3, 2, 1, 0) for p in (10, 50, 90)] + [
        "d1_minus_d5_mw",
        "d1_minus_d3_mw",
        "d1_minus_d2_mw",
        "d3_actual_band_position",
        "d3_above10",
        "d3_below90",
        "d1_above10",
        "d1_below90",
    ]
    cols = KEY + WEATHER + ["actual_mw", "peak_rrp"]
    x = pd_table.merge(st_table[KEY + st_fields], on=KEY, how="left", validate="1:1")
    rows = []
    for label, prefix, measure in [
        ("PD precip revision", "pd_event_", "revision_mw"),
        ("ST PASA precip bust", "st_event_", "d1_minus_d3_mw"),
    ]:
        z = event_view(x, prefix)[cols + pd_fields + st_fields]
        z = z[z.site.notna() & z[measure].notna()].copy()
        z["selection"] = label
        z["magnitude_mw"] = z[measure].abs()
        rows.append(z.sort_values("magnitude_mw", ascending=False).groupby(["region", "window"]).head(3))
    amber = events[
        (events.site == "Amberley")
        & (events.model == "gfs_seamless")
        & (events.lead_days == 5)
        & events[DATE].eq("2026-10-22")
    ]
    example = (
        x.loc[x.window.isin(WINDOWS), cols + pd_fields + st_fields]
        .drop(columns=WEATHER)
        .merge(amber, on=DAY, validate="m:1")
    )
    example["selection"] = "Amberley GFS D5 only, QLD1 peak actual unavailable"
    rows.append(example)
    return pd.concat(rows, ignore_index=True)


METHODS = {
    "scope": "Retrospective conditional research. ERA5 weather is realised. D0 previous-runs fields are not a single issued forecast. No causal, trading or live forecast inference.",
    "intervals": "Fixed UTC+10 interval ends (12,16], (17,20], (12,20]. Complete 6x5-minute means only, two adjacent halves per hourly mean. HE00 is the hour ending at midnight. Daily peaks are maxima of complete half-hour means. Price is independent of demand peak time.",
    "model": "Separate regional ridge (alpha 60) by focal window and by remaining hour. Hinge knots 22/26/30/34, heating below 18, dew x positive(T-24)/20, shortwave/100 and its trend interaction, trend, weekday, weekend by hour, hour FE, two annual harmonics with first by hour. Weekday is a holiday proxy only. Equal dew and radiation means isolate temperature weights.",
    "selection": "Inland weight grid 0 to 1 step .05 minimizing 2025 MAE after training Sep 2023-Dec 2024. Refit through Dec 2025. Test Jan-Dec 2026 as observed, no imputation. Matched skill = 1 minus MAE ratio against previous week or pre-2026 month/hour/weekend median. HE rows within focal windows use pooled coefficients. Optimized need not win holdout.",
    "shocks": "Marginal slopes and exact finite temperature changes at fixed median training dew for T>=26 (all if none), fixed calendar, Jan 1 2026 solar coefficient. Negative net MW means lower operational load. Dry holds solar fixed. Storm loses 250 W/m2 afternoon only. Unbounded 300 shock is algebraic. Daylight-limited version caps loss at observed Oct-Mar training irradiance. Solar association includes cloud/weather effects, not metered PV. Sparse >34C support limits inference.",
    "events": "ECMWF IFS025 and GFS seamless D2/D3. One row per region-day, forecast nearest median Tmax across eligible sites/models/leads, ties shorter lead then model/site. Hottest alternative retained as either_hottest. AEMO unprefixed fields use all days. pd_event_ and st_event_ select after filtering to any D0 precip rerating or ERA5 precip bust respectively, again nearest eligible median. Event-conditioned descriptions do not measure ex-ante predictability. Washout filters Oct-Mar, by elevation, before ranking. Verified delta ERA5 > -1.5, precip includes both Phase 1 precip categories at <= -3, strict shifted/new peak shown separately, dry uses cloud_or_dry_wind_shift. Remaining outcomes excluded.",
    "comparison": "Raw group statistics plus bust minus verified mean within region and Oct-Mar season-year weighted by eligible bust days. Prior-calendar-years-only median by region, month and weekend for excess. Missing references and prices excluded metric by metric. Rates are shares of days with any half-hour mean >= threshold, not market price cap events. 1000 percentile pairs draws of Monday-Sunday blocks within season, shared weeks for matched contrasts. Sparse groups and degenerate intervals are descriptive.",
    "pilot": "Predispatch and ST PASA are partial local 2026 pilot archives, not three-year histories. Historical receipt unknown. Issue is report creation. Each snapshot uses one complete source report. Weather leads and AEMO horizons differ. Forecast and actual peaks can occur at different times.",
    "pd": "Latest report with every interval 24-36h early or 1-4h late for evening and strict (13,16]. Full (12,16] is proxy only, earliest available 23.75-24h to first end, late latest 1-4h to first end. Exact min/max lead shown. OLS slopes with intercept require >=3 variable pairs. Positive slope means downward weather revision associates with downward demand revision.",
    "st": "Latest complete report by AEST calendar run day D3/D2/D1 vs D0. No same-day deliveries here. D1 comparisons are separate. Native DEMAND10 is upper, DEMAND90 lower. Position 0=lower, 1=upper on separate window maxima. These are scenario envelopes, not calibrated peak quantiles. Blank comparisons are unavailable.",
    "gaps": "Observed 2026 peak-window actuals end Sep 1 for QLD1 and Nov 22 for NSW1/VIC1 with a September gap. All peak RRP ends Sep 1. No QLD1 peak actual on Oct 22. Amberley highlighted GFS event is D5, outside main cohort. Cases rank absolute revisions, not causal weather effects.",
}


def records(x):
    return json.loads(x.to_json(orient="records", double_precision=10))


def validate(model, flex, pd_table, st_table):
    hours = model[model.window.str.startswith("HE")]
    if not hours.groupby(["region", "composite"]).window.nunique().eq(24).all():
        raise ValueError("Incomplete hourly curve")
    if not np.allclose(flex.net_mw, flex.thermal_mw + flex.cloud_mw):
        raise ValueError("Inconsistent scenario components")
    for table in (pd_table, st_table):
        if table.duplicated(KEY).any():
            raise ValueError("Multiple audit observations for the same region, date and window")
        if table.pd_event_delta_d0_c.gt(-3).any() or table.st_event_delta_era5_c.gt(-3).any():
            raise ValueError("Incorrect event match")
    pairs = pd_table.dropna(subset=["revision_mw"])
    if not pairs.strict_all_intervals.eq(pairs.window.ne("afternoon")).all():
        raise ValueError("Unexpected Predispatch lead coverage")
    for i in (0, 1, 2, 3, 5):
        expected = st_table.actual_mw.notna() & st_table[f"d{i}_DEMAND50"].notna()
        for field in ("above10", "below90"):
            if not st_table[f"d{i}_{field}"].notna().eq(expected).all():
                raise ValueError("Unobserved envelope comparisons must remain unknown")


def main():
    meta = dict(methods=METHODS, seed=SEED, draws=DRAWS, code_sha256=digest(Path(__file__)))
    load = inputs(meta)
    a, events = actuals(load(ACTUAL)), load(EVENT)
    primary = events[events.lead_days.isin([2, 3])]
    with threadpool_limits(limits=1):
        model, flex = sensitivities(hourly(a, load(ERA)), meta)
        comparison = washouts(primary, a)
        pd_table = join_weather(predispatch(load(PD), a), primary)
        st_table = join_weather(stpasa(load(ST), a, meta), primary)
        validate(model, flex, pd_table, st_table)
        case_table = cases(pd_table, st_table, events)
        meta["predispatch"] = records(describe_pd(pd_table))
        meta["stpasa"] = records(describe_st(st_table))
    meta["sensitivity"] = records(model[model.window.isin(WINDOWS)])
    meta["washouts"] = records(comparison[comparison.elevation.eq("either")])
    meta["outputs"] = {}
    RESULTS.mkdir(exist_ok=True)
    for name, table in [
        ("demand_sensitivity", model),
        ("mw_flex_matrix", flex),
        ("realised_washout_comparison", comparison),
        ("predispatch_audit", pd_table),
        ("stpasa_audit", st_table),
        ("aemo_case_studies", case_table),
    ]:
        path = RESULTS / f"phase4_{name}.csv"
        if (
            table.empty
            or np.isinf(table.select_dtypes("number").to_numpy(dtype=float, na_value=np.nan)).any()
        ):
            raise ValueError(f"Invalid table {name}")
        table.to_csv(path, index=False, float_format="%.10g")
        meta["outputs"][path.name] = dict(rows=len(table), sha256=digest(path))
    (RESULTS / "phase4_nem_bridge.json").write_text(
        json.dumps(meta, allow_nan=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(meta["outputs"], indent=2))


if __name__ == "__main__":
    main()
