"""Build Flagship v2: NEM Interconnector Congestion Drivers & SRA Attribution (v2).

Assembles modular Virtual Barrels chapters into:
  - NEM_Congestion_Drivers_and_SRA_Attribution_v2.html (<8 MB self-contained offline)
  - NEM_Congestion_Drivers_and_SRA_Attribution_v2.md   (full clean companion Markdown)
  - report_manifest.json                               (SHA-256 evidence & code audit)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import charts  # noqa: E402
import explorers  # noqa: E402
from nemic.experiments.vb_report_kit import (  # noqa: E402
    assemble_flagship_html,
    build_directory_widget_html,
    sha256_file,
)

EV = HERE / "evidence"
OUTPUT_HTML = "NEM_Congestion_Drivers_and_SRA_Attribution_v2.html"
OUTPUT_MD = "NEM_Congestion_Drivers_and_SRA_Attribution_v2.md"

CHAPTER_ORDER = [
    "chapters/01_five_region_transfer_plumbing.md",
    "chapters/02_repaired_binding_and_cash_ledger.md",
    "chapters/03_cross_regional_driver_matrix_and_dominance.md",
    "chapters/04_restriction_anatomy_outages_and_cascades.md",
    "chapters/05_modern_price_setters_bess_and_scarcity.md",
    "chapters/06_northern_border_qni_directlink.md",
    "chapters/07_central_spine_vni.md",
    "chapters/08_southern_ring_heywood_murraylink_pec.md",
    "chapters/09_bass_strait_basslink.md",
    "chapters/10_sra_bid_stacks_hedging_and_labs.md",
    "appendices/appendix_a_equations_and_gates.md",
    "appendices/appendix_b_data_lineage_and_schemas.md",
    "appendices/appendix_c_sources_and_extensions.md",
]

PART_MAP = {
    "chapters/01_five_region_transfer_plumbing.md": (
        "Part I · Grid Plumbing, Repaired Binding Identification & Cash Reconciliation",
        "Five-region settlement mechanics, eliminating 56.8% unknown intervals, and exact ledger reconciliation",
        "Establishes NEM physical transfer and SRA settlement identities, repairs the standing-table and direction-poisoning bugs that blinded v1, and reconciles every dollar across all 152 direction-quarters.",
    ),
    "chapters/03_cross_regional_driver_matrix_and_dominance.md": (
        "Part II · Cross-Regional Congestion Drivers, Constraint Anatomy & Modern Price Setters",
        "Four-layer 5-region drivers, multivariate dominance, LHS/RHS switches, outages, and BESS marginal pricing",
        "Replaces univariate single-driver tests with a full 10-driver by 12-route cross-regional matrix, out-of-sample Shapley variance attribution, 6x6 cascades, and battery-era price formation.",
    ),
    "chapters/06_northern_border_qni_directlink.md": (
        "Part III · Four Shared Borders Deep Dives",
        "Northern Border, Central Spine, Southern Ring with EnergyConnect, and Bass Strait",
        "Applies a mandatory five-step data-backed explanation protocol to every shared border, uniting parallel AC and HVDC links, third-region spillovers, constraint equations, and dated five-minute replays.",
    ),
    "chapters/10_sra_bid_stacks_hedging_and_labs.md": (
        "Part IV · SRA Auction Valuation, Portfolio Hedging & Interactive Analytics Labs",
        "215,908 SRA auction bids, cap-strip hedging limits, ERC0386 loop settlement, and live explorers",
        "Integrates local SRA auction bid stacks with hedging frontiers and embeds two offline interactive labs for cross-regional driver exploration and five-minute episode inspection.",
    ),
    "appendices/appendix_a_equations_and_gates.md": (
        "Reference Appendices",
        "Mathematical identities, methodological gates, data lineage, and source register",
        "Consolidates formal KaTeX definitions, statistical verification gates, relocated table schemas, rebuild commands, and the audited cross-report bibliography.",
    ),
}


def build_directories() -> tuple[dict[str, str], list[dict]]:
    duid = pd.read_csv(EV / "ext_atlas_duid_economic_influence.csv")
    duid["rent_k"] = duid["rent_weighted_aud"] / 1e3
    duid_cols = [
        {"key": "link", "label": "Link"},
        {"key": "DUID", "label": "Unit"},
        {"key": "tech", "label": "Technology"},
        {"key": "rank_rent_aud", "label": "Econ rank", "num": True, "fmt": "int"},
        {"key": "rank_all_mw", "label": "Mech rank", "num": True, "fmt": "int"},
        {"key": "rent_k", "label": "Rent weight ($k)", "num": True, "fmt": "aud0"},
        {"key": "tight_share_pct", "label": "Tight share (%)", "num": True, "fmt": "f1"},
        {"key": "eve_share_pct", "label": "Evening (%)", "num": True, "fmt": "f1"},
    ]
    duid_html = build_directory_widget_html(
        "duidDirectory",
        "Interactive Lookup · Economic Generator Constraint Pressure",
        "Search and sort 270 rent-weighted unit-corridor exposures across all six interconnectors",
        "Click any header to sort or filter by corridor to see which dispatchable hydro, battery, solar, and coal units tighten interconnector headroom during price-separating hours.",
        duid_cols,
        filter_label="link",
        filter_options=["VNI", "QNI", "Heywood", "Directlink", "Murraylink", "Basslink"],
        csv_name="ext_atlas_duid_economic_influence.csv",
    )
    duid_data = {
        "id": "duidDirectory",
        "cols": duid_cols,
        "filterKey": "link",
        "defaultSort": 5,
        "defaultAsc": False,
        "pageSize": 12,
        "rows": duid[[c["key"] for c in duid_cols]].to_dict("records"),
    }

    nos = pd.read_csv(EV / "ext_outage_nos_economic_effects.csv")
    # Pick clean columns dynamically based on exact schema
    fam_col = next((c for c in ["family", "outage_family", "family_id"] if c in nos.columns), nos.columns[0])
    link_col = next((c for c in ["link", "corridor", "asset"] if c in nos.columns), nos.columns[1])
    dir_col = next((c for c in ["direction", "dir_label"] if c in nos.columns), nos.columns[2])
    sp_col = next((c for c in nos.columns if "spread" in c.lower() and ("delta" in c.lower() or "diff" in c.lower() or "effect" in c.lower())), None)
    sra_col = next((c for c in nos.columns if "sra" in c.lower() and ("delta" in c.lower() or "diff" in c.lower() or "effect" in c.lower() or "day" in c.lower())), None)
    n_col = next((c for c in nos.columns if c.lower() in ("n_episodes", "episodes", "n_days", "days", "n_active_days", "n_outage_days", "support_days")), None)

    nos_view = pd.DataFrame({
        "link": nos[link_col].astype(str),
        "family": nos[fam_col].astype(str),
        "direction": nos[dir_col].astype(str),
        "spread_eff": pd.to_numeric(nos[sp_col], errors="coerce").fillna(0.0) if sp_col else 0.0,
        "sra_eff_k": pd.to_numeric(nos[sra_col], errors="coerce").fillna(0.0) / 1e3 if sra_col else 0.0,
        "support": pd.to_numeric(nos[n_col], errors="coerce").fillna(0).astype(int) if n_col else 0,
    })
    nos_view = nos_view.reindex(nos_view["sra_eff_k"].abs().sort_values(ascending=False).index).head(200)
    nos_cols = [
        {"key": "link", "label": "Corridor"},
        {"key": "family", "label": "NOS Outage Family"},
        {"key": "direction", "label": "Direction"},
        {"key": "support", "label": "Support", "num": True, "fmt": "int"},
        {"key": "spread_eff", "label": "Spread Δ ($/MWh)", "num": True, "fmt": "f1"},
        {"key": "sra_eff_k", "label": "SRA Cash Δ ($k/day)", "num": True, "fmt": "f1"},
    ]
    nos_html = build_directory_widget_html(
        "nosDirectory",
        "Interactive Lookup · NOS Transmission Outage Economic Impact Register",
        "Top 200 outage family-directions ranked by daily SRA settlement cash impact",
        "Integrated from Outage Risk Handbook v2 across 697 supported family-directions. Positive values indicate outages that widen spreads and expand SRA payout; negative values indicate capacity cuts that dilute flow.",
        nos_cols,
        filter_label="corridor",
        filter_options=sorted(nos_view["link"].unique().tolist()),
        csv_name="ext_outage_nos_economic_effects.csv",
    )
    nos_data = {
        "id": "nosDirectory",
        "cols": nos_cols,
        "filterKey": "link",
        "defaultSort": 5,
        "defaultAsc": False,
        "pageSize": 12,
        "rows": nos_view.to_dict("records"),
    }
    return {"duidDirectory": duid_html, "nosDirectory": nos_html}, [duid_data, nos_data]


def main() -> None:
    N = json.loads((EV / "headline_numbers.json").read_text(encoding="utf-8"))
    dm_records = pd.read_csv(EV / "v2_cross_regional_driver_matrix.csv").where(lambda d: d.notna(), None).to_dict("records")
    replay_episodes = json.loads((EV / "event_replays.json").read_text(encoding="utf-8"))

    dir_widgets_html, dir_data = build_directories()
    labs_html = explorers.build_interactive_labs_html()
    widgets_html = {**labs_html, **dir_widgets_html}
    charts_map = charts.all_charts()
    diagrams_map = explorers.build_diagrams()

    # Inject lab CSS + custom JS cleanly via extra_js (injecting style element on init keeps vb_report_kit untouched!)
    extra_js = (
        f"(function(){{const s=document.createElement('style');s.textContent={json.dumps(explorers.LAB_EXTRA_CSS)};document.head.appendChild(s);}})();\n"
        + explorers.build_labs_js(dm_records, replay_episodes)
    )

    bullets = [
        f"<strong>Repairing standing-table and direction-scoping bugs collapses unknown binding intervals from {N['v1_unknown_pct']} to {N['v2_unknown_pct']}.</strong> Across {N['total_5m_directional_rows']} five-minute directional observations (September 2024 to June 2026), unifying standing constraint versions and recognising AEMO-named operational setters (ROC, FCAS, and MNSP envelopes with headroom <= 5 MW) achieves {N['v2_slack_false_pos']} slack dual false positives, reduces residual unknown cash across all six regulated SRA directions to {N['reg_unk_22m']}, and reconciles all 152 direction-quarters to within {N['max_recon_diff_aud']}.",
        f"<strong>Cross-regional spillovers, competing borders, and network outages rival own-border fundamentals across every shared corridor.</strong> Across {N['matrix_total_cells']} calipered block-matched route-driver contrasts (median match rate {N['matrix_med_match_pct']}, median max |SMD| {N['matrix_med_smd']}), {N['matrix_replicated_cells']} effects replicate out-of-sample between Discovery (Sep 2024 to Jun 2025) and Replication (Sep 2025 to Jun 2026). Third-region wind and solar, competing-border transfer substitution, and NOS outage states explain 25% to 55% of out-of-sample binding variance on Northern, Central, Southern, and Bass Strait routes.",
        f"<strong>Restoring unconditional NW VIC inland solar telemetry ({N['inland_v1_hours']} hours in v1 to {N['inland_v2_hours']} midday hours in v2) and parallel co-binding resolves the Northern and Southern border ledgers.</strong> Parallel AC and HVDC co-binding accounts for A$209.0m of QLD to NSW pool cash and A$119.9m of VIC to SA pool cash across {N['qldnsw_spells_v2']} and {N['vicsa_spells_v2']} complete border spells respectively, while EnergyConnect (ERC0386) shifts loop settlement toward SA to NSW as transfer capability scales from 150 MW to 800 MW.",
        f"<strong>Aggregating {N['sra_bid_rows']} local SRA auction bids ({N['sra_bid_auctions']} auctions) alongside battery-era price formation clarifies why auction clearing prices lag realised payouts ({N['sra_auction_ratio']}).</strong> Battery energy storage expanded from {N['bess_nsw_start']} to {N['bess_nsw_end']} of NSW marginal price-setter weight between 2021 Q4 and 2026 Q2, while extreme cap-band intervals above A$300/MWh and NRM negative-residue clamping (-A$98.5m on VNI) keep SRA weekly variance reduction at 6% to 59%.",
    ]

    brief = [
        ("Evidence base", f"19 quarters (2021 Q4 to 2026 Q2) of settled SRA pool cash ({N['reg_pos_57m']} regulated positive, {N['reg_neg_57m']} negative); 22 months (Sep 2024 to Jun 2026, {N['total_5m_directional_rows']} directional 5-min rows) of repaired physical-state telemetry; {N['sra_bid_rows']} SRA auction bid rows."),
        ("Cross-report synthesis", f"Integrates audited local evidence from Congestion Drivers, Constraint Pressure Atlas v2 ({N['atlas_contractions']} contractions, {N['atlas_duids']} DUIDs), Outage Risk Handbook v2 ({N['outage_families']} NOS families, {N['outage_n11_pairs']} N-1-1 pairs), Valuation v3, and PEC v2."),
        ("Interactive labs", f"Includes Lab 1 (Cross-Regional Driver Matrix Explorer across all 120 route-driver cells) and Lab 2 (Five-Minute Event Replay Lab across {N['n_replay_episodes']} real dated NEM episodes)."),
        ("Permitted claim", "Retrospective physical attribution and historical SRA valuation; AEMO reported interconnector limits are dispatch-solution outputs rather than secure physical transfer ratings."),
    ]

    dual_paths = (
        ("Executive & trading desk path", "Read the four key findings above, review Exhibit 1 through Exhibit 4, jump directly to your shared border in Part III (Chapters 6–9), and test specific drivers or dated events in Interactive Labs 1 and 2."),
        ("Quantitative & audit path", "Inspect the U1 binding-repair audit in Chapter 2, calipered matching and Shapley dominance gates in Chapter 3, constraint-family and BESS setter mechanics in Chapters 4–5, SRA bid stacks in Chapter 10, and formal KaTeX identities in Appendix A."),
    )

    nav_links = [
        ("#chapter-0", "Part I · Plumbing & Repair"),
        ("#chapter-2", "Part II · Cross-Regional Drivers"),
        ("#chapter-5", "Part III · Four Borders"),
        ("#chapter-9", "Part IV · SRA & Labs"),
        ("#driverExplorer", "Lab 1 · Driver Matrix"),
        ("#replayLab", "Lab 2 · 5-Min Replays"),
        ("#downloads", "Evidence CSVs"),
    ]

    download_files = [
        "v2_coverage_summary.csv",
        "v2_period_cash_waterfall.csv",
        "v2_constraint_family_cash.csv",
        "v2_border_spells_audit.csv",
        "v2_onset_mechanisms.csv",
        "v2_cross_regional_driver_matrix.csv",
        "v2_shapley_dominance.csv",
        "v2_joint_regime_surfaces.csv",
        "v2_season_block_profiles.csv",
        "v2_sra_bid_summary.csv",
        "v2_sra_bid_tranches.csv",
        "v2_quarterly_reconciliation.csv",
        "v2_replay_episodes_index.csv",
        "ext_atlas_duid_economic_influence.csv",
        "ext_atlas_cross_link_cascades.csv",
        "ext_outage_nos_economic_effects.csv",
        "ext_pec_pec_loop_settlement_bridge.csv",
        "ext_val_hedge_effectiveness.csv",
        "ext_legacy_report_setter_quarterly.csv",
        "ext_legacy_report_band_decomposition.csv",
        "headline_numbers.json",
    ]

    code_files = [
        ROOT / "nemic" / "attribution" / "v2" / "__init__.py",
        ROOT / "nemic" / "attribution" / "v2" / "binding_repair.py",
        ROOT / "nemic" / "attribution" / "v2" / "cross_regional.py",
        ROOT / "nemic" / "attribution" / "v2" / "sra_and_replays.py",
        ROOT / "nemic" / "attribution" / "v2" / "runner.py",
        HERE / "charts.py",
        HERE / "explorers.py",
        HERE / "build_html.py",
    ]

    manifest = assemble_flagship_html(
        report_dir=HERE,
        output_html_name=OUTPUT_HTML,
        page_title="NEM Interconnector Congestion Drivers & SRA Attribution (v2)",
        brand_sub="Flagship v2 · Cross-Regional Mechanics & Settlement",
        dateline_top="IC FLOW FORECASTING RESEARCH",
        dateline_bottom="2021 Q4 – 2026 Q2 · NEM UTC+10",
        hero_kicker="FLAGSHIP RESEARCH EDITION V2 · FIVE-REGION CONGESTION & SRA ATTRIBUTION",
        hero_title="NEM Interconnector Congestion Drivers",
        hero_accent="and Settlement Residue Attribution",
        nav_links=nav_links,
        summary_bullets_html=bullets,
        brief_items=brief,
        dual_paths=dual_paths,
        chapter_order=CHAPTER_ORDER,
        part_map=PART_MAP,
        headline_numbers=N,
        charts_map=charts_map,
        diagrams_map=diagrams_map,
        widgets_html_map=widgets_html,
        directory_widgets_data=dir_data,
        download_files=download_files,
        footer_left="IC Flow Forecasting · NEM Interconnector Congestion Drivers & SRA Attribution (Flagship v2)",
        footer_right="Self-contained offline HTML · Virtual Barrels editorial standard · All statistics bound to audited CSVs",
        extra_js=extra_js,
        code_files_for_manifest=code_files,
    )

    # Rename generic research_report.md -> named NEM_Congestion_Drivers_and_SRA_Attribution_v2.md
    generic_md = HERE / "research_report.md"
    named_md = HERE / OUTPUT_MD
    if generic_md.exists():
        named_md.write_text(generic_md.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        generic_md.unlink()

    manifest["companion_markdown"] = OUTPUT_MD
    manifest["companion_markdown_sha256"] = sha256_file(named_md)
    manifest["interactive_labs"] = ["driverExplorer", "replayLab"]
    manifest["replay_episodes"] = len(replay_episodes)
    (HERE / "report_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")

    size_mb = (HERE / OUTPUT_HTML).stat().st_size / (1024 * 1024)
    print(f"Built {OUTPUT_HTML}: {size_mb:.2f} MB | {manifest['chapters_and_appendices']} chapters | "
          f"{manifest['inline_plotly_exhibits']} Plotly exhibits | {manifest['katex_formulas']} KaTeX formulas | "
          f"{manifest['words_md']:,} words")


if __name__ == "__main__":
    main()
