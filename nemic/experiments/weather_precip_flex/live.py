"""One fetch per live product. Preserve original bytes, receipt times and delivery grids."""

from datetime import datetime, timezone
import hashlib
import time

import numpy as np
import pandas as pd
import requests

from nemic.common import session
from . import config as c, events as e, ingest

FORECAST = "https://api.open-meteo.com/v1/forecast"
ENSEMBLE = "https://ensemble-api.open-meteo.com/v1/ensemble"
MEMBERS = {"ecmwf_ifs025": 51, "gfs025": 31}


def now():
    return datetime.now(timezone.utc)


def requests_for(ensemble):
    for product in c.PRODUCTS[:4]:
        fields = c.VARS + ("cape",) if product.model == c.GFS else c.VARS
        if product.name == "doorstep":
            fields = c.VARS[1:3]
        elif product.model == e.MODELS[2]:
            fields = c.VARS[:3]
        yield product.name, FORECAST, product.model, product.sites, fields
    for model in e.MODELS[:2]:
        yield "drift", c.PREVIOUS, model, c.CORE, c.leads(c.VARS[:3], (1, 2, 3, 5))
    if ensemble:
        for model in MEMBERS:
            yield "ensemble", ENSEMBLE, model, c.CORE, c.VARS[:2]


def fetch(root, ensemble=True):
    root.mkdir(parents=True, exist_ok=False)
    calls, payloads = [], {}
    http = session()
    for kind, url, model, sites, fields in requests_for(ensemble):
        params = dict(
            latitude=",".join(str(s.lat) for s in sites.values()),
            longitude=",".join(str(s.lon) for s in sites.values()),
            models=model,
            hourly=",".join(fields),
            timezone="UTC",
            forecast_days=9,
            past_days=1,
        )
        if kind == "doorstep":
            params["cell_selection"] = "nearest"
        key = kind + "_" + model
        for attempt in range(3):
            if calls:
                time.sleep(1.4)
            entry = dict(
                product=key,
                url=url,
                params=params,
                attempt=attempt + 1,
                requested_utc=now().isoformat(),
                issue_time_verified=False,
            )
            calls.append(entry)
            wait = 2 ** (attempt + 1)
            try:
                print("Requesting", key, flush=True)
                response = http.get(url, params=params, timeout=(20, 150))
                receipt = now()
                entry.update(
                    status=response.status_code,
                    fetched_utc=receipt.isoformat(),
                    fetched_aest=receipt.astimezone(c.AEST).isoformat(),
                    headers=dict(response.headers),
                    sha256=hashlib.sha256(response.content).hexdigest(),
                )
                if response.status_code == 429:
                    wait = max(65, ingest.retry_seconds(response.headers.get("Retry-After")))
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, list) or len(data) != len(sites):
                    raise ValueError("Incomplete live location set")
                (root / (key + ".json")).write_bytes(response.content)
                payloads[kind, model] = data
                break
            except (requests.RequestException, ValueError) as exc:
                entry["error"] = str(exc)
                if attempt == 2 or entry.get("status") == 400 or wait > 180:
                    if kind == "drift":
                        break
                    raise
                time.sleep(wait)
            finally:
                ingest.save(root / "requests.json", calls)
    return payloads, calls


def hourly(payload, sites, model, dates):
    parts = []
    for i, ((site, spec), loc) in enumerate(zip(sites.items(), payload, strict=True)):
        if loc.get("location_id", 0) != i or loc.get("utc_offset_seconds") != 0:
            raise ValueError("Unexpected location order or UTC offset")
        raw = pd.DataFrame(loc["hourly"])
        utc = pd.to_datetime(raw.pop("time"), utc=True)
        if utc.duplicated().any() or not utc.dt.floor("h").eq(utc).all():
            raise ValueError("Invalid forecast grid")
        local = utc.dt.tz_convert(c.AEST)
        raw = raw.astype(float)
        raw[e.DATE] = local.dt.tz_localize(None).dt.normalize()
        raw["hour_aest"] = local.dt.hour
        parts.append(
            raw.loc[raw[e.DATE].isin(dates)].assign(
                site=site, state=spec.state, role=spec.role, region=spec.region, model=model
            )
        )
    return e.complete_days(pd.concat(parts, ignore_index=True), e.MODEL_KEY)


def context(payloads, d, dates):
    rows = []
    for model, expected in MEMBERS.items():
        if ("ensemble", model) not in payloads:
            continue
        hourly_frame = hourly(payloads["ensemble", model], c.CORE, model, dates)
        det = d[d.model.eq(c.GFS if model == "gfs025" else model)].set_index(e.KEY)
        for (site, day), block in hourly_frame.groupby(e.KEY):
            base = det.loc[(site, day)]
            members = [
                k[len("temperature_2m") :]
                for k in block
                if k == "temperature_2m" or k.startswith("temperature_2m_member")
            ]
            if not members or len(members) > expected or len(set(members)) != len(members):
                raise ValueError(f"Unexpected ensemble structure {model}")

            def matrix(field):
                return block[[field + suffix for suffix in members]].to_numpy().T

            t, p = matrix("temperature_2m"), matrix("precipitation").clip(0)
            ok = np.isfinite(t).all(1) & np.isfinite(p).all(1)
            if not ok.any():
                raise ValueError(f"No complete members for {model} {site} {day}")
            tmax = t[ok, 9:21].max(1)
            rain = p[ok, 8:17].sum(1)
            wet = p[ok, 6:]
            hit = (wet >= 0.5) | (wet.cumsum(1).round(5) >= 1)
            onset = 6 + hit[hit.any(1)].argmax(1)
            p10, p25, p50, p90 = np.quantile(tmax, [0.1, 0.25, 0.5, 0.9])
            corr = slope = np.nan
            if np.ptp(rain):
                slope = np.mean((rain - rain.mean()) * (tmax - tmax.mean())) / np.var(rain)
                if np.ptp(tmax):
                    corr = np.corrcoef(rain, tmax)[0, 1]
            rows.append(
                dict(
                    site=site,
                    state=base.state,
                    region=base.region,
                    forward_date_aest=day,
                    lead_days_actual=base.lead_days_actual,
                    mapped_model_lead=base.mapped_model_lead,
                    ensemble_model=model,
                    model=base.model,
                    det_tmax_c=base.tmax_c,
                    ens_n_members=len(tmax),
                    ens_expected_members=expected,
                    ens_tmax_p10=p10,
                    ens_tmax_p25=p25,
                    ens_tmax_p50=p50,
                    ens_tmax_p90=p90,
                    ens_det_minus_p10=base.tmax_c - p10,
                    ens_prob_bust_3c=np.mean(tmax <= base.tmax_c - 3),
                    ens_prob_peak_rain_1mm=np.mean(rain >= 1),
                    ens_onset_iqr_hr=np.ptp(np.quantile(onset, [0.25, 0.75])) if onset.size else np.nan,
                    ens_corr_rain_tmax=corr,
                    ens_slope_c_per_mm=slope,
                )
            )
    if rows and len(rows) != len(d):
        raise ValueError("Incomplete ensemble delivery grids")
    return pd.DataFrame(rows, columns=CONTEXT)


CONTEXT = "site state region forward_date_aest lead_days_actual mapped_model_lead ensemble_model model det_tmax_c ens_n_members ens_expected_members ens_tmax_p10 ens_tmax_p25 ens_tmax_p50 ens_tmax_p90 ens_det_minus_p10 ens_prob_bust_3c ens_prob_peak_rain_1mm ens_onset_iqr_hr ens_corr_rain_tmax ens_slope_c_per_mm".split()
