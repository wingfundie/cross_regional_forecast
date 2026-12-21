"""Versioned full-history research refits. Only load trusted local pickles."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import pickle
import platform
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from scipy.special import expit
from threadpoolctl import threadpool_limits

from nemic.common import MODELS
from . import config as c, events as e, flex_model as f, fragility_model as g, ingest, nem_bridge as n

DEFAULT = MODELS / "weather_precip_flex/latest"
VERSION = "weather-flex-1"
FILES = {phase: phase + "_bundle.pkl" for phase in ("phase2", "phase3", "phase4")}
MANIFEST = "bundle_manifest.json"
CHECKSUM = "bundle_manifest.sha256"


def contract():
    return {str(k): sorted(v) for k, v in g.ISSUE_TIME_FEATURES.items()}


def columns(model, lead):
    fields = tuple(
        field for name, group in g.groups(lead, model, False).items() if name != "climate" for field in group
    )
    g.check_features(fields, lead)
    return fields


def load_bundle(bundle_dir=DEFAULT):
    root = Path(bundle_dir)
    raw = (root / MANIFEST).read_bytes()
    digest = sha256(raw).hexdigest()
    if (root / CHECKSUM).read_text().strip() != digest:
        raise ValueError("Manifest SHA256 mismatch")
    meta = json.loads(raw)
    if (
        meta["bundle_version"] != VERSION
        or meta["research_only"] is not True
        or meta["ISSUE_TIME_FEATURES"] != contract()
        or set(meta["artifact_sha256"]) != set(FILES.values())
    ):
        raise ValueError("Incompatible bundle contract")
    # Verify all bytes before deserializing any of them.
    blobs = {phase: (root / file).read_bytes() for phase, file in FILES.items()}
    for phase, blob in blobs.items():
        if sha256(blob).hexdigest() != meta["artifact_sha256"][FILES[phase]]:
            raise ValueError(f"Artifact SHA256 mismatch for {phase}")
    return dict(manifest=meta, sha256=digest, **{k: pickle.loads(v) for k, v in blobs.items()})


def save_bundle(root, artifacts, details):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        hashes = {}
        for phase, file in FILES.items():
            path = stage / file
            path.write_bytes(pickle.dumps(artifacts[phase], protocol=5))
            hashes[file] = ingest.digest(path)
        meta = dict(
            bundle_version=VERSION,
            research_only=True,
            built_utc=datetime.now(timezone.utc).isoformat(),
            artifact_sha256=hashes,
            ISSUE_TIME_FEATURES=contract(),
            **details,
        )
        ingest.save(stage / MANIFEST, meta)
        (stage / CHECKSUM).write_text(ingest.digest(stage / MANIFEST) + "\n")
        load_bundle(stage)
        for file in [*FILES.values(), MANIFEST, CHECKSUM]:
            (stage / file).replace(root / file)
    return load_bundle(root)


def conditional(fit, x):
    z = x[fit["columns"]]
    dose = [f.dose(z)]
    if fit["full"]:
        dose.append(z.delta_cooling_wind_frac)
    offset = np.column_stack(dose) @ fit["slopes"]
    return np.column_stack([offset + bias + model.predict(z, num_threads=1) for bias, model in fit["trees"]])


def fit_surface(x, y, full):
    probe = x.iloc[:16]
    expected, slopes, trees = f.fit_monotone(x, y, probe, full)
    fit = dict(full=full, columns=trees[0][1].feature_name(), slopes=slopes, trees=trees)
    actual = conditional(pickle.loads(pickle.dumps(fit)), probe)
    np.testing.assert_allclose(actual, expected, atol=1e-10, rtol=0)
    return fit, float(abs(actual - expected).max())


def phase2(d):
    x = f.features(d, "era5")
    ok = d[f.PRIMARY] & np.isfinite(x).all(axis=1) & d.delta_era5_c.notna() & d.precip_06_23.notna()
    fits, errors = {}, {}
    for name in ("M2", "M3"):
        fits[name], errors[name] = fit_surface(x.loc[ok], d.loc[ok, "delta_era5_c"].to_numpy(), name == "M3")
    cases, raw, obs, inputs, _ = f.hourly_sample(d, d[e.DATE].notna())
    hourly = {}
    for state in f.STATES:
        for wind in (False, True):
            take = (cases.state.eq(state) & cases["shift"].eq(wind)).to_numpy()
            if not take.any():
                raise ValueError(f"No hourly cases for {state} shift={wind}")
            p, _ = f.fit_relaxation(wind, raw[take], obs[take], [a[take] for a in inputs])
            hourly[state + ("_frontal" if wind else "_convective")] = dict(
                n=int(take.sum()), beta_pre=p[0], gamma_max=p[1], lambda_per_hr=p[2], delta_frontal_c=p[3]
            )
    return (
        dict(**fits, hourly=hourly),
        dict(rows=int(ok.sum()), hourly=hourly, condition=f.PRIMARY, target="delta_era5_c"),
        errors,
    )


def transform(X, stats):
    return stats["scaler"].transform(np.where(np.isfinite(X), X, stats["median"]))


def scale(X):
    med = np.zeros(X.shape[1])
    ok = np.isfinite(X).any(axis=0)
    med[ok] = np.nanmedian(X[:, ok], axis=0)
    return dict(median=med, scaler=g.StandardScaler().fit(np.where(np.isfinite(X), X, med)))


def score(fit, d, model, lead):
    if fit["columns"] != columns(model, lead) or not d.model.eq(model).all():
        raise ValueError("Wrong model or predictor contract")
    X, _ = g.design(d, fit["columns"], lead)
    Z = transform(X, fit)
    out = {}
    for target, beta in fit["coef"].items():
        raw = Z @ beta[1:] + beta[0]
        if target in g.TARGETS:
            a, b, _ = fit["calibration"][target]
            raw = expit(a * raw + b)
        out[target] = raw
    return out


def fit_fragility(d, model, lead):
    d = d.sort_values([e.DATE, "site"])
    dates = d[e.DATE].drop_duplicates()
    cut = dates.iloc[int(len(dates) * 0.75)]
    early = d[e.DATE].lt(cut - pd.Timedelta(days=7)).to_numpy()
    hold = d[e.DATE].ge(cut).to_numpy()
    fields = columns(model, lead)
    X, _ = g.design(d, fields, lead)
    fit = dict(columns=fields, coef={}, calibration={}, B0={}, **scale(X))
    Z = transform(X, fit)
    np.testing.assert_allclose(Z, g.scaled(X, len(X)), atol=1e-10)
    inner = scale(X[early])
    ze, zh = transform(X[early], inner), transform(X[hold], inner)
    error = 0.0
    for t in (*g.TARGETS, *g.QUANTILES):
        q = g.QUANTILES.get(t)
        field = "delta_era5_c" if q else t
        y = d[field].to_numpy(float)
        ref, beta = g.fit_linear(Z, y, q, Z[:16])
        fit["coef"][t] = beta
        raw = Z[:16] @ beta[1:] + beta[0]
        if q:
            fit["B0"][t] = float(np.quantile(y, q))
        else:
            fit["B0"][t] = d.groupby("state")[field].mean().to_dict()
            cal = (1.0, 0.0, False)
            if np.unique(y[early]).size > 1 and np.unique(y[hold]).size > 1:
                _, prior = g.fit_linear(ze, y[early], None, zh)
                cal = g.platt(zh @ prior[1:] + prior[0], y[hold])
            fit["calibration"][t] = cal
            raw = expit(raw)
        np.testing.assert_allclose(raw, ref, atol=1e-10, rtol=0)
        error = max(error, float(abs(raw - ref).max()))
    return (
        fit,
        dict(
            n=len(d),
            features=fields,
            early_n=int(early.sum()),
            hold_n=int(hold.sum()),
            calibration_start=str(cut.date()),
            calibration=fit["calibration"],
            B0=fit["B0"],
        ),
        error,
    )


def climatology(era):
    daily = e.complete_days(era, e.KEY)
    days = e.daily(daily, daily[["temperature_2m"]].astype(float).round(5))
    lookup = {}
    for site, group in days.groupby("site"):
        doy = pd.to_datetime("2000-" + group[e.DATE].dt.strftime("%m-%d")).dt.dayofyear.to_numpy()
        t = group.tmax_c.to_numpy()
        lookup[site] = np.array([np.quantile(t[(doy - i + 15) % 366 < 31], 0.85) for i in range(1, 367)])
        if not np.isfinite(lookup[site]).all():
            raise ValueError("Missing P85 support")
    return lookup


def phase3(d, era):
    data, _ = g.prepare(d.copy(), False)
    valid = data.dropna(subset=["delta_era5_c", *g.TARGETS, "intermodel_tmax_min", "p85_prior_c"])
    fits, stats, errors = {}, {}, {}
    for model in f.PROVIDERS:
        for lead in f.LEADS:
            rows = valid[valid.model.eq(model) & valid.lead_days.eq(lead)]
            key = f"{model}_D{lead}"
            print("Fitting", key, len(rows), flush=True)
            fits[key], stats[key], errors[key] = fit_fragility(rows, model, lead)
    return dict(models=fits, p85=climatology(era)), stats, errors


def phase4(panel):
    fits, stats = {}, {}
    for (region, label), b in panel[panel.block.isin(n.WINDOWS)].groupby(["region", "block"]):
        fixed, y = n.calendar(b), b.mw.to_numpy()
        early, valid = b.year.lt(2025).to_numpy(), b.year.eq(2025).to_numpy()
        grid = np.linspace(0, 1, 21)
        losses = []
        for w in grid:
            _, X = n.design(b, fixed, w)
            losses.append(np.abs(n.fit(X, y, early).predict(X[valid]) - y[valid]).mean())
        weight = float(grid[np.argmin(losses)])
        t, X = n.design(b, fixed, weight)
        key = region + "_" + label
        fit = n.fit(X, y, np.ones(len(b), dtype=bool))
        stats[key] = dict(
            n=len(b),
            first=str(b.end.min()),
            last=str(b.end.max()),
            inland_weight=weight,
            coastal_weight=1 - weight,
            validation_mae_mw=min(losses),
            train_max_c=t.max(),
        )
        fits[key] = dict(model=fit, **stats[key])
    if len(fits) != 6:
        raise ValueError("Missing regional window")
    return fits, stats


def run(bundle_dir=DEFAULT):
    audit = json.loads((c.HOME / "ingest_manifest.json").read_text())
    source = json.loads((e.RESULTS / "phase1_events_and_trends.json").read_text())["panels"]
    data = {}
    for path in (f.DAILY, f.HOURLY):
        data[path.name] = ingest.digest(path)
        if data[path.name] != source[path.stem]["sha256"]:
            raise ValueError(f"Changed canonical panel {path}")
    meta = {}
    load = n.inputs(meta)
    era, actual = load(n.ERA), n.actuals(load(n.ACTUAL))
    data.update({k: v["sha256"] for k, v in meta["inputs"].items()})
    limit = pd.Timestamp(source[f.DAILY.stem]["last"])
    if (
        audit["status"] != "complete"
        or limit != pd.Timestamp(source[f.HOURLY.stem]["last"])
        or limit != pd.Timestamp(audit.get("panel_end_aest", limit))
    ):
        raise ValueError("Stale panels. Run refresh --force-panels")
    era = era[era[e.DATE] <= limit]
    d = f.panel()
    if d[e.DATE].max() != limit or era.loc[era[e.DATE] == limit].temperature_2m.count() != 24 * len(c.CORE):
        raise ValueError("Incomplete verification day")
    with threadpool_limits(limits=1):
        p2, stats2, err2 = phase2(d)
        p3, stats3, err3 = phase3(d, era)
        p4, stats4 = phase4(n.hourly_through(actual, era, limit))
    details = dict(
        train_date_span=[str(d[e.DATE].min().date()), str(limit.date())],
        era5_first=str(era[e.DATE].min().date()),
        data_sha256=data,
        phase2=stats2,
        phase3=stats3,
        phase4=stats4,
        verification_parity=dict(
            phase2_roundtrip_max_abs=err2,
            phase3_raw_max_abs=err3,
            scope="Numerical fit checks only. No out-of-sample skill claims.",
        ),
        versions=dict(
            python=platform.python_version(),
            sklearn=g.sklearn.__version__,
            lightgbm=f.lgb.__version__,
            numpy=np.__version__,
            pandas=pd.__version__,
        ),
        limitations="M1 all eligible days with purged inner Platt calibration. Phase 2 elevated only. "
        "Nominal previous-run offsets, unverified issue times. Research only.",
    )
    saved = save_bundle(bundle_dir, dict(phase2=p2, phase3=p3, phase4=p4), details)
    print(Path(bundle_dir) / MANIFEST, saved["sha256"])
    return saved["manifest"]
