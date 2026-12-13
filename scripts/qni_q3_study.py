"""Direct AEMO Q3 research. Run qni_public_inputs.py first."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from qni_public_inputs import CACHE, IC, LINKS

OUT = Path("diagnostics/congestion/analysis/QNI_limits")
GATE = OUT / "atlas_parity"
GATE.mkdir(parents=True, exist_ok=True)
KEY = ["time", "link"]
CLOCK = pd.Timedelta("4h5min")
SLOTS = ["day_type", "slot"]
LIMITS = ["export", "import_magnitude"]
START = pd.Timestamp("2026-06-01 04:00")
END = pd.Timestamp("2026-10-01 04:00")


def save(d, name):
    d.to_csv(OUT / (name + ".csv"), index=False, float_format="%.17g")


def read(tag):
    return pd.concat(
        [pd.read_parquet(p) for p in sorted(CACHE.glob(tag + "_*.parquet"))], ignore_index=True
    )


def physical(table):
    d = read(table).rename(
        columns=dict(
            SETTLEMENTDATE="time", INTERCONNECTORID="link", LASTCHANGED="changed", MWFLOW="flow"
        )
    )
    for c in ["time", "changed"]:
        d[c] = pd.to_datetime(d[c], format="%Y/%m/%d %H:%M:%S")
    for c in ["flow", "INTERVENTION", "RUNNO", "IMPORTLIMIT", "EXPORTLIMIT"]:
        d[c] = pd.to_numeric(d[c])
    assert (d.time.dt.floor("5min") == d.time).all()
    order = KEY + ["INTERVENTION", "RUNNO", "changed"]
    assert not d.drop_duplicates().duplicated(order).any()
    return d.sort_values(order).drop_duplicates(KEY, keep="last")


def parity(d):
    a = physical("daily")
    grid = pd.MultiIndex.from_product(
        [pd.date_range(START, END, freq="5min", inclusive="right"), LINKS[:2]], names=KEY
    )
    pairs = [t.set_index(KEY).reindex(grid) for t in (a, d)]
    summary, examples = [], []
    for link in LINKS[:2]:
        day, month = [p.xs(link, level="link") for p in pairs]
        for side in ["EXPORT", "IMPORT"]:
            col = side + "LIMIT"
            diff = (day[col] - month[col]).abs()
            mismatch = ~diff.le(1e-6)
            summary.append(
                dict(
                    link=link,
                    direction=side.lower(),
                    expected=len(diff),
                    paired=diff.count(),
                    matches=(~mismatch).sum(),
                    share=(~mismatch).mean(),
                    within_1MW=diff.le(1).mean(),
                    max_abs_mw=diff.max(),
                    setter_share=day[side + "GENCONID"].eq(month[side + "GENCONID"]).mean(),
                )
            )
            examples.append(
                pd.DataFrame(
                    dict(link=link, direction=side, time=day.index, daily=day[col], monthly=month[col])
                )[mismatch].head(20)
            )
    s = pd.DataFrame(summary)
    save(s, "atlas_parity/public_parity")
    save(pd.concat(examples), "atlas_parity/public_mismatches")
    print(s.to_string(index=False), flush=True)
    passed = bool(s.share.ge(0.95).all() and s.expected.eq(s.paired).all())
    (GATE / "status.json").write_text(
        json.dumps(dict(IFC="UNTESTED", public_AEMO_passed=passed, tolerance_MW=1e-6), indent=2)
    )
    if not passed:
        raise ValueError("Incomplete public comparison or failed 95% threshold")


def panel(d):
    d = d.assign(
        export=d.EXPORTLIMIT,
        export_magnitude=d.EXPORTLIMIT.abs(),
        import_signed=-d.IMPORTLIMIT,
        import_magnitude=d.IMPORTLIMIT.abs(),
        forced=d.IMPORTLIMIT.gt(0),
        end=d.time.dt.ceil("30min"),
    )
    measures = ["flow", "export", "export_magnitude", "import_signed", "import_magnitude"]
    g = d.groupby(["link", "end"])
    x = g[measures].mean().where(g[measures].count().eq(6))
    x["n"] = g.time.nunique()
    x["changed"] = g.changed.max().where(g.changed.count().eq(6))
    x["forced"] = g.forced.sum()
    x = x.reset_index()
    x["day"] = (x.end - CLOCK).dt.normalize()
    x["month"] = x.day.dt.strftime("%Y-%m")
    x["day_type"] = np.where(x.day.dt.dayofweek.lt(5), "weekday", "weekend")
    x["slot"] = x.end.dt.strftime("%H:%M")
    x["evening"] = x.slot.gt("16:00") & x.slot.le("21:00")
    x = x[x.day.between("2022-03-01", "2026-09-30")]
    coverage = (
        x.groupby(["link", "month"])
        .agg(
            halfhours=("end", "size"),
            six=("n", lambda s: s.eq(6).sum()),
            nonnull=("flow", "count"),
            forced_import_5min=("forced", "sum"),
            valid_limits=("import_signed", "count"),
            negative_exports=("export", lambda s: s.lt(0).sum()),
        )
        .reset_index()
    )
    save(coverage, "coverage")
    assert len(x) == 3 * 48 * len(pd.date_range("2022-03-01", "2026-09-30"))
    assert x.n.eq(6).all() and x[measures].notna().all().all()
    return x


def history(d, x):
    h = x[x.link.isin(LINKS[:2]) & x.day.ge("2024-01-01")]
    keys = ["link", "month"] + SLOTS
    melted = h.melt(
        keys + ["evening"], LIMITS + ["import_signed", "export_magnitude"], var_name="direction"
    )
    groups = melted.groupby(keys + ["evening", "direction"]).value
    p = groups.quantile([0.1, 0.5, 0.9]).unstack().rename(columns={0.1: "p10", 0.5: "p50", 0.9: "p90"})
    p = p.assign(n=groups.size()).reset_index()
    save(p, "profiles")
    p["year"] = p.month.str[:4]
    p["mon"] = p.month.str[5:]
    w = p[p.mon.isin(["07", "08", "09"])].pivot(
        index=["link", "direction", "mon", "evening"] + SLOTS, columns="year", values="p50"
    )
    yoy = []
    for a, b in [("2024", "2025"), ("2025", "2026"), ("2024", "2026")]:
        diff = (w[a] - w[b]).abs().groupby(level=[0, 1, 2, 3]).agg(["size", "median"]).reset_index()
        yoy.append(diff.assign(years=a + " to " + b))
    save(pd.concat(yoy), "yoy")
    m = melted.groupby(["link", "direction", "month"]).value.quantile(0.9).rename("p90").reset_index()
    by = m.groupby(["link", "direction"]).p90
    m["prior"] = by.shift()
    m["change"] = m.p90 - m.prior
    m["next"] = by.shift(-1)
    m["second"] = by.shift(-2)
    m["sustained"] = (
        (m.change.abs() > 50)
        & ((m.next - m.prior) * np.sign(m.change) > 50)
        & ((m.second - m.prior) * np.sign(m.change) > 50)
    )
    save(m, "monthly_p90")
    setters = []
    f = d[(d.time >= "2025-01-01 04:05") & (d.time <= END) & d.link.isin(LINKS[:2])].copy()
    f["month"] = (f.time - CLOCK).dt.strftime("%Y-%m")
    for side in ("EXPORT", "IMPORT"):
        q = f.rename(columns={side + "GENCONID": "setter"})
        q["setter"] = q.setter.replace("", "unreported")
        counts = q.groupby(["link", "month", "setter"]).size().rename("n").reset_index()
        first = q.groupby(["link", "setter"]).time.min().rename("first_seen")
        counts = counts.join(first, on=["link", "setter"])
        counts["share"] = counts.n / counts.groupby(["link", "month"]).n.transform("sum")
        counts["rank"] = counts.groupby(["link", "month"]).n.rank(method="min", ascending=False)
        setters.append(counts.assign(direction=side.lower()))
    save(pd.concat(setters), "setters")
    spells = []
    for link, g in h.groupby("link"):
        for side in ["import_magnitude", "import_signed"]:
            threshold = 0.6 * g.groupby("month")[side].transform("quantile", q=0.9)
            low = g[side].lt(threshold)
            for _, spell in g[low].groupby((~low).cumsum()[low]):
                if len(spell) < 12:
                    continue
                spells.append(
                    dict(
                        spell=len(spells) + 1,
                        link=link,
                        direction=side,
                        start=spell.end.min() - pd.Timedelta("30min"),
                        end=spell.end.max(),
                        hours=len(spell) / 2,
                        minimum=spell[side].min(),
                        threshold_start=threshold.loc[spell.index[0]],
                        threshold_end=threshold.loc[spell.index[-1]],
                    )
                )
    s = pd.DataFrame(spells)
    save(s, "contractions")
    print(s.groupby(["link", "direction"]).hours.agg(["size", "max"]))
    return s


def origin_ratings(origin):
    d = pd.read_parquet(CACHE / f"INTERCONNECTORCONSTRAINT_{origin:%Y%m}.parquet")
    for c in ["EFFECTIVEDATE", "LASTCHANGED", "AUTHORISEDDATE"]:
        d[c] = pd.to_datetime(d[c], format="%Y/%m/%d %H:%M:%S")
    d["VERSIONNO"] = pd.to_numeric(d.VERSIONNO)
    d = d[(d.EFFECTIVEDATE <= origin) & (d.LASTCHANGED < origin) & (d.AUTHORISEDDATE < origin)]
    return (
        d.sort_values(["EFFECTIVEDATE", "VERSIONNO"])
        .drop_duplicates("INTERCONNECTORID", keep="last")
        .set_index("INTERCONNECTORID")
        .loc[LINKS[:2], ["EFFECTIVEDATE", "VERSIONNO", "LASTCHANGED", "EXPORTLIMIT", "IMPORTLIMIT"]]
        .assign(origin=origin)
    )


def methods(train, test, target, origin, cap):
    lookup = pd.MultiIndex.from_frame(test[SLOTS])

    def profile(frame, stat="median"):
        return frame.groupby(SLOTS)[target].agg(stat).reindex(lookup).to_numpy()

    def recent(days):
        return train[train.end.ge(origin - pd.Timedelta(days=days))]

    y = origin.year
    past = train[
        (train.day.dt.year.isin([y - 1, y - 2])) & (train.day.dt.month == test.day.iloc[0].month)
    ]
    windows = []
    for years in [1, 2]:
        stop = origin - pd.DateOffset(years=years)
        windows.append(train[train.end.ge(stop - pd.Timedelta(days=90)) & train.end.lt(stop)])
    baseline = profile(pd.concat(windows))
    latest = profile(recent(90))
    seasonal = profile(past)
    change = latest + seasonal - baseline
    pred = dict(latest_90d_mean=profile(recent(90), "mean"), persistence=train[target].iloc[-1])
    if target == "flow":
        pred.update(
            latest_28d_mean=profile(recent(28), "mean"),
            two_years_mean=profile(past, "mean"),
            seasonal_diff=change,
        )
    else:
        ratio = np.divide(seasonal, baseline, out=np.full_like(baseline, np.nan), where=baseline != 0)
        pred.update(
            two_years_p50=seasonal,
            latest_28d_p50=profile(recent(28)),
            latest_120d_p50=profile(recent(120)),
            seasonal_diff=np.minimum(cap, change),
            seasonal_ratio=np.minimum(cap, latest * ratio),
            rated=cap,
        )
    return pd.DataFrame(pred, index=test.index)


def score(x):
    scores, audit, ratings, profiles = [], [], [], []
    for year in range(2024, 2027):
        origin = pd.Timestamp(year, 6, 30, 4)
        rating = origin_ratings(origin)
        ratings.append(rating.reset_index())
        for link, frame in x.groupby("link"):
            train = frame[(frame.end < origin) & (frame.changed < origin)]
            test = frame[(frame.day.dt.year == year) & frame.day.dt.month.isin([7, 8, 9])]
            assert len(test) == 4416 and train.end.max() < origin and train.changed.max() < origin
            audit.append(
                dict(
                    year=year,
                    link=link,
                    origin=origin,
                    train_n=len(train),
                    latest=train.end.max(),
                    latest_change=train.changed.max(),
                    test_start=test.end.min(),
                    test_end=test.end.max(),
                    excluded_prior=int((frame.end < origin).sum() - len(train)),
                )
            )
            for target in (
                ["flow"] if link == LINKS[2] else LIMITS + ["import_signed", "export_magnitude"]
            ):
                cap = (
                    None
                    if target == "flow"
                    else float(
                        rating.loc[
                            link,
                            "EXPORTLIMIT" if target in ("export", "export_magnitude") else "IMPORTLIMIT",
                        ]
                    )
                )
                preds = []
                for month, t in test.groupby("month"):
                    p = methods(train, t, target, origin, cap)
                    preds.append(p)
                    z = pd.concat([t[SLOTS], p], axis=1).drop_duplicates()
                    assert len(z) == 96
                    profiles.append(z.assign(month=month, link=link, target=target))
                p = pd.concat(preds)
                assert p.index.equals(test.index)
                valid = np.isfinite(p).all(axis=1)
                near = (
                    (test.flow - test.export).abs().le(5 + 1e-9)
                    if target in ("export", "export_magnitude")
                    else (test.flow + test.import_signed).abs().le(5 + 1e-9)
                )
                for period in ["07", "08", "09", "Q3"]:
                    select = (
                        test.month.str.endswith(period)
                        if period != "Q3"
                        else test.index.to_series().notna()
                    )
                    keep = select & valid
                    error = p.loc[keep].sub(test.loc[keep, target], axis=0)
                    ae = error.abs()
                    evening = test.loc[keep, "evening"]
                    tight = near[keep] & (target != "flow")
                    metrics = pd.DataFrame(
                        dict(
                            mae=ae.mean(),
                            bias=error.mean(),
                            evening_mae=ae[evening].mean(),
                            within_50=ae.le(50 + 1e-9).mean(),
                            near_mae=ae[tight].mean(),
                            skill_vs_persistence=1 - ae.mean() / ae.persistence.mean(),
                        )
                    )
                    scores.append(
                        metrics.rename_axis("method")
                        .reset_index()
                        .assign(
                            link=link,
                            target=target,
                            year=year,
                            period=period,
                            n=len(ae),
                            excluded=int(select.sum() - len(ae)),
                            evening_n=evening.sum(),
                            near_n=tight.sum(),
                        )
                    )
    save(pd.DataFrame(audit), "origins")
    save(pd.concat(ratings), "ratings")
    save(pd.concat(profiles), "forecast_profiles")
    s = pd.concat(scores)
    save(s, "scores")
    q = s[(s.period == "Q3") & (s.method != "persistence")].copy()
    q["sample"] = np.where(q.year == 2026, "2026", "2024+2025")
    keys = ["link", "target", "sample", "method"]
    rank = (
        q.groupby(keys)[["mae", "bias", "evening_mae", "within_50", "near_mae", "skill_vs_persistence"]]
        .mean()
        .reset_index()
    )
    rank["rank"] = rank.groupby(keys[:-1]).mae.rank(method="min")
    save(rank.sort_values(keys[:-1] + ["rank"]), "rankings")
    print(rank[rank["rank"] <= 2].sort_values(keys[:-1] + ["rank"]).to_string(index=False))
    print("Excluded", s.excluded.max())


if __name__ == "__main__":
    sources = pd.DataFrame([json.loads(p.read_text()) for p in sorted(CACHE.glob("*.json"))])
    save(sources, "sources")
    d = physical(IC)
    parity(d)
    x = panel(d)
    history(d, x)
    score(x)
