"""Compare marginal technologies, locations and markets without equating weights to MWh."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from nemic.attribution.common import COAL_MIN_LOAD
from nemic.attribution.report import QUARTERS, TECH_COLOURS, WINDOW, aud, pct

SOURCES = [
    (f"ch06_{name}", label, f"evidence/report_ch06_{name}.csv")
    for name, label in (
        ("storage", "Battery share of energy-price setter weight under two market conventions"),
        ("mix", "Observed fuel and location within each assumed technology and operating block"),
        ("location", "Local and non-local setter weight and same-technology agreement"),
        ("remote", "Destination-local weight and recorded cash on the two NSW import routes"),
    )
] + [
    (
        "ch06_nemde",
        "AEMO, NEMDE market data and daily energy price-setter files",
        "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/",
    )
]
REGIONS = ["NSW", "QLD", "VIC", "SA", "TAS"]


def _axes(label):
    fig = Figure(figsize=(9, 4))
    ax = fig.subplots()
    ax.set_ylabel(label)
    return fig, ax


def _legend(ax):
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1), ncol=4)


def render(r, ev):
    storage = ev["sq"][
        [
            "region",
            "quarter",
            "avail_battery",
            "cleared_battery",
            "setter_share_battery",
            "setter_share_battery_energy_offer",
        ]
    ].rename(
        columns={"setter_share_battery": "all_records", "setter_share_battery_energy_offer": "energy_only"}
    )
    r.derive(storage, "ch06_storage")
    q = storage.set_index(["region", "quarter"])
    start, end = QUARTERS[0], QUARTERS[-1]
    n0, n1 = q.loc[("NSW", start)], q.loc[("NSW", end)]
    q0, q1 = q.loc[("QLD", start)], q.loc[("QLD", end)]
    sc = ev["setter_confusion"]
    cols = [
        "region",
        "block",
        "assumed_tech",
        "observed_tech",
        "weight_intervals",
        "local_share",
        "share_of_assumed",
    ]
    mix = sc[cols].copy()
    mix["local_weight"] = mix.weight_intervals * mix.local_share
    mix["nonlocal_weight"] = mix.weight_intervals - mix.local_weight
    r.derive(mix, "ch06_mix")
    match = mix.assumed_tech.eq(mix.observed_tech)
    loc = (
        mix.assign(
            local_matches=mix.local_weight.where(match, 0.0),
            nonlocal_matches=mix.nonlocal_weight.where(match, 0.0),
        )
        .groupby(["region", "block"])[
            ["local_weight", "nonlocal_weight", "local_matches", "nonlocal_matches"]
        ]
        .sum()
    )
    loc["local_fraction"] = loc.local_weight / (loc.local_weight + loc.nonlocal_weight)
    loc["local_agreement"] = loc.local_matches / loc.local_weight
    loc["nonlocal_agreement"] = loc.nonlocal_matches / loc.nonlocal_weight
    r.derive(loc.reset_index(), "ch06_location")
    gas = mix.loc[mix.assumed_tech.eq("gas") & mix.block.eq("evening")].set_index(["region", "observed_tech"])
    ng = gas.loc["NSW"]
    ngw = ng.weight_intervals.sum()
    agree = ev["agree"].set_index(["region", "block"])
    mid = agree.xs("midday", level="block")
    eve = agree.xs("evening", level="block")
    mainland = agree.drop("TAS", level="region")
    rs = (
        ev["remote_setter_residue"]
        .loc[lambda v: v.direction.isin(["VICNSW", "QLDNSW"])]
        .sort_values(["year", "direction"])
    )
    r.derive(rs, "ch06_remote")
    a, b = (rs.loc[rs.year.eq(2025) & rs.direction.eq(d)].iloc[0] for d in ("VICNSW", "QLDNSW"))
    r.section("ch06-setters", "Who actually set the price?")
    r.bullets(
        [
            f"Between {start} and {end}, battery weight in the NSW energy price rose from {pct(n0.all_records)} to {pct(n1.all_records)} including FCAS-linked setting. On energy offers alone it rose from {pct(n0.energy_only)} to {pct(n1.energy_only)}.",
            f'Adding a minimum-load coal tier moved Queensland midday technology agreement from {pct(mid.loc["QLD","agreement_before"])} to {pct(mid.loc["QLD","agreement_after"])}. Queensland evening agreement was only {pct(eve.loc["QLD","agreement_after"])} afterwards.',
            f"In {a.year}, {pct(a.remote_residue_share)} of Victoria-to-NSW residue accrued with no NSW unit contributing setter weight to the NSW price.",
        ],
        "ch06_storage",
        "agreement",
        "ch06_remote",
    )
    r.p(
        "Most of the energy in a region can come from coal while the price of its next increment is set by hydro elsewhere. A historical dispatch mix therefore cannot identify the marginal offer. The local cost stack asks which assumed tier covers the last megawatt if the region supplies itself; the dispatch engine reports what contributes to a regional energy price given the actual offers, interregional transfers and other requirements. Comparing their technologies tests a specific simplification, not whether the engine dispatched the wrong plant.",
        "spec",
        "ch06_nemde",
        "confusion",
    )
    r.callout(
        "MECHANISM",
        "Count contributions, not names or megawatt-hours",
        "For each priced region and interval the study takes the absolute reported increase attached to each setter record and divides by the total absolute increase. It then allocates that weight to the recorded unit’s technology. Several records can share an interval, so half the weight is not the same as being the sole setter half the time. A match means the same technology, not the same unit, bid or price.",
        "ch06_nemde",
        "confusion",
        "spec",
    )
    r.subsection(
        "ch06-storage", "A battery can affect an energy price without selling the marginal energy offer"
    )
    fig, ax = _axes("Battery share of setter weight (%)")
    x = np.arange(len(QUARTERS))
    for region, color in [("NSW", "#405e80"), ("QLD", "#aa7433")]:
        z = q.loc[region].reindex(QUARTERS)
        for col, ls, label in [("all_records", "-", "all records"), ("energy_only", "--", "energy offers")]:
            ax.plot(x, 100 * z[col], linestyle=ls, label=f"{region}, {label}", color=color)
    ax.set_xticks(x[::2], QUARTERS[::2], rotation=30)
    ax.set_xlabel("Delivery quarter")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "The rise in battery setting survives the energy-offer restriction",
        f"Quarterly hour-weighted means of block shares, {WINDOW}. Both series concern energy prices. The denominator changes for the energy-only series.",
        "ch06_storage",
        "ch06_nemde",
    )
    r.p(
        "The all-record measure includes contributions to the energy price through co-optimisation with frequency control ancillary services (FCAS). Reserving capacity for a service can change the incremental cost of supplying energy. The restricted series counts battery weight from energy offers relative to all energy-offer weight within the block. Subtracting the two curves therefore does not give the percentage of total weight contributed by battery FCAS offers.",
        "ch06_storage",
        "ch06_nemde",
        "stack",
    )
    r.table(
        "The endpoint comparison extends beyond NSW and Queensland",
        f"Battery share of regional energy-price setter weight, {start} and {end}. Tasmania can be priced by mainland units. These are not local battery generation shares.",
        ["Priced region", f"{start} all", f"{start} energy only", f"{end} all", f"{end} energy only"],
        [
            [reg, pct(l.all_records), pct(l.energy_only), pct(u.all_records), pct(u.energy_only)]
            for reg in REGIONS
            for l, u in [(q.loc[(reg, start)], q.loc[(reg, end)])]
        ],
        "ch06_storage",
    )
    r.p(
        f"Queensland moved from {pct(q0.all_records)} to {pct(q1.all_records)} on the inclusive measure and from {pct(q0.energy_only)} to {pct(q1.energy_only)} on energy offers. In NSW the endpoints also coincided with a change in mean battery discharge availability from {n0.avail_battery:,.0f} to {n1.avail_battery:,.0f} MW. These quantities need not move proportionately: the former is marginal weight at a priced node, the latter is physical availability within the region. The association cannot identify the price effect of the additional capacity.",
        "ch06_storage",
    )
    r.subsection("ch06-agreement", "Where the assumed local order agrees, and where it misses")
    fig, ax = _axes("Matched setter weight (%)")
    x = np.arange(len(REGIONS))
    for off, g, col, label in [
        (-0.25, mid.agreement_before, "#a6b6bd", "Midday, before"),
        (0, mid.agreement_after, "#268a87", "Midday, after"),
        (0.25, eve.agreement_after, "#7d70a3", "Evening, after"),
    ]:
        ax.bar(x + off, 100 * g.reindex(REGIONS), 0.24, label=label, color=col)
    ax.set_xticks(x, REGIONS)
    ax.set_xlabel("Priced region")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "The minimum-load assumption improves the midday classification, not the evening one",
        f"Exact assumed and observed fuel match as a percentage of weighted observations, {WINDOW}. Before and after refer to adding the coal minimum-load tier.",
        "agreement",
        "confusion",
    )
    r.p(
        f'Offering {pct(COAL_MIN_LOAD,0)} of available coal below renewables makes a different technology marginal when demand is low but coal remains running. The midday gain was {100*mid.loc["QLD","change"]:.1f} percentage points in Queensland and {100*mid.loc["VIC","change"]:.1f} points in Victoria. The largest absolute evening change on the mainland was {100*eve.drop("TAS").change.abs().max():.1f} points. Tasmania is a useful contrast: a hydro-heavy system can match technology frequently without matching the marginal water value.',
        "agreement",
        "spec",
    )
    fig, ax = _axes("Share within assumed-gas evenings (%)")
    x = np.arange(4)
    for off, t in [(-0.25, "gas"), (0, "hydro"), (0.25, "battery")]:
        ax.bar(
            x + off,
            100 * gas.xs(t, level="observed_tech").share_of_assumed.reindex(REGIONS[:4]),
            0.24,
            label=t.capitalize(),
            color=TECH_COLOURS[t],
        )
    ax.set_xticks(x, REGIONS[:4])
    ax.set_xlabel("Priced region")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "On evenings assigned to gas, hydro carries more observed weight than gas in every mainland region",
        f"Hourly assumed tier matched to individual five-minute price records within evening blocks, {WINDOW}. Selected technologies, not intended to sum to 100%.",
        "ch06_mix",
    )
    r.p(
        f'In NSW gas-classified evening hours, hydro accounted for {ng.loc["hydro","weight_intervals"]:,.1f} of {ngw:,.1f} interval-equivalents, or {pct(ng.loc["hydro","share_of_assumed"])}. Gas itself contributed {pct(ng.loc["gas","share_of_assumed"])} and batteries {pct(ng.loc["battery","share_of_assumed"])}. Stored water and stored electricity can reflect the value of waiting to generate. The stack links evening water value to gas and incorporates batteries through net demand rather than an offer tier, so it cannot represent those choices directly.',
        "ch06_mix",
        "spec",
    )
    r.subsection("ch06-location", "The location of a setter is not the location of a binding border")
    r.table(
        "A local technology match and a local setter are separate tests",
        f"Evening setter weight, {WINDOW}. The second and third percentages are technology-match rates within each location category. Non-local includes interconnector, generic and unregistered records where no local unit is identified.",
        ["Priced region", "Local weight", "Match given local", "Match given no local unit"],
        [
            [reg, pct(v.local_fraction), pct(v.local_agreement), pct(v.nonlocal_agreement)]
            for reg, v in loc.xs("evening", level="block").reindex(REGIONS).iterrows()
        ],
        "ch06_location",
        "confusion",
    )
    n = loc.loc[("NSW", "evening")]
    r.p(
        f"Only {pct(n.local_fraction)} of NSW evening weight was attached to a registered NSW unit. Within that local subset, {pct(n.local_agreement)} matched the assumed technology, against {pct(n.nonlocal_agreement)} elsewhere. Local plants can offer well away from the modelled fuel cost; a remote hydro plant can happen to match the technology predicted by a local ladder. The location flag alone therefore neither validates nor invalidates the ladder.",
        "ch06_location",
    )
    fig, ax = _axes("Share of intervals or directional cash (%)")
    years = sorted(rs.year.unique())
    x = np.arange(len(years))
    for d, col in [("VICNSW", "#457a9b"), ("QLDNSW", "#c38b46")]:
        v = rs.loc[rs.direction.eq(d)].set_index("year").reindex(years)
        ax.plot(x, 100 * v.remote_residue_share, marker="o", label=f"{d} cash", color=col)
    ax.plot(x, 100 * v.remote_interval_share, linestyle="--", color="#676b72", label="NSW intervals")
    ax.set_xticks(x, list(map(str, years)))
    ax.set_xlabel("Calendar year (first and last partial)")
    _legend(ax)
    fig.tight_layout()
    r.figure(
        fig,
        "NSW import pools still earned when the NSW setter weight was entirely non-local",
        f"Annual shares, {WINDOW}. The dashed line counts intervals with zero local NSW weight, the solid lines sum each directional pool’s recorded cash in those intervals.",
        "ch06_remote",
        "remote",
    )
    r.p(
        f"An identified remote unit indicates a price connection to at least one neighbour, not necessarily the same connection that earned the residue. In {a.year}, {pct(a.remote_interval_share)} of NSW intervals had no local setter weight. Victoria-to-NSW earned {aud(a.remote_residue_aud/1e6,1)} million of {aud(a.residue_aud/1e6,1)} million in those intervals; Queensland-to-NSW earned {pct(b.remote_residue_share)} of its cash there. The zero-local screen is a registration test, not proof that every contributing record names a generator in another region.",
        "ch06_remote",
        "ch06_nemde",
    )
    r.subsection("ch06-valuation", "What setter evidence contributes to valuation")
    r.callout(
        "TAKEAWAY",
        "Use the setter to qualify the analogue, not to price the trade",
        "A battery or hydro setter flags a margin where stored-energy value can matter; it does not specify the level of either regional price. A swap needs their signed difference, a cap-cap spread their difference above strike, and a settlement residue auction unit also needs transfer in the paying intervals. Do not throw away a positive-cash interval solely because the destination setter was remote.",
        "ch06_mix",
        "ch06_remote",
        "bands",
        "sra",
    )
    r.p(
        f"Mainland agreement ranged from {pct(mainland.agreement_after.min())} to {pct(mainland.agreement_after.max())} across region and block, weighted by reported contributions rather than by cash. This measures classification, not the error in a price estimate. Neither the simplified offer ladder nor NEMDE’s setter records reveal a battery’s state of charge, a hydro owner’s water valuation, or the counterfactual price absent its offer.",
        "agreement",
        "confusion",
        "spec",
    )
    r.finding(
        f"Battery weight in NSW energy prices rose from {pct(n0.all_records)} to {pct(n1.all_records)} between {start} and {end} including FCAS-linked setting. Restricted to energy offers, the increase was from {pct(n0.energy_only)} to {pct(n1.energy_only)} in NSW and {pct(q0.energy_only)} to {pct(q1.energy_only)} in Queensland.",
        "ch06_storage",
    )
