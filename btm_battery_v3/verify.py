"""Independent verification for v3 sources, predictions, gates and offline output."""

from __future__ import annotations

import base64
from pathlib import Path
from urllib.parse import urlparse
from zipfile import ZipFile

import numpy as np
import pandas as pd
import markdown
from bs4 import BeautifulSoup

from .accounting import TOL
from .archive import load_books
from .correction import apply_region
from .evidence import BATTERY_FIELDS, OUTPUT, checked_evidence, check_windows, tree
from .jobs import config, stage
from .live import build as build_issue
from .live import observed, read_snapshot, verify_forecast
from .metrics import decide, paired_gain, statistics
from .prospective import original_issues, read_issue, shadow_index, verified_shadow
from .sources import actuals
from .protocol import METHODS, assign_partitions
from .storage import DEFAULT, REGIONS, digest, key, hash_file, read, save
from .vintages import STEP, ARCHIVE, MEASURED, decisions, nem_time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_inputs(root):
    archive = read(root / "archive/latest.json")
    require(
        read(root / "archive" / (key(archive) + ".json")) == archive
        and not archive["missing"],
        "Changed archive",
    )
    expected = read(root / "jobs/acquire/sources.json")
    require(
        set((k, v) for k, v in expected["urls"])
        == set((m["product"], m["url"]) for m in archive["sources"]),
        "Acquisition coverage changed",
    )
    for m in archive["sources"]:
        raw = root / "raw/objects" / m["sha256"]
        require(
            m == read(root / "raw/receipts" / (key(m) + ".json"))
            and raw.stat().st_size == m["bytes"]
            and hash_file(raw) == m["sha256"],
            "Corrupt acquisition receipt or file",
        )
    books, obs = load_books(root)
    cfg = config()
    h = cfg["historical"]
    origins = pd.date_range(
        h["history_start"],
        pd.Timestamp(h["last_target"]) - cfg["horizon_steps"] * STEP,
        freq=STEP,
    )
    sel = decisions(books, origins, cfg["horizon_steps"], mode=ARCHIVE, strict=False)
    recorded = pd.read_parquet(root / "coverage/selected_runs.parquet")
    coverage = pd.read_csv(root / "coverage/input_coverage.csv").set_index("product")
    quarantine = {}
    offset = 0
    for name, book in books.items():
        result = sel[name]
        q = recorded.iloc[offset : offset + len(origins)].reset_index(drop=True)
        # Parquet round trips missing string cells as None, while reindexing
        # an in-memory run index produces NaN for an unavailable path.
        pd.testing.assert_frame_equal(
            q[result.index.columns].convert_dtypes(),
            result.index.convert_dtypes(),
            check_dtype=False,
            check_like=True,
            check_freq=False,
        )
        offset += len(origins)
        valid = q.loc[result.ok]
        require(
            (valid.issued <= valid.origin).all()
            and (valid.proxy_ready <= valid.origin).all()
            and valid.first_delivery.eq(valid.origin + STEP).all()
            and valid.last_delivery.eq(
                valid.origin + cfg["horizon_steps"] * STEP
            ).all(),
            "Invalid archival timing or horizon",
        )
        require(
            len(valid) == coverage.loc[name, "matched"]
            and len(book.index) == coverage.loc[name, "runs"],
            "Inconsistent vintage summary",
        )
        require(
            coverage.loc[name, "historic_measured"]
            == book.select(
                origins, cfg["horizon_steps"], mode=MEASURED, strict=False
            ).ok.sum(),
            "Misstated measured coverage",
        )
        quarantine[name] = int(book.index.version.str.startswith("rejected:").sum())
        require(
            not valid.version.str.startswith("rejected:").any(),
            "Rejected bulletin selected",
        )
    require(
        offset == len(recorded) and obs.index.is_unique,
        "Unexpected run or outcome duplicate",
    )
    return dict(
        archives=len(archive["sources"]),
        quarantined=quarantine,
        origins=len(origins),
        targets=len(obs),
    )


def numerical_audit(d):
    names = [c for c in d if c.endswith(("_mw", "_mwh")) or c == "device_violation"]
    values = d[names].to_numpy()
    require(
        len(names) >= 9 and np.isfinite(values).all() and np.abs(values).max() <= TOL,
        "Physical validation outside tolerance",
    )
    return float(np.abs(values).max())


def verify_campaign(paths, evaluation, diag, stress):
    cfg = config()
    schedule = pd.read_parquet(paths / "origins.parquet")
    require(
        np.array_equal(assign_partitions(schedule.index, cfg), schedule.partition),
        "Partitions changed",
    )
    keep = schedule.index[schedule.matched & schedule.partition.eq("evaluation")]
    metrics = pd.read_csv(evaluation / "metrics.csv")
    decisions = pd.read_csv(evaluation / "decisions.csv")
    require(
        len(decisions) == len(REGIONS) * len(cfg["lead_bands"])
        and not decisions.promoted.any()
        and decisions.retained.eq("aemo").all(),
        "Unapproved promotion or missing result",
    )
    residual = numerical_audit(pd.read_csv(diag / "accounting.csv"))
    q = pd.read_csv(diag / "query_invariance.csv")
    require(
        len(q) == len(REGIONS) and q.max_difference.max() <= 1e-9,
        "Query-dependent state",
    )
    cases = pd.read_csv(stress / "sensitivities.csv")
    shock = cases[cases.case == "double_settlement"]
    require(
        set(shock.region) == set(REGIONS) and shock.max_abs_shift_mw.max() <= 1e-9,
        "Settlement-only change affected dispatch",
    )
    rows = 0
    for r in REGIONS:
        a = pd.read_csv(paths / (r + "_physics.csv"))
        require(len(a) == 2 * len(cfg["regimes"]), "Missing physical audit")
        residual = max(residual, numerical_audit(a))
        d = pd.read_parquet(evaluation / (r + "_predictions.parquet"))
        require(
            len(d) == len(keep) * cfg["horizon_steps"]
            and pd.DatetimeIndex(d.origin.unique()).equals(keep)
            and d.partition.eq("evaluation").all(),
            "Lost or duplicated held-out forecast",
        )
        specs = read(evaluation / (r + "_coefficients.json"))
        # Re-run inference from the high-dimensional model paths without
        # labels or previously scored point predictions as inputs.
        source = pd.read_parquet(
            paths / (r + ".parquet"), filters=[("partition", "=", "evaluation")]
        )
        repeat = apply_region(
            source.drop(columns=["truth", "price_actual"]), specs, cfg
        )
        for c in (*METHODS, "candidate", "baseline"):
            for suffix in ("", "_alert", "_radius"):
                np.testing.assert_allclose(
                    d[c + suffix], repeat[c + suffix], atol=1e-8, rtol=1e-12
                )
        np.testing.assert_array_equal(source.truth.to_numpy(), d.truth.to_numpy())
        for band, g in d.groupby("band"):
            records = []
            for method in METHODS:
                tab = metrics[
                    (metrics.region == r)
                    & (metrics.band == band)
                    & (metrics.method == method)
                ]
                require(len(tab) == 1, "Missing metric row")
                m = statistics(g, method)
                records.append(m)
                for k, v in m.items():
                    if k == "method":
                        continue
                    require(
                        np.isclose(
                            tab[k].iat[0], v, rtol=1e-9, atol=1e-9, equal_nan=True
                        ),
                        f"Score mismatch at {r} {band} {method} {k}",
                    )
            opts = specs[band]
            ci = paired_gain(g, opts["baseline"], opts["candidate"], cfg)
            match = g.origin.nunique() / int(schedule.partition.eq("evaluation").sum())
            outcome = decide(records, opts, ci, match, cfg)
            actual = decisions.loc[
                (decisions.region == r) & (decisions.band == band), list(outcome)
            ]
            pd.testing.assert_frame_equal(
                actual.reset_index(drop=True),
                pd.DataFrame([outcome]),
                rtol=1e-10,
                atol=1e-9,
                check_dtype=False,
            )
        rows += len(d)
        del d, source, repeat
    return dict(
        held_out_rows=rows, bands=len(decisions), largest_physics_residual=residual
    )


def replay_shadow(root, folder, snapshot, forecast, issue):
    """Rebuild an issued demand correction from its original coefficients and lag releases."""
    m = verified_shadow(folder)
    ident = m["identity"]
    origin = nem_time(ident["origin"])
    ready = nem_time(ident["cutoff"])
    bundle = root / "evaluation" / ident["model"]
    spec = read(bundle / "manifest.json")
    cfg = issue["identity"]["protocol"]
    require(
        m["prospective"]
        and issue["prospective"]
        and not m["promoted"]
        and bundle.name == spec["id"] == key(spec["signature"])
        and spec["signature"]["config"] == cfg
        and nem_time(spec["completed"]) == nem_time(ident["model_ready"]) <= ready
        and ready
        == nem_time(snapshot["ready_time"])
        == nem_time(issue["identity"]["input_cutoff"])
        and origin == nem_time(issue["identity"]["origin"])
        and ready
        <= nem_time(issue["written_at"])
        <= nem_time(m["written_at"])
        <= origin,
        "Unverified shadow model or issue time",
    )
    sources = [
        x for x in snapshot["history"] if x["product"] in {"od_day", "demand_actual"}
    ]
    actual = observed(root, sources + [snapshot["sources"]["demand_actual"]], ready)
    lagged = pd.read_csv(folder / "lagged_demand.csv", parse_dates=["time"]).set_index(
        "time"
    )
    physical = forecast.rename(
        columns={
            "aemo_mw": "aemo",
            "price_forecast": "price",
            "temperature_c": "temperature",
            "rooftop_mw": "rooftop",
        }
    )
    replay = []
    lags = set()
    for r in REGIONS:
        d = physical[physical.region == r].copy()
        for name, times in (
            ("persistence", [origin - STEP] * len(d)),
            ("week", d.delivery_end - pd.Timedelta(days=7)),
            ("yesterday", d.delivery_end - pd.Timedelta(days=1)),
        ):
            lags.update(times)
            d[name] = actual.loc[times, r].to_numpy()
        file = bundle / (r + "_coefficients.json")
        require(
            hash_file(file) == spec["files"][file.name], "Changed forward coefficients"
        )
        replay.append(apply_region(d, read(file), cfg))
    expected = pd.concat(replay, ignore_index=True)
    expected["shadow_low_mw"] = expected.candidate - expected.candidate_radius
    expected["shadow_high_mw"] = expected.candidate + expected.candidate_radius
    expected["shadow_adjustment_mw"] = expected.candidate - expected.aemo
    stored = pd.read_csv(folder / "shadow.csv", parse_dates=["origin", "delivery_end"])
    pd.testing.assert_frame_equal(
        stored, expected, check_dtype=False, rtol=1e-11, atol=1e-8
    )
    require(lagged.index.equals(pd.DatetimeIndex(sorted(lags))), "Lag set differs")
    lineage = [*REGIONS, "member_hash", "sha256"]
    pd.testing.assert_frame_equal(
        lagged[lineage], actual.loc[sorted(lags), lineage], check_dtype=False
    )
    return stored


def check_forward_pairs(root, selected, score, directory):
    """Check all scored rows against immutable forecasts and the first observed releases."""
    shadows = shadow_index(root)
    sources = []
    predictions = []
    for _, folder in sorted(selected.items()):
        df, m = read_issue(folder)
        shadow = shadows.get(folder.name)
        sources.append(
            [
                folder.name,
                hash_file(folder / "manifest.json"),
                hash_file(shadow / "manifest.json") if shadow else None,
            ]
        )
        if shadow:
            snap = read_snapshot(root, m["identity"]["snapshot"])
            df = replay_shadow(root, shadow, snap, df, m)
        else:
            df = df.rename(columns={"aemo_mw": "aemo"})
        predictions.append(
            df.assign(forecast_id=folder.name, shadow_id=shadow.name if shadow else "")
        )
    require(sources == score["signature"]["issues"], "Stale prospective comparisons")
    due = nem_time(score["signature"]["asof"])
    all_rows = pd.concat(predictions, ignore_index=True)
    require(len(all_rows) == score["scheduled"], "Wrong scheduled count")
    raw = [actuals(root, obj) for obj in score["signature"]["outcomes"]]
    if raw:
        releases = pd.concat(raw, ignore_index=True).dropna(subset=list(REGIONS))
        releases = releases.sort_values(
            ["time", "issued", "receipt", "run_id"]
        ).drop_duplicates("time")
        values = releases.melt(
            id_vars=["time", "member_hash", "issued", "receipt"],
            value_vars=list(REGIONS),
            var_name="region",
            value_name="truth",
        ).rename(columns={"time": "delivery_end"})
        expected = all_rows.merge(
            values, on=["region", "delivery_end"], validate="many_to_one"
        )
        require((expected.delivery_end <= due).all(), "Scored a future observation")
    else:
        expected = all_rows.iloc[:0].assign(truth=np.nan)
    actual = pd.read_csv(
        directory / "matched.csv", parse_dates=["origin", "delivery_end"]
    )
    require(len(actual) == score["scored"] == len(expected), "Unexpected matched count")
    if len(actual):
        for name in ("issued", "receipt"):
            actual[name] = pd.to_datetime(actual[name], format="mixed")
        actual["shadow_id"] = actual.shadow_id.fillna("")
        by = ["origin", "region", "lead"]

        def ordered(d):
            return d.sort_values(by).reset_index(drop=True)

        pd.testing.assert_frame_equal(
            ordered(actual),
            ordered(expected),
            check_dtype=False,
            check_like=True,
            rtol=1e-11,
            atol=1e-8,
        )
    table = pd.read_csv(directory / "forward.csv").set_index("region")
    details = []
    for r in REGIONS:
        issued = all_rows.loc[all_rows.region == r]
        matched = expected.loc[expected.region == r]
        paired = matched.loc[matched.shadow_id != ""]
        result = table.loc[r]
        require(
            result.scheduled == len(issued)
            and result.origins == issued.origin.nunique()
            and result.due == (issued.delivery_end <= due).sum()
            and result.matched == len(matched)
            and result.shadow_rows == len(paired),
            "Forward coverage differs",
        )
        if len(matched):
            err = matched.aemo - matched.truth
            np.testing.assert_allclose(
                [result.aemo_mae_mw, result.aemo_bias_mw],
                [err.abs().mean(), err.mean()],
                atol=1e-8,
            )
        if len(paired):
            np.testing.assert_allclose(
                [result.unchanged_matched_mae_mw, result.shadow_mae_mw],
                [
                    (paired[method] - paired.truth).abs().mean()
                    for method in ("aemo", "candidate")
                ],
                atol=1e-8,
            )
            for method in ("candidate", "baseline", "control", "aemo"):
                details.append(dict(region=r, **statistics(paired, method)))
    if details:
        pd.testing.assert_frame_equal(
            pd.read_csv(directory / "shadow.csv"),
            pd.DataFrame(details),
            check_dtype=False,
            rtol=1e-10,
            atol=1e-8,
        )
    return int(table.shadow_rows.sum())


def verify_live(root):
    selected, audit = original_issues(root)
    raw = set()
    replayed = 0
    for folder in selected.values():
        m = verify_forecast(folder)
        snap = read_snapshot(root, m["identity"]["snapshot"])
        for rec in [
            *snap["history"],
            *snap["sources"].values(),
            *snap["stock"]["sources"].values(),
            *snap.get("fallbacks", []),
        ]:
            f = root / "raw/objects" / rec["sha256"]
            if f.name not in raw:
                require(hash_file(f) == rec["sha256"], "Corrupt measured input")
                raw.add(f.name)
        v = pd.read_csv(folder / "vintages.csv", dtype=str)
        allowed = {
            q["sha256"] for q in [*snap["sources"].values(), *snap.get("fallbacks", [])]
        }
        require(set(v.sha256) <= allowed, "Forecast vintage outside snapshot")
        # Rebuild in memory, never issue again. The stored default must still
        # reproduce after later input receipts and subsequent stock releases.
        df, meta, runs, history, wx = build_issue(root, m["identity"]["snapshot"])
        # The first measured schema predates the optional fallback marker.
        # Its snapshot had no alternate bulletins. All original lineage fields
        # and file hashes must still match.
        if "prior_bulletin" not in v:
            require(
                not snap.get("fallbacks") and not runs.prior_bulletin.any(),
                "A fallback is missing from the original issue lineage",
            )
            runs = runs.drop(columns="prior_bulletin")
        without_code = lambda spec: {k: v for k, v in spec.items() if k != "code"}
        require(
            key(without_code(meta)) == key(without_code(m["identity"])),
            "Physical replay has a different decision or state bridge",
        )
        for name, frame in (
            ("forecast.csv", df),
            ("vintages.csv", runs),
            ("observations.csv", history),
            ("state_weather.csv", wx),
        ):
            require(
                digest(frame.to_csv(index=False, lineterminator="\n").encode())
                == m["files"][name],
                "Physical replay differs from issue " + folder.name + " " + name,
            )
        replayed += len(df)
    for p in (root / "shadows").glob("*/manifest.json"):
        verified_shadow(p.parent)
    score = read(root / "forward_scores/latest.json")
    directory = root / "forward_scores" / score["id"]
    require(
        key(score["signature"]) == directory.name
        and score == read(directory / "manifest.json"),
        "Wrong forward evaluation identity",
    )
    require(
        score["signature"]["audit"] == key(audit.to_dict("records")),
        "New issue after last score",
    )
    for f, sig in score["files"].items():
        require(hash_file(directory / f) == sig, "Changed matched results")
    for meta in score["signature"]["outcomes"]:
        require(
            hash_file(root / meta["raw"]) == meta["sha256"], "Bad forward observation"
        )
    require(
        not score["promoted"] and score["scored"] <= score["scheduled"],
        "Invalid forward assessment",
    )
    pairs = check_forward_pairs(root, selected, score, directory)
    driver_stats = {}
    sources = score["signature"].get("input_observations")
    if sources is not None:
        from .forward_inputs import evaluate

        for meta in sources:
            require(
                read(root / "raw/receipts" / (key(meta) + ".json")) == meta,
                "Unverified input observation receipt",
            )
        data = evaluate(
            root, selected.values(), nem_time(score["signature"]["asof"]), sources
        )
        for name, rows in data.items():
            require(
                digest(rows.to_csv(index=False, lineterminator="\n").encode())
                == score["files"][name],
                "Forward input scores changed " + name,
            )
        scores = data["input_scores.csv"].query("band=='all'")
        require(
            scores.scheduled.sum() == score["scheduled"], "Incomplete input coverage"
        )
        driver_stats = dict(
            price_scored=int(scores.price_rows.sum()),
            pv_scored=int(scores.pv_rows.sum()),
        )
    return dict(
        on_time_issues=len(selected),
        replayed_physical_rows=replayed,
        measured_files=len(raw),
        forward_scored=score["scored"],
        shadow_pairs=pairs,
        **driver_stats,
    )


def verify_report(output=OUTPUT):
    output = Path(output)
    dest, index = checked_evidence(output)
    live = read(dest / "research.json")["forward"]
    if live.get("validation"):
        check = live["validation"]
        plan = read(dest / "forward_check.json")
        require(key(plan) == check["plan"], "Changed forward check specification")
        ledger = pd.read_csv(dest / "forward_origins.csv", parse_dates=["origin"])
        expected = check_windows(plan, ledger, pd.Timestamp(live["last_cutoff"]))
        recorded = pd.read_csv(dest / "forward_check.csv", parse_dates=["origin"])
        pd.testing.assert_frame_equal(
            recorded, expected, rtol=1e-10, atol=1e-9, check_dtype=False
        )
        require(
            check["requested"] == recorded.planned.sum()
            and check["eligible"] == recorded.eligible.sum()
            and check["matched"] == recorded.pairs.sum(),
            "Wrong totals in forward check",
        )
    m = read(output / "manifest.json")
    for name, sig in m["outputs"].items():
        require(hash_file(output / name) == sig, "Changed report artifact " + name)
    for name, sig in m["generator"].items():
        require(
            hash_file(Path(__file__).parent / name) == sig,
            "Changed report generator " + name,
        )
    with ZipFile(output / "evidence.zip") as archive:
        require(
            set(archive.namelist())
            == {"evidence.json", *("evidence/" + k for k in index)},
            "Evidence ZIP inventory differs",
        )
        require(
            digest(archive.read("evidence.json"))
            == hash_file(output / "evidence.json"),
            "Bad ZIP inventory",
        )
        for name, sig in index.items():
            require(
                digest(archive.read("evidence/" + name)) == sig, "ZIP evidence differs"
            )
    doc = BeautifulSoup(
        (output / "index.html").read_text(encoding="utf8"), "html.parser"
    )
    ids = [node.get("id") for node in doc.find_all(id=True)]
    require(len(ids) == len(set(ids)), "Duplicate report anchor")
    for node in doc.select("script[src],link[href],img[src],iframe[src],source[src]"):
        require(
            (node.get("src") or node.get("href")).startswith("data:"),
            "External rendering dependency",
        )
    embedded = set()
    for anchor in doc.select("a[href]"):
        url = anchor.get("href")
        if url.startswith("#"):
            require(url[1:] in ids, "Unresolved section")
        elif url.startswith("data:application/zip;base64,"):
            raw = base64.b64decode(url.partition(",")[2], validate=True)
            require(
                digest(raw) == hash_file(output / "evidence.zip"),
                "Wrong embedded download",
            )
            embedded.add("zip")
        elif url.startswith("data:text/csv;base64,"):
            raw = base64.b64decode(url.partition(",")[2], validate=True)
            require(
                digest(raw) == hash_file(output / "evidence/latest_issue.csv"),
                "Wrong embedded issue",
            )
            embedded.add("csv")
        elif not urlparse(url).scheme:
            require((output / url).exists(), "Missing local report link")
    require(
        embedded == {"zip", "csv"} and len(doc.select(".plotly-graph-div")) == 5,
        "Missing interactive results or archive",
    )
    article = markdown.markdown((output / "REPORT.md").read_text(encoding="utf8"))
    for anchor in BeautifulSoup(article, "html.parser").select("a[href]"):
        url = urlparse(anchor["href"])
        if not url.scheme and url.path:
            require((output / url.path).is_file(), "Missing Markdown link " + url.path)
    return dict(
        evidence_files=len(index),
        charts=len(doc.select(".plotly-graph-div")),
        anchors=len(ids),
    )


def verify_reported_batteries(root, facts, output=OUTPUT):
    """Check the downloadable regional paths against the saved physical issue."""
    source, manifest = read_issue(Path(root) / "forecasts" / facts["forecast_id"])
    require(
        manifest["prospective"] and manifest["written_at"] == facts["written_at"],
        "Reported forecast is late or has a different timestamp",
    )
    paths = pd.read_csv(
        Path(output) / "evidence/latest_issue.csv",
        parse_dates=["origin", "delivery_end"],
    )
    pd.testing.assert_frame_equal(
        paths, source[list(paths)], check_dtype=False, atol=1e-9, rtol=1e-11
    )
    for left, right in (
        (
            paths.detail_charge_mw,
            paths.detail_solar_charge_mw + paths.detail_grid_charge_mw,
        ),
        (paths.vpp_net_mw, paths.detail_discharge_mw - paths.detail_charge_mw),
        (
            paths.detail_vpp_net_mw,
            paths.detail_vpp_discharge_mw - paths.detail_vpp_charge_mw,
        ),
        (paths.vpp_soc_mwh, paths.vpp_soc_frac * paths.detail_fleet_mwh),
        (
            paths.vpp_soc_mwh,
            paths.detail_opening_mwh - paths.vpp_net_mw * 0.5 - paths.detail_loss_mwh,
        ),
        (paths.demand_mw, paths.aemo_mw),
    ):
        np.testing.assert_allclose(left, right, rtol=0, atol=1e-6)
    return len(paths)


def verify_battery_windows(root, facts, output=OUTPUT):
    """Reconcile each retained path with its original issue, including overlaps."""
    count = (facts.get("validation") or {}).get("eligible", 0)
    if not count:
        return 0
    dest = Path(output) / "evidence"
    windows = pd.read_csv(dest / "forward_check.csv", parse_dates=["origin"])
    paths = pd.read_csv(
        dest / "forward_batteries.csv", parse_dates=["origin", "delivery_end"]
    )
    require(
        len(paths) == count
        and not paths.duplicated(["origin", "delivery_end", "region"]).any(),
        "Missing or repeated battery forecasts",
    )
    for slot in windows.loc[windows.eligible > 0].itertuples():
        selected = paths.loc[paths.origin == slot.origin].reset_index(drop=True)
        require(
            len(selected) == slot.eligible
            and selected.period.eq(slot.period).all()
            and selected.forecast_id.eq(slot.forecast_id).all(),
            "Wrong decision in battery evidence",
        )
        original, _ = read_issue(Path(root) / "forecasts" / slot.forecast_id)
        pd.testing.assert_frame_equal(
            selected[list(BATTERY_FIELDS.values())],
            original[list(BATTERY_FIELDS)].rename(columns=BATTERY_FIELDS),
            check_dtype=False,
            atol=1e-9,
            rtol=1e-11,
        )
        np.testing.assert_allclose(
            selected.net_discharge_mw,
            selected.gross_discharge_mw
            - selected.grid_charge_mw
            - selected.solar_charge_mw,
            rtol=0,
            atol=1e-6,
        )
        require(selected.charge_fraction.between(0, 1).all(), "Invalid state of charge")
    return count


def verify_all(root=DEFAULT):
    root = Path(root)
    with stage(root, "verify") as summary:
        summary.update(inputs=verify_inputs(root))
        artifacts = tree(root)
        summary.update(
            campaign=verify_campaign(*artifacts),
            forward=verify_live(root),
            report=verify_report(),
        )
        facts = read(OUTPUT / "evidence/research.json")
        summary["report"]["battery_rows"] = verify_reported_batteries(
            root, facts["forward"]
        )
        summary["report"]["planned_battery_rows"] = verify_battery_windows(
            root, facts["forward"]
        )
        require(
            [
                facts[k]
                for k in ("annual_paths", "annual_evaluation", "diagnostics", "stress")
            ]
            == [p.name for p in artifacts],
            "Different campaign in report",
        )
        require(
            facts["forward"]["score_id"]
            == read(root / "forward_scores/latest.json")["id"],
            "Stale forward table in report",
        )
        save(root / "checks.json", summary)
        return summary
