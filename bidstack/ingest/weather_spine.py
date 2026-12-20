"""Conditional hourly reanalysis, hour ending NEM. No issued-forecast claims."""

import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from bidstack.config import (
    REPO_ROOT,
    DATA_DIR,
    EXECUTION_DIR,
    LOCAL_MOUNTS as M,
    NEM_REGIONS,
)
from bidstack.contracts.manifest import (
    DiskGuard,
    sha256_file,
    write_json_manifest,
    utc_now_iso,
)

SITES = {
    "NSW_Sydney": (-33.87, 151.21),
    "NSW_Armidale": (-30.51, 151.67),
    "NSW_Dubbo": (-32.25, 148.60),
    "QLD_Brisbane": (-27.47, 153.03),
    "QLD_Millmerran": (-27.88, 151.27),
    "QLD_Rockhampton": (-23.38, 150.51),
    "VIC_Melbourne": (-37.81, 144.96),
    "VIC_Heywood": (-38.13, 141.63),
    "VIC_Horsham": (-36.71, 142.20),
    "SA_Adelaide": (-34.93, 138.60),
    "SA_Robertstown": (-34.00, 139.08),
    "SA_Jamestown": (-33.20, 138.61),
    "TAS_Hobart": (-42.88, 147.33),
    "TAS_GeorgeTown": (-41.10, 146.83),
    "TAS_Woolnorth": (-40.68, 144.75),
}
FIELDS = [
    "temperature_2m",
    "wind_speed_100m",
    "shortwave_radiation",
    "cloud_cover",
    "relative_humidity_2m",
]
CACHE = DATA_DIR / "layer1_cache"
OUTPUT = DATA_DIR / "weather_vre_15yr.parquet"
MANIFEST = EXECUTION_DIR / "layer1_layer25_manifest.json"
URL = "https://archive-api.open-meteo.com/v1/archive"
HOURS = pd.date_range("2011-01-01 01:00", "2026-07-01", freq="h")


def fetch():
    cert = REPO_ROOT / "certificates.pem"
    CACHE.mkdir(parents=True, exist_ok=True)
    for site, (lat, lon) in SITES.items():
        # Reuse the verified local overlapping ERA5 product from September 2023.
        params = dict(
            latitude=lat,
            longitude=lon,
            start_date="2010-12-31",
            end_date="2023-08-31",
            hourly=",".join(FIELDS),
            models="era5",
            timezone="UTC",
            wind_speed_unit="ms",
        )
        path = CACHE / (site + ".parquet")
        meta = path.with_suffix(".json")
        if meta.exists() and path.exists():
            old = json.loads(meta.read_text())
            if old["params"] == params and old["cache_sha256"] == sha256_file(path):
                continue
        DiskGuard().reserve(10_000_000, label=site)
        for attempt in range(5):
            time.sleep(2 ** (attempt + 1))
            try:
                r = requests.get(
                    URL,
                    params=params,
                    timeout=(15, 120),
                    verify=str(cert) if cert.exists() else True,
                )
                if r.status_code == 429:
                    time.sleep(max(60, int(r.headers.get("Retry-After", 60))))
                r.raise_for_status()
                frame = pd.DataFrame(r.json()["hourly"])
                break
            except (requests.RequestException, ValueError, KeyError) as exc:
                print(site, exc, flush=True)
                if attempt == 4 or isinstance(exc, requests.exceptions.SSLError):
                    raise
        frame.index = pd.to_datetime(frame.pop("time")) + pd.Timedelta(hours=10)
        frame = frame.reindex(HOURS[HOURS < "2023-09-01"])
        if frame.isna().any().any():
            raise ValueError("missing ERA5 observations")
        frame.astype("float32").to_parquet(
            path, compression="zstd", compression_level=9
        )
        write_json_manifest(
            meta,
            dict(
                url=URL,
                params=params,
                received=utc_now_iso(),
                rows=len(frame),
                sha256=hashlib.sha256(r.content).hexdigest(),
                cache_sha256=sha256_file(path),
            ),
        )
        print(site, len(frame), flush=True)


ROSTER = REPO_ROOT / "configs/bidstack/station_roster.csv"


def _design(weather, region, kind):
    from bidstack.layer1.calendar import local_features

    x = weather.filter(regex="^" + region[:-1] + "_")
    t = x.index
    sun = x.filter(like="radiation").to_numpy() / 1000
    wind = x.filter(like="wind_speed").to_numpy()
    if kind == "wind_cf":
        # Piecewise-linear power curves with a short memory for weather fronts.
        w = np.clip((wind - 3) / 10, 0, 1)
        return np.column_stack(
            [w, w**2, w**3, pd.DataFrame(w).shift(1).fillna(0).values]
        )
    season = 2 * np.pi * t.dayofyear.to_numpy() / 365.25
    if kind == "solar_cf":
        return np.column_stack(
            [sun, sun**2, np.minimum(sun, 0.25), sun * np.cos(season[:, None])]
        )
    local, holiday = local_features(t, region)
    h = local - pd.Timedelta(minutes=30)
    hour = np.eye(24)[h.hour]
    off = ((h.weekday >= 5) | holiday)[:, None]
    temp = x.filter(like="temperature").iloc[:, 0]
    temps = np.column_stack(
        [
            temp,
            temp.rolling(6, min_periods=1).mean(),
            temp.rolling(24, min_periods=1).mean(),
        ]
    )
    cool = np.maximum(temps - 22, 0)
    heat = np.maximum(17 - temps, 0)
    year = (t - pd.Timestamp("2023-09-01")).total_seconds().to_numpy()[
        :, None
    ] / 31557600
    return np.column_stack(
        [
            hour,
            off * hour,
            heat,
            cool,
            cool**2,
            heat[:, [0]] * hour,
            cool[:, [0]] * hour,
            np.cos(season[:, None]) * hour,
            np.sin(season[:, None]) * hour,
            sun,
            sun**2,
            x.filter(like="humidity").values / 100,
            year,
            year * sun[:, [0]],
        ]
    )


def fit_transfer(weather):
    from sklearn.linear_model import Ridge
    from sklearn.metrics import mean_absolute_error, r2_score

    panel = pd.read_parquet(M.regional_30min_parquet).loc[: pd.Timestamp("2026-07-01")]
    roster = pd.read_csv(ROSTER, parse_dates=["valid_from", "valid_to"])
    metrics = {}
    traces = {}
    for r in NEM_REGIONS:
        y = panel.xs(r, level="region")[
            ["demand", "wind_available", "solar_available"]
        ].copy()
        for fuel in ("wind", "solar"):
            fleet = roster[
                (roster.region_id == r)
                & (roster.fuel == fuel)
                & (roster.dispatch_type == "GENERATOR")
            ]
            cap = sum(
                (
                    row.registered_mw
                    * ((y.index > row.valid_from) & (y.index <= row.valid_to))
                    for row in fleet.itertuples()
                ),
                np.zeros(len(y)),
            )
            y[fuel + "_cf"] = (
                y[fuel + "_available"] / np.where(cap > 0, cap, np.nan)
            ).clip(0, 1)
        grouped = y.resample("h", closed="right", label="right")
        hourly = grouped.mean().where(grouped.count() == 2).reindex(weather.index)
        for kind in ("demand", "wind_cf", "solar_cf"):
            name = r + "__" + kind
            actual = hourly[kind].values
            valid = np.isfinite(actual)
            if not valid.any():
                if name != "TAS1__solar_cf":
                    raise ValueError(name)
                traces[name] = np.zeros(len(actual), dtype="float32")
                metrics[name] = dict(
                    n=0, r2=None, mae=None, reason="no registered solar capacity"
                )
                continue
            features = _design(weather, r, kind)
            train = valid & (weather.index <= pd.Timestamp("2025-07-01"))
            test = valid & ~train
            model = Ridge(alpha=1)

            def constrain(pred, mask):
                if kind == "demand":
                    return pred
                return (
                    np.where(features[mask, :3].max(axis=1) > 0, pred.clip(0, 1), 0)
                    if kind == "solar_cf"
                    else pred.clip(0, 1)
                )

            model.fit(features[train], actual[train])
            pred = constrain(model.predict(features[test]), test)
            metrics[name] = dict(
                n=int(test.sum()),
                train=int(train.sum()),
                r2=float(r2_score(actual[test], pred)),
                mae=float(mean_absolute_error(actual[test], pred)),
            )
            model.fit(features[valid], actual[valid])
            if kind == "demand":
                # Freeze trend and distributed-PV trend interaction at June 2026.
                features[:, -2] = features[-1, -2]
                features[:, -1] = (
                    features[:, -2]
                    * weather.filter(regex="^" + r[:-1] + "_.*radiation")
                    .iloc[:, 0]
                    .values
                    / 1000
                )
            traces[name] = (
                constrain(model.predict(features), slice(None))
                .round(4)
                .astype("float32")
            )
    return pd.DataFrame(traces, index=weather.index), metrics


def record(section, payload):
    data = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    data.pop("sha256", None)
    data[section] = payload
    data["sha256"] = hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    write_json_manifest(MANIFEST, data)


def build():
    prior = (
        json.loads(MANIFEST.read_text()).get("weather", {}) if MANIFEST.exists() else {}
    )
    CACHE.mkdir(parents=True, exist_ok=True)
    if (
        OUTPUT.exists()
        and prior.get("sha256") == sha256_file(OUTPUT)
        and all(
            prior.get("archive", {}).get(s, {}).get("params", {}).get("latitude") == lat
            and prior["archive"][s]["params"]["longitude"] == lon
            for s, (lat, lon) in SITES.items()
        )
    ):
        archive = prior["archive"]
        early = pd.read_parquet(
            OUTPUT, columns=[s + "__" + f for s in SITES for f in FIELDS]
        )
        early = early.loc[early.index < "2023-09-01"]
    else:
        fetch()
        archive = {s: json.loads((CACHE / (s + ".json")).read_text()) for s in SITES}
        early = pd.concat(
            [
                pd.read_parquet(CACHE / (s + ".parquet")).add_prefix(s + "__")
                for s in SITES
            ],
            axis=1,
        )
    local = pd.read_parquet(M.weather_hourly_parquet).loc[
        "2023-09-01" : pd.Timestamp("2026-07-01")
    ]
    weather = pd.concat([early, local]).reindex(HOURS).astype("float32")
    if not np.isfinite(weather.values).all():
        raise ValueError("incomplete weather hours")
    traces, metrics = fit_transfer(weather)
    out = pd.concat([weather, traces], axis=1).rename_axis("time")
    DiskGuard().reserve(20_000_000, label="weather spine")
    tmp = CACHE / "weather.tmp"
    out.to_parquet(tmp, compression="zstd", compression_level=9)
    if tmp.stat().st_size > 20_000_000:
        raise ValueError(tmp.stat().st_size)
    tmp.replace(OUTPUT)
    record(
        "weather",
        dict(
            source="Open-Meteo ERA5. Conditional research, fixed NEM hour ending",
            first=str(out.index.min()),
            last=str(out.index.max()),
            rows=len(out),
            bytes=OUTPUT.stat().st_size,
            sha256=sha256_file(OUTPUT),
            archive=archive,
            local_sha256={
                p.name: sha256_file(p)
                for p in (
                    M.weather_hourly_parquet,
                    M.regional_30min_parquet,
                    ROSTER,
                    Path(__file__),
                )
            },
            holdout="2025-07-01 01:00 through 2026-07-01 00:00. Ridge, demand MW, available CF per dated registered MW. Full refit, trend fixed at June 2026 for traces.",
            metrics=metrics,
        ),
    )
    # Only release our own verified intermediates after preserving coverage,
    # raw response digests and the assembled content hash.
    for site, meta in archive.items():
        path = CACHE / (site + ".parquet")
        if (
            site in SITES
            and path.exists()
            and sha256_file(path) == meta["cache_sha256"]
        ):
            path.unlink()
    print(OUTPUT.stat().st_size, metrics)


if __name__ == "__main__":
    build()
