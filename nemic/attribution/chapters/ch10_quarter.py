"""Historical state reweighting and cash settlement of a specified short cap spread."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from nemic.attribution.report import MAIN, aud, pct

SOURCES = [
    (
        "weightgrid",
        "State-frequency sensitivities, with membership and probability checks",
        "evidence/report_frequency_sensitivities.csv",
    ),
    (
        "omitq",
        "April–June sensitivity with each delivery quarter omitted",
        "evidence/report_quarter_influence.csv",
    ),
    ("capbook", "Historical unit and fixed-MW cap settlements per quarter", "evidence/report_cap_book.csv"),
    (
        "extend",
        "Data extensions: offers, forecasts and executable hedge prices",
        "../../execution/congestion_attribution_v1/DATA_EXTENSIONS.md",
    ),
]


def scenario_grid(classes):
    rows = []
    for (d, s), x in classes.groupby(["direction", "season"]):
        days = x.loc[x.block == "all", "days_in_quarter"].item()
        classes_ = x[x.block != "all"]
        for label, block, target in [
            ("NSW gas or cap evening", "evening", ("gas", "cap")),
            ("NSW VRE midday", "midday", ("VRE",)),
        ]:
            for bump in (0, 0.25, 0.5, 1.0):
                a = classes_.historical_frequency.copy()
                subset = classes_.block == block
                hit = subset & classes_.dest_tech.isin(target)
                p = a[hit].sum()
                new = min(1.0, p * (1 + bump))
                rest = subset & ~hit
                if p:
                    a.loc[hit] *= new / p
                residual_mass = a[rest].sum()
                if residual_mass:
                    a.loc[rest] *= (1 - new) / residual_mass
                energy = days * a.dot(classes_.mean_energy_per_unit_aud)
                cap = days * a.dot(classes_.mean_cap_per_unit_aud)
                rows.append(
                    (
                        d,
                        s,
                        label,
                        bump,
                        p,
                        new,
                        float((a.groupby(classes_.block).sum() - 1).abs().max()),
                        energy,
                        cap,
                        energy + cap,
                    )
                )
    return pd.DataFrame(
        rows,
        columns=[
            "direction",
            "season",
            "view",
            "increase",
            "historical_probability",
            "scenario_probability",
            "max_block_mass_error",
            "energy",
            "cap",
            "total",
        ],
    )


def omission(pb):
    rows = []
    for d in ("QLDNSW", "VICNSW"):
        x = pb[(pb.direction == d) & (pb.day.dt.quarter == 2)]
        quarters = sorted(x.quarter.unique())
        for omitted in [None, *quarters]:
            s = x[x.quarter != omitted] if omitted else x
            e = s[s.block == "evening"]
            hit = e.dest_marginal_tech.isin(["gas", "cap"])
            p = hit.mean()
            w = min(1.0, 1.5 * p) - p
            old = s.groupby("quarter").cash_per_unit_aud.sum().mean()
            delta = (
                91 * w * (e.loc[hit, "cash_per_unit_aud"].mean() - e.loc[~hit, "cash_per_unit_aud"].mean())
                if 0 < p < 1
                else 0.0
            )
            rows.append(
                (d, omitted or "none", s.quarter.nunique(), len(e), int(hit.sum()), old, delta, old + delta)
            )
    return pd.DataFrame(
        rows,
        columns=[
            "direction",
            "omitted",
            "quarters",
            "evenings",
            "target_evenings",
            "historical",
            "tilt_change",
            "shifted",
        ],
    )


def render(r, ev):
    r.section("ch10-quarter", "From a view on NSW evenings to a quarter and a hedge")
    r.p(
        "Start with a view that specifies what changes and what stays put. Suppose NSW has more evenings when the assumed stack reaches gas or the cap tier. Keep the seasonal day count, other blocks and each class’s conditional settlement unchanged. Within the evening block increase the frequency of the selected classes and reduce the others in proportion. This describes a different mix of observed days; it is not a dispatch simulation of building or retiring a plant.",
        "qview",
    )
    r.callout(
        "MECHANISM",
        "Reweight days, not megawatt-hours of already averaged spread",
        "For each block, multiply each class’s share of days by its mean dollars per unit per block. Sum over classes and blocks, then multiply by delivery days. Do not multiply by block hours again: the unit cash already contains its five-minute energy. For a swap or cap, instead average the per-MWh settlement using the delivery hours in each block.",
        "qview",
        "qtotals",
    )
    grid = r.derive(scenario_grid(ev["quarter_view_examples"]), "frequency_sensitivities")
    omit = r.derive(omission(ev["pb"]), "quarter_influence")
    qt = ev["qt"]
    d2 = grid[(grid.season == "Q2 autumn") & (grid.view == "NSW gas or cap evening")]
    t = d2.set_index(["direction", "increase"])
    q0, q1 = t.loc[("QLDNSW", 0.0)], t.loc[("QLDNSW", 0.5)]
    v0, v1 = t.loc[("VICNSW", 0.0)], t.loc[("VICNSW", 0.5)]
    r.p(
        f"In April–June, increasing the frequency by half moves the NSW gas-or-cap evening share from {pct(q0.historical_probability)} to {pct(q1.scenario_probability)}, not up by fifty percentage points. The QLDNSW quarter moves from {aud(q0.total)} to {aud(q1.total)} per unit; {aud(q1.cap-q0.cap)} of the change is cash earned during cap-band intervals. The same NSW view moves VICNSW from {aud(v0.total)} to {aud(v1.total)}. The contracts share an importing region; they do not share a distribution of conditional transfers.",
        "weightgrid",
    )
    fig = Figure(figsize=(8.5, 4), layout="constrained")
    ax = fig.subplots()
    for (d, view), g in grid[grid.season == "Q2 autumn"].groupby(["direction", "view"]):
        ax.plot(g.increase * 100, (g.total - g.total.iloc[0]) / 1000, label=f"{d}: {view}")
    ax.set(
        xlabel="Relative increase in specified class frequency (%)", ylabel="Change (A$000/unit per quarter)"
    )
    ax.legend(fontsize=8)
    r.figure(
        fig,
        "A midday renewable state is not a substitute for an evening scarcity state",
        "April–June. The remaining probability in the affected block funds each increase. A zero initial share stays zero. Download includes both bands for every season.",
        "weightgrid",
    )
    r.p(
        "The slope is the probability transferred times the difference between the target classes’ mean payoff and that of the classes they displace. It can be small even for a large change in probability. A renewable-marginal midday in NSW also differs from a renewable-marginal midday in Victoria: changing the origin rather than the destination can reverse the expected price difference. The calculation neither prices a new generator nor allows an unprecedented class to appear.",
        "weightgrid",
    )
    r.table(
        "The same evening view translated into the other two instruments",
        "Mean A$/MWh, NSW minus origin, April–June. Amounts are expected spot settlement under the stated mix, not observed futures quotes.",
        [
            "Route",
            "Base: historical → shifted",
            "Clipped: historical → shifted",
            "Cap-cap: historical → shifted",
        ],
        [
            [
                v.direction,
                *[
                    f"{v[k]:.2f} → {v[j]:.2f}"
                    for k, j in [
                        ("historical_swap_spread", "shifted_swap_spread"),
                        ("historical_clipped_spread", "shifted_clipped_spread"),
                        ("historical_capcap_spread", "shifted_capcap_spread"),
                    ]
                ],
            ]
            for _, v in qt[qt.season == "Q2 autumn"].iterrows()
        ],
        "qtotals",
    )
    r.p(
        f"The historical frequencies reproduce the seasonal cash means to within {pct((qt.historical_unit_aud/qt.realised_mean_quarter_per_unit_aud-1).abs().max(),2)}; the small discrepancy is in July–September, where incomplete dispatch coverage reduces matched days. That reconciliation verifies the units and weighting, not an ability to predict the mix. The same realised class values enter both sides.",
        "qtotals",
        "demand",
    )
    cq = ev["capq"]
    q2 = cq[(cq.direction == "QLDNSW") & cq.quarter.str.endswith("Q2")]
    two = q2.nlargest(2, "cap_unit_aud")
    fig = Figure(figsize=(8.5, 4), layout="constrained")
    ax = fig.subplots()
    ax.bar(np.arange(len(q2)), q2.cap_unit_aud / 1000, color="#b5443b")
    ax.set_xticks(np.arange(len(q2)), q2.quarter)
    ax.set_ylabel("Cap-band cash (A$000/unit)")
    r.figure(
        fig,
        "Two April–June quarters supplied most of the Queensland pool’s cap-band cash",
        "All five April–June deliveries in the panel. These are gross unit settlements, not class-weighted projections.",
        "capq",
    )
    r.p(
        f'{" and ".join(sorted(two.quarter))} contributed {pct(two.cap_unit_aud.sum()/q2.cap_unit_aud.sum())} of that cash. A large sample of five-minute prices has not supplied a large sample of independent April–June scarcity episodes. To test whether one quarter sets the result, omit it, rebuild both the state frequencies and conditional means, and repeat the same tilt.',
        "capq",
        "omitq",
    )
    g = omit[omit.omitted != "none"]
    fig = Figure(figsize=(8.5, 4), layout="constrained")
    ax = fig.subplots()
    for j, (d, h) in enumerate(g.groupby("direction")):
        i = np.arange(len(h))
        ax.bar(i + (j - 0.5) * 0.36, h.tilt_change / 1000, width=0.36, label=d)
    ax.set_xticks(i, h.omitted)
    ax.set(xlabel="Delivery quarter left out", ylabel="Tilt uplift (A$000/unit)")
    ax.legend()
    r.figure(
        fig,
        "Leaving one delivery out changes the size of the same view",
        "Both the historical mix and class values are recalculated. A sensitivity to sample membership, not a confidence interval.",
        "omitq",
    )
    uq = g[g.direction == "QLDNSW"].tilt_change
    r.p(
        f"The Queensland uplift ranges from {aud(uq.min())} to {aud(uq.max())} per unit across those omissions. That is a range for the change from each reduced sample’s own baseline, not the range of future payouts. A quarter-ahead analyst can disagree separately with the frequency assumption and with the payoff attached to an assumed gas evening.",
        "omitq",
    )
    r.subsection("ch10-book", "A hedge in MW per unit, not dollars per megawatt-hour")
    hours = (
        ev["residue_bands_quarterly"]
        .query("band == 'all'")
        .set_index(["direction", "quarter"])
        .quarter_intervals
        / 12
    )
    b = cq[cq.direction.isin(MAIN)].set_index(["direction", "quarter"]).copy()
    b["hours"] = hours
    b["long_cap_mw_aud"] = b.capcap_spread * b.hours
    # Fixed illustrative trade size across directions. No regression or claim of optimal hedge size.
    mw = 0.25
    b["short_cap_aud"] = -mw * b.long_cap_mw_aud
    b["net_cap_band_aud"] = b.cap_unit_aud + b.short_cap_aud
    b["net_whole_unit_aud"] = b.unit_cash_aud + b.short_cap_aud
    b["mw_per_unit"] = mw
    b = r.derive(b.reset_index(), "cap_book")
    r.p(
        f"Hold one SRA unit and sell {mw:.2f} MW of destination cap minus origin cap. The short spread pays the destination excess and receives the origin excess. Multiply the quarterly average cap difference by actual delivery hours and by {mw:.2f} before subtracting it from unit cash. This is a fixed illustration, not a fitted or recommended hedge size. The same position is deliberately used across routes so different errors cannot be attributed to different sizing.",
        "capbook",
    )
    fig = Figure(figsize=(9, 6), layout="constrained")
    axes = fig.subplots(2, 1, sharex=True)
    for ax, d in zip(axes, ["QLDNSW", "VICNSW"]):
        h = b[b.direction == d]
        i = np.arange(len(h))
        ax.plot(i, h.cap_unit_aud / 1000, label="Gross cap-band cash")
        ax.plot(i, h.short_cap_aud / 1000, label="Short cap spread")
        ax.plot(i, h.net_cap_band_aud / 1000, label="Combined")
        ax.set_ylabel(d + " (A$000/unit)")
    axes[0].legend(ncol=3, fontsize=8)
    axes[-1].set_xticks(i[::3], h.quarter.iloc[::3])
    axes[-1].set_xlabel("Delivery quarter")
    r.figure(
        fig,
        "A short cap spread offsets some quarters and pays alongside the unit in others",
        f"{mw:.2f} MW sold per unit. All six mainland books, including whole-unit settlements, are downloadable. Premiums and costs excluded.",
        "capbook",
    )
    sample = b[(b.direction == "QLDNSW") & (b.quarter == "2022Q2")].iloc[0]
    r.p(
        f"In April–June 2022, Queensland’s cap exceeded NSW’s on average: NSW less Queensland was {aud(sample.capcap_spread,2)}/MWh. The sold spread therefore received {aud(sample.short_cap_aud)} per unit over {sample.hours:,.0f} delivery hours, alongside {aud(sample.cap_unit_aud)} of cap-band SRA cash. Both legs can pay because one is signed across every hour and the other is one-sided and tied to flow. This favourable outcome is basis risk too: a change in which region is scarce can reverse the offset.",
        "capbook",
    )
    v = ev["bd"].query("direction == 'QLDNSW' and period == 'all'").iloc[0]
    r.table(
        "Read the short spread in each price state",
        "Queensland to NSW. Frequency and cash shares are conditional on at least one region above strike.",
        ["Price state", "Intervals", "Cap-band cash", "Settlement on the short cap spread"],
        [
            [label, pct(v[f"cap_{key}_interval_share"]), pct(v[f"cap_{key}_cash_share"], 2), pay]
            for key, label, pay in [
                ("dest_only", "NSW only", "Pays NSW excess, even at zero flow"),
                ("both", "Both regions", "Receives origin price less destination price; either sign"),
                ("origin_only", "Queensland only", "Receives Queensland excess"),
            ]
        ],
        "decomp",
    )
    r.callout(
        "TAKEAWAY",
        "What to compare at the trade date",
        "For a given delivery quarter, mark the clipped forward spread as the quoted base difference less the quoted cap difference. Compare that with the scenario’s clipped settlement on the same MW and hours. Separately compare the gross SRA scenario with the tranche purchase price, and add the premium received or paid on the cap overlay. Execution spreads, financing, fees and collateral belong in the comparison. Without dated base and cap quotes the book above measures a historical settlement exposure, not a relative-value signal.",
        "extend",
        "v3",
    )
    r.finding(
        f"Increasing NSW gas-or-cap evening frequency by half adds {aud(q1.total-q0.total)} to the historical April–June QLDNSW unit and {aud(v1.total-v0.total)} to VICNSW. Two quarters supplied {pct(two.cap_unit_aud.sum()/q2.cap_unit_aud.sum())} of QLDNSW’s April–June cap-band cash.",
        "weightgrid",
        "capq",
    )
