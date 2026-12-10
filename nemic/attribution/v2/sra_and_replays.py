"""U4, U6, U7 & Curated 5-Minute Event Replay Lab:
- Full aggregation of all 21 local SRA auction bid-stack parquets (215,908 bid rows)
- Cross-report audited evidence consolidation (Congestion Drivers, Constraint Atlas v2,
  Outage Risk Handbook v2, Valuation v3, PEC v2, and non-duplicate legacy v1 insights)
- Extraction of 20 real dated 5-minute replay episodes across all 4 shared borders.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from nemic.attribution.v2 import (
    ASSET_TO_BORDER,
    COVERAGE_MONTHS,
    DATA_V1_CORRIDORS,
    DATA_VALUATION_BIDS,
    DIR_META,
    ROOT,
)
from nemic.attribution.v2.binding_repair import repair_month_directional


IC_FROM_TO_DIR = {
    ("NSW1-QLD1", "NSW1"): "NSWQLD",
    ("NSW1-QLD1", "QLD1"): "QLDNSW",
    ("VIC1-NSW1", "VIC1"): "VICNSW",
    ("VIC1-NSW1", "NSW1"): "NSWVIC",
    ("V-SA", "VIC1"): "VICSA",
    ("V-SA", "SA1"): "SAVIC",
    ("T-V-MNSP1", "TAS1"): "TASVIC",
    ("T-V-MNSP1", "VIC1"): "VICTAS",
}


def _weighted_quantile(values: np.ndarray, weights: np.ndarray, q: float) -> float:
    mask = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not mask.any():
        return float("nan")
    v = values[mask]
    w = weights[mask]
    order = np.argsort(v)
    v = v[order]
    w = w[order]
    cdf = np.cumsum(w) / np.sum(w)
    return float(np.interp(q, cdf, v))


def aggregate_sra_bid_stacks() -> dict[str, pd.DataFrame]:
    """Process all local RESIDUE_PRICE_FUNDS_BID parquets and join with auction_panel.csv."""
    files = sorted(DATA_VALUATION_BIDS.glob("*.parquet"))
    frames = []
    for fp in files:
        df = pd.read_parquet(
            fp,
            columns=["CONTRACTID", "INTERCONNECTORID", "FROMREGIONID", "UNITS", "BIDPRICE", "LINKEDBIDFLAG", "AUCTIONID", "LASTCHANGED"],
        )
        frames.append(df)
    raw = pd.concat(frames, ignore_index=True)
    source_rows = len(raw)
    raw["UNITS"] = pd.to_numeric(raw["UNITS"], errors="coerce")
    raw["BIDPRICE"] = pd.to_numeric(raw["BIDPRICE"], errors="coerce")
    raw = raw.drop_duplicates(
        ["AUCTIONID", "CONTRACTID", "INTERCONNECTORID", "FROMREGIONID", "LINKEDBIDFLAG", "UNITS", "BIDPRICE"]
    ).copy()
    raw["direction"] = [
        IC_FROM_TO_DIR.get((ic, fr), "OTHER")
        for ic, fr in zip(raw["INTERCONNECTORID"], raw["FROMREGIONID"])
    ]
    raw = raw[raw["direction"] != "OTHER"].copy()

    # Parse quarter & tranche from CONTRACTID (e.g. C2024Q4T12)
    m_q = raw["CONTRACTID"].astype(str).str.extract(r"C(\d{4}Q[1-4])T(\d+)")
    raw["quarter"] = m_q[0]
    raw["tranche"] = pd.to_numeric(m_q[1], errors="coerce")

    # Tranche-level bid-stack summary
    tranche_rows = []
    for (direction, quarter, auction_id, contract_id), g in raw.groupby(
        ["direction", "quarter", "AUCTIONID", "CONTRACTID"], dropna=False
    ):
        v = g["BIDPRICE"].to_numpy()
        w = g["UNITS"].to_numpy()
        tranche = int(g["tranche"].iloc[0]) if pd.notna(g["tranche"].iloc[0]) else -1
        tranche_rows.append(
            {
                "direction": direction,
                "quarter": quarter,
                "auction_id": auction_id,
                "contract_id": contract_id,
                "tranche": tranche,
                "bid_rows": int(len(g)),
                "total_units_bid": float(np.nansum(w)),
                "mw_weighted_bid_mean": float(np.nansum(v * w) / max(np.nansum(w), 1.0)),
                "bid_p25": _weighted_quantile(v, w, 0.25),
                "bid_p50": _weighted_quantile(v, w, 0.50),
                "bid_p75": _weighted_quantile(v, w, 0.75),
                "bid_p90": _weighted_quantile(v, w, 0.90),
                "bid_max": float(np.nanmax(v)) if len(v) else np.nan,
            }
        )
    tranche_df = pd.DataFrame(tranche_rows)

    # Join with Valuation v3 auction_panel.csv (exact clearing price per tranche) + sra_ledger_quarterly.csv (realised payout/unit)
    ap_path = ROOT / "reports" / "interregional_valuation_research_v3" / "evidence" / "auction_panel.csv"
    ap = pd.read_csv(
        ap_path,
        usecols=["direction", "AUCTIONID", "CONTRACTID", "delivery_quarter", "quarters_ahead", "horizon", "UNITSOFFERED", "UNITSSOLD", "CLEARINGPRICE"],
    ).rename(
        columns={
            "AUCTIONID": "auction_id",
            "CONTRACTID": "contract_id",
            "delivery_quarter": "panel_quarter",
            "UNITSOFFERED": "units_offered",
            "UNITSSOLD": "units_sold",
            "CLEARINGPRICE": "clearing_price",
        }
    )
    ap = ap.drop_duplicates(["direction", "auction_id", "contract_id"], keep="last")

    sl_path = ROOT / "reports" / "interregional_valuation_research_v3" / "evidence" / "sra_ledger_quarterly.csv"
    sl = pd.read_csv(sl_path)
    sl = sl[sl["variant"] == "settled"][["direction", "quarter", "per_unit"]].drop_duplicates(["direction", "quarter"], keep="last")
    sl = sl.rename(columns={"per_unit": "realised_payout"})

    merged = tranche_df.merge(ap, on=["direction", "auction_id", "contract_id"], how="left")
    merged["quarter"] = merged["quarter"].fillna(merged["panel_quarter"])
    merged = merged.merge(sl, on=["direction", "quarter"], how="left")
    merged["bid_to_offer"] = np.where(
        merged["units_offered"].fillna(0) > 0, merged["total_units_bid"] / merged["units_offered"], np.nan
    )
    merged["p90_to_clearing"] = np.where(
        merged["clearing_price"].fillna(0) > 10.0, merged["bid_p90"] / merged["clearing_price"], np.nan
    )
    merged["p50_to_clearing"] = np.where(
        merged["clearing_price"].fillna(0) > 10.0, merged["bid_p50"] / merged["clearing_price"], np.nan
    )
    merged["is_2022_crisis"] = merged["quarter"].isin(["2022Q2", "2022Q3"])

    # Direction-level summary
    dir_rows = []
    for direction, g in merged.groupby("direction"):
        g_all = g.dropna(subset=["clearing_price", "realised_payout"])
        g_ex22 = g_all[~g_all["is_2022_crisis"]]
        g_22 = g_all[g_all["is_2022_crisis"]]
        dir_rows.append(
            {
                "border": DIR_META[direction][3] if direction in DIR_META else "",
                "direction": direction,
                "auctions_covered": int(g["auction_id"].nunique()),
                "contracts_covered": int(g["contract_id"].nunique()),
                "total_bid_rows": int(g["bid_rows"].sum()),
                "mean_units_bid_per_tranche": round(float(g["total_units_bid"].mean()), 1),
                "median_bid_p50_aud": round(float(g["bid_p50"].median()), 0),
                "median_bid_p90_aud": round(float(g["bid_p90"].median()), 0),
                "mean_clearing_aud": round(float(g_all["clearing_price"].mean()), 0) if len(g_all) else np.nan,
                "mean_realised_aud": round(float(g_all["realised_payout"].mean()), 0) if len(g_all) else np.nan,
                "median_p90_to_clearing": round(float(g["p90_to_clearing"].median()), 2) if g["p90_to_clearing"].notna().any() else np.nan,
                "realised_to_clearing_all": round(
                    float(g_all["realised_payout"].sum() / max(g_all["clearing_price"].sum(), 1.0)), 2
                )
                if len(g_all)
                else np.nan,
                "realised_to_clearing_ex2022": round(
                    float(g_ex22["realised_payout"].sum() / max(g_ex22["clearing_price"].sum(), 1.0)), 2
                )
                if len(g_ex22)
                else np.nan,
                "realised_to_clearing_2022": round(
                    float(g_22["realised_payout"].sum() / max(g_22["clearing_price"].sum(), 1.0)), 2
                )
                if len(g_22)
                else np.nan,
            }
        )
    dir_summary = pd.DataFrame(dir_rows)
    return {
        "sra_bid_tranches": merged,
        "sra_bid_summary": dir_summary,
        "raw_bid_row_count": source_rows,
        "raw_file_count": int(len(files)),
        "raw_auction_count": int(raw["AUCTIONID"].nunique()),
    }


def consolidate_cross_report_evidence() -> dict[str, pd.DataFrame]:
    """Load audited tables from sibling flagship reports & legacy v1 non-duplicate appendices."""
    out: dict[str, pd.DataFrame] = {}

    # 1. Congestion Drivers (matched day-pairs cross-regional effects)
    p = ROOT / "reports" / "congestion_drivers" / "evidence" / "day_individual_drivers.csv"
    if p.exists():
        out["sibling_day_drivers"] = pd.read_csv(p)

    out["quarter_scenarios"] = pd.read_csv(p.with_name("quarter_scenarios.csv"))

    catalog = json.loads(p.with_name("replay_catalog.json").read_text(encoding="utf-8"))
    releases = []
    for case in catalog["cases"]:
        if not case["gate_pass"]:
            continue
        baseline = next(row for row in case["scenarios"] if row["scenario_id"] == "baseline")
        for scenario in case["scenarios"]:
            if not scenario["label"].startswith("Release ") or not scenario["gate_pass"]:
                continue
            for link, flow in scenario["flows"].items():
                releases.append({"interval_end": case["interval_end"], "interconnector": link,
                                 "restriction_released": scenario["label"], "observed_mw": case["observed_flows"][link],
                                 "baseline_mw": baseline["flows"][link], "released_mw": flow,
                                 "incremental_mw": flow - baseline["flows"][link]})
    out["restriction_releases"] = pd.DataFrame(releases)

    # 2. Constraint Pressure Atlas v2 (Switch/RHS/LHS, Top DUIDs, 6x6 Cascades, NRM Clamping, BESS Ramp)
    atlas = ROOT / "reports" / "constraint_pressure_atlas_v2" / "evidence"
    for name in [
        "contraction_lhs_rhs_switch",
        "duid_economic_influence",
        "cross_link_cascades",
        "nrm_clamping_attribution",
        "bess_ramp_signature",
        "parallel_link_cobinding",
    ]:
        fp = atlas / f"{name}.csv"
        if fp.exists():
            out[f"atlas_{name}"] = pd.read_csv(fp)

    # 3. Outage Risk Handbook v2 (NOS economic effects, N-1-1 superadditivity, calibration)
    outage = ROOT / "reports" / "outage_risk_handbook_v2" / "evidence"
    for name in ["nos_economic_effects", "nos_n11_superadditivity", "nos_outlook_calibration"]:
        fp = outage / f"{name}.csv"
        if fp.exists():
            out[f"outage_{name}"] = pd.read_csv(fp)

    # 4. PEC v2 & Valuation v3 (ERC0386 loop bridge, Southern Ring coupling, Hedge effectiveness)
    pec = ROOT / "reports" / "ic_forecasting_and_pec_v2" / "evidence"
    for name in ["pec_southern_ring_coupling", "pec_loop_settlement_bridge"]:
        fp = pec / f"{name}.csv"
        if fp.exists():
            out[f"pec_{name}"] = pd.read_csv(fp)
    val = ROOT / "reports" / "interregional_valuation_research_v3" / "evidence"
    for name in ["hedge_effectiveness", "loop_attribution_waterfall", "auction_premium_summary"]:
        fp = val / f"{name}.csv"
        if fp.exists():
            out[f"val_{name}"] = pd.read_csv(fp)

    # 5. Legacy v1 non-duplicate insights (BESS/hydro price setters, scarcity bands, cap-strip hedging, portfolio exposure, regulated Basslink)
    v1_ev = ROOT / "reports" / "congestion_attribution_v1" / "evidence"
    for name in [
        "report_setter_quarterly",
        "report_ch06_mix",
        "report_band_decomposition",
        "report_cap_quarterly",
        "report_position_summary",
        "corridor_basslink_regulated_quarter",
    ]:
        fp = v1_ev / f"{name}.csv"
        if fp.exists():
            out[f"legacy_{name}"] = pd.read_csv(fp)

    return out


def extract_curated_event_replays() -> list[dict[str, Any]]:
    """Scan 22 physical-coverage months and extract 20 real dated 5-minute replay
    episodes (5 per border across all 4 shared borders) for Interactive Lab #2.
    """
    border_specs = [
        ("Northern Border", "QNI", "Directlink", "QLDNSW", "NSWQLD", "QLD", "NSW", "VNI", "VICNSW"),
        ("Central Spine", "VNI", None, "VICNSW", "NSWVIC", "VIC", "NSW", "QNI", "QLDNSW"),
        ("Southern Ring", "Heywood", "Murraylink", "VICSA", "SAVIC", "VIC", "SA", "VNI", "NSWVIC"),
        ("Bass Strait", "Basslink", None, "TASVIC", "VICTAS", "TAS", "VIC", "Heywood", "SAVIC"),
    ]

    # Pass 1: find candidate peak timestamps across all 22 months for each border's 5 archetypes
    candidates: dict[tuple[str, str], dict[str, Any]] = {}
    for ym in COVERAGE_MONTHS:
        df = repair_month_directional(ym)
        pp = pd.read_parquet(DATA_V1_CORRIDORS / ym / "pools.parquet", columns=["time", "direction", "positive_cash", "negative_cash"])
        for border, primary, sibling, dom_dir, rev_dir, orig, dest, third_asset, third_dir in border_specs:
            p_dom = df[(df["asset"] == primary) & (df["direction"] == dom_dir)].merge(
                pp[pp["direction"] == dom_dir], on="time", how="left"
            )
            p_rev = df[(df["asset"] == primary) & (df["direction"] == rev_dir)].merge(
                pp[pp["direction"] == rev_dir], on="time", how="left"
            )
            if p_dom.empty:
                continue

            # 1. Highest Cash Spike (primary direction binding)
            b_dom = p_dom[p_dom["v2_binding"].eq(1.0) & p_dom["positive_cash"].notna()]
            if not b_dom.empty:
                top_row = b_dom.loc[b_dom["positive_cash"].idxmax()]
                key = (border, "cash_spike")
                score = float(top_row["positive_cash"])
                if key not in candidates or score > candidates[key]["score"]:
                    candidates[key] = {
                        "ym": ym, "time": top_row["time"], "asset": primary, "direction": dom_dir,
                        "sibling": sibling, "third_asset": third_asset, "third_dir": third_dir,
                        "border": border, "archetype": "Highest Cash Spike", "score": score,
                        "setter": str(top_row["setter"]), "family": str(top_row["constraint_family"]),
                    }

            # 2. Sharp Limit-Led Contraction Onset (high limit drop 30m + positive spread)
            lim_on = p_dom[p_dom["v2_onset"] & (p_dom["onset_mechanism"] == "Limit-Led Contraction") & (p_dom["spread"] > 30)]
            if not lim_on.empty:
                top_row = lim_on.loc[lim_on["limit_drop_30m"].idxmax()]
                key = (border, "limit_contraction")
                score = float(top_row["limit_drop_30m"])
                if key not in candidates or score > candidates[key]["score"]:
                    candidates[key] = {
                        "ym": ym, "time": top_row["time"], "asset": primary, "direction": dom_dir,
                        "sibling": sibling, "third_asset": third_asset, "third_dir": third_dir,
                        "border": border, "archetype": "Limit-Led Contraction", "score": score,
                        "setter": str(top_row["setter"]), "family": str(top_row["constraint_family"]),
                    }

            # 3. Reverse-Direction Binding Surge (e.g. NSW->QLD, NSW->VIC, SA->VIC, VIC->TAS)
            b_rev = p_rev[p_rev["v2_binding"].eq(1.0) & p_rev["spread"].notna()]
            if not b_rev.empty:
                # Prefer high positive cash or spread on reverse direction
                sc_s = b_rev["positive_cash"].fillna(0) + b_rev["spread"].clip(lower=0) * 100
                top_row = b_rev.loc[sc_s.idxmax()]
                key = (border, "reverse_surge")
                score = float(sc_s.loc[top_row.name])
                if key not in candidates or score > candidates[key]["score"]:
                    candidates[key] = {
                        "ym": ym, "time": top_row["time"], "asset": primary, "direction": rev_dir,
                        "sibling": sibling, "third_asset": third_asset, "third_dir": third_dir,
                        "border": border, "archetype": f"Reverse-Flow Surge ({rev_dir})", "score": score,
                        "setter": str(top_row["setter"]), "family": str(top_row["constraint_family"]),
                    }

            # 4. NRM / Counter-Price / Negative Cash Reversal
            neg_dom = p_dom[(p_dom["negative_cash"].fillna(0) < -5000) | (p_dom["v2_tier"] == "nrm_discretionary_clamp")]
            if not neg_dom.empty:
                top_row = neg_dom.loc[neg_dom["negative_cash"].idxmin()]
                key = (border, "nrm_counterprice")
                score = float(-top_row["negative_cash"])
                if key not in candidates or score > candidates[key]["score"]:
                    candidates[key] = {
                        "ym": ym, "time": top_row["time"], "asset": primary, "direction": dom_dir,
                        "sibling": sibling, "third_asset": third_asset, "third_dir": third_dir,
                        "border": border, "archetype": "Counter-Price / NRM Reversal", "score": score,
                        "setter": str(top_row["setter"]), "family": str(top_row["constraint_family"]),
                    }

            # 5. Parallel-Path Divergence (if sibling exists) OR Third-Region Spillover (if single-link border)
            if sibling is not None:
                p_sib = df[(df["asset"] == sibling) & (df["direction"] == dom_dir)][["time", "v2_binding", "flow", "limit", "headroom"]].rename(
                    columns={"v2_binding": "sib_bind", "flow": "sib_flow", "limit": "sib_limit", "headroom": "sib_headroom"}
                )
                m_par = p_dom.merge(p_sib, on="time", how="inner")
                div = m_par[m_par["v2_binding"].eq(1.0) & m_par["sib_bind"].eq(0.0) & (m_par["spread"] > 40)]
                if not div.empty:
                    top_row = div.loc[div["positive_cash"].fillna(0).idxmax()]
                    key = (border, "parallel_or_spillover")
                    score = float(top_row["positive_cash"])
                    if key not in candidates or score > candidates[key]["score"]:
                        candidates[key] = {
                            "ym": ym, "time": top_row["time"], "asset": primary, "direction": dom_dir,
                            "sibling": sibling, "third_asset": third_asset, "third_dir": third_dir,
                            "border": border, "archetype": f"Parallel Divergence ({primary} vs {sibling})", "score": score,
                            "setter": str(top_row["setter"]), "family": str(top_row["constraint_family"]),
                        }
            else:
                p_th = df[(df["asset"] == third_asset) & (df["direction"] == third_dir)][["time", "flow"]].rename(columns={"flow": "th_flow"})
                m_th = p_dom.merge(p_th, on="time", how="inner")
                sp = m_th[m_th["v2_binding"].eq(1.0) & (m_th["th_flow"] > 200) & (m_th["spread"] > 40)]
                if not sp.empty:
                    sc_s = sp["positive_cash"].fillna(0) + sp["th_flow"] * 50
                    top_row = sp.loc[sc_s.idxmax()]
                    key = (border, "parallel_or_spillover")
                    score = float(sc_s.loc[top_row.name])
                    if key not in candidates or score > candidates[key]["score"]:
                        candidates[key] = {
                            "ym": ym, "time": top_row["time"], "asset": primary, "direction": dom_dir,
                            "sibling": sibling, "third_asset": third_asset, "third_dir": third_dir,
                            "border": border, "archetype": f"Third-Region Spillover ({third_asset} -> {primary})", "score": score,
                            "setter": str(top_row["setter"]), "family": str(top_row["constraint_family"]),
                        }

    # Pass 2: extract full +-3h 5-minute traces for each selected episode (grouped by month to minimize disk reads)
    by_month: dict[str, list[tuple[tuple[str, str], dict[str, Any]]]] = {}
    for k, c in candidates.items():
        by_month.setdefault(c["ym"], []).append((k, c))

    replays: list[dict[str, Any]] = []
    for ym, items in sorted(by_month.items()):
        df = repair_month_directional(ym)
        pp = pd.read_parquet(DATA_V1_CORRIDORS / ym / "pools.parquet", columns=["time", "direction", "positive_cash", "negative_cash", "signed_cash"])
        ep = pd.read_parquet(DATA_V1_CORRIDORS / ym / "endpoints.parquet")
        be = pd.read_parquet(DATA_V1_CORRIDORS / ym / "binding_equations.parquet")
        u = pd.read_parquet(DATA_V1_CORRIDORS / ym / "units.parquet", columns=["hour_start", "region", "fuel", "net_mw"])
        u["fuel_grp"] = u["fuel"].replace({"brown_coal": "coal", "black_coal": "coal"})
        u_h = u.groupby(["region", "hour_start", "fuel_grp"], observed=True)["net_mw"].sum().unstack("fuel_grp", fill_value=0.0)

        for (border, arch_key), c in items:
            t_peak = pd.Timestamp(c["time"])
            t0 = t_peak - pd.Timedelta(hours=3)
            t1 = t_peak + pd.Timedelta(hours=3)
            asset, direction = c["asset"], c["direction"]
            orig, dest, _, _ = DIR_META[direction]

            tr = df[(df["asset"] == asset) & (df["direction"] == direction) & df["time"].between(t0, t1)].sort_values("time")
            tr_pp = pp[(pp["direction"] == direction) & pp["time"].between(t0, t1)].set_index("time")
            tr = tr.set_index("time").join(tr_pp[["positive_cash", "negative_cash", "signed_cash"]], how="left")

            # Add sibling flow & third-region flow
            if c["sibling"]:
                sib_s = df[(df["asset"] == c["sibling"]) & (df["direction"] == direction) & df["time"].between(t0, t1)].set_index("time")["flow"]
                tr["sibling_flow"] = sib_s.reindex(tr.index)
            else:
                tr["sibling_flow"] = np.nan

            th_s = df[(df["asset"] == c["third_asset"]) & (df["direction"] == c["third_dir"]) & df["time"].between(t0, t1)].set_index("time")["flow"]
            tr["third_flow"] = th_s.reindex(tr.index)

            # Origin & destination 5-min endpoints (wind, solar, demand, residual, BESS net)
            ep_o = ep[(ep["region"] == orig) & ep["time"].between(t0, t1)].set_index("time")
            ep_d = ep[(ep["region"] == dest) & ep["time"].between(t0, t1)].set_index("time")
            tr["orig_wind"] = ep_o["wind"].reindex(tr.index)
            tr["orig_solar"] = ep_o["solar"].reindex(tr.index)
            tr["dest_demand"] = ep_d["demand"].reindex(tr.index)
            tr["dest_residual"] = ep_d["residual"].reindex(tr.index)
            tr["dest_bess_net"] = (ep_d["bdu_discharge"].fillna(0) - ep_d["bdu_charge"].fillna(0)).reindex(tr.index)
            tr["orig_bess_net"] = (ep_o["bdu_discharge"].fillna(0) - ep_o["bdu_charge"].fillna(0)).reindex(tr.index)

            # Hourly coal/gas/hydro output mapped onto 5-min timestamps for dest region
            hrs_idx = (tr.index - pd.Timedelta(minutes=5)).floor("h")
            for fg in ["coal", "gas", "hydro"]:
                if (dest in u_h.index.get_level_values(0)) and (fg in u_h.columns):
                    s_fg = u_h.loc[dest, fg]
                    tr[f"dest_{fg}"] = s_fg.reindex(hrs_idx).to_numpy()
                else:
                    tr[f"dest_{fg}"] = 0.0

            # Active binding equations during window
            eq_win = be[(be["asset"] == asset) & (be["direction"] == direction) & be["time"].between(t0, t1)]
            top_eqs = []
            if not eq_win.empty:
                eg = (
                    eq_win.groupby(["CONSTRAINTID", "LIMITTYPE", "DESCRIPTION"], dropna=False)
                    .agg(
                        intervals=("MARGINALVALUE", "size"),
                        max_mv=("MARGINALVALUE", lambda s: float(s.abs().max())),
                        mean_rhs=("RHS", "mean"),
                    )
                    .sort_values(["intervals", "max_mv"], ascending=False)
                    .head(5)
                    .reset_index()
                )
                for er in eg.itertuples(index=False):
                    top_eqs.append(
                        {
                            "id": str(er.CONSTRAINTID),
                            "limit_type": str(er.LIMITTYPE) if pd.notna(er.LIMITTYPE) else "Operational",
                            "description": str(er.DESCRIPTION)[:140] if pd.notna(er.DESCRIPTION) else "",
                            "intervals": int(er.intervals),
                            "max_mv": round(float(er.max_mv), 1),
                        }
                    )

            def _rlist(s: pd.Series, nd: int = 1) -> list[float | None]:
                return [round(float(v), nd) if pd.notna(v) else None for v in s]

            peak_date_str = t_peak.strftime("%Y-%m-%d %H:%M")
            win_pos_cash = float(tr["positive_cash"].fillna(0).sum())
            win_neg_cash = float(tr["negative_cash"].fillna(0).sum())
            peak_spread = float(tr["spread"].loc[t_peak]) if t_peak in tr.index and pd.notna(tr["spread"].loc[t_peak]) else 0.0

            replays.append(
                {
                    "id": f"{border.lower().replace(' ', '_')}_{arch_key}",
                    "border": border,
                    "asset": asset,
                    "sibling": c["sibling"],
                    "third_asset": f"{c['third_asset']} ({c['third_dir']})",
                    "direction": direction,
                    "origin": orig,
                    "dest": dest,
                    "archetype": c["archetype"],
                    "label": f"{border} · {c['archetype']} ({peak_date_str} NEM)",
                    "peak_time": t_peak.strftime("%Y-%m-%d %H:%M"),
                    "onset_band": [
                        (t_peak - pd.Timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M"),
                        t_peak.strftime("%Y-%m-%d %H:%M"),
                    ],
                    "dominant_setter": c["setter"],
                    "constraint_family": c["family"],
                    "window_pos_cash_aud": round(win_pos_cash, 0),
                    "window_neg_cash_aud": round(win_neg_cash, 0),
                    "peak_spread_aud": round(peak_spread, 1),
                    "top_equations": top_eqs,
                    "times": [t.strftime("%H:%M") for t in tr.index],
                    "timestamps": [t.strftime("%Y-%m-%d %H:%M") for t in tr.index],
                    "flow": _rlist(tr["flow"], 1),
                    "limit": _rlist(tr["limit"], 1),
                    "headroom": _rlist(tr["headroom"], 1),
                    "binding": [int(v) if pd.notna(v) else None for v in tr["v2_binding"]],
                    "spread": _rlist(tr["spread"], 1),
                    "orig_price": _rlist(tr["origin_price"], 1),
                    "dest_price": _rlist(tr["destination_price"], 1),
                    "pos_cash": _rlist(tr["positive_cash"].fillna(0), 0),
                    "neg_cash": _rlist(tr["negative_cash"].fillna(0), 0),
                    "sibling_flow": _rlist(tr["sibling_flow"], 1),
                    "third_flow": _rlist(tr["third_flow"], 1),
                    "orig_wind": _rlist(tr["orig_wind"], 0),
                    "orig_solar": _rlist(tr["orig_solar"], 0),
                    "dest_demand": _rlist(tr["dest_demand"], 0),
                    "dest_residual": _rlist(tr["dest_residual"], 0),
                    "dest_bess_net": _rlist(tr["dest_bess_net"], 0),
                    "orig_bess_net": _rlist(tr["orig_bess_net"], 0),
                    "dest_coal": _rlist(tr["dest_coal"], 0),
                    "dest_gas": _rlist(tr["dest_gas"], 0),
                    "dest_hydro": _rlist(tr["dest_hydro"], 0),
                }
            )

    # Order cleanly by border order
    b_order = {"Northern Border": 0, "Central Spine": 1, "Southern Ring": 2, "Bass Strait": 3}
    replays.sort(key=lambda r: (b_order.get(r["border"], 9), r["archetype"]))
    return replays
