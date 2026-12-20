"""Phase 0 foundational tests for the standalone NEM Quarterly Bid Stack Engine (v2.4)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bidstack.config import (
    CONFIG_DIR,
    FLAGSHIP_GENTAILER_FUELS,
    FLAGSHIP_GENTAILERS,
    LOCAL_MOUNTS,
    RRN_PRICE_KNOTS,
    UINT16_MAX_MW,
)
from bidstack.contracts.local_mounts import audit_local_mounts, load_daily_lgc_series
from bidstack.contracts.manifest import DiskBudgetExceededError, DiskGuard
from bidstack.contracts.roster import build_station_roster, export_coal_priors
from bidstack.ingest.compact_d import join_compact_d_offers
from bidstack.ingest.dudetail_mlf import attach_loss_factors, normalize_dudetailsummary
from bidstack.ingest.transform import (
    KNOT_COLS,
    VRE_REGIME_COLS,
    add_nem_time_columns,
    compute_interval_rrn_curves,
    compute_vre_lgc_regimes,
    evaluate_block_completeness,
    pack_uint16_mw,
    project_vre_regimes_to_knots,
    unpack_uint16_mw,
    verify_additive_rollups,
    verify_monotone_and_ceiling,
)


def test_flagship_roster_covers_all_gentailer_coal_hydro_gas_and_all_nem_gas() -> None:
    roster = build_station_roster()
    active = roster[roster["active_in_stage_a"]].sort_values("valid_to").drop_duplicates("DUID", keep="last")

    # Exact 30 reporting buckets across 5 regions
    assert active["reporting_bucket"].nunique() == 30
    assert set(active["region_id"].unique()) == {"NSW1", "QLD1", "VIC1", "SA1", "TAS1"}

    # Strict tree hierarchy: every model_entity maps to exactly 1 reporting_bucket & 1 region_id
    assert (active.groupby("model_entity")["reporting_bucket"].nunique() == 1).all()
    assert (active.groupby("model_entity")["region_id"].nunique() == 1).all()

    # 100% of active NEM gas DUIDs are in flagship cohort (gentailer + non-gentailer)
    gas_active = active[active["fuel"] == "gas"]
    assert len(gas_active) >= 70
    assert (gas_active["cohort_tier"] == "flagship").all()

    # 100% of active gentailer black_coal, brown_coal, hydro, gas DUIDs are in flagship cohort
    gentailer_target = active[
        active["portfolio_resolved"].isin(FLAGSHIP_GENTAILERS)
        & active["fuel"].isin(FLAGSHIP_GENTAILER_FUELS)
    ]
    assert (gentailer_target["cohort_tier"] == "flagship").all()

    # Alinta Braemar 1 (NEWGEN) is resolved to Alinta and included in flagship
    braemar1 = active[active["DUID"].isin(["BRAEMAR1", "BRAEMAR2", "BRAEMAR3"])]
    assert len(braemar1) == 3
    assert (braemar1["portfolio_resolved"] == "Alinta").all()
    assert (braemar1["cohort_tier"] == "flagship").all()

    # Spot-check flagship stations across all 5 gentailers + non-gentailer gas
    flagship_stations = set(active.loc[active["cohort_tier"] == "flagship", "station"].unique())
    for must_have in {
        "ERARING", "BAYSW", "MP", "LOYYANGA", "LOYYB", "YALLOURN",
        "SNOWY1", "MURRAY", "MCKAY", "SHOALHAV", "KIDSPHES",
        "TALLAWAR", "HUNTER", "COLONGRA", "DDPS1", "TORRIS", "BRAEMARA",
        "B2PS", "SWANBANK", "NPPPPS", "TVCCPS",
    }:
        assert must_have in flagship_stations, f"Missing flagship station {must_have}"

    # Pre-Aug-2024 retired units (Liddell, Torrens A3) are excluded from active flagship
    retired = roster[roster["DUID"].isin(["LD01", "LD02", "TORRA3"])]
    assert (retired["cohort_tier"] == "retired_pre_stage_a").all()


def test_coal_priors_reflect_audited_local_contracts(tmp_path: Path) -> None:
    out_csv = tmp_path / "coal_priors.csv"
    df = export_coal_priors(dst_csv=out_csv)
    assert out_csv.exists()
    stanwell_acsa = df[(df["station"] == "STANWELL") & (df["regime_period"].str.contains("ACSA"))]
    assert len(stanwell_acsa) == 1
    assert stanwell_acsa.iloc[0]["export_beta_prior_center"] == pytest.approx(0.0)
    callide = df[df["station"].isin(["CALLIDE", "CALLIDEC"])]
    assert (callide["export_beta_prior_center"] == 0.0).all()


def test_disk_guard_blocks_over_hard_cap(tmp_path: Path) -> None:
    guard = DiskGuard(root=tmp_path, hard_cap_bytes=1_000_000, safety_reserve_bytes=200_000)
    ok = guard.reserve(pending_bytes=500_000, label="small_write")
    assert ok["headroom_bytes"] == 300_000
    with pytest.raises(DiskBudgetExceededError):
        guard.reserve(pending_bytes=850_000, label="too_big")


def test_dudetail_loss_factor_tlf_times_dlf_and_secondary_tlf() -> None:
    raw_dud = pd.DataFrame(
        [
            {
                "DUID": "SOLAR1",
                "REGIONID": "NSW1",
                "START_DATE": "2025/07/01 00:00:00",
                "END_DATE": "2999/12/31 00:00:00",
                "DISPATCHTYPE": "GENERATOR",
                "TRANSMISSIONLOSSFACTOR": 0.90,
                "DISTRIBUTIONLOSSFACTOR": 0.95,
                "SECONDARY_TLF": np.nan,
            },
            {
                "DUID": "BESS1",
                "REGIONID": "SA1",
                "START_DATE": "2025/07/01 00:00:00",
                "END_DATE": "2999/12/31 00:00:00",
                "DISPATCHTYPE": "BIDIRECTIONAL",
                "TRANSMISSIONLOSSFACTOR": 0.96,
                "DISTRIBUTIONLOSSFACTOR": 1.00,
                "SECONDARY_TLF": 1.02,
            },
        ]
    )
    dud = normalize_dudetailsummary(raw_dud)
    offers = pd.DataFrame(
        [
            {"DUID": "SOLAR1", "interval_start": "2026-01-15 12:00:00", "DIRECTION": "GEN"},
            {"DUID": "BESS1", "interval_start": "2026-01-15 12:00:00", "DIRECTION": "GEN"},
            {"DUID": "BESS1", "interval_start": "2026-01-15 12:00:00", "DIRECTION": "LOAD"},
        ]
    )
    out = attach_loss_factors(offers, dud)
    assert out.loc[0, "effective_lf"] == pytest.approx(0.90 * 0.95)
    assert out.loc[1, "effective_lf"] == pytest.approx(0.96)
    assert out.loc[2, "effective_lf"] == pytest.approx(1.02)


def test_rrn_curve_knots_monotonicity_maxavail_cap_and_uint16_rollups() -> None:
    assert 75 in RRN_PRICE_KNOTS
    assert len(RRN_PRICE_KNOTS) == 10

    row = {
        "MAXAVAIL": 150.0,
        "effective_lf": 0.80,  # p_sub=60 -> p_rrn=75.0; p_sub=80 -> p_rrn=100.0; p_sub=300 -> p_rrn=375.0
        "PRICEBAND1": -1000.0, "BANDAVAIL1": 50.0,
        "PRICEBAND2": 60.0,    "BANDAVAIL2": 40.0,
        "PRICEBAND3": 80.0,    "BANDAVAIL3": 40.0,
        "PRICEBAND4": 300.0,   "BANDAVAIL4": 50.0,  # clipped to 20 MW by MaxAvail=150
        **{f"PRICEBAND{i}": 1000.0 + i for i in range(5, 11)},
        **{f"BANDAVAIL{i}": 0.0 for i in range(5, 11)},
    }
    df = pd.DataFrame([row])
    c = compute_interval_rrn_curves(df)
    verify_monotone_and_ceiling(c)

    assert c.loc[0, "offered_mw"] == pytest.approx(150.0)
    assert c.loc[0, "q_neg100"] == pytest.approx(50.0)
    assert c.loc[0, "q_50"] == pytest.approx(50.0)
    assert c.loc[0, "q_75"] == pytest.approx(90.0)    # 60 / 0.80 == 75.0 exact tie included
    assert c.loc[0, "q_100"] == pytest.approx(130.0)  # 80 / 0.80 == 100.0
    assert c.loc[0, "q_300"] == pytest.approx(130.0)  # 300 / 0.80 == 375.0 > 300!
    assert c.loc[0, "tail_gt_300_mw"] == pytest.approx(20.0)
    assert c.loc[0, "bulk_p50_rrn"] == pytest.approx(75.0)
    assert c.loc[0, "bulk_p75_rrn"] == pytest.approx(100.0)

    # uint16 packing guards and high-MW (>16,383.5 MW) regional rollup upcast without overflow
    packed = pack_uint16_mw(np.array([12000.0, 13000.0]))
    assert packed.dtype == np.uint16
    assert float(unpack_uint16_mw(packed).astype(np.float64).sum()) == pytest.approx(25000.0)
    with pytest.raises(OverflowError):
        pack_uint16_mw(np.array([UINT16_MAX_MW + 10.0]))
    with pytest.raises(ValueError):
        pack_uint16_mw(np.array([-1.0]))


def test_dynamic_lgc_vre_regimes_sum_and_coalesce_continuously() -> None:
    # Generator bidding at -40 RRN (matches L=40), -1000 RRN (deep), 0 RRN (zero), +50 RRN (pos)
    df = pd.DataFrame(
        [
            {
                "MAXAVAIL": 200.0,
                "effective_lf": 1.0,
                "PRICEBAND1": -1000.0, "BANDAVAIL1": 30.0,
                "PRICEBAND2": -40.0,   "BANDAVAIL2": 100.0,
                "PRICEBAND3": 0.0,     "BANDAVAIL3": 50.0,
                "PRICEBAND4": 50.0,    "BANDAVAIL4": 20.0,
                **{f"PRICEBAND{i}": 500.0 + i for i in range(5, 11)},
                **{f"BANDAVAIL{i}": 0.0 for i in range(5, 11)},
            }
        ]
    )
    reg = compute_vre_lgc_regimes(df, lgc_price_series=np.array([40.0]))
    assert reg[list(VRE_REGIME_COLS)].sum(axis=1).iloc[0] == pytest.approx(200.0)
    assert reg.loc[0, "vre_mw_deep"] == pytest.approx(30.0)
    assert reg.loc[0, "vre_mw_lgc_pegged"] == pytest.approx(100.0)
    assert reg.loc[0, "vre_mw_zero_floor"] == pytest.approx(50.0)
    assert reg.loc[0, "vre_mw_pos"] == pytest.approx(20.0)

    # Project LGC-pegged MW forward when LGC collapses from $40 -> $5 -> $0
    proj_40 = project_vre_regimes_to_knots(reg, lgc_fwd=40.0, sigma_lgc=0.0)
    proj_05 = project_vre_regimes_to_knots(reg, lgc_fwd=5.0, sigma_lgc=0.0)
    proj_00 = project_vre_regimes_to_knots(reg, lgc_fwd=0.0, sigma_lgc=0.0)
    assert proj_40.loc[0, "q_neg15"] == pytest.approx(130.0)  # deep(30) + lgc@-40(100)
    assert proj_05.loc[0, "q_neg15"] == pytest.approx(30.0)   # lgc moved to -5 > -15
    assert proj_05.loc[0, "q_0"] == pytest.approx(180.0)      # deep(30) + lgc@-5(100) + zero(50)
    assert proj_00.loc[0, "q_0"] == pytest.approx(180.0)      # continuous coalescence at $0


def test_nem_time_blocks_and_compact_4key_join() -> None:
    # Verify interval-ending semantics: 16:00 closes solar trough, 16:05 opens evening peak, 00:00 closes prior day
    ts_df = pd.DataFrame(
        {
            "INTERVAL_DATETIME": [
                "2026-01-15 15:05:00",  # start 15:00 -> B3 solar + inside 15:00-21:00 evening scan!
                "2026-01-15 16:00:00",  # start 15:55 -> B3 solar + inside evening scan
                "2026-01-15 16:05:00",  # start 16:00 -> B4 evening peak
                "2026-01-16 00:00:00",  # start 23:55 -> belongs to 2026-01-15 B5 late evening
            ]
        }
    )
    t = add_nem_time_columns(ts_df)
    assert list(t["block_id"]) == ["B3_solar_trough", "B3_solar_trough", "B4_evening_peak", "B5_late_evening"]
    assert pd.notna(t.loc[0, "evening_hh_start"])
    assert pd.notna(t.loc[1, "evening_hh_start"])
    assert t.loc[3, "calendar_date"] == pd.Timestamp("2026-01-15")

    # Verify 4-key compact _D join matches even when per OFFERDATE != day OFFERDATE, and quarantines duplicate ladders
    day = pd.DataFrame(
        [
            {"DUID": "ER01", "SETTLEMENTDATE": "2026-07-01", "BIDTYPE": "ENERGY", "DIRECTION": "GEN",
             "OFFERDATE": "2026-06-30 12:15:00", **{f"PRICEBAND{i}": float(i * 10) for i in range(1, 11)}},
            {"DUID": "DUP1", "SETTLEMENTDATE": "2026-07-01", "BIDTYPE": "ENERGY", "DIRECTION": "GEN",
             "OFFERDATE": "2026-06-30 12:10:00", **{f"PRICEBAND{i}": float(i * 10) for i in range(1, 11)}},
            {"DUID": "DUP1", "SETTLEMENTDATE": "2026-07-01", "BIDTYPE": "ENERGY", "DIRECTION": "GEN",
             "OFFERDATE": "2026-06-30 12:20:00", **{f"PRICEBAND{i}": float(i * 20) for i in range(1, 11)}},
        ]
    )
    per = pd.DataFrame(
        [
            {"DUID": "ER01", "SETTLEMENTDATE": "2026-07-01", "BIDTYPE": "ENERGY", "DIRECTION": "GEN",
             "OFFERDATE": "2026-07-01 18:30:00", "INTERVAL_DATETIME": "2026-07-01 18:35:00",
             "MAXAVAIL": 700.0, **{f"BANDAVAIL{i}": 70.0 for i in range(1, 11)}},
            {"DUID": "DUP1", "SETTLEMENTDATE": "2026-07-01", "BIDTYPE": "ENERGY", "DIRECTION": "GEN",
             "OFFERDATE": "2026-07-01 18:30:00", "INTERVAL_DATETIME": "2026-07-01 18:35:00",
             "MAXAVAIL": 100.0, **{f"BANDAVAIL{i}": 10.0 for i in range(1, 11)}},
        ]
    )
    joined, audit = join_compact_d_offers(day, per)
    assert len(joined) == 1
    assert joined.iloc[0]["DUID"] == "ER01"
    assert audit["quarantined_multi_ladder_keys"] == 1
    assert audit["rows_with_different_day_vs_per_offerdate"] == 1

    # Verify >=95% tiered block completeness
    comp = evaluate_block_completeness(pd.Series([60, 57, 56]), expected_intervals=60)
    assert list(comp["valid"]) == [True, True, False]
    assert list(comp["partial_flag"]) == [False, True, False]


def test_local_mounts_and_daily_lgc_series() -> None:
    mounts = audit_local_mounts()
    for name in ("unit_registry_csv", "offer_inventory_csv", "lgc_quarterly_csv", "coal_exposure_csv", "q3_2026_sandbox_dir"):
        assert mounts[name]["exists"], f"Missing required local mount: {name}"
    lgc = load_daily_lgc_series()
    assert not lgc["lgc_spot_interp"].isna().any()
    assert (lgc["lgc_spot_interp"] >= 0.0).all()
    # Verify actual local LGC drop from FY24 (~$50) to FY26 (<$10)
    v23 = float(lgc.loc[lgc["calendar_date"] == "2023-10-01", "lgc_spot_interp"].iloc[0])
    v26 = float(lgc.loc[lgc["calendar_date"] == "2026-04-01", "lgc_spot_interp"].iloc[0])
    assert v23 > 45.0
    assert v26 < 10.0


def test_additive_rollup_verifier_handles_large_regions() -> None:
    ent = pd.DataFrame(
        [
            {"region_id": "NSW1", "reporting_bucket": "NSW1_Eraring", "hour_start": "2026-01-15 18:00",
             "maxavail_mw": 15000.0, "offered_mw": 14000.0, **{c: 10000.0 for c in KNOT_COLS}},
            {"region_id": "NSW1", "reporting_bucket": "NSW1_AGL_Coal", "hour_start": "2026-01-15 18:00",
             "maxavail_mw": 12000.0, "offered_mw": 11000.0, **{c: 9000.0 for c in KNOT_COLS}},
        ]
    )
    res = verify_additive_rollups(ent, time_col="hour_start")
    assert res["max_regional_maxavail_mw"] == pytest.approx(27000.0)
    assert res["max_rollup_diff_mw"] == pytest.approx(0.0)
