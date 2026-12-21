"""Issue, replay and forward-scoring contracts using entirely synthetic records."""

import numpy as np
import pandas as pd
import pytest

from btm_battery_v3 import live, prospective
from btm_battery_v3.fleet import Scenario, Stock
from btm_battery_v3.storage import REGIONS, save, key, hash_file
from btm_battery_v3.vintages import STEP, MEASURED, PRODUCTS, Book, Selection

ORIGIN = pd.Timestamp("2026-12-01 10:00")
READY = ORIGIN - pd.Timedelta(minutes=9)


def fake(root, offset=0):
    ready = READY + pd.Timedelta(seconds=offset)
    s = dict(
        ready_time=str(ready),
        anchor=str(ORIGIN - 20 * STEP),
        stock=dict(received=str(ready - STEP)),
    )
    stocks = {
        r: Stock(
            r,
            pd.Timestamp("2026-10-31"),
            np.array(
                [[1000.0, 30.0, 6.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
            ),
            1000.0,
            0.2,
        )
        for r in REGIONS
    }
    past = pd.date_range(ORIGIN - 19 * STEP, periods=20, freq=STEP)
    future = pd.date_range(ORIGIN + STEP, periods=12, freq=STEP)
    sel = {}
    hist = {}
    for product, level in dict(pd=80.0, pv=500.0, weather=24.0, demand=6000.0).items():
        df = pd.DataFrame(
            dict(
                product=[product],
                issued=[ready - STEP],
                receipt=[ready],
                decision_mode=[MEASURED],
                origin=[ORIGIN],
                first_delivery=[future[0]],
                last_delivery=[future[-1]],
            )
        )
        sel[product] = Selection(
            pd.DatetimeIndex([ORIGIN]),
            np.full((1, 12, len(REGIONS)), level),
            df,
            MEASURED,
        )
        hist[product] = np.full((20, len(REGIONS)), level)
    return (
        s,
        stocks,
        (
            past,
            future,
            sel,
            hist,
            {},
            pd.DataFrame({"time": past}),
            pd.DataFrame({"time": past}),
        ),
    )


def setup_issue(root, monkeypatch, *, offset=0, minutes=5, scenario=Scenario()):
    snap, stocks, context = fake(root, offset)
    monkeypatch.setattr(live, "read_snapshot", lambda *a: snap)
    monkeypatch.setattr(live, "prepare", lambda *a: context)
    monkeypatch.setattr(live, "live_stocks", lambda *a, **kw: (stocks, pd.DataFrame()))
    monkeypatch.setattr(live, "now", lambda: ORIGIN - pd.Timedelta(minutes=minutes))
    return live.issue(root, scenario=scenario)


def test_preserves_full_plan_excludes_late_replay_no_double_subtraction(
    tmp_path, monkeypatch
):
    p = setup_issue(tmp_path, monkeypatch)
    d, m = prospective.read_issue(p)
    assert m["prospective"] and len(d) == 60 and d.columns.is_unique
    assert d.aemo_mw.eq(d.demand_mw).all() and d.vpp_demand_reduction_mw.ne(0).any()
    assert all(
        c in d
        for c in [
            "vpp_net_mw",
            "detail_vpp_net_mw",
            "passive_net_mw",
            "detail_passive_net_mw",
        ]
    )
    first = prospective.forecast_slice(p, "VIC1", 2, 4)
    pd.testing.assert_frame_equal(
        first, d.loc[(d.region == "VIC1") & d.lead.between(2, 4)]
    )
    original = hash_file(p / "manifest.json")
    assert setup_issue(tmp_path, monkeypatch, minutes=-5) == p
    assert hash_file(p / "manifest.json") == original
    late = setup_issue(tmp_path, monkeypatch, offset=1, minutes=-5)
    assert p != late and not live.verify_forecast(late)["prospective"]
    picked, log = prospective.original_issues(tmp_path)
    assert list(picked.values()) == [p] and "late replay" in log.reason.to_list()
    with pytest.raises(ValueError):
        prospective.forecast_slice(p, "VIC1", 1, 13)


def test_reissue_and_scenario_do_not_inflate_forward_sample(tmp_path, monkeypatch):
    setup_issue(tmp_path, monkeypatch)
    new = setup_issue(tmp_path, monkeypatch, offset=1, minutes=3)
    setup_issue(
        tmp_path,
        monkeypatch,
        offset=2,
        minutes=1,
        scenario=Scenario(vpp_availability=0.0),
    )
    picked, log = prospective.original_issues(tmp_path)
    assert picked[ORIGIN] == new
    assert set(log.reason) == {"superseded before start", "eligible", "sensitivity"}
    observations = pd.DataFrame(
        {
            "time": [ORIGIN + STEP],
            "issued": [ORIGIN + STEP + pd.Timedelta(seconds=8)],
            "receipt": [ORIGIN + STEP + pd.Timedelta(seconds=20)],
            "member_hash": ["f" * 64],
            **{r: [5900.0] for r in REGIONS},
        }
    )
    monkeypatch.setattr(
        prospective, "load_outcomes", lambda *a, **kw: (observations, [])
    )
    monkeypatch.setattr(
        prospective, "now", lambda: ORIGIN + STEP + pd.Timedelta(minutes=1)
    )
    folder = prospective.compare(tmp_path)
    d = pd.read_csv(folder / "forward.csv")
    assert (
        d.scheduled.sum() == 60
        and d.matched.sum() == 5
        and d.aemo_mae_mw.eq(100.0).all()
    )
    assert not d.shadow_rows.any()


def test_damaged_issue_fails_closed(tmp_path, monkeypatch):
    p = setup_issue(tmp_path, monkeypatch)
    f = p / "forecast.csv"
    f.write_text(f.read_text() + "\n")
    with pytest.raises(ValueError, match="Modified"):
        live.verify_forecast(p)


def test_issue_api_filters_before_selecting_a_revision(tmp_path, monkeypatch):
    from btm_battery_v3.api import issued_btm

    old = setup_issue(tmp_path, monkeypatch, minutes=7)
    new = setup_issue(tmp_path, monkeypatch, offset=1, minutes=3)
    then = issued_btm(
        "SA1", ORIGIN, asof=ORIGIN - pd.Timedelta(minutes=5), root=tmp_path
    )
    latest = issued_btm("SA1", ORIGIN, root=tmp_path)
    assert then.provenance["forecast"] == old.name
    assert latest.provenance["forecast"] == new.name
    assert len(then.intervals) == 12
    with pytest.raises(ValueError, match="on-time forecast"):
        issued_btm("SA1", ORIGIN, asof=ORIGIN - STEP, root=tmp_path)
    with pytest.raises(ValueError, match="on-time shadow"):
        issued_btm("SA1", ORIGIN, include_shadow=True, root=tmp_path)


def test_snapshot_checks_pinned_receipt_before_reading(tmp_path, monkeypatch):
    meta = dict(product="pv", receipt_time=str(ORIGIN), sha256="f" * 64)
    s = dict(
        frozen_v2=dict(received=str(READY - STEP)),
        history=[],
        sources={"pv": meta},
        ready_time=str(READY),
        stock=dict(sources={}),
    )
    path = tmp_path / "live/snapshots" / (key(s) + ".json")
    save(path, s)
    monkeypatch.setattr(live, "freeze", lambda *a: s["frozen_v2"])
    with pytest.raises(ValueError, match="later receipt"):
        live.read_snapshot(tmp_path, path)
    s["ready_time"] = str(ORIGIN)
    save(path, s)
    with pytest.raises(ValueError, match="identity"):
        live.read_snapshot(tmp_path, path)


def test_latest_bulletin_partial_or_future_issue_is_not_spliced(monkeypatch):
    def parse(root, m, h):
        p = m["product"]
        case = m["case"]
        stamp = READY + pd.Timedelta(minutes=[-32, -2, 5][case])
        info = dict(
            product=p,
            issued=stamp,
            receipt=READY,
            proxy_ready=stamp,
            first_end=ORIGIN,
            run_id=str(case),
            source="test",
            version="u",
            raw_issue=str(stamp),
            sha256="f" * 64,
            member_hash="d" * 64,
        )
        x = np.full((1, 13, 5), float(case))
        if case == 1:
            x[0, -1, -1] = np.nan
        return Book(p, pd.DataFrame([info]), x)

    monkeypatch.setattr(live, "parse_book", parse)
    s = dict(
        sources={p: dict(product=p, case=2) for p in PRODUCTS},
        fallbacks=[dict(product=p, case=k) for p in PRODUCTS for k in (0, 1)],
    )
    b = live.available_books(None, s, {}, READY)
    for q in b.values():
        sel = q.select([ORIGIN])
        assert sel.index.run_id.item() == "0" and (sel.values == 0.0).all()


def test_forward_attachments_cannot_backdate_model_bundle(tmp_path):
    d = tmp_path / "shadows"
    ident = dict(
        origin=ORIGIN, cutoff=READY, model_ready=ORIGIN, physical_prospective=True
    )
    p = d / key(ident)
    p.mkdir(parents=True)
    files = {}
    for f in ("lagged_demand.csv", "shadow.csv"):
        (p / f).write_text("sample")
        files[f] = hash_file(p / f)
    m = dict(identity=ident, files=files, written_at=ORIGIN, prospective=True)
    save(p / "manifest.json", m)
    with pytest.raises(ValueError, match="timing"):
        prospective.verified_shadow(p)
    m["prospective"] = False
    save(p / "manifest.json", m)
    assert not prospective.verified_shadow(p)["prospective"]


def test_paired_forward_example_preserves_missing_rows_and_model_identity(
    tmp_path, monkeypatch
):
    from btm_battery_v3.evidence import forward
    from btm_battery_v3.api import issued_btm
    from btm_battery_v3 import verify

    p = setup_issue(tmp_path, monkeypatch)
    q, _ = prospective.read_issue(p)
    pred = q.rename(columns={"aemo_mw": "aemo"})
    for method, delta in (
        ("aemo", 0),
        ("baseline", 0),
        ("candidate", -20),
        ("control", -10),
    ):
        pred[method] = pred.aemo + delta
        pred[method + "_radius"] = 95.0
        pred[method + "_alert"] = False
    pred["candidate_name"] = "passive"
    pred["baseline_name"] = "aemo"
    pred["event_threshold"] = 6500.0
    pred["shadow_low_mw"] = pred.candidate - pred.candidate_radius
    pred["shadow_high_mw"] = pred.candidate + pred.candidate_radius
    pred["shadow_adjustment_mw"] = pred.candidate - pred.aemo
    model_signature = {"example": "unchanged_fit"}
    bundle = tmp_path / "evaluation" / key(model_signature)
    files = {}
    for r in REGIONS:
        file = bundle / (r + "_coefficients.json")
        save(file, dict(region=r))
        files[file.name] = hash_file(file)
    save(bundle / "manifest.json", dict(signature=model_signature, files=files))
    ident = dict(
        physical_issue=p.name,
        physical_prospective=True,
        physical_hash=hash_file(p / "manifest.json"),
        model=bundle.name,
        cutoff=READY,
        origin=ORIGIN,
        model_ready=READY - STEP,
    )
    s = tmp_path / "shadows" / key(ident)
    s.mkdir(parents=True)
    pred.to_csv(s / "shadow.csv", index=False)
    (s / "lagged_demand.csv").write_text("synthetic")
    save(
        s / "manifest.json",
        dict(
            identity=ident,
            prospective=True,
            written_at=ORIGIN - pd.Timedelta(minutes=4),
            files={
                name: hash_file(s / name)
                for name in ("shadow.csv", "lagged_demand.csv")
            },
        ),
    )
    with pytest.raises(ValueError, match="on-time shadow"):
        issued_btm(
            "QLD1",
            ORIGIN,
            include_shadow=True,
            root=tmp_path,
            asof=ORIGIN - pd.Timedelta(minutes=5),
        )
    eligible = issued_btm("QLD1", ORIGIN, include_shadow=True, root=tmp_path)
    assert eligible.intervals.shadow_adjustment_mw.eq(-20).all()
    t = ORIGIN + STEP
    observations = pd.DataFrame(
        [
            dict(
                time=t,
                issued=t + pd.Timedelta(seconds=12),
                receipt=t + pd.Timedelta(seconds=50),
                member_hash="a" * 64,
                run_id="original",
                **{r: 5900.0 for r in REGIONS}
            )
        ]
    )
    monkeypatch.setattr(prospective, "now", lambda: t + pd.Timedelta(minutes=1))
    monkeypatch.setattr(
        prospective,
        "load_outcomes",
        lambda *a, **kw: (observations, [{"run_id": "original"}]),
    )
    folder = prospective.compare(tmp_path)
    dest = tmp_path / "evidence"
    dest.mkdir()
    result = forward(tmp_path, dest)
    example = pd.read_csv(dest / "forward_example.csv")
    assert len(example) == 60 and example.actual_mw.count() == 5
    assert result["shadow"]["model"] == bundle.name
    by_origin = pd.read_csv(dest / "forward_origins.csv")
    assert by_origin.paired.item() == 5 and by_origin.due.item() == 5
    assert by_origin.coefficients.item() == key(
        {r: files[r + "_coefficients.json"] for r in REGIONS}
    )
    assert result["shadow"]["pairs"] == result["shadow"]["example_matches"] == 5
    assert (
        result["shadow"]["aemo_mae_mw"] == 100
        and result["shadow"]["shadow_mae_mw"] == 80
    )
    monkeypatch.setattr(verify, "replay_shadow", lambda *args: pred)
    monkeypatch.setattr(verify, "read_snapshot", lambda *args: None)
    monkeypatch.setattr(verify, "actuals", lambda *args: observations)
    manifest = verify.read(folder / "manifest.json")
    assert verify.check_forward_pairs(tmp_path, {ORIGIN: p}, manifest, folder) == 5
    observations.loc[0, "SA1"] += 1
    with pytest.raises(AssertionError):
        verify.check_forward_pairs(tmp_path, {ORIGIN: p}, manifest, folder)


def test_response_curve_excludes_training_and_reports_sparse_support(
    tmp_path, monkeypatch
):
    from btm_battery_v3 import api

    d = pd.DataFrame(
        dict(
            partition=["train", "evaluation", "evaluation", "evaluation"],
            origin=[ORIGIN - STEP, ORIGIN, ORIGIN + STEP, ORIGIN + STEP],
            delivery_end=[ORIGIN, ORIGIN + STEP, ORIGIN + 2 * STEP, ORIGIN + 4 * STEP],
            price=[500.0, -30.0, 300.0, 300.0],
            lead=[1, 1, 1, 3],
            detail_vpp_soc_start_frac=[0.3, 0.0, 1.0, 0.8],
            detail_vpp_net_mw=[200.0, -15.0, 40.0, 22.0],
            detail_incremental_dr_mw=[100.0, 0.0, 40.0, 10.0],
            vpp_demand_reduction_mw=[300.0, -50.0, 90.0, 75.0],
        )
    )
    d.to_parquet(tmp_path / "SA1.parquet", index=False)
    monkeypatch.setattr(api, "checked_paths", lambda root: tmp_path)
    result = api.demand_response_curve("SA1", root=tmp_path)
    assert result.intervals.rows.sum() == 3 and result.intervals.deliveries.sum() == 3
    assert set(result.intervals.band) == {"01-02", "03-06"}
    assert result.intervals.enrolled_net_mw.max() == 40
    assert result.provenance["classification"] == "archive_proxy"
