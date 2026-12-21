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
    low = sample[sample.regime.eq("Low")]
    high = sample[sample.regime.eq("High")]
    vic = low[low.region.eq("VIC1")]
    nsw = prices[prices.region.eq("NSW1")]
    qld = prices[prices.region.eq("QLD1")]
    joint = cross.loc[cross.all_three_sub_85, "night_date"]
    dates = ", ".join(f"{d.day} {d:%B}" for d in joint)
    n_stack = (
        effects.stack_shift_effect_aud.abs() > effects.quantity_effect_aud.abs()
    ).sum()
    masked = prices.spike_masked_flag.sum()
    diagnostic = (
        f"On {masked} of {len(prices)} regional nights the mean reached $80/MWh while"
        " the median stayed below it."
        if masked
        else "No night met the spike-masked test."
    )
    doc.section("opening", "Takeaways", "Opening takeaways")
    doc.add(
        "- Victoria accounted for"
        f" {(prices.region.eq('VIC1') & prices.regime.eq('Low')).sum()} of the"
        f" {counts.get('Low',0)} Low nights below $80/MWh. Across"
        f" {len(prices)} complete region-nights, a further"
        f" {prices.near_low_flag.sum()} fell in the $80–$85/MWh Near-low band and"
        f" {counts.get('High',0)} met the sustained High threshold above $100/MWh."
        f" {diagnostic} [1]\n- Raising the cutoff to $85/MWh takes New South Wales from"
        f" {nsw.regime.eq('Low').sum()} to {nsw.sub_85_flag.sum()} qualifying nights."
        f" Three-region coincidence rises from {date_count(cross.n_low.eq(3).sum())} to"
        f" {date_count(len(joint))}"
        + (f" ({dates})." if dates else ".")
        + " [1]\n- Low nights paired a median wind surplus of"
        f" {number(low.wind_vs_q4_median_mw.median(),',.0f')} MW with demand"
        f" {number(low.demand_vs_q4_median_mw.median(),'+,.0f')} MW from local norms."
        " On High nights the corresponding departures were"
        f" {number(high.wind_vs_q4_median_mw.median(),'+,.0f')} MW and"
        f" {number(high.demand_vs_q4_median_mw.median(),'+,.0f')} MW, increasing the"
        " call on thermal units and imports. [1, 2]\n- Changes in available capacity"
        " and offers together outweighed the change in required generation on"
        f" {n_stack} of {len(effects)} modelled Low and High nights. Median coal"
        " availability differed from local norms by"
        f" {number(low.coal_avail_vs_q4_median_mw.median(),'+,.0f')} MW and"
        f" {number(high.coal_avail_vs_q4_median_mw.median(),'+,.0f')} MW"
        " respectively. [2]\n- Export constraints trapped surplus in"
        f" {pct(vic.trapped_surplus_share.mean())} of Victoria’s Low intervals, while"
        f" {pct(vic.forced_inflow_share.mean())} met the forced inflow test."
        " Queensland and New South Wales faced opposite sides of the same trade,"
        " with average net imports across the study of"
        f" {number(qld.net_import_mw.mean(),'+,.0f')} and"
        f" {number(nsw.net_import_mw.mean(),'+,.0f')} MW respectively. [1]"
    )
    doc.section("market", "Market design", "Physical and market architecture")
    doc.add(
        "After sunset, a coal unit that stays online needs a buyer for its minimum"
        " stable output. Local demand can absorb those megawatts, a battery can charge"
        " or a neighbouring region can take the power. As wind rises, generators"
        " compete for the remaining load, and the price of the last megawatt depends in"
        " part on whether the next interconnector can carry it out. [1, 2]\n\nThe study"
        " follows that balance through 96 five-minute intervals ending from 22:05 to"
        " 06:00 in fixed National Electricity Market time (UTC+10). The evening date"
        " identifies the night, and the preceding hour from 21:05 to 22:00 captures the"
        " starting conditions outside the average. All prices are in Australian dollars"
        " per megawatt-hour. [1]\n\nIn the late evening from 22:05 to 23:30, cooling"
        " load can ease while batteries wind back their evening discharge, removing"
        " supply just as demand falls. The 23:35 to 04:30 trough leaves thermal units"
        " closest to their minimum operating levels when wind is plentiful. The 04:35"
        " to 06:00 ramp overlaps sunrise in Queensland, where rising solar output can"
        " reduce the call on coal even as households start drawing more power. With 60"
        " observations against 18 on either side, the trough carries five eighths of"
        " the overnight mean. [1, 2]\n\nAn offer at a station gate and a spot price at"
        " the regional reference node value power at different locations. Dividing each"
        " band price by the product of the applicable transmission and distribution"
        " loss factors puts the two on the same delivered basis. Dispatch can accept"
        " only the available volume, subject to unit and network constraints. The"
        " limits that the Australian Energy Market Operator (AEMO) reports come from"
        " that dispatch solution and cannot be read as maximum secure physical transfer"
        " ratings. [1, 2]\n\nThe Low threshold applies to the eight-hour mean, which"
        " must fall below $80/MWh. High requires both a mean above $100/MWh and at"
        " least 72 intervals above that level, so a short run of expensive dispatch"
        " cannot qualify on its own. All other complete nights remain Neutral,"
        " including those flagged as Spike-masked because the mean reaches $80/MWh"
        " while the median falls short. [1]"
    )
    doc.section("landscape", "Regimes", "The overnight regime landscape")
    doc.add(
        "Victoria can export low-cost brown coal generation alongside wind, but the"
        " market for the next megawatt narrows when the lines out fill. Queensland’s"
        " black coal fleet also serves interstate load, with net exports on"
        f" {qld.net_import_mw.lt(0).sum()} of {len(qld)} nights. Wind supplied an"
        " average"
        f" {number(low.loc[low.region.eq('QLD1'),'wind_mean_mw'].mean(),',.0f')} MW on"
        " Queensland Low nights against"
        f" {number(high.loc[high.region.eq('QLD1'),'wind_mean_mw'].mean(),',.0f')} MW"
        " on High nights. New South Wales imported on"
        f" {nsw.net_import_mw.gt(0).sum()} of {len(nsw)} nights and still had to reach"
        " higher-priced black coal and battery offers when local wind fell short."
        " [1–3]"
    )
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
        "Trade linked the three markets closely enough for all three to share a regime"
        f" on {sync} of {sync+split} comparable dates. On"
        f" {date_count(cross.n_low.eq(3).sum())} all three regions cleared Low, against"
        f" {date_count(cross.n_high.eq(3).sum())} when all three cleared High. On the"
        f" other {split} dates at least one region diverged, even though the same"
        " interstate transfer entered one balance as supply and the other as load. [1]"
    )
    blocks = ui.grouped(prices, ui.BLOCKS)
    if {"QLD Low", "VIC Low", "NSW Low", "VIC High"} <= set(blocks.index):
        q, v, n, h = (
            blocks.loc[k] for k in ("QLD Low", "VIC Low", "NSW Low", "VIC High")
        )
        doc.add(
            "The morning ramp describes a time of day, so its price can fall. On Low"
            f" nights Queensland moved from ${q.rrp_late_evening:.2f}/MWh in the"
            f" evening through ${q.rrp_deep_trough:.2f} in the trough to"
            f" ${q.rrp_early_ramp:.2f} on the ramp. Victoria averaged"
            f" ${v.rrp_early_ramp:.2f}/MWh on the same morning block in its Low group,"
            f" whereas its High group averaged ${h.rrp_deep_trough:.2f} even in the"
            " trough. The New South Wales Low sample averaged"
            f" ${n.rrp_deep_trough:.2f}/MWh in the trough and"
            f" ${n.rrp_early_ramp:.2f} on the ramp. [1]"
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
        "A higher price can arise with every offer unchanged. If wind drops or an"
        " import falls away, dispatch must buy further up the local supply curve,"
        " sometimes crossing a large price step for very few additional megawatts."
        " Conversely, a coal unit returning to service can put cheaper bands within"
        " reach at the same load. The quantity in this comparison is average positive"
        " cleared generation from matched units other than wind and utility solar, so"
        " it also reflects exports and storage dispatch. [2]\n\nFor each region the"
        " reference quantity is the median across complete Neutral nights and the"
        " reference curve takes the median offer price at each quantity. Where Neutral"
        " observations are unavailable, all eligible nights supply the reference."
        " Pricing both the reference and observed quantities on both curves gives four"
        " clearing prices. The Shapley calculation averages the cost of moving between"
        " quantities on each curve and, separately, the cost of switching curves at"
        " each quantity. Together these explain the modelled change, leaving a gap to"
        " actual spot that includes the effects of five-minute timing, network losses"
        " and system services. [1, 2]"
    )
    doc.callout(
        "MECHANISM",
        "A unit may offer cheap energy it cannot deliver because of network, ramp or"
        " frequency control ancillary service requirements. In each interval the model"
        " caps bands more than $1/MWh below spot at that unit’s cleared output in"
        " aggregate, leaving higher bands intact. The excess is a proxy for"
        " constrained-off supply. Only the evaluated prices are bounded between −$100"
        " and $500/MWh to limit the influence of extreme steps. The curves retain"
        " original prices, and offer totals and setter estimates retain the available"
        " volumes. [2]",
    )
    effects = sample.dropna(subset=["stack_shift_effect_aud", "quantity_effect_aud"])
    grouped = ui.grouped(
        effects,
        [
            "quantity_effect_aud",
            "stack_shift_effect_aud",
            "availability_effect_aud",
            "pure_offer_shift_aud",
        ],
    )
    if {"VIC High", "VIC Low", "NSW High", "QLD High"} <= set(grouped.index):
        vl, vh, nh, qh = (
            grouped.loc[k] for k in ("VIC Low", "VIC High", "NSW High", "QLD High")
        )
        doc.add(
            "Victoria illustrates how a change in the call on generation can outweigh"
            " a shift in offers. On Low nights the quantity contribution averaged"
            f" {vl.quantity_effect_aud:+.2f} $/MWh alongside a stack contribution of"
            f" {vl.stack_shift_effect_aud:+.2f} $/MWh. On High nights those"
            f" contributions were {vh.quantity_effect_aud:+.2f} and"
            f" {vh.stack_shift_effect_aud:+.2f} $/MWh respectively. In Queensland and"
            " New South Wales the High quantity effects were"
            f" {qh.quantity_effect_aud:+.2f} and {nh.quantity_effect_aud:+.2f} $/MWh,"
            " while the respective stacks contributed"
            f" {qh.stack_shift_effect_aud:+.2f} and"
            f" {nh.stack_shift_effect_aud:+.2f} $/MWh. [2]"
        )
    doc.add(
        "Availability and pure offer divide the stack column between them. The first"
        " calculation changes each unit’s capacity while retaining its reference band"
        " prices and shares, assigning returning units their own offers. The remainder"
        " includes repricing, redistribution of volume across bands and changes in the"
        " estimated constrained-off volume. A positive pure offer effect can therefore"
        " coexist with more megawatts offered below $80/MWh elsewhere on the curve. [2]"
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
        "Coal availability measures megawatts relative to each region’s complete-night"
        " median, whereas the availability price effect covers the whole modelled"
        " fleet. The cheap volume comparison includes all fuels and uses the middle"
        " reference night or pair ranked by volume below $80/MWh. Daily and rebid"
        " entries identify the offers in force at dispatch, so their differences"
        " reconcile to a change in volume with the unclassified balance. They cannot"
        " establish the sequence of revisions to any initial bid. [2]"
    )
    nh = sample[sample.region.eq("NSW1") & sample.regime.eq("High")]
    qh = sample[sample.region.eq("QLD1") & sample.regime.eq("High")]
    if nh.daily_mw_lt_80_delta.mean() < 0 < nh.rebid_mw_lt_80_delta.mean() and len(qh):
        doc.add(
            "In New South Wales, effective rebids partly filled a gap in cheap daily"
            " volumes on High nights. Daily entries averaged"
            f" {abs(nh.daily_mw_lt_80_delta.mean()):,.0f} MW below reference and rebids"
            f" supplied {nh.rebid_mw_lt_80_delta.mean():,.0f} MW more, leaving a net"
            f" change of {nh.mw_offered_lt_80_delta.mean():+,.0f} MW. Queensland"
            f" recorded {qh.daily_mw_lt_80_delta.mean():+,.0f} MW from daily entries"
            f" and {qh.rebid_mw_lt_80_delta.mean():+,.0f} MW from rebids, even with"
            f" coal availability {qh.coal_avail_vs_q4_median_mw.mean():+,.0f} MW from"
            " its median. Available plant and capacity offered cheaply are distinct"
            " measures. [2]"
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
        "### Marginal price setters\n\nThe station supplying the most energy need not"
        " set the cost of one additional megawatt. October and November official"
        " energy records allocate weight by the absolute size of each dispatch"
        " response. To fill gaps and extend coverage beyond 04:00 on 1 December, the"
        " reconstruction looks first for a partially dispatched unit whose output"
        " falls in an offer band, then favours proximity to spot. It cannot reproduce"
        " every response across a constrained network. [3]\n\nAcross all available"
        f" regions, {v['matched_intervals']:,} matched observations span"
        f" {v['nights']} of {v['expected_xml_nights']} possible evenings. The dominant"
        f" fuels agree in {pct(v['fuel_match_rate'])} of"
        f" {v['identified_fuel_pairs']:,} identified pairs, with a mean absolute band"
        f" price error of ${number(v['band_price_mae'])}/MWh across"
        f" {v['band_pairs']:,} pairs. That leaves substantial uncertainty even at fuel"
        " level. December station names identify candidates only, and several units in"
        " one fuel can collectively outweigh the leading individual station. [3]",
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
        "An export ceiling matters most when a neighbouring market will pay more for"
        " power than local buyers. If the line cannot carry the next megawatt, cheap"
        " wind and brown coal compete for a smaller pool of Victorian load. The study"
        " counts trapped surplus when the local discount exceeds $5/MWh, outward"
        " headroom is at most 5 MW and either an export-restricting equation binds or"
        " the link has a nonzero marginal value. Headroom subtracts scheduled outward"
        " flow from the signed outward limit, and matching respects the effective"
        " equation version, inequality and coefficient sign. [1]"
    )
    doc.callout(
        "MECHANISM",
        "A negative outward limit requires imports, yet they may already be in merit"
        " when local power is expensive. Both forced inflow tests require more than 1"
        " MW coming in. Under a negative limit, local spot must be below $80/MWh or at"
        " most $5/MWh above the neighbour. The alternative test requires a local"
        " discount above $5/MWh backed by a binding export restriction or nonzero link"
        " marginal value. Either identifies potential downward pressure without"
        " measuring its price effect. [1]",
    )
    v = sample[sample.region.eq("VIC1")]
    lo, hi = (v[v.regime.eq(k)] for k in EXTREMES)
    doc.add(
        "The distinction matters on Victoria’s High nights. At least one outward limit"
        f" was negative in {pct(hi.neg_outflow_limit_share.mean())} of intervals on"
        f" average, while {pct(hi.forced_inflow_share.mean())} met the economic screen"
        " for forced inflow. On Low nights the forced share was"
        f" {pct(lo.forced_inflow_share.mean())} and the trapped share"
        f" {pct(lo.trapped_surplus_share.mean())}. A region can receive power on one"
        " link while exporting at the limit on another, so the two shares can"
        " overlap. [1]",
        ui.network(sample),
    )
    doc.add(
        "### South Australia and Tasmania\n\nFlows on parallel routes can offset one"
        " another. On Victorian Low nights Heywood and Murraylink contributed"
        f" {number(lo.heywood_mw.mean(),'+,.0f')} and"
        f" {number(lo.murraylink_mw.mean(),'+,.0f')} MW towards Victoria, leaving"
        f" {number(lo.sa_to_vic_mw.mean(),'+,.0f')} MW in aggregate as South Australia"
        f" averaged ${number(lo.sa1_rrp_mean.mean())}/MWh. Basslink’s signed"
        f" contribution moved from {number(lo.basslink_mw.mean(),'+,.0f')} MW on"
        f" Victorian Low nights to {number(hi.basslink_mw.mean(),'+,.0f')} MW on High"
        f" nights, alongside Tasmanian prices of ${number(lo.tas1_rrp_mean.mean())} and"
        f" ${number(hi.tas1_rrp_mean.mean())}/MWh respectively. EnergyConnect gives"
        " South Australian supply a separate route into New South Wales, so that"
        " comparison follows New South Wales dates. Positive flows point to the"
        " destination named in each row. [1]"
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
        "The same wind farm output can leave very different amounts of demand for"
        " thermal plant to cover. The comparison therefore subtracts each region’s"
        " complete-night median from demand, wind, available coal, net imports and"
        " temperature. Stack and pure offer contributions already use regional"
        " references. Each eligible region-night then carries equal weight. [4]"
    )
    doc.callout(
        "CONTEXT",
        "A common threshold in megawatts can turn a difference in fleet size into an"
        " apparent price signal. Victoria’s smaller load can look unusually low against"
        " New South Wales even on a busy Victorian night. Each region supplies its own"
        " wind and demand quartiles and coal median before counts are pooled. Centring"
        " removes level differences but leaves differences in variability. [4]",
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
    rules = {(r["condition"], r["regime"]): r for r in cond}
    wind = rules["wind_top_quartile", "Low"]
    calm = rules["wind_bottom_quartile", "High"]
    demand = rules["demand_top_quartile", "High"]
    hot = rules["hot_night", "High"]
    trapped = rules["trapped_surplus_10pct", "Low"]
    ranks = pooled.pivot(index="driver", columns="regime", values="cliffs_delta")
    if "wind_vs_q4_median_mw" in ranks.index:
        w = ranks.loc["wind_vs_q4_median_mw"]
        doc.add(
            "Cliff’s delta measures how often a regime observation exceeds a Neutral"
            " one, less how often it falls below. Wind has the largest absolute"
            " separation among these measures on both sides of Neutral. Its delta"
            f" changes from {number(w.get('Low'),'+.2f')} for Low nights to"
            f" {number(w.get('High'),'+.2f')} for High nights. At the weak end of the"
            f" wind distribution, {calm['n_both']} of"
            f" {calm['n_condition']} bottom-quartile observations cleared High. Strong"
            " demand could put similar pressure on the next offer band, with"
            f" {demand['n_both']} High observations among {demand['n_condition']} in"
            " the top demand quartile. [4]"
        )
    doc.add(
        "Warm nights concentrate the risk of persistent cooling load in a small"
        f" sample. Of {hot['n_condition']} observations averaging above 22°C,"
        f" {hot['n_both']} cleared High, accounting for {pct(hot['necessity'])} of High"
        " nights with temperature data. At the other end, trapped surplus affected at"
        f" least a tenth of intervals on {trapped['n_both']} of"
        f" {trapped['n_regime']} Low nights. Since the network screen incorporates the"
        " price spread, part of that association follows directly from its definition."
        " [1, 4]\n\nThe denominator changes the inference one can draw from a windy"
        f" night. Top-quartile wind accompanied {pct(wind['necessity'])} of Low nights"
        f" (necessity), yet only {pct(wind['sufficiency'])} of top-quartile wind nights"
        " cleared Low (sufficiency). Dividing the latter by the Low frequency among"
        f" nights with wind observations gives a lift of {number(wind['lift'],'.2f')}."
        " Small groups can produce large ratios without identifying a cause. [4]",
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
        "### Descriptive classification\n\nThe practical question for classification"
        " is whether the observed balance ranks a Low or High night above one outside"
        " that regime. Separate logistic regressions use stratified folds, keeping all"
        " regions on the same evening together in the pooled exercise. The pooled"
        " areas under the receiver operating characteristic curve are"
        f" {number(summary['pooled']['classifiers']['Low']['roc_auc'],'.3f')} for Low"
        f" and {number(summary['pooled']['classifiers']['High']['roc_auc'],'.3f')} for"
        " High. A regional sample with a single positive observation cannot support"
        " this split. The regressions use realised dispatch and same-quarter"
        " references, which limits the interpretation to within-quarter ranking and"
        " rules out a claim of forecast skill. [4]"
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


def dispatch_turn(f):
    """Compare consecutive interval ends inside the overnight window only."""
    pos = int(f.RRP.diff().abs().argmax())
    return f.iloc[pos - 1], f.iloc[pos]


def case_balance(r):
    """Lead with the physical balance, retaining the sign of interstate trade."""
    wind, load = r.wind_vs_q4_median_mw, r.demand_vs_q4_median_mw
    coal = r.coal_avail_vs_q4_median_mw
    trade = (
        f"net {'exports' if r.net_import_mw < 0 else 'imports'} of"
        f" {abs(r.net_import_mw):,.0f} MW"
    )
    if r.region == "QLD1":
        if load < 0 and r.net_import_mw < 0 and r.q_t_mw > r.q_ref_mw:
            if r.regime == "Low" and coal > 0:
                return (
                    f"With {coal:,.0f} MW more coal capacity available than usual,"
                    " Queensland could meet a sizeable export commitment even as local"
                    f" demand ran {abs(load):,.0f} MW below its median. Despite"
                    f" {trade}, generation outside wind and solar exceeded the"
                    f" reference by only {r.q_t_mw-r.q_ref_mw:,.0f} MW."
                )
            return (
                "Queensland had a second market for its generation even with local"
                f" demand {abs(load):,.0f} MW below its median. With {trade}, the call"
                " on generation outside wind and solar still exceeded the reference by"
                f" {r.q_t_mw-r.q_ref_mw:,.0f} MW."
            )
    elif r.region == "NSW1":
        if wind > 0 and load < 0:
            return (
                "Local wind and imported power met a larger part of a smaller load."
                f" Wind ran {wind:,.0f} MW above its median and demand"
                f" {abs(load):,.0f} MW below, leaving less work for local thermal plant"
                f" alongside {trade}."
            )
        if wind < 0 and coal < 0:
            return (
                "New South Wales had to replace missing wind with less coal capacity"
                f" available. Wind fell {abs(wind):,.0f} MW short of its median and"
                f" available coal was down {abs(coal):,.0f} MW, leaving the region"
                f" reliant on {trade} as well as local flexible generation."
            )
    elif r.region == "VIC1":
        if r.trapped_surplus_share == 1 and wind > 0:
            return (
                "Victoria ran out of room to export the next megawatt on at least one"
                " link throughout the night. Wind exceeded its median by"
                f" {wind:,.0f} MW, and even {trade} left low-priced generation"
                " competing for local demand."
            )
        if wind < 0 < load:
            return (
                "Victoria faced the combined effect of higher load and a shortfall in"
                f" wind. With demand {load:,.0f} MW above its median and wind"
                f" {abs(wind):,.0f} MW below, the region recorded {trade}."
            )
    return (
        "Interstate trade changed the load facing local generators. The region"
        f" recorded {trade}, with demand {load:+,.0f} MW and wind {wind:+,.0f} MW from"
        " their respective medians."
    )


def case_turn(f, r):
    if f.RRP.nunique() == 1:
        return (
            f"Spot held at ${f.RRP.iloc[0]:.2f}/MWh across all {len(f)} intervals."
            " Changes in the dispatch mix did not move the clearing price."
        )
    a, b = dispatch_turn(f)
    change = b.RRP - a.RRP
    storage = b.bdu_net_mw - a.bdu_net_mw
    flow = b.net_import_mw - a.net_import_mw
    if r.region == "QLD1" and b.solar_mw > a.solar_mw and change < 0:
        detail = (
            f"Utility solar rose from {a.solar_mw:,.0f} to {b.solar_mw:,.0f} MW as"
            f" demand changed by {b.demand_mw-a.demand_mw:+,.0f} MW and net imports by"
            f" {flow:+,.0f} MW."
        )
    elif r.region == "QLD1" and flow < 0:
        detail = (
            f"The interstate call on Queensland increased by {abs(flow):,.0f} MW in"
            f" five minutes, alongside a {storage:+,.0f} MW change in net storage"
            " output."
        )
    elif r.region == "NSW1" and storage < 0 < flow and r.regime == "High":
        detail = (
            f"The sharpest increase came with demand only {b.demand_mw-a.demand_mw:+,.0f} MW"
            f" away from its previous reading. Net storage output fell {abs(storage):,.0f} MW"
            f" and the extra {flow:,.0f} MW coming across the borders covered only part of that loss."
        )
    elif (
        r.region == "NSW1"
        and storage < 0 < flow
        and b.mw_offered_lt_80 < a.mw_offered_lt_80
    ):
        detail = (
            f"A brief reversal on the ramp coincided with {a.mw_offered_lt_80-b.mw_offered_lt_80:,.0f} MW"
            " disappearing from the bands below $80/MWh. Imports increased by"
            f" {flow:,.0f} MW as batteries and pumped storage cut net output by {abs(storage):,.0f} MW."
        )
    elif r.region == "VIC1" and flow < 0 < storage and b.demand_mw < a.demand_mw:
        detail = (
            f"At the sharpest price increase, demand was falling. The {abs(flow):,.0f} MW"
            f" reduction in net imports exceeded the {a.demand_mw-b.demand_mw:,.0f} MW fall"
            f" in load, and storage lifted net output by {storage:,.0f} MW."
        )
    elif (
        r.region == "VIC1"
        and b.trapped_surplus
        and change < 0
        and a.wind_mw > b.wind_mw
    ):
        detail = (
            "With exports still constrained, wind output fell by"
            f" {a.wind_mw-b.wind_mw:,.0f} MW but so did the price. Net storage output"
            f" shifted from {a.bdu_net_mw:,.0f} to {b.bdu_net_mw:,.0f} MW, changing the"
            " amount of surplus that charging could absorb."
        )
    else:
        detail = (
            f"Net imports moved from {a.net_import_mw:,.0f} to"
            f" {b.net_import_mw:,.0f} MW while net output from batteries and pumped"
            f" storage changed by {storage:+,.0f} MW. Demand changed by"
            f" {b.demand_mw-a.demand_mw:+,.0f} MW over the same five minutes."
        )
    setter = fuel(b.marginal_fuel_primary).lower()
    station = (
        escape(str(b.marginal_station_top))
        if pd.notna(b.marginal_station_top)
        else "unidentified"
    )
    source = "official record" if b.official_share == 1 else "reconstruction"
    return (
        f"{detail} The largest five-minute move was {change:+.2f} $/MWh at"
        f" {b[TIME]:%H:%M}, taking spot from {a.RRP:.2f} to {b.RRP:.2f} $/MWh. The"
        f" {source} puts {setter} at the margin, with {station} carrying the"
        " largest individual weight."
    )


def case_curve(r):
    """Use both off-diagonal prices to explain the interaction with the stack."""
    q, stack = r.quantity_effect_aud, r.stack_shift_effect_aud
    avail, offer = r.availability_effect_aud, r.pure_offer_shift_aud
    if r.region == "QLD1" and q > 0 > stack and avail < 0:
        return (
            f"At the observed {r.q_t_mw:,.0f} MW, the reference offers would have"
            f" cleared at ${r.p_ref_q_t:.2f}/MWh. The night’s offers supplied the same"
            f" quantity at ${r.p_t_q_t:.2f}. Of the ${abs(stack):.2f}/MWh saving"
            f" averaged over both quantities, ${abs(avail):.2f} came from fleet"
            f" availability, with coal capacity {r.coal_avail_vs_q4_median_mw:+,.0f} MW"
            " from its median. The extra generation requirement added back"
            f" ${q:.2f}/MWh."
        )
    if r.region == "NSW1" and q < 0 < stack:
        return (
            "The smaller local requirement explains how the night qualified as Low"
            f" despite a dearer stack. Moving from {r.q_ref_mw:,.0f} to"
            f" {r.q_t_mw:,.0f} MW on the reference curve alone takes the price from"
            f" ${r.p_ref_q_ref:.2f} to ${r.p_ref_q_t:.2f}/MWh. Averaging both orders"
            f" gives a ${abs(q):.2f}/MWh quantity saving against a ${stack:.2f} stack"
            f" increase, of which ${avail:.2f} came from availability."
        )
    if r.region == "VIC1" and q < 0 < stack and r.p_ref_q_t < 0:
        return (
            f"At {r.q_t_mw:,.0f} MW the reference curve enters negative prices, giving"
            f" a bounded estimate of {r.p_ref_q_t:.2f} $/MWh. The night’s own curve"
            f" values that same volume at {r.p_t_q_t:.2f} $/MWh. The distance between"
            f" those steps helps explain the large {q:+.2f} $/MWh quantity effect and"
            f" the opposing {stack:+.2f} $/MWh stack effect. The latter includes"
            f" {offer:+.2f} $/MWh from the remaining offer changes after allowing for"
            " capacity."
        )
    if r.region == "QLD1" and q > 0 and stack > 0:
        return (
            "The cost of meeting extra load depended on the offers in force. On the"
            f" reference curve the move to {r.q_t_mw:,.0f} MW cost an extra"
            f" ${r.p_ref_q_t-r.p_ref_q_ref:.2f}/MWh, compared with"
            f" ${r.p_t_q_t-r.p_t_q_ref:.2f} on the night’s curve. Averaging those"
            f" increments gives ${q:.2f}/MWh from quantity, alongside ${stack:.2f} from"
            f" the stack, including {offer:+.2f} $/MWh from offer changes after"
            " availability."
        )
    if r.region == "NSW1" and q > 0 and stack > 0:
        return (
            f"At the reference quantity of {r.q_ref_mw:,.0f} MW the night’s stack would"
            f" have cleared at ${r.p_t_q_ref:.2f}/MWh. Buying the full"
            f" {r.q_t_mw:,.0f} MW on that curve took the model to ${r.p_t_q_t:.2f}/MWh."
            f" Across both orderings, quantity added ${q:.2f}/MWh and the stack another"
            f" ${stack:.2f}. Capacity accounted for ${avail:.2f} of the latter,"
            " consistent with a smaller thermal fleet available to cover the morning."
        )
    if r.region == "VIC1" and q > 0 > stack:
        return (
            "The offers in force softened the cost of replacing wind. At"
            f" {r.q_t_mw:,.0f} MW the reference stack would have cleared at"
            f" ${r.p_ref_q_t:.2f}/MWh against ${r.p_t_q_t:.2f} on the observed curve."
            f" Across both quantities the stack saved ${abs(stack):.2f}/MWh, including"
            f" {offer:+.2f} $/MWh from changes beyond availability. That was"
            f" insufficient to absorb the ${q:.2f}/MWh cost of the larger generation"
            " requirement."
        )
    return (
        f"Dispatch required {r.q_t_mw:,.0f} MW against a reference of"
        f" {r.q_ref_mw:,.0f} MW. Quantity contributed {q:+.2f} $/MWh and the stack"
        f" {stack:+.2f} $/MWh, including {avail:+.2f} $/MWh from availability."
    )


def case_shape(r, f):
    opening, close = f.RRP.iloc[0], f.RRP.iloc[-1]
    late, trough, ramp = (r[k] for k in ui.BLOCKS)
    peak, floor = f.loc[f.RRP.idxmax()], f.loc[f.RRP.idxmin()]
    if r.regime == "High":
        if late > trough > ramp:
            return (
                f"The pressure came early, with spot rising from ${opening:.2f} to a"
                f" peak of ${peak.RRP:.2f}/MWh at {peak[TIME]:%H:%M}. The late average"
                f" of ${late:.2f} gave way to ${trough:.2f} in the trough and"
                f" ${ramp:.2f} on the ramp. Even a close of ${close:.2f} left the mean"
                f" at ${r.rrp_mean:.2f}/MWh."
            )
        return (
            f"Spot opened at ${opening:.2f}/MWh and averaged ${late:.2f} through the"
            f" evening, ${trough:.2f} in the trough and ${ramp:.2f} on the ramp. The"
            f" price eased from its peak of ${peak.RRP:.2f} at {peak[TIME]:%H:%M} to"
            f" ${close:.2f} at the close, but {round(r.pct_above_100*len(f))} intervals"
            f" exceeded $100/MWh, leaving a mean of ${r.rrp_mean:.2f}/MWh."
        )
    if trough < 0:
        return (
            f"From {opening:.2f} $/MWh at the open and {late:.2f} across the late"
            f" evening, prices averaged {trough:.2f} $/MWh in the trough and"
            f" {ramp:.2f} during the ramp. Spot reached {floor.RRP:.2f} $/MWh at"
            f" {floor[TIME]:%H:%M} and closed at {close:.2f}, leaving the eight-hour"
            f" mean at {r.rrp_mean:.2f} $/MWh."
        )
    if min(late, trough) >= LOW_MEAN_MAX > r.rrp_mean:
        return (
            "Neither the evening nor the trough would have qualified separately as"
            f" Low. From ${opening:.2f}/MWh at the open, prices averaged"
            f" ${late:.2f} and ${trough:.2f} in those two blocks. The ramp average of"
            f" ${ramp:.2f}, including a ${close:.2f} close, brought the mean down to"
            f" ${r.rrp_mean:.2f}/MWh."
        )
    return (
        f"From an opening ${opening:.2f}/MWh, spot averaged ${late:.2f} in the late"
        f" evening and ${trough:.2f} through the trough. The morning ramp averaged"
        f" ${ramp:.2f} and ended at ${close:.2f}, taking the overnight mean to"
        f" ${r.rrp_mean:.2f}/MWh."
    )


def cases(doc, ledger, summary, analytics, export):
    doc.section("cases", "Case studies", "Five-minute case studies")
    doc.add(
        "The six selections pair a Low and a High outcome in each market where coverage"
        " permits, favouring distinct mechanisms and more extreme prices. The preceding"
        " hour establishes the starting balance, while the offer curves average"
        " available, adjusted megawatts at each price over the eight hours that follow."
        " Dotted lines mark actual and reference quantities. A five-minute change can"
        " expose a pressure that the average curve smooths away, so the comparison"
        " keeps the two time scales separate. [1–3]"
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
        ids = sorted(
            {
                x
                for col in ("forced_inflow_ids", "trapped_surplus_ids")
                for s in f[col].dropna()
                for x in s.split(",")
                if x
            }
        )
        if r.forced_inflow_share == r.trapped_surplus_share == 0:
            network_note = (
                "The region registered neither forced inflow nor trapped surplus during"
                " the night."
            )
        else:
            network_note = (
                f"Forced inflow affected {pct(r.forced_inflow_share)} of intervals and"
                f" trapped surplus {pct(r.trapped_surplus_share)}"
                + (
                    ", with "
                    + ", ".join(escape(x) for x in ids[:4])
                    + " among the matched equations"
                    if ids
                    else ""
                )
                + "."
            )
        station = (
            escape(str(r.marginal_station_top))
            if pd.notna(r.marginal_station_top)
            else "unidentified"
        )
        setter = fuel(r.marginal_fuel_primary).lower()
        share = pct(r.get("marginal_share_" + str(r.marginal_fuel_primary)))
        if setter in ("unknown", "unavailable"):
            attribution = (
                f"Although {station} led the station ranking, the largest share of"
                f" marginal weight ({share}) had no identified fuel."
            )
        elif r.official_share == 0:
            attribution = (
                f"The reconstruction puts {setter} at {share} of marginal weight and"
                f" ranks {station} first among stations, subject to the December validation gap."
            )
        elif r.official_share == 1:
            attribution = (
                f"Across the night, {setter} accounted for {share} of official marginal"
                f" weight and {station} led the individual stations."
            )
        else:
            attribution = (
                f"With official records covering {pct(r.official_share)} of marginal weight,"
                f" {setter} led the fuel mix ({share}) and {station} led the stations."
            )
        endpoint = (
            " At least one curve reached its supply endpoint."
            if r.endpoint_used
            else ""
        )
        doc.add(
            f"### {name}\n\n{case_balance(r)} {case_shape(r, f)} [1, 2]\n\n"
            f"{case_turn(f, r)} {network_note} [1–3]\n\n"
            f"{case_curve(r)}{endpoint} {attribution} [2, 3]",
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
    regions = prices.groupby("region", observed=True)
    low_counts = regions.regime.apply(lambda g: g.eq("Low").sum())
    soft_counts = regions.sub_85_flag.sum()
    doc.add(
        f"The wider definition adds {below.near_low_flag.sum()} observations and brings"
        f" the soft sample to {len(below)} of {len(prices)} complete region-nights."
        f" Queensland moves from {low_counts.get('QLD1',0)} to"
        f" {soft_counts.get('QLD1',0)} nights and Victoria from"
        f" {low_counts.get('VIC1',0)} to {soft_counts.get('VIC1',0)}. The change in New"
        f" South Wales, from {low_counts.get('NSW1',0)} to {soft_counts.get('NSW1',0)},"
        " matters for the interpretation of interstate trade. All three regions now"
        f" qualify on {date_count(len(dates))}"
        + (f" ({shared} 2026)." if shared else ".")
        + " One region alone qualifies on"
        f" {date_count(joint.sub_85_regions.eq(1).sum())} and two on"
        f" {date_count(joint.sub_85_regions.eq(2).sum())}. [1]"
    )
    doc.callout(
        "TAKEAWAY",
        "The $80 and $85/MWh cutoffs apply to the full overnight mean. Near-low"
        " includes $80 and excludes $85. These nights stay Neutral in the original"
        " analysis and join Low only for the wider comparison. A shared soft date"
        " therefore says little about how long all three prices were low at the same"
        " time. [1]",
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
        "### Demand, supply and the marginal offer\n\nWind and imports reduce the"
        " amount that other local generation must cover at a given demand. Exports draw"
        " on the same supply. The first three MW measures below compare each night with"
        " its regional median across complete nights. Net imports are signed levels,"
        " with exports negative. The last two columns give the mean shares of intervals"
        " with a qualifying restriction. Each complete region-night carries equal"
        " weight. [1, 2]"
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
        q, n, v = (near.loc[k] for k in ui.SHORT)
        q0, n0, v0 = (low.loc[k] for k in ui.SHORT)
        doc.add(
            "Queensland continued to export into the Near-low band, averaging"
            f" {-q.net_import_mw:,.0f} MW outward against {-q0.net_import_mw:,.0f} MW"
            " on Low nights. Its wind surplus relative to the median narrowed from"
            f" {q0.wind_vs_q4_median_mw:,.0f} to {q.wind_vs_q4_median_mw:,.0f} MW. The"
            " quantity contribution offered less relief, averaging"
            f" {q.quantity_effect_aud:+.2f} $/MWh against"
            f" {q0.quantity_effect_aud:+.2f} on Low nights. Daily offers below $80/MWh"
            f" rose by {q.daily_mw_lt_80_delta:,.0f} MW against reference, but the"
            f" {q.rebid_mw_lt_80_delta:+,.0f} MW change in effective rebids left only"
            f" {q.mw_offered_lt_80_delta:+,.0f} MW overall. [1, 2]\n\nAcross the"
            " border, the New South Wales Low sample combined a wind departure of"
            f" {n0.wind_vs_q4_median_mw:+,.0f} MW with {n0.net_import_mw:,.0f} MW of"
            f" imports. Near-low nights drew {n.net_import_mw:,.0f} MW from neighbours"
            f" while local wind averaged just {n.wind_vs_q4_median_mw:+,.0f} MW from"
            " its median. Available coal shifted from"
            f" {n0.coal_avail_vs_q4_median_mw:+,.0f} to"
            f" {n.coal_avail_vs_q4_median_mw:+,.0f} MW relative to normal. That shift"
            " coincided with a change in the largest marginal share from batteries"
            f" ({pct(n0.marginal_share_bess_bdu)}) to black coal"
            f" ({pct(n.marginal_share_black_coal)}), though only"
            f" {pct(n.official_share)} of Near-low weight comes from official records."
            " [1–3]\n\nIn Victoria the nearer demand came to its median, the more"
            " local load was available to absorb wind. Demand deviations averaged"
            f" {v0.demand_vs_q4_median_mw:+,.0f} MW on Low nights and"
            f" {v.demand_vs_q4_median_mw:+,.0f} MW on Near-low nights, while the wind"
            f" surplus narrowed from {v0.wind_vs_q4_median_mw:,.0f} to"
            f" {v.wind_vs_q4_median_mw:,.0f} MW. The trapped share fell from"
            f" {pct(v0.trapped_surplus_share)} to {pct(v.trapped_surplus_share)}. The"
            f" quantity contribution moved from {v0.quantity_effect_aud:+.2f} to"
            f" {v.quantity_effect_aud:+.2f} $/MWh, enough to distinguish the cohorts"
            " even with a smaller upward stack shift. [1, 2]"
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
        "The marginal mix answers a different question from the volume of energy"
        " supplied. A battery that discharges briefly at the edge of the stack can set"
        " the price while coal supplies most of the energy. The three largest shares"
        " combine official records and reconstructed estimates and can leave some"
        " weight in other fuels. The indicator counts assign a single leading"
        " explanation to each night, retaining competing signals in the ledger. [2, 3]"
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
        "### Individual regional nights\n\nThe narrower New South Wales and Queensland"
        " samples allow each soft night to be examined individually. For Victoria the"
        " list concentrates on the additional Near-low nights, while the ledger retains"
        " the full set. Wind and demand measure departures from regional medians, net"
        " imports retain their direction and the stack includes the effect of"
        " availability. [1–3]"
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
        f"### Comparing the {pooled['n_sub_85']} complete soft nights with other"
        " Neutral nights\n\nMoving Near-low observations across the boundary leaves"
        f" {pooled['n_neutral']} complete Neutral region-nights at or above $85/MWh for"
        " comparison. Excluding High nights makes this a test of what separates softer"
        " prices from the middle of the market. Regional quartiles and coal medians"
        " still draw on all complete nights, and the original Neutral offer reference"
        " still includes Near-low nights. [4]"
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
        "The pooled wind result conceals a regional difference. Against the narrower"
        " Neutral group, the wind rank difference is"
        f" {number(deltas.loc['wind_vs_q4_median_mw','VIC1'],'+.2f')} in Victoria and"
        f" {number(deltas.loc['wind_vs_q4_median_mw','NSW1'],'+.2f')} in New South"
        f" Wales. Wind reached its regional top quartile on {wind['n_both']} of"
        f" {wind['n_regime']} soft nights, while demand fell in its bottom quartile on"
        f" {demand['n_both']} of {demand['n_regime']}. Those groups can overlap, and"
        " the lift ratios use only the soft and remaining Neutral observations. [4]"
    )


def december_balance(r, timeline):
    """Read the night against the preceding hour and the regional counterfactual."""
    phases = timeline.groupby("sub_block", observed=True).mean(numeric_only=True)
    carry, late, trough, ramp = (
        phases.loc[k]
        for k in ("carryover_buffer", "late_evening", "deep_trough", "early_ramp")
    )
    wind, demand, coal = (
        r.wind_vs_q4_median_mw,
        r.demand_vs_q4_median_mw,
        r.coal_avail_vs_q4_median_mw,
    )
    q, stack = r.quantity_effect_aud, r.stack_shift_effect_aud
    avail, offer = r.availability_effect_aud, r.pure_offer_shift_aud
    if r.region == "QLD1":
        if wind > demand > 0 and q < 0 < stack and coal < 0:
            return (
                f"Wind was already supplying {carry.wind_mw:,.0f} MW in the hour before"
                f" the block and still supplied {trough.wind_mw:,.0f} MW through the"
                " trough. While net storage discharge fell from"
                f" {carry.bdu_net_mw:,.0f} to {trough.bdu_net_mw:,.0f} MW, the"
                f" full-night wind surplus of {wind:,.0f} MW outweighed the"
                f" {demand:,.0f} MW of extra load relative to local medians. The call"
                f" on other generation came in {r.q_ref_mw-r.q_t_mw:,.0f} MW below"
                f" reference, worth {q:+.2f} $/MWh. With coal availability down"
                f" {abs(coal):,.0f} MW, the stack took back ${stack:.2f}/MWh of that"
                " saving. Daily and rebid volumes below $80/MWh moved in opposite"
                f" directions, leaving {r.mw_offered_lt_80_delta:+,.0f} MW in"
                " aggregate. [1, 2]"
            )
        if wind > 0 and demand > 0 and coal > 0 and avail < 0 < offer and stack < 0:
            return (
                "Additional wind had more local load to meet. Against a demand"
                f" increase of {demand:,.0f} MW relative to the median, wind supplied"
                f" an extra {wind:,.0f} MW and Queensland still exported"
                f" {-r.net_import_mw:,.0f} MW on balance. The quantity effect was"
                f" {q:+.2f} $/MWh, putting the emphasis on which units could run. Coal"
                f" availability exceeded its median by {coal:,.0f} MW, and across the"
                f" fleet the availability saving of ${abs(avail):.2f}/MWh more than"
                f" covered the ${offer:.2f} increase from other offer changes. Even"
                f" after a {abs(r.rebid_mw_lt_80_delta):,.0f} MW shortfall in cheap"
                " rebid volume, the combined volume below $80/MWh stood"
                f" {r.mw_offered_lt_80_delta:,.0f} MW above reference. [1, 2]"
            )
    if r.region == "NSW1":
        if q > 0 > stack and r.net_import_vs_q4_median_mw < 0:
            return (
                "New South Wales carried an expensive evening into the block. Demand"
                f" eased from {carry.demand_mw:,.0f} MW in the prior hour to"
                f" {late.demand_mw:,.0f} MW in the late evening, yet net storage"
                f" discharge still averaged {late.bdu_net_mw:,.0f} MW and prices"
                f" averaged ${late.RRP:.2f}/MWh. Imports fell"
                f" {abs(r.net_import_vs_q4_median_mw):,.0f} MW short of the nightly"
                " median, helping explain why the local quantity contribution reached"
                f" {q:+.2f} $/MWh even with demand below normal. Available coal"
                f" exceeded its median by {coal:,.0f} MW and effective rebids supplied"
                f" {r.rebid_mw_lt_80_delta:,.0f} MW of the"
                f" {r.mw_offered_lt_80_delta:,.0f} MW increase in cheap offers. Both"
                " capacity and the remaining offer changes lowered the stack, together"
                f" saving ${abs(stack):.2f}/MWh in the model. [1, 2]"
            )
        if q < 0 < stack and demand < 0 < wind and r.net_import_mw > 0:
            return (
                f"Imports of {r.net_import_mw:,.0f} MW supplemented wind that was"
                f" already {wind:,.0f} MW above normal. With demand"
                f" {abs(demand):,.0f} MW below its median, the call on other local"
                f" generation fell {r.q_ref_mw-r.q_t_mw:,.0f} MW below reference,"
                f" cutting the model price by ${abs(q):.2f}/MWh. An additional"
                f" {coal:,.0f} MW of available coal did little to expand the volume"
                " priced below $80/MWh. Daily entries and rebids nearly cancelled,"
                f" leaving a net change of {r.mw_offered_lt_80_delta:+,.0f} MW. The"
                f" fleet availability contribution of {avail:+.2f} $/MWh met a larger"
                f" {offer:+.2f} $/MWh shift in the remaining offers, so the stack"
                " actually raised the model price. [1, 2]"
            )
    if r.region == "VIC1" and r.net_import_mw < 0 and r.forced_inflow_share > 0:
        if late.RRP < trough.RRP and stack < 0:
            return (
                "Victoria entered the night with wind supplying"
                f" {carry.wind_mw:,.0f} MW and power already clearing at"
                f" ${carry.RRP:.2f}/MWh in the preceding hour. As wind eased from"
                f" {late.wind_mw:,.0f} MW in the evening to {trough.wind_mw:,.0f} MW in"
                f" the trough and {ramp.wind_mw:,.0f} MW by the ramp, spot recovered"
                " from its lowest block average despite falling demand. Forced inflows"
                f" averaged {r.forced_inflow_mw:,.0f} MW on individual links even as"
                f" net exports reached {-r.net_import_mw:,.0f} MW. With demand"
                f" {abs(demand):,.0f} MW below normal, a {q:+.2f} $/MWh quantity effect"
                f" combined with a {stack:+.2f} $/MWh stack shift as cheaper offers"
                " outweighed the cost of reduced availability. [1, 2]"
            )
        if q < 0 < stack and offer < 0:
            return (
                f"Victoria was exporting {-r.net_import_mw:,.0f} MW on balance while"
                f" taking {r.forced_inflow_mw:,.0f} MW of forced imports on individual"
                f" links. Demand averaged {abs(demand):,.0f} MW below the regional"
                " median, and the smaller call on local supply cut the model price by"
                f" ${abs(q):.2f}/MWh. That saving had to absorb a ${avail:.2f}/MWh"
                f" fleet availability penalty alongside a {abs(coal):,.0f} MW shortfall"
                " in available coal. Other offer changes recovered"
                f" ${abs(offer):.2f}/MWh, leaving the stack {stack:.2f} $/MWh dearer"
                f" even as spot fell from ${late.RRP:.2f} in the evening to"
                f" ${ramp.RRP:.2f}/MWh on the ramp. [1, 2]"
            )
    return (
        f"{case_balance(r)} Quantity contributed {q:+.2f} $/MWh and the offer stack"
        f" {stack:+.2f} $/MWh relative to reference. [1, 2]"
    )


def december_turn(r, f):
    if f.RRP.nunique() == 1:
        return case_turn(f, r)
    a, b = dispatch_turn(f)
    before = fuel(a.marginal_fuel_primary).lower()
    after = fuel(b.marginal_fuel_primary).lower()
    change = b.rebid_mw_lt_80 - a.rebid_mw_lt_80
    if r.region == "VIC1" and a.trapped_surplus != b.trapped_surplus:
        event = "returned" if b.trapped_surplus else "cleared"
        detail = (
            f"The trapped surplus flag {event} at {b[TIME]:%H:%M} as spot moved from"
            f" ${a.RRP:.2f} to ${b.RRP:.2f}/MWh. Net exports shifted from"
            f" {-a.net_import_mw:,.0f} to {-b.net_import_mw:,.0f} MW and cheap rebid"
            f" volume changed by {change:+,.0f} MW in the same five minutes."
        )
        if "V::N_NIL_V2" in str(a.incident_equations) and "V::N_NIL_V2" not in str(
            b.incident_equations
        ):
            detail += (
                " V::N_NIL_V2 ceased to bind in that interval while L_PEC_NIL remained"
                " binding, separating the change in export conditions from the continuing inflow."
                if "L_PEC_NIL" in str(b.incident_equations)
                else " V::N_NIL_V2 ceased to bind in that interval."
            )
    elif b.solar_mw > a.solar_mw and b.RRP < a.RRP:
        detail = (
            f"At {b[TIME]:%H:%M} solar generation rose from {a.solar_mw:,.0f} to"
            f" {b.solar_mw:,.0f} MW as spot fell from ${a.RRP:.2f} to ${b.RRP:.2f}/MWh."
            f" The estimated marginal fuel moved from {before} to {after} as the volume"
            " offered below $80/MWh changed by"
            f" {b.mw_offered_lt_80-a.mw_offered_lt_80:+,.0f} MW."
        )
    elif r.region == "NSW1" and change > 0 and before == after and b.RRP < a.RRP:
        detail = (
            f"The largest price fall still left the region clearing at ${b.RRP:.2f}/MWh."
            f" Between {a[TIME]:%H:%M} and {b[TIME]:%H:%M}, cheap rebid volume grew by"
            f" {change:,.0f} MW and net storage output changed by {b.bdu_net_mw-a.bdu_net_mw:+,.0f} MW."
            f" The reconstruction keeps {after} at the margin on both sides of the move"
            f" from ${a.RRP:.2f}/MWh."
        )
    else:
        detail = (
            f"The largest move came at {b[TIME]:%H:%M}, when effective rebids below"
            f" $80/MWh changed by {change:+,.0f} MW and net storage discharge moved"
            f" from {a.bdu_net_mw:,.0f} to {b.bdu_net_mw:,.0f} MW. Spot moved from"
            f" ${a.RRP:.2f} to ${b.RRP:.2f}/MWh, with {after} the estimated marginal"
            " fuel at the end of the interval."
        )
    share = r.get("marginal_share_" + str(r.marginal_fuel_primary))
    station = (
        escape(str(r.marginal_station_top))
        if pd.notna(r.marginal_station_top)
        else "unidentified"
    )
    return (
        f"{detail} Across the night {fuel(r.marginal_fuel_primary).lower()} accounted"
        f" for {pct(share)} of estimated marginal weight, with {station} leading the"
        " separate station ranking. [1–3]"
    )


def shared_intervals(doc, paths):
    prices = pd.DataFrame({region: f.RRP for region, f in paths.items()})
    if len(prices) != cfg.INTERVALS_PER_NIGHT or prices.isna().any().any():
        raise ValueError("Spotlight interval ends do not align")
    together = prices.lt(SUB_85_MAX).all(axis=1)
    low = prices.lt(LOW_MEAN_MAX).all(axis=1)
    qld_step, nsw_step = (prices[k].diff().abs().idxmax() for k in ("QLD1", "NSW1"))
    trough = paths["NSW1"].sub_block.eq("deep_trough")
    doc.add(
        "The difference between the two thresholds is clearest when the clocks are"
        " aligned. All three prices were below $85/MWh together in"
        f" {together.sum()} intervals and below $80/MWh in {low.sum()}. New South Wales"
        f" cleared below $80/MWh in {prices.NSW1[trough].lt(LOW_MEAN_MAX).sum()} of"
        f" {trough.sum()} trough intervals. "
        + (
            "Queensland and New South Wales recorded their largest changes together at"
            f" {qld_step:%H:%M}, moving {prices.QLD1.diff().loc[qld_step]:+.2f} and"
            f" {prices.NSW1.diff().loc[nsw_step]:+.2f} $/MWh respectively. "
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
            (
                "The Victorian stability equation V::N_NIL_V2 bound in precisely the"
                " intervals that met the trapped surplus test. "
                if stability.equals(trapped)
                else (
                    "The discount in Victoria varied even under the same binding"
                    " equation. "
                )
            )
            + f"Across the {trapped.sum()} intervals with trapped surplus, New South"
            f" Wales averaged ${gap[trapped].mean():.2f}/MWh above Victoria, compared"
            f" with ${gap[~trapped].mean():.2f} in the other {(~trapped).sum()}. The"
            " screen itself requires a discount to a neighbour, so the difference"
            " between these spreads cannot isolate the price effect of relaxing a"
            " constraint. [1]"
        )
    pec = (
        vic.incident_equations.fillna("")
        .str.split(",")
        .map(lambda ids: "L_PEC_NIL" in ids)
    )
    if pec.any():
        doc.add(
            f"The EnergyConnect equation L_PEC_NIL bound in {pec.sum()} Victorian"
            " intervals. Yet the test for forced inflow counted"
            f" {int(vic.forced_inflow.sum())} intervals in Victoria and"
            f" {int(paths['NSW1'].forced_inflow.sum())} in New South Wales. A single"
            " equation can cover multiple links, and its effect on each end depends on"
            " the direction of flow, the signed limit and the local price. [1]"
        )


def december_cases(doc, soft, summary, analytics, export):
    picks = summary["sub_85_spotlights"]
    if not picks:
        doc.add("Neither December date had a complete three-region case below $85/MWh.")
        return
    doc.add(
        "The December comparisons follow the same five-minute clock across all three"
        " markets. The hour from 21:05 supplies context, and the initial offer views"
        " centre on the quantities marked by dotted lines. Downloads retain all 108"
        " observations and the full curves. The price paths are observed, while every"
        " December station and fuel assignment here is an estimate. [1–3]"
    )
    prior = None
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
        q, n, v = (rows.loc[k] for k in ui.SHORT)
        post_evening = (60 * n.rrp_deep_trough + 18 * n.rrp_early_ramp) / 78
        if post_evening < LOW_MEAN_MAX <= n.rrp_mean:
            distinction = (
                "The late evening accounts for New South Wales missing the Low cutoff."
                f" Its final 78 intervals averaged ${post_evening:.2f}/MWh, but the"
                f" first 18 averaged ${n.rrp_late_evening:.2f}, bringing the full night"
                f" to ${n.rrp_mean:.2f}/MWh."
            )
        elif n.rrp_deep_trough >= LOW_MEAN_MAX and n.rrp_early_ramp < LOW_MEAN_MAX:
            distinction = (
                "The New South Wales premium persisted through the trough. Even"
                " excluding the late evening, the remaining 78 intervals averaged"
                f" ${post_evening:.2f}/MWh. A ${n.rrp_early_ramp:.2f}/MWh morning ramp"
                f" could only bring the full-night mean to ${n.rrp_mean:.2f}/MWh."
            )
        else:
            distinction = (
                f"New South Wales averaged ${n.rrp_mean:.2f}/MWh. Its last 78 intervals"
                f" averaged ${post_evening:.2f}/MWh."
            )
        doc.add(
            f"### {date(stamp)} · Five-minute dispatch across three"
            f" regions\n\n{distinction} Queensland and Victoria averaged"
            f" ${q.rrp_mean:.2f} and ${v.rrp_mean:.2f}/MWh respectively, leaving a New"
            f" South Wales premium over Victoria of ${n.rrp_mean-v.rrp_mean:.2f}/MWh."
            " [1, 2]"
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
        for chart_index, p in enumerate(chosen, 1):
            region = p["region"]
            r = rows.loc[region]
            folder = f"sub_85_spotlights/{region}_{stamp:%Y%m%d}"
            if p["folder"] != folder or region not in cfg.TARGET_REGIONS:
                raise ValueError("Invalid spotlight selection")
            name = f"{REGIONS[region]} · {date(stamp)}"
            t, curve = case_data(analytics, folder, name, export)
            f = t[t.sub_block.ne("carryover_buffer")]
            paths[region] = f.set_index(TIME)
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
            doc.add(
                f"#### {REGIONS[region]} · ${r.rrp_mean:.2f}/MWh\n\n"
                f"{december_balance(r,t)}\n\n{december_turn(r,f)}",
                ui.case_charts(
                    t,
                    curve,
                    f"{stamp.day}.{chart_index}",
                    spotlight=ui.SHORT[region] + " · " + date(stamp),
                ),
            )
        shared_intervals(doc, paths)
        if prior is not None:
            previous_nsw, previous_vic = prior
            if (
                previous_nsw.quantity_effect_aud > 0 > n.quantity_effect_aud
                and previous_nsw.stack_shift_effect_aud < 0 < n.stack_shift_effect_aud
            ):
                doc.add(
                    f"Only ${abs(n.rrp_mean-previous_nsw.rrp_mean):.2f}/MWh separates"
                    " the two unrounded New South Wales means, but the balance behind them"
                    f" reversed. On {date(previous_nsw.night_date)} the cheaper stack"
                    " absorbed an increase in the local generation requirement. On"
                    f" {date(stamp)} net imports were"
                    f" {n.net_import_mw-previous_nsw.net_import_mw:,.0f} MW higher and"
                    " the saving came from buying less local generation against a"
                    " dearer stack. Victoria’s cheapest block also shifted in time."
                    " The late evening average moved from"
                    f" ${previous_vic.rrp_late_evening:.2f} to"
                    f" ${v.rrp_late_evening:.2f}/MWh, while the respective ramp"
                    f" averages were ${previous_vic.rrp_early_ramp:.2f} and"
                    f" ${v.rrp_early_ramp:.2f}. [1, 2]"
                )
        prior = n, v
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
        f"Prices alone determine the regime, so {summary['complete_price']} of"
        f" {len(ledger)} region-nights with all 96 observations enter the price"
        " comparison. The analysis of drivers and selection of reference curves also"
        f" require complete unit and bid coverage, leaving {complete.sum()} eligible"
        " observations. Averages omit missing measurements and unavailable estimates"
        " appear as n/a. [1, 2]\n\nThe final evening,"
        f" {date(pd.Timestamp(cfg.LAST_NIGHT))}, runs through 06:00 on"
        f" {(pd.Timestamp(cfg.LAST_NIGHT)+pd.Timedelta(days=1)):%d %B}. Of"
        f" {len(tail)} regional records, {summary['partial_tail']} have partial price"
        " or unit and bid coverage. "
        + (
            "The source inventory also flags incomplete coverage between 04:05 and"
            " 06:00."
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
        "Complete interval coverage can still conceal gaps in unit identification. The"
        f" matching process left {summary['unmatched_generating_records']:,} generating"
        " records without offers and used a transmission loss factor of one in"
        f" {summary['fallback_tlf_records']:,} cases. A further check found"
        f" {summary['unidentified_fuel_records']:,} records with unresolved fuel. Units"
        f" with unresolved fuel accounted for {generation_share} of overnight"
        " generation, measured from positive cleared megawatts and excluding loads and"
        " charging. [2]\n\nWhere a quantity exceeds the supply on a curve, the"
        " comparison carries forward the last available price. This affected"
        f" {endpoints} regional comparisons. Retained data occupy"
        f" {data_size/1e6:,.2f} MB. The combined resting footprint including this"
        " report and its evidence is @TOTAL@ MB against the 3,000 MB ceiling. These"
        " decimal figures measure file sizes after processing and exclude temporary"
        " downloads."
    )
    doc.section("night-ledger", "Ledger", "Night-by-night ledger")
    doc.add(
        "The ledger preserves partial nights so the interval counts can be checked"
        " against the full 96 before comparing regions. The leading indicator ranks"
        " departures in fundamentals, shifts in offers and time spent under network"
        " restrictions. Weak or closely matched signals receive a multi-factor label."
        " Within Neutral only the Near-low observations receive a downward ranking, and"
        " the offline filters allow those nights to be read alongside the original Low"
        " group. [1–4]",
        ui.ledger(ledger),
    )
    doc.section("evidence", "Evidence", "Sources and evidence")
    hashed = sum(bool(v.get("sha256")) for v in provenance.values())
    doc.add(
        f"The evidence follows evening dates from {doc.period}. The regional"
        " observations and joint classifications support the counts, while the"
        " interval histories and offer curves allow each case to be checked against"
        " dispatch. Separate downloads cover price-setter validation, separation"
        f" statistics and the source inventory, which includes hashes for {hashed} of"
        f" {len(provenance)} entries.\n\n- [1] Australian Energy Market Operator"
        " (AEMO), 2026. NEMWEB monthly October and November archives and December"
        " daily feeds for spot prices, regional demand, scheduled flows and constraint"
        " equations.\n- [2] AEMO, 2026. Effective daily energy offers, five-minute"
        " offer volumes, unit dispatch and registration histories, supplemented by the"
        " study station roster.\n- [3] AEMO, October and November 2026. Official"
        " energy price-setter archives, paired with the study’s loss-adjusted offer"
        " reconstruction.\n- [4] Overnight study, 2026. Regional comparisons, pooled"
        " condition counts and classification results using dispatch, offers and"
        " available half-hourly weather from local and Open-Meteo records.",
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
