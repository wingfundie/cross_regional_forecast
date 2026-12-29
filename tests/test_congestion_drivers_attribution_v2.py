"""Verification and regression tests for Flagship v2:
NEM Interconnector Congestion Drivers & SRA Attribution (v2).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / "reports" / "nem_congestion_drivers_and_attribution_v2"
EV = REP / "evidence"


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
