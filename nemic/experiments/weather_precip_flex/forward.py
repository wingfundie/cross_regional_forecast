"""Live fixed-AEST forward days. No verification fields enter deterministic scoring."""

from datetime import datetime, timezone
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from nemic.common import RESULTS
from . import bundle, config as c, events as e, flex_model as f, fragility_model as g
from . import ingest, live, nem_bridge as n

DEFAULT = RESULTS / "weather_precip_flex/forward"
LEADS = {1: 1, 2: 2, 3: 3, 4: 3, 5: 5, 6: 5, 7: 5}
ID = ["forward_date_aest", "lead_days_actual", "mapped_model_lead", "region", "state", "model", "site"]
SCENARIOS = {
    "S0_dry_or_baseline": (None, None, 0.0),
    "S1_moderate_early_3mm_13h": (3.0, 13, 0.0),
    "S2_heavy_early_8mm_11h_conv": (8.0, 11, 0.0),
    "S3_heavy_early_8mm_11h_frontal": (8.0, 11, 0.5),
    "S4_late_8mm_17h": (8.0, 17, 0.0),
}
LABEL = dict(zip(e.MODELS, ["ECMWF", "GFS", "ICON"]))


def features(payloads, dates, p85):
    raw, frames = [], []
    for model in e.MODELS:
        sites = c.METROS if model == e.MODELS[2] else c.CORE
        h = live.hourly(payloads["core", model], sites, model, dates)
        if len(h) != 24 * len(dates) * len(sites):
            raise ValueError(f"Incomplete AEST grid for {model}")
        fields = e.hourly_fields(h)
        frames.append(e.daily(h, fields))
        if model in f.PROVIDERS:
            raw.append(h.assign(wbd=fields.wbd))
    hourly = pd.concat(raw, ignore_index=True)
    d = pd.concat(frames, ignore_index=True)
    d["lead_days_actual"] = (d[e.DATE] - dates[0]).dt.days + 1
    d["mapped_model_lead"] = d[e.LEAD] = d.lead_days_actual.map(LEADS)
    d = e.cross_model(d)
    by_site = d.pivot(index=e.KEY, columns="model", values="tmax_c")
    d = d.join(by_site.rename(columns=lambda name: LABEL[name].lower() + "_tmax_c"), on=e.KEY)
    d = d[d.model.isin(f.PROVIDERS)].copy()
    if (
        not d.scoreable.all()
        or not np.isfinite(
            d[["wbd_peak_mean", "precip_06_23", "sw_peak_mean", "cooling_wind_frac", "precip_peak_mm"]]
        )
        .all()
        .all()
    ):
        raise ValueError("Incomplete deterministic daily inputs")
    r = live.hourly(payloads["doorstep", c.GFS], c.RING, c.GFS, dates)
    if len(r) != len(dates) * len(c.RING) * 24:
        raise ValueError("Incomplete ring grid")
    # Reuse the historical reducer on the live ring, a single forecast per delivery.
    ring = e.ring_panel(
        r.assign(**{f"{k}_previous_day{lead}": r[k] for lead in (1, 2, 3) for k in c.VARS[1:3]})
    )
    d = d.merge(ring[ring.lead_days.eq(1)].drop(columns=e.LEAD), on=["state", e.DATE], validate="m:1")
    for model in f.PROVIDERS:
        if ("drift", model) not in payloads:
            continue
        prior = live.hourly(payloads["drift", model], c.CORE, model, dates)
        for old in (1, 2, 3, 5):
            fields = e.hourly_fields(prior, old)
            if prior.empty or not set(c.VARS[:3]).issubset(fields):
                continue
            prev = e.daily(prior, fields).set_index(e.KEY)
            for lead, older in g.OLDER.items():
                if old not in older:
                    continue
                mask = d.model.eq(model) & d.lead_days.eq(lead) & d.lead_days_actual.lt(old)
                ix = pd.MultiIndex.from_frame(d.loc[mask, e.KEY])
                for field, short in (
                    ("tmax_c", "tmax"),
                    ("precip_peak_mm", "precip_peak"),
                    ("precip_onset_hr", "onset_hr"),
                ):
                    d.loc[mask, f"drift_d{old}_to_d{lead}_{short}"] = (
                        d.loc[mask, field].to_numpy() - prev[field].reindex(ix).to_numpy()
                    )
    d["forward_date_aest"] = d[e.DATE]
    doy = pd.to_datetime("2000-" + d[e.DATE].dt.strftime("%m-%d")).dt.dayofyear
    d["p85_prior_c"] = [p85[s][i - 1] for s, i in zip(d.site, doy)]
    d["tmax_minus_p85"] = d["tmax_minus_p85_prior"] = d.tmax_c - d.p85_prior_c
    d["elev_p85_flag"], d["elev_hot30_flag"] = d.tmax_minus_p85.ge(0), d.tmax_c.ge(30)
    angle = 2 * np.pi * d[e.DATE].dt.dayofyear / 365.25
    d["sin_doy"], d["cos_doy"] = np.sin(angle), np.cos(angle)
    d["gfs_cape_max"] = (
        d[d.model.eq(c.GFS)].set_index(e.KEY).cape_max.reindex(pd.MultiIndex.from_frame(d[e.KEY])).to_numpy()
    )
    d["has_fcst_onset"] = d.precip_onset_hr.notna().astype(float).where(d.precip_06_23.notna())
    d["fcst_onset_minus_peak_hr"] = d.precip_onset_hr - d.tmax_hour_aest
    d["tmax_minus_intermodel_min"] = d.tmax_c - d.intermodel_tmax_min
    wet = d.intermodel_precip_peak_max - d.precip_peak_mm
    d["other_model_wetter_flag"] = wet.gt(0).astype(float).where(wet.notna())
    d["ring_minus_site_precip_peak"] = d.ring_precip_peak_max - d.precip_peak_mm
    return d.sort_values(ID, ignore_index=True), hourly


def drivers(row):
    models = [
        f"{label} {row[label.lower()+'_tmax_c']:.1f}"
        for label in LABEL.values()
        if pd.notna(row[label.lower() + "_tmax_c"])
    ]
    parts = [
        f"Spread {row.intermodel_tmax_spread:.1f}°C ({' vs '.join(models)})",
        f"{row.tmax_minus_p85:+.1f}°C vs P85",
        f"{row.precip_peak_mm:.1f} mm peak rain",
    ]
    if pd.notna(row.ring_precip_peak_max):
        parts.append(f"{row.ring_precip_peak_max:.1f} mm ring maximum")
    for col in g.drift(row.lead_days):
        if col.endswith("_tmax") and pd.notna(row[col]):
            parts.append(f"{row[col]:+.1f}°C vs {col.split('_')[1].upper()}")
            break
    return " · ".join(parts)


def predict(d, fits):
    d = d.copy()
    for (model, lead), block in d.groupby(["model", "lead_days"]):
        fit = fits[f"{model}_D{lead}"]
        output = bundle.score(fit, block, model, lead)
        for name in g.TARGETS:
            d.loc[block.index, "p_" + name] = output[name]
        quantiles = np.sort(np.column_stack([output[k] for k in g.QUANTILES]), axis=1)
        for i, name in enumerate(g.QUANTILES):
            d.loc[block.index, "exante_" + name + "_delta_c"] = quantiles[:, i]
            d.loc[block.index, "implied_tmax_" + name + "_c"] = block.tmax_c + quantiles[:, i]
    d["risk_tier"] = pd.cut(
        d.p_bust_era5_3c,
        [-np.inf, 0.1, 0.2, 0.35, np.inf],
        right=False,
        labels=["LOW", "WATCH", "ELEVATED", "HIGH"],
    )
    d["top_risk_drivers"] = d.apply(drivers, axis=1)
    return d


def scenarios(d, phase):
    rows = []
    for name, (mm, hour, wind) in SCENARIOS.items():
        block = d.copy()
        block["stress_precip_peak_mm"] = d.precip_peak_mm if mm is None else mm
        block["stress_precip_solar_weighted"] = d.precip_solar_weighted if mm is None else mm / 9
        block["stress_precip_onset_hr"] = d.precip_onset_hr if hour is None else hour
        block["stress_cooling_wind_frac"] = d.cooling_wind_frac + wind
        block["stress_sw_peak_mean"] = d.sw_peak_mean
        x = f.features(block, "stress")
        for method in ("M2", "M3"):
            pred = np.sort(bundle.conditional(phase[method], x), axis=1)
            out = d[ID + ["role", "tmax_c", "elev_p85_flag"]].assign(
                scenario=name,
                estimator=method,
                rain_mm=block.stress_precip_peak_mm,
                onset_hour_aest=block.stress_precip_onset_hr,
                delta_cooling_wind_frac=wind,
                onset_rel_peak_hr=block.stress_precip_onset_hr - d.tmax_hour_aest,
                extrapolated_onset=block.stress_precip_onset_hr.gt(16),
                wind_outside_support=block.stress_cooling_wind_frac.gt(1),
            )
            for i, q in enumerate(f.QCOL):
                out[q + "_delta_c"] = pred[:, i]
                out["implied_tmax_" + q + "_c"] = d.tmax_c + pred[:, i]
            rows.append(out)
    return pd.concat(rows, ignore_index=True)


def profiles(d, hourly, params):
    warm = d.elev_p85_flag | d.tmax_c.ge(28)
    keep = warm | (
        d.tmax_c.eq(d.groupby("state").tmax_c.transform("max")) & ~warm.groupby(d.state).transform("any")
    )
    h = hourly[hourly.hour_aest.between(8, 20)].merge(
        d.loc[keep, ID + [e.DATE]], on=e.MODEL_KEY + ["state", "region"], validate="m:1"
    )
    rows = []
    for state, block in h.groupby("state"):
        for regime in ("convective", "frontal"):
            p = params[state + "_" + regime]
            z = [p[k] for k in ("beta_pre", "gamma_max", "lambda_per_hr", "delta_frontal_c")]
            delta = f.cooling(z, block.hour_aest.to_numpy(), 11.0, 8.0, block.wbd.to_numpy(), 30.0)
            rows.append(
                block[ID + ["hour_aest"]].assign(
                    regime=regime,
                    baseline_c=block.temperature_2m,
                    flexed_c=block.temperature_2m + delta,
                    delta_c=delta,
                    wbd_c=block.wbd,
                )
            )
    return pd.concat(rows, ignore_index=True)


def demand(d, hourly, stress, fits):
    keys = ["region", "model", e.DATE, "hour_aest"]
    z = hourly.pivot(
        index=keys, columns="role", values=["temperature_2m", "dew_point_2m", "shortwave_radiation"]
    )
    z.columns = ["_".join(k) for k in z.columns]
    z = z.reset_index().rename(columns={"hour_aest": "hour"})
    z["dew"] = (z.dew_point_2m_coastal + z.dew_point_2m_inland) / 2
    z["sw"] = (z.shortwave_radiation_coastal + z.shortwave_radiation_inland) / 2
    z["trend"] = (z[e.DATE] + pd.to_timedelta(z.hour, unit="h") - pd.Timestamp("2026-01-01")) / pd.Timedelta(
        days=365.25
    )
    shifts = d.set_index(["region", "model", e.DATE, "role"]).exante_q10_delta_c.rename("q10").to_frame()
    for label in ("s2", "s3"):
        s = stress[stress.estimator.eq("M3") & stress.scenario.str.startswith(label.upper())]
        shifts[label] = (
            s.rename(columns={"forward_date_aest": e.DATE})
            .set_index(["region", "model", e.DATE, "role"])
            .q50_delta_c
        )
    rows = []
    for key, block in z.groupby(keys[:3]):
        region, model, day = key
        ref = d[(d.region == region) & (d.model == model) & (d[e.DATE] == day)].iloc[0]
        row = ref[ID[:-1]].to_dict()
        for window, (lo, hi) in n.WINDOWS.items():
            b = block[block.hour.between(lo + 1, hi)]
            fit = fits[region + "_" + window]
            w, ridge = fit["inland_weight"], fit["model"]
            temp, X = n.design(b, n.calendar(b), w)
            base = ridge.predict(X).mean()
            pm = window == "afternoon"
            label = "pm" if pm else "eve"
            row["baseline_" + label + "_mw"] = base
            row["inland_weight_" + label] = w
            cloud = 0.0
            if pm:
                shock = X.copy()
                shock[:, 6] -= 2.5
                shock[:, 7] -= 2.5 * b.trend.to_numpy()
                cloud = ridge.predict(shock).mean() - base
                row["pm_solar_offset_mw"] = cloud
            for scenario in shifts:
                delta = (1 - w) * shifts.loc[(*key, "coastal"), scenario] + w * shifts.loc[
                    (*key, "inland"), scenario
                ]
                changed = X.copy()
                changed[:, :6] = n.thermal(temp + delta, b.dew.to_numpy())
                thermal = ridge.predict(changed).mean() - base
                if scenario == "q10":
                    if pm:
                        row.update(q10_dry_pm_delta_mw=thermal, q10_storm_pm_delta_mw=thermal + cloud)
                    else:
                        row["q10_eve_delta_mw"] = thermal
                else:
                    row[f"storm_{scenario}_{label}_delta_mw"] = thermal + cloud
        rows.append(row)
    return pd.DataFrame(rows).sort_values(ID[:-1], ignore_index=True)


def run(horizon_days=7, bundle_dir=bundle.DEFAULT, output_dir=DEFAULT, ensemble=True):
    from . import briefing

    if horizon_days not in LEADS:
        raise ValueError("Horizon must be 1 through 7")
    saved = bundle.load_bundle(bundle_dir)
    start = datetime.now(timezone.utc)
    today = start.astimezone(c.AEST).date()
    if pd.Timestamp(saved["manifest"]["train_date_span"][1]).date() >= today:
        raise ValueError("Training cutoff must precede forecast date")
    dates = pd.date_range(today + c.DAY, periods=horizon_days)
    stamp = start.strftime("%Y%m%d_%H%M%S_UTC")
    raw = c.HOME / "live" / stamp
    payloads, calls = live.fetch(raw, ensemble)
    receipt = datetime.now(timezone.utc)
    if receipt.astimezone(c.AEST).date() != today:
        raise ValueError("Acquisition crossed AEST midnight. Fetch again.")
    with threadpool_limits(limits=1):
        d, h = features(payloads, dates, saved["phase3"]["p85"])
        d = predict(d, saved["phase3"]["models"])
        stress = scenarios(d, saved["phase2"])
        paths = profiles(d, h, saved["phase2"]["hourly"])
        mw = demand(d, h, stress, saved["phase4"])
        context = live.context(payloads, d, dates)
    drift = {
        f"{model}_actual{actual}_D{lead}": dict(
            rows=len(block), actual=int(actual), non_null=block[list(g.drift(lead))].count().to_dict()
        )
        for (model, lead, actual), block in d.groupby(["model", "lead_days", "lead_days_actual"])
    }
    summary = d[ID + [k for k in d if k not in ID + [e.DATE, e.LEAD]]]
    frames = dict(
        summary=summary, scenarios=stress, hourly_profiles=paths, nem_mw_flex=mw, ensemble_context=context
    )
    root = Path(output_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    dest = root / stamp
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp) / "package"
        stage.mkdir()
        for name, frame in frames.items():
            frame.to_csv(stage / f"forward_{name}.csv", index=False, float_format="%.10g")
        briefing.write(stage, summary, stress, paths, mw, context, receipt.astimezone(c.AEST))
        hashes = {p.name: ingest.digest(p) for p in stage.iterdir()}
        manifest = dict(
            research_only=True,
            issue_time_verified=False,
            started_utc=start.isoformat(),
            fetched_utc=receipt.isoformat(),
            fetched_aest=receipt.astimezone(c.AEST).isoformat(),
            delivery_dates=[str(v.date()) for v in dates],
            lead_mapping=LEADS,
            bundle_sha256=saved["sha256"],
            bundle_version=saved["manifest"]["bundle_version"],
            train_date_span=saved["manifest"]["train_date_span"],
            files_sha256=hashes,
            rows={k: len(v) for k, v in frames.items()},
            drift_availability=drift,
            ensemble_enabled=ensemble,
            http_calls=len(calls),
            requests=calls,
            raw_directory=str(raw),
            limitations=briefing.CAVEAT,
        )
        ingest.save(stage / "forward_manifest.json", manifest)
        stage.rename(dest)
        latest = root / "latest"
        latest.mkdir(exist_ok=True)
        for path in sorted(dest.iterdir(), key=lambda p: p.name == "forward_manifest.json"):
            copy = Path(tmp) / path.name
            shutil.copyfile(path, copy)
            if ingest.digest(copy) != ingest.digest(path):
                raise ValueError("Forward mirror verification failed")
            copy.replace(latest / path.name)
    print(dest / "forward_briefing.html")
    print(dest / "forward_summary.csv")
    return dest
