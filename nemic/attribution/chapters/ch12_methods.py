"""Reference notes on what is measured, estimated and unavailable."""

from html import escape
from nemic.attribution.common import BLOCKS, CAP_STRIKE, COAL_COST, COAL_MIN_LOAD, GAS_HEAT_RATE, HEDGE_CASES
from nemic.attribution.portfolios import MASS_MARKET_FRACTION
from nemic.attribution.report import REBUILD, pct

SOURCES = [
    (
        "inventory",
        "Data inventory, source registers, archive hashes and restore instructions",
        "../../execution/congestion_attribution_v1/DATA_INVENTORY.md",
    )
]


def render(r, ev):
    r.section("ch12-methods", "What was measured, what was assumed and how to reproduce it")
    db, pb = ev["db"], ev["pb"]
    bands = ev["residue_bands_quarterly"].query("band == 'all'")
    r.p(
        f"The core sample covers {db.day.min():%d %B %Y} to {db.day.max():%d %B %Y}. The settlement identity checks span {len(bands)} direction-quarters. Their largest absolute band-sum error is A${bands.band_sum_minus_ledger_aud.abs().max():.2g}; the largest error in the price decomposition is A${bands.spread_identity_max_abs_error.max():.2g}/MWh at the source precision. An accounting identity is necessary before interpreting a sensitivity. It does not test whether coal set the price, a historical frequency will recur or a hedge can be executed.",
        "bands",
        "spec",
    )
    r.table(
        "Keep the unit of observation with the claim",
        "Market calculations use fixed UTC+10 and the beginning of each five-minute interval for calendar assignment. An interval ending at midnight belongs to the preceding trading day in these calculations.",
        ["Layer", "What enters", "What does not follow"],
        [
            [
                "Settlement interval",
                "Regional spot, signed border flow, positive directional pool; merchant Basslink is separately notional.",
                "A price difference need not imply a binding equation or an auction payment.",
            ],
            [
                "Hourly supply",
                "Available and cleared MW in the non-intervention pricing run, dated unit registry and participant.",
                "Availability is not an energy offer, a private hedge or a secure transfer limit.",
            ],
            [
                "Day and clock block",
                f'Midday {min(h for h,b in BLOCKS.items() if b=="midday"):02d}:00–15:00; evening 16:00–21:00; remaining hours grouped together.',
                "The modal technology can hide an expensive five-minute interval in an otherwise ordinary block.",
            ],
            [
                "Quarter",
                "Dated unit proportions for traded directions; price legs weighted by delivery hours.",
                "A tranche is not a new physical outcome for the same delivery quarter.",
            ],
            [
                "Beyond the window",
                "Separate October and November commissioning observations.",
                "A historical southern unit cannot be carried unchanged into a new settlement regime.",
            ],
        ],
        "spec",
        "sra",
        "pec",
    )
    r.table(
        "Inputs to the stylised supply and portfolio comparisons",
        "These are declared sensitivities. They do not reveal contract books or actual dispatch offers.",
        ["Assumption", "Calculation", "Where it matters"],
        [
            [
                "Black and brown coal",
                ", ".join(f"{k} A${v:.0f}/MWh" for k, v in COAL_COST.items())
                + f"; {pct(COAL_MIN_LOAD,0)} of available coal placed A$1 below renewables.",
                "A cost ranking across coal regions is partly built into the comparison.",
            ],
            [
                "Gas and hydro",
                f"Hub price × {GAS_HEAT_RATE:.0f} GJ/MWh; evening hydro 0.9 × regional gas cost, otherwise coal reference plus A$10/MWh.",
                "Hub basis is observed; heat rate, transport and the water value at a particular station are not.",
            ],
            [
                "Wind, solar and batteries",
                "Wind and solar at minus the quarter-end certificate spot. Battery net discharge reduces residual demand; there is no battery offer tier.",
                "A negative renewable offer is economic in this illustration. Storage can still set the observed market price.",
            ],
            [
                "Coverage",
                "; ".join(f"{k}: {s:.0%} coal, {c:.0%} peakers" for k, (s, c) in HEDGE_CASES.items())
                + f". Retail load proxy: customer share × regional demand × {MASS_MARKET_FRACTION:.2f}.",
                "Only the covered part of gas and hydro is placed below the cap tier at assumed cost. This is a scenario, not revealed willingness to bid.",
            ],
            [
                "Price bands",
                f"Either price strictly above A${CAP_STRIKE:.0f}/MWh defines a cap-band interval. At the strike the excess is zero; no lower price floor.",
                "Cash during such an interval is not the upper-leg payoff on a flat swap.",
            ],
        ],
        "stack",
        "positions",
        "costs",
        "spec",
    )
    dr = ev["demand_reconstruction"]
    d = dr.groupby("region").agg(
        months=("month", "nunique"),
        bias=("bias_mw", "mean"),
        mae=("mae_mw", "mean"),
        relative=("mae_pct", "mean"),
    )
    r.table(
        "How closely reconstructed demand matched the comparison panel",
        "Equal-weighted averages of available region-month checks, not a full-window test or an evaluation of price.",
        ["Region", "Months", "Mean bias (MW)", "Mean absolute error (MW)", "Mean monthly error (%)"],
        [[k, int(v.months), f"{v.bias:.1f}", f"{v.mae:.1f}", f"{v.relative:.2f}"] for k, v in d.iterrows()],
        "demand",
    )
    a = ev["archives"]
    g = a[a.stage == "dispatch"].drop_duplicates("month")
    bad = g[g.hours_missing_in_month > 0]
    missing = int(bad.hours_missing_in_month.sum())
    r.p(
        f'The dispatch records flag {missing} missing hours in {", ".join(bad.month)}, left unfilled. The directional ledger has {db.day.nunique():,} dates; the paired state panel has {pb.day.nunique():,}. For that reason comparisons requiring both regions’ stacks use their own matched denominator, not the larger settlement panel. Good demand reconstruction does not imply that a stylised fuel stack can reproduce NEMDE’s marginal offer.',
        "archives",
        "demand",
    )
    r.subsection("ch12-use", "Evidence that would change the interpretation")
    r.bullets(
        [
            "For price setting and flow: join dated energy offers, storage levels and binding-equation coefficients to distinguish an expensive offer from missing deliverable MW. Aggregate by interval before attributing a pool.",
            "For portfolios: obtain actual retail load and dated contract disclosures. Check whether the ranking survives conditioning on demand and year before drawing any behavioural conclusion.",
            "For quarter values: use longer matched history and dated auction-time information for state frequency, not the final observed demand, weather and availability. Keep commissioning regimes separate.",
            "For a trade: match an auction tranche and delivery hours to dated, executable base and cap quotes. Include contract multipliers, credit, fees and variation margin. Gross spot settlement alone does not identify a premium.",
        ],
        "extend",
        "bidplan",
    )
    r.subsection("ch12-rebuild", "Reproduction from cached inputs")
    r.p(
        "Restore both release archives at the repository root using the data inventory. With the cached panels and evidence in place, only the last two commands below are needed to publish the report again. The earlier commands are for reconstruction; they are not part of a presentation-only change. The source register records the original archive locations, retrieval times and SHA-256 values, including the gas, coal and certificate sources. The report manifest covers the report, source modules, input panels and downloadable evidence.",
        "inventory",
        "archives",
        "ctxsrc",
    )
    r.doc.html.append("<pre><code>" + escape(REBUILD) + "</code></pre>")
    r.doc.md.append("```text\n" + REBUILD + "\n```")
