"""Quarterly point-in-time splits and matched-path evaluations of compact RRN stacks."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
from bidstack.pipeline import D, E, M, read_panel, drivers
from bidstack.config import NEM_REGIONS, DIURNAL_BLOCKS
from bidstack.layer2.benchmarks import (
    B1SeasonalModel,
    P0PersistenceModel,
    prepare,
    R,
    W,
    lookup,
    forecast,
    vre_weights,
)
from bidstack.layer2.analogues import B2JointDonorAnalogueModel
from bidstack.layer2.contracts import ID_COLS, Q_COLS, VRE_REGIME_COLS, nem_time
from bidstack.layer2.residual_gbdt import C1HierarchicalHybridModel
from bidstack.layer2.structural import fuel_shift, reprice
from bidstack.validation.folds import rolling_folds
from bidstack.validation.leakage_audit import audit_leakage
from bidstack.validation.variance_split import variance_split
from bidstack.validation.scorecard import crps
from bidstack.contracts.manifest import write_json_manifest, sha256_file
from bidstack.layer1 import network_envelopes as network
from bidstack.layer25.fast_margin import fast_margin

BLOCKS = [b[0] for b in DIURNAL_BLOCKS]
KEY = ["calendar_date", "block_id", "model_entity"]
FUELS = ["gas_aud_gj", "coal_aud_t", "lgc_aud_mwh", "storage_minus_psl"]
META = [
    "region_id",
    "reporting_bucket",
    "cohort_tier",
    "fuel",
    "model_entity",
    "station",
    "portfolio_resolved",
]
PRICES = ["q_0", "q_100", "q_300"]
PATHS = 5


def eligible(b, origin):
    t = b.loc[b.calendar_date < origin].copy()
    # The interpolated historical VRE labels depend on both quarter endpoints.
    incomplete = t.calendar_date.dt.to_period("Q").dt.end_time >= origin
    t.loc[incomplete, list(VRE_REGIME_COLS)] = np.nan
    t.loc[t.calendar_date.dt.to_period("M").dt.end_time >= origin, "coal_aud_t"] = (
        np.nan
    )
    return t


def scenario(train, days, real=None, paths=PATHS):
    if real is not None:
        x = real[
            [
                *ID_COLS,
                "station",
                "portfolio_resolved",
                "maxavail_mw",
                "net_load_mw",
                *FUELS,
            ]
        ].copy()
        x["donor"] = x.calendar_date
        return x.sort_values(KEY).reset_index(drop=True)
    # Condition on the last known fleet. New entries beyond the origin never enter Mode B.
    entities = (
        train.loc[train.calendar_date == train.calendar_date.max(), META]
        .drop_duplicates("model_entity")
        .sort_values("model_entity")
    )
    dates = pd.DatetimeIndex(train.calendar_date.unique()).sort_values()
    dates = dates[
        train.groupby("calendar_date").block_id.nunique().reindex(dates).values == 5
    ]
    rng = np.random.default_rng(472)
    draws = []
    for d in days:
        distance = abs(dates.dayofyear - d.dayofyear)
        near = np.minimum(distance, 366 - distance) + 60 * (
            (dates.weekday < 5) != (d.weekday() < 5)
        )
        draws.append(rng.choice(dates[np.argsort(near)[:35]], paths))
    times = pd.DataFrame(
        dict(
            calendar_date=np.tile(days, paths),
            path_id=np.repeat(np.arange(paths), len(days)),
            donor=np.array(draws).T.ravel(),
        )
    )
    x = times.merge(pd.DataFrame(dict(block_id=BLOCKS)), how="cross").merge(
        entities, how="cross"
    )
    caps = train.set_index(KEY).maxavail_mw
    x["maxavail_mw"] = caps.reindex(
        pd.MultiIndex.from_frame(x[["donor", "block_id", "model_entity"]])
    ).to_numpy()
    x["maxavail_mw"] = x.maxavail_mw.fillna(
        x.model_entity.map(train.groupby("model_entity").maxavail_mw.median())
    )
    loads = train.groupby(["calendar_date", "block_id", "region_id"]).net_load_mw.mean()
    x["net_load_mw"] = loads.reindex(
        pd.MultiIndex.from_frame(x[["donor", "block_id", "region_id"]])
    ).to_numpy()
    for col, val in train.sort_values("calendar_date")[FUELS].ffill().iloc[-1].items():
        x[col] = val
    return x


def variance(b):
    losses = {1: [], 90: []}
    peak = b[b.block_id == BLOCKS[3]]
    for f in rolling_folds(include_diagnostic=False):
        if f.mode != "A":
            continue
        t = eligible(b, nem_time(f.origin))
        a = peak[
            peak.calendar_date.between(
                nem_time(f.test_start), nem_time(f.test_end), inclusive="left"
            )
        ]
        keys = ["calendar_date", "region_id"]
        y = a.groupby(keys)[PRICES].sum()
        model = B1SeasonalModel().fit(t[t.block_id == BLOCKS[3]], {})
        estimates = []
        for x in (
            scenario(t, None, a),
            scenario(
                t,
                pd.date_range(
                    nem_time(f.test_start), nem_time(f.test_end), inclusive="left"
                ),
            ),
        ):
            z = (
                model.predict(x[x.block_id == BLOCKS[3]], {})
                .df.groupby([*keys, "path_id"])[PRICES]
                .sum()
                .groupby(level=[0, 1])
                .median()
            )
            estimates.append(((z - y) ** 2).to_numpy().ravel())
        losses[f.lead_days].append(np.stack(estimates))
        print("B1 split", f.quarter, f.lead_days, flush=True)
    result = {}
    for lead, parts in losses.items():
        a, c = np.concatenate(parts, axis=1)
        result[str(lead)] = dict(
            variance_split(a, c, lead),
            mode_a_mse=float(a.mean()),
            mode_b_mse=float(c.mean()),
            n=len(a),
        )
    return result


def split_first():
    b = pd.read_parquet(D / "blocks.parquet")
    result = variance(b)
    write_json_manifest(
        E / "variance.json",
        dict(blocks=sha256_file(D / "blocks.parquet"), result=result),
    )
    print(result, flush=True)
    return result


def fit_c1(train, origin, lead, cap):
    import joblib
    from hashlib import sha256
    from bidstack.config import CONFIG_DIR
    from bidstack.contracts.manifest import DiskGuard

    deps = [
        D / "blocks.parquet",
        CONFIG_DIR / "coal_priors.csv",
        *sorted((Path(__file__).parents[1] / "layer2").glob("*.py")),
    ]
    key = sha256(
        str([origin, lead, cap, "oof-v1", *[sha256_file(p) for p in deps]]).encode()
    ).hexdigest()
    path = D / "fit_cache" / (key + ".joblib")
    if path.exists():
        return joblib.load(path)
    model = C1HierarchicalHybridModel(
        complexity_cap=cap, n_splits=2, tas_pool_challenger=True
    ).fit(train, dict(origin=origin, lead_days=lead))
    if not model.oof_folds or any(a >= b or b >= c for a, b, c, n in model.oof_folds):
        raise ValueError("invalid inner cross-fitting")
    model.history = None
    path.parent.mkdir(exist_ok=True)
    DiskGuard().reserve(30_000_000)
    joblib.dump(model, path.with_suffix(".tmp"), compress=3)
    path.with_suffix(".tmp").replace(path)
    print("C1", origin, lead, model.oof_folds, flush=True)
    return model


def warm():
    b = pd.read_parquet(D / "blocks.parquet")
    cap = json.loads((E / "variance.json").read_text())["result"]["90"][
        "complexity_cap"
    ]
    for f in rolling_folds():
        if f.mode == "A":
            origin = nem_time(f.origin)
            fit_c1(eligible(b, origin), origin, f.lead_days, cap)


from bidstack.layer2.dense import dense_lift
from bidstack.layer2.contracts import incremental_mw
from bidstack.layer2.benchmarks import VALUES


def models(t, origin, lead, cap):
    donor = B2JointDonorAnalogueModel(seed=42).fit(t, dict(origin=origin))
    base = B1SeasonalModel()
    base.tables, base.last = donor.tables, donor.last
    p = P0PersistenceModel()
    p.tables, p.last = base.tables, base.last
    p.keys = ["model_entity", "block_id", "day_type"]
    p.latest = donor.history.drop_duplicates(p.keys, keep="last").set_index(p.keys)[
        VALUES
    ]
    return dict(B1=base, P0=p, B2=donor, C1=fit_c1(t, origin, lead, cap))


def candidates(models, frame):
    # Match donors once per design cell and reuse the identical draws across price treatments.
    b = models["B1"]
    x = prepare(frame)
    ref = b._reference(x)

    def peg(r):
        return (r.s_LGC / r[R].sum(axis=1).replace(0, np.nan)).fillna(0).to_numpy()

    for name in ["B1", "P0", "C1"]:
        m = models[name]
        pred = m.predict(frame, {}).df
        if name == "P0":
            prior = lookup(m.latest, x, m.keys)
            prior.loc[prior.support.isna()] = ref.loc[prior.support.isna()]
        else:
            prior = ref
        yield name, pred, peg(prior)
    m = models["B2"]
    for design in ("shared", "independent"):
        rng = np.random.default_rng(42)
        keys = ["path_id", "calendar_date"]
        if design == "shared":
            logs = m._match(m.history, x, rng)
        else:
            logs = []
            grouped = {e: h for e, h in m.history.groupby("model_entity")}
            for e, g in x.groupby("model_entity"):
                if e in grouped:
                    logs.extend(
                        (p, d, e, *rest) for p, d, *rest in m._match(grouped[e], g, rng)
                    )
            keys += ["model_entity"]
        sel = pd.DataFrame(logs, columns=keys + ["donor_date", "distance", "neff"])
        dates = sel.set_index(keys).donor_date.reindex(
            pd.MultiIndex.from_frame(x[keys])
        )
        r = lookup(
            m.curves, x.assign(calendar_date=pd.to_datetime(dates.to_numpy())), m.keys
        )
        ok = r.frac.notna().values
        r.loc[~ok] = ref.loc[~ok]
        shifts = fuel_shift(x, r)
        weights = r[W].fillna(0).to_numpy()
        dynamic = vre_weights(x, r, weights.copy())
        vre = x.fuel.isin(["wind", "solar"]).to_numpy()
        for typ in ("none", "uniform", "tiered"):
            w = weights.copy()
            if typ == "none":
                w[~ok] = dynamic[~ok]
            else:
                change = ok & (shifts != 0)
                w[change] = reprice(w[change], shifts[change], typ)
                w[vre] = dynamic[vre]
            name = (
                "B2"
                if (design, typ) == ("shared", "tiered")
                else "B2_" + design + "_" + typ
            )
            yield name, forecast(x, r.frac, w, name, {}).df, peg(r)


def shapes(hist, origin, entities, days):
    seasons = (days.month % 12) // 3
    profiles = []
    for data, time in zip(hist, ("hour_start", "evening_hh_start")):
        t = data[time]
        slot = (
            t.dt.hour
            if time == "hour_start"
            else (t.dt.hour - 15) * 2 + t.dt.minute // 30
        )
        eligible = t < origin
        season = t.dt.month % 12 // 3
        keys = [data.model_entity, slot]
        cols = Q_COLS + ["offered_mw"]
        parent = data.loc[eligible, cols].groupby(keys, observed=True).mean()
        vals = []
        slots = 24 if time == "hour_start" else 12
        idx = pd.MultiIndex.from_product([entities, range(slots)])
        for s in range(4):
            if s in seasons:
                sub = (
                    data.loc[eligible & season.eq(s), cols]
                    .groupby(keys, observed=True)
                    .mean()
                )
                arr = incremental_mw(
                    sub.reindex(idx)
                    .fillna(parent.reindex(idx))
                    .fillna(0)
                    .assign(maxavail_mw=lambda x: x.offered_mw)
                )
                vals.append(arr.reshape(len(entities), slots, 11))
            else:
                vals.append(np.ones((len(entities), slots, 11)))
        profiles.append(np.stack(vals))
    return np.ascontiguousarray(np.concatenate(profiles, axis=2)), seasons.to_numpy()


def actual(hist, v, days, regions=NEM_REGIONS):
    parts = []
    station = None
    for data, time in zip(hist, ("hour_start", "evening_hh_start")):
        x = data[data.calendar_date.isin(days)].copy()
        if time == "hour_start":
            station = (
                x[x.hour_start.dt.hour.between(16, 20)]
                .groupby(["calendar_date", "model_entity"], observed=True)[PRICES]
                .mean()
            )
            s = (
                v[v.calendar_date.isin(days)]
                .groupby(["region_id", time], observed=True)
                .vre_mw_lgc_pegged.sum()
            )
        x["peg"] = 0.0
        for f in ("wind", "solar"):
            x[f] = x.q_300.where(x.fuel == f, 0)
        g = x.groupby(["region_id", time], observed=True)[
            Q_COLS + ["maxavail_mw", "peg", "wind", "solar"]
        ].sum()
        if time == "hour_start":
            g["peg"] = s
        parts.append(
            np.stack(
                [
                    g.loc[r].sort_index().to_numpy().reshape(len(days), -1, 14)
                    for r in regions
                ],
                axis=2,
            )
        )
    y = np.concatenate(parts, axis=1)
    if y.shape[1] != 36 or not np.isfinite(y).all():
        raise ValueError("unmatched regional panels")
    return y, station


def environment(reg, donors, net, days):
    # Draw demand and contemporaneous wind/solar ceilings jointly.
    t = pd.DatetimeIndex(donors.ravel())
    idx = t.repeat(48) + pd.to_timedelta(
        np.tile(np.arange(48) * 30, len(t)), unit="min"
    )
    panel = (
        reg[["demand", "wind_available", "solar_available"]]
        .reindex(pd.MultiIndex.from_product([idx, NEM_REGIONS]))
        .to_numpy()
        .reshape(len(t), 48, 5, 3)
    )
    data = np.concatenate(
        [panel.reshape(-1, 24, 2, 5, 3).mean(2), panel[:, 30:42]], axis=1
    )
    if not np.isfinite(data).all():
        raise ValueError("incomplete demand or renewable ceiling")
    # Diagnostic warm-up can lack July. Use the nearest observed calendar month.
    months = net[1].index.get_level_values("month").unique()

    def nearest(m):
        return min(months, key=lambda a: min(abs(a - m), 12 - abs(a - m)))

    bounds = {
        (m, e): network.envelope(net, nearest(m), e)
        for m in days.month.unique()
        for e in (False, True)
    }
    limits = np.array(
        [
            [bounds[m, 15 <= j < 21 or j >= 24][:2] for j in range(36)]
            for m in days.month
        ]
    )
    lo, hi = (
        np.tile(limits, (len(donors), 1, 1, 1)).reshape(-1, 2, 6).transpose(1, 0, 2)
    )

    def margin(z):
        q = z[..., 8] - np.maximum(0, z[..., 12:14] - data[..., 1:]).sum(-1)
        matched = (
            fast_margin(
                np.repeat(q.reshape(-1, 1, 5), 3, axis=1),
                data[..., 0].reshape(-1, 5),
                lo,
                hi,
                net[2],
            )
            .coupled[:, 0]
            .reshape(q.shape)
        )
        return np.where(abs(matched) < 1e-7, 0, matched)

    return margin


def summarize(y, z, obs, pred, flags):
    # Per-region tensors [day,slot,measure] and [path,day,slot,measure].
    median = np.median(z, axis=0)
    err = abs(median - y)
    day = np.arange(len(y))
    tight = obs[:, 24:].argmin(1) + 24
    rows = []
    for label, slots, knots in [
        ("evening", slice(16, 21), [3, 6, 8]),
        ("tightest_hh", tight, [3, 6, 8]),
        ("solar", slice(9, 16), [1, 2, 3]),
        ("overnight", slice(0, 6), [5]),
    ]:
        for k in knots:
            a = err[day, slots, k]
            capacity = y[day, slots, 10].mean()
            rows.append(
                dict(
                    period=label,
                    knot=Q_COLS[k],
                    mae_mw=a.mean(),
                    normalized_mae=a.mean() / capacity,
                    weighted_mae_mw=np.average(
                        a, weights=np.where(obs[day, slots] < 1000, 2.0, 1.0)
                    ),
                    n=a.size,
                )
            )
    a = y[:, :24, :10]
    ens = z[:, :, :24, :10]
    low, mid, high = np.quantile(ens, [0.1, 0.5, 0.9], axis=0)
    flat = np.empty_like(ens)
    for _, i, j, _ in DIURNAL_BLOCKS:
        flat[:, :, i:j] = ens[:, :, i:j].mean(2, keepdims=True)
    event = obs[:, 24:].min(1) < 0
    prob = (pred[:, :, 24:].min(2) < 0).mean(0)
    loss = err[:, 16:21][:, :, [3, 6, 8]].mean((1, 2))

    def avg(x):
        return x.mean((0, 1)).tolist()

    both = np.concatenate(
        [loss[:, None], err[day, tight][:, [3, 6, 8]].mean(1)[:, None]], axis=1
    )
    return dict(
        point=rows,
        evening=loss.mean(),
        solar=err[:, 9:16][:, :, [1, 2, 3]].mean(),
        tightest=both[:, 1].mean(),
        shape=abs(a - mid).mean(),
        flat=abs(a - np.median(flat, axis=0)).mean(),
        lgc=err[:, 9:16, 11].mean(),
        distribution=dict(
            knots=Q_COLS,
            crps=avg(crps(a, ens.transpose(1, 2, 3, 0))),
            p10=avg(a <= low),
            p50=avg(a <= mid),
            p90=avg(a <= high),
            coverage80=avg((a >= low) & (a <= high)),
            width80=avg(high - low),
        ),
        events=dict(
            observed=int(event.sum()),
            expected=prob.sum(),
            count_bias=prob.sum() - event.sum(),
            brier=np.mean((prob - event) ** 2),
            hits=int((event & (prob >= 0.5)).sum()),
            misses=int((event & (prob < 0.5)).sum()),
            false_alarms=int((~event & (prob >= 0.5)).sum()),
        ),
        days=len(day),
        excluded_apc_suspension_days=int(flags.sum()),
        clean_evening=loss[~flags].mean() if (~flags).any() else None,
    )


def evaluate(train, days, real, models, hist, v, reg, net, flags, origin):
    frame = scenario(train, days, real)
    mode = "A" if real is not None else "B"
    audit = audit_leakage(frame, origin, raise_on_error=False)
    if mode == "B" and frame.donor.max() >= origin:
        raise ValueError("future donor")
    if any("rrp" in c.lower() for c in frame):
        raise ValueError("spot leakage")
    meta = frame.drop_duplicates("model_entity").set_index("model_entity").sort_index()
    names = meta.index
    paths = frame.path_id.nunique()
    n = len(days)
    index = pd.MultiIndex.from_product([range(paths), days, BLOCKS, names])
    pos = index.get_indexer(pd.MultiIndex.from_frame(frame[["path_id", *KEY]]))
    if min(pos) < 0 or len(np.unique(pos)) != len(pos):
        raise ValueError("invalid design")
    donors = (
        frame.drop_duplicates(["path_id", "calendar_date"])
        .donor.to_numpy()
        .reshape(paths, n)
    )
    profiles, groups = shapes(hist, origin, names, days)
    y, station = actual(hist, v, days)
    obs = environment(reg, days.to_numpy()[None], net, days)(y)
    margin = environment(reg, donors, net, days)
    results = {}
    station_results = {}
    for name, pred, peg in candidates(models, frame):
        block = np.zeros((len(index), 13))
        block[pos, :12] = pred[Q_COLS + ["offered_mw", "maxavail_mw"]].to_numpy()
        block[pos, 12] = peg
        block = block.reshape(paths, n, 5, len(names), 13)
        z = np.zeros((paths, n, 36, 5, 14))
        for p in range(paths):
            values = dense_lift(block[p, :, :, :, :12], profiles, groups)
            for j, r in enumerate(NEM_REGIONS):
                take = (meta.region_id == r).values
                z[p, :, :, j, :11] = values[:, :, take][:, :, :, [*range(10), 11]].sum(
                    2
                )
                for k, fuel in enumerate(("wind", "solar")):
                    mask = take & meta.fuel.eq(fuel).values
                    z[p, :, :, j, k + 12] = values[:, :, :, 8][:, :, mask].sum(2)
                    z[p, :, :24, j, 11] += (
                        values[:, :24, :, 10][:, :, mask]
                        * block[p, :, :, :, 12][:, :, mask][
                            :, np.repeat(range(5), [6, 3, 7, 5, 3])
                        ]
                    ).sum(2)
        if name in ["P0", "B1", "B2", "C1"]:
            curve = np.median(block[:, :, 3][:, :, :, [3, 6, 8]], axis=0)
            a = (
                station.reindex(pd.MultiIndex.from_product([days, names]))
                .to_numpy()
                .reshape(curve.shape)
            )
            observed = np.isfinite(a).any(axis=(0, 2))
            errors = np.nanmean(abs(a[:, observed] - curve[:, observed]), axis=(0, 2))
            station_results[name] = {
                k: float(val) for k, val in zip(names[observed], errors)
            }
        pm = margin(z.reshape(-1, 36, 5, 14)).reshape(paths, n, 36, 5)
        results[name] = {
            r: summarize(
                y[:, :, j],
                z[:, :, :, j],
                obs[:, :, j],
                pm[:, :, :, j],
                flags[r].reindex(days, fill_value=False).values,
            )
            for j, r in enumerate(NEM_REGIONS)
        }
        print(
            mode,
            name,
            round(np.mean([x["evening"] for x in results[name].values()]), 1),
            flush=True,
        )
    return dict(
        mode=mode,
        audit=audit,
        paths=paths,
        latest_driver=str(frame.donor.max()),
        scores=results,
        station_evening=station_results,
    )


def run_folds(split):
    import gc
    import hashlib

    b = pd.read_parquet(D / "blocks.parquet")
    hist = [read_panel("entity_hourly"), read_panel("entity_evening_hh")]
    v = read_panel("vre_lgc_hourly")
    reg = drivers()
    flags = pd.read_parquet(
        M.prices_5min_parquet,
        columns=["time", "REGIONID", "APCFLAG", "MARKETSUSPENDEDFLAG"],
    )
    flags["bad"] = flags.APCFLAG.ne(0) | flags.MARKETSUSPENDEDFLAG.ne(0)
    flags = (
        flags.groupby(
            [(flags.time - pd.Timedelta(minutes=5)).dt.normalize(), "REGIONID"]
        )
        .bad.max()
        .unstack()
    )
    base = Path(__file__).parents[1]
    deps = [
        D / "blocks.parquet",
        E / "stage_a_ingest_summary.json",
        M.regional_30min_parquet,
        M.prices_5min_parquet,
        M.interconnectors_5min_parquet,
        network.CAPACITY,
        network.LEADING,
        base / "layer1/network_envelopes.py",
        base / "layer25/fast_margin.py",
        *sorted((base / "layer2").glob("*.py")),
        *sorted((base / "validation").glob("*.py")),
    ]
    key = hashlib.sha256(
        str([split, *[sha256_file(p) for p in deps]]).encode()
    ).hexdigest()
    out = []
    for f in rolling_folds():
        origin = nem_time(f.origin)
        tag = f"{f.quarter}_{f.lead_days}_{f.mode}"
        path = E / "folds" / (tag + ".json")
        if path.exists() and json.loads(path.read_text())["key"] == key:
            out.append(json.loads(path.read_text()))
            continue
        print(tag, flush=True)
        t, a = f.split(b)
        t = eligible(t, origin)
        days = pd.date_range(
            nem_time(f.test_start), nem_time(f.test_end), inclusive="left"
        )
        if t.calendar_date.max() >= origin:
            raise ValueError("model lookahead")
        if (
            f.mode == "A"
            or not out
            or "fitted" not in locals()
            or fitted["B1"].last != t.calendar_date.max()
        ):
            net = network.calibrate(origin)
            fitted = models(t, origin, f.lead_days, split["90"]["complexity_cap"])
        result = evaluate(
            t,
            days,
            a if f.mode == "A" else None,
            fitted,
            hist,
            v,
            reg,
            net,
            flags,
            origin,
        )
        result.update(
            key=key,
            quarter=f.quarter,
            diagnostic=f.diagnostic,
            lead=f.lead_days,
            origin=str(origin),
            train_last=str(t.calendar_date.max()),
            oof=[list(map(str, row)) for row in fitted["C1"].oof_folds],
        )
        json.dumps(result, allow_nan=False)
        write_json_manifest(path, result)
        out.append(result)
        if f.mode == "B":
            del fitted
        gc.collect()
    return out
