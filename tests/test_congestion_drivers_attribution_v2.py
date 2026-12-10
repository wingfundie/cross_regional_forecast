"""Verification and regression tests for Flagship v2:
NEM Interconnector Congestion Drivers & SRA Attribution (v2).
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / "reports" / "nem_congestion_drivers_and_attribution_v2"
EV = REP / "evidence"


def test_v2_deliverables_and_manifest_exist():
    html = REP / "NEM_Congestion_Drivers_and_SRA_Attribution_v2.html"
    md = REP / "NEM_Congestion_Drivers_and_SRA_Attribution_v2.md"
    manifest_p = REP / "report_manifest.json"
    assert html.is_file(), "Named Flagship v2 HTML missing"
    assert md.is_file(), "Named Flagship v2 Markdown missing"
    assert manifest_p.is_file(), "report_manifest.json missing"
    assert not (REP / "report.html").exists(), "Must not emit generic report.html"
    assert not (REP / "research_report.md").exists(), "Must not emit generic research_report.md"

    # File size budget: < 8 MB offline HTML
    assert html.stat().st_size < 8 * 1024 * 1024, f"HTML exceeds 8 MB: {html.stat().st_size}"

    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    assert manifest["output"] == "NEM_Congestion_Drivers_and_SRA_Attribution_v2.html"
    assert manifest["companion_markdown"] == "NEM_Congestion_Drivers_and_SRA_Attribution_v2.md"
    assert manifest["inline_plotly_exhibits"] == 14
    assert manifest["katex_formulas"] >= 12
    assert manifest["replay_episodes"] >= 16


def test_u1_binding_repair_and_exact_reconciliation():
    cov = pd.read_csv(EV / "v2_coverage_summary.csv")
    assert len(cov) == 12
    # Every route must have < 5% unknown (v1 was up to 93.5%)
    assert (cov["v2_unknown_pct"] < 5.0).all()
    overall_unk = 100.0 * cov["v2_unknown"].sum() / cov["n_intervals"].sum()
    assert overall_unk < 0.5, f"Overall unknown too high: {overall_unk:.2f}%"
    # Zero ambiguous slack duals across all 2.3M rows
    assert int(cov["v2_slack_mv_false_pos"].sum()) == 0

    # Exact A$0.01 reconciliation across all 152 direction-quarters
    rec = pd.read_csv(EV / "v2_quarterly_reconciliation.csv")
    assert len(rec) == 152
    max_diff = float(rec[["pos_diff_aud", "neg_diff_aud", "signed_diff_aud"]].max().max())
    assert max_diff <= 0.01, f"Reconciliation error exceeded A$0.01: {max_diff}"

    # Zero residual unknown positive cash on regulated SRA directions during physical coverage window
    pc = pd.read_csv(EV / "v2_period_cash_waterfall.csv")
    cov_reg = pc[
        pc["era"].str.startswith("Physical")
        & pc["direction"].isin(["QLDNSW", "NSWQLD", "VICNSW", "NSWVIC", "VICSA", "SAVIC"])
        & (pc["border_state"] == "Residual Unknown")
    ]
    assert float(cov_reg["positive_cash"].sum()) == pytest.approx(0.0, abs=1.0)


def test_u2_u3_u5_cross_regional_driver_engine():
    inland = pd.read_csv(EV / "v2_inland_solar_audit.csv").iloc[0]
    assert int(inland["v2_broad12_observed_midday_hours"]) > 4000

    dm = pd.read_csv(EV / "v2_cross_regional_driver_matrix.csv")
    assert len(dm) == 120, f"Expected 10 drivers x 12 routes = 120 rows, got {len(dm)}"
    assert dm["replicated_any"].sum() >= 30, "Expected strong out-of-sample replication across routes"
    assert float(dm["match_rate_pct"].median()) >= 60.0
    assert float(dm["max_smd"].median()) <= 0.15

    shap = pd.read_csv(EV / "v2_shapley_dominance.csv")
    assert len(shap) == 24  # 12 routes x 2 targets
    jr = pd.read_csv(EV / "v2_joint_regime_surfaces.csv")
    assert jr["surface"].nunique() == 3


def test_u7_sra_bid_stacks_and_replay_episodes():
    ss = pd.read_csv(EV / "v2_sra_bid_summary.csv")
    assert len(ss) >= 6
    assert int(ss["total_bid_rows"].sum()) > 150000

    replays = json.loads((EV / "event_replays.json").read_text(encoding="utf-8"))
    assert len(replays) >= 16
    borders_present = {r["border"] for r in replays}
    assert borders_present == {"Northern Border", "Central Spine", "Southern Ring", "Bass Strait"}
    for ep in replays:
        assert len(ep["timestamps"]) >= 40
        assert len(ep["flow"]) == len(ep["timestamps"])
        assert len(ep["spread"]) == len(ep["timestamps"])

def test_report_preserves_partial_cash_and_outcome_specific_gates():
    cash = pd.read_csv(EV / "v2_period_cash_waterfall.csv")
    partial = cash.loc[cash.border_state.eq("Incomplete Border"), "positive_cash"]
    assert partial.sum() == pytest.approx(2156316.98888, abs=.01)
    dm = pd.read_csv(EV / "v2_cross_regional_driver_matrix.csv")
    flags = dm[["replicated_binding", "replicated_flow", "replicated_spread", "replicated_cash"]]
    assert dm.replicated_any.equals(flags.any(axis=1))
    balanced = pd.Series(True, index=dm.index)
    for prefix in ("", "disc_", "repl_"):
        balanced &= (dm[prefix + "max_smd"].le(.15) & dm[prefix + "match_rate_pct"].ge(50)
                     & dm[prefix + "n_matched"].ge(40))
    assert balanced.equals(dm.balance_ok)
    assert (balanced | ~dm.replicated_any).all()
    solar = pd.read_csv(EV / "v2_solar_sensitivity.csv").query("sample == 'replication'")
    assert len(solar) == 3
    assert solar.bind_pp.gt(0).all() and solar.max_smd.gt(.15).all()
