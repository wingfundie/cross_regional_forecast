"""Stage 5. Publish an offline report from saved Stage 3 analytics only."""

from datetime import datetime, timezone
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from bs4 import BeautifulSoup
import pandas as pd

from . import config as cfg
from . import report_html as ui
from .analytics_config import LOW_MEAN_MAX, SPOTLIGHT_DATES, SUB_85_MAX, TIME
from .report_html import REGIONS, REGIMES, date, fuel, number
from .storage import Budget, StorageBudgetExceeded, atomic_sink, directory_size

CAP = 3_000_000_000
EXTREMES = ("Low", "High")


def table(headings, rows):
    def line(row):
        return "| " + " | ".join(map(str, row)) + " |"

    return "\n".join([line(headings), line(["---"] * len(headings)), *map(line, rows)])


def pct(x):
    return number(x, ".1%")


def date_count(n):
    return f"{n} date" if n == 1 else f"{n} dates"


def overview(doc, prices, cross, sample):
    sync = int(cross.synchronised.sum())
    split = int(cross.decoupled.sum())
    counts = prices.regime.value_counts()
    effects = sample.dropna(subset=["stack_shift_effect_aud", "quantity_effect_aud"])
    doc.section("opening", "Takeaways", "Opening takeaways")
    doc.add(
        f"- Of {len(prices)} complete regional price nights, {counts.get('Low',0)} averaged below $80/MWh. "
        f"Another {counts.get('High',0)} met the sustained High threshold. [1]\n"
        f"- On {prices.spike_masked_flag.sum()} of {len(prices)} regional nights, the mean reached $80/MWh "
        "while the median remained below it. [1]\n"
        f"- All three regions shared a regime on {sync} of {sync+split} comparable dates. "
        f"At least one region differed on {split}. [1]\n"
        f"- The absolute stack contribution exceeded the quantity contribution in "
        f"{(effects.stack_shift_effect_aud.abs()>effects.quantity_effect_aud.abs()).sum()} of "
        f"{len(effects)} Low or High regional nights with both estimates. [2]\n"
        f"- Forced inflow occurred in at least one interval on {sample.forced_inflow_share.gt(0).sum()} of "
        f"{sample.forced_inflow_share.count()} Low or High regional nights with flow observations. [1]"
    )
    doc.section("market", "Market design", "Physical and market architecture")
    doc.add(
        "Each night takes its evening date in fixed National Electricity Market time (UTC+10). "
        "The 96 five-minute intervals end from 22:05 to 06:00. The preceding hour, 21:05 to 22:00, "
        "provides context only. Prices are in Australian dollars per megawatt-hour. [1]\n\n"
        "The late evening runs from 22:05 to 23:30, the deep trough from 23:35 to 04:30 and "
        "the morning ramp from 04:35 to 06:00. Their 18, 60 and 18 observations give the middle "
        "block most of the weight in the overnight mean. A short price excursion can therefore "
        "lift the mean even when most intervals clear cheaply.\n\n"
        "A Low night averages below $80/MWh. A High night averages above $100/MWh and clears "
        "above $100/MWh in at least 72 intervals. Remaining complete nights are Neutral. "
        "The Spike-masked diagnostic identifies nights with a mean at or above $80/MWh and a "
        "median below $80/MWh. These nights remain in the Neutral count.\n\n"
        "A generator can move the marginal offer by changing its prices or the megawatts in each band. "
        "The study divides each band price by the applicable transmission and distribution loss factors "
        "to put offers on the regional reference node basis. Available capacity caps the volume. "
        "Wind, solar output and imports can change how far dispatch moves along the remaining stack. [2]\n\n"
        "A negative export limit requires inflow. Conversely, when a cheaper region has little export "
        "headroom, local surplus can remain trapped. AEMO reports limits from its dispatch solution. "
        "They do not measure maximum secure physical transfer capability. [1]"
    )
    doc.section("landscape", "Regimes", "The overnight regime landscape")
    rows = []
    for code in cfg.TARGET_REGIONS:
        f = prices[prices.region.eq(code)]
        rows.append(
            [
                REGIONS[code],
                len(f),
                *[f.regime.eq(k).sum() for k in REGIMES],
                f.spike_masked_flag.sum(),
                number(f.rrp_mean.median()),
            ]
        )
    doc.add(
        table(
            [
                "Region",
                "Complete",
                "Low",
                "Neutral",
                "High",
                "Spike-masked",
                "Median of means $/MWh",
            ],
            rows,
        ),
        ui.timeline(prices),
    )
    doc.add(
        f"On {date_count(cross.n_low.eq(3).sum())} all three regions cleared Low. "
        f"They cleared High together on {date_count(cross.n_high.eq(3).sum())}. "
        "Coincidence measures agreement on a regime across dates with three complete price records. "
        "Prices can still diverge within the same regime. [1]"
    )
    blocks = ui.grouped(prices, ui.BLOCKS)
    if not blocks.empty:
        change = blocks.rrp_early_ramp - blocks.rrp_deep_trough
        key = change.abs().idxmax()
        doc.add(
            f"The largest absolute difference between the trough and morning ramp occurred in "
            f"the {key} group. Its mean price moved from {blocks.loc[key, 'rrp_deep_trough']:.2f} "
            f"to {blocks.loc[key, 'rrp_early_ramp']:.2f} $/MWh. The overnight classification "
            "weights both periods by their duration. [1]"
        )
    doc.add(
        table(
            ["Region and regime", "Late $/MWh", "Trough $/MWh", "Ramp $/MWh"],
            ([k, *map(number, v)] for k, v in blocks.iterrows()),
        ),
        ui.profile(prices, cross),
    )


def drivers(doc, sample, validation):
    doc.section("drivers", "Drivers", "Separating offer changes from quantity changes")
    doc.add(
        "The comparison holds the offer stack fixed while changing the average cleared generation "
        "requirement, then holds that requirement fixed while changing offers. The Shapley calculation "
        "averages both orders. Quantity measures matched generation excluding wind and utility solar. "
        "It captures more than changes in consumer demand. [2]\n\n"
        "For each unit and interval, the model limits total offers priced more than $1/MWh below spot "
        "to the unit’s cleared generation. It retains the available bands at higher prices. "
        "The removed volume estimates constrained-off supply. Other dispatch factors can also explain "
        "the gap. The cheap-offer totals and price-setter estimates use the original available volumes. [2]\n\n"
        "The reference uses median quantities and the median price at each quantity across complete "
        "Neutral nights in each region. Where none qualify, it uses all complete nights with a stack. "
        "The calculation bounds model prices between −$100/MWh and $500/MWh to limit the influence "
        "of extreme offer steps. The case study curves retain the original prices. "
        "The two components sum to a modelled price change. Actual spot prices also reflect constraints, "
        "losses and system services outside this regional calculation."
    )
    effects = sample.dropna(subset=["stack_shift_effect_aud", "quantity_effect_aud"])
    if set(EXTREMES).issubset(effects.regime):
        means = effects.groupby("regime", observed=True)[
            ["stack_shift_effect_aud", "quantity_effect_aud", "residual_vs_actual_rrp"]
        ].mean()
        diff = means.loc["High"] - means.loc["Low"]
        doc.add(
            f"Across the {len(effects)} regional nights with both estimates, the average stack contribution "
            f"on High nights differed from Low nights by {diff.stack_shift_effect_aud:+.2f} $/MWh. "
            f"The corresponding quantity difference was {diff.quantity_effect_aud:+.2f} $/MWh. "
            f"The gap between observed and modelled prices also changed by {diff.residual_vs_actual_rrp:+.2f} "
            "$/MWh. The regional mix can differ between groups. [2]"
        )
    rows = []
    for (region, label), g in effects.groupby(["region", "regime"], observed=True):
        rows.append(
            [
                REGIONS[region],
                label,
                len(g),
                *[
                    number(g[c].mean())
                    for c in (
                        "quantity_effect_aud",
                        "stack_shift_effect_aud",
                        "availability_effect_aud",
                        "pure_offer_shift_aud",
                        "residual_vs_actual_rrp",
                    )
                ],
            ]
        )
    doc.add(
        table(
            [
                "Region",
                "Regime",
                "Nights",
                "Quantity",
                "Stack",
                "Availability",
                "Pure offer",
                "Spot less model ($/MWh)",
            ],
            rows,
        ),
        ui.decomposition(effects),
    )
    doc.add(
        "All price contributions are in $/MWh. To isolate availability, the calculation changes unit "
        "capacity first while retaining reference band shares. Returning units use their own offers. "
        "The remaining stack shift includes repricing, volume redistribution and changes in the "
        "estimated constrained-off volume. Availability covers "
        "the entire modelled fleet, so the coal comparison below measures a separate physical change. [2]\n\n"
        "Coal availability is relative to the regional median across complete nights. The remaining columns "
        "measure changes in MW offered below $80/MWh across all fuels against the middle reference night "
        "or pair ranked by cheap volume. Daily entries and rebids identify effective offers. They cannot "
        "recover the sequence of changes from the initial submission."
    )
    cols = [
        "coal_avail_vs_q4_median_mw",
        "daily_mw_lt_80_delta",
        "rebid_mw_lt_80_delta",
        "unclassified_mw_lt_80_delta",
        "mw_offered_lt_80_delta",
    ]
    doc.add(
        table(
            [
                "Regional means (MW)",
                "Coal available",
                "Daily",
                "Rebid",
                "Other",
                "Total offer change",
            ],
            ([k, *map(number, v)] for k, v in ui.grouped(sample, cols).iterrows()),
        )
    )
    v = validation
    doc.add(
        "### Marginal price setters\n\n"
        "Official October and November energy records receive weights proportional to the absolute "
        "dispatch response. The reconstruction favours the band containing a partially dispatched unit’s "
        "output, then proximity to the spot price. December uses reconstructed estimates after the "
        "official cutoff at 04:00 on 1 December. Earlier gaps also use estimates where possible. [3]\n\n"
        f"Across all available regions, {v['matched_intervals']:,} interval pairs covered {v['nights']} "
        f"of {v['expected_xml_nights']} possible evenings. Dominant fuel agreement was {pct(v['fuel_match_rate'])} "
        f"across {v['identified_fuel_pairs']:,} identified pairs. The mean absolute band price difference "
        f"was {number(v['band_price_mae'])} $/MWh across {v['band_pairs']:,} pairs. "
        "Agreement on the fuel alone cannot establish which unit set the price.",
        ui.mix(sample),
    )
    rows = []
    for region in cfg.TARGET_REGIONS:
        r = v["by_region"].get(region, {})
        rows.append(
            [
                REGIONS[region],
                r.get("matched_intervals", 0),
                r.get("identified_fuel_pairs", 0),
                pct(r.get("fuel_match_rate")),
                number(r.get("band_price_mae")),
                number(r.get("band_price_correlation"), ".2f"),
            ]
        )
    doc.add(
        table(
            [
                "Validation",
                "Matched",
                "Fuel pairs",
                "Agreement",
                "Band error $/MWh",
                "Correlation",
            ],
            rows,
        )
    )


def network(doc, sample):
    doc.section("network", "Network", "Congestion, forced inflow and trapped surplus")
    doc.add(
        "Directional headroom equals the signed dispatch limit less scheduled flow in that direction. "
        "Both forced inflow tests require imports above 1 MW. A negative outward limit qualifies "
        "when the local price is below $80/MWh or at most $5/MWh above the neighbouring price. "
        "The ledger also tracks all intervals with a negative outward limit. The second test requires "
        "a local discount greater than $5/MWh and either a binding equation restricting exports "
        "or a nonzero link marginal value. [1]\n\n"
        "Trapped surplus requires the same discount and at most 5 MW of export headroom, with either "
        "a matching binding equation or a nonzero link marginal value. Equation matching uses the effective "
        "version, inequality direction and signed coefficient. A price difference alone establishes neither "
        "condition. Each share counts intervals with any qualifying link, so the shares can overlap.",
        ui.network(sample),
    )
    doc.add(
        "### South Australia and Tasmania\n\n"
        "Heywood and Murraylink carry the combined South Australian flow into Victoria. Basslink connects "
        "Tasmania to Victoria and EnergyConnect links South Australia with New South Wales. Positive values "
        "point towards the stated destination. Each comparison uses the destination’s own regime, so "
        "the dates can differ across borders. [1]"
    )
    rows = []
    for name, dest, col in [
        ("QNI", "QLD1", "qni"),
        ("Directlink", "QLD1", "directlink"),
        ("VNI", "NSW1", "vni"),
        ("Heywood", "VIC1", "heywood"),
        ("Murraylink", "VIC1", "murraylink"),
        ("Basslink", "VIC1", "basslink"),
        ("EnergyConnect", "NSW1", "energyconnect"),
    ]:
        g = sample[sample.region.eq(dest)]
        rows.append(
            [
                name,
                REGIONS[dest],
                *[number(g.loc[g.regime.eq(k), col + "_mw"].mean()) for k in EXTREMES],
            ]
        )
    doc.add(table(["Link", "Positive towards", "Low MW", "High MW"], rows))
    doc.add(
        table(
            [
                "Regime",
                "Forced inflow",
                "Trapped surplus",
                "South Australia $/MWh",
                "Tasmania $/MWh",
            ],
            (
                [k, pct(a), pct(b), number(c), number(d)]
                for k, (a, b, c, d) in ui.grouped(
                    sample,
                    [
                        "forced_inflow_share",
                        "trapped_surplus_share",
                        "sa1_rrp_mean",
                        "tas1_rrp_mean",
                    ],
                ).iterrows()
            ),
        )
    )


def separation(doc, stats, summary):
    doc.section(
        "separation",
        "Separation",
        "What distinguished Low and High nights across the quarter",
    )
    doc.add(
        "Cliff’s delta compares a draw from a Low or High night with a draw from a Neutral night. "
        "It subtracts the probability of a smaller value from the probability of a larger one. "
        "Positive values indicate higher readings in the selected regime. Pooling gives each eligible "
        "region-night equal weight. Before pooling, the study subtracts each region’s complete-night "
        "median from demand, wind, available coal capacity, net imports and temperature. The stack "
        "and pure offer effects already use regional references. [4]"
    )
    names = dict(
        demand_vs_q4_median_mw="Demand vs regional median (MW)",
        wind_vs_q4_median_mw="Wind vs regional median (MW)",
        coal_avail_vs_q4_median_mw="Coal available vs regional median (MW)",
        net_import_vs_q4_median_mw="Net imports vs regional median (MW)",
        stack_shift_effect_aud="Stack ($/MWh)",
        pure_offer_shift_aud="Pure offer ($/MWh)",
        temp_vs_q4_median_c="Temperature vs regional median (°C)",
    )
    pooled = stats[
        stats.region.eq("pooled")
        & stats.driver.isin(names)
        & stats.regime.isin(EXTREMES)
    ]
    doc.add(
        table(
            [
                "Measure",
                "Regime",
                "Nights",
                "Neutral nights",
                "Median",
                "Cliff’s delta",
            ],
            (
                [
                    names[r.driver],
                    r.regime,
                    r.n,
                    r.n_neutral,
                    number(r.median),
                    number(r.cliffs_delta, ".2f"),
                ]
                for r in pooled.itertuples()
            ),
        )
    )
    cond = summary["pooled"]["conditions"]
    for label in EXTREMES:
        comparable = pooled[pooled.regime.eq(label)].dropna(subset=["cliffs_delta"])
        if not comparable.empty:
            top = comparable.loc[comparable.cliffs_delta.abs().idxmax()]
            doc.add(
                f"Among these measures, {names[top.driver]} had the largest absolute rank difference "
                f"between {label} and Neutral nights. Cliff’s delta was {top.cliffs_delta:+.2f} "
                f"across {top.n} {label} and {top.n_neutral} Neutral observations. [4]"
            )
    doc.add(
        "A condition can be common on Low nights even if most nights meeting it clear Neutral. "
        "Necessity measures the share of regime nights with the condition. Sufficiency reverses "
        "the denominator. Lift divides sufficiency by the regime frequency among nights with that "
        "measure available. Each region supplies its own wind and demand quartiles and median "
        "coal availability before the study combines the counts. "
        "Small counts can produce large ratios. These frequencies cannot establish causality. [4]",
        ui.pair(*(ui.lift(cond, k) for k in EXTREMES)),
    )
    doc.add(
        table(
            [
                "Condition",
                "Regime",
                "Both",
                "Condition nights",
                "Regime nights",
                "Base",
                "Necessity",
                "Sufficiency",
                "Lift",
            ],
            (
                [
                    ui.CONDITIONS[r["condition"]],
                    r["regime"],
                    r["n_both"],
                    r["n_condition"],
                    r["n_regime"],
                    pct(r["base_rate"]),
                    pct(r["necessity"]),
                    pct(r["sufficiency"]),
                    number(r["lift"], ".2f"),
                ]
                for r in cond
            ),
        )
    )
    doc.add(
        "### Descriptive classification\n\n"
        "Separate logistic regressions compare each regime with all other outcomes. The area under "
        "the receiver operating characteristic curve measures ranking across stratified validation folds. "
        "The pooled regressions use the seven measures above and keep each evening together "
        "in one fold. Realised dispatch and reference curves from the same "
        "quarter enter the analysis. These scores describe within-quarter separation only and provide "
        "no evidence of forecasting performance. [4]"
    )
    doc.add(
        table(
            ["Scope", "Regime", "Nights", "Positive", "Folds", "Area under curve"],
            (
                [
                    name,
                    k,
                    r["n"],
                    r["positive"],
                    r.get("folds", "n/a"),
                    number(r["roc_auc"], ".3f"),
                ]
                for region, name in REGIONS.items()
                for k, r in summary[region]["classifiers"].items()
            ),
        )
    )


def case_data(analytics, folder, name, export):
    t = pd.read_parquet(analytics / folder / "timeline.parquet").sort_values(TIME)
    curve = pd.read_parquet(analytics / folder / "offer_curve.parquet")
    for kind, title in [
        ("timeline", "Five-minute observations"),
        ("offer_curve", "Offer curves"),
    ]:
        export(folder + "/" + kind + ".csv", name + " · " + title)
    return t, curve


def cases(doc, ledger, summary, analytics, export):
    doc.section("cases", "Case studies", "Five-minute case studies")
    doc.add(
        "Selection favours complete records, distinct leading mechanisms and more extreme prices. "
        "The dispatch paths include the prior hour. The offer curves average capped megawatts at "
        "each price over the overnight block. Dotted lines mark actual and reference quantities. "
        "Each case pairs observed prices with a regional approximation to dispatch. [1–3]"
    )
    for n, pick in enumerate(summary["deep_dives"], 1):
        region, label = pick["region"], pick["regime"]
        day = pd.Timestamp(pick["night_date"])
        folder = f"deep_dives/{region}_{label}_{day:%Y%m%d}"
        if (
            pick["folder"] != folder
            or region not in cfg.TARGET_REGIONS
            or label not in EXTREMES
        ):
            raise ValueError("Invalid case selection")
        name = f"{REGIONS[region]} · {label} · {date(day)}"
        r = ledger[ledger.region.eq(region) & ledger.night_date.eq(day)].iloc[0]
        t, curve = case_data(analytics, folder, name, export)
        f = t[t.sub_block.ne("carryover_buffer")]
        lo, hi = f.loc[f.RRP.idxmin()], f.loc[f.RRP.idxmax()]
        move = f.RRP.diff()
        if lo.RRP == hi.RRP:
            path = f"The spot price held at {lo.RRP:.2f} $/MWh for all 96 intervals."
        else:
            step = f.loc[move.abs().idxmax()]
            path = (
                f"The spot price opened at {f.RRP.iloc[0]:.2f} and closed at {f.RRP.iloc[-1]:.2f} $/MWh. "
                f"It first reached its minimum of {lo.RRP:.2f} at {lo[TIME]:%H:%M} and its maximum "
                f"of {hi.RRP:.2f} at {hi[TIME]:%H:%M}. The largest five-minute move was "
                f"{move.loc[step.name]:+.2f} $/MWh at {step[TIME]:%H:%M}. Demand then stood at "
                f"{number(step.demand_mw)} MW and net imports at {number(step.net_import_mw)} MW. "
                f"The leading marginal fuel in that interval was {fuel(step.marginal_fuel_primary).lower()}."
            )
        ids = sorted(
            {
                x
                for col in ("forced_inflow_ids", "trapped_surplus_ids")
                for s in f[col].dropna()
                for x in s.split(",")
                if x
            }
        )
        binding = (
            "Matching binding equations included "
            + ", ".join(escape(x) for x in ids[:4])
            + "."
            if ids
            else "Neither flow flag carried a matched binding equation identifier."
        )
        ref = "Neutral" if r.reference_kind == "Neutral" else "all-regime"
        doc.add(
            f"### {name}\n\n"
            f"{path} Late evening, trough and ramp prices averaged "
            f"{r.rrp_late_evening:.2f}, {r.rrp_deep_trough:.2f} and {r.rrp_early_ramp:.2f} $/MWh. "
            f"The full block averaged {r.rrp_mean:.2f} $/MWh.\n\n"
            f"Relative to {int(r.reference_nights)} {ref} reference nights, the quantity moved from "
            f"{r.q_ref_mw:,.1f} to {r.q_t_mw:,.1f} MW. Its contribution was {r.quantity_effect_aud:+.2f} $/MWh. "
            f"The stack contribution was {r.stack_shift_effect_aud:+.2f} $/MWh, including "
            f"{number(r.pure_offer_shift_aud,'+.2f')} $/MWh from offer changes. "
            f"Unit and bid observations covered {int(r.n_unit_bid_intervals)} intervals. "
            + (
                "At least one curve reached its supply endpoint. "
                if r.endpoint_used
                else ""
            )
            + f"\n\nForced inflow covered {pct(r.forced_inflow_share)} of observed intervals and "
            f"trapped surplus covered {pct(r.trapped_surplus_share)}. {binding} "
            f"The leading marginal fuel was {fuel(r.marginal_fuel_primary).lower()}. "
            f"The station with the largest weight was {escape(str(r.marginal_station_top)) if pd.notna(r.marginal_station_top) else 'unidentified'}. "
            f"Official records accounted for {pct(r.official_share)} of setter weight.",
            ui.case_charts(t, curve, n),
        )
    for missing in summary["missing_deep_dives"]:
        region, label = missing.split()
        doc.add(f"No eligible {label} case was available for {REGIONS[region]}.")


def soft_nights(doc, prices, cross, stats, contrast, summary, analytics, export):
    doc.section(
        "sub-85", "Sub-$85", "Sub-$85/MWh soft overnights and December case studies"
    )
    below = prices[prices.sub_85_flag]
    soft = below[below.is_complete_unit_bid]
    joint = cross[cross[list(cfg.TARGET_REGIONS)].notna().all(axis=1)]
    dates = joint.loc[joint.all_three_sub_85, "night_date"]
    shared = ", ".join(f"{v.day} {v:%B}" for v in dates)
    doc.add(
        f"- Across {len(prices)} complete regional blocks, {len(below)} averaged below $85/MWh. "
        f"Of these, {below.near_low_flag.sum()} averaged at least $80/MWh. [1]\n"
        f"- Exactly one region cleared below $85/MWh on {date_count(joint.sub_85_regions.eq(1).sum())} "
        f"and exactly two did so on {date_count(joint.sub_85_regions.eq(2).sum())}. [1]\n"
        f"- All three cleared below $85/MWh on {date_count(len(dates))}"
        + (f" ({shared} 2026)." if shared else ".")
        + " [1]"
    )
    doc.add(
        "### How the wider threshold changes the count\n\n"
        "A block can spend much of the night below $80/MWh and still average more when the evening "
        "price stays high. Near-low covers means from $80/MWh inclusive to $85/MWh exclusive. "
        "These nights remain Neutral in the original classification. The wider group combines them "
        "with Low nights. It uses the same downward ranking for both, including ties and weak signals. "
        "A leading indicator describes an association. It does not identify a unique cause. [1, 4]"
    )
    rows = []
    groups = []
    for region, short in ui.SHORT.items():
        f = prices[prices.region.eq(region)]
        rows.append(
            [
                REGIONS[region],
                f.regime.eq("Low").sum(),
                f.near_low_flag.sum(),
                f.sub_85_flag.sum(),
                (f.regime.eq("Neutral") & ~f.sub_85_flag).sum(),
                f.regime.eq("High").sum(),
            ]
        )
        g = soft[soft.region.eq(region)]
        for label, part in [
            ("Low", g[~g.near_low_flag]),
            ("Near-low", g[g.near_low_flag]),
            ("Sub-$85", g),
        ]:
            if len(part):
                groups.append((short + " " + label, part))
    doc.add(
        table(
            [
                "Region",
                "Low < $80",
                "Near-low $80–$85",
                "Total < $85",
                "Neutral ≥ $85",
                "High",
            ],
            rows,
        ),
        ui.soft_comparison(prices, soft),
    )
    doc.add(
        "### Demand, supply and the marginal offer\n\n"
        "Wind and imports reduce the amount that other local generation must cover at a given demand. "
        "Exports draw on the same supply. The first three MW measures below compare each night with "
        "its regional median across complete nights. Net imports are signed levels, with exports negative. "
        "The last two columns give the mean shares of intervals with a qualifying restriction. "
        "Each complete region-night carries equal weight. [1, 2]"
    )
    physical = [
        "wind_vs_q4_median_mw",
        "demand_vs_q4_median_mw",
        "coal_avail_vs_q4_median_mw",
        "net_import_mw",
    ]
    doc.add(
        table(
            [
                "Group",
                "Nights",
                "Wind MW",
                "Demand MW",
                "Coal MW",
                "Imports MW",
                "Forced",
                "Trapped",
            ],
            (
                [
                    k,
                    len(g),
                    *[number(g[c].mean(), "+,.0f") for c in physical],
                    pct(g.forced_inflow_share.mean()),
                    pct(g.trapped_surplus_share.mean()),
                ]
                for k, g in groups
            ),
        )
    )
    near = (
        soft[soft.near_low_flag]
        .groupby("region", observed=True)
        .mean(numeric_only=True)
    )
    low = (
        soft[~soft.near_low_flag]
        .groupby("region", observed=True)
        .mean(numeric_only=True)
    )
    if set(cfg.TARGET_REGIONS).issubset(near.index.intersection(low.index)):
        doc.add(
            f"New South Wales imported an average of {near.loc['NSW1','net_import_mw']:,.0f} MW on Near-low nights. "
            f"Queensland exported {-near.loc['QLD1','net_import_mw']:,.0f} MW on its Near-low nights, "
            f"with wind {near.loc['QLD1','wind_vs_q4_median_mw']:+,.0f} MW relative to the median. "
            f"In Victoria the wind departure averaged {low.loc['VIC1','wind_vs_q4_median_mw']:+,.0f} MW "
            f"on Low nights and {near.loc['VIC1','wind_vs_q4_median_mw']:+,.0f} MW on Near-low nights. "
            f"The corresponding demand departures were {low.loc['VIC1','demand_vs_q4_median_mw']:+,.0f} "
            f"and {near.loc['VIC1','demand_vs_q4_median_mw']:+,.0f} MW. [1, 2]"
        )
    doc.add(
        "The Shapley quantity and stack contributions sum to the modelled price change. Availability "
        "and the remaining offer effect split the stack contribution. The final two columns track "
        "changes in effective daily and rebid volumes offered below $80/MWh against the middle "
        "Neutral night or pair by cheap volume. A shift of volume between entry types can leave total cheap supply "
        "little changed. [2]"
    )
    effects = [
        "quantity_effect_aud",
        "stack_shift_effect_aud",
        "availability_effect_aud",
        "pure_offer_shift_aud",
    ]
    doc.add(
        table(
            [
                "Mean $/MWh",
                "Quantity",
                "Stack",
                "Availability",
                "Pure offer",
                "Daily MW",
                "Rebid MW",
            ],
            (
                [
                    k,
                    *[number(g[c].mean(), "+.2f") for c in effects],
                    number(g.daily_mw_lt_80_delta.mean(), "+,.0f"),
                    number(g.rebid_mw_lt_80_delta.mean(), "+,.0f"),
                ]
                for k, g in groups
            ),
        )
    )
    cols = [c for c in soft if c.startswith("marginal_share_")]

    def leading_fuels(g):
        shares = g[cols].mean().sort_values(ascending=False)
        return (
            ", ".join(
                f"{fuel(c.removeprefix('marginal_share_'))} {pct(v)}"
                for c, v in shares[shares.gt(0)].head(3).items()
            )
            or "Unavailable"
        )

    doc.add(
        "Marginal weights combine official records and reconstructed estimates. The three largest "
        "fuel shares can sum to less than 100%. The indicator count assigns each night to a single "
        "group while the evidence retains the other qualifying signals. [2, 3]"
    )
    doc.add(
        table(
            ["Group", "Largest marginal shares", "Official weight"],
            ([k, leading_fuels(g), pct(g.official_share.mean())] for k, g in groups),
        )
    )
    counts = pd.crosstab(soft.primary_driver, soft.region).reindex(
        columns=cfg.TARGET_REGIONS, fill_value=0
    )
    doc.add(
        table(
            ["Leading indicator below $85", *ui.SHORT.values()],
            ([k, *row] for k, row in counts.iterrows()),
        )
    )
    soft_separation(doc, contrast, stats)
    doc.add(
        "### Individual regional nights\n\n"
        "The lists cover every block below $85/MWh in New South Wales and Queensland and every "
        "Near-low block in Victoria. The regional breakdown above covers Victoria’s full sample. "
        "Wind and demand are departures from their regional medians. The stack column records the "
        "full shift, including availability. [1–3]"
    )
    for region in ("NSW1", "QLD1", "VIC1"):
        g = soft[soft.region.eq(region)].sort_values("night_date")
        if region == "VIC1":
            g = g[g.near_low_flag]
        if not g.empty:
            doc.add(
                table(
                    [
                        REGIONS[region],
                        "Group",
                        "Mean $/MWh",
                        "Wind MW",
                        "Demand MW",
                        "Net imports MW",
                        "Stack $/MWh",
                        "Leading indicator",
                    ],
                    (
                        [
                            date(r.night_date),
                            "Near-low" if r.near_low_flag else "Low",
                            number(r.rrp_mean, ".2f"),
                            number(r.wind_vs_q4_median_mw, "+,.0f"),
                            number(r.demand_vs_q4_median_mw, "+,.0f"),
                            number(r.net_import_mw, "+,.0f"),
                            number(r.stack_shift_effect_aud, "+.2f"),
                            r.primary_driver,
                        ]
                        for r in g.itertuples()
                    ),
                )
            )
    december_cases(doc, soft, summary, analytics, export)


def soft_separation(doc, contrast, stats):
    pooled = contrast["pooled"]
    doc.add(
        f"### Comparing the {pooled['n_sub_85']} complete soft nights with other Neutral nights\n\n"
        f"The comparison group contains {pooled['n_neutral']} complete Neutral region-nights at or "
        "above $85/MWh. It excludes High nights. The regional quartiles and coal medians still draw "
        "on all complete nights. The model retains its original Neutral offer reference, including "
        "Near-low nights. Cliff’s delta measures the rank difference against the narrower controls. [4]"
    )
    sample = stats[stats.regime.eq("Sub85")]
    deltas = sample.pivot(index="driver", columns="region", values="cliffs_delta")
    names = dict(
        wind_vs_q4_median_mw="Wind",
        demand_vs_q4_median_mw="Demand",
        coal_avail_vs_q4_median_mw="Available coal",
        net_import_vs_q4_median_mw="Net imports",
        quantity_effect_aud="Quantity",
        stack_shift_effect_aud="Stack",
        pure_offer_shift_aud="Pure offer",
        forced_inflow_share="Forced inflow",
        trapped_surplus_share="Trapped surplus",
    )
    doc.add(
        table(
            ["Cliff’s delta", *ui.SHORT.values(), "Pooled"],
            (
                [label, *[number(deltas.loc[c, k], "+.2f") for k in REGIONS]]
                for c, label in names.items()
            ),
        )
    )
    rules = {r["condition"]: r for r in pooled["conditions"]}
    keys = [
        "wind_top_quartile",
        "demand_bottom_quartile",
        "stack_down_10",
        "forced_inflow_10pct",
        "trapped_surplus_10pct",
        "coal_above_median",
        "coal_below_median",
    ]
    doc.add(
        table(
            [
                "Condition",
                "Both",
                "Condition nights",
                "Necessity",
                "Sufficiency",
                "Lift",
            ],
            (
                [
                    ui.CONDITIONS[r["condition"]],
                    r["n_both"],
                    r["n_condition"],
                    pct(r["necessity"]),
                    pct(r["sufficiency"]),
                    number(r["lift"], ".2f"),
                ]
                for r in (rules[k] for k in keys)
            ),
        )
    )
    wind, demand = rules[keys[0]], rules[keys[1]]
    doc.add(
        f"Wind reached its regional top quartile on {wind['n_both']} of {wind['n_regime']} "
        f"soft nights with observations. Demand fell in its bottom quartile on {demand['n_both']} "
        f"of {demand['n_regime']}. The two conditions can overlap. Lift here uses the frequency "
        "within this comparison sample, so it cannot be read as a forecast for all nights. [4]"
    )


def case_mechanics(r):
    """Interpret only relationships supported by the observed signs."""
    demand, wind = r.demand_vs_q4_median_mw, r.wind_vs_q4_median_mw
    q, stack = r.quantity_effect_aud, r.stack_shift_effect_aud
    if r.region == "QLD1" and wind > 0 and demand > 0:
        if (
            r.coal_avail_vs_q4_median_mw > 0
            and stack < 0
            and r.availability_effect_aud < 0
        ):
            return (
                f"Wind exceeded its median by {wind:,.0f} MW even as demand ran {demand:,.0f} MW above its median. "
                f"Available coal capacity exceeded its median by {r.coal_avail_vs_q4_median_mw:,.0f} MW. "
                f"The fleet availability effect of {r.availability_effect_aud:+.2f} $/MWh outweighed "
                f"the offer effect of {r.pure_offer_shift_aud:+.2f} $/MWh. "
                f"Quantity contributed only {q:+.2f} $/MWh."
            )
        if q < 0 < stack:
            return (
                f"Wind ran {wind:,.0f} MW above its median against just {demand:,.0f} MW of additional demand. "
                f"The model required {r.q_ref_mw-r.q_t_mw:,.0f} MW less local generation excluding wind and solar. "
                f"That lowered the model price by {abs(q):.2f} $/MWh, almost offset by a {stack:.2f} $/MWh "
                "increase from the offer stack."
            )
    if r.region == "NSW1":
        if stack < 0 < q and r.rrp_deep_trough < 80 <= r.rrp_mean:
            return (
                f"The {r.rrp_late_evening:.2f} $/MWh evening kept the mean above $80/MWh despite "
                f"a {r.rrp_deep_trough:.2f} $/MWh trough. The stack moved down {abs(stack):.2f} $/MWh, "
                f"more than the {q:.2f} $/MWh increase from quantity. "
                f"Effective rebids contributed {r.rebid_mw_lt_80_delta:+,.0f} MW to the change in offers below $80/MWh."
            )
        if demand < 0 < wind and r.net_import_mw > 0 and q < 0 < stack:
            return (
                f"Demand was {abs(demand):,.0f} MW below its median and wind was {wind:,.0f} MW above. "
                f"Net imports of {r.net_import_mw:,.0f} MW further reduced the local requirement. "
                f"Quantity lowered the model price by {abs(q):.2f} $/MWh despite a {stack:.2f} $/MWh "
                "upward stack shift."
            )
    if (
        r.region == "VIC1"
        and demand < 0
        and r.pure_offer_shift_aud < 0
        and r.forced_inflow_share > 0
    ):
        return (
            f"Demand ran {abs(demand):,.0f} MW below its median. Quantity contributed {q:+.2f} $/MWh. "
            f"The offer effect was {r.pure_offer_shift_aud:+.2f} $/MWh, but availability added "
            f"{r.availability_effect_aud:.2f} $/MWh, leaving a net stack change of {stack:+.2f} $/MWh. "
            f"Forced inflow on individual links averaged {r.forced_inflow_mw:,.0f} MW across the block "
            f"even as the region exported {abs(r.net_import_mw):,.0f} MW on balance."
        )
    return f"Quantity contributed {q:+.2f} $/MWh and the stack contributed {stack:+.2f} $/MWh."


def shared_intervals(doc, paths):
    prices = pd.DataFrame({region: f.RRP for region, f in paths.items()})
    if len(prices) != cfg.INTERVALS_PER_NIGHT or prices.isna().any().any():
        raise ValueError("Spotlight interval ends do not align")
    together = prices.lt(SUB_85_MAX).all(axis=1)
    low = prices.lt(LOW_MEAN_MAX).all(axis=1)
    qld_step, nsw_step = (prices[k].diff().abs().idxmax() for k in ("QLD1", "NSW1"))
    doc.add(
        f"All three prices were below $85/MWh together in {together.sum()} intervals. "
        f"All three were below $80/MWh in {low.sum()}. "
        + (
            f"Queensland and New South Wales both recorded their largest five-minute changes at {qld_step:%H:%M}. "
            if qld_step == nsw_step
            and prices.QLD1.nunique() > 1
            and prices.NSW1.nunique() > 1
            else ""
        )
        + "[1]"
    )
    vic = paths["VIC1"]
    trapped = vic.trapped_surplus.eq(1)
    if trapped.any() and (~trapped).any():
        gap = prices.NSW1 - prices.VIC1
        stability = (
            vic.incident_equations.fillna("")
            .astype(str)
            .str.split(",")
            .map(lambda ids: "V::N_NIL_V2" in ids)
        )
        doc.add(
            f"New South Wales averaged {gap[trapped].mean():.2f} $/MWh above Victoria in the "
            f"{trapped.sum()} intervals with trapped Victorian surplus. The gap averaged "
            f"{gap[~trapped].mean():.2f} $/MWh in the other {(~trapped).sum()}. "
            + (
                "The Victorian transient stability equation bound in exactly those same intervals. "
                if stability.equals(trapped)
                else ""
            )
            + "The test already requires a discount to a neighbour, so the wider gap cannot measure "
            "the isolated price effect of a constraint. [1]"
        )


def december_cases(doc, soft, summary, analytics, export):
    picks = summary["sub_85_spotlights"]
    if not picks:
        doc.add("Neither December date had a complete three-region case below $85/MWh.")
        return
    doc.add(
        "Each path starts at 21:05. The first hour provides context. Dotted lines on the regional "
        "reference node curves mark the actual and reference quantities. The initial view centres on "
        "those quantities. The downloads retain the full curves and all 108 five-minute observations. "
        "December marginal fuels and stations are estimates. The largest station weight need not "
        "belong to the fuel with the largest combined weight. [1–3]"
    )
    for day in SPOTLIGHT_DATES:
        chosen = [p for p in picks if p["night_date"] == day]
        stamp = pd.Timestamp(day)
        if not chosen:
            doc.add(
                f"No complete three-region comparison was available for {date(stamp)}."
            )
            continue
        rows = (
            soft[soft.night_date.eq(stamp)]
            .set_index("region", drop=False)
            .loc[list(cfg.TARGET_REGIONS)]
        )
        doc.add(
            f"### {date(stamp)} · Five-minute dispatch across three regions\n\n"
            "Prices and unit bids covered 96 of 96 overnight intervals in each region. "
            f"The mean spread between New South Wales and Victoria was "
            f"{rows.loc['NSW1','rrp_mean']-rows.loc['VIC1','rrp_mean']:.2f} $/MWh. "
            f"Victoria’s lowest average occurred in the "
            + dict(zip(ui.BLOCKS, ["late evening", "deep trough", "early ramp"]))[
                rows.loc["VIC1", ui.BLOCKS].astype(float).idxmin()
            ]
            + ". [1, 2]"
        )
        doc.add(
            table(
                [
                    "Region",
                    "Group",
                    "Late $/MWh",
                    "Trough $/MWh",
                    "Ramp $/MWh",
                    "Mean $/MWh",
                    "Below $80",
                ],
                (
                    [
                        REGIONS[r.region],
                        "Near-low" if r.near_low_flag else "Low",
                        *[
                            number(getattr(r, c), ".2f")
                            for c in [*ui.BLOCKS, "rrp_mean"]
                        ],
                        f"{round(r.pct_below_80*96)}/96",
                    ]
                    for r in rows.itertuples()
                ),
            )
        )
        doc.add(
            table(
                [
                    "Region",
                    "Quantity",
                    "Stack",
                    "Availability",
                    "Pure offer",
                    "Daily MW",
                    "Rebid MW",
                    "Net imports MW",
                ],
                (
                    [
                        REGIONS[r.region],
                        *[
                            number(v, "+.2f")
                            for v in [
                                r.quantity_effect_aud,
                                r.stack_shift_effect_aud,
                                r.availability_effect_aud,
                                r.pure_offer_shift_aud,
                            ]
                        ],
                        *[
                            number(v, "+,.0f")
                            for v in [
                                r.daily_mw_lt_80_delta,
                                r.rebid_mw_lt_80_delta,
                                r.net_import_mw,
                            ]
                        ],
                    ]
                    for r in rows.itertuples()
                ),
            )
        )
        equations, paths = [], {}
        for n, p in enumerate(chosen, 1):
            region = p["region"]
            r = rows.loc[region]
            folder = f"sub_85_spotlights/{region}_{stamp:%Y%m%d}"
            if p["folder"] != folder or region not in cfg.TARGET_REGIONS:
                raise ValueError("Invalid spotlight selection")
            name = f"{REGIONS[region]} · {date(stamp)}"
            t, curve = case_data(analytics, folder, name, export)
            f = t[t.sub_block.ne("carryover_buffer")]
            paths[region] = f.set_index(TIME)
            lo, hi = f.loc[f.RRP.idxmin()], f.loc[f.RRP.idxmax()]
            move = f.RRP.diff()
            step = move.abs().idxmax()
            equations.append(
                [
                    REGIONS[region],
                    int(f.forced_inflow.sum()),
                    int(f.trapped_surplus.sum()),
                    ", ".join(
                        f"{escape(key)} ({count})"
                        for key, count in f.incident_equations.dropna()
                        .astype(str)
                        .str.split(",")
                        .explode()
                        .value_counts()
                        .items()
                    )
                    or "None matched",
                ]
            )
            station = (
                escape(str(r.marginal_station_top))
                if pd.notna(r.marginal_station_top)
                else "unidentified"
            )
            share = r.get("marginal_share_" + str(r.marginal_fuel_primary))
            doc.add(
                f"#### {REGIONS[region]} · ${r.rrp_mean:.2f}/MWh\n\n"
                f"{case_mechanics(r)} [1, 2]\n\n"
                f"Spot opened at {f.RRP.iloc[0]:.2f} and closed at {f.RRP.iloc[-1]:.2f} $/MWh. "
                f"It first reached its low of {lo.RRP:.2f} at {lo[TIME]:%H:%M} and its high of "
                f"{hi.RRP:.2f} at {hi[TIME]:%H:%M}. The largest five-minute change was "
                f"{move.loc[step]:+.2f} $/MWh at {f.loc[step,TIME]:%H:%M}. "
                f"{fuel(r.marginal_fuel_primary)} accounted for {pct(share)} of estimated marginal weight. "
                f"The leading station was {station}. [1, 3]",
                ui.case_charts(
                    t,
                    curve,
                    f"{stamp.day}.{n}",
                    spotlight=ui.SHORT[region] + " · " + date(stamp),
                ),
            )
        shared_intervals(doc, paths)
        doc.add(
            "The equation counts cover distinct intervals on links touching each region. "
            "A binding equation can involve several links without forcing inflow on each of them. "
            "The flow tests also use signed limits and regional price differences. [1]"
        )
        doc.add(
            table(
                [
                    "Region",
                    "Forced intervals",
                    "Trapped intervals",
                    "Binding equations (intervals)",
                ],
                equations,
            )
        )


def methods(doc, ledger, summary, ingest, provenance, data_size, links):
    doc.section("methods", "Methods", "Methods, coverage and storage")
    complete = ledger.is_complete_price & ledger.is_complete_unit_bid
    tail = ledger[ledger.night_date.dt.date.eq(cfg.LAST_NIGHT)]
    doc.add(
        f"Of {len(ledger)} regional nights, {summary['complete_price']} have all 96 prices and "
        f"{complete.sum()} also have unit and bid observations in every interval. Regime counts require "
        "complete prices. Driver comparisons, separation and reference selection require both. "
        "Means omit missing measurements. An unavailable estimate appears as n/a.\n\n"
        f"The 19 December 2026 evening extends to 06:00 on 20 December. "
        f"{len(tail)} regional records are present and {summary['partial_tail']} have partial price "
        "or unit and bid coverage. "
        + (
            "The source inventory also flags incomplete coverage between 04:05 and 06:00."
            if ingest.get("tail", {}).get("partial")
            else (
                "No separate ingest summary was available."
                if not ingest
                else "The source inventory flags no gap in the last morning."
            )
        )
    )
    if len(tail):
        doc.add(
            table(
                ["19 December", "Prices", "Unit and bid intervals", "Setter intervals"],
                (
                    [
                        REGIONS[r.region],
                        r.n_intervals,
                        r.n_unit_bid_intervals,
                        number(r.setter_intervals, ".0f"),
                    ]
                    for r in tail.itertuples()
                ),
            )
        )
    endpoints = ledger.get("endpoint_used", pd.Series(dtype=bool)).eq(True).sum()
    unresolved = summary["unidentified_fuel_generation_share"]
    generation_share = f"{100 * unresolved:.3g}%" if unresolved is not None else "n/a"
    doc.add(
        f"Temporal coverage can conceal missing units. Across the three regions there were "
        f"{summary['unmatched_generating_records']:,} unmatched generating records, "
        f"{summary['fallback_tlf_records']:,} substitutions of one for a transmission loss factor "
        f"and {summary['unidentified_fuel_records']:,} records with unresolved fuel. "
        f"Units with unresolved fuel accounted for {generation_share} "
        "of overnight generation, measured from positive cleared MW across observed five-minute "
        "intervals and excluding loads and charging. "
        f"At least one supply curve reached its endpoint in {endpoints} regional comparisons. "
        "Beyond available supply the calculation holds the last price constant. [2]\n\n"
        f"Retained data occupy {data_size/1e6:,.2f} MB. The combined resting footprint including "
        "this report and its evidence is @TOTAL@ MB against the 3,000 MB ceiling. "
        "These decimal figures measure file sizes after processing and exclude temporary downloads."
    )
    doc.section("night-ledger", "Ledger", "Night-by-night ledger")
    doc.add(
        "The ledger retains partial observations. Price and unit counts each have a maximum of 96. "
        "The leading indicator ranks deviations in fundamentals, offer shifts and constrained intervals. "
        "Close or weak scores receive a multi-factor label. Only Near-low nights within Neutral "
        "receive a downward attribution. "
        "The offline edition includes regional and regime filters.",
        ui.ledger(ledger),
    )
    doc.section("evidence", "Evidence", "Sources and evidence")
    hashed = sum(bool(v.get("sha256")) for v in provenance.values())
    doc.add(
        f"The study covers evening dates from {doc.period}. The source register records "
        f"hashes for {hashed} of {len(provenance)} listed sources. "
        "The downloadable evidence includes regional observations, joint classifications, separation "
        "statistics, price-setter validation and the underlying case histories.\n\n"
        "- [1] Australian Energy Market Operator (AEMO), 2026. NEMWEB monthly October and November archives "
        "and December daily feeds for spot prices, regional demand, scheduled flows and constraint equations.\n"
        "- [2] AEMO, 2026. Effective daily energy offers, five-minute offer volumes, unit dispatch and "
        "registration histories, supplemented by the study station roster.\n"
        "- [3] AEMO, October and November 2026. Official energy price-setter archives, paired with "
        "the study’s loss-adjusted offer reconstruction.\n"
        "- [4] Overnight study, 2026. Regional comparisons, pooled condition counts and classification "
        "results using dispatch, offers and available half-hourly weather from local and Open-Meteo records.",
        '<div class="downloads">'
        + "".join(
            f'<a download href="evidence/{path}">{escape(label)}</a>'
            for path, label in links.items()
        )
        + "</div>",
    )
    doc.md.append(
        "[Download the evidence from the offline edition](index.html#evidence)."
    )


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_html(html, links):
    page = BeautifulSoup(html, "html.parser")
    assets = [
        tag.get("src") or tag.get("href")
        for tag in page.select("script[src],link[href],img[src]")
    ]
    if assets:
        raise ValueError(f"Unexpected assets: {assets}")
    ids = [tag["id"] for tag in page.select("[id]")]
    refs = {tag["href"] for tag in page.select("a[href]")}
    if len(ids) != len(set(ids)) or refs != {
        "#" + tag["id"] for tag in page.select("section")
    } | {"evidence/" + path for path in links}:
        raise ValueError("Unresolved report anchors or evidence links")
    return assets


def publish(root, files, data_size, limit, external):
    """Count the manifest itself and resolve the printed size before publishing."""
    manifest_path = root / "report_manifest.json"
    old = read_json(manifest_path)["files"] if manifest_path.exists() else {}
    existing = {
        p.relative_to(root).as_posix(): p
        for p in (root / "evidence").rglob("*")
        if p.is_file()
    }
    stale = existing.keys() - files.keys()
    for key in stale:
        if (
            old.get(key, {}).get("sha256")
            != sha256(existing[key].read_bytes()).hexdigest()
        ):
            raise ValueError(f"Unmanaged evidence file: {key}")
    retained = directory_size(root) - sum(
        p.stat().st_size
        for p in [
            *existing.values(),
            manifest_path,
            root / "REPORT.md",
            root / "index.html",
        ]
        if p.is_file()
    )
    timestamp = datetime.now(timezone.utc).isoformat()
    total = data_size
    for _ in range(10):
        payload = {
            k: (
                v.replace(b"@TOTAL@", f"{total/1e6:,.2f}".encode())
                if k in ("REPORT.md", "index.html")
                else v
            )
            for k, v in files.items()
        }
        meta = dict(
            timestamp_utc=timestamp,
            external_assets=external,
            data_mb=data_size / 1e6,
            report_mb=(total - data_size) / 1e6,
            total_mb=total / 1e6,
            total_bytes=total,
            limit_bytes=limit,
            files={
                k: dict(bytes=len(v), sha256=sha256(v).hexdigest())
                for k, v in payload.items()
            },
        )
        payload["report_manifest.json"] = json.dumps(meta, indent=2).encode()
        size = data_size + retained + sum(map(len, payload.values()))
        if total >= size:
            # A decimal MB value can lose a trailing zero, shortening the JSON
            # by a byte and making a naive fixed point oscillate indefinitely.
            payload["report_manifest.json"] += b"\n" * (total - size)
            break
        total = size
    else:
        raise RuntimeError("Report size did not converge")
    if total > limit:
        raise StorageBudgetExceeded(f"Combined report and data need {total:,} bytes")
    budget = Budget(root, limit - data_size)
    if sum(map(len, payload.values())) > budget.remaining:
        raise StorageBudgetExceeded("Insufficient space to stage a replacement report")
    for name, content in payload.items():
        with atomic_sink(root / name, budget) as sink:
            sink.write(content)
    for key in stale:
        existing[key].unlink()
    if directory_size(root) + data_size != total:
        raise RuntimeError("Report footprint changed during publication")
    return meta


def build_report(data_root=cfg.DATA, report_root=cfg.REPORTS, *, limit=cfg.MAX_BYTES):
    data, root = Path(data_root).resolve(), Path(report_root).resolve()
    if root == data or root in data.parents:
        raise ValueError("The report directory cannot contain the data directory")
    limit = min(limit, CAP - 1)
    data_size = directory_size(data)
    if data in root.parents:
        data_size -= directory_size(root)
    if data_size >= limit:
        raise StorageBudgetExceeded("No space left for the report")
    analytics = data / "analytics"
    ledger = pd.read_parquet(analytics / "night_ledger.parquet")
    cross = pd.read_parquet(analytics / "cross_region_regimes.parquet")
    stats = pd.read_parquet(analytics / "regime_separation.parquet")
    summary = read_json(analytics / "analysis_summary.json")
    validation = read_json(analytics / "price_setter_validation.json")
    sep = read_json(analytics / "separation_summary.json")
    provenance = (
        read_json(data / cfg.MANIFEST.name)
        if (data / cfg.MANIFEST.name).exists()
        else {}
    )
    ingest = (
        read_json(data / "ingest_summary.json")
        if (data / "ingest_summary.json").exists()
        else {}
    )
    files, links = {}, {}

    def export(path, label, content=None):
        links[path] = label
        files["evidence/" + path] = (
            (analytics / path).read_bytes() if content is None else content
        )

    export("night_ledger.csv", "Night ledger")
    export(
        "sub_85_nights.csv",
        "All regional nights below $85/MWh",
        ledger.loc[ledger.sub_85_flag].to_csv(index=False).encode(),
    )
    for name, label, frame in [
        ("cross_region_regimes", "Cross-region regimes", cross),
        ("regime_separation", "Regime separation", stats),
    ]:
        export(name + ".csv", label, frame.to_csv(index=False).encode())
    export("price_setter_validation.json", "Price-setter validation")
    export("separation_summary.json", "Conditional probabilities and classification")
    export("analysis_summary.json", "Coverage and case selections")
    if provenance:
        export(
            "provenance_manifest.json",
            "Source inventory and hashes",
            (data / cfg.MANIFEST.name).read_bytes(),
        )
    start, end = ledger.night_date.min(), ledger.night_date.max()
    period = f"{start.day} {start:%B} to {date(end)}"
    doc = ui.Document("Overnight electricity prices in eastern Australia", period)
    prices = ledger[ledger.is_complete_price]
    sample = prices[prices.is_complete_unit_bid & prices.regime.isin(EXTREMES)]
    overview(doc, prices, cross, sample)
    drivers(doc, sample, validation)
    network(doc, sample)
    separation(doc, stats, sep)
    cases(doc, ledger, summary, analytics, export)
    soft_nights(
        doc, prices, cross, stats, sep["sub_85_summary"], summary, analytics, export
    )
    methods(doc, ledger, summary, ingest, provenance, data_size, links)
    md, html = doc.render()
    files["REPORT.md"] = md.encode()
    files["index.html"] = html.encode()
    return publish(root, files, data_size, limit, verify_html(html, links))
