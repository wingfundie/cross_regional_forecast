"""Local forward issues and evidence from ACTUAL_HH, with no implicit promotion."""

from __future__ import annotations
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from .capture import stamp
from .correction import apply_region
from .engine import source_hashes
from .evaluate import checked_evaluation
from .fleet import Scenario
from .jobs import stage, config
from .live import read_snapshot, observed, verify_forecast
from .metrics import statistics
from .sources import actuals
from .storage import (
    DEFAULT,
    REGIONS,
    listing,
    fetch,
    save,
    read,
    key,
    hash_file,
    now,
    atomic,
)
from .vintages import STEP, nem_time


def original_issues(root):
    """One current-schema default forecast per origin, latest on-time revision."""
    records = []
    candidates = {}
    for file in sorted((Path(root) / "forecasts").glob("*/manifest.json")):
        folder = file.parent
        raw = read(file)
        ident = raw["identity"]
        p = nem_time(ident["origin"])
        note = dict(
            forecast=folder.name,
            origin=p,
            input_cutoff=ident["input_cutoff"],
            written_at=raw["written_at"],
            prospective=raw["prospective"],
            snapshot=ident["snapshot"],
            reason="eligible",
        )
        if ident.get("schema") is None:
            note["reason"] = "unversioned prototype excluded"
        else:
            m = verify_forecast(folder)
            if not m["prospective"]:
                note["reason"] = "late replay"
            elif ident["stock_completion"] or ident["scenario"] != asdict(Scenario()):
                note["reason"] = "sensitivity"
            elif ident["protocol"] != config():
                note["reason"] = "different protocol"
            else:
                candidates.setdefault(p, []).append((nem_time(m["written_at"]), folder))
        records.append(note)
    choose = {k: max(items)[1] for k, items in candidates.items()}
    for rec in records:
        if (
            rec["reason"] == "eligible"
            and rec["forecast"] != choose[rec["origin"]].name
        ):
            rec["reason"] = "superseded before start"
    return choose, pd.DataFrame(records)


def verified_shadow(folder):
    folder = Path(folder)
    m = read(folder / "manifest.json")
    if (
        folder.name != key(m["identity"])
        or m["files"].keys() != {"shadow.csv", "lagged_demand.csv"}
        or any(hash_file(folder / k) != v for k, v in m["files"].items())
    ):
        raise ValueError("Corrupt shadow issue")
    ident = m["identity"]
    if nem_time(m["written_at"]) < nem_time(ident["cutoff"]) or m["prospective"] != (
        nem_time(m["written_at"]) <= nem_time(ident["origin"])
        and nem_time(ident["model_ready"]) <= nem_time(ident["cutoff"])
        and ident["physical_prospective"]
    ):
        raise ValueError("Invalid shadow timing")
    return m


def verify_association(shadow, folder):
    """Reject a correction for another physical revision, decision or as-of time."""
    folder = Path(folder)
    ident = shadow["identity"]
    m = verify_forecast(folder)
    if (
        folder.name != ident["physical_issue"]
        or hash_file(folder / "manifest.json") != ident["physical_hash"]
        or m["prospective"] != ident["physical_prospective"]
        or nem_time(m["identity"]["input_cutoff"]) != nem_time(ident["cutoff"])
        or nem_time(m["identity"]["origin"]) != nem_time(ident["origin"])
        or nem_time(m["written_at"]) > nem_time(shadow["written_at"])
    ):
        raise ValueError("Unverified source or timing of shadow")


def read_issue(folder):
    m = verify_forecast(folder)
    d = pd.read_csv(
        Path(folder) / "forecast.csv", parse_dates=["origin", "delivery_end"]
    )
    return d, m


def forecast_slice(folder, region, first=1, last=12):
    """Read a previously solved horizon. Never shorten planning inside the controller."""
    if region not in REGIONS or not 1 <= first <= last <= config()["horizon_steps"]:
        raise ValueError("Unavailable region or lead")
    d, _ = read_issue(folder)
    return d.loc[d.region.eq(region) & d.lead.between(first, last)].copy()


def attach(root, folder):
    """Apply pre-existing demand coefficients to one forecast as a separate artifact."""
    root = Path(root)
    folder = Path(folder)
    with stage(root, "shadow") as result:
        bundle = checked_evaluation(root)
        pred, m = read_issue(folder)
        ident = m["identity"]
        snap = read_snapshot(root, ident["snapshot"])
        if (
            ident["scenario"] != asdict(Scenario())
            or ident["stock_completion"]
            or ident["protocol"] != config()
        ):
            raise ValueError(
                "Only the evaluated default stock and scenario can receive a correction"
            )
        ready = nem_time(ident["input_cutoff"])
        origin = nem_time(ident["origin"])
        model_ready = nem_time(read(bundle / "manifest.json")["completed"])
        signature = dict(
            physical_issue=folder.name,
            physical_hash=hash_file(folder / "manifest.json"),
            physical_prospective=m["prospective"],
            model=bundle.name,
            model_ready=model_ready,
            cutoff=ready,
            origin=origin,
            code=source_hashes("prospective", "correction", "protocol", "live"),
        )
        dest = root / "shadows" / key(signature)
        if (dest / "manifest.json").exists():
            verified_shadow(dest)
            result.update(cached=dest.name)
            return dest
        inputs = [
            r for r in snap["history"] if r["product"] in ("od_day", "demand_actual")
        ]
        actual = observed(root, inputs + [snap["sources"]["demand_actual"]], ready)
        parts = []
        lags = set()
        for region in REGIONS:
            d = (
                pred.loc[pred.region == region]
                .rename(
                    columns=dict(
                        aemo_mw="aemo",
                        temperature_c="temperature",
                        rooftop_mw="rooftop",
                        price_forecast="price",
                    )
                )
                .copy()
            )
            for name, when in (
                ("persistence", pd.DatetimeIndex([origin - STEP] * len(d))),
                ("week", pd.DatetimeIndex(d.delivery_end) - pd.Timedelta(days=7)),
                ("yesterday", pd.DatetimeIndex(d.delivery_end) - pd.Timedelta(days=1)),
            ):
                if (when > ready).any() or not when.isin(actual.index).all():
                    raise ValueError("Missing eligible lagged demand for " + name)
                lags.update(when)
                d[name] = actual[region].loc[when].to_numpy()
            spec = read(bundle / (region + "_coefficients.json"))
            out = apply_region(d, spec, config())
            out["shadow_low_mw"] = out.candidate - out.candidate_radius
            out["shadow_high_mw"] = out.candidate + out.candidate_radius
            out["shadow_adjustment_mw"] = out.candidate - out.aemo
            if not out.demand_mw.eq(out.aemo).all():
                raise ValueError("Baseline changed")
            parts.append(out)
        shadow = pd.concat(parts, ignore_index=True)
        dest.mkdir(parents=True, exist_ok=True)
        audit = actual.loc[sorted(lags)].reset_index()
        files = {}
        for name, d in (("shadow.csv", shadow), ("lagged_demand.csv", audit)):
            atomic(dest / name, d.to_csv(index=False, lineterminator="\n").encode())
            files[name] = hash_file(dest / name)
        written = now()
        current = bool(written <= origin and model_ready <= ready and m["prospective"])
        save(
            dest / "manifest.json",
            dict(
                identity=signature,
                files=files,
                written_at=written,
                prospective=current,
                promoted=False,
            ),
        )
        verified_shadow(dest)
        result.update(shadow=dest.name, prospective=current)
        return dest


def shadow_index(root):
    out = {}
    for p in (Path(root) / "shadows").glob("*/manifest.json"):
        m = verified_shadow(p.parent)
        if m["prospective"]:
            original = m["identity"]["physical_issue"]
            verify_association(m, Path(root) / "forecasts" / original)
            out.setdefault(original, []).append((nem_time(m["written_at"]), p.parent))
    return {k: max(v)[1] for k, v in out.items()}


def load_outcomes(root, desired, *, online=False):
    """Earliest complete ACTUAL_HH release seen locally for each requested end."""
    if not desired:
        return pd.DataFrame(), []
    root = Path(root)
    path = root / "forward_outcomes" / "sources.json"
    cache = read(path) if path.exists() else {}
    if online:
        for url in listing("demand_actual"):
            if stamp(url) in desired and url not in cache:
                cache[url] = fetch(root, "demand_actual", url)
                save(path, cache)
    wanted = [m for u, m in cache.items() if stamp(u) in desired]
    if not wanted:
        return pd.DataFrame(), []
    observations = pd.concat([actuals(root, m) for m in wanted], ignore_index=True)
    present = nem_time(now())
    observations = observations[
        (observations.time <= present)
        & (observations.issued <= present)
        & (observations.receipt <= present)
    ]
    d = observations.dropna(subset=list(REGIONS)).sort_values(
        ["time", "issued", "receipt", "run_id"]
    )
    d = d.drop_duplicates("time", keep="first")
    return d, wanted


def compare(root=DEFAULT, *, online=False, inputs=False):
    """Best on-time default revision only. No recomputation of an issued forecast."""
    root = Path(root)
    with stage(root, "forward_score") as result:
        candidates, audit = original_issues(root)
        if not candidates:
            raise ValueError("No eligible prospective forecasts")
        shadows = shadow_index(root)
        paths = []
        sources = []
        for origin, folder in sorted(candidates.items()):
            shadow = shadows.get(folder.name)
            if shadow:
                df = pd.read_csv(
                    shadow / "shadow.csv", parse_dates=["delivery_end", "origin"]
                )
            else:
                df = read_issue(folder)[0].rename(columns={"aemo_mw": "aemo"})
            if df.duplicated(["region", "delivery_end"]).any():
                raise ValueError("Duplicate forecast key")
            df["forecast_id"] = folder.name
            df["shadow_id"] = shadow.name if shadow else ""
            paths.append(df)
            sources.append(
                [
                    folder.name,
                    hash_file(folder / "manifest.json"),
                    hash_file(shadow / "manifest.json") if shadow else None,
                ]
            )
        all_predictions = pd.concat(paths, ignore_index=True)
        cutoff = nem_time(now()).floor(STEP)
        desired = {t for t in all_predictions.delivery_end if t <= cutoff}
        outcome, metas = load_outcomes(root, desired, online=online)
        if not outcome.empty:
            target = outcome.melt(
                id_vars=["time", "issued", "receipt", "member_hash"],
                value_vars=REGIONS,
                var_name="region",
                value_name="truth",
            ).rename(columns={"time": "delivery_end"})
            data = all_predictions.merge(
                target,
                on=["delivery_end", "region"],
                how="left",
                validate="many_to_one",
            )
        else:
            data = all_predictions.assign(truth=np.nan)
        observed_rows = data[data.truth.notna()].copy()
        summaries = []
        detail = []
        for r in REGIONS:
            g = observed_rows.loc[observed_rows.region == r]
            sched = all_predictions.loc[all_predictions.region == r]
            sh = g[g.shadow_id != ""]
            row = dict(
                region=r,
                origins=sched.origin.nunique(),
                scheduled=len(sched),
                due=int((sched.delivery_end <= cutoff).sum()),
                matched=len(g),
                shadow_rows=len(sh),
                aemo_mae_mw=(g.aemo - g.truth).abs().mean(),
                aemo_bias_mw=(g.aemo - g.truth).mean(),
            )
            if len(sh):
                for method in ("candidate", "baseline", "control", "aemo"):
                    detail.append(dict(region=r, **statistics(sh, method)))
                row.update(
                    shadow_mae_mw=(sh.candidate - sh.truth).abs().mean(),
                    unchanged_matched_mae_mw=(sh.aemo - sh.truth).abs().mean(),
                )
            summaries.append(row)
        additional = {}
        observations = None
        if inputs:
            from . import forward_inputs

            observations = forward_inputs.releases(root, desired, online=online)
            additional = forward_inputs.evaluate(
                root, candidates.values(), cutoff, observations
            )
        signature = dict(
            issues=sources,
            outcomes=metas,
            input_observations=observations,
            asof=cutoff,
            audit=key(audit.to_dict("records")),
            code=source_hashes(
                "prospective",
                "metrics",
                "live",
                "protocol",
                "forward_inputs",
                "capture",
            ),
        )
        dest = root / "forward_scores" / key(signature)
        files = {}
        for f, d in (
            ("issues.csv", audit),
            ("forward.csv", pd.DataFrame(summaries)),
            ("shadow.csv", pd.DataFrame(detail)),
            ("outcomes.csv", outcome),
            ("matched.csv", observed_rows),
            *additional.items(),
        ):
            atomic(dest / f, d.to_csv(index=False, lineterminator="\n").encode())
            files[f] = hash_file(dest / f)
        manifest = dict(
            id=dest.name,
            signature=signature,
            files=files,
            eligible_issues=len(paths),
            scored=len(observed_rows),
            scheduled=len(data),
            promoted=False,
        )
        save(dest / "manifest.json", manifest)
        save(root / "forward_scores/latest.json", manifest)
        result.update(
            eligible_issues=len(paths), matched=len(observed_rows), scheduled=len(data)
        )
        return dest
