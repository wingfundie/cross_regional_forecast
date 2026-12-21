"""Frozen AEST panels and retrospective event tests for the precipitation study."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import rankdata, t as student
from threadpoolctl import threadpool_limits

from .config import AEST, COMMON, CORE, END, GFS, HOME, OUT, RING, START, VARS

DATE = "valid_date_aest"
LEAD = "lead_days"
SITE = ["site", "state", "region", "role"]
KEY = ["site", DATE]
MODEL_KEY = KEY + ["model"]
LEADS = (1, 2, 3, 5)
RESULTS = HOME / "results"
RECENT = pd.Timestamp("2025-12-16")
DRAWS = 1000
SEED = 241215
LABELS = (
    "precip_higher_shifted_or_new_peak",
    "precip_higher_other_timing",
    "cloud_or_dry_wind_shift",
    "other_thermal_synoptic",
)
CONDITIONS = ("elev_p85", "elev_hot30")
SENSITIVITY = ("elev_p85_fixed", "elev_p85_prior", "elev_hot28", "elev_hot32")
STATES = ("NSW", "QLD", "VIC", "all")
MODELS = ("ecmwf_ifs025", GFS, "icon_seamless")
Frame = pd.DataFrame


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source(name: str, manifest: dict) -> Frame:
    path = OUT / (name + ".parquet")
    if digest(path) != manifest["outputs"][path.name]["sha256"]:
        raise ValueError(f"Changed Stage 1 input: {name}")
    x = pd.read_parquet(path)
    local = x.valid_time_utc.dt.tz_convert(AEST)
    x[DATE] = pd.to_datetime(x[DATE])
    if not (
        local.eq(x.valid_time_aest)
        & local.dt.hour.eq(x.hour_aest)
        & local.dt.tz_localize(None).dt.normalize().eq(x[DATE])
    ).all():
        raise ValueError(f"Inconsistent AEST labels: {name}")
    return x[x[DATE].between(pd.Timestamp(START), pd.Timestamp(END))].copy()


def saturation(temp: np.ndarray) -> np.ndarray:
    """Magnus saturation pressure over liquid water, hPa."""
    return 6.112 * np.exp(17.67 * temp / (temp + 243.5))


def psychrometrics(
    temp: np.ndarray, dew: np.ndarray, pressure: np.ndarray | float = 1013.25
) -> tuple[np.ndarray, np.ndarray]:
    """Solve ventilated psychrometer equation. Saturate supersaturated input."""
    p = np.where(np.isfinite(pressure), pressure, 1013.25)
    lo, hi = np.minimum(temp, dew), temp
    vapor = saturation(lo)
    for _ in range(28):
        mid = (lo + hi) / 2
        residual = (
            saturation(mid) - 0.00066 * (1 + 0.00115 * mid) * p * (temp - mid) - vapor
        )
        lo, hi = np.where(residual < 0, mid, lo), np.where(residual >= 0, mid, hi)
    tw = (lo + hi) / 2
    if np.any((tw < np.minimum(dew, temp)) | (tw > temp)):
        raise ArithmeticError("Invalid wet bulb bracket")
    return tw, 622 * vapor / (p - 0.378 * vapor)


def solar_weights(days: Frame) -> np.ndarray:
    """Solar declination, longitude correction from 150E and equation of time."""
    sites = CORE | RING
    lat = np.deg2rad(days.site.map(lambda k: sites[k].lat).to_numpy()[:, None])
    lon = days.site.map(lambda k: sites[k].lon).to_numpy()[:, None]
    b = 2 * np.pi * (days[DATE].dt.dayofyear.to_numpy()[:, None] - 81) / 365
    dec = np.deg2rad(23.45) * np.sin(b)
    eot = 9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)
    angle = np.deg2rad(15 * (np.arange(8, 17) - 12) + lon - 150 + eot / 4)
    w = np.maximum(
        0, np.sin(lat) * np.sin(dec) + np.cos(lat) * np.cos(dec) * np.cos(angle)
    )
    return w / w.sum(axis=1, keepdims=True)


def complete_days(x: Frame, keys: list[str]) -> Frame:
    """Require unique hourly slots. Never compact missing hours before reshaping."""
    x = x.sort_values(keys + ["hour_aest"])
    if x.duplicated(keys + ["hour_aest"]).any():
        raise ValueError("Duplicate site/model/hour")
    x = x.loc[x.groupby(keys)["hour_aest"].transform("size").eq(24)].reset_index(
        drop=True
    )
    if not np.all(x.hour_aest.to_numpy().reshape(-1, 24) == np.arange(24)):
        raise ValueError("Noncanonical hour")
    return x


def hourly_fields(x: Frame, lead: int = 0) -> Frame:
    """Retain raw values for audit alongside physical derivatives."""
    suffix = f"_previous_day{lead}" if lead else ""
    fields = [
        *VARS,
        "cape",
        "surface_pressure",
        "relative_humidity_2m",
        "total_column_integrated_water_vapour",
    ]
    h = x.rename(columns={c + suffix: "current_" + c for c in fields})
    h = h.filter(items=["current_" + c for c in fields]).rename(columns=lambda c: c[8:])
    h = (
        h.astype(float)
        .round(5)
        .rename(columns={"total_column_integrated_water_vapour": "tcwv"})
    )
    if "dew_point_2m" in h:
        t, dew = h.temperature_2m.to_numpy(), h.dew_point_2m.to_numpy()
        p = h.surface_pressure.to_numpy() if "surface_pressure" in h else 1013.25
        h["tw_c"], h["q2_gkg"] = psychrometrics(t, dew, p)
        h["wbd"] = t - h.tw_c
        h["dew_above_temp"] = dew > t
        angle = np.deg2rad(h.wind_direction_10m)
        h["u_ms"] = -h.wind_speed_10m * np.sin(angle) / 3.6
        h["v_ms"] = -h.wind_speed_10m * np.cos(angle) / 3.6
        bounds = {"NSW": (70, 210), "QLD": (30, 170), "VIC": (135, 250)}
        lower, upper = (
            x.state.map({k: v[i] for k, v in bounds.items()}) for i in (0, 1)
        )
        valid = h.wind_direction_10m.notna() & h.wind_speed_10m.notna()
        h["cooling"] = (
            (h.wind_direction_10m.between(lower, upper) & h.wind_speed_10m.gt(0))
            .astype(float)
            .where(valid)
        )
    return h


def daily(x: Frame, h: Frame) -> Frame:
    """Reduce ordered days with strict per-window propagation of missing data."""
    d = (
        x.iloc[::24]
        .filter(items=SITE + [DATE, "model", "station"])
        .reset_index(drop=True)
    )
    d["n_hours"] = 24
    if "dew_above_temp" in h:
        d["supersaturated_hours"] = (
            h.dew_above_temp.to_numpy().reshape(-1, 24).sum(axis=1)
        )

    def values(field: str, start: int = 0, stop: int = 24) -> np.ndarray:
        return (
            h[field]
            .to_numpy(dtype=float, na_value=np.nan)
            .reshape(-1, 24)[:, start:stop]
        )

    if "temperature_2m" in h:
        t = values("temperature_2m")
        d["n_valid_hours"] = np.isfinite(t).sum(1)
        d["n_core_hours"] = np.isfinite(t[:, 9:21]).sum(1)
        d["scoreable"] = d.n_valid_hours.eq(24)
        valid = d.scoreable.to_numpy()
        d["tmax_c"] = np.where(valid, t[:, 9:21].max(1), np.nan)
        d["tmax_hour_aest"] = np.where(valid, 9 + t[:, 9:21].argmax(1), np.nan)
        d["t_peak_mean_c"] = np.where(valid, t[:, 12:19].mean(1), np.nan)
    if "metar_rain_wx" in h:
        d["rain_wx"] = values("metar_rain_wx", 8, 19).max(1)
    if "precipitation" not in h:
        return d
    p = values("precipitation").clip(0)
    d["n_precip_hours"] = np.isfinite(p).sum(1)
    d["precip_day_mm"] = p.sum(1).round(5)
    d["precip_peak_mm"] = p[:, 8:17].sum(1).round(5)
    d["precip_prepeak_mm"] = p[:, 8:16].sum(1).round(5)
    d["precip_post_mm"] = p[:, 17:].sum(1).round(5)
    d["precip_solar_weighted"] = (p[:, 8:17] * solar_weights(d)).sum(1)
    wet = p[:, 6:]
    total = wet.sum(1).round(5)
    d["precip_06_23"] = total
    hit = (wet >= 0.5) | (wet.cumsum(1).round(5) >= 1)
    d["precip_onset_hr"] = np.where(
        np.isfinite(total) & hit.any(1), hit.argmax(1) + 6, np.nan
    )
    d["precip_com_hr"] = (wet @ np.arange(6, 24)) / np.where(total >= 1, total, np.nan)
    d["cloud_peak_mean"] = values("cloud_cover", 9, 17).clip(0, 100).mean(1)
    for field, column, start, stop in (
        ("shortwave_radiation", "sw_peak_mean", 9, 17),
        ("dew_point_2m", "dewpoint_peak", 9, 17),
        ("q2_gkg", "q2_gkg", 9, 17),
        ("tcwv", "tcwv", 9, 17),
        ("wbd", "wbd_peak_mean", 11, 17),
        ("u_ms", "u_mean_ms", 10, 19),
        ("v_ms", "v_mean_ms", 10, 19),
        ("cooling", "cooling_wind_frac", 10, 19),
    ):
        if field in h:
            d[column] = values(field, start, stop).mean(1)
    if "cape" in h:
        d["cape_max"] = values("cape", 9, 17).max(1)
    return d


def ring_panel(raw: Frame) -> Frame:
    x = complete_days(raw, MODEL_KEY)
    parts = []
    for lead in LEADS[:3]:
        d = daily(x, hourly_fields(x, lead))
        g = d.groupby(["state", DATE])
        peak = d.pivot(index=["state", DATE], columns="role", values="precip_peak_mm")
        out = peak.rename(columns=lambda c: f"ring_{c}_precip_peak")
        out["ring_precip_peak_max"] = peak.max(axis=1, skipna=False)
        out["ring_precip_peak_mean"] = peak.mean(axis=1, skipna=False)
        out["ring_wet_frac"] = (peak >= 1).mean(axis=1).where(peak.count(axis=1) == 4)
        for field, col in (
            ("precip_day_mm", "ring_precip_day_max"),
            ("cloud_peak_mean", "ring_cloud_peak_max"),
        ):
            out[col] = g[field].max(min_count=4)
        out["ring_precip_onset_earliest_hr"] = g.precip_onset_hr.min().where(
            g.precip_06_23.count() == 4
        )
        parts.append(out.reset_index().assign(lead_days=lead))
    return pd.concat(parts, ignore_index=True)


def cross_model(x: Frame) -> Frame:
    g = x.groupby(KEY + [LEAD])
    count = g.tmax_c.transform("count")
    x["intermodel_n"] = count
    x["intermodel_tmax_min"] = g.tmax_c.transform("min").where(count >= 2)
    x["intermodel_tmax_spread"] = g.tmax_c.transform("max") - x.intermodel_tmax_min
    x["intermodel_precip_peak_max"] = g.precip_peak_mm.transform("max").where(
        g.precip_peak_mm.transform("count") >= 2
    )
    x["intermodel_onset_spread"] = (
        g.precip_onset_hr.transform("max") - g.precip_onset_hr.transform("min")
    ).where(g.precip_onset_hr.transform("count") >= 2)
    x["det_minus_other_model_tmax"] = x.tmax_c - (
        g.tmax_c.transform("sum") - x.tmax_c
    ) / (count - 1).where(count >= 2)
    # Difference is newer minus older. Never expose an update from a shorter lead.
    for old, new in ((3, 1), (2, 1), (5, 2), (3, 2), (5, 3)):
        prior = x[x[LEAD] == old].set_index(MODEL_KEY)
        for name, field in (
            ("tmax", "tmax_c"),
            ("precip_peak", "precip_peak_mm"),
            ("onset_hr", "precip_onset_hr"),
        ):
            base = (
                prior[field].reindex(pd.MultiIndex.from_frame(x[MODEL_KEY])).to_numpy()
            )
            x[f"drift_d{old}_to_d{new}_{name}"] = (x[field] - base).where(
                x[LEAD] == new
            )
    return x


def thresholds(era: Frame) -> Frame:
    """31-day centered circular quantiles on a leap-year month/day index."""
    out = []
    for _, site in era.groupby("site"):
        d = site[KEY].copy()
        doy = (
            pd.to_datetime(
                "2000-" + d[DATE].dt.strftime("%m-%d")
            ).dt.dayofyear.to_numpy()
            - 1
        )
        year = d[DATE].dt.year.to_numpy()
        temp = site.tmax_c.to_numpy()

        def curve(mask: np.ndarray) -> np.ndarray:
            return np.array(
                [
                    np.quantile(t, 0.85) if len(t) else np.nan
                    for i in range(366)
                    for t in [temp[mask & (((doy - i + 15) % 366) < 31)]]
                ]
            )

        d["p85_c"] = curve(year <= END.year)[doy]
        d["p85_fixed_c"] = np.where(year >= 2025, curve(year <= 2024)[doy], np.nan)
        prior = np.full(len(d), np.nan)
        for y in range(2022, END.year + 1):
            prior[year == y] = curve(year < y)[doy[year == y]]
        d["p85_prior_c"] = prior
        out.append(d)
    return pd.concat(out)


def attribution(x: Frame, target: str, sharp: pd.Series) -> pd.Series:
    """Unavailable precip inputs stay unknown. Dry onsets are legitimately absent."""

    def change(field: str) -> pd.Series:
        return (x[target + "_" + field] - x[field]).round(5)

    peak, day = change("precip_peak_mm"), change("precip_day_mm")
    earlier = change("precip_onset_hr") <= -2
    new = (x.precip_peak_mm < 0.5) & (x[target + "_precip_peak_mm"] >= 1)
    cooling = (
        (change("sw_peak_mean") <= -80)
        | (change("cloud_peak_mean") >= 20)
        | (change("cooling_wind_frac") >= 0.25)
    )
    complete = day.notna() & peak.notna()
    labels = np.select(
        [(peak >= 1) & (earlier | new), (peak >= 1) | (day >= 2), cooling],
        LABELS[:3],
        default=LABELS[3],
    )
    x[target + "_attribution_available"] = complete
    x[target + "_delta_precip_peak_mm"] = peak
    x[target + "_delta_onset_hr"] = change("precip_onset_hr")
    return pd.Series(labels, index=x.index, dtype="string").where(sharp & complete)


def outcomes(x: Frame) -> Frame:
    x = x.copy()
    for name, limit in (
        ("p85", x.p85_c),
        ("p85_fixed", x.p85_fixed_c),
        ("p85_prior", x.p85_prior_c),
        ("hot28", 28),
        ("hot30", 30),
        ("hot32", 32),
    ):
        x["elev_" + name] = (
            x.tmax_c.ge(limit)
            .astype("boolean")
            .where(x.tmax_c.notna() & pd.notna(limit))
        )
    x["warm_season"] = ~x[DATE].dt.month.between(4, 9)
    x["warm_season_extended"] = ~x[DATE].dt.month.between(5, 8)
    for target, name in (
        ("d0", "rerate"),
        ("d1", "rerate_to_d1"),
        ("era5", "bust_era5"),
        ("metar", "bust_metar"),
    ):
        delta = (x[target + "_tmax_c"] - x.tmax_c).round(5)
        if target == "d1":
            delta = delta.where(x[LEAD] >= 2)
        x["delta_" + target + "_c"] = delta
        x[name + "_3c"] = delta.astype("Float64").le(-3)
        if target in ("d0", "era5"):
            x[name + "_4c"] = delta.astype("Float64").le(-4)
        if target != "metar" and "precip_peak_mm" in x:
            x[target + "_attribution"] = attribution(x, target, x[name + "_3c"])
    return x


def attach(forecasts: Frame, actual: Frame, climate: Frame) -> Frame:
    panel = forecasts[forecasts[LEAD] > 0].copy()
    for lead in (0, 1):
        outcome = forecasts[forecasts[LEAD] == lead].drop(
            columns=[LEAD, "state", "region", "role"]
        )
        panel = panel.join(
            outcome.set_index(MODEL_KEY).add_prefix(f"d{lead}_"),
            on=MODEL_KEY,
            validate="m:1",
        )
    panel = panel.join(actual, on=KEY, validate="m:1").join(
        climate, on=DATE, validate="m:1"
    )
    return outcomes(panel)


def build_panels(manifest: dict) -> tuple[Frame, Frame, Frame]:
    era = complete_days(source("era5_hourly_2021_2026", manifest), KEY)
    met = complete_days(source("metar_hourly_2021_2026", manifest), KEY)
    climate = source("climate_indices", manifest).set_index(DATE)[
        ["soi_lag1m", "aao_lag1d"]
    ]
    eh = hourly_fields(era)
    ed = daily(era, eh)
    md = daily(met, met.rename(columns={"metar_temp_c": "temperature_2m"}))
    actual = (
        ed.drop(columns=["state", "region", "role", "model"])
        .set_index(KEY)
        .add_prefix("era5_")
    )
    actual = actual.join(md.set_index(KEY).add_prefix("metar_")).join(
        thresholds(ed).set_index(KEY)
    )
    if actual[["era5_q2_gkg", "era5_tmax_c", "p85_c"]].isna().any().any():
        raise ValueError("Missing reference data")
    temp = complete_days(source("vintages_gfs_temp_2021_2026", manifest), MODEL_KEY)
    long = attach(
        pd.concat(
            [
                daily(temp, hourly_fields(temp, lead)).assign(lead_days=lead)
                for lead in (0, *LEADS)
            ],
            ignore_index=True,
        ),
        actual,
        climate,
    )
    raw = source("vintages_core_2024_2026", manifest)
    core = complete_days(raw, MODEL_KEY)
    times = ["site", "valid_time_utc"]
    e_hour = (
        pd.concat([era[times], era[["request_id"]], eh], axis=1)
        .set_index(times)
        .add_prefix("era5_")
    )
    m_hour = met.drop(columns=[DATE, "hour_aest", "valid_time_aest"]).set_index(times)
    aligned, parts = [], []
    for lead in (0, *LEADS):
        h = hourly_fields(core, lead)
        parts.append(daily(core, h).assign(lead_days=lead))
        meta = core[
            SITE
            + [
                "model",
                "request_id",
                "valid_time_utc",
                "valid_time_aest",
                DATE,
                "hour_aest",
            ]
        ]
        aligned.append(
            pd.concat([meta, h], axis=1)
            .loc[core.model != MODELS[2]]
            .assign(lead_days=lead)
        )
    hourly = (
        pd.concat(aligned, ignore_index=True)
        .join(e_hour, on=times, validate="m:1")
        .join(m_hour, on=times, validate="m:1")
    )
    common = attach(pd.concat(parts, ignore_index=True), actual, climate)
    common = cross_model(common).merge(
        ring_panel(source("vintages_doorstep_2024_2026", manifest)),
        on=["state", DATE, LEAD],
        how="left",
        validate="m:1",
    )
    for x in (long, common):
        if (
            x[["era5_tmax_c", "era5_q2_gkg", "soi_lag1m", "aao_lag1d"]]
            .isna()
            .any()
            .any()
        ):
            raise ValueError("Broken weather or climate join")
    paired = common[common.model == GFS].merge(long, on=KEY + [LEAD], validate="1:1")
    np.testing.assert_allclose(paired.tmax_c_x, paired.tmax_c_y, equal_nan=True)
    if hourly.era5_temperature_2m.isna().any():
        raise ValueError("Hourly ERA5 join failed")
    for x in (common, long):
        if not x.tmax_c.notna().equals(
            x.scoreable
        ) or not x.bust_era5_3c.notna().equals(x.scoreable):
            raise ValueError("Outcome scored without full temperature coverage")
    for target, flag in (
        ("d0", "rerate_3c"),
        ("d1", "rerate_to_d1_3c"),
        ("era5", "bust_era5_3c"),
    ):
        eligible = (
            common[flag].fillna(False) & common[target + "_attribution_available"]
        )
        if not np.array_equal(common[target + "_attribution"].notna(), eligible):
            raise ValueError(f"Attribution mismatch for {target}")
    return common, long, hourly


def freeze(panels: tuple[Frame, Frame, Frame]) -> dict:
    details = {}
    keys = SITE + ["model", DATE, LEAD]
    for x, name, expected, index in zip(
        panels,
        (
            "daily_event_panel_2024_2026",
            "daily_long_gfs_panel_2021_2026",
            "hourly_aligned_2024_2026",
        ),
        (
            (END - COMMON).days * 15 * 4,
            (END - START).days * 6 * 4,
            (END - COMMON).days * 12 * 5 * 24,
        ),
        (keys, SITE + [DATE, LEAD], keys + ["hour_aest"]),
    ):
        if len(x) != expected or x.duplicated(index).any():
            raise ValueError(
                f"Unexpected panel coverage: {name}, {len(x)} vs {expected}"
            )
        path = OUT / (name + ".parquet")
        ordered = x[index + [c for c in x if c not in index]].sort_values(index)
        ordered[DATE] = ordered[DATE].dt.date
        ordered.to_parquet(path, index=False, compression="zstd")
        details[name] = dict(
            rows=len(x),
            keys=index,
            first=str(x[DATE].min().date()),
            last=str(x[DATE].max().date()),
            sha256=digest(path),
            missing=x.isna().sum().to_dict(),
        )
        print(name, len(x), flush=True)
    return details


def windows(x: Frame):
    yield "last12", x
    md = x[DATE].dt.month * 100 + x[DATE].dt.day
    yield "sep_dec15", x.loc[md.between(901, 1215)]


def groups(x: Frame):
    for state in STATES:
        subset = x if state == "all" else x[x.state == state]
        yield dict(state=state, lead="all"), subset
        for lead in LEADS:
            yield dict(state=state, lead=str(lead)), subset[subset[LEAD] == lead]


def summary(x: Frame) -> dict:
    n, count, wet = len(x), int(x.sharp.sum()), int(x.wet_event.sum())
    return dict(
        n=n,
        events=count,
        rate=count / n if n else None,
        wet_events=wet,
        wet_rate=wet / n if n else None,
        wet_share=wet / count if count else None,
        mean_delta=x.delta.mean(),
        p10_delta=x.delta.quantile(0.1),
    )


def intervals(draws: np.ndarray, point: float) -> dict:
    draws = draws[np.isfinite(draws)]
    if len(draws) < 0.9 * DRAWS or np.ptp(draws) < 1e-10:
        return dict(valid_draws=len(draws), lo=None, hi=None, p=None)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = (1 + np.count_nonzero(abs(draws - point) >= abs(point) - 1e-12)) / (
        len(draws) + 1
    )
    return dict(valid_draws=len(draws), lo=lo, hi=hi, p=p)


class Blocks:
    """Resample whole calendar weeks, shared across sites, leads and paired models."""

    def __init__(self, x: Frame, rng: np.random.Generator):
        week = x[DATE].dt.to_period("W-SUN")
        self.codes, weeks = pd.factorize(week)
        self.n = len(weeks)
        self.weights = rng.multinomial(
            self.n, np.full(self.n, 1 / self.n), DRAWS
        ).astype(float)
        self.recent = x[DATE].ge(RECENT).to_numpy()

    def total(self, values: np.ndarray) -> np.ndarray:
        return np.bincount(self.codes, weights=values, minlength=self.n)

    def difference(self, y: np.ndarray) -> dict:
        def ratio(keep: np.ndarray) -> np.ndarray:
            num = self.weights @ self.total(y * keep)
            den = self.weights @ self.total(keep)
            return num / np.where(den > 0, den, np.nan)

        r = self.recent
        diff = y[r].mean() - y[~r].mean()
        return dict(diff=diff, **intervals(ratio(r) - ratio(~r), diff))


def refit_draws(
    x: np.ndarray, y: np.ndarray, beta: np.ndarray, blocks: Blocks, logistic: bool
) -> np.ndarray:
    """Refit pooled models in batches. Discard singular or separated replications."""
    # Orthonormal coordinates avoid instability of the two harmonics over Sep-Dec.
    q, r = np.linalg.qr(x, mode="reduced")
    contrast = np.linalg.inv(r)[1]
    n, k = q.shape
    products = (q[:, :, None] * q[:, None, :]).reshape(n, k * k)
    samples = np.full(DRAWS, np.nan)
    for batch in np.array_split(np.arange(DRAWS), 10):
        estimates = np.tile(r @ beta, (len(batch), 1))
        for _ in range(25):
            if not len(batch):
                break
            weights = blocks.weights[batch][:, blocks.codes]
            pred = estimates @ q.T
            mu = expit(pred) if logistic else pred
            variance = weights * mu * (1 - mu) if logistic else weights
            info = (variance @ products).reshape(-1, k, k)
            score = (weights * (y - mu)) @ q
            good = np.linalg.cond(info) < 1e10
            batch, estimates = batch[good], estimates[good]
            step = np.linalg.solve(info[good], score[good, :, None])[:, :, 0]
            estimates += step
            done = (
                np.max(np.abs(step), axis=1) < 1e-6
                if logistic
                else np.ones(len(batch), bool)
            )
            samples[batch[done]] = estimates[done] @ contrast
            batch, estimates = batch[~done], estimates[~done]
    return samples


def estimate(
    design: np.ndarray, y: np.ndarray, blocks: Blocks, logistic: bool, refit: bool
) -> dict:
    """OLS or logistic IRLS, cluster sandwich and one-step pairs block bootstrap."""
    n, k = design.shape
    if blocks.n <= k or n <= k or np.linalg.matrix_rank(design) < k:
        return dict(status="insufficient_rank_or_weeks")
    if logistic and any(
        np.unique(y[r]).size < 2 for r in (blocks.recent, ~blocks.recent)
    ):
        return dict(status="separated_period")
    beta = np.zeros(k)
    for _ in range(50):
        mu = expit(design @ beta) if logistic else design @ beta
        w = mu * (1 - mu) if logistic else np.ones(n)
        info = (design.T * w) @ design
        if np.linalg.cond(info) > 1e12:
            return dict(status="ill_conditioned")
        step = np.linalg.solve(info, design.T @ (y - mu))
        if np.max(abs(step)) < 1e-8:
            break
        beta += step
    else:
        return dict(status="nonconvergent")
    direction = np.linalg.solve(info, np.eye(k)[1])
    influence = blocks.total((y - mu) * (design @ direction))
    se = np.linalg.norm(influence) * np.sqrt(
        blocks.n / (blocks.n - 1) * (n - 1) / (n - k)
    )
    if se < 1e-10:
        return dict(status="degenerate")
    draws = beta[1] + (blocks.weights - 1) @ influence
    extra = {}
    if refit:
        full = intervals(refit_draws(design, y, beta, blocks, logistic), beta[1])
        extra = {"refit_" + k: v for k, v in full.items()}
    return dict(
        status="ok",
        coef=beta[1],
        cluster_se=se,
        cluster_p=2 * student.sf(abs(beta[1] / se), blocks.n - 1),
        **intervals(draws, beta[1]),
        **extra,
    )


def regressions(x: Frame, blocks: Blocks, rng: np.random.Generator):
    season = 2 * np.pi * x[DATE].dt.dayofyear.to_numpy() / 365.25
    simple = np.column_stack([np.ones(len(x)), blocks.recent])
    a = np.column_stack(
        [
            simple,
            np.sin(season),
            np.cos(season),
            np.sin(2 * season),
            np.cos(2 * season),
            pd.get_dummies(x.site, drop_first=True, dtype=float).to_numpy(),
        ]
    )
    controls = x[
        ["era5_q2_gkg", "era5_dewpoint_peak", "soi_lag1m", "aao_lag1d"]
    ].to_numpy()
    controls = (controls - controls.mean(0)) / controls.std(0).clip(1e-10)
    b = np.column_stack([a, controls])
    complete = x.era5_tcwv.notna().to_numpy()
    specs = [("raw", simple, x, blocks), ("A", a, x, blocks), ("B", b, x, blocks)]
    if complete.any():
        subset = x.loc[complete]
        tcwv = subset.era5_tcwv.to_numpy()
        specs.append(
            (
                "B_plus_tcwv",
                np.column_stack(
                    [b[complete], (tcwv - tcwv.mean()) / max(tcwv.std(), 1e-10)]
                ),
                subset,
                Blocks(subset, rng),
            )
        )
    for spec, design, sample, cl in specs:
        for field, logit in (("wet_event", True), ("delta", False)):
            y = sample[field].to_numpy(float)
            yield dict(
                spec=spec,
                response=field,
                n=len(y),
                weeks=cl.n,
                **estimate(
                    design,
                    y,
                    cl,
                    logit,
                    spec in ("A", "B") and sample[LEAD].nunique() > 1,
                ),
            )


def compare(
    x: Frame, meta: dict, rng: np.random.Generator, tables: dict, fit: bool
) -> None:
    for window, sample in windows(x):
        for key, sub in groups(sample):
            labels = dict(**meta, window=window, **key)
            if window == "sep_dec15" and meta["condition"] in CONDITIONS:
                for year, group in sub.groupby(sub[DATE].dt.year):
                    tables["matched_years"].append(
                        dict(**labels, year=year, **summary(group))
                    )
            r = sub[DATE].ge(RECENT)
            row = {
                **labels,
                **{"prior_" + k: v for k, v in summary(sub[~r]).items()},
                **{"recent_" + k: v for k, v in summary(sub[r]).items()},
            }
            tables["trends"].append(row)
            if r.nunique() < 2:
                row["status"] = "empty_period"
                continue
            blocks = Blocks(sub, rng)
            row.update(status="ok", weeks=blocks.n)
            for field in ("sharp", "wet_event", "delta"):
                stats = blocks.difference(sub[field].to_numpy(float))
                row.update({field + "_" + k: v for k, v in stats.items()})
            if fit:
                tables["regressions"].extend(
                    {**labels, **reg} for reg in regressions(sub, blocks, rng)
                )


def series(x: Frame, meta: dict, rng: np.random.Generator, tables: dict) -> None:
    """Pettitt statistic on rolling three-month rates, permuting years within month."""
    months = pd.period_range(START, END, freq="M")
    for key, sub in groups(x):
        labels = dict(**meta, **key)
        date = sub[DATE].dt
        for freq, period in (
            ("quarter", date.to_period("Q")),
            ("Oct-Mar", (date.year + (date.month >= 10)).where(sub.warm_season)),
        ):
            for bin_id, part in sub.groupby(period):
                tables["series"].append(
                    dict(**labels, freq=freq, period=str(bin_id), **summary(part))
                )
        bins = (
            sub.groupby(date.to_period("M"))
            .wet_event.agg(["sum", "size"])
            .reindex(months, fill_value=0)
        )
        # Exclude partial boundary months from changepoint search.
        bins = bins.iloc[1:-1]
        indices = np.tile(np.arange(len(bins)), (DRAWS + 1, 1))
        for m in range(1, 13):
            ii = np.where(bins.index.month == m)[0]
            indices[1:, ii] = ii[rng.random((DRAWS, len(ii))).argsort(1)]

        def rolling(field: str) -> np.ndarray:
            v = bins[field].to_numpy(float)[indices]
            return v[:, 2:] + v[:, 1:-1] + v[:, :-2]

        den = rolling("size")
        rates = rolling("sum") / np.where(den > 0, den, np.nan)
        for month, n, value in zip(bins.index[2:], den[0], rates[0]):
            tables["series"].append(
                dict(**labels, freq="rolling3m", period=str(month), n=n, wet_rate=value)
            )
        ranks = rankdata(rates, axis=1, nan_policy="omit")
        n = np.isfinite(rates).sum(1, keepdims=True)
        u = np.nancumsum(2 * ranks - n - 1, axis=1)
        stat = np.abs(u).max(1)
        peak = np.abs(u[0]).argmax()
        tables["pettitt"].append(
            dict(
                **labels,
                months=int(n[0, 0]),
                stat=stat[0],
                split_after=str(bins.index[peak + 2]) if stat[0] > 0 else None,
                p=(1 + np.count_nonzero(stat[1:] >= stat[0])) / (1 + DRAWS),
            )
        )


def agreement(x: Frame, condition: str, rng: np.random.Generator, tables: dict) -> None:
    """Paired shifts on identical metro dates elevated and available in all models."""
    keys = ["state", "site", DATE, LEAD]
    wide = (
        x.pivot(index=keys, columns="model", values="wet_event")
        .reindex(columns=MODELS)
        .dropna()
        .reset_index()
    )
    for window, sample in windows(wide):
        for key, sub in groups(sample):
            r = sub[DATE].ge(RECENT)
            row = dict(
                **key,
                condition=condition,
                window=window,
                prior_n=int((~r).sum()),
                recent_n=int(r.sum()),
            )
            tables["agreement"].append(row)
            if r.nunique() < 2:
                continue
            blocks = Blocks(sub, rng)
            changes = []
            for i, m in enumerate(MODELS):
                y = sub[m].to_numpy(float)
                shift = blocks.difference(y)
                changes.append(np.sign(shift["diff"]))
                row.update({m + "_" + k: v for k, v in shift.items()})
                for other in MODELS[:i]:
                    diff = blocks.difference(y - sub[other].to_numpy(float))
                    row.update(
                        {m + "_minus_" + other + "_" + k: v for k, v in diff.items()}
                    )
            row["direction"] = (
                "all_up"
                if min(changes) > 0
                else "all_down"
                if max(changes) < 0
                else "flat"
                if not any(changes)
                else "mixed_or_zero"
            )


def census(common: Frame, long: Frame, tables: dict) -> None:
    for panel, x in (("long", long), ("common", common)):
        for key, sub in x.groupby(["model", "state", LEAD]):
            tables["coverage"].append(
                dict(
                    panel=panel,
                    model=key[0],
                    state=key[1],
                    lead=key[2],
                    rows=len(sub),
                    valid=int(sub.scoreable.sum()),
                    core_complete=int(sub.n_core_hours.eq(12).sum()),
                    metar=int(sub.metar_tmax_c.count()),
                    tcwv=int(sub.era5_tcwv.count()),
                    precip=int(sub.precip_day_mm.count())
                    if panel == "common"
                    else None,
                )
            )
        for cond in ("all", *CONDITIONS, *SENSITIVITY):
            sample = x if cond == "all" else x[x[cond]]
            for key, sub in sample.groupby(
                ["model", "state", LEAD, sample[DATE].ge(RECENT)]
            ):
                row = dict(
                    panel=panel,
                    condition=cond,
                    model=key[0],
                    state=key[1],
                    lead=key[2],
                    recent=key[3],
                    n=int(sub.scoreable.sum()),
                )
                for col in (
                    "rerate_3c",
                    "rerate_4c",
                    "rerate_to_d1_3c",
                    "bust_era5_3c",
                    "bust_era5_4c",
                    "bust_metar_3c",
                ):
                    row[col] = int(sub[col].sum())
                    row[col + "_n"] = int(sub[col].count())
                tables["census"].append(row)
                if panel == "common":
                    for target, flag in (
                        ("d0", "rerate_3c"),
                        ("era5", "bust_era5_3c"),
                        ("d1", "rerate_to_d1_3c"),
                    ):
                        sharp = sub[sub[flag]]
                        counts = sharp[target + "_attribution"].value_counts()
                        tables["taxonomy"].append(
                            dict(
                                condition=cond,
                                model=key[0],
                                state=key[1],
                                lead=key[2],
                                recent=key[3],
                                target=target,
                                n=len(sharp),
                                unavailable=len(sharp) - counts.sum(),
                                **{k: int(counts.get(k, 0)) for k in LABELS},
                            )
                        )


def validate_metar(common: Frame, long: Frame, tables: dict) -> None:
    for name, x in (("long", long), ("common", common)):
        for cond in ("all", *CONDITIONS):
            sample = x if cond == "all" else x[x[cond]]
            paired = sample.dropna(subset=["delta_era5_c", "delta_metar_c"])
            for station in ["all", *sorted(paired.metar_station.unique())]:
                sub = (
                    paired
                    if station == "all"
                    else paired[paired.metar_station == station]
                )
                bust = sub[sub.bust_era5_3c]
                wet = (
                    bust[bust.era5_attribution.isin(LABELS[:2])]
                    if name == "common"
                    else bust[bust.era5_precip_peak_mm >= 1]
                )
                rain = wet.metar_rain_wx.dropna()
                row = dict(
                    panel=name,
                    condition=cond,
                    station=station,
                    n=len(sub),
                    era5_busts=len(bust),
                    wet_busts=len(wet),
                    rain_n=len(rain),
                    rain_hits=int(rain.sum()),
                    rain_share=rain.mean(),
                    metar_confirmation=bust.bust_metar_3c.mean(),
                )
                for scope, part in (("all", sub), ("bust", bust), ("wet", wet)):
                    row[scope + "_corr"] = (
                        part.delta_era5_c.corr(part.delta_metar_c)
                        if len(part) > 1
                        else None
                    )
                    row[scope + "_metar_minus_era5_c"] = (
                        part.delta_metar_c - part.delta_era5_c
                    ).mean()
                tables["metar"].append(row)


def cases(x: Frame, tables: dict) -> None:
    candidates = []
    for target in ("d0", "era5"):
        sub = x[x[target + "_attribution"] == LABELS[0]].copy()
        for field in (
            "precip_peak_mm",
            "precip_onset_hr",
            "attribution",
            "delta_onset_hr",
        ):
            sub["target_" + field] = sub[target + "_" + field]
        sub["delta"] = sub["delta_" + target + "_c"]
        candidates.append(sub.assign(target=target))
    temps = x.pivot(index=MODEL_KEY, columns=LEAD, values="tmax_c")[[2, 3, 5]]
    temps.columns = [f"d{lead}_tmax_c" for lead in temps]
    best = (
        pd.concat(candidates)
        .join(temps, on=MODEL_KEY)
        .sort_values(["delta", DATE, "site", "model", LEAD])
    )
    best = best.drop_duplicates(["state", DATE])
    columns = [
        DATE,
        "site",
        "state",
        "model",
        LEAD,
        "target",
        "delta",
        "elev_p85",
        "elev_hot30",
        "d5_tmax_c",
        "d3_tmax_c",
        "d2_tmax_c",
        "d1_tmax_c",
        "d0_tmax_c",
        "era5_tmax_c",
        "metar_tmax_c",
        "precip_peak_mm",
        "target_precip_peak_mm",
        "era5_precip_peak_mm",
        "precip_onset_hr",
        "target_precip_onset_hr",
        "target_delta_onset_hr",
        "target_attribution",
    ]
    tables["top_case_studies"] = best[columns].head(25).to_dict("records")
    tables["recent_cases"] = (
        best[best[DATE] >= RECENT].groupby("state").head(8)[columns].to_dict("records")
    )


def analyse(common: Frame, long: Frame) -> dict:
    from collections import defaultdict

    tables = defaultdict(list)
    rng = np.random.default_rng(SEED)
    census(common, long, tables)
    validate_metar(common, long, tables)
    cases(common, tables)
    for cond in (*CONDITIONS, *SENSITIVITY):
        print("Testing", cond, flush=True)
        primary = cond in CONDITIONS
        for target in ("era5", "metar"):
            rain = "era5_precip_peak_mm" if target == "era5" else "metar_rain_wx"
            sample = (
                long[long[cond]].dropna(subset=["delta_" + target + "_c", rain]).copy()
            )
            sample["delta"] = sample["delta_" + target + "_c"]
            sample["sharp"] = sample.delta <= -3
            sample["wet_event"] = sample.sharp & sample[rain].ge(1)
            meta = dict(model=GFS, condition=cond, target=target)
            compare(sample, meta, rng, tables, primary or cond == "elev_p85_prior")
            if primary:
                series(sample, meta, rng, tables)
        if not primary:
            continue
        re = common[common[cond]].copy()
        use_d1 = re[LEAD] == 5
        for col, d0, d1 in (
            ("delta", "delta_d0_c", "delta_d1_c"),
            ("available", "d0_attribution_available", "d1_attribution_available"),
            ("category", "d0_attribution", "d1_attribution"),
        ):
            re[col] = re[d0].where(~use_d1, re[d1])
        re = re[re.available & re.delta.notna()].copy()
        re["sharp"] = re.delta <= -3
        re["wet_event"] = re.category.eq(LABELS[0]).fillna(False).astype(bool)
        for model, sub in re.groupby("model"):
            meta = dict(model=model, condition=cond, target="timing")
            compare(sub, meta, rng, tables, False)
        agreement(re, cond, rng, tables)
    return tables


METHODS = {
    "units": "AEST UTC+10, hourly labels as supplied, preceding-hour rain and radiation. Temperature in C, winds in m/s for derived components.",
    "coverage": "24 unique slots, 24 temperatures required for Tmax. Other features require all readings in their window. First UTC boundary partial local days excluded. Nullable outcomes are unscored.",
    "physics": "Magnus liquid saturation, ventilated wet bulb, ERA5 surface hPa else 1013.25. Supersaturation capped at T, negative rain clipped at 0 and cloud bounded to 0..100 for daily features only.",
    "exposure": "08-16 rain weighted by normalized solar elevation sine, 09-16 cloud/SW/dew/q2/tcwv/CAPE. Onset from 06, dry onsets undefined. GFS ring attached to all models.",
    "provenance": "Retrospective only. Previous-day offsets may stitch runs. Climate lags relative to valid day are revised, actual publication and receipt unknown. ERA5 controls are ex post.",
    "conditions": "31-day circular site P85, full baseline descriptive, fixed 2021-24 applied from 2025 only, prior uses earlier years only from 2022 with unavailable windows null. All periods end Dec 15 2026.",
    "periods": "Recent Dec 16 2025 onwards vs earlier. Matched Sep 1-Dec 15 2026 vs same dates each earlier year pooled. Rows weighted equally across site/lead.",
    "long": "Temperature-only GFS before common period. Wet event = delta <= -3 with ERA5 08-16 rain >=1 mm or METAR rain code 08-18. Complete paired weather required. No forecast rain attribution inferred.",
    "timing": "D1,D2,D3 to D0 and D5 to D1. Wet event = sharp plus shifted/new peak only. Four-way classification requires complete paired rain. ICON cooling based on cloud alone. Missing cooling channels do not trigger a shift.",
    "agreement": "Metro only, identical site/date/lead with all three elevated and scorable. Paired differences of recent-minus-prior timing rates.",
    "regression": "Recent coefficient, log odds for wet_event, OLS degrees C for delta. Raw, A two annual harmonics plus site FE, B adds ERA5 q2/dewpoint and lagged SOI/AAO. TCWV sensitivity complete cases only.",
    "inference": "1000 ISO week pairs bootstrap draws, percentile CI, two-sided centered p with +1 correction. Exact differences, one-step cluster score approximation for regression, CR1 sandwich t by week. Additional refit columns for pooled-lead A/B repeat full fitting per draw. Fewer than 900 valid refits suppress that interval. Sparse, separated or degenerate estimates flagged. Exploratory, no multiplicity correction.",
    "pettitt": "Rolling three whole months within Apr 2021-Nov 2026, permute monthly count pairs within calendar month 1000 times, recompute overlapping rates. Empty bins omitted. Oct-Mar labelled by end year. Boundary seasons and quarters partial.",
    "metar": "Airport proxies. Rain codes RA/DZ/TS, not gauge mm. Correlation and mean METAR minus ERA5 signed forecast errors. Repeated forecast cases, not unique storms.",
    "cases": "Largest shifted/new peak rerating or ERA5 bust per state/date, all temperatures. Null onset shift when either side dry.",
}


def run() -> None:
    manifest_path = HOME / "ingest_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if manifest["status"] != "complete":
        raise ValueError("Stage 1 incomplete")
    RESULTS.mkdir(exist_ok=True)
    with threadpool_limits(limits=1):
        common, long, hourly = build_panels(manifest)
        details = freeze((common, long, hourly))
        audit = dict(
            negative_precip=int(hourly.precipitation.lt(0).sum()),
            cloud_outside_bounds=int(
                (hourly.cloud_cover.lt(0) | hourly.cloud_cover.gt(100)).sum()
            ),
            era5_supersaturated=int(
                long.loc[long[LEAD] == 1, "era5_supersaturated_hours"].sum()
            ),
        )
        del hourly
        tables = analyse(common, long)
    report = dict(
        methods=METHODS,
        seed=SEED,
        draws=DRAWS,
        panels=details,
        audit=audit,
        manifest_sha256=digest(manifest_path),
        code_sha256=digest(Path(__file__)),
        tables={},
        csv_sha256={},
    )
    for name, rows in tables.items():
        frame = Frame(rows)
        path = RESULTS / f"phase1_{name}.csv"
        frame.to_csv(path, index=False, float_format="%.9g")
        report["csv_sha256"][path.name] = digest(path)
        report["tables"][name] = json.loads(
            frame.to_json(orient="records", date_format="iso")
        )
    path = RESULTS / "phase1_events_and_trends.json"
    path.write_text(json.dumps(report, allow_nan=False, indent=2), encoding="utf8")
    print(path, flush=True)
