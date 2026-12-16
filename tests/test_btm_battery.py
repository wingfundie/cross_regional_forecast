from __future__ import annotations

import os
import re
import json
import subprocess
import sys
import numpy as np
import pandas as pd
import pytest

from btm_battery import NEM_REGIONS, ScenarioSpec, estimate_btm
from btm_battery.api import get_demand_response_curve
from btm_battery.fleet import postcode_to_region
from btm_battery.models import CSIRO_AEMO_DIURNAL_PROFILE_24H
from btm_battery.validation import is_interval_ending_evening

DATA_DIR = "data/btm_battery"


def test_postcode_to_region_mapping():
    assert postcode_to_region("2000") == "NSW1"
    assert postcode_to_region("2601") == "NSW1"
    assert postcode_to_region("4000") == "QLD1"
    assert postcode_to_region("3000") == "VIC1"
    assert postcode_to_region("5000") == "SA1"
    assert postcode_to_region("7000") == "TAS1"
    assert postcode_to_region("6000") == "WA"
    assert postcode_to_region("0810") == "NT"


def test_reconciled_fleet_month_end_timing_and_ordering():
    fleet = pd.read_parquet(os.path.join(DATA_DIR, "fleet", "monthly_fleet_by_region.parquet"))
    assert set(fleet["region"].unique()) == set(NEM_REGIONS)
    assert "month_end" in fleet.columns
    assert (fleet["mwh_p10"] <= fleet["mwh_p50"]).all()
    assert (fleet["mwh_p50"] <= fleet["mwh_p90"]).all()
    assert (fleet["mw_p10"] <= fleet["mw_p50"]).all()
    assert (fleet["mw_p50"] <= fleet["mw_p90"]).all()
    assert ((fleet["vpp_share_p50"] + fleet["tou_share"] + fleet["passive_share"] - 1.0).abs() < 1e-3).all()
    # C3 regression check: April 1 00:00 interpolated stock sits near March closing (12.05 GWh), NOT April closing (15.22 GWh)
    p30 = pd.read_parquet(os.path.join(DATA_DIR, "market", "nem_market_30min.parquet"))
    apr1 = p30[p30["time"] == "2026-04-01 00:00:00"]["fleet_mwh_p50"].sum()
    assert 12000.0 <= apr1 <= 12300.0, f"Expected Apr 1 stock near Mar close ~12.05 GWh, got {apr1:.1f} MWh"


def test_aemo_totaldemand_identity_and_zero_seam_gaps():
    # C1 regression check: AEMO demand identity audit passed
    audit = json.load(open(os.path.join(DATA_DIR, "market", "demand_identity_audit.json"), "r", encoding="utf-8"))
    assert audit["p99_abs_err_mw"] <= 0.05
    assert audit["corr_dispload_bdu_load"] > 0.90

    # C5 regression check: zero missing half-hours (incl. 2026-09-01 00:00:00) and zero 5-min nulls
    p30 = pd.read_parquet(os.path.join(DATA_DIR, "market", "nem_market_30min.parquet"))
    assert len(p30[p30["time"] == "2026-09-01 00:00:00"]) == 5
    for r in NEM_REGIONS:
        assert int((p30["region"] == r).sum()) == 56975
    p5 = pd.read_parquet(os.path.join(DATA_DIR, "market", "nem_market_5min_recent.parquet"))
    for c in ["demand", "rrp", "rooftop", "temp_c", "fleet_mw_p50", "fleet_mwh_p50"]:
        assert int(p5[c].isna().sum()) == 0, f"Unexpected nulls in 5-min {c}"


def test_end_date_invariance_regression():
    # C2 regression check: extending end date from 1 day to 7 days MUST produce 0.000 MW change on overlapping intervals
    r1 = estimate_btm("NSW1", "2026-10-12 00:00", "2026-10-12 23:55", resolution="5min")
    r7 = estimate_btm("NSW1", "2026-10-12 00:00", "2026-10-18 23:55", resolution="5min")
    ov = r7.intervals[r7.intervals["time"] <= "2026-10-12 23:55:00"].reset_index(drop=True)
    assert np.allclose(r1.intervals["charge_mw"], ov["charge_mw"], atol=1e-6)
    assert np.allclose(r1.intervals["discharge_mw"], ov["discharge_mw"], atol=1e-6)
    assert np.allclose(r1.intervals["soc_mwh"], ov["soc_mwh"], atol=1e-6)


def test_joint_share_and_boundary_validation():
    # C4 regression check: reject vpp + tou > 1.0, NaN/inf inputs, invalid regions, inverted dates
    with pytest.raises(ValueError):
        ScenarioSpec(name="bad_sum", vpp_share_override=0.80, tou_share_override=0.60).validate()
    with pytest.raises(ValueError):
        estimate_btm("NSW1", "2026-10-12 00:00", "2026-10-12 23:30", scenario=ScenarioSpec(vpp_share_override=0.80, tou_share_override=0.60))
    with pytest.raises(ValueError):
        estimate_btm("WA1", "2026-01-01 00:00", "2026-01-02 00:00")
    with pytest.raises(ValueError):
        estimate_btm("NSW1", "2026-01-02 00:00", "2026-01-01 00:00")
    with pytest.raises(ValueError):
        estimate_btm("NSW1", "2026-01-01 00:00", "2026-01-02 00:00", scenario="2028_projection")  # renamed to fleet_180pct_stress


def test_interval_ending_evening_clock_and_88rte_template():
    # C6 regression check: interval-ending 16:00-21:00 excludes 16:00 and includes 21:00
    ts = pd.Series(pd.date_range("2026-05-01 15:30", "2026-05-01 21:30", freq="30min"))
    mask = is_interval_ending_evening(ts, 16, 21)
    kept = ts[mask].dt.strftime("%H:%M").tolist()
    assert "16:00" not in kept
    assert "16:30" in kept and "21:00" in kept and "21:30" not in kept
    assert len(kept) == 10  # Exact 5 hours

    # C7 regression check: reference diurnal profile obeys exact 88.0% RTE
    pos = CSIRO_AEMO_DIURNAL_PROFILE_24H[CSIRO_AEMO_DIURNAL_PROFILE_24H > 0].sum()
    neg = -CSIRO_AEMO_DIURNAL_PROFILE_24H[CSIRO_AEMO_DIURNAL_PROFILE_24H < 0].sum()
    assert abs((pos / neg) - 0.88) < 1e-4


def test_estimate_btm_invariants_and_incremental_dr_counterfactual():
    res = estimate_btm("NSW1", "2026-10-12 00:00", "2026-10-12 23:55", scenario="baseline", resolution="5min", include_incremental_dr=True)
    iv = res.intervals
    assert len(iv) == 288
    assert (iv["charge_mw"] >= -1e-6).all()
    assert (iv["discharge_mw"] >= -1e-6).all()
    assert (iv["charge_mw"] <= iv["fleet_mw"] + 1e-4).all()
    assert (iv["discharge_mw"] <= iv["fleet_mw"] + 1e-4).all()
    assert (iv["soc_mwh"] <= iv["fleet_mwh"] * 0.95 + 1e-3).all()
    assert np.allclose(iv["net_mw"], iv["passive_net_mw"] + iv["vpp_net_mw"], atol=1e-4)
    assert np.allclose(iv["net_mw"], iv["discharge_mw"] - iv["charge_mw"], atol=1e-4)
    assert res.summary["peak_incremental_dr_mw"] > 50.0

    # Passive-only scenario must yield exactly 0.0 MW VPP and 0.0 MW incremental DR
    pas = estimate_btm("SA1", "2026-01-26 00:00", "2026-01-26 23:30", scenario="passive_only", include_incremental_dr=True)
    assert np.allclose(pas.intervals["vpp_net_mw"], 0.0, atol=1e-6)
    assert np.allclose(pas.intervals["incremental_dr_mw"], 0.0, atol=1e-6)


def test_prr_jan_events_sustained_at_1900_and_predispatch_as_of():
    # C9 regression check: multi-tier VPP sustains 19:00 exports on both 10 Jan NSW and 26 Jan SA
    prr = pd.read_parquet(os.path.join(DATA_DIR, "models", "aemo_prr_jan_event_audit.parquet"))
    m1_prr = prr[prr["model"] == "m1_rule"]
    assert len(m1_prr) == 2
    assert m1_prr["sustained_at_1900"].all()

    # C10 regression check: all archived predispatch vintages satisfy receipt_time < delivery_time
    pdv = pd.read_parquet(os.path.join(DATA_DIR, "market", "predispatch_price_vintages.parquet"))
    assert len(pdv) > 80000
    assert (pdv["receipt_time"] < pdv["delivery_time"]).all()

    # Mode B issue-time MPC runs cleanly via estimate_btm
    mpc_res = estimate_btm("NSW1", "2026-10-12 00:00", "2026-10-12 23:30", model="m2_issue_time_mpc", resolution="30min")
    assert len(mpc_res.intervals) == 48


def test_demand_response_curve_monotone_and_unified():
    dr = get_demand_response_curve("NSW1", month="2026-11")
    assert "incremental_dr_mw" in dr.columns
    assert "vpp_net_mw" in dr.columns
    sub = dr[(dr["hour"] == 18) & (dr["temp_c"] == 38.0) & (dr["soc_frac"] == 0.50)].sort_values("price_aud_mwh")
    assert sub.iloc[-1]["incremental_dr_mw"] > sub.iloc[0]["incremental_dr_mw"]
    # At $80/MWh (baseline counterfactual price), incremental DR is ~0
    s120 = sub[sub["price_aud_mwh"] == 50.0]["incremental_dr_mw"].iloc[0]
    assert abs(s120) < 1e-6


def test_cli_smoke_execution():
    proc = subprocess.run(
        [
            sys.executable, "-m", "btm_battery", "estimate",
            "--region", "NSW1",
            "--start", "2026-10-12 00:00",
            "--end", "2026-10-12 23:30",
            "--resolution", "30min",
            "--incremental-dr",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Model:" in proc.stdout
    assert "peak_incremental_dr_mw" in proc.stdout


def test_offline_html_report_integrity_and_prose_csv_parity():
    report_path = "reports/btm_battery/NEM_BTM_Battery_Fleet_Report.html"
    manifest_path = "reports/btm_battery/manifest.json"
    assert os.path.exists(report_path)
    assert os.path.exists(manifest_path)

    manifest = json.load(open(manifest_path, "r", encoding="utf-8"))
    assert manifest["version"] == "v2.0"
    assert manifest["data_budget"]["within_budget"] is True
    assert manifest["data_budget"]["newly_downloaded_mb"] < 500.0
    assert manifest["data_budget"]["on_disk_btm_cache_mb"] < 4000.0
    assert manifest["offline_check"]["has_external_script_cdn"] is False
    assert manifest["offline_check"]["plotly_inline_embedded"] is True
    assert manifest["offline_check"]["chart_count"] == 10

    html = open(report_path, "r", encoding="utf-8").read()
    body = html[html.find("</head>"):]
    toc_hrefs = re.findall(r'<a href="#([^"]+)">', body)
    ids = set(re.findall(r'id="([^"]+)"', body))
    assert len(toc_hrefs) == 11
    assert [h for h in toc_hrefs if h not in ids] == []

    csv_hrefs = re.findall(r'href="(evidence/[^"]+\.csv)"', body)
    assert len(csv_hrefs) >= 16
    for c in csv_hrefs:
        assert os.path.exists(os.path.join("reports/btm_battery", c))

    # C11 regression check: verify HTML prose matches live CSV evidence values!
    sc = pd.read_csv("reports/btm_battery/evidence/capacity_scaling_test.csv").set_index("region")
    ev_agg = pd.read_csv("reports/btm_battery/evidence/event_aggregation_audit.csv")
    assert f"+{sc.loc['NSW1', 'revised_duck_swing_mw']:.1f} MW (NSW1)" in body
    assert f"{ev_agg.iloc[0]['incremental_dr_mw']:.1f} MW" in body
    assert f"Model: {manifest['selected_model']} | Region: NSW1" in body
