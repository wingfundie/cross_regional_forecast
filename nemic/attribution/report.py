"""Stage report: render the congestion attribution study from cached evidence and the analysis panel.

Report-only aggregates are written to `reports/congestion_attribution_v1/evidence/report_*.csv` so every
number in the text traces to a committed file. Nothing here fits a model or downloads data.
"""
import argparse
import json
import re
from hashlib import sha256
from html import escape

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from plotly.offline import get_plotlyjs

from nemic.attribution.common import (CAP_STRIKE, COAL_COST, COAL_MIN_LOAD, COAL_STRESS_2022, DATA, DIRECTIONS, EVIDENCE,
                                      GAS_HEAT_RATE, GAS_HUB, HEDGE_CASES, REPORT, ROOT, sha, write_json)
from nemic.attribution.portfolios import LOW_PRICE, MASS_MARKET_FRACTION
from nemic.attribution.stack import HYDRO_COAL_ADDER, HYDRO_EVENING_GAS_FACTOR, NATURAL_DEADBAND
from nemic.attribution.views import SHIFT
from nemic.congestion.presentation import ASSETS, PRIOR, _Document, _num
from reports.interregional_valuation_research_v3 import report_theme as theme

PANEL = DATA / "panel"
CONTEXT = EVIDENCE / "context"
DRIVERS = ROOT / "reports/congestion_drivers/evidence"
QUARTERS = [str(q) for q in pd.period_range("2021Q4", "2026Q2", freq="Q")]
MAIN = ("VICNSW", "NSWVIC", "QLDNSW", "NSWQLD", "VICSA", "SAVIC")
BASSLINK = ("TASVIC", "VICTAS")
BANDS = ("energy", "cap")
SUBSTATES = ("dest_only", "both", "origin_only")
SPREADS = ("swap_spread", "clipped_spread", "capcap_spread", "dest_cap_payout")
BLOCK_HOURS = {"midday": 5, "evening": 5, "overnight": 14}
PERIOD_NAMES = {"all": "Full window", "2022": "2022 only", "ex_2022": "Excluding 2022"}
TECH_COLOURS = {"black coal": "#4a4f57", "brown coal": "#8a6a4f", "gas": "#ce9a48", "hydro": "#5696b9",
                "VRE": "#268a87", "cap": "#b5443b", "battery": "#8370b4", "wind": "#268a87", "solar": "#e0c341",
                "black_coal": "#4a4f57", "brown_coal": "#8a6a4f"}
BAND_COLOURS = {"energy": "#5696b9", "cap": "#b5443b"}
RECENT = QUARTERS[-4:]
WINDOW = "October 2021 to June 2026"

SOURCES = [
    ("bands", "Residue bands by direction, quarter and band, with reconciliation checks", "evidence/residue_bands_quarterly.csv"),
    ("prior", "Earlier published figures recomputed on this panel, with flagged differences", "evidence/prior_findings_check.csv"),
    ("v3", "Interregional valuation research v3, report and evidence", "../interregional_valuation_research_v3/README.md"),
    ("drivers", "The conditions behind congestion, congestion-drivers report, December 2026", "../congestion_drivers/report.md"),
    ("qcash", "Quarter-ahead unit cash and spread legs", "../congestion_drivers/evidence/quarter_ahead_cash.csv"),
    ("qhedge", "Held-out quarterly cap hedge residuals", "../congestion_drivers/evidence/quarter_ahead_hedges.csv"),
    ("qscores", "Block-model auction benchmark scores", "../congestion_drivers/evidence/quarter_benchmark_scores.csv"),
    ("replay", "Dispatch replay cases and gate results", "../congestion_drivers/evidence/replay_catalog.json"),
    ("decomp", "Band decomposition by direction and period", "evidence/report_band_decomposition.csv"),
    ("capq", "Quarterly unit cash and spread legs by direction", "evidence/report_cap_quarterly.csv"),
    ("stack", "Regional stack states by quarter, block and hedge case", "evidence/stack_states_quarterly.csv"),
    ("setterq", "Observed NEMDE setter shares by region and quarter", "evidence/report_setter_quarterly.csv"),
    ("confusion", "Assumed against observed marginal technology by region and block", "evidence/setter_confusion.csv"),
    ("remote", "Residue earned in intervals whose destination setter weight was entirely remote, by direction and year",
     "evidence/remote_setter_residue.csv"),
    ("agreement", "Setter agreement before and after the coal minimum-load tier", "evidence/report_setter_agreement.csv"),
    ("gas", "Daily STTM and DWGM gas prices", "evidence/context/gas_daily.csv"),
    ("coal", "Newcastle coal export price and the AUD exchange rate", "evidence/context/coal_newc_monthly.csv"),
    ("lgc", "LGC quarter-end spot prices reported by the Clean Energy Regulator", "evidence/context/lgc_quarterly.csv"),
    ("events", "Dated coal, gas, closure and market events", "evidence/context/policy_events.csv"),
    ("costs", "Regional offer costs used by the assumed stack, by year", "evidence/report_marginal_costs.csv"),
    ("ctxsrc", "Context source files with bytes and SHA-256", "evidence/context/sources.json"),
    ("natural", "Natural against observed flow by direction, joint class and relation", "evidence/natural_flow_summary.csv"),
    ("states", "Day-block values by direction, season, block and joint class", "evidence/state_values.csv"),
    ("desttech", "Day-block values by destination marginal technology", "evidence/report_dest_state_values.csv"),
    ("positions", "Portfolio positions by region, quarter and block", "evidence/portfolio_positions.csv"),
    ("possum", "Portfolio positions summarised for 2022 and the last four quarters", "evidence/report_position_summary.csv"),
    ("cover", "Revealed cover by portfolio, region and quarter", "evidence/revealed_cover.csv"),
    ("coown", "Constraint co-ownership by direction and band", "evidence/constraint_coownership.csv"),
    ("pflow", "Destination gentailer position against flow and residue", "evidence/portfolio_flow_relation.csv"),
    ("retail", "Retail small-customer shares by portfolio, region and year", "evidence/retail_shares.csv"),
    ("registry", "Dated DUID registry with portfolio and fuel", "evidence/unit_registry.csv"),
    ("qview", "Quarter view worked examples for QLDNSW and VICNSW", "evidence/quarter_view_examples.csv"),
    ("qtotals", "Quarter view totals by band and spread leg", "evidence/report_quarter_view_totals.csv"),
    ("basslink", "Basslink notional residue by year", "evidence/report_basslink_notional.csv"),
    ("pec", "EnergyConnect commissioning windows", "../congestion_drivers/evidence/pec_commissioning_windows.csv"),
    ("stress", "Commissioning stress quarter, 2027Q1", "../congestion_drivers/evidence/quarter_commissioning_stress.json"),
    ("demand", "Operational demand reconstruction against the drivers panel", "evidence/demand_reconstruction.csv"),
    ("archives", "AEMO archive files used by the dispatch and setter stages, with bytes and SHA-256", "evidence/report_source_archives.csv"),
    ("spec", "Congestion attribution v1 study specification", "../../execution/congestion_attribution_v1/SPEC.md"),
    ("bidplan", "Offer data plan and decision gate", "../../execution/congestion_attribution_v1/BID_DATA_PLAN.md"),
    ("sra", "AEMO, Guide to settlements residue auction",
     "https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/market-operations/settlements-and-payments/settlements/settlements-residue-auction/guide-to-settlements-residue-auction"),
]
SOURCE_HREF = {key: (label, href) for key, label, href in SOURCES}


def pct(value, digits=1):
    return "n/a" if pd.isna(value) else f"{100 * value:.{digits}f}%"


def aud(value, digits=0):
    if pd.isna(value):
        return "n/a"
    return ("-" if value < 0 else "") + "A$" + _num(abs(value), digits)


def spread(value):
    return "n/a" if pd.isna(value) else f"{value:,.2f}"


def periods(frame, year):
    yield "all", frame
    yield "2022", frame[year == 2022]
    yield "ex_2022", frame[year != 2022]


def quarter_ticks(ax, labels):
    ax.set_xticks(range(len(labels)), labels, rotation=90)


class Report:
    """Exhibit numbering, citations and derived evidence on top of the congestion report document."""

    def __init__(self, output_dir):
        self.doc = _Document(output_dir)
        self.exhibits = 0
        self.findings = []
        self.numbers = {}

    def cite(self, *keys):
        """Number sources in order of first citation."""
        for k in keys:
            self.numbers.setdefault(k, len(self.numbers) + 1)
        return " ".join(f"[{self.numbers[k]}]" for k in keys)

    def section(self, anchor, title):
        self.doc.section(anchor, title)

    def p(self, text, *keys):
        self.doc.paragraph(text + (" " + self.cite(*keys) if keys else ""))

    def derive(self, frame, name):
        path = EVIDENCE / f"report_{name}.csv"
        frame.to_csv(path, index=False, float_format="%.6g")
        return frame

    def table(self, caption, note, headings, rows, *keys):
        self.exhibits += 1
        title = f"Exhibit {self.exhibits}. {caption}"
        note = note + " " + self.cite(*keys)
        self.doc.html.append(f'<p class="exhibit-title" id="exhibit-{self.exhibits}"><strong>{escape(title)}</strong></p>')
        self.doc.md.append(f"**{title}**")
        self.doc.table(headings, rows)
        self.doc.html.append(f'<p class="figure-note">{escape(note)}</p>')
        self.doc.md.append(f"*{note}*")

    def figure(self, fig, caption, note, *keys, hover=None):
        self.exhibits += 1
        self.doc.figure(fig, f"Exhibit {self.exhibits}. {caption}", note + " " + self.cite(*keys))
        if hover is not None:
            self._relabel(hover)

    def _relabel(self, labels):
        """Hover text for charts whose x axis is an integer day or month index with sparse tick labels."""
        html = self.doc.html[-1]
        match = re.search(r'<script type="application/json">(.*?)</script>', html, re.S)
        spec = json.loads(match.group(1))
        for trace in spec["data"]:
            if trace.get("type") == "scatter" and isinstance(trace.get("x"), list):
                trace["customdata"] = [labels[int(round(x))] for x in trace["x"]]
        text = json.dumps(spec, separators=(",", ":")).replace("<", r"\u003c")
        self.doc.html[-1] = html[:match.start(1)] + text + html[match.end(1):]


def load():
    ev = {p.stem: pd.read_csv(p) for p in EVIDENCE.glob("*.csv") if not p.stem.startswith("report_")}
    ev["db"] = pd.read_parquet(PANEL / "direction_blocks.parquet")
    ev["pb"] = pd.read_parquet(PANEL / "pair_blocks.parquet")
    for key in ("db", "pb"):
        ev[key]["direction"] = ev[key].direction.astype(str)
        ev[key]["quarter"] = ev[key].quarter.astype(str)
        ev[key]["year"] = ev[key].day.dt.year
    return ev


# ---------------------------------------------------------------- derived evidence

def band_decomposition(db):
    rows = []
    for d, g in db.groupby("direction"):
        for period, x in periods(g, g.year):
            n, q = x.intervals.sum(), x.quarter.nunique()
            row = {"direction": d, "period": period, "quarters": q, "day_blocks": len(x), "intervals": n,
                   "notional": bool(x.notional.any())}
            for b in BANDS:
                sep = x[f"{b}_sep_intervals"].sum()
                lossless, cash = x[f"{b}_lossless_aud"].sum(), x[f"{b}_cash_aud"].sum()
                row.update({
                    f"{b}_intervals": x[f"{b}_intervals"].sum(), f"{b}_sep_intervals": sep,
                    f"{b}_frequency": sep / n,
                    f"{b}_severity": (x[f"{b}_severity"].fillna(0) * x[f"{b}_sep_intervals"]).sum() / sep if sep else np.nan,
                    f"{b}_volume": (x[f"{b}_volume"].fillna(0) * x[f"{b}_sep_intervals"]).sum() / sep if sep else np.nan,
                    f"{b}_lossless_aud": lossless, f"{b}_cash_aud": cash,
                    f"{b}_loss_share": 1 - cash / lossless if lossless else np.nan,
                    f"{b}_quarter_unit_aud": (x[f"{b}_cash_aud"] * x.unit_proportion).sum() / q})
            row["cap_cash_share"] = row["cap_cash_aud"] / (row["cap_cash_aud"] + row["energy_cash_aud"])
            row["quarter_unit_aud"] = x.cash_per_unit_aud.sum() / q
            for s in SPREADS:
                row[s] = (x[s] * x.intervals).sum() / n
            row["origin_cap_payout"] = row["dest_cap_payout"] - row["capcap_spread"]
            cap_n = row["cap_intervals"]
            for sub in SUBSTATES:
                row[f"cap_{sub}_interval_share"] = x[f"cap_{sub}_intervals"].sum() / cap_n if cap_n else np.nan
                row[f"cap_{sub}_cash_share"] = (x[f"cap_{sub}_cash_aud"].sum() / row["cap_cash_aud"]
                                                if row["cap_cash_aud"] else np.nan)
            rows.append(row)
    return pd.DataFrame(rows)


def cap_quarterly(bands):
    a = bands[(bands.band == "all")].set_index(["direction", "quarter"])
    def leg(band):
        return bands[(bands.band == band) & (bands.substate == "all")].set_index(["direction", "quarter"]).cash_per_unit_aud
    out = pd.DataFrame({"unit_cash_aud": a.cash_per_unit_aud, "energy_unit_aud": leg("energy"), "cap_unit_aud": leg("cap"),
                        "swap_spread": a.swap_spread, "clipped_spread": a.clipped_spread,
                        "capcap_spread": a.capcap_spread, "dest_cap_payout": a.dest_cap_payout,
                        "notional": a.notional}).reset_index()
    out["year_2022"] = out.quarter.str.startswith("2022")
    return out


def corr(x, y):
    return float(np.corrcoef(x, y)[0, 1]) if len(x) > 2 else np.nan


def setter_quarterly(stack):
    s = stack[stack.case == "base"].copy()
    s["w"] = s.day_blocks * s.block.map(BLOCK_HOURS)
    cols = [c for c in s.columns if c.startswith("setter_share_") or c.startswith("avail_") or c.startswith("cleared_")]
    out = s.groupby(["region", "quarter"]).apply(
        lambda g: pd.Series({c: np.average(g[c], weights=g.w) for c in cols}), include_groups=False)
    return out.reset_index()


def setter_agreement(after, before):
    def agree(x):
        x = x.assign(match=(x.assumed_tech == x.observed_tech) * x.weight_intervals)
        return x.groupby(["region", "block"]).apply(lambda g: g.match.sum() / g.weight_intervals.sum(), include_groups=False)
    out = pd.DataFrame({"agreement_after": agree(after), "agreement_before": agree(before)}).reset_index()
    out["change"] = out.agreement_after - out.agreement_before
    return out


def marginal_costs(gas, lgc):
    g = gas.assign(year=gas.date.str[:4]).pivot_table(index="year", columns="series", values="value", aggfunc="mean")
    q = lgc.assign(year=lgc.period.str[:4]).groupby("year").value.mean()
    rows = []
    for year in g.index:
        for region in ("NSW", "QLD", "VIC", "SA", "TAS"):
            hub = GAS_HUB[region]
            gas_cost = GAS_HEAT_RATE * g.loc[year, hub]
            coal_region = region if region in COAL_COST else "VIC"
            rows.append({"year": year, "region": region, "gas_hub": hub, "gas_aud_gj": g.loc[year, hub],
                         "gas_gap_to_dwgm_aud_gj": g.loc[year, hub] - g.loc[year, "DWGM"],
                         "gas_cost": gas_cost, "hydro_evening_cost": HYDRO_EVENING_GAS_FACTOR * gas_cost,
                         "hydro_other_cost": COAL_COST[coal_region] + HYDRO_COAL_ADDER,
                         "coal_cost": COAL_COST.get(region, np.nan),
                         "coal_cost_2022_stress": COAL_STRESS_2022.get(region, np.nan) if year == "2022" else np.nan,
                         "vre_cost": -q.get(year, np.nan), "coal_min_load_cost": -q.get(year, np.nan) - 1.0})
    return pd.DataFrame(rows)


def dest_state_values(pb):
    pb = pb[pb.direction.isin(MAIN)].assign(
        energy_unit=lambda x: x.energy_cash_aud * x.unit_proportion, cap_unit=lambda x: x.cap_cash_aud * x.unit_proportion)
    rows = []
    for period, x in (("all", pb), ("ex_2022", pb[~pb.year_2022])):
        total = x.groupby("direction").cash_per_unit_aud.sum()
        block_n = x.groupby(["direction", "block"], observed=True).size()
        for (d, b, t), g in x.groupby(["direction", "block", "dest_marginal_tech"], observed=True):
            rows.append({"period": period, "direction": d, "block": b, "dest_marginal_tech": t, "day_blocks": len(g),
                         "share_of_block_days": len(g) / block_n[(d, b)],
                         "energy_unit_mean_aud": g.energy_unit.mean(), "cap_unit_mean_aud": g.cap_unit.mean(),
                         "cash_unit_p10_aud": g.cash_per_unit_aud.quantile(.1), "cash_unit_p90_aud": g.cash_per_unit_aud.quantile(.9),
                         "share_of_direction_cash": g.cash_per_unit_aud.sum() / total[d],
                         "swap_spread_mean": g.swap_spread.mean(), "clipped_spread_mean": g.clipped_spread.mean(),
                         "capcap_spread_mean": g.capcap_spread.mean()})
    return pd.DataFrame(rows)


def position_summary(pp):
    cols = ["available_mw", "cleared_mw", "retail_load_mw", "swaps_base_mw", "caps_base_mw",
            "net_low_mw", "net_base_mw", "net_full_mw"]
    rows = []
    for label, quarters in (("2022", [q for q in QUARTERS if q.startswith("2022")]), ("last four quarters", RECENT)):
        x = pp[pp.quarter.isin(quarters)]
        for (r, p), g in x.groupby(["region", "portfolio"]):
            rows.append({"period": label, "region": r, "portfolio": p,
                         **{c: np.average(g[c], weights=g.hours) for c in cols}})
    return pd.DataFrame(rows)


def quarter_view_totals(qv):
    rows = []
    x = qv[qv.joint_class != "total"]
    totals = qv[qv.joint_class == "total"].set_index(["direction", "season"])
    for (d, s), g in x.groupby(["direction", "season"]):
        t = totals.loc[(d, s)]
        row = {"direction": d, "season": s, "view": SHIFT["name"], "quarters": t.quarters, "days_in_quarter": t.days_in_quarter,
               "realised_mean_quarter_per_unit_aud": t.realised_mean_quarter_per_unit_aud}
        hours = g.block.map(BLOCK_HOURS) / 24
        for view in ("historical", "shifted"):
            f = g[f"{view}_frequency"]
            row[f"{view}_energy_unit_aud"] = (f * g.mean_energy_per_unit_aud).sum() * t.days_in_quarter
            row[f"{view}_cap_unit_aud"] = (f * g.mean_cap_per_unit_aud).sum() * t.days_in_quarter
            row[f"{view}_unit_aud"] = t[f"{view}_quarter_value_per_unit_aud"]
            for leg in ("swap", "clipped", "capcap"):
                row[f"{view}_{leg}_spread"] = (f * g[f"mean_{leg}_spread"] * hours).sum()
        rows.append(row)
    return pd.DataFrame(rows)


def basslink_notional(db):
    rows = []
    x = db[db.direction.isin(BASSLINK)]
    for (d, y), g in x.groupby(["direction", "year"]):
        q = g.quarter.nunique()
        rows.append({"direction": d, "year": y, "quarters": q, "notional": bool(g.notional.all()),
                     "quarter_unit_aud": g.cash_per_unit_aud.sum() / q,
                     "energy_quarter_unit_aud": (g.energy_cash_aud * g.unit_proportion).sum() / q,
                     "cap_quarter_unit_aud": (g.cap_cash_aud * g.unit_proportion).sum() / q,
                     "cap_cash_share": g.cap_cash_aud.sum() / g.cash_aud.sum(),
                     "mean_flow_mw": (g.mean_flow * g.intervals).sum() / g.intervals.sum(),
                     "swap_spread": (g.swap_spread * g.intervals).sum() / g.intervals.sum()})
    return pd.DataFrame(rows)


def source_archives():
    rows = []
    for stage in ("dispatch", "price_setter"):
        for meta in sorted((DATA / stage).glob("*.json")):
            m = json.loads(meta.read_text("utf-8"))
            for s in m.get("sources", []):
                rows.append({"stage": stage, "month": m["month"], "day": s.get("day", ""), "url": s["url"],
                             "bytes": s["bytes"], "sha256": s["sha256"], "retrieved_at": s["retrieved_at"],
                             "hours_missing_in_month": len(m.get("hours_missing", [])), "meta_sha256": sha(meta)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- chapters

def prior_work(r, ev):
    pf = ev["prior_findings_check"]
    r.section("prior-work", "What the earlier work established and what it left open")
    r.p("An SRA unit pays its holder a fixed share of the positive settlement residue in one direction for one quarter. "
        "Residue accrues in a five-minute interval when the destination price exceeds the origin price and energy flows "
        "towards the destination. Three earlier valuation reports and the congestion-drivers report measured that cash, "
        "its relation to regional spreads, and how well historical models predicted it.", "sra", "v3", "drivers")
    r.p("This study recomputed the earlier headline figures on its own panel before building on them. Most reproduce "
        "exactly. The one material difference comes from a definition. The v3 report moved price-coupled intervals, "
        "where residue is only loss rent, into a separate loss state. This study keeps those intervals in the energy band "
        "because the energy band is what a clipped swap spread prices.", "prior")
    v3rows = pf[pf.check.str.startswith("v3 residue share") | pf.check.str.startswith("congestion-drivers")]
    r.table("The v3 band shares reproduce once the v3 loss state is used",
            f"Share of positive directional residue in percent. {WINDOW}. Flagged means a difference above 1 percentage point. "
            "The four-state rows give the share earned while only NSW was above A$300/MWh.",
            ["Check", "Direction", "Published", "Recomputed", "Difference (pp)", "Flagged"],
            [[c.check, c.direction, _num(c.published, 1), _num(c.recomputed, 1), _num(c.difference, 2),
              "yes" if str(c.flag) == "True" else "no"] for c in v3rows.itertuples()], "prior")
    flagged = v3rows[(v3rows.flag.astype(str) == "True")]
    v3def = v3rows[v3rows.check.str.contains("v3 definition")]
    r.p(f"Under this study's band definition, {len(flagged)} of the {len(v3rows)} share checks differ by more than one "
        f"percentage point, by up to {_num(flagged.difference.abs().max(), 1)} points. Under the v3 definition the largest "
        f"difference is {_num(v3def.difference.abs().max(), 2)} points. The congestion-drivers four-state shares reproduce "
        "to within 0.02 points. Neither definition is wrong. A trader pricing a clipped swap spread needs the coupled "
        "intervals inside the energy band, because those intervals settle the swap.", "prior")
    cash = pf[pf.check.str.startswith("mean quarterly")].set_index("direction")
    ratio = pf[pf.check == "realised / clearing ratio"].set_index("direction")
    rc = pf[pf.check.str.contains("capped energy spread")].set_index("direction")
    rk = pf[pf.check.str.contains("scarcity cap spread")].set_index("direction")
    r_of = lambda s: float(re.search(r"r = (-?[0-9.]+)", s).group(1))
    rows = []
    for d in (*MAIN, *BASSLINK):
        rows.append([d, aud(cash.loc[d, "published"]), aud(cash.loc[d, "recomputed"]),
                     _num(ratio.loc[d, "recomputed"], 2) if d in ratio.index else "n/a",
                     _num(r_of(rc.loc[d, "note"]), 2) if d in rc.index else "n/a",
                     _num(r_of(rk.loc[d, "note"]), 2) if d in rk.index else "n/a"])
    r.table("Unit cash tracks the clipped spread on VICNSW and the cap-cap spread on QLDNSW and VICSA",
            "Mean quarterly gross unit cash, 19 quarters, October 2021 to June 2026. Basslink rows are notional, 500 units on "
            "metered flow. Realised ÷ clearing is settled payout divided by the auction clearing price over 150 tranche rows. "
            "Correlations are quarterly, unit cash against each spread leg, from the v3 hedge evidence.",
            ["Direction", "Published unit cash", "Recomputed", "Realised ÷ clearing", "r with clipped spread", "r with cap-cap spread"],
            rows, "prior", "qcash")
    r.p(f"Auction clearing prices sat below settled payouts in every direction. The ratio of realised payout to clearing "
        f"price ranged from {_num(ratio.recomputed.min(), 2)} to {_num(ratio.recomputed.max(), 2)}. VICNSW unit cash "
        f"moved with the clipped energy spread (r = {_num(r_of(rc.loc['VICNSW', 'note']), 2)}) and barely with the cap-cap "
        f"spread (r = {_num(r_of(rk.loc['VICNSW', 'note']), 2)}). VICSA shows the reverse, r = "
        f"{_num(r_of(rk.loc['VICSA', 'note']), 2)} with the cap-cap spread and {_num(r_of(rc.loc['VICSA', 'note']), 2)} with "
        f"the clipped spread. QLDNSW cash moved with both legs, r = {_num(r_of(rk.loc['QLDNSW', 'note']), 2)} with the "
        f"cap-cap spread and {_num(r_of(rc.loc['QLDNSW', 'note']), 2)} with the clipped spread.", "prior")
    h = ev["hedges"]
    s = ev["scores"]
    mae = h.groupby(["direction", "method"]).residual_aud.apply(lambda v: v.abs().mean()).unstack()
    sc = s[(s.horizon == "all") & (s.baseline == "prior_tranche_clearing")].set_index("direction")
    r.table("Earlier cap hedges and the block model missed by thousands of dollars per unit",
            f"Mean absolute residual in A$ per unit over {h.quarter.nunique()} held-out quarters, "
            f"{h.quarter.min()} to {h.quarter.max()}. Hedge sizes were fitted on earlier quarters only. "
            f"Block-model rows cover {int(sc.loc['all', 'auctions'])} auction-direction observations in "
            f"{int(sc.loc['all', 'delivery_quarters'])} delivery quarters.",
            ["Direction", "Cash only", "Destination cap", "Cap difference", "Block model", "Prior tranche price", "80% interval coverage"],
            [[d, aud(mae.loc[d, "cash_only"]), aud(mae.loc[d, "destination_cap"]), aud(mae.loc[d, "cap_difference"]),
              aud(sc.loc[d, "model_mae"]), aud(sc.loc[d, "baseline_mae"]), pct(sc.loc[d, "p10_p90_coverage"])]
             for d in MAIN], "qhedge", "qscores")
    cases = ev["replay"]["cases"]
    r.p(f"The cap-difference hedge cut the QLDNSW residual from {aud(mae.loc['QLDNSW', 'cash_only'])} to "
        f"{aud(mae.loc['QLDNSW', 'cap_difference'])} per unit and raised the VICNSW residual from "
        f"{aud(mae.loc['VICNSW', 'cash_only'])} to {aud(mae.loc['VICNSW', 'cap_difference'])}. The block model's nominal "
        f"80% interval held {pct(sc.loc['all', 'p10_p90_coverage'])} of settled payouts. The prior tranche price missed by "
        f"{aud(sc.loc['all', 'baseline_mae'])} on average against {aud(sc.loc['all', 'model_mae'])} for the model. "
        f"The dispatch replay passed its price and flow gate in {sum(bool(c.get('gate_pass')) for c in cases)} of "
        f"{len(cases)} cases, so counterfactual dispatch was not available to this study.", "qhedge", "qscores", "replay")
    r.p("Those results left three questions open. Which observable regional conditions separate a high-value quarter from "
        "a low one? How much of the swap spread and of SRA cash belongs to the cap band that a cap-cap spread can strip? "
        "What remains after stripping it? The repository holds no ASX futures, cap or swap prices, so this study values "
        "states historically and does not mark them against forward prices.", "spec")


def residue_bands(r, ev, bd):
    r.section("residue-bands", "How residue is earned in the energy and cap bands")
    r.p(f"Each five-minute interval belongs to the cap band if either regional price exceeded A${CAP_STRIKE:.0f}/MWh and to "
        "the energy band otherwise. Within each band the residue splits into four parts. Frequency is the share of all "
        "intervals in which the destination price exceeded the origin price by more than A$1/MWh while energy flowed "
        "towards the destination. Severity is the mean spread in those intervals. Volume is the mean flow in those "
        "intervals. Losses and other differences are the gap between the lossless product of spread and flow and the "
        "settled cash.", "bands", "spec")
    x = bd[bd.direction.isin(MAIN)].set_index(["direction", "period"])
    rows = []
    for d in MAIN:
        for period in ("all", "2022", "ex_2022"):
            v = x.loc[(d, period)]
            rows.append([d, PERIOD_NAMES[period], pct(v.energy_frequency), _num(v.energy_severity, 1), _num(v.energy_volume),
                         pct(v.energy_loss_share), pct(v.cap_frequency, 2), _num(v.cap_severity, 0), _num(v.cap_volume),
                         pct(v.cap_loss_share), pct(v.cap_cash_share), aud(v.quarter_unit_aud)])
    r.table("A few cap-band intervals earn half the residue on QLDNSW and VICSA",
            f"Frequency is separated intervals over all intervals. Severity is A$/MWh and volume is MW, both over separated "
            f"intervals. Loss share is one minus settled cash over lossless residue. Unit cash is the mean per quarter. "
            f"{WINDOW}, {int(x.loc[('VICNSW', 'all'), 'intervals']):,} intervals per direction. 2022 has four quarters.",
            ["Direction", "Period", "Energy freq.", "Energy severity", "Energy volume", "Energy loss share",
             "Cap freq.", "Cap severity", "Cap volume", "Cap loss share", "Cap share of cash", "Unit cash per quarter"],
            rows, "decomp", "bands")
    q, v, s = x.loc[("QLDNSW", "all")], x.loc[("VICNSW", "ex_2022")], x.loc[("VICSA", "all")]
    rbq = ev["residue_bands_quarterly"]
    sev3 = rbq[(rbq.band == "cap") & (rbq.substate == "all") & (rbq.quarter == "2022Q3")].set_index("direction").severity
    r.p(f"QLDNSW separated in the cap band in {pct(q.cap_frequency, 2)} of intervals, yet those intervals earned "
        f"{pct(q.cap_cash_share)} of its cash. VICSA earned {pct(s.cap_cash_share)} of its cash the same way. VICNSW is an "
        f"energy-band route. Outside 2022 it separated in {pct(v.energy_frequency)} of intervals at a mean "
        f"A${_num(v.energy_severity, 1)}/MWh and earned {pct(1 - v.cap_cash_share)} of its cash below the cap strike. "
        f"2022 changes the picture. VICNSW cap-band frequency rose from {pct(v.cap_frequency, 2)} to "
        f"{pct(x.loc[('VICNSW', '2022'), 'cap_frequency'], 2)} and its cap share rose to "
        f"{pct(x.loc[('VICNSW', '2022'), 'cap_cash_share'])}. Cap-band severity was lower in 2022 than in other years on "
        "every route. The administered price cap does not explain most of that. It applied only in June 2022, at A$300, "
        "and a price held at exactly A$300 falls in the energy band under the above-A$300 rule. In 2022Q3, with no cap in "
        "force, cap-band severity was as low, at " + ", ".join(f"A${_num(sev3[d], 0)}/MWh on {d}" for d in ("QLDNSW", "VICNSW", "VICSA"))
        + ".", "decomp", "events", "bands")
    r.findings.append(f"QLDNSW separated in the cap band in {pct(q.cap_frequency, 2)} of intervals, and those intervals "
                      f"earned {pct(q.cap_cash_share)} of its residue from {WINDOW}. VICSA earned {pct(s.cap_cash_share)} in "
                      f"the cap band. VICNSW earned {pct(1 - v.cap_cash_share)} of its residue below A$300/MWh outside 2022. "
                      + r.cite("decomp"))
    cq = ev["capq"]
    fig = Figure(figsize=(10, 5.6))
    axes = fig.subplots(2, 1)
    for ax, d in zip(axes, ("QLDNSW", "VICNSW")):
        g = cq[cq.direction == d].set_index("quarter").reindex(QUARTERS)
        pos = np.arange(len(QUARTERS))
        ax.bar(pos, g.energy_unit_aud, color=BAND_COLOURS["energy"], label="Energy band")
        ax.bar(pos, g.cap_unit_aud, bottom=g.energy_unit_aud, color=BAND_COLOURS["cap"], label="Cap band")
        quarter_ticks(ax, QUARTERS)
        ax.set_ylabel(f"{d} A$ per unit")
    axes[0].legend(frameon=False, ncol=2, loc="upper right")
    fig.tight_layout()
    r.figure(fig, "Quarterly unit cash split at the cap strike",
             f"Gross A$ per unit by quarter, {WINDOW}, 19 quarters. Bars stack the energy band and the cap band.", "capq", "bands")
    rows = []
    for d in MAIN:
        for period in ("all", "2022", "ex_2022"):
            v = x.loc[(d, period)]
            rows.append([d, PERIOD_NAMES[period], spread(v.swap_spread), spread(v.clipped_spread), spread(v.capcap_spread),
                         spread(v.dest_cap_payout), spread(v.origin_cap_payout), pct(1 - v.cap_cash_share)])
    err = ev["residue_bands_quarterly"].spread_identity_max_abs_error.max()
    r.table("Stripping the cap-cap leg leaves the clipped spread and the energy-band cash",
            f"Interval-weighted mean A$/MWh, destination minus origin. Swap = clipped + cap-cap holds to {err:.1e} A$/MWh in all "
            f"152 direction-quarters. Cap payouts are mean max(P - 300, 0) in each region. {WINDOW}.",
            ["Direction", "Period", "Swap spread", "Clipped spread", "Cap-cap spread", "Destination cap payout",
             "Origin cap payout", "Energy-band share of cash"], rows, "decomp", "bands")
    r.p(f"The identity matters for trading because each leg has a market. A long swap spread equals a long clipped spread "
        f"plus a long cap-cap spread on the same intervals. On QLDNSW the full-window swap spread of "
        f"{aud(q.swap_spread, 2)}/MWh split into {aud(q.clipped_spread, 2)} clipped and {aud(q.capcap_spread, 2)} cap-cap. "
        f"Both regions carried cap payouts, so the cap-cap spread is a small difference of two large numbers. NSW paid "
        f"{aud(q.dest_cap_payout, 2)}/MWh and Queensland {aud(q.origin_cap_payout, 2)}/MWh. Selling the cap-cap "
        "spread removes the capacity leg from the swap. It does not remove it from the SRA, because the SRA earns cap-band "
        "cash only when flow continues towards the destination during the event.", "decomp")
    fig = Figure(figsize=(10, 5.6))
    axes = fig.subplots(2, 1)
    for ax, d in zip(axes, ("QLDNSW", "VICNSW")):
        g = cq[cq.direction == d].set_index("quarter").reindex(QUARTERS)
        pos = np.arange(len(QUARTERS))
        ax.plot(pos, g.swap_spread, color="#394952", label="Swap spread")
        ax.plot(pos, g.clipped_spread, color=BAND_COLOURS["energy"], label="Clipped spread")
        ax.plot(pos, g.capcap_spread, color=BAND_COLOURS["cap"], linestyle="--", label="Cap-cap spread")
        quarter_ticks(ax, QUARTERS)
        ax.set_ylabel(f"{d} A$/MWh")
    axes[0].legend(frameon=False, ncol=3, loc="upper right")
    fig.tight_layout()
    r.figure(fig, "The cap-cap leg carries the large quarterly moves on QLDNSW",
             f"Quarterly interval-weighted spreads, destination minus origin, {WINDOW}. Solid and dashed lines add to the swap spread.",
             "capq", "bands")


def regional_stack(r, ev, sq):
    stack = ev["stack_states_quarterly"]
    r.section("stack", "The regional stack as observed")
    r.p("The dispatch stage records availability and cleared output for every registered unit by hour. The registry maps "
        "each unit to its region, fuel and trading participant on each date. Regional operational demand is generator "
        "output less scheduled load plus net imports. Its error against the drivers panel averaged "
        f"{pct(ev['demand_reconstruction'].mae_pct.mean() / 100, 2)} from September 2023.", "stack", "registry", "demand")
    fuels = ("black_coal", "brown_coal", "gas", "hydro", "wind", "solar", "battery")
    fig = Figure(figsize=(10, 5.8))
    axes = fig.subplots(2, 1)
    for ax, region in zip(axes, ("NSW", "QLD")):
        g = sq[sq.region == region].set_index("quarter").reindex(QUARTERS)
        pos = np.arange(len(QUARTERS))
        for f in fuels:
            if g[f"avail_{f}"].max() > 50:
                ax.plot(pos, g[f"avail_{f}"], color=TECH_COLOURS.get(f, "#66717e"), label=f.replace("_", " "))
        quarter_ticks(ax, QUARTERS)
        ax.set_ylabel(f"{region} available MW")
    axes[0].legend(frameon=False, ncol=6, loc="upper right", fontsize=8)
    fig.tight_layout()
    r.figure(fig, "Battery availability rose from near zero to more than 1,000 MW in NSW and Queensland",
             f"Hour-weighted mean available MW by fuel and quarter, base case, {WINDOW}. Battery is discharge availability.",
             "setterq", "stack")
    base = stack[stack.case == "base"]
    rows = []
    for label, qs in (("2022", [q for q in QUARTERS if q.startswith("2022")]), ("Last four quarters", RECENT)):
        x = base[base.quarter.isin(qs)]
        for (region, block), g in x.groupby(["region", "block"]):
            w = g.day_blocks
            rows.append([region, block, label] + [_num(np.average(g[f"cleared_{f}"], weights=w)) for f in fuels]
                        + [_num(np.average(g.demand_mw, weights=w)), _num(np.average(g.margin_300_mw, weights=w))])
    rows.sort(key=lambda v: (v[0], v[1], v[2]))
    r.table("Midday coal output fell and evening battery output rose between 2022 and the last four quarters",
            f"Mean cleared MW by fuel, operational demand and the assumed A$300 margin (MW offered below A$300 less demand). "
            f"2022 is four quarters. The last four quarters are {RECENT[0]} to {RECENT[-1]}. Battery output is net of charging.",
            ["Region", "Block", "Period", "Black coal", "Brown coal", "Gas", "Hydro", "Wind", "Solar", "Battery",
             "Demand", "A$300 margin"], rows, "stack")
    setcols = ["VRE", "battery", "black coal", "brown coal", "gas", "hydro", "import", "liquid"]
    rows = []
    for (region, block), g in base.groupby(["region", "block"]):
        w = g.day_blocks
        rows.append([region, block] + [pct(np.average(g[f"setter_share_{c}"], weights=w)) for c in setcols]
                    + [pct(np.average(g.setter_share_local, weights=w))])
    r.table("Hydro sets the evening price more often than gas in every mainland region",
            f"NEMDE price-setter weight by technology, weighted by each setter's price increase, {WINDOW}. Setters may sit in "
            "another region. Import means an interconnector set the price. Local is the share of weight from units in the "
            "priced region.", ["Region", "Block", "VRE", "Battery", "Black coal", "Brown coal", "Gas", "Hydro", "Import",
                               "Liquid", "Local share"], rows, "stack")
    first = sq[sq.quarter == QUARTERS[0]].set_index("region")
    last = sq[sq.quarter == QUARTERS[-1]].set_index("region")
    rs = ev["remote_setter_residue"].set_index(["direction", "year"])
    r.p(f"NEMDE often names a unit outside the priced region as the setter. In the NSW evening only "
        f"{pct(np.average(base[(base.region == 'NSW') & (base.block == 'evening')].setter_share_local, weights=base[(base.region == 'NSW') & (base.block == 'evening')].day_blocks))} "
        "of setter weight came from NSW units. A remote setter means the priced region was coupled to at least one "
        "neighbour in that interval. It does not mean no residue accrued. NSW has two interconnectors and can be coupled "
        f"to Queensland while VNI binds. In 2025, {pct(rs.loc[('VICNSW', 2025), 'remote_residue_share'])} of VICNSW residue "
        f"and {pct(rs.loc[('QLDNSW', 2025), 'remote_residue_share'])} of QLDNSW residue accrued in intervals whose NSW "
        "setter weight was entirely remote. The local share therefore measures coupling of the priced region, not "
        "separation on a given border.", "stack", "remote")
    fig = Figure(figsize=(10, 4.2))
    ax = fig.subplots()
    pos = np.arange(len(QUARTERS))
    for region, colour in zip(("NSW", "QLD", "VIC", "SA", "TAS"), theme.PALETTE):
        g = sq[sq.region == region].set_index("quarter").reindex(QUARTERS)
        ax.plot(pos, 100 * g.setter_share_battery, color=colour, label=region)
    quarter_ticks(ax, QUARTERS)
    ax.set_ylabel("Battery share of setter weight (%)")
    ax.legend(frameon=False, ncol=5, loc="upper left")
    fig.tight_layout()
    r.figure(fig, "Batteries became the most frequent price setter in every mainland region by 2026Q2",
             f"Battery share of NEMDE setter weight, hour-weighted across blocks, {WINDOW}. As in the NEMDE convention, "
             "energy prices that NEMDE set through FCAS co-optimisation are included.", "setterq")
    eo = "setter_share_battery_energy_offer"
    r.p(f"The battery share of NSW setter weight rose from {pct(first.loc['NSW', 'setter_share_battery'])} in "
        f"{QUARTERS[0]} to {pct(last.loc['NSW', 'setter_share_battery'])} in {QUARTERS[-1]}. Queensland moved from "
        f"{pct(first.loc['QLD', 'setter_share_battery'])} to {pct(last.loc['QLD', 'setter_share_battery'])}. A battery "
        "offers stored energy at a price that reflects what its operator expects to earn later in the day. A battery "
        "setter therefore links a midday or overnight price to the expected evening price. The assumed stack has no "
        "battery tier, and the merit-order section below shows what that costs.", "setterq")
    r.p("These shares follow the NEMDE price-setter convention. A record whose DispatchedMarket is an FCAS market (R6SE, "
        "L60S and similar) is an energy price set through FCAS co-optimisation, and it counts towards its unit's "
        "technology. Counting energy-offer records only, the NSW battery share rose from "
        f"{pct(first.loc['NSW', eo])} to {pct(last.loc['NSW', eo])} and the Queensland share from "
        f"{pct(first.loc['QLD', eo])} to {pct(last.loc['QLD', eo])}. The rise survives. The early level is mostly "
        "FCAS-linked.", "setterq")
    r.findings.append(f"Batteries rose from {pct(first.loc['NSW', 'setter_share_battery'])} to "
                      f"{pct(last.loc['NSW', 'setter_share_battery'])} of NSW NEMDE setter weight between {QUARTERS[0]} and "
                      f"{QUARTERS[-1]}, and from {pct(first.loc['QLD', 'setter_share_battery'])} to "
                      f"{pct(last.loc['QLD', 'setter_share_battery'])} in Queensland. These shares include energy prices set "
                      f"through FCAS co-optimisation. On energy offers alone the rise was {pct(first.loc['NSW', eo])} to "
                      f"{pct(last.loc['NSW', eo])} in NSW and {pct(first.loc['QLD', eo])} to {pct(last.loc['QLD', eo])} in "
                      "Queensland. " + r.cite("setterq"))


def fuel_costs(r, ev, costs):
    gas = ev["gas"]
    r.section("fuel", "Fuel and certificate costs")
    r.p("Gas is the most expensive hedged tier of the assumed evening stack and the reference cost for hydro in the evening. "
        "Observed evening setters are more often hydro than gas, as the previous chapter shows. The study uses "
        "the daily ex-ante price at the Sydney, Brisbane and Adelaide STTM hubs and the 6 am Victorian DWGM price, which "
        "also stands for Tasmania. A heat rate of "
        f"{GAS_HEAT_RATE:.0f} GJ/MWh turns each into an offer cost.", "gas", "spec")
    days = sorted(gas.date.unique())
    index = {d: i for i, d in enumerate(days)}
    fig = Figure(figsize=(10, 4.4))
    ax = fig.subplots()
    for hub, colour in zip(("STTM_SYD", "STTM_BRI", "STTM_ADL", "DWGM"), theme.PALETTE):
        g = gas[gas.series == hub].sort_values("date")
        ax.plot([index[d] for d in g.date], g.value, color=colour, linewidth=.8, label=hub.replace("_", " "))
    events = ev["policy_events"]
    for e in events[events.series.str.contains("price_cap|suspension")].itertuples():
        if e.date in index:
            ax.axvspan(index[e.date], index[e.date] + 4, color="#b5443b", alpha=.25, linewidth=0)
    jan = [i for i, d in enumerate(days) if d.endswith("-01-01")]
    ax.set_xticks(jan, [days[i][:4] for i in jan])
    ax.set_ylabel("A$/GJ")
    ax.legend(frameon=False, ncol=4, loc="upper right")
    fig.tight_layout()
    r.figure(fig, "Gas prices spiked in mid-2022 and traded in a narrower range from 2023",
             f"Daily hub prices, {days[0]} to {days[-1]}, {len(days):,} days per hub. Red bands mark the market suspension and "
             "the coal and gas price-cap events.", "gas", "events", hover=days)
    c = costs.set_index(["year", "region"])
    rows = [[y, reg, _num(v.gas_aud_gj, 2), _num(v.gas_gap_to_dwgm_aud_gj, 2), _num(v.gas_cost, 1), _num(v.hydro_evening_cost, 1),
             _num(v.hydro_other_cost, 0), _num(v.coal_cost, 0) + ("" if pd.isna(v.coal_cost_2022_stress) else f" ({_num(v.coal_cost_2022_stress, 0)})"),
             _num(v.vre_cost, 1), _num(v.coal_min_load_cost, 1)]
            for (y, reg), v in c.iterrows()]
    r.table("Regional offer costs that the assumed stack uses",
            f"Annual means in A$/MWh except gas in A$/GJ. Gas cost is {GAS_HEAT_RATE:.0f} × hub price. Evening hydro is "
            f"{HYDRO_EVENING_GAS_FACTOR} × gas cost. Other hydro is regional coal cost + A${HYDRO_COAL_ADDER:.0f}, using Victorian coal "
            "for SA and TAS. Coal costs are fixed, with the 2022 stress case in brackets. VRE is minus the LGC spot price. "
            f"Coal minimum-load tier is {COAL_MIN_LOAD:.0%} of available coal, offered A$1 below VRE. 2021 covers October to "
            "December and 2026 covers January to June.",
            ["Year", "Region", "Gas A$/GJ", "Gap to DWGM", "Gas cost", "Hydro evening", "Hydro other", "Coal",
             "VRE", "Coal min-load"], rows, "costs", "gas", "lgc")
    y22, y25 = c.loc[("2022", "NSW")], c.loc[("2025", "NSW")]
    r.p(f"The Sydney gas cost averaged A${_num(y22.gas_cost, 1)}/MWh in 2022 and A${_num(y25.gas_cost, 1)}/MWh in 2025. "
        f"Sydney traded A${_num(y25.gas_gap_to_dwgm_aud_gj, 2)}/GJ above the DWGM in 2025 and Brisbane "
        f"A${_num(c.loc[('2025', 'QLD')].gas_gap_to_dwgm_aud_gj, 2)}/GJ. Those gaps are small against the price of an "
        "evening cap event. This study did not test whether gas basis changes the direction of flow. At this size it "
        "mainly decides which regional peaker is cheaper when both regions need one.", "costs", "gas")
    coal = ev["coal"].pivot_table(index="period", columns="series", values="value")
    coal["aud_t"] = coal.COAL_AUS_WB / coal.AUDUSD
    months = list(coal.index)
    lgc = ev["lgc"]
    fig = Figure(figsize=(10, 5.8))
    axes = fig.subplots(2, 1, sharex=True)
    pos = np.arange(len(months))
    axes[0].plot(pos, coal.COAL_AUS_WB, color="#4a4f57", label="Newcastle US$/t")
    axes[0].plot(pos, coal.aud_t, color="#ce9a48", label="Newcastle A$/t")
    axes[0].set_ylabel("Coal export price per tonne")
    axes[0].legend(frameon=False, ncol=2, loc="upper right")
    end_month = {p: str(pd.Period(p, freq="Q").asfreq("M", "end")) for p in lgc.period}
    lx = [months.index(end_month[p]) for p in lgc.period if end_month[p] in months]
    axes[1].plot(lx, lgc.value[:len(lx)], color="#268a87", marker="o", label="LGC spot")
    axes[1].set_ylabel("LGC A$/certificate")
    jan = [i for i, m in enumerate(months) if m.endswith("-01")]
    axes[1].set_xticks(jan, [months[i][:4] for i in jan])
    fig.tight_layout()
    r.figure(fig, "Export coal fell back after 2022 and LGC prices collapsed from 2024",
             f"World Bank monthly Newcastle FOB price converted with the Federal Reserve monthly AUD rate, {months[0]} to "
             f"{months[-1]}. LGC quarter-end spot from the CER, {lgc.period.iloc[0]} to {lgc.period.iloc[-1]}.",
             "coal", "lgc", hover=months)
    peak = coal.aud_t.idxmax()
    r.p(f"Export coal peaked at A${_num(coal.aud_t.max(), 0)}/t in {peak}. From December 2022 to June 2024 the NSW and "
        "Queensland price caps limited coal sold to domestic generators to A$125/t. The export price therefore overstates "
        "the domestic fuel cost in 2022 and 2023. The study holds coal cost fixed by region and tests 2022 with a stress "
        f"case. The LGC fell from A${_num(lgc.value.max(), 2)} to A${_num(lgc.value.min(), 2)}. A falling LGC raises the "
        "offer floor of wind and solar towards zero, which reduces the depth of negative midday prices.",
        "coal", "lgc", "events", "spec")
    rows = [[e.date, e.region, e.series.replace("_", " "), e.event] for e in events.itertuples()]
    r.table("Dated events that changed fuel costs, unit availability or market rules",
            f"{len(events)} events transcribed from primary sources, {events.date.min()} to {events.date.max()}. "
            "Each row links to its source in the evidence file.",
            ["Date", "Region", "Type", "Event"], rows, "events")


def assumed_vs_observed(r, ev, agree):
    r.section("merit-order", "Where the assumed merit order fails")
    r.p("The assumed stack orders each region's available MW by the offer costs in the previous chapter. It meets "
        "regional demand from local units only, so the result is the price each region would set without trade. The "
        "marginal technology is the first tier whose cumulative availability meets demand after battery output. "
        "Comparing it with the NEMDE setter tests whether regional costs explain regional prices.", "spec", "confusion")
    a = agree.set_index(["region", "block"])
    rows = [[reg, b, pct(v.agreement_before), pct(v.agreement_after), _num(100 * v.change, 1)] for (reg, b), v in a.iterrows()]
    ev_change = a.xs("evening", level="block").change.drop("TAS").abs().max()
    r.table(f"The coal minimum-load tier fixed midday in QLD and VIC and moved evenings by at most {_num(100 * ev_change, 1)} pp",
            f"Share of NEMDE setter weight whose technology matches the assumed marginal technology, {WINDOW}. The before "
            "column is the stack without a minimum-load tier.",
            ["Region", "Block", "Before tier", "After tier", "Change (pp)"], rows, "agreement", "confusion")
    r.p(f"Without a minimum-load tier, all coal offered at its fuel cost and VRE was almost never marginal at midday. "
        f"Holding {COAL_MIN_LOAD:.0%} of available coal below VRE lifted midday agreement in Queensland from "
        f"{pct(a.loc[('QLD', 'midday'), 'agreement_before'])} to {pct(a.loc[('QLD', 'midday'), 'agreement_after'])} and in "
        f"Victoria from {pct(a.loc[('VIC', 'midday'), 'agreement_before'])} to {pct(a.loc[('VIC', 'midday'), 'agreement_after'])}. "
        f"Evening agreement stayed between {pct(a.xs('evening', level='block').agreement_after.drop('TAS').min())} and "
        f"{pct(a.xs('evening', level='block').agreement_after.drop('TAS').max())} on the mainland. Tasmania agrees in about "
        "two thirds of intervals because hydro is both assumed and observed most of the time.", "agreement")
    sc = ev["setter_confusion"]
    groups = {"Coal": ("black coal", "brown coal"), "Gas": ("gas",), "Hydro": ("hydro",), "Battery": ("battery",),
              "VRE": ("VRE",), "Import, constraint or unregistered": ("import", "constraint", "unregistered"),
              "Liquid": ("liquid",)}
    rows = []
    for region in ("NSW", "QLD", "VIC", "SA"):
        x = sc[(sc.region == region) & (sc.block == "evening")]
        total = x.weight_intervals.sum()
        for tech, g in x.groupby("assumed_tech"):
            w = g.weight_intervals.sum()
            obs = g.groupby("observed_tech").weight_intervals.sum() / w
            rows.append([region, tech, pct(w / total)] + [pct(sum(obs.get(t, 0) for t in ts)) for ts in groups.values()]
                        + [_num((g.mean_price * g.weight_intervals).sum() / w, 0)])
    r.table("When the stack expects gas in the evening, NEMDE more often names a hydro unit",
            f"Evening block, {WINDOW}. Each row is one assumed marginal technology, and its columns give the observed setter "
            "mix. Weight is the share of the region's evening setter weight. Mean price in A$/MWh.",
            ["Region", "Assumed", "Weight", *groups, "Mean price"], rows, "confusion")
    r.p("Three failures stand out. First, batteries carry about a fifth of evening setter weight on the mainland, and the "
        "stack has no tier for them. Second, on evenings the stack assigns to gas, hydro units set the price more often "
        f"than gas units in every mainland region. The stack prices evening hydro at {HYDRO_EVENING_GAS_FACTOR} × the gas "
        "cost, so it always ranks hydro below gas. Hydro offers price stored water, and NEMDE often finds them at the "
        "margin. Third, SA agrees in only about one interval in five outside midday. Under half of SA setter weight comes "
        "from SA units, so a local stack describes the SA price poorly. Offer data, planned in the offer data plan, "
        "would replace assumed costs with offered prices.", "confusion", "stack", "bidplan")
    low = a.agreement_after.drop("TAS", level="region").sort_values()
    r.findings.append(f"The assumed fuel-cost merit order matched the observed NEMDE setter technology in "
                      f"{pct(low.iloc[0])} to {pct(low.iloc[-1])} of mainland setter weight, lowest in "
                      f"{low.index[0][0]} {low.index[0][1]} ({pct(low.iloc[0], 2)}) and {low.index[1][0]} {low.index[1][1]} "
                      f"({pct(low.iloc[1], 2)}). " + r.cite("agreement"))


def natural_flow(r, ev):
    nf = ev["natural_flow_summary"]
    r.section("natural-flow", "Natural against observed flow")
    r.p(f"The natural direction of a border is from the region with the lower assumed marginal cost to the region with "
        f"the higher one. Costs within A${NATURAL_DEADBAND:.0f}/MWh count as balanced. A day-block is consistent when the "
        "observed mean flow runs in the natural direction and counter-natural when it runs against it. The joint class "
        "names the origin and destination marginal technologies, for example gas>cap. In the evidence file, rows with "
        "joint class all are subtotals over classes and must not be added to the class rows.", "natural", "spec")
    t = nf[nf.joint_class == "all"].set_index(["period", "direction", "relation"]).sort_index()
    rows = []
    for d in (*MAIN, *BASSLINK):
        for period in ("all", "2022", "ex_2022"):
            rows.append([d + (" (notional)" if d in BASSLINK else ""), PERIOD_NAMES[period]] +
                        [pct(t.loc[(period, d, rel), m]) for rel in ("consistent", "counter-natural", "balanced")
                         for m in ("share_of_day_blocks", "share_of_cash")])
    r.table("Consistent day-blocks earn more than their share of residue on the NSW import routes",
            f"Share of day-blocks and share of directional residue by relation, {WINDOW}. A border's two directions share "
            "the same day-block classification, so their day-block shares match.",
            ["Direction", "Period", "Consistent days", "Consistent cash", "Counter days", "Counter cash",
             "Balanced days", "Balanced cash"], rows, "natural")
    v, q = t.loc[("all", "VICNSW")], t.loc[("all", "QLDNSW")]
    r.p(f"On VICNSW, consistent day-blocks were {pct(v.loc['consistent', 'share_of_day_blocks'])} of the sample and earned "
        f"{pct(v.loc['consistent', 'share_of_cash'])} of the residue. Counter-natural day-blocks were "
        f"{pct(v.loc['counter-natural', 'share_of_day_blocks'])} and earned {pct(v.loc['counter-natural', 'share_of_cash'])}. "
        f"QLDNSW shows the same pattern, {pct(q.loc['consistent', 'share_of_cash'])} of cash from "
        f"{pct(q.loc['consistent', 'share_of_day_blocks'])} of day-blocks. Part of this is mechanical. The fixed coal cost "
        f"is A${COAL_COST['NSW']:.0f}/MWh in NSW against A${COAL_COST['VIC']:.0f}/MWh in Victoria, so the ranking usually "
        "points into NSW, the direction in which the import routes earn. The ranking still identifies the price setter "
        f"poorly. NSWVIC is the exception. It earned {pct(t.loc[('all', 'NSWVIC', 'counter-natural'), 'share_of_cash'])} of its "
        f"cash on counter-natural days, which were {pct(t.loc[('all', 'NSWVIC', 'counter-natural'), 'share_of_day_blocks'])} "
        "of day-blocks. On most of those days the cost ranking pointed into NSW while flow ran from NSW to Victoria, and "
        "the NSWVIC pool still earned within the day-block. The ranking misses the battery and hydro offers that set "
        "evening prices, which may explain part of this.", "natural", "confusion")
    r.findings.append(f"Day-blocks whose flow followed the regional cost ranking were {pct(v.loc['consistent', 'share_of_day_blocks'])} "
                      f"of VICNSW day-blocks and earned {pct(v.loc['consistent', 'share_of_cash'])} of its residue. "
                      f"Counter-natural day-blocks were {pct(v.loc['counter-natural', 'share_of_day_blocks'])} and earned "
                      f"{pct(v.loc['counter-natural', 'share_of_cash'])}. " + r.cite("natural"))
    fig = Figure(figsize=(10, 4.2))
    ax = fig.subplots()
    dirs = (*MAIN, *BASSLINK)
    pos = np.arange(len(dirs))
    ax.bar(pos - .2, [100 * t.loc[("all", d, "counter-natural"), "share_of_day_blocks"] for d in dirs], width=.4,
           color="#a3a9b3", label="Share of day-blocks")
    ax.bar(pos + .2, [100 * t.loc[("all", d, "counter-natural"), "share_of_cash"] for d in dirs], width=.4,
           color="#b5443b", label="Share of residue")
    ax.set_xticks(pos, list(dirs))
    ax.set_ylabel("Counter-natural share (%)")
    ax.legend(frameon=False, ncol=2, loc="upper right")
    fig.tight_layout()
    r.figure(fig, "Counter-natural days earn little on the NSW import routes and VICSA",
             f"Counter-natural share of day-blocks and of residue by direction, {WINDOW}. Basslink is notional.", "natural")


def state_values(r, ev, dv):
    r.section("state-values", "What each regional state is worth")
    r.p("A regional state is the pair of assumed marginal technologies on a day-block. The value of a state is the mean "
        "cash per unit earned on the historical day-blocks in that state, split at the cap strike, with its P10 to P90 "
        "range and the number of days behind it. Values are per day-block, so a quarter value multiplies them by the "
        "number of days in each state.", "states", "desttech")
    x = dv[(dv.period == "all") & (dv.block == "evening")]
    ex = dv[(dv.period == "ex_2022") & (dv.block == "evening")].set_index(["direction", "dest_marginal_tech"])
    rows = []
    for d in ("QLDNSW", "VICNSW", "VICSA"):
        for v in x[x.direction == d].sort_values("share_of_direction_cash", ascending=False).itertuples():
            exv = ex.loc[(d, v.dest_marginal_tech)] if (d, v.dest_marginal_tech) in ex.index else None
            rows.append([d, v.dest_marginal_tech, _num(v.day_blocks), pct(v.share_of_block_days), aud(v.energy_unit_mean_aud),
                         aud(v.cap_unit_mean_aud), f"{aud(v.cash_unit_p10_aud)} to {aud(v.cash_unit_p90_aud)}",
                         spread(v.capcap_spread_mean), pct(v.share_of_direction_cash),
                         aud(exv.energy_unit_mean_aud + exv.cap_unit_mean_aud) if exv is not None else "n/a"])
    r.table("Scarce destination evenings are rare but pay far more per day-block than any other state",
            f"Evening day-blocks by the destination's assumed marginal technology, {WINDOW}. Values are A$ per unit per "
            "day-block. Share of cash is of the direction's full-window residue across all blocks.",
            ["Direction", "Destination state", "Day-blocks", "Share of evenings", "Energy band", "Cap band", "P10 to P90",
             "Cap-cap spread", "Share of cash", "Mean excluding 2022"], rows, "desttech")
    q = x[(x.direction == "QLDNSW")].set_index("dest_marginal_tech")
    r.p(f"On QLDNSW, NSW evenings assumed short of capacity occurred on {_num(q.loc['cap', 'day_blocks'])} day-blocks, "
        f"{pct(q.loc['cap', 'share_of_block_days'])} of evenings. They earned {aud(q.loc['cap', 'cap_unit_mean_aud'])} per "
        f"unit in the cap band on average and {pct(q.loc['cap', 'share_of_direction_cash'])} of all QLDNSW residue. NSW gas "
        f"evenings earned {aud(q.loc['gas', 'cap_unit_mean_aud'])} in the cap band, which shows that an assumed gas margin "
        "still carried real scarcity. A coal or hydro evening in NSW earned little in either band.", "desttech")
    r.findings.append(f"NSW evenings that the assumed stack placed in the cap band were {pct(q.loc['cap', 'share_of_block_days'])} "
                      f"of QLDNSW evening day-blocks but earned {pct(q.loc['cap', 'share_of_direction_cash'])} of all QLDNSW "
                      f"residue, {aud(q.loc['cap', 'cap_unit_mean_aud'] + q.loc['cap', 'energy_unit_mean_aud'])} per unit per "
                      "evening on average. " + r.cite("desttech"))
    fig = Figure(figsize=(10, 4.4))
    ax = fig.subplots()
    all_dv = dv[dv.period == "all"].groupby(["direction", "dest_marginal_tech"]).share_of_direction_cash.sum().unstack().reindex(list(MAIN)).fillna(0)
    pos = np.arange(len(MAIN))
    bottom = np.zeros(len(MAIN))
    for tech in ("VRE", "brown coal", "black coal", "hydro", "gas", "cap"):
        if tech in all_dv:
            ax.bar(pos, 100 * all_dv[tech], bottom=bottom, color=TECH_COLOURS[tech], label=tech)
            bottom += 100 * all_dv[tech].to_numpy()
    ax.set_xticks(pos, list(MAIN))
    ax.set_ylabel("Share of residue (%)")
    ax.legend(frameon=False, ncol=6, loc="upper right", fontsize=8)
    fig.tight_layout()
    r.figure(fig, "Where each direction's residue came from, by destination state",
             f"Share of full-window residue by the destination's assumed marginal technology, all blocks, {WINDOW}.", "desttech")
    sv = ev["state_values"]
    rows = []
    for d in ("QLDNSW", "VICNSW"):
        x = sv[(sv.period == "all") & (sv.direction == d) & (sv.block == "evening") & (sv.season == "Q2 autumn")]
        for v in x.sort_values("cash_per_unit_aud_mean", ascending=False).head(6).itertuples():
            rows.append([d, v.joint_class, _num(v.days), pct(v.frequency), aud(v.energy_per_unit_aud_mean),
                         aud(v.cap_per_unit_aud_mean), f"{aud(v.cash_per_unit_aud_p10)} to {aud(v.cash_per_unit_aud_p90)}",
                         spread(v.swap_spread_mean), spread(v.clipped_spread_mean), spread(v.capcap_spread_mean),
                         v.representative_day])
    r.table("The six most valuable joint states on April to June evenings",
            "Q2 autumn evenings, five Q2 quarters 2022 to 2026. Values are A$ per unit per day-block. Spreads are A$/MWh. "
            "The representative day is nearest the class centre on regional margins, gas cost and demand.",
            ["Direction", "Origin>destination", "Days", "Frequency", "Energy band", "Cap band", "P10 to P90", "Swap",
             "Clipped", "Cap-cap", "Representative day"], rows, "states")
    r.p("The P10 to P90 ranges are wide. Within a valuable state most days earn little and a few earn a great deal, so the "
        "mean depends on the tail. Several of the highest-value classes rest on fewer than twenty days. Treat their means "
        "as a description of what happened, not as an estimate of what a future day in the same state will pay.", "states")


def portfolios(r, ev, ps):
    r.section("portfolios", "Portfolios, hedging and constraints")
    r.p("A portfolio is the registered trading participant of each unit on each date. Retail load is the portfolio's "
        f"small-customer share × regional demand × {MASS_MARKET_FRACTION} for the mass market. Swaps sold are coal cover × "
        "available coal MW and caps sold are peaker cover × gas and hydro MW. The low, base and full hedge cases set those "
        "covers. They are sensitivities. The headline drivers remain the generation tables above.",
        "positions", "retail", "registry")
    cases = ", ".join(f"{k} {int(100 * s)}% swaps and {int(100 * c)}% caps" for k, (s, c) in HEDGE_CASES.items())
    x = ps[(ps.period == "last four quarters") & ((ps.available_mw > 50) | (ps.retail_load_mw > 50))]
    rows = [[v.region, v.portfolio, _num(v.available_mw), _num(v.cleared_mw), _num(v.retail_load_mw), _num(v.swaps_base_mw),
             _num(v.caps_base_mw), _num(v.net_low_mw), _num(v.net_base_mw), _num(v.net_full_mw)] for v in x.itertuples()]
    r.table("NSW gentailers run short in the base case and Queensland government generators run long",
            f"Hour-weighted mean MW, {RECENT[0]} to {RECENT[-1]}. Hedge cases: {cases}. Net = available - retail load - "
            "swaps - caps. CleanCo assets sit in Other because AEMO lists CleanCo as participant.",
            ["Region", "Portfolio", "Available", "Cleared", "Retail load", "Swaps (base)", "Caps (base)", "Net low",
             "Net base", "Net full"], rows, "possum", "positions")
    cover = ev["revealed_cover"]
    cover = cover[cover.portfolio != "Other"].assign(year_2022=lambda c: c.quarter.str.startswith("2022"))
    rows = []
    for (reg, p), g in cover.groupby(["region", "portfolio"]):
        if g.retail_load_mw.mean() < 50:
            continue
        rows.append([reg, p, _num(g[g.year_2022].revealed_cover.median(), 2), _num(g[~g.year_2022].revealed_cover.median(), 2),
                     pct(g.low_price_hours.sum() / g.all_hours.sum()), _num(g.retail_load_mw.mean())])
    r.table("Revealed cover compares output in cheap hours with retail load",
            f"Median quarterly ratio of cleared MW in hours with regional price below A${LOW_PRICE:.0f}/MWh to estimated retail "
            f"load, {WINDOW}. Values above one mean the portfolio generated more than its retail load when energy was cheap.",
            ["Region", "Portfolio", "Median 2022", "Median excluding 2022", "Low-price hours", "Mean retail load MW"],
            rows, "cover")
    r.p("Revealed cover uses only observed output. AGL and EnergyAustralia in Victoria generated about three times their "
        "estimated retail load in cheap hours. Origin in Victoria and Queensland generated almost none of its load in those "
        "hours and must buy the rest from the pool or from contracts. Snowy Hydro pumped in cheap NSW hours, so its ratio is "
        "below zero. These ratios are structural. They describe who needs to buy imported energy, not how each portfolio "
        "hedged.", "cover")
    co = ev["constraint_coownership"]
    c = co[co.level == "constraint"]
    net = ps[ps.period == "last four quarters"].set_index(["region", "portfolio"]).net_base_mw
    rows = []
    for (d, band, rank, con, fam), g in c.groupby(["direction", "band", "rank", "constraint", "atlas_family"]):
        if d not in MAIN:
            continue
        dest = DIRECTIONS[d][3]
        top = g[g.share > 0.005].sort_values("share", ascending=False).head(3)
        named = [t.portfolio for t in top.itertuples() if t.portfolio not in ("Other", "none")]
        rows.append([d, band, con, fam, pct(g.residue_share.iloc[0]),
                     ", ".join(f"{t.portfolio} {pct(t.share, 0)}" for t in top.itertuples()) if named or "Other" in set(top.portfolio)
                     else "No generator terms",
                     ", ".join(f"{p} {_num(net[(dest, p)]) if (dest, p) in net.index else 'no position'}" for p in named) or "n/a"])
    r.table("Who sits on both sides of each binding constraint family",
            "Constraints ranked by directional residue in the intervals where each constraint set the limit, from the "
            "constraint data folders. When a constraint has no generator terms, the next constraint by residue is added. "
            f"Family comes from the constraint atlas where it lists the constraint. {c.window.iloc[0]}. Residue share is of "
            "the direction's band residue. Portfolio shares weight each unit by "
            "|coefficient| × registered MW on the constraint's left-hand side. The last column is each named portfolio's "
            f"base-case net position in MW in the destination region, {RECENT[0]} to {RECENT[-1]}.",
            ["Direction", "Band", "Constraint", "Family", "Residue share", "Largest generation shares",
             "Destination net MW"], rows, "coown", "possum")
    vn = c[(c.direction == "VICNSW") & (c.constraint == "V^^N_NIL_1")].set_index("portfolio").share
    r.p("The constraints that earn the most residue are dominated by generators outside the named gentailers. On VICNSW "
        "the V^^N_NIL_1 voltage stability equation earned a third of the energy-band residue in the atlas window. Its "
        f"left-hand side is weighted towards Other ({pct(vn['Other'], 0)}) and Snowy Hydro ({pct(vn['Snowy Hydro'], 0)}) "
        f"units. AGL holds {pct(vn['AGL'], 0)} and ran a base-case NSW position of {_num(net[('NSW', 'AGL')])} MW. A "
        "portfolio with generation on a binding equation and a short retail position in the destination sits on both "
        "sides of the constraint. Its units enter the limit equation, and the destination price applies to its retail "
        "load. This study did not observe whether any portfolio dispatched to move a limit. On "
        "QLDNSW the largest equation is the QN+RAISE_NIL frequency constraint, which has no generator terms, so no "
        "portfolio sits on it. This study does not observe SRA holdings, so it cannot say whether exposed portfolios hold "
        "the matching units.", "coown", "possum")
    pf = ev["portfolio_flow_relation"]
    rows = [[v.direction, v.block, v.position_tercile, _num(v.mean_dest_gentailer_net_mw), pct(v.counter_natural_share),
             aud(v.mean_cap_cash_aud), aud(v.mean_energy_cash_aud), spread(v.mean_capcap_spread), pct(v.mean_cap_separation_frequency, 2),
             pct(v.share_2022), pct(v.share_2024_on)]
            for v in pf[pf.direction.isin(["QLDNSW", "VICNSW", "VICSA"]) & (pf.block == "evening")].itertuples()]
    r.table("Short destination gentailers coincide with cap-band residue, through demand on QLDNSW and through time on VICSA",
            f"Evening day-blocks split into thirds by the destination region's summed gentailer net position (base case), "
            f"{WINDOW}. Cash is total residue per day-block in A$, not per unit. The year columns give each third's share of "
            "day-blocks in 2022 and from 2024.",
            ["Direction", "Block", "Position third", "Mean net MW", "Counter-natural share", "Cap-band cash",
             "Energy-band cash", "Cap-cap spread", "Cap separation freq.", "In 2022", "2024 on"], rows, "pflow")
    s = pf[(pf.direction == "QLDNSW") & (pf.block == "evening")].set_index("position_tercile")
    sa = pf[(pf.direction == "VICSA") & (pf.block == "evening")].set_index("position_tercile")
    r.p(f"On QLDNSW evenings, the shortest third of NSW gentailer positions coincided with {aud(s.loc['short', 'mean_cap_cash_aud'])} "
        f"of cap-band residue per day-block. The longest third coincided with {aud(s.loc['long', 'mean_cap_cash_aud'])}. "
        "Retail load scales with regional demand, so on QLDNSW the short third is largely the high-demand third. On VICSA "
        f"the thirds track time more than demand. {pct(sa.loc['short', 'share_2022'])} of the short third falls in 2022 and "
        f"{pct(sa.loc['long', 'share_2024_on'])} of the long third falls from 2024, so the VICSA ranking mixes demand with "
        "changes in SA portfolios over the window. The table does not show that portfolio positions cause scarcity. It "
        "shows that on QLDNSW the days when NSW retailers are most exposed are the days that fill the import SRA.", "pflow")
    r.findings.append(f"On QLDNSW evenings, the third of day-blocks with the shortest NSW gentailer position carried "
                      f"{aud(s.loc['short', 'mean_cap_cash_aud'])} of cap-band residue per day-block against "
                      f"{aud(s.loc['long', 'mean_cap_cash_aud'])} for the longest third. The ranking mostly tracks demand. "
                      + r.cite("pflow"))


def quarter_view(r, ev, qt, bd):
    r.section("quarter-view", "Valuing a quarter from regional states")
    rt = (qt.historical_unit_aud / qt.realised_mean_quarter_per_unit_aud - 1).abs()
    r.p(f"A quarter value is the sum over blocks and joint states of state frequency × mean state value × days in the "
        f"quarter, using comparable days from the same season. With historical frequencies it reproduces the realised mean "
        f"quarter to within {pct(rt.max(), 2)}. The worked view raises the frequency of NSW evenings whose assumed margin is gas or cap by "
        f"{int(100 * (SHIFT['factor'] - 1))}% and scales the other evening states down so frequencies still sum to one.",
        "qview", "qtotals")
    rows = []
    for v in qt.itertuples():
        rows.append([v.direction, v.season, aud(v.historical_energy_unit_aud), aud(v.historical_cap_unit_aud),
                     aud(v.historical_unit_aud), aud(v.shifted_energy_unit_aud), aud(v.shifted_cap_unit_aud),
                     aud(v.shifted_unit_aud), pct(v.shifted_unit_aud / v.historical_unit_aud - 1)])
    cq = ev["capq"]
    q2y = cq[(cq.direction == "QLDNSW") & cq.quarter.str.endswith("Q2")].set_index("quarter").cap_unit_aud
    top2 = q2y.nlargest(2).sort_index()
    caveat = (f"QLDNSW April to June cap-band cash per unit was " + ", ".join(f"{aud(v)} in {k}" for k, v in q2y.items())
              + f". {top2.index[0]} and {top2.index[1]} supplied {pct(top2.sum() / q2y.sum())} of it, so the Q2 class means "
              "that the view scales rest mainly on those two quarters.")
    r.table("A more frequent NSW evening shortfall lifts QLDNSW through the cap band and barely moves VICNSW",
            f"A$ per unit per quarter. Historical uses observed state frequencies. Shifted applies the view. "
            f"Each season averages four or five quarters, {WINDOW}. " + caveat,
            ["Direction", "Season", "Energy, historical", "Cap, historical", "Total, historical", "Energy, shifted",
             "Cap, shifted", "Total, shifted", "Change"], rows, "qtotals", "qview")
    t = qt.set_index(["direction", "season"])
    q2, v2 = t.loc[("QLDNSW", "Q2 autumn")], t.loc[("VICNSW", "Q2 autumn")]
    dq = q2.shifted_unit_aud - q2.historical_unit_aud
    r.p(f"For QLDNSW in April to June, the view raises the quarter from {aud(q2.historical_unit_aud)} to "
        f"{aud(q2.shifted_unit_aud)} per unit. The cap band supplies {pct((q2.shifted_cap_unit_aud - q2.historical_cap_unit_aud) / dq)} "
        f"of the change. VICNSW moves from {aud(v2.historical_unit_aud)} to {aud(v2.shifted_unit_aud)}. VICNSW earns "
        f"{pct(1 - bd.set_index(['direction', 'period']).loc[('VICNSW', 'ex_2022'), 'cap_cash_share'])} of its cash in the "
        "energy band outside 2022, so a view on NSW evening scarcity moves it little. " + caveat, "qtotals", "decomp", "capq")
    r.findings.append(f"Raising the frequency of NSW gas or cap evenings by 50% lifts the QLDNSW April to June value from "
                      f"{aud(q2.historical_unit_aud)} to {aud(q2.shifted_unit_aud)} per unit, "
                      f"{pct((q2.shifted_cap_unit_aud - q2.historical_cap_unit_aud) / dq)} of it in the cap band. VICNSW moves "
                      f"from {aud(v2.historical_unit_aud)} to {aud(v2.shifted_unit_aud)}. The QLDNSW result rests mainly on "
                      f"{top2.index[0]} and {top2.index[1]}, which earned {pct(top2.sum() / q2y.sum())} of its April to June "
                      "cap-band cash. " + r.cite("qtotals", "capq"))
    rows = [[v.direction, v.season, spread(v.historical_swap_spread), spread(v.historical_clipped_spread),
             spread(v.historical_capcap_spread), spread(v.shifted_swap_spread), spread(v.shifted_clipped_spread),
             spread(v.shifted_capcap_spread)] for v in qt.itertuples()]
    r.table("The same view moves the cap-cap spread more than the clipped spread",
            "Hour-weighted quarter mean A$/MWh, destination minus origin, under historical and shifted state frequencies.",
            ["Direction", "Season", "Swap, historical", "Clipped, historical", "Cap-cap, historical", "Swap, shifted",
             "Clipped, shifted", "Cap-cap, shifted"], rows, "qtotals")
    fig = Figure(figsize=(10, 4.2))
    ax = fig.subplots()
    labels = [f"{v.direction} {v.season.split()[0]}" for v in qt.itertuples()]
    pos = np.arange(len(qt))
    de = (qt.shifted_energy_unit_aud - qt.historical_energy_unit_aud).to_numpy()
    dc = (qt.shifted_cap_unit_aud - qt.historical_cap_unit_aud).to_numpy()
    ax.bar(pos - .2, de, width=.4, color=BAND_COLOURS["energy"], label="Energy band")
    ax.bar(pos + .2, dc, width=.4, color=BAND_COLOURS["cap"], label="Cap band")
    ax.set_xticks(pos, labels)
    ax.set_ylabel("Change, A$ per unit")
    ax.legend(frameon=False, ncol=2, loc="upper right")
    fig.tight_layout()
    r.figure(fig, "Where the shifted view adds value",
             "Shifted minus historical quarter value per unit by band. Seasons Q1 to Q4.", "qtotals")
    r.p("A trader who wants the energy-band value alone holds the SRA and sells the cap-cap spread, short the destination "
        "cap and long the origin cap. Per MWh the hedge pays the destination price above A$300 and receives the origin "
        "price above A$300, whatever flows. The SRA pays only for flow that reaches the destination while prices are "
        "separated. The next table splits cap-band intervals and cash by which region was above the strike.", "decomp")
    x = bd[bd.direction.isin(MAIN)].set_index(["direction", "period"])
    rows = []
    for d in MAIN:
        for period in ("all", "2022", "ex_2022"):
            v = x.loc[(d, period)]
            rows.append([d, PERIOD_NAMES[period], pct(v.cap_dest_only_interval_share), pct(v.cap_both_interval_share),
                         pct(v.cap_origin_only_interval_share), pct(v.cap_dest_only_cash_share), pct(v.cap_both_cash_share),
                         pct(v.cap_origin_only_cash_share, 2), spread(v.dest_cap_payout), spread(v.origin_cap_payout),
                         pct(v.cap_loss_share), pct(v.energy_loss_share)])
    r.table("What a cap-cap hedge leaves behind",
            f"Shares of cap-band intervals and cap-band cash by which region exceeded A$300/MWh, the mean destination and "
            f"origin cap payouts in A$/MWh over all intervals, and loss shares by band, {WINDOW}. Origin-only intervals earn "
            "almost no cash in this direction.",
            ["Direction", "Period", "Destination-only intervals", "Joint intervals", "Origin-only intervals",
             "Cap cash, destination-only", "Cap cash, joint", "Cap cash, origin-only", "Destination cap payout",
             "Origin cap payout", "Cap-band loss share", "Energy-band loss share"],
            rows, "decomp", "bands")
    q, vn = x.loc[("QLDNSW", "all")], x.loc[("VICNSW", "all")]
    r.p(f"Joint scarcity is the first residual risk. When both regions exceed the strike, the two caps net to the price "
        f"spread, which the hedger pays, while SRA cash depends on how much flow reaches the destination. Joint intervals "
        f"were {pct(q.cap_both_interval_share)} of QLDNSW cap-band intervals and earned {pct(q.cap_both_cash_share)} of its "
        f"cap-band cash. Destination-only scarcity with little qualifying flow is the second. The hedger pays the full "
        f"destination excess, and the SRA earns only on the flow that reaches the destination, which falls when the "
        f"interconnector is limited or flows the other way. Destination-only intervals were "
        f"{pct(q.cap_dest_only_interval_share)} of QLDNSW cap-band intervals and earned {pct(q.cap_dest_only_cash_share)} of "
        f"its cap-band cash. The third is the energy-band cash itself, which the hedge never touches. Its frequency and "
        f"severity carry the whole energy-band value, and losses took {pct(q.energy_loss_share)} of QLDNSW lossless "
        f"energy-band residue and {pct(vn.energy_loss_share)} on VICNSW.", "decomp")
    r.p(f"Origin-only scarcity is not a risk for this position. The long origin cap pays the hedger the origin excess, "
        f"while the SRA earns {pct(q.cap_origin_only_cash_share, 2)} of QLDNSW cap-band cash in those intervals. They were "
        f"{pct(q.cap_origin_only_interval_share)} of QLDNSW cap-band intervals and {pct(vn.cap_origin_only_interval_share)} "
        "on VICNSW. The basis there favours the hedger.", "decomp")
    cq = ev["capq"]
    fig = Figure(figsize=(10, 5.8))
    axes = fig.subplots(2, 1)
    for ax, d in zip(axes, ("QLDNSW", "VICNSW")):
        g = cq[cq.direction == d]
        for flag, colour, label in ((False, "#5696b9", "Other quarters"), (True, "#b5443b", "2022 quarters")):
            h = g[g.year_2022 == flag]
            ax.scatter(h.capcap_spread.round(2), h.cap_unit_aud.round(0), color=colour, label=label)
        ax.set_ylabel(f"{d} cap-band A$ per unit")
        ax.set_xlabel("Quarterly cap-cap spread, A$/MWh")
    axes[0].legend(frameon=False, ncol=2, loc="upper left")
    fig.tight_layout()
    r.figure(fig, "Quarterly cap-band SRA cash against the cap-cap spread",
             f"One point per quarter, {WINDOW}, 19 quarters per direction. A tight line would mean a fixed cap-cap hedge "
             "ratio strips the cap band.", "capq")
    rq = {d: corr(cq[cq.direction == d].capcap_spread, cq[cq.direction == d].cap_unit_aud) for d in MAIN}
    rx = {d: corr(cq[(cq.direction == d) & ~cq.year_2022].capcap_spread, cq[(cq.direction == d) & ~cq.year_2022].cap_unit_aud) for d in MAIN}
    r.p(f"Across 19 quarters the correlation between QLDNSW cap-band cash and the cap-cap spread was "
        f"{_num(rq['QLDNSW'], 2)}, and {_num(rx['QLDNSW'], 2)} without 2022. In 2022 Queensland was the scarcer region in "
        f"several quarters, so the cap-cap spread was negative while QLDNSW still earned cap-band cash. For VICNSW the "
        f"correlations were {_num(rq['VICNSW'], 2)} and {_num(rx['VICNSW'], 2)}. Outside 2022 a cap-cap hedge would have "
        "moved with QLDNSW cap-band cash. In a quarter of origin scarcity both legs paid this position, since the SRA "
        "still earned cap-band cash and the hedger received the net origin excess.", "capq")


def basslink_and_loop(r, ev, bn):
    r.section("basslink-loop", "Basslink notional residue and the loop period")
    r.p("Basslink had no SRA units before July 2026. This study computes a notional residue with the same formula on "
        "metered flow and loss factors and 500 notional units. The figures are labelled notional everywhere.",
        "spec", "basslink", "bands")
    rows = [[v.direction + " (notional)", str(v.year), _num(v.quarters), aud(v.quarter_unit_aud), aud(v.energy_quarter_unit_aud),
             aud(v.cap_quarter_unit_aud), pct(v.cap_cash_share), _num(v.mean_flow_mw), spread(v.swap_spread)] for v in bn.itertuples()]
    r.table("Basslink notional residue per unit by year",
            f"Notional A$ per unit per quarter, 500 units, metered flow, {WINDOW}. Mean flow is towards the destination.",
            ["Direction", "Year", "Quarters", "Unit cash", "Energy band", "Cap band", "Cap share", "Mean flow MW",
             "Swap spread"], rows, "basslink")
    w = ev["pec"]
    rows = [[v.era, v.window, _num(v.days), f"{v.first} to {v.last}", _num(v.median_flow), spread(v.median_spread),
             pct(v.reverse_share)] for v in w.sort_values(["first", "window"], ascending=[True, False]).itertuples()]
    r.table("EnergyConnect commissioning windows, October and November 2026",
            "Median NSW-to-SA flow in MW and median SA less NSW price in A$/MWh over midday (10:00 to 15:00) and evening "
            "(16:00 to 21:00) half-hours in each commissioning era. Eastbound share is the share of those half-hours with flow "
            "from SA to NSW. Descriptive only. The windows lie outside this study's panel.",
            ["Era", "Window", "Days", "Dates", "Median flow", "Median SA less NSW", "Eastbound share"], rows, "pec")
    st = ev["stress"]
    dirs = {d["direction"]: d for d in st["directions"]}
    r.p(f"The congestion-drivers study repeated the {st['eligible_days']} commissioning days from {st['first_source_day']} "
        f"to {st['last_source_day']} across {st['quarter']}. The result is a stress case, not a forecast. VICNSW came to "
        f"{aud(dirs['VICNSW']['expected_aud_per_unit'])} per unit with a P10 to P90 range of {aud(dirs['VICNSW']['p10'])} to "
        f"{aud(dirs['VICNSW']['p90'])}. The loop changes which directions share residue and how flow splits around it, "
        "so the regional states of this study do not transfer to the loop period without a separate settlement record.",
        "stress", "pec")


def methods(r, ev, archives, folder):
    r.section("methods", "Limitations, methods and reproduction")
    r.p("This study describes history. It fits no forecasting model and uses no forward prices. Regional states use "
        "realised availability, demand and fuel prices, so the values are conditional on knowing the state. A forward "
        "valuation needs a view on state frequencies from information available at the trade date.", "spec")
    rows = [
        ["Window", f"Intervals ending 2021-10-01 00:05 to 2026-07-01 00:00, fixed NEM time (UTC+10). Hour, day and quarter use interval end minus five minutes."],
        ["Blocks", "Midday 10:00 to 15:00, evening 16:00 to 21:00, overnight all other hours, by interval-start hour."],
        ["Cap strike", f"A${CAP_STRIKE:.0f}/MWh. An interval is cap band if either regional price exceeds it."],
        ["Coal", "Fixed A$/MWh: " + ", ".join(f"{k} {v:.0f}" for k, v in COAL_COST.items()) + ". 2022 stress case: "
         + ", ".join(f"{k} {v:.0f}" for k, v in COAL_STRESS_2022.items()) + f". {COAL_MIN_LOAD:.0%} of available coal offered A$1 below VRE."],
        ["Gas", f"{GAS_HEAT_RATE:.0f} GJ/MWh × daily hub price: " + ", ".join(f"{k} {v}" for k, v in GAS_HUB.items()) + "."],
        ["Wind and solar", "Minus the CER quarter-end LGC spot price."],
        ["Hydro", f"{HYDRO_EVENING_GAS_FACTOR} × regional gas cost in the evening. Regional coal cost + A${HYDRO_COAL_ADDER:.0f} otherwise."],
        ["Batteries", "Do not set price in the assumed stack. Net discharge reduces the demand the stack must meet."],
        ["Peakers", "Hedged gas and hydro capacity offers at cost. The unhedged share, liquid fuel and any shortfall sit above A$300."],
        ["Hedge cases", ". ".join(f"{k.capitalize()}: {int(100 * s)}% coal swap cover and {int(100 * c)}% peaker cap cover" for k, (s, c) in HEDGE_CASES.items()) + ". Base case for headlines."],
        ["Retail load", f"AER small-customer share × regional demand × {MASS_MARKET_FRACTION}."],
        ["Natural flow", f"Sign of destination minus origin marginal cost. A gap within A${NATURAL_DEADBAND:.0f}/MWh is balanced."],
    ]
    r.doc.table(["Assumption", "Value"], rows)
    dr = ev["demand_reconstruction"].groupby("region").agg(months=("month", "nunique"), bias=("bias_mw", "mean"),
                                                            mae=("mae_mw", "mean"), mae_pct=("mae_pct", "mean"))
    r.p("The table below compares hourly reconstructed operational demand with the drivers panel. Bias and MAE are in MW.",
        "demand")
    r.doc.table(["Region", "Months", "Mean bias", "Mean MAE", "MAE %"],
                [[reg, _num(v.months), _num(v.bias, 1), _num(v.mae, 1), _num(v.mae_pct, 2)] for reg, v in dr.iterrows()])
    by_stage = archives.drop_duplicates("url").groupby("stage").agg(files=("url", "size"), bytes=("bytes", "sum"))
    r.p(f"The dispatch stage read {int(by_stage.loc['dispatch', 'files'])} monthly DISPATCHLOAD archives, "
        f"{by_stage.loc['dispatch', 'bytes'] / 1e9:.1f} GB in total, and kept hourly unit aggregates. The setter stage read "
        f"{int(by_stage.loc['price_setter', 'files']):,} daily NemPriceSetter files. Every file's URL, size, SHA-256 and "
        "retrieval time is in the archive evidence. Raw archives were deleted after aggregation. The September 2025 "
        "DISPATCHLOAD archive lacks 20 hours on 30 September. The study leaves them unfilled, so the pair panel has one "
        "fewer day than the residue panel.", "archives")
    src = json.loads((CONTEXT / "sources.json").read_text("utf-8"))
    r.doc.table(["Context source", "Bytes", "SHA-256", "Retrieved"],
                [[s["canonical_url"], _num(s["bytes"]), s["sha256"], s["retrieved"]] for s in src])
    r.p("Offer data would close the largest gap. The assumed stack prices each technology at fuel cost, and the "
        "merit-order section shows where that fails. Bid and offer files for the same window would replace assumed costs with offered prices "
        "and let the stack represent batteries. The offer data plan sets out the download, the storage budget and the "
        "decision gate.", "bidplan")
    r.p("Rebuild the study from the repository root with these commands. The acquisition stages skip completed months.")
    r.doc.html.append("<pre><code>" + escape(REBUILD) + "</code></pre>")
    r.doc.md.append("```\n" + REBUILD + "\n```")


REBUILD = """python -m nemic.attribution registry
python -m nemic.attribution dispatch
python -m nemic.attribution setters
python -m nemic.attribution context
python -m nemic.attribution analysis
python -m nemic.attribution report
python -m nemic.attribution verify"""


def front_matter(r, ev):
    db = ev["db"]
    intervals = int(db[db.direction == "VICNSW"].intervals.sum())
    metrics = [("Window", "Oct 2021 to Jun 2026", "19 quarters, fixed NEM time"),
               ("Five-minute intervals", _num(intervals), "Per direction"),
               ("Directions", str(db.direction.nunique()), "Six settled, two Basslink notional"),
               ("Day-blocks", _num(len(db)), "Direction × day × block")]
    title = "What drives interregional residue"
    dek = ("Regional stacks, fuel costs and portfolio positions against SRA cash, swap spreads and cap-cap spreads in the "
           "National Electricity Market, October 2021 to June 2026.")
    html = [f'<header class="masthead"><div class="brand"><strong>Interflow</strong><span>Electricity market research</span></div>'
            f'<div class="dateline">Australian National Electricity Market<br>9 December 2026</div></header>'
            f'<header class="hero-band"><h1>{escape(title)}</h1><p>{escape(dek)}</p></header>',
            '<div class="metrics">' + "".join(theme.metric(*m) for m in metrics) + "</div>",
            '<section class="front"><div><h2>Principal findings</h2><ol>' + "".join("<li>" + escape(f) + "</li>" for f in r.findings)
            + '</ol></div><aside class="research-note"><h3>Measurement basis</h3><p>Five-minute prices and settled directional '
              'residue, aggregated to day-blocks. Fixed UTC+10. A$ throughout. Historical comparables only: no fitted model and '
              'no futures prices.</p><p>Cap band means either regional price above A$300/MWh.</p></aside></section>']
    md = ["# " + title, dek, " · ".join(f"{m[0]} **{m[1]}**" for m in metrics), "## Principal findings",
          "\n".join(f"{i}. {f}" for i, f in enumerate(r.findings, 1))]
    return title, html, md


def link_citations(html):
    return re.sub(r"\[(\d+)\]", lambda m: f'<a href="#source-{m.group(1)}">[{m.group(1)}]</a>', html)


def render(output_dir=REPORT):
    ev = load()
    with (DRIVERS / "replay_catalog.json").open(encoding="utf-8") as stream:
        ev["replay"] = json.load(stream)
    ev["stress"] = json.loads((DRIVERS / "quarter_commissioning_stress.json").read_text("utf-8"))
    ev["hedges"] = pd.read_csv(DRIVERS / "quarter_ahead_hedges.csv")
    ev["scores"] = pd.read_csv(DRIVERS / "quarter_benchmark_scores.csv")
    ev["pec"] = pd.read_csv(DRIVERS / "pec_commissioning_windows.csv")
    ev["gas"] = pd.read_csv(CONTEXT / "gas_daily.csv")
    ev["coal"] = pd.read_csv(CONTEXT / "coal_newc_monthly.csv")
    ev["lgc"] = pd.read_csv(CONTEXT / "lgc_quarterly.csv")
    ev["policy_events"] = pd.read_csv(CONTEXT / "policy_events.csv")
    r = Report(output_dir)
    for old in r.doc.figure_dir.glob("exhibit-*.png"):
        old.unlink()
    bd = r.derive(band_decomposition(ev["db"]), "band_decomposition")
    ev["capq"] = r.derive(cap_quarterly(ev["residue_bands_quarterly"]), "cap_quarterly")
    sq = r.derive(setter_quarterly(ev["stack_states_quarterly"]), "setter_quarterly")
    agree = r.derive(setter_agreement(ev["setter_confusion"], pd.read_csv(DATA / "setter_confusion_before_minload.csv")),
                     "setter_agreement")
    costs = r.derive(marginal_costs(ev["gas"], ev["lgc"]), "marginal_costs")
    dv = r.derive(dest_state_values(ev["pb"]), "dest_state_values")
    ps = r.derive(position_summary(ev["portfolio_positions"]), "position_summary")
    qt = r.derive(quarter_view_totals(ev["quarter_view_examples"]), "quarter_view_totals")
    bn = r.derive(basslink_notional(ev["db"]), "basslink_notional")
    archives = r.derive(source_archives(), "source_archives")

    prior_work(r, ev)
    residue_bands(r, ev, bd)
    regional_stack(r, ev, sq)
    fuel_costs(r, ev, costs)
    assumed_vs_observed(r, ev, agree)
    natural_flow(r, ev)
    state_values(r, ev, dv)
    portfolios(r, ev, ps)
    quarter_view(r, ev, qt, bd)
    basslink_and_loop(r, ev, bn)
    methods(r, ev, archives, output_dir / "evidence")
    sources_section(r, output_dir)

    title, front_html, front_md = front_matter(r, ev)
    doc = r.doc
    (output_dir / "report.md").write_text("\n\n".join(front_md + doc.md) + "\n", "utf-8")
    body = "\n".join(link_citations(h) if not h.startswith(("<figure", '<h2 id="sources"', '<p id="source-'))
                     else re.sub(r'(<p class="figure-note">)(.*?)(</p>)', lambda m: m.group(1) + link_citations(m.group(2)) + m.group(3), h)
                     for h in doc.html)
    front = "\n".join(link_citations(h) for h in front_html)
    headings = re.findall(r'<h2 id="([^"]+)">([^<]+)</h2>', body)
    rail = ('<aside class="research-rail"><h3>Contents</h3><nav class="toc">'
            + "".join(f'<a href="#{k}">{h}</a>' for k, h in headings) + "</nav></aside>")
    css = (PRIOR.parent / "institutional.css").read_text("utf-8") + EXTRA_CSS
    runtime = "<script>" + get_plotlyjs() + "</script><script>" + (ASSETS / "report_charts.js").read_text("utf-8") + "</script>"
    intro = ("<p>Hover or tap for values. Drag to zoom, use the toolbar to pan or fit the chart, and double-click to reset. "
             "Click a legend item to toggle its series.</p>")
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
            f'initial-scale=1"><title>{escape(title)}</title><style>{css}</style></head><body><main>{front}'
            f'<div class="reading-layout"><article class="research-body">{intro}{body}</article>{rail}</div></main>{runtime}</body></html>')
    (output_dir / "report.html").write_text(page, "utf-8")
    return r


EXTRA_CSS = (
    "figure img{display:block;width:100%;height:auto}.table-wrap{max-width:100%;overflow:auto}.research-body{min-width:0}"
    ".research-body figure{margin:24px 0}.figure-note{font-size:13px;color:#526373}.research-rail a{display:block}"
    ".research-body figcaption{color:#073c64;font-weight:600}.research-body table{font-variant-numeric:tabular-nums}"
    ".sources{overflow-wrap:anywhere}.research-body details{overflow-wrap:anywhere}.exhibit-title{color:#073c64;margin:26px 0 6px}"
    ".research-body pre{overflow:auto;background:#f6f9fb;padding:12px}.front ol{padding-left:20px}.front li{margin:0 0 10px}"
    ".interactive-exhibit{width:100%;min-width:0}.interactive-exhibit:empty{display:none}.interactive-exhibit.ready+picture{display:none}"
    ".interactive-exhibit .modebar{touch-action:manipulation}"
    "@media(max-width:600px){.interactive-exhibit.ready{padding-top:28px}.interactive-exhibit .modebar-container{top:-26px!important}}"
)


def sources_section(r, output_dir):
    doc = r.doc
    doc.section("sources", "Sources and downloadable evidence")
    for key in SOURCE_HREF:
        r.numbers.setdefault(key, len(r.numbers) + 1)
    for key, n in sorted(r.numbers.items(), key=lambda item: item[1]):
        label, href = SOURCE_HREF[key]
        doc.html.append(f'<p id="source-{n}"><a href="{escape(href, quote=True)}">[{n}] {escape(label)}</a></p>')
        doc.md.append(f"[{n}] [{label}]({href})")
    folder = output_dir / "evidence"
    files = sorted(p.relative_to(output_dir).as_posix() for p in folder.rglob("*") if p.suffix in {".csv", ".json"})
    doc.html.append('<ul class="sources">' + "".join(f'<li><a href="{escape(f, quote=True)}" download>{escape(f)}</a></li>' for f in files) + "</ul>")
    doc.md.extend(f"- [{f}]({f})" for f in files)
    doc.html.append("<details><summary>SHA-256 checksums of the evidence files</summary>")
    doc.table(["Evidence file", "SHA-256"], [[f, sha256((output_dir / f).read_bytes()).hexdigest()] for f in files])
    doc.html.append("</details>")


def write_manifest(output_dir=REPORT):
    files = {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(output_dir.rglob("*"))
             if p.is_file() and p.name != "manifest.json" and "qa" not in p.parts}
    inputs = [*sorted((ROOT / "nemic/attribution").glob("*.py")),
              ROOT / "nemic/congestion/presentation.py", ROOT / "nemic/congestion/interactive.py",
              ASSETS / "report_charts.js", PRIOR.parent / "institutional.css", PRIOR.parent / "report_theme.py",
              ROOT / "execution/congestion_attribution_v1/SPEC.md", ROOT / "execution/congestion_attribution_v1/BID_DATA_PLAN.md",
              *sorted(PANEL.glob("*.parquet")), DATA / "setter_confusion_before_minload.csv",
              DATA / "reference/unit_registry.parquet", *sorted((DATA / "dispatch").glob("*.json")),
              *sorted((DATA / "price_setter").glob("*.json")),
              *(DRIVERS / n for n in ("quarter_ahead_cash.csv", "quarter_ahead_hedges.csv", "quarter_benchmark_scores.csv",
                                      "replay_catalog.json", "pec_commissioning_windows.csv", "quarter_commissioning_stress.json"))]
    files.update({p.relative_to(ROOT).as_posix(): sha(p) for p in inputs})
    write_json(output_dir / "manifest.json", {"sha256": files, "render": "python -m nemic.attribution report",
                                              "verify": "python -m nemic.attribution verify",
                                              "rebuild": REBUILD.splitlines()})
    return files


def main(argv=None):
    argparse.ArgumentParser(prog="python -m nemic.attribution report", description=__doc__).parse_args(argv)
    r = render()
    files = write_manifest()
    print(f"report: {r.exhibits} exhibits, {len(r.findings)} findings, {len(files)} hashed files")
