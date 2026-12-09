"""14 pure-Plotly institutional exhibits for NEM Congestion Drivers & SRA Attribution v2.

Every chart renders on a pure #ffffff canvas via `vb_report_kit.style_plotly_white`
and binds strictly to audited CSVs inside `evidence/`. Zero static PNGs.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from nemic.experiments.vb_report_kit import chart_spec as _vb_chart_spec, style_plotly_white

def chart_spec(cid: str, title: str, subtitle: str, note: str, csv_name: str, fig) -> dict:
    return _vb_chart_spec(cid, title, subtitle, note, fig, csv_name)

HERE = Path(__file__).resolve().parent
EV = HERE / "evidence"

NAVY = "#1b4965"
BLUE = "#4c94df"
ORANGE = "#c85a17"
AMBER = "#d9822b"
TEAL = "#2d6a4f"
VIOLET = "#7c3aed"
RED = "#c0392b"
GREY = "#94a3b8"
SLATE = "#334e68"


def _apply_white(fig: go.Figure, height: int = 430, margin: dict | None = None) -> go.Figure:
    style_plotly_white(fig, height=height)
    fig.update_layout(
        margin=margin or dict(l=64, r=24, t=44, b=48),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", size=12, color="#102a43"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, bgcolor="rgba(255,255,255,0.9)"),
    )
    return fig


def chart_e01_coverage_repair() -> dict:
    df = pd.read_csv(EV / "v2_coverage_summary.csv")
    df["route"] = df["asset"] + " (" + df["direction"] + ")"
    df = df.iloc[::-1].reset_index(drop=True)

    fig = make_subplots(
        rows=1, cols=2, shared_yaxes=True, horizontal_spacing=0.06,
        subplot_titles=("Unknown Interval Rate: v1 vs. Repaired v2 (%)", "Repaired v2 Physical State Composition (%)"),
    )
    fig.add_trace(
        go.Bar(y=df["route"], x=df["v1_unknown_pct"], name="v1 Unknown (%)", orientation="h", marker_color="#cbd5e1"),
        row=1, col=1,
    )
    fig.add_trace(
        go.Bar(y=df["route"], x=df["v2_unknown_pct"], name="v2 Unknown (%)", orientation="h", marker_color=RED),
        row=1, col=1,
    )
    fig.add_trace(
        go.Bar(y=df["route"], x=df["v2_tier1_pct"], name="Tier 1 Exact Dual", orientation="h", marker_color=NAVY),
        row=1, col=2,
    )
    fig.add_trace(
        go.Bar(y=df["route"], x=df["v2_tier2_pct"], name="Tier 2 Named Setter (<=5 MW)", orientation="h", marker_color=ORANGE),
        row=1, col=2,
    )
    fig.add_trace(
        go.Bar(y=df["route"], x=df["v2_nrm_pct"], name="NRM / Discretionary Clamp", orientation="h", marker_color=VIOLET),
        row=1, col=2,
    )
    fig.add_trace(
        go.Bar(y=df["route"], x=df["v2_nonbinding_pct"], name="Verified Non-Binding", orientation="h", marker_color="#dbeafe"),
        row=1, col=2,
    )
    fig.update_layout(barmode="stack")
    # Keep left panel grouped via offsetgroup
    fig.data[0].offsetgroup = "v1"
    fig.data[1].offsetgroup = "v2"
    fig.update_xaxes(title_text="% of 5-min intervals", range=[0, 100], row=1, col=1, gridcolor="#eef3f7")
    fig.update_xaxes(title_text="% of 5-min intervals", range=[0, 100], row=1, col=2, gridcolor="#eef3f7")
    _apply_white(fig, height=480, margin=dict(l=155, r=20, t=62, b=46))
    return chart_spec(
        "e01",
        "Exhibit 1 · Five-Minute Binding Classification Repair Across All Twelve Corridor Directions",
        "% of 192,384 five-minute intervals per route · September 2024 to June 2026",
        "Unifying standing constraint metadata across all six link archives, scoping missing versions strictly per direction, and recognising AEMO-named operational setters (ROC, FCAS, MNSP envelopes) collapses overall unknown intervals from 56.83% in v1 to 0.02% in v2 with zero slack dual false positives.",
        "v2_coverage_summary.csv",
        fig,
    )


def chart_e02_cash_waterfall() -> dict:
    pc = pd.read_csv(EV / "v2_period_cash_waterfall.csv")
    cov = pc[pc["era"].str.startswith("Physical")].copy()
    dir_order = ["QLDNSW", "VICNSW", "VICSA", "VICTAS", "NSWQLD", "NSWVIC", "TASVIC", "SAVIC"]
    # Collapse parallel-link labels into clean universal physical buckets
    def _bucket(s: str) -> str:
        if s.startswith("Co-Binding"):
            return "Co-Binding (AC + Parallel MNSP)"
        if s.startswith("Primary AC Only") or s == "Primary Link Binding":
            return "Primary Link Binding"
        if s.startswith("Parallel MNSP Only"):
            return "Parallel MNSP Only"
        if "NRM" in s:
            return "NRM / Discretionary Clamp"
        if "Excluded" in s:
            return "Excluded (Intervention / Violation)"
        if "Unconstrained" in s:
            return "Unconstrained / Loss-Coupled"
        return "Residual Unknown"

    cov["bucket"] = cov["border_state"].map(_bucket)
    piv = cov.pivot_table(index="direction", columns="bucket", values="positive_cash", aggfunc="sum", fill_value=0.0) / 1e6
    piv = piv.reindex(dir_order[::-1]).fillna(0.0)

    buckets = [
        ("Co-Binding (AC + Parallel MNSP)", NAVY),
        ("Primary Link Binding", BLUE),
        ("Parallel MNSP Only", TEAL),
        ("NRM / Discretionary Clamp", VIOLET),
        ("Unconstrained / Loss-Coupled", "#cbd5e1"),
        ("Excluded (Intervention / Violation)", AMBER),
        ("Residual Unknown", RED),
    ]
    fig = go.Figure()
    for bname, col in buckets:
        if bname in piv.columns:
            fig.add_trace(go.Bar(y=piv.index, x=piv[bname], name=bname, orientation="h", marker_color=col))
    fig.update_layout(barmode="stack", xaxis_title="Positive Pool Cash (A$ millions)", yaxis_title="")
    fig.update_xaxes(gridcolor="#eef3f7")
    _apply_white(fig, height=420, margin=dict(l=84, r=24, t=58, b=46))
    return chart_spec(
        "e02",
        "Exhibit 2 · Physical-State Attribution of Positive Pool Cash (Physical Coverage Window)",
        "A$ millions · September 2024 to June 2026 (strictly separated from Oct 2021–Aug 2024 pre-coverage history)",
        "Across all six regulated SRA directions, residual unknown cash during the physical coverage window falls to A$0.0m. Parallel co-binding accounts for A$209.0m on QLD to NSW and A$119.9m on VIC to SA, while Basslink shows a larger unconstrained loss and HVDC bid-band component.",
        "v2_period_cash_waterfall.csv",
        fig,
    )


def chart_e03_driver_heatmap() -> dict:
    dm = pd.read_csv(EV / "v2_cross_regional_driver_matrix.csv")
    drv_order = [
        "Destination Residual Demand",
        "Destination 1h Residual Ramp",
        "Thermal Coal Availability Deficit",
        "Origin Region Wind Availability",
        "Origin Solar / NW VIC Inland Solar",
        "Third-Region VRE Spillover",
        "Competing-Border Flow Substitution",
        "Joint Multi-Region Load Coincidence",
        "Active NOS Transmission Outage",
        "BESS Net Discharge Differential",
    ]
    route_order = [
        "QNI (QLDNSW)", "QNI (NSWQLD)", "Directlink (QLDNSW)", "Directlink (NSWQLD)",
        "VNI (VICNSW)", "VNI (NSWVIC)",
        "Heywood (VICSA)", "Heywood (SAVIC)", "Murraylink (VICSA)", "Murraylink (SAVIC)",
        "Basslink (TASVIC)", "Basslink (VICTAS)",
    ]
    piv = dm.pivot(index="driver_label", columns="route", values="bind_pp").reindex(index=drv_order, columns=route_order)
    rep = dm.pivot(index="driver_label", columns="route", values="replicated_any").reindex(index=drv_order, columns=route_order)

    text_grid = []
    for r in drv_order:
        row_t = []
        for c in route_order:
            val = piv.loc[r, c]
            is_r = bool(rep.loc[r, c]) if pd.notna(rep.loc[r, c]) else False
            if pd.isna(val):
                row_t.append("—")
            else:
                star = "*" if is_r else ""
                row_t.append(f"{val:+.0f}{star}")
        text_grid.append(row_t)

    fig = go.Figure(
        data=go.Heatmap(
            z=piv.to_numpy(),
            x=route_order,
            y=drv_order,
            text=text_grid,
            texttemplate="%{text}",
            textfont=dict(size=10),
            colorscale=[[0.0, "#c85a17"], [0.5, "#ffffff"], [1.0, "#1b4965"]],
            zmid=0,
            zmin=-30,
            zmax=30,
            colorbar=dict(title="Bind Δ (pp)", thickness=14),
        )
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(tickangle=-32, tickfont=dict(size=10.5))
    _apply_white(fig, height=490, margin=dict(l=225, r=24, t=30, b=95))
    return chart_spec(
        "e03",
        "Exhibit 3 · Five-Region Cross-Regional Driver Matrix (Calipered Binding Share Contrasts)",
        "Binding share Δ in percentage points (High vs. Low matched hours) · September 2024 to June 2026",
        "Cells show calipered block-matched High-minus-Low binding share contrasts across all 10 drivers and 12 routes; asterisks (*) mark effects replicating with the same sign and non-zero 7-day block bootstrap 95% CI in both Discovery (Sep 2024–Jun 2025) and Replication (Sep 2025–Jun 2026).",
        "v2_cross_regional_driver_matrix.csv",
        fig,
    )


def chart_e04_shapley_dominance() -> dict:
    sh = pd.read_csv(EV / "v2_shapley_dominance.csv")
    sb = sh[sh["target"] == "Binding Share"].copy()
    sb["route"] = sb["asset"] + " (" + sb["direction"] + ") [R²=" + sb["oos_r2"].map(lambda x: f"{x:.2f}") + "]"
    sb = sb.iloc[::-1].reset_index(drop=True)

    groups = [
        ("Own-Destination Demand & Ramp", NAVY),
        ("Thermal Coal Deficit", RED),
        ("Own-Origin VRE (Wind & Solar)", TEAL),
        ("Third-Region & Competing-Border", ORANGE),
        ("NOS Transmission Outage", BLUE),
        ("Storage (BESS) & Gas Basis", VIOLET),
    ]
    fig = go.Figure()
    for gname, col in groups:
        if gname in sb.columns:
            fig.add_trace(go.Bar(y=sb["route"], x=sb[gname], name=gname, orientation="h", marker_color=col))
    fig.update_layout(barmode="stack", xaxis_title="Out-of-Sample Permutation Variance Share (%)", xaxis=dict(range=[0, 100]))
    fig.update_xaxes(gridcolor="#eef3f7")
    _apply_white(fig, height=470, margin=dict(l=215, r=24, t=64, b=46))
    return chart_spec(
        "e04",
        "Exhibit 4 · Multivariate Out-of-Sample Driver Dominance Across Twelve Interconnector Routes",
        "Chronological Discovery-to-Replication permutation importance share (%) · September 2024 to June 2026",
        "Models trained strictly on Discovery (Sep 2024–Jun 2025) and evaluated on Replication (Sep 2025–Jun 2026) quantify how much out-of-sample binding variance stems from local fundamentals versus third-region spillovers, competing borders, and pre-event network state.",
        "v2_shapley_dominance.csv",
        fig,
    )


def chart_e05_joint_regimes() -> dict:
    jr = pd.read_csv(EV / "v2_joint_regime_surfaces.csv")
    fig = make_subplots(
        rows=1, cols=3, horizontal_spacing=0.08,
        subplot_titles=("Coal Deficit × NOS Outage (Spread $/MWh)", "Evening Ramp × Pre-Headroom (Bind %)", "Midday Solar × Origin Price < $0 (Bind %)"),
    )
    # Panel 1: Coal x NOS
    s1 = jr[jr["surface"] == "Coal Deficit x NOS Outage"].copy()
    s1["cell"] = s1["axis_x"].str.replace("High Coal Deficit (>=P75)", "High Coal Loss").str.replace("Normal Coal Avail", "Normal Coal") + " / " + s1["axis_y"].str.replace("NOS Outage Active", "NOS Outage").str.replace("System Normal", "Normal")
    for route, col in [("QNI", NAVY), ("VNI", ORANGE), ("Heywood", TEAL)]:
        g = s1[s1["asset"] == route]
        fig.add_trace(go.Bar(x=g["cell"], y=g["mean_spread_aud"], name=route, marker_color=col, legendgroup="p1"), row=1, col=1)

    # Panel 2: Evening Ramp x Pre-Headroom
    s2 = jr[jr["surface"] == "Evening Ramp x Pre-Headroom"].copy()
    s2["cell"] = s2["axis_x"].str.replace(" Evening Ramp", "") + " / " + s2["axis_y"].str.replace(" (<=P33)", "").str.replace(" Pre-Headroom", "")
    for route, col in [("VNI", ORANGE), ("QNI", NAVY), ("Heywood", TEAL)]:
        g = s2[s2["asset"] == route]
        fig.add_trace(go.Bar(x=g["cell"], y=g["bind_pct"], name=route + " (Eve)", marker_color=col, showlegend=False), row=1, col=2)

    # Panel 3: Midday Solar x Neg Origin Price
    s3 = jr[jr["surface"] == "Midday Solar x Negative Origin Price"].copy()
    s3["cell"] = s3["axis_x"].str.replace(" Midday Solar", "") + " / " + s3["axis_y"].str.replace("Origin Price ", "")
    for route, col in [("Murraylink", VIOLET), ("QNI", NAVY), ("VNI", ORANGE)]:
        g = s3[s3["asset"] == route]
        fig.add_trace(go.Bar(x=g["cell"], y=g["bind_pct"], name=route + " (Mid)", marker_color=col, showlegend=False), row=1, col=3)

    fig.update_xaxes(tickangle=-25, tickfont=dict(size=9.5))
    fig.update_yaxes(gridcolor="#eef3f7")
    _apply_white(fig, height=410, margin=dict(l=54, r=18, t=64, b=88))
    return chart_spec(
        "e05",
        "Exhibit 5 · Non-Linear Compound Stress Regimes Across Coal Outages, Ramps, and Negative Solar Hours",
        "Regional spreads (A$/MWh) and binding frequency (%) · September 2024 to June 2026",
        "Congestion risk compounds non-linearly when tight pre-event headroom or active NOS outages coincide with coal deficits, evening demand ramps, or sub-zero midday solar pricing.",
        "v2_joint_regime_surfaces.csv",
        fig,
    )


def chart_e06_anatomy_and_cascades() -> dict:
    on = pd.read_csv(EV / "v2_onset_mechanisms.csv")
    cas = pd.read_csv(EV / "ext_atlas_cross_link_cascades.csv")

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.14,
        subplot_titles=("30-Min Pre-Onset Mechanism: Flow-Led vs. Limit-Led (%)", "6×6 Interconnector Contraction Cascade Matrix (Cond. Prob %)"),
    )
    on["route"] = on["asset"] + " (" + on["direction"] + ")"
    on_rev = on.iloc[::-1]
    fig.add_trace(go.Bar(y=on_rev["route"], x=on_rev["flow_led_pct"], name="Flow-Led Surge (%)", orientation="h", marker_color=NAVY), row=1, col=1)
    fig.add_trace(go.Bar(y=on_rev["route"], x=on_rev["limit_led_pct"], name="Limit-Led Contraction (%)", orientation="h", marker_color=ORANGE), row=1, col=1)
    fig.add_trace(go.Bar(y=on_rev["route"], x=on_rev["mixed_drift_pct"], name="Mixed / Marginal Drift (%)", orientation="h", marker_color="#cbd5e1"), row=1, col=1)

    links = ["VNI", "QNI", "Directlink", "Heywood", "Murraylink", "Basslink"]
    piv = cas.pivot(index="source_link", columns="target_link", values="cond_prob_pct").reindex(index=links, columns=links)
    z = piv.to_numpy().copy()
    txt = [[("—" if i == j else f"{z[i,j]:.0f}%") for j in range(len(links))] for i in range(len(links))]
    np.fill_diagonal(z, np.nan)
    fig.add_trace(
        go.Heatmap(
            z=z, x=links, y=links, text=txt, texttemplate="%{text}", textfont=dict(size=10.5),
            colorscale=[[0.0, "#f8fafc"], [0.5, "#93c5fd"], [1.0, "#1b4965"]],
            zmin=15, zmax=60, showscale=False,
        ),
        row=1, col=2,
    )
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title_text="% of binding onsets", range=[0, 100], row=1, col=1)
    fig.update_yaxes(autorange="reversed", row=1, col=2)
    _apply_white(fig, height=450, margin=dict(l=145, r=24, t=62, b=52))
    return chart_spec(
        "e06",
        "Exhibit 6 · Binding Onset Mechanics (Flow-Led vs. Limit-Led) and 6×6 Multi-Link Contraction Cascades",
        "% of binding onsets & conditional co-contraction probability (%) · September 2024 to June 2026",
        "Flow surges trigger over half of binding onsets on QNI and VNI, whereas limit-led contractions drive 32–38% of VNI, Heywood, and Murraylink onsets. Right panel reproduces audited 6×6 co-contraction cascades from Constraint Pressure Atlas v2 (QNI to Directlink 53.1%, VNI to Heywood 46.8%, Heywood to Murraylink 44.9%).",
        "v2_onset_mechanisms.csv",
        fig,
    )


def chart_e07_families_and_duids() -> dict:
    fc = pd.read_csv(EV / "v2_constraint_family_cash.csv")
    du = pd.read_csv(EV / "ext_atlas_duid_economic_influence.csv")

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.18,
        subplot_titles=("Positive Pool Cash by Physical Constraint Family (A$m)", "Top 12 Rent-Weighted Generators Across NEM Corridors (A$m)"),
    )
    reg = fc[fc["direction"].isin(["QLDNSW", "VICNSW", "VICSA", "NSWQLD", "NSWVIC", "SAVIC"])].copy()
    top_fams = ["Voltage Stability", "Thermal", "Transient Stability", "ROCOF / UFLS / FCAS", "MNSP Ramp / Bid Envelope", "NRM / Discretionary", "Unconstrained / Loss-Coupled"]
    reg["fam_clean"] = np.where(reg["constraint_family"].isin(top_fams), reg["constraint_family"], "Other / Test Limit")
    piv = reg.pivot_table(index="direction", columns="fam_clean", values="positive_cash", aggfunc="sum", fill_value=0.0) / 1e6
    piv = piv.reindex(["SAVIC", "NSWQLD", "NSWVIC", "VICSA", "VICNSW", "QLDNSW"]).fillna(0.0)

    fam_cols = [
        ("Voltage Stability", NAVY),
        ("Thermal", ORANGE),
        ("Transient Stability", BLUE),
        ("ROCOF / UFLS / FCAS", TEAL),
        ("MNSP Ramp / Bid Envelope", AMBER),
        ("NRM / Discretionary", VIOLET),
        ("Unconstrained / Loss-Coupled", "#cbd5e1"),
        ("Other / Test Limit", "#64748b"),
    ]
    for fname, col in fam_cols:
        if fname in piv.columns:
            fig.add_trace(go.Bar(y=piv.index, x=piv[fname], name=fname, orientation="h", marker_color=col), row=1, col=1)

    top_du = du.sort_values("rent_weighted_aud", ascending=False).head(12).iloc[::-1]
    top_du["lbl"] = top_du["DUID"] + " (" + top_du["link"] + " · " + top_du["tech"] + ")"
    tech_col = {"Hydro": NAVY, "BESS": VIOLET, "Solar": AMBER, "Wind": TEAL, "Coal": SLATE, "Gas": ORANGE}
    fig.add_trace(
        go.Bar(
            y=top_du["lbl"],
            x=top_du["rent_weighted_aud"] / 1e6,
            orientation="h",
            marker_color=[tech_col.get(t, BLUE) for t in top_du["tech"]],
            name="Rent Weight (A$m)",
            showlegend=False,
        ),
        row=1, col=2,
    )
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title_text="Positive Pool Cash (A$m)", row=1, col=1, gridcolor="#eef3f7")
    fig.update_xaxes(title_text="Tight-Headroom Rent Weight (A$m)", row=1, col=2, gridcolor="#eef3f7")
    _apply_white(fig, height=470, margin=dict(l=72, r=24, t=68, b=46))
    return chart_spec(
        "e07",
        "Exhibit 7 · Constraint Family Settlement Attribution and Top Rent-Weighted DUIDs",
        "A$ millions · September 2024 to June 2026",
        "Voltage stability and thermal equations dominate QLD to NSW and VIC to NSW cash, while transient stability and ROCOF/UFLS constraints anchor VIC to SA. Dispatchable hydro (TUMUT3, UPPTUMUT) and batteries (KESSB1, MREHA3) dominate tight-headroom economic rent weights.",
        "v2_constraint_family_cash.csv",
        fig,
    )


def chart_e08_setters_and_scarcity() -> dict:
    sq = pd.read_csv(EV / "ext_legacy_report_setter_quarterly.csv")
    bd = pd.read_csv(EV / "ext_legacy_report_band_decomposition.csv")

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.12,
        subplot_titles=("NSW Marginal Price-Setter Weight by Technology (%)", "Ex-2022 Cap-Band (>$300/MWh) Share of Positive Pool Cash (%)"),
    )
    nsw = sq[sq["region"] == "NSW"].sort_values("quarter")
    fig.add_trace(go.Scatter(x=nsw["quarter"], y=100 * nsw["setter_share_battery"], name="BESS (Battery)", mode="lines+markers", line=dict(color=VIOLET, width=2.8)), row=1, col=1)
    fig.add_trace(go.Scatter(x=nsw["quarter"], y=100 * nsw["setter_share_black coal"], name="Black Coal", mode="lines+markers", line=dict(color=SLATE, width=2.2)), row=1, col=1)
    fig.add_trace(go.Scatter(x=nsw["quarter"], y=100 * nsw["setter_share_hydro"], name="Hydro", mode="lines+markers", line=dict(color=BLUE, width=2.0)), row=1, col=1)
    fig.add_trace(go.Scatter(x=nsw["quarter"], y=100 * nsw["setter_share_gas"], name="Gas", mode="lines+markers", line=dict(color=ORANGE, width=1.8, dash="dash")), row=1, col=1)

    ex22 = bd[(bd["period"] == "ex_2022") & (~bd["notional"].astype(bool))].copy()
    ex22 = ex22.sort_values("cap_cash_share", ascending=True)
    fig.add_trace(
        go.Bar(y=ex22["direction"], x=100 * ex22["cap_cash_share"], name="Cap Band (>$300/MWh) Cash %", orientation="h", marker_color=ORANGE),
        row=1, col=2,
    )
    fig.add_trace(
        go.Bar(y=ex22["direction"], x=100 * ex22["cap_frequency"], name="Cap Band Interval Freq %", orientation="h", marker_color=NAVY),
        row=1, col=2,
    )
    fig.update_xaxes(tickangle=-35, row=1, col=1)
    fig.update_yaxes(title_text="% of setter weight", row=1, col=1, gridcolor="#eef3f7")
    fig.update_xaxes(title_text="% share (ex-2022)", row=1, col=2, gridcolor="#eef3f7")
    _apply_white(fig, height=430, margin=dict(l=58, r=24, t=64, b=68))
    return chart_spec(
        "e08",
        "Exhibit 8 · Structural Shift to BESS Price Setting and Extreme Scarcity-Band Cash Concentration",
        "Quarterly setter share (%) & ex-2022 cap-band share (%) · 2021 Q4 to 2026 Q2",
        "Battery energy storage rose from 3.0% to 50.4% of NSW marginal price-setter weight between 2021 Q4 and 2026 Q2, displacing coal at the margin. Outside the 2022 crisis, roughly 2% of intervals above A$300/MWh generate 35% to 53% of positive SRA pool cash.",
        "ext_legacy_report_setter_quarterly.csv",
        fig,
    )


def _border_driver_pair_chart(
    cid: str,
    border: str,
    title: str,
    subtitle: str,
    note: str,
    primary_asset: str,
    primary_dir: str,
    rev_dir: str,
) -> dict:
    dm = pd.read_csv(EV / "v2_cross_regional_driver_matrix.csv")
    sb = pd.read_csv(EV / "v2_season_block_profiles.csv")

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.16,
        subplot_titles=(f"{primary_asset} Driver Contrasts: Binding Share Δ (pp)", f"{primary_asset} ({primary_dir}) Seasonal × Block Bind Share (%)"),
    )
    g_fwd = dm[(dm["asset"] == primary_asset) & (dm["direction"] == primary_dir)].sort_values("bind_pp")
    g_rev = dm[(dm["asset"] == primary_asset) & (dm["direction"] == rev_dir)].set_index("driver_label").reindex(g_fwd["driver_label"])

    fig.add_trace(go.Bar(y=g_fwd["driver_label"], x=g_fwd["bind_pp"], name=f"{primary_dir} (pp)", orientation="h", marker_color=NAVY), row=1, col=1)
    fig.add_trace(go.Bar(y=g_fwd["driver_label"], x=g_rev["bind_pp"], name=f"{rev_dir} (pp)", orientation="h", marker_color=ORANGE), row=1, col=1)

    seasons = ["Summer", "Autumn", "Winter", "Spring"]
    blocks = ["overnight", "morning", "midday", "evening"]
    p_sb = sb[(sb["asset"] == primary_asset) & (sb["direction"] == primary_dir)].pivot(index="season", columns="block", values="bind_pct").reindex(index=seasons, columns=blocks)
    z = p_sb.to_numpy()
    txt = [[f"{v:.0f}%" if pd.notna(v) else "—" for v in row] for row in z]
    fig.add_trace(
        go.Heatmap(
            z=z, x=["Overnight", "Morning", "Midday", "Evening"], y=seasons,
            text=txt, texttemplate="%{text}", textfont=dict(size=11.5),
            colorscale=[[0.0, "#f8fafc"], [0.5, "#93c5fd"], [1.0, "#1b4965"]],
            zmin=0, zmax=70, showscale=False,
        ),
        row=1, col=2,
    )
    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="Binding Share Δ (pp)", zeroline=True, zerolinecolor="#102a43", row=1, col=1, gridcolor="#eef3f7")
    fig.update_yaxes(autorange="reversed", row=1, col=2)
    _apply_white(fig, height=430, margin=dict(l=210, r=24, t=62, b=46))
    return chart_spec(cid, title, subtitle, note, "v2_cross_regional_driver_matrix.csv", fig)


def chart_e09_northern_border() -> dict:
    return _border_driver_pair_chart(
        "e09",
        "Northern Border",
        "Exhibit 9 · Northern Border (QNI & Directlink): Cross-Regional Driver Contrasts and Seasonal Clock",
        "Binding share Δ (pp) & seasonal block bind frequency (%) · September 2024 to June 2026",
        "Southbound QNI binding peaks during Autumn and Winter evenings under NSW residual demand and coal deficits, whereas high southern wind and strong northbound VNI flows into NSW actively relieve southbound QNI congestion and push Directlink and QNI northward at midday.",
        "QNI", "QLDNSW", "NSWQLD",
    )


def chart_e10_central_spine() -> dict:
    dm = pd.read_csv(EV / "v2_cross_regional_driver_matrix.csv")
    qr = pd.read_csv(EV / "v2_quarterly_reconciliation.csv")

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.14,
        subplot_titles=("VNI Driver Contrasts: VIC→NSW vs. NSW→VIC (Bind Δ pp)", "Quarterly VNI Pool Cash: Positive Scarcity vs. Negative Residue (A$m)"),
    )
    g_n = dm[(dm["asset"] == "VNI") & (dm["direction"] == "VICNSW")].sort_values("bind_pp")
    g_s = dm[(dm["asset"] == "VNI") & (dm["direction"] == "NSWVIC")].set_index("driver_label").reindex(g_n["driver_label"])
    fig.add_trace(go.Bar(y=g_n["driver_label"], x=g_n["bind_pp"], name="VIC→NSW (pp)", orientation="h", marker_color=NAVY), row=1, col=1)
    fig.add_trace(go.Bar(y=g_n["driver_label"], x=g_s["bind_pp"], name="NSW→VIC (pp)", orientation="h", marker_color=ORANGE), row=1, col=1)

    q_vn = qr[qr["direction"] == "VICNSW"].sort_values("quarter")
    q_nv = qr[qr["direction"] == "NSWVIC"].sort_values("quarter")
    fig.add_trace(go.Bar(x=q_vn["quarter"], y=q_vn["positive_cash_v2"] / 1e6, name="VIC→NSW Pos Cash (A$m)", marker_color=BLUE), row=1, col=2)
    fig.add_trace(go.Bar(x=q_nv["quarter"], y=q_nv["negative_cash_v2"] / 1e6, name="NSW→VIC Neg Cash (A$m)", marker_color=RED), row=1, col=2)
    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="Binding Share Δ (pp)", zeroline=True, row=1, col=1, gridcolor="#eef3f7")
    fig.update_xaxes(tickangle=-40, row=1, col=2)
    fig.update_yaxes(title_text="A$ millions / quarter", row=1, col=2, gridcolor="#eef3f7")
    _apply_white(fig, height=440, margin=dict(l=210, r=24, t=64, b=68))
    return chart_spec(
        "e10",
        "Exhibit 10 · Central Spine (VNI): Bidirectional Driver Asymmetry and Negative-Residue Exposure",
        "Binding share Δ (pp) & quarterly settled pool cash (A$m) · 2021 Q4 to 2026 Q2",
        "VNI is structurally asymmetric: VIC to NSW binds 39.9% of intervals on NSW evening residual demand, VIC/SA wind surpluses, and NOS outages, while NSW to VIC generates -A$169.8m in cumulative negative residues requiring AEMO NRM clamping.",
        "v2_quarterly_reconciliation.csv",
        fig,
    )


def chart_e11_southern_ring_pec() -> dict:
    dm = pd.read_csv(EV / "v2_cross_regional_driver_matrix.csv")
    pec = pd.read_csv(EV / "ext_pec_pec_loop_settlement_bridge.csv")

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.14,
        subplot_titles=("Heywood vs. Murraylink (VIC→SA): Driver Contrasts (Bind Δ pp)", "EnergyConnect (PEC) Loop Settlement Redistribution (A$m)"),
    )
    g_h = dm[(dm["asset"] == "Heywood") & (dm["direction"] == "VICSA")].sort_values("bind_pp")
    g_m = dm[(dm["asset"] == "Murraylink") & (dm["direction"] == "VICSA")].set_index("driver_label").reindex(g_h["driver_label"])
    fig.add_trace(go.Bar(y=g_h["driver_label"], x=g_h["bind_pp"], name="Heywood VIC→SA", orientation="h", marker_color=NAVY), row=1, col=1)
    fig.add_trace(go.Bar(y=g_h["driver_label"], x=g_m["bind_pp"], name="Murraylink VIC→SA", orientation="h", marker_color=AMBER), row=1, col=1)

    short_reg = ["Pre-PEC (0 MW)", "150 MW Stage", "350 MW Stage", "800 MW Full"]
    fig.add_trace(go.Bar(x=short_reg, y=pec["loop_VICNSW_m"], name="VIC→NSW Loop", marker_color=NAVY), row=1, col=2)
    fig.add_trace(go.Bar(x=short_reg, y=pec["loop_VICSA_m"], name="VIC→SA Loop", marker_color=BLUE), row=1, col=2)
    fig.add_trace(go.Bar(x=short_reg, y=pec["loop_SANSW_m"] + pec["loop_NSWSA_m"], name="New PEC (NSW↔SA)", marker_color=ORANGE), row=1, col=2)
    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="Binding Share Δ (pp)", zeroline=True, row=1, col=1, gridcolor="#eef3f7")
    fig.update_yaxes(title_text="A$ millions (22m basis)", row=1, col=2, gridcolor="#eef3f7")
    _apply_white(fig, height=440, margin=dict(l=210, r=24, t=64, b=50))
    return chart_spec(
        "e11",
        "Exhibit 11 · Southern Ring (Heywood, Murraylink & EnergyConnect): Driver Divergence and ERC0386 Loop Bridge",
        "Binding share Δ (pp) & ERC0386 ring settlement cash (A$m) · September 2024 to June 2026",
        "Restoring unconditional NW VIC inland solar telemetry exposes Murraylink's distinct midday solar sensitivity relative to Heywood. Right panel integrates audited PEC v2 ERC0386 loop settlement scenarios as EnergyConnect scales from 150 MW to 800 MW.",
        "ext_pec_pec_loop_settlement_bridge.csv",
        fig,
    )


def chart_e12_bass_strait() -> dict:
    return _border_driver_pair_chart(
        "e12",
        "Bass Strait",
        "Exhibit 12 · Bass Strait (Basslink): Bidirectional Hydro-Wind Arbitrage and Seasonal Clock",
        "Binding share Δ (pp) & seasonal block bind frequency (%) · September 2024 to June 2026",
        "Basslink swings cleanly with Victorian and South Australian wind surpluses: SA wind and Heywood imports into VIC push Basslink southbound (VIC to TAS binds 39.2% of intervals) while Victorian evening residual demand pulls hydro exports northward.",
        "Basslink", "VICTAS", "TASVIC",
    )


def chart_e13_sra_bid_stacks() -> dict:
    ss = pd.read_csv(EV / "v2_sra_bid_summary.csv")
    reg = ss[ss["direction"].isin(["QLDNSW", "VICNSW", "VICSA", "NSWQLD", "SAVIC", "NSWVIC"])].copy()
    reg = reg.sort_values("mean_realised_aud", ascending=True)

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.14,
        subplot_titles=("Bid Stack Depth vs. Clearing & Realised Payout (A$/unit)", "Realised / Clearing Payout Ratio: All vs. Ex-2022 vs. 2022"),
    )
    fig.add_trace(go.Bar(y=reg["direction"], x=reg["median_bid_p50_aud"], name="Median Bid (P50)", orientation="h", marker_color="#cbd5e1"), row=1, col=1)
    fig.add_trace(go.Bar(y=reg["direction"], x=reg["mean_clearing_aud"], name="Auction Clearing", orientation="h", marker_color=BLUE), row=1, col=1)
    fig.add_trace(go.Bar(y=reg["direction"], x=reg["median_bid_p90_aud"], name="Top-Decile Bid (P90)", orientation="h", marker_color=AMBER), row=1, col=1)
    fig.add_trace(go.Bar(y=reg["direction"], x=reg["mean_realised_aud"], name="Realised Payout", orientation="h", marker_color=NAVY), row=1, col=1)

    fig.add_trace(go.Bar(y=reg["direction"], x=reg["realised_to_clearing_all"], name="All Quarters", orientation="h", marker_color=NAVY), row=1, col=2)
    fig.add_trace(go.Bar(y=reg["direction"], x=reg["realised_to_clearing_ex2022"], name="Ex-2022", orientation="h", marker_color=TEAL), row=1, col=2)
    fig.add_trace(go.Bar(y=reg["direction"], x=reg["realised_to_clearing_2022"], name="2022 Crisis", orientation="h", marker_color=ORANGE), row=1, col=2)
    fig.add_vline(x=1.0, line_dash="dash", line_color=RED, row=1, col=2)

    fig.update_layout(barmode="group")
    fig.update_xaxes(title_text="A$ per SRA unit", row=1, col=1, gridcolor="#eef3f7")
    fig.update_xaxes(title_text="Realised / Clearing Multiple (×)", row=1, col=2, gridcolor="#eef3f7")
    _apply_white(fig, height=440, margin=dict(l=76, r=24, t=66, b=46))
    return chart_spec(
        "e13",
        "Exhibit 13 · SRA Auction Bid-Stack Microstructure and Realised-to-Clearing Payout Multiples",
        "A$/unit & realised multiple across 215,908 bid rows (22 auctions) · 2021 Q4 to 2026 Q2",
        "Aggregating all 21 local SRA auction bid-stack archives confirms persistent under-clearing relative to realised residue payouts across major import paths, though 2022 crisis multiples heavily skew long-run averages relative to ex-2022 normal regimes.",
        "v2_sra_bid_summary.csv",
        fig,
    )


def chart_e14_hedging_and_timeline() -> dict:
    he = pd.read_csv(EV / "ext_val_hedge_effectiveness.csv")
    qr = pd.read_csv(EV / "v2_quarterly_reconciliation.csv")

    fig = make_subplots(
        rows=1, cols=2, horizontal_spacing=0.14,
        subplot_titles=("Weekly Spread Hedge Effectiveness (SRA Variance Reduction %)", "19-Quarter Regulated SRA Pool Cash: Pre-Coverage vs. Physical Window"),
    )
    he = he.sort_values("variance_reduction", ascending=True)
    fig.add_trace(
        go.Bar(y=he["direction"], x=100 * he["variance_reduction"], name="Variance Reduction (%)", orientation="h", marker_color=NAVY),
        row=1, col=1,
    )

    reg_q = qr[~qr["notional"].astype(bool)].groupby("quarter", as_index=False)[["positive_cash_v2", "negative_cash_v2"]].sum().sort_values("quarter")
    is_cov = reg_q["quarter"] >= "2024Q4"
    fig.add_trace(
        go.Bar(x=reg_q["quarter"], y=reg_q["positive_cash_v2"] / 1e6, name="Positive Pool Cash (A$m)",
               marker_color=[NAVY if c else "#94a3b8" for c in is_cov]),
        row=1, col=2,
    )
    fig.add_trace(
        go.Bar(x=reg_q["quarter"], y=reg_q["negative_cash_v2"] / 1e6, name="Negative Residue (A$m)", marker_color=RED),
        row=1, col=2,
    )
    fig.update_xaxes(title_text="Weekly variance reduction (%)", row=1, col=1, gridcolor="#eef3f7")
    fig.update_xaxes(tickangle=-40, row=1, col=2)
    fig.update_yaxes(title_text="A$ millions / quarter", row=1, col=2, gridcolor="#eef3f7")
    _apply_white(fig, height=430, margin=dict(l=76, r=24, t=64, b=68))
    return chart_spec(
        "e14",
        "Exhibit 14 · SRA Hedge Effectiveness and Nineteen-Quarter Settlement Trajectory",
        "Variance reduction (%) & quarterly regulated pool cash (A$m) · 2021 Q4 to 2026 Q2",
        "SRA units eliminate 52%–59% of weekly spread variance on QLD to NSW and VIC to SA but only 6%–19% on VNI and SA to VIC due to physical curtailment and negative-residue dilution. Right panel highlights the explicit boundary between pre-coverage history (grey) and the repaired physical-state window (navy).",
        "v2_quarterly_reconciliation.csv",
        fig,
    )


def all_charts() -> dict[str, dict]:
    builders = [
        chart_e01_coverage_repair,
        chart_e02_cash_waterfall,
        chart_e03_driver_heatmap,
        chart_e04_shapley_dominance,
        chart_e05_joint_regimes,
        chart_e06_anatomy_and_cascades,
        chart_e07_families_and_duids,
        chart_e08_setters_and_scarcity,
        chart_e09_northern_border,
        chart_e10_central_spine,
        chart_e11_southern_ring_pec,
        chart_e12_bass_strait,
        chart_e13_sra_bid_stacks,
        chart_e14_hedging_and_timeline,
    ]
    out = {}
    for fn in builders:
        spec = fn()
        out[spec["id"]] = spec
    return out
