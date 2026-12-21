"""Phase 2 conditional temperature surfaces and hourly truncation, fixed AEST.

Run with python -m nemic.experiments.weather_precip_flex.flex_model.
ERA5 and D0 shocks are ex-post scenario inputs. No issue-time forecast claims.
"""

from __future__ import annotations

import hashlib
from itertools import product
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.optimize import least_squares, minimize
from scipy.special import expit
from scipy.interpolate import BSpline
from threadpoolctl import threadpool_limits

from .config import HOME, OUT, METROS, STATIONS, CORE

METAR_STATE = {station: CORE[site].state for station, site in STATIONS.items()}

DATE = "valid_date_aest"
KEY = ["site", DATE, "model", "lead_days"]
DAILY = OUT / "daily_event_panel_2024_2026.parquet"
HOURLY = OUT / "hourly_aligned_2024_2026.parquet"
RESULTS = HOME / "results"
PROVIDERS = ("ecmwf_ifs025", "gfs_seamless")
STATES = ("NSW", "QLD", "VIC")
LEADS = (1, 2, 3, 5)
Q = np.array([0.05, 0.10, 0.25, 0.50])
QCOL = ["q05", "q10", "q25", "q50"]
B0 = "B0_unconditional"
M1 = "M1_spline_quantreg"
M2 = "M2_monotone_lgbm_precip_only"
M3 = "M3_monotone_lgbm_full_mech"
SPLITS = {
    "cv1": ("2024-12-31", "2025-01-08", "2025-03-31"),
    "cv2": ("2025-03-31", "2025-04-08", "2025-06-30"),
    "cv3": ("2025-06-30", "2025-07-08", "2025-09-30"),
    "test": ("2025-09-30", "2025-10-08", "2026-12-15"),
}
TRAIN_END, TEST_START, TEST_END = SPLITS["test"]
PRIMARY = "elev_p85_frozen"
DIRECTIONS = {
    "delta_precip_peak_mm": -1,
    "log_rain": -1,
    "delta_precip_solar_weighted": -1,
    "has_peak_rain": -1,
    "new_peak_rain_from_dry": -1,
    "onset_rel_peak_hr": 1,
    "timing_shift_hr": 1,
    "wbd_peak_mean": -1,
    "delta_cooling_wind_frac": -1,
    "delta_sw_peak_mean": 1,
}
TREE = dict(
    learning_rate=0.08,
    num_leaves=9,
    min_data_in_leaf=25,
    lambda_l2=1.0,
    verbosity=-1,
    num_threads=1,
    deterministic=True,
    force_col_wise=True,
    max_bin=63,
    seed=42,
)
ROUNDS = 100


def digest(path: Path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def panel():
    x = pd.read_parquet(DAILY)
    x = x[x.model.isin(PROVIDERS) & x.lead_days.isin(LEADS)].copy()
    x[DATE] = pd.to_datetime(x[DATE])
    assert not x.duplicated(KEY).any()
    # Phase 1 elev_p85 includes the holdout. Freeze its site/day climatology.
    x[PRIMARY] = x.elev_p85_prior.where(x[DATE].dt.year == 2024, x.elev_p85_fixed)
    assert x[PRIMARY].notna().all()
    return x


def features(d, source):
    """Dry onsets are absent by definition. A shift between two wet days is exact."""
    p = d[source + "_precip_peak_mm"]
    onset = d[source + "_precip_onset_hr"]
    ref = d.precip_onset_hr
    rel = onset - d.tmax_hour_aest
    x = d[["tmax_c", "wbd_peak_mean", "lead_days"]].copy()
    x["inland"] = d.role.eq("inland")
    x["gfs"] = d.model.eq(PROVIDERS[1])
    for state in STATES[1:]:
        x[state] = d.state.eq(state)
    x["log_rain"] = np.log1p(p)
    x["has_peak_rain"] = p.ge(1)
    x["new_peak_rain_from_dry"] = p.ge(1) & d.precip_peak_mm.lt(0.5)
    x["forecast_onset_missing"] = ref.isna()
    x["onset_rel_peak_hr"] = rel.fillna(16.0)
    x["timing_shift_hr"] = (onset - ref).fillna(
        pd.Series(np.where(rel.le(0), -8.0, 0.0), index=x.index)
    )
    for field in (
        "precip_peak_mm",
        "precip_solar_weighted",
        "cooling_wind_frac",
        "sw_peak_mean",
    ):
        x["delta_" + field] = d[source + "_" + field] - d[field]
    return x.astype(float)


def spline_basis(x):
    """Fixed knots avoid test-dependent scaling. Include rain by timing and state effects."""
    rain = x.log_rain.to_numpy()
    timing = np.clip(x.onset_rel_peak_hr.to_numpy(), -8, 8) / 8
    wbd = x.wbd_peak_mean.to_numpy() / 10
    base = x[
        [
            "inland",
            "gfs",
            "has_peak_rain",
            "new_peak_rain_from_dry",
            "forecast_onset_missing",
            "QLD",
            "VIC",
        ]
    ].to_numpy()
    z = np.column_stack(
        [
            base,
            x.lead_days / 5,
            (x.tmax_c - 30) / 10,
            wbd,
            x.timing_shift_hr / 8,
            np.arcsinh(x.delta_precip_peak_mm),
            x.delta_precip_solar_weighted,
            rain * timing,
            rain * wbd,
        ]
    )
    terms = [z]
    for v, knots in [(rain, [0, 0.7, 1.6, 3.2]), (timing, [-1, -0.25, 0.25, 1])]:
        edges = [knots[0]] * 2 + knots + [knots[-1]] * 2
        terms.append(
            BSpline.design_matrix(v.clip(knots[0], knots[-1]), edges, 2).toarray()[
                :, :-1
            ]
        )
    for s in (x.QLD, x.VIC):
        terms.append(np.column_stack([s * rain, s * timing, s * x.lead_days / 5]))
    return np.column_stack(terms)


def quantreg(x, y, test):
    """Ridge-stabilized B-spline quantile regression using softplus pinball (0.01 C)."""
    design = np.c_[np.ones(len(x)), x]
    new = np.c_[np.ones(len(test)), test]
    penalties = np.r_[0.0, np.full(x.shape[1], 0.0005)]
    predictions = []
    for q in Q:

        def objective(beta):
            e = design @ beta - y
            cost = 0.01 * np.logaddexp(0.0, e / 0.01) - q * e
            gradient = design.T @ (expit(e / 0.01) - q) / len(y)
            return cost.mean() + 0.5 * beta @ (
                penalties * beta
            ), gradient + penalties * beta

        sol = minimize(
            objective,
            np.r_[np.quantile(y, q), np.zeros(x.shape[1])],
            method="BFGS",
            jac=True,
            options={"gtol": 1e-6, "maxiter": 500},
        )
        if not sol.success:
            raise RuntimeError(sol.message)
        predictions.append(new @ sol.x)
    return np.column_stack(predictions)


def dose(x):
    # Saturating exposure, smoothly discounted for late onset. Degrees C.
    return (
        x.wbd_peak_mean * (-np.expm1(-x.log_rain)) * expit(-x.onset_rel_peak_hr / 3)
    ).to_numpy()


def physical_offset(x, y, test, full):
    """Fit shared continuous slopes before trees to allow interpolation between splits."""
    controls = x[
        ["tmax_c", "lead_days", "inland", "gfs", "QLD", "VIC", "wbd_peak_mean"]
    ]
    a, b = [dose(x)], [dose(test)]
    if full:
        a.append(x.delta_cooling_wind_frac)
        b.append(test.delta_cooling_wind_frac)
        controls = controls.assign(sw=x.delta_sw_peak_mean)
    matrix = np.column_stack([*a, controls, np.ones(len(x))])
    coef = np.linalg.lstsq(matrix, y, rcond=None)[0][: len(a)].clip(max=0.0)
    return np.column_stack(a) @ coef, np.column_stack(b) @ coef, coef.tolist()


def monotone(x, y, test, full):
    predictions, slopes, _ = fit_monotone(x, y, test, full)
    return predictions, slopes


def fit_monotone(x, y, test, full):
    """Retain the fitted estimators for a research refit using the same objective."""
    # LightGBM's native quantile leaf refit is incompatible with monotonicity.
    # Use exact pinball subgradients and fixed positive curvature for tree steps.
    if not full:
        x = x.drop(columns=["delta_sw_peak_mean", "delta_cooling_wind_frac"])
        test = test[x.columns]
    offset, future, slopes = physical_offset(x, y, test, full)
    params = dict(TREE, monotone_constraints=[DIRECTIONS.get(c, 0) for c in x])
    predictions, fitted = [], []
    for q in Q:

        def pinball(pred, data):
            grad = (pred > data.get_label()).astype(float) - q
            return grad, np.full_like(grad, 0.16)

        bias = np.quantile(y - offset, q)
        data = lgb.Dataset(x, label=y - offset - bias)
        model = lgb.train(dict(params, objective=pinball), data, num_boost_round=ROUNDS)
        fitted.append((bias, model))
        predictions.append(future + bias + model.predict(test, num_threads=1))
    return np.column_stack(predictions), slopes, fitted


def scenario_grid(source):
    grid = pd.DataFrame(
        product(
            STATES,
            ("coastal", "inland"),
            PROVIDERS,
            LEADS,
            (5.0, 12.0),
            (-6, -4, -2, 0, 2, 4, None),
            (0.0, 1.0, 3.0, 8.0, 20.0),
            (0.0, 0.5),
        ),
        columns=[
            "state",
            "role",
            "model",
            "lead_days",
            "wbd_peak_mean",
            "onset_rel_peak_hr",
            "precip_peak_mm",
            "delta_cooling_wind_frac",
        ],
    )
    grid["target"] = "delta_" + source + "_c"
    grid["tmax_c"] = 35.0
    grid["tmax_hour_aest"] = 15.0
    grid["arrival"] = grid.onset_rel_peak_hr.map(
        lambda r: "No Rain" if pd.isna(r) else f"{15+r:02.0f}:00"
    )
    grid["regime"] = np.where(
        grid.delta_cooling_wind_frac > 0, "coupled_shift", "convective"
    )
    grid["heat"] = np.where(grid.wbd_peak_mean > 5, "dry", "humid")
    dry = grid.onset_rel_peak_hr.isna() | grid.precip_peak_mm.eq(0)
    grid["effective_mm"] = grid.precip_peak_mm.mask(dry, 0.0)
    grid["scenario_status"] = np.select(
        [
            grid.onset_rel_peak_hr.isna() & grid.precip_peak_mm.gt(0),
            grid.onset_rel_peak_hr.notna() & grid.precip_peak_mm.eq(0),
            grid.onset_rel_peak_hr.gt(1),
        ],
        ["no_rain_override", "zero_dose", "post_window_extrapolation"],
        default="reference",
    )
    # Hold solar weight at the uniform 1/9 and shortwave shock fixed at zero.
    d = grid.assign(
        precip_peak_mm=0.0,
        precip_solar_weighted=0.0,
        precip_onset_hr=np.nan,
        sw_peak_mean=0.0,
        cooling_wind_frac=0.0,
    )
    d[source + "_precip_peak_mm"] = grid.effective_mm
    d[source + "_precip_solar_weighted"] = grid.effective_mm / 9
    d[source + "_precip_onset_hr"] = (15 + grid.onset_rel_peak_hr).mask(dry)
    d[source + "_cooling_wind_frac"] = grid.delta_cooling_wind_frac
    d[source + "_sw_peak_mean"] = 0.0
    return grid, features(d, source)


def verify_grid(grid):
    """Check every adjacent pair in four dimensions and the requested strict contrasts."""
    dims = [
        "target",
        "estimator",
        "state",
        "role",
        "model",
        "lead_days",
        "wbd_peak_mean",
        "arrival",
        "precip_peak_mm",
        "delta_cooling_wind_frac",
    ]
    assert not grid.duplicated(dims).any()
    assert (
        np.isfinite(grid[QCOL]).all().all() and (np.diff(grid[QCOL], axis=1) >= 0).all()
    )
    stats = {}
    for col, sign in [
        ("arrival", 1),
        ("precip_peak_mm", -1),
        ("wbd_peak_mean", -1),
        ("delta_cooling_wind_frac", -1),
    ]:
        others = [d for d in dims if d != col]
        diff = grid.sort_values(others + [col]).groupby(others)[QCOL].diff() * sign
        stats[col] = dict(
            pairs=int(diff.notna().sum().sum()),
            violations=int((diff < -1e-9).sum().sum()),
        )
        assert not stats[col]["violations"], stats
    wet = grid[(grid.effective_mm == 8) & (grid.delta_cooling_wind_frac == 0)]
    for col, lo, hi, sign in [
        ("arrival", "11:00", "19:00", 1),
        ("wbd_peak_mean", 5.0, 12.0, -1),
    ]:
        rest = [d for d in dims if d != col]
        left, right = [wet[wet[col] == v].set_index(rest)[QCOL] for v in (lo, hi)]
        gap = (right - left) * sign
        stats[col]["min_8mm_contrast_c"] = float(gap.min().min())
        stats[col]["ties_8mm"] = int((gap.abs() < 1e-9).sum().sum())
        assert (gap > 0).all().all(), stats
    return stats


def evaluate(rows, meta, d, source, raw, main):
    """All four estimators are scored on the very same observations, including METAR."""

    def loss(y, v):
        e = y[:, None] - v
        return np.maximum(Q * e, (Q - 1) * e)

    masks = {"all": main}
    if meta["split"] == "test":
        masks.update(
            wet_to_wet=main
            & d.precip_onset_hr.notna().to_numpy()
            & d[source + "_precip_onset_hr"].notna().to_numpy(),
            new_peak_rain_from_dry=main
            & (d.precip_peak_mm < 0.5).to_numpy()
            & (d[source + "_precip_peak_mm"] >= 1).to_numpy(),
        )
        if meta["condition"] == PRIMARY:
            masks["elev_p85_descriptive"] = d.elev_p85.to_numpy(bool)
    groups = []
    for name, mask in masks.items():
        idx = np.flatnonzero(mask)
        groups.append((name, "all", "all", 0, idx))
        if name == "all" and meta["split"] == "test":
            for prov in ("all", *PROVIDERS):
                z = d.loc[mask] if prov == "all" else d.loc[mask & d.model.eq(prov)]
                if prov != "all":
                    groups.append((name, prov, "all", 0, z.index.to_numpy()))
                for s, part in z.groupby("state"):
                    groups.append((name, prov, s, 0, part.index.to_numpy()))
                    for lead, sub in part.groupby("lead_days"):
                        groups.append((name, prov, s, lead, sub.index.to_numpy()))
    targets = [(meta["target"], "all", d[meta["target"]].to_numpy(), groups)]
    if source == "era5" and meta["split"] == "test":
        met = d.delta_metar_c.to_numpy(float)
        for station in ["all", *STATIONS]:
            use = main & np.isfinite(met)
            if station != "all":
                use &= d.metar_station.eq(station).fillna(False).to_numpy(bool)
            targets.append(
                (
                    "delta_metar_c",
                    station,
                    met,
                    [
                        (
                            "all",
                            "all",
                            "all" if station == "all" else METAR_STATE[station],
                            0,
                            np.flatnonzero(use),
                        )
                    ],
                )
            )
    for verify, station, y, subsets in targets:
        base = loss(y, raw[B0])
        for method, v in raw.items():
            pred = np.sort(v, axis=1)
            assert np.isfinite(pred).all() and (np.diff(pred, axis=1) >= 0).all()
            crossing = np.any(np.diff(v, axis=1) < 0, axis=1)
            pin = loss(y, pred)
            cover = y[:, None] <= pred
            for subset, provider, state, lead, idx in subsets:
                if not len(idx):
                    continue
                ref = base[idx].mean(0)
                err = pin[idx].mean(0)
                cov = cover[idx].mean(0)
                common = dict(
                    **meta,
                    verification=verify,
                    station=station,
                    subset=subset,
                    provider=provider,
                    state=state,
                    lead_days=lead,
                    estimator=method,
                    n=len(idx),
                    raw_cross_rate=crossing[idx].mean(),
                    cross_rate=0.0,
                    width_q05_q50_c=(pred[idx, 3] - pred[idx, 0]).mean(),
                    coverage_q05_q50=((y[idx] >= pred[idx, 0]) & cover[idx, 3]).mean(),
                )
                for j, q in enumerate(Q):
                    rows.append(
                        dict(
                            **common,
                            quantile=q,
                            pinball_loss=err[j],
                            b0_loss=ref[j],
                            pinball_skill=1 - err[j] / ref[j] if ref[j] > 0 else np.nan,
                            coverage=cov[j],
                        )
                    )


def daily_models(d):
    rows, grids, audit = [], [], []
    for source in ("era5", "d0"):
        target = "delta_" + source + "_c"
        x = features(d, source)
        ok = np.isfinite(x).all(axis=1) & d[target].notna() & d.precip_06_23.notna()
        grid, gx = scenario_grid(source)
        for condition, (split, dates) in product(
            (PRIMARY, "elev_hot30"), SPLITS.items()
        ):
            end, start, stop = dates
            assert pd.Timestamp(start) - pd.Timestamp(end) == pd.Timedelta(days=8)
            train = ok & d[condition] & (d[DATE] <= end)
            select = d[condition]
            if condition == PRIMARY and split == "test":
                select = select | d.elev_p85
            valid = ok & select & d[DATE].between(start, stop)
            fit = d.loc[train]
            test = d.loc[valid].reset_index(drop=True)
            assert fit[DATE].max() + pd.Timedelta(days=7) < test[DATE].min()
            # One pooled model with state interactions and three independent refits.
            base = fit.groupby(["state", "lead_days"])[target].quantile(Q).unstack()
            b0 = base.reindex(
                pd.MultiIndex.from_frame(test[["state", "lead_days"]])
            ).to_numpy()
            tx, vx = x.loc[train], x.loc[valid].reset_index(drop=True)
            basis = spline_basis(tx)
            valid_basis = spline_basis(vx)
            y = fit[target].to_numpy()
            for scope in ("pooled", "state_specific"):
                print(source, condition, split, scope, len(fit), len(test), flush=True)
                meta = dict(
                    target=target, condition=condition, split=split, scope=scope
                )
                raw = {B0: b0, **{k: np.full_like(b0, np.nan) for k in (M1, M2, M3)}}
                for state in ["all"] if scope == "pooled" else STATES:
                    tr = np.flatnonzero(
                        fit.state.eq(state) if state != "all" else np.ones(len(fit))
                    )
                    va = np.flatnonzero(
                        test.state.eq(state) if state != "all" else np.ones(len(test))
                    )
                    record = dict(
                        **meta,
                        state=state,
                        train_n=len(tr),
                        eval_n=int(test.iloc[va][condition].sum()),
                        train_last=str(fit.iloc[tr][DATE].max().date()),
                        eval_first=str(test.iloc[va][DATE].min().date())
                        if len(va)
                        else None,
                        excluded_eval_n=int(
                            (
                                (~ok)
                                & d[condition]
                                & d[DATE].between(start, stop)
                                & (True if state == "all" else d.state.eq(state))
                            ).sum()
                        ),
                        excluded_train_n=int(
                            (
                                (~ok)
                                & d[condition]
                                & (d[DATE] <= end)
                                & (True if state == "all" else d.state.eq(state))
                            ).sum()
                        ),
                    )
                    if not len(va):
                        record["status"] = "no qualifying cases in this validation fold"
                        audit.append(record)
                        continue
                    raw[M1][va] = quantreg(basis[tr], y[tr], valid_basis[va])
                    make_grid = (
                        condition == PRIMARY and split == "test" and scope == "pooled"
                    )
                    predict = (
                        pd.concat([vx.iloc[va], gx], ignore_index=True)
                        if make_grid
                        else vx.iloc[va]
                    )
                    for method in (M2, M3):
                        v, record[method] = monotone(
                            tx.iloc[tr], y[tr], predict, method == M3
                        )
                        raw[method][va] = v[: len(va)]
                        if make_grid:
                            surface = grid.assign(estimator=method)
                            surface[QCOL] = np.sort(v[len(va) :], axis=1)
                            grids.append(surface)
                    audit.append(record)
                evaluate(rows, meta, test, source, raw, test[condition].to_numpy(bool))
    return pd.DataFrame(rows), pd.concat(grids, ignore_index=True), audit


def cooling(params, hours, onset, rain, wbd, cloud):
    """Cloud shock is in percentage points. Rain is the 08-16 total in mm."""
    beta, amplitude, rate, front = params
    elapsed = hours - onset
    gamma = amplitude * rain / (rain + 2)
    return np.where(
        elapsed < 0,
        beta * cloud,
        -gamma * wbd * (-np.expm1(-rate * (elapsed.clip(min=0) + 0.5))) - front,
    )


def hourly_cases(d):
    return hourly_sample(d, (d[DATE] <= TRAIN_END) | d[DATE].between(TEST_START, TEST_END))


def hourly_sample(d, dates):
    cols = KEY + [
        "hour_aest",
        "temperature_2m",
        "era5_temperature_2m",
        "cloud_cover",
        "era5_cloud_cover",
        "wbd",
    ]
    h = pd.read_parquet(HOURLY, columns=cols)
    h[DATE] = pd.to_datetime(h[DATE])
    cases = d[
        d[PRIMARY]
        & (d.era5_precip_peak_mm >= 1)
        & d.era5_precip_onset_hr.between(8, 16)
        & dates
    ].copy()
    cases["shift"] = (cases.era5_cooling_wind_frac - cases.cooling_wind_frac) >= 0.25
    cases["case"] = np.arange(len(cases))
    h = h.merge(cases[KEY + ["case"]], on=KEY, validate="m:1").sort_values(
        ["case", "hour_aest"]
    )
    assert np.array_equal(h.hour_aest.to_numpy(), np.tile(np.arange(24), len(cases)))

    def matrix(col):
        return h[col].to_numpy(float).reshape(-1, 24)

    t, obs = matrix("temperature_2m"), matrix("era5_temperature_2m")
    np.testing.assert_allclose(t[:, 9:21].max(1), cases.tmax_c)
    np.testing.assert_allclose(obs[:, 9:21].max(1), cases.era5_tmax_c)
    wbd = matrix("wbd")
    cloud = matrix("era5_cloud_cover").clip(0, 100) - matrix("cloud_cover").clip(0, 100)
    hours = np.arange(24)
    onset = cases.era5_precip_onset_hr.to_numpy()[:, None]
    # Mean daytime cloud anomaly strictly before onset, also defined for 08 arrivals.
    pre = (hours >= 6) & (hours < onset)
    shock = np.where(pre, cloud, 0.0).sum(1, keepdims=True) / pre.sum(1, keepdims=True)
    rain = cases.era5_precip_peak_mm.to_numpy()[:, None]
    keep = np.isfinite(wbd).all(axis=1) & np.isfinite(shock[:, 0])
    return (
        cases[keep].reset_index(drop=True),
        t[keep],
        obs[keep],
        [z[keep] for z in (onset, rain, wbd, shock)],
        int((~keep).sum()),
    )


def fit_relaxation(wind, raw, obs, inputs):
    def residual(p):
        params = p if wind else np.r_[p, 0.0]
        pred = raw + cooling(params, np.arange(24), *inputs)
        return (pred - obs)[:, 6:21].ravel()

    size = 4 if wind else 3
    res = least_squares(
        residual,
        [-0.02, 0.5, 0.5, 1.0][:size],
        bounds=([-0.12, 0.0, 0.01, 0.0][:size], [0.0, 1.0, 3.0, 12.0][:size]),
    )
    if not res.success:
        raise RuntimeError(res.message)
    return (res.x if wind else np.r_[res.x, 0.0]), res.active_mask.tolist()


def hourly(d):
    cases, raw, obs, inputs, excluded = hourly_cases(d)
    train = (cases[DATE] <= TRAIN_END).to_numpy()
    test = cases[DATE].between(TEST_START, TEST_END).to_numpy()
    assert (train ^ test).all()
    hours = np.arange(24)
    adjusted = np.full_like(raw, np.nan)
    flat = np.full_like(raw, np.nan)
    fits, profiles, rows = [], [], []
    for state, wind in product(STATES, (False, True)):
        group = ((cases.state == state) & (cases["shift"] == wind)).to_numpy()
        fit = group & train
        valid = group & test

        params, bounds = fit_relaxation(wind, raw[fit], obs[fit], [a[fit] for a in inputs])
        scalar = cases.loc[fit, "delta_era5_c"].median()
        adjusted[valid] = raw[valid] + cooling(
            params, hours, *(a[valid] for a in inputs)
        )
        flat[valid] = raw[valid] + scalar
        regime = "coupled_shift" if wind else "convective"
        fits.append(
            dict(
                state=state,
                regime=regime,
                train_n=int(fit.sum()),
                train_dates=cases.loc[fit, DATE].nunique(),
                flat_c=scalar,
                beta_pre=params[0],
                gamma_max=params[1],
                lambda_per_hr=params[2],
                delta_frontal_c=params[3],
                active_bounds=bounds,
            )
        )
        city = next(k for k, v in METROS.items() if v.state == state)
        # Fixed, dry 35 C afternoon. Synthetic cloud and WBD are identical across cities.
        curve = np.interp(
            hours,
            [0, 5, 7, 9, 11, 13, 15, 16, 18, 20, 23],
            [23, 20, 21, 25, 30, 33.5, 35, 34.5, 31, 27, 24],
        )
        headroom = 3 + 0.6 * (curve - 20)
        for onset in (10, 12, 14, 16, 19):
            shift = cooling(params, hours, onset, 8.0, headroom, 30.0)
            profiles.append(
                pd.DataFrame(
                    dict(
                        city=city,
                        state=state,
                        regime=regime,
                        hour_aest=hours,
                        onset_hr=onset,
                        rain_mm=8.0,
                        pre_cloud_delta_pp=30.0,
                        wbd_c=headroom,
                        baseline_c=curve,
                        flexed_c=curve + shift,
                        delta_c=shift,
                        extrapolated_onset=onset > 16,
                    )
                )
            )
    for state, regime, subset in product(
        ("all", *STATES),
        ("all", "convective", "coupled_shift"),
        ("all_peak_rain", "bust_3c"),
    ):
        mask = test.copy()
        if state != "all":
            mask &= cases.state.eq(state).to_numpy()
        if regime != "all":
            mask &= cases["shift"].eq(regime == "coupled_shift").to_numpy()
        if subset == "bust_3c":
            mask &= cases.delta_era5_c.le(-3).to_numpy()
        if not mask.any():
            continue
        for method, pred in [
            ("raw", raw),
            ("flat_shift", flat),
            ("relaxation", adjusted),
        ]:
            assert np.isfinite(pred[mask]).all()
            hourly_err = (pred[mask] - obs[mask])[:, 12:19]
            daily_err = pred[mask, 9:21].max(1) - obs[mask, 9:21].max(1)
            rows.append(
                dict(
                    state=state,
                    regime=regime,
                    subset=subset,
                    method=method,
                    n_cases=mask.sum(),
                    n_dates=cases.loc[mask, DATE].nunique(),
                    n_peak_hours=hourly_err.size,
                    peak_mae_c=np.abs(hourly_err).mean(),
                    peak_rmse_c=np.sqrt(np.mean(hourly_err**2)),
                    tmax_mae_c=np.abs(daily_err).mean(),
                    tmax_rmse_c=np.sqrt(np.mean(daily_err**2)),
                )
            )
    return pd.DataFrame(rows), pd.concat(profiles, ignore_index=True), fits, excluded


def run():
    inputs = {}
    manifest = json.loads(
        (RESULTS / "phase1_events_and_trends.json").read_text(encoding="utf8")
    )
    for path in (DAILY, HOURLY):
        expected = manifest["panels"][path.stem]
        if digest(path) != expected["sha256"]:
            raise ValueError(f"Phase 1 panel hash mismatch: {path}")
        inputs[path.name] = {
            k: expected[k] for k in ("sha256", "rows", "first", "last")
        }
    d = panel()
    with threadpool_limits(limits=1):
        errors, profiles, fits, excluded = hourly(d)
        scores, grid, audit = daily_models(d)
    checks = verify_grid(grid)
    assert scores.cross_rate.eq(0).all()
    assert (
        scores.groupby(
            [
                "target",
                "condition",
                "split",
                "scope",
                "verification",
                "station",
                "subset",
                "provider",
                "state",
                "lead_days",
                "quantile",
            ]
        )
        .n.nunique()
        .eq(1)
        .all()
    )
    report = dict(
        inputs=inputs,
        source_sha256=digest(Path(__file__)),
        splits=SPLITS,
        split_order=["expanding_train_end", "evaluation_start", "evaluation_end"],
        methods={
            "status": "Conditional research only. Same-day ERA5 or D0 scenario shocks are ex post, not issued inputs. No verified receipt time or coherent run. ERA5 is reanalysis, METAR airport proxies. Associations are not causal.",
            "dates": "Fixed AEST. From 2024-03-14. Seven days purged by valid date. Three disjoint validation folds before final holdout. Fixed settings, no holdout tuning.",
            "selection": "Primary elevated site 31-day P85 uses earlier years only through 2023 for 2024, through 2024 thereafter, frozen before first validation. Phase 1 elev_p85 includes future years and appears only as a descriptive test slice. Hot30 separately refitted.",
            "sample": "Matched complete features per target. Same B0 training quantiles by state and lead across providers and scopes. Both providers in model with indicator. State dummy splits interact in pooled trees, explicit spline interactions. Forecast cases repeat dates. lead_days 0 denotes pooled. METAR scores use ERA5 scenario predictions and B0, no refitting.",
            "timing": "08-16 total >=1 mm. First >=0.5 hourly or >=1 cumulative from 06. No observed onset set to +16 h relative. Missing shift set to -8 for new pre/at-peak onset, else zero. Both-onset subset uses exact difference. New peak rain from <0.5 mm flagged separately.",
            "spline": "Degree 2 B-splines on log rain and relative onset, interactions. BFGS softplus pinball smoothing 0.01 C, ridge 0.0005 excluding intercept.",
            "trees": "LightGBM custom pinball subgradient, constant Hessian 0.16, empirical residual quantile intercept. Native quantile leaf refit incompatible with monotonicity. Add train-only nonpositive OLS slopes for WBD*P/(1+P)*sigmoid(-relative_hour/3) and M3 wind shock. Audit lists slopes in that order. M2 excludes wind and SW. M3 adds both, so skill difference is joint.",
            "scoring": "Per-row ascending sort across four quantiles. Coverage Pr(actual <= quantile), sharpness mean q50-q05 width, nominal 45% band. Skill 1 - mean pinball / matched B0 mean. Crossing rates are fractions of rows with any reversal.",
            "grid": "Primary pooled fits. 35 C at 15 AEST, dry forecast, solar delta = effective mm/9, SW shock 0. No Rain overrides amount and zero dose overrides onset. 17 and 19 with positive rain are counterfactual timing extrapolations holding effective dose fixed outside the 08-16 window. M2 ignores wind. Sparse extremes are illustrative.",
            "hourly": "Primary elevated, ERA5 >=1 mm and 08-16 onset. Wind proxy ERA5 minus forecast cooling fraction >=0.25. Constrained least squares 06-20 per state/regime on all eligible training rain cases. Cloud delta mean 06 until before onset in percentage points. Gamma = gamma_max P/(P+2). Wind regime adds constant post-onset frontal offset. Flat shift is matching training median Tmax error. 12-18 hourly, 09-20 Tmax. Bust conditional on error <= -3 C. Small cells unstable.",
            "profiles": "Synthetic 35 C dry curve, peak WBD 12 C, 8 mm equivalent dose, +30 percentage points pre-onset cloud, 19 onset outside fitted support.",
        },
        tree_params=TREE,
        rounds=ROUNDS,
        constraints=DIRECTIONS,
        fit_audit=audit,
        hourly_fit=fits,
        hourly_excluded_incomplete=excluded,
        grid_checks=checks,
        max_crossing_after_sort=float(scores.cross_rate.max()),
        outputs={},
    )
    for name, table in [
        ("oos_scores", scores),
        ("flex_surface_grid", grid),
        ("hourly_truncation", errors),
        ("stylized_hourly_profiles", profiles),
    ]:
        path = RESULTS / f"phase2_{name}.csv"
        table.to_csv(path, index=False, float_format="%.9g", lineterminator="\n")
        report["outputs"][path.name] = dict(rows=len(table), sha256=digest(path))
    path = RESULTS / "phase2_flex_models.json"
    path.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    print(report["outputs"], flush=True)


if __name__ == "__main__":
    run()
