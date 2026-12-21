"""Prospective price and PV releases are outcomes only."""

import numpy as np
import pandas as pd
import pytest

from btm_battery_v3 import forward_inputs as audit
from btm_battery_v3.evidence import import_ranges, check_windows
from btm_battery_v3.storage import REGIONS
from btm_battery_v3.vintages import FIVE, STEP


T = pd.Timestamp("2026-12-01 00:00")


def release(t, product="dispatch", *, revision=0, missing=False):
    stamp = t + (STEP if product == "pv_actual" else pd.Timedelta(0))
    pub = stamp + pd.Timedelta(seconds=revision)
    return dict(
        product=product,
        url=f"https://example.test/PUBLIC_TEST_{stamp:%Y%m%d%H%M}_{revision}.zip",
        issued=pub,
        receipt=pub + pd.Timedelta(seconds=5),
        time=t,
        run_id=str(revision),
        **{r: np.nan if missing and r == "SA1" else 300.0 + revision for r in REGIONS},
    )


def forecasts():
    return pd.DataFrame(
        [
            dict(
                origin=T - STEP,
                region=r,
                delivery_end=T + (n - 1) * STEP,
                lead=n,
                price_forecast=350.0,
                rooftop_mw=302.0,
                detail_vpp_mw=100.0,
                detail_vpp_discharge_mw=30.0,
            )
            for r in REGIONS
            for n in [1, 2, 3]
        ]
    )


def test_input_outcomes_require_six_complete_ticks_and_use_first_release(monkeypatch):
    monkeypatch.setattr(audit, "now", lambda: T + 3 * STEP)
    monkeypatch.setattr(audit, "actuals", lambda root, meta: pd.DataFrame([meta]))
    ends = {T, T + STEP}
    keys = audit.target_keys(ends)
    assert keys["pv_actual"] == {T + STEP, T + 2 * STEP}
    assert min(keys["dispatch"]) == T - 5 * FIVE and max(keys["dispatch"]) == T + STEP
    records = [release(x, missing=x == T + FIVE) for x in keys["dispatch"]]
    records.extend([release(T, revision=18), release(T, "pv_actual")])
    panel, raw = audit.measured_panel(None, records, ends)
    assert len(raw) == 12
    first = panel[panel.delivery_end == T]
    rest = panel[panel.delivery_end != T]
    assert (
        len(first) == 5
        and first.actual_price.eq(300.0).all()
        and first.actual_solar.eq(300.0).all()
    )
    assert rest.native_ticks.eq(5).all() and rest.actual_price.isna().all()
    assert rest.actual_solar.isna().all()
    table = audit.score(forecasts(), panel, T + STEP).query("band=='all'")
    assert len(table) == 5 and table.due.eq(2).all() and table.scheduled.eq(3).all()
    assert table.price_mae_aud_mwh.eq(50.0).all() and table.hits.eq(1).all()
    assert table.incomplete_prices.eq(1).all() and table.pv_active_mae_mw.eq(2.0).all()


def test_late_releases_and_wrong_dates_cannot_enter_the_panel(monkeypatch):
    monkeypatch.setattr(audit, "now", lambda: T + STEP)
    monkeypatch.setattr(audit, "actuals", lambda root, meta: pd.DataFrame([meta]))
    with pytest.raises(ValueError, match="Invalid outcome grid"):
        audit.measured_panel(None, [], {T + 2 * STEP})
    with pytest.raises(ValueError, match="Unrequested"):
        audit.measured_panel(None, [release(T - STEP)], {T})
    with pytest.raises(ValueError, match="wrong date"):
        audit.measured_panel(None, [release(T, revision=2080)], {T})
    panel, raw = audit.measured_panel(None, [], set())
    assert panel.empty and raw.empty
    table = audit.score(forecasts(), panel, T - STEP)
    assert not table.due.any() and table.price_mae_aud_mwh.isna().all()
    assert table.pv_active_mae_mw.isna().all()


def test_pv_active_subset_keeps_forecast_or_observed_production():
    panel = pd.DataFrame(
        [
            dict(
                region=r,
                delivery_end=t,
                actual_price=21.0,
                actual_solar=0.0 if t != T else 3.0,
            )
            for r in REGIONS
            for t in (T, T + STEP, T + 2 * STEP)
        ]
    )
    pred = forecasts()
    pred["rooftop_mw"] = np.where(pred.lead == 2, 5.0, 0.0)
    scores = audit.score(pred, panel, T + 2 * STEP).query("band=='all'")
    assert scores.pv_rows.eq(3).all() and scores.pv_active_rows.eq(2).all()
    assert scores.pv_active_mae_mw.eq(4.0).all() and np.allclose(
        scores.pv_mae_mw, 8 / 3
    )
    assert scores.false_alerts.eq(3).all() and scores.recall.isna().all()


def test_rounded_reference_does_not_identify_an_exact_counterfactual():
    regional = pd.DataFrame(
        [
            dict(
                region=r,
                study="Q3",
                model="passive",
                proxy_units=10.0,
                no_battery_signed_kw=1.0,
                with_battery_signed_kw=0.26,
            )
            for r in REGIONS
        ]
    )
    reference = pd.DataFrame(
        [
            dict(
                study="Q3",
                model="passive",
                weighted_gap_kw=0.74,
                weighted_percent=74,
                reference_percent=74,
                reference_kw=0.7,
            )
        ]
    )
    d = import_ranges(regional, reference).iloc[0]
    assert d.pv_low_kw == pytest.approx(0.65 / 0.745)
    assert d.battery_high_kw == pytest.approx(0.75 / 0.735 - 0.75)
    assert d.battery_low_kw < d.model_battery_kw < d.battery_high_kw
    with pytest.raises(ValueError, match="Unreconciled"):
        import_ranges(regional, reference.assign(weighted_percent=80))


def test_named_windows_keep_misses_and_exclude_other_fits():
    plan = dict(
        declared_nem=T - STEP,
        regions=list(REGIONS),
        leads=12,
        model="A",
        coefficients="beta",
        protocol="frozen",
        physical_code="physical",
        correction_code="correction",
        conditions=[dict(period=str(n), origin=T + n * STEP) for n in (1, 3, 5, 7)],
    )
    issue = dict(
        origin=T + STEP,
        model="A",
        coefficients="beta",
        protocol="frozen",
        code="physical",
        correction_code="correction",
        scheduled=60,
        due=25,
        paired=25,
        input_cutoff=T,
        written_at=T + FIVE,
        shadow_written=T + 2 * FIVE,
        forecast_id="forecast",
        shadow_id="shadow",
        mean_nem_rooftop_mw=0.0,
        mean_nem_passive_mw=1.0,
        mean_nem_tariff_mw=2.0,
        mean_nem_vpp_mw=3.0,
        aemo_mae_mw=12.0,
        control_mae_mw=12.0,
        candidate_mae_mw=15.0,
        interval_coverage=0.8,
    )
    wrong = {**issue, "origin": T + 3 * STEP, "model": "B"}
    substitute = {**issue, "origin": T + 4 * STEP}
    ledger = pd.DataFrame([issue, wrong, substitute])
    d = check_windows(plan, ledger, T + 6 * STEP)
    assert d.planned.sum() == 240 and d.eligible.sum() == 60 and d.pairs.sum() == 25
    assert d.state.tolist() == [
        "Waiting for observations",
        "Ineligible",
        "Missed",
        "Pending",
    ]
    updated = ledger.copy()
    updated.loc[0, ["due", "paired"]] = 60
    assert check_windows(plan, updated, T + 13 * STEP).state.iloc[0] == "Complete"
    with pytest.raises(ValueError, match="Repeated"):
        check_windows(plan, pd.concat([ledger, ledger]), T + 6 * STEP)
    with pytest.raises(ValueError, match="Invalid forward"):
        check_windows(dict(plan, declared_nem=T + 2 * STEP), ledger, T + 6 * STEP)
