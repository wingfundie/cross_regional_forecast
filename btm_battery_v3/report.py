"""Build a self-contained research brief from compact evidence. No training or downloads."""

from __future__ import annotations

import argparse
import base64
from html import escape
from pathlib import Path

import markdown
import numpy as np
import pandas as pd

from . import charts
from .charts import NAMES, LABELS, BANDS
from .evidence import OUTPUT, checked_evidence, collect, pack
from .jobs import stage
from .storage import DEFAULT, atomic, hash_file, now, read, save
from .theme.report_theme import hero, metric, finding, render_page

TITLE = "Behind-the-meter batteries and regional demand"
NAV = [
    ("demand", "Demand"),
    ("issue", "Battery forecast"),
    ("households", "Households"),
    ("events", "Price events"),
    ("physics", "Accounting"),
    ("method", "Methods"),
    ("evidence", "Sources and data"),
]


def num(v, d=1):
    return "—" if pd.isna(v) else f"{v:,.{d}f}"


def pct(v, d=1):
    return "—" if pd.isna(v) else f"{100*v:.{d}f}%"


def change(v):
    return "—" if pd.isna(v) else f"{100*v:+.2f}%"


def day(v):
    return pd.Timestamp(v).strftime("%d %b %Y")


def clock(v):
    return pd.Timestamp(v).strftime("%d %b %H:%M")


def table(head, rows):
    return "\n".join(
        "| " + " | ".join(str(v) for v in row) + " |"
        for row in [head, ["---"] + ["---:"] * (len(head) - 1), *list(rows)]
    )


def md(text):
    block = markdown.markdown(text, extensions=["tables"])
    return block.replace(
        "<table>",
        '<div class="table-wrap" tabindex="0" role="region" aria-label="Scrollable evidence table"><table>',
    ).replace("</table>", "</table></div>")


def load_tables(output):
    folder, index = checked_evidence(output)
    return {
        Path(n).stem: pd.read_csv(folder / n) for n in index if n.endswith(".csv")
    }, read(folder / "research.json")


class Brief:
    def __init__(self, output):
        self.output = Path(output)
        self.tables, self.facts = load_tables(output)
        self.cfg = self.facts["protocol"]
        self.parts = []
        self.html = []
        self.captions = []
        self.metrics = []
        self.findings = []

    def add(self, content):
        p = content.strip()
        self.parts.append(p)
        self.html.append(md(p))

    def section(self, idx, title):
        slug = NAV[idx - 1][0]
        self.parts.append("## " + title)
        self.html.append(
            ("</section>" if idx > 1 else "")
            + f'<section id="{slug}"><div class="section-kicker">{idx:02d} &nbsp; / &nbsp; {escape(NAV[idx-1][1])}</div><h2>{escape(title)}</h2>'
        )

    def intro(self):
        t = self.tables
        d = t["decisions"]
        q = t["demand_summary"]
        stats = t["samples"].set_index("partition")
        f = stats.loc["evaluation"]
        rows = int(q.rows.sum())
        self.actual = float(np.average(q.aemo_mae_mw, weights=q.rows))
        self.challenge = float(np.average(q.candidate_mae_mw, weights=q.rows))
        gain = 1 - self.challenge / self.actual
        delta = self.challenge - self.actual
        passes = int(d.proxy_statistical_pass.sum())
        winners = int((d.gain_vs_selected > 0).sum())
        best = d.loc[d.gain_vs_selected.idxmax()]
        live = self.facts["forward"]
        h = self.cfg["historical"]
        period = day(f.start) + " to " + day(h["last_target"])
        result = "higher" if delta > 0 else "lower"
        dek = (
            "V3 estimates battery charging, discharge and stored energy for the next six hours. "
            "Keep AEMO’s forecast for total regional demand. Using the battery estimates to adjust it produced "
            f"{num(abs(delta),2)} MW {result} mean absolute error across five regions. "
            f"Only {winners} of {len(d)} regional lead bands improved on their chosen baseline."
        )
        self.metrics = [
            (
                "Matched forecasts",
                num(rows, 0),
                f"{num(f.matched,0)} decisions × 12 leads × 5 regions",
            ),
            ("AEMO demand", num(self.actual, 2) + " MW", "Mean absolute error"),
            (
                "Battery adjustment",
                num(self.challenge, 2) + " MW",
                f"{pct(abs(gain),2)} {result} error against AEMO",
            ),
            (
                "Statistical passes",
                f"{passes} / {len(d)}",
                "Region and lead combinations",
            ),
        ]
        v = t["qed_nem"].set_index(["study", "model"]).loc[("Q3", "passive")]
        sa_event = t["price_events"].query("region=='SA1'").iloc[0]
        self.findings = [
            (
                "Small gains remain uncertain",
                f"The largest gain against a selected baseline was {pct(best.gain_vs_selected,2)} in {NAMES[best.region]} at {BANDS[best.band]}. Its paired interval spans {pct(best.gain_low)} to {pct(best.gain_high)}.",
            ),
            (
                "Household demand needs work",
                f"The passive Q3 proxy saved {num(v.weighted_gap_kw,2)} kW per home. That is {num(v.weighted_percent,0)}% of its modelled evening imports against a published {num(v.reference_percent,0)}%.",
            ),
            (
                "Prices constrain VPP response",
                f"In SA, the shortest two leads identified {int(sa_event.hits)} of {int(sa_event.events)} high-price forecast rows. Price uncertainty limits how well a virtual power plant can plan ahead.",
            ),
        ]
        self.parts = [
            "# " + TITLE,
            "**" + dek + "**",
            "[Open the interactive charts](index.html) · [Download the evidence](evidence.zip)",
            f"Historical evaluation from {period}. Forward outcomes checked through {clock(live['last_cutoff'])} NEM time. Research use only.",
            table(["Measure", "Value", "Interpretation"], self.metrics),
        ]
        self.html = [
            hero(
                "NEM research   /   Battery fleet v3",
                "Behind-the-meter batteries",
                "and regional demand",
                dek,
                [period, "Five regions", "30 minutes to 6 hours", "Research only"],
            ),
            '<nav aria-label="Report sections">'
            + "".join(f'<a href="#{k}">{escape(v)}</a>' for k, v in NAV)
            + "</nav>",
            '<div class="metrics">'
            + "".join(metric(*v) for v in self.metrics)
            + "</div>",
        ]
        scope = (
            "The historical test uses reconstructed availability times. The forward test uses recorded receipts and saved forecasts. "
            "We score regional demand against AEMO observations. Regional battery output and stored energy remain estimates."
        )
        self.html.append('<div class="callout">' + escape(scope) + "</div>")
        self.parts.append(scope)
        self.html.append(
            '<div class="findings">'
            + "".join(finding(i, *v) for i, v in enumerate(self.findings, 1))
            + "</div>"
        )
        self.parts.extend(["**" + a + ".** " + b for a, b in self.findings])

    def demand(self):
        t = self.tables
        d = t["decisions"]
        q = t["demand_summary"]
        self.section(1, "What changed in the demand forecast?")
        control = np.average(q.control_mae_mw, weights=q.rows)
        base = np.average(q.baseline_mae_mw, weights=q.rows)
        summary = t["regional"].pivot(index="region", columns="method", values="mae_mw")
        n = int(q.targets.sum())
        errors = int(q.rows.sum())
        sa = q.set_index("region").loc["SA1"]
        self.add(
            f"""We estimated the error left in AEMO’s issued operational demand forecast. One correction used weather, prices, rooftop generation, calendar and demand history. Four others added the simulated effect of batteries. This tests the extra information in the battery estimate without deducting a typical fleet response twice.

The non-battery control averaged **{num(control,2)} MW** of error. Choosing the best non-battery baseline during April and May produced **{num(base,2)} MW** in the later test. The battery alternatives were also chosen before the test. A different winner could be selected in each region and lead band.

| Region | AEMO | Control | Single site | Passive | Tariffs | VPP | Selected battery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
"""
            + "\n".join(
                "| "
                + NAMES[r]
                + " | "
                + " | ".join(
                    num(summary.loc[r, m], 2)
                    for m in (
                        "aemo",
                        "control",
                        "single",
                        "passive",
                        "tariff",
                        "vpp",
                        "candidate",
                    )
                )
                + " |"
                for r in NAMES
            )
        )
        self.add(
            f"""Values are mean absolute errors in MW. Lower is better. Each issued regional lead has equal weight. There are {num(n,0)} unique region and delivery pairs behind {num(errors,0)} scored forecasts. Several origins can forecast the same delivery.

South Australia’s selected correction averaged {num(sa.candidate_mae_mw,2)} MW against {num(sa.aemo_mae_mw,2)} MW for AEMO. The single-site model averaged {num(summary.loc['SA1','single'],2)} MW. The more detailed VPP policy has not earned a separate demand adjustment there."""
        )
        self.html.append(charts.paired(d))
        self.add("### Decision by region and lead")
        self.add(
            table(
                [
                    "Region",
                    "Lead",
                    "Baseline",
                    "Battery",
                    "Gain",
                    "95% interval",
                    "Peak MAE (MW)",
                    "Coverage",
                    "Width (MW)",
                ],
                [
                    [
                        NAMES[z.region],
                        BANDS[z.band],
                        LABELS[z.baseline],
                        LABELS[z.candidate],
                        change(z.gain_vs_selected),
                        pct(z.gain_low) + " to " + pct(z.gain_high),
                        num(z.peak_mae_mw),
                        pct(z.coverage),
                        num(z.width_mw),
                    ]
                    for z in d.itertuples()
                ],
            )
        )
        mat = self.cfg["minimum_relative_gain"]
        self.add(
            f"""The gain compares the selection-period winners, with a positive value indicating lower error. **{int((d.gain_vs_selected>=mat).sum())} bands** cleared {pct(mat,0)} against the selected baseline. **{int((d.gain_vs_strongest_simpler>=mat).sum())}** cleared it against the strongest simpler alternative on the evaluation rows. The second check can veto a candidate. It cannot install a new winner after looking at the answers.

The 95% ranges resample seven-day blocks of decision dates. Coverage and width refer to the candidate’s symmetric {pct(self.cfg['nominal_coverage'],0)} demand interval, calibrated on June absolute errors. Peak MAE uses observations at or above the training-period 90th percentile."""
        )
        self.add("### Did the battery estimates add information?")
        comparisons = (
            t["sensitivity_gains"]
            .query("reference=='control'")
            .rename(
                columns={
                    "challenger": "candidate",
                    "gain": "extra",
                    "gain_low": "extra_low",
                    "gain_high": "extra_high",
                }
            )
        )
        paired = d.merge(
            comparisons,
            on=["region", "band", "candidate"],
            how="left",
            validate="one_to_one",
        )
        if paired.extra.isna().any():
            raise ValueError("Missing comparison with the common demand control")
        gains = paired[paired.extra_low > 0]
        losses = paired[paired.extra_high < 0]
        self.add(
            f"To isolate the value of the battery inputs, compare the chosen correction with the same regression using only non-battery inputs. Adding battery features increased average error by {num(self.challenge-control,2)} MW across the five regions. The paired 95% range was entirely favourable in **{len(gains)} of {len(paired)} bands** and entirely unfavourable in **{len(losses)}**. These individual comparisons do not adjust for testing several regions and horizons."
        )
        if len(gains):
            self.add(
                table(
                    [
                        "Region",
                        "Lead",
                        "Candidate",
                        "Gain over control",
                        "95% range",
                        "Best simpler method",
                        "Gain over simpler method",
                    ],
                    [
                        [
                            NAMES[z.region],
                            BANDS[z.band],
                            LABELS[z.candidate],
                            change(z.extra),
                            change(z.extra_low) + " to " + change(z.extra_high),
                            LABELS.get(z.guardrail, z.guardrail),
                            change(z.gain_vs_strongest_simpler),
                        ]
                        for z in gains.itertuples()
                    ],
                )
            )
        checks = d.failed_checks.str.split(",").explode().value_counts()
        self.add(
            f"The simpler comparison matters because a fitted correction can itself make the original forecast worse. Across all candidates, {int(checks.get('confidence',0))} bands lacked a positive lower confidence bound against the preselected baseline. Peak error exceeded its limit in {int(checks.get('peak',0))} bands and intervals were too wide in {int(checks.get('width',0))}. One band can fail multiple checks."
        )
        self.html.append(charts.leads(t["by_lead"]))
        self.add("### What happens near the six-hour peaks?")
        p = t["paths"].set_index(["region", "method"])
        r = t["regional"].set_index(["region", "method"])
        self.add(
            table(
                [
                    "Region",
                    "Method",
                    "Peak size MAE (MW)",
                    "Peak timing (min)",
                    "Ramp MAE (MW)",
                    "Precision",
                    "Recall",
                    "False alerts",
                ],
                [
                    [
                        NAMES[region],
                        LABELS[m],
                        num(p.loc[(region, m), "peak_mw_mae"]),
                        num(p.loc[(region, m), "peak_timing_mae_minutes"]),
                        num(p.loc[(region, m), "half_hour_ramp_mae_mw"]),
                        pct(r.loc[(region, m), "precision"]),
                        pct(r.loc[(region, m), "recall"]),
                        num(r.loc[(region, m), "false_alerts"], 0),
                    ]
                    for region in NAMES
                    for m in ("aemo", "candidate")
                ],
            )
        )
        self.add(
            "Peak timing measures the first maximum in each six-hour path. Ramp errors compare successive half-hour changes within the same path. False alerts count forecast rows, so several leads can flag the same half-hour. The separate episode table matches overlapping runs of alerts to observed demand events once per lead."
        )

    def issue(self):
        t = self.tables
        l = self.facts["forward"]
        f = t["forward"]
        self.section(2, "What do the batteries do over the next six hours?")
        self.add(
            f"""The most recent eligible issue used data received by **{clock(l['input_cutoff'])}** and was written at **{clock(l['written_at'])}**, before the {clock(l['origin'])} decision. It covers interval ends from {clock(l['start'])} through {clock(l['end'])}. Times use fixed UTC+10.

V3 estimates the battery fleet’s power and stored energy from household and business behaviour. The separate regional demand column retains AEMO’s POE50 forecast. That forecast may already include typical battery behaviour. Subtracting the full simulated discharge could count it twice."""
        )
        first = t["latest_issue"].loc[lambda x: x.lead == 1]
        self.add(f"### Battery forecast for the half-hour ending {clock(l['start'])}")
        self.add(
            table(
                [
                    "Region",
                    "Solar charge (MW)",
                    "Grid charge (MW)",
                    "Discharge (MW)",
                    "Net power (MW)",
                    "Stored (MWh)",
                    "Charge level",
                ],
                [
                    [
                        NAMES[row.region],
                        num(row.detail_solar_charge_mw),
                        num(row.detail_grid_charge_mw),
                        num(row.detail_discharge_mw),
                        num(row.vpp_net_mw),
                        num(row.vpp_soc_mwh),
                        pct(row.vpp_soc_frac),
                    ]
                    for row in first.itertuples()
                ],
            )
        )
        self.add(
            "The table covers the full fleet in the scenario with active virtual power plants (VPPs). "
            "Net power equals discharge minus both sources of charging. Positive values mean net discharge. "
            "Stored energy and charge level are closing estimates. Different sites can charge and discharge in the same half-hour. "
            "The chart compares grid demand with and without storage. Export limits can make the change in grid demand smaller than the change in battery power."
        )
        self.parts.append(
            "[Download all twelve battery intervals for each region](evidence/latest_issue.csv)"
        )
        self.html.append(charts.issue(t["latest_issue"]))
        self.add("### What was known before delivery?")
        v = t["latest_vintages"].copy()
        labels = dict(
            pd="Pre-dispatch price",
            pv="Rooftop PV",
            demand="Demand POE50",
            weather="IFS temperature",
        )
        self.add(
            table(
                [
                    "Product",
                    "Issue or initialisation",
                    "Receipt",
                    "Age at origin (min)",
                    "Run",
                ],
                [
                    [
                        labels[row["product"]],
                        clock(row.issued),
                        clock(row.receipt),
                        num(row.age_minutes),
                        str(row.run_id),
                    ]
                    for _, row in v.iterrows()
                ],
            )
        )
        b = l["bridge"]

        def bridge_text(name):
            spec = b[name]
            label = "price" if name == "pd" else "rooftop PV"
            n = spec["carry_steps"]
            action = (
                f"carried the last value forward for {n} half-hour{'s' if n!=1 else ''} and "
                if n
                else ""
            )
            method = {
                "issued": "the corresponding issued forecast",
                "persistence": "the last available observation",
                "observed": "a received observation",
            }
            return (
                f"For {label}, observations ran through {clock(spec['measured_through'])}. "
                f"We {action}used {method[spec['boundary']]} at the decision boundary."
            )

        self.add(
            f"""{bridge_text('pd')} {bridge_text('pv')} All inputs were received by the recorded cutoff. Household charge remains an estimate."""
        )
        self.add("### Forward observations")
        self.add(
            f"""For deliveries through {clock(l['last_cutoff'])}, {num(l['scored'],0)} of {num(l['scheduled'],0)} forecast rows from {l['issues']} distinct eligible origins had matching demand observations. Of those, {num(f.shadow_rows.sum(),0)} also had a correction written on time. The score excludes late computations, sensitivities and earlier revisions of the same origin."""
        )
        shadow = l.get("shadow")
        if shadow:
            self.add(
                f"The most recent paired example uses coefficients ready at {clock(shadow['model_ready'])}. The correction was written at {clock(shadow['issued'])} for the {clock(shadow['origin'])} decision. Its interval-by-interval predictions and any matched observations are in `forward_example.csv` in the evidence archive."
            )
            self.parts.append(
                "[Open the paired forecast example](evidence/forward_example.csv)"
            )
            if shadow["pairs"]:
                self.add(
                    f"Across the paired sample, AEMO’s mean absolute error was **{num(shadow['aemo_mae_mw'],2)} MW** and the correction’s was **{num(shadow['shadow_mae_mw'],2)} MW**. The sample covers {shadow['origins']} distinct decision time{'s' if shadow['origins']!=1 else ''} and {shadow['deliveries']} delivery time{'s' if shadow['deliveries']!=1 else ''} across the five regions. Treat these figures as a check on execution. They carry no weight in model selection."
                )
            ledger = t["forward_origins"]
            if len(ledger) <= 12:
                self.add(
                    table(
                        [
                            "Decision",
                            "Issued",
                            "Matched",
                            "Paired",
                            "AEMO MAE (MW)",
                            "Control MAE (MW)",
                            "Battery MAE (MW)",
                            "Coverage",
                        ],
                        [
                            [
                                clock(z.origin),
                                int(z.scheduled),
                                int(z.matched),
                                int(z.paired),
                                num(z.aemo_mae_mw, 2),
                                num(z.control_mae_mw, 2),
                                num(z.candidate_mae_mw, 2),
                                pct(z.interval_coverage),
                            ]
                            for z in ledger.itertuples()
                        ],
                    )
                )
                self.add(
                    "Errors and interval coverage use only the paired rows for that decision. The source snapshot, model version and coefficient hashes for each decision are in `forward_origins.csv`."
                )
        self.add(
            table(
                [
                    "Region",
                    "Issued rows",
                    "Due",
                    "Matched",
                    "Shadow pairs",
                    "AEMO on pairs (MW)",
                    "Battery on pairs (MW)",
                ],
                [
                    [
                        NAMES[z.region],
                        int(z.scheduled),
                        int(z.due),
                        int(z.matched),
                        int(z.shadow_rows),
                        num(getattr(z, "unchanged_matched_mae_mw", np.nan), 2),
                        num(getattr(z, "shadow_mae_mw", np.nan), 2),
                    ]
                    for z in f.itertuples()
                ],
            )
        )
        self.add(
            "The final two columns compare absolute demand errors on identical forward rows only. A dash means the comparison is unavailable. A few overlapping decisions from one weather regime cannot establish sustained forecast skill. Actual demand also cannot verify the power of the batteries themselves."
        )
        if l.get("validation"):
            test = l["validation"]
            windows = t["forward_check"]
            plan = read(self.output / "evidence/forward_check.json")
            self.add("### One-day check of solar charging and the afternoon ramp")
            self.add(
                f"At {clock(plan['declared_nem'])} we fixed three additional decision times, the model version and all coefficients. Each decision requires twelve leads in all five regions. "
                f"On-time forecasts cover **{test['eligible']} of {test['requested']} planned rows** and {test['matched']} have observed demand. "
                "A missed time stays in the denominator. The two initial evening decisions are outside this check."
            )
            self.add(
                table(
                    [
                        "Window",
                        "Decision",
                        "Status",
                        "Pairs",
                        "Rooftop PV",
                        "Passive",
                        "Tariffs",
                        "VPP",
                    ],
                    [
                        [
                            z.period,
                            clock(z.origin),
                            z.state,
                            f"{int(z.pairs)} / {int(z.planned)}",
                            *[
                                num(getattr(z, "mean_nem_" + name + "_mw", np.nan), 1)
                                for name in ("rooftop", "passive", "tariff", "vpp")
                            ],
                        ]
                        for z in windows.itertuples()
                    ],
                )
            )
            self.add(
                "The four power columns are six-hour averages of the five regional sums in MW. Rooftop PV is the issued forecast. Each battery scenario shows its simulated reduction in grid demand. A negative value means the fleet increases demand on balance. The windows overlap and should be assessed separately."
            )
            if test["eligible"]:
                self.add(
                    "The evidence archive retains each on-time battery forecast in `forward_batteries.csv`. "
                    "Use `net_discharge_mw` for the full fleet in the VPP scenario. The enrolled segment is already included. "
                    "Keep the decision time with the interval end so that two forecasts for the same period are never added together."
                )
                self.parts.append(
                    "[Download the one-day battery forecasts](evidence/forward_batteries.csv)"
                )
        if l.get("input_scores"):
            self.add("### How accurate were the price and rooftop forecasts?")
            inputs = t["input_scores"].query("band=='all'")
            self.add(
                table(
                    [
                        "Region",
                        "Due",
                        "Price rows",
                        "Price MAE ($/MWh)",
                        "Spikes",
                        "Hits",
                        "False alerts",
                        "PV rows",
                        "Active PV rows",
                        "Active PV MAE (MW)",
                    ],
                    [
                        [
                            NAMES[z.region],
                            int(z.due),
                            int(z.price_rows),
                            num(z.price_mae_aud_mwh, 2),
                            int(z.events),
                            int(z.hits),
                            int(z.false_alerts),
                            int(z.pv_rows),
                            int(z.pv_active_rows),
                            num(z.pv_active_mae_mw, 2),
                        ]
                        for z in inputs.itertuples()
                    ],
                )
            )
            self.add(
                "Price comparisons require all six five-minute dispatch prices in a half-hour for every region. "
                "The spike threshold is $300/MWh for both forecast and realised means. The rooftop comparison uses AEMO’s later half-hour measurement estimate. "
                "Active PV rows have more than 1 MW in either the forecast or the later estimate, so agreement on zero overnight cannot mask daytime error. "
                "Missing releases stay unscored. These observations assess the input forecasts only."
            )

    def households(self):
        t = self.tables
        self.section(3, "How closely do the household estimates match AEMO?")
        self.add(
            """AEMO’s Q2 2026 comparison used two groups of 10,000 detached homes with less than 20 kW of PV. Its battery group installed between 1 July and 1 December 2025. We approximated this with the July to November installation cohort. The Q3 study covered about 2.4 million meter identifiers and included batteries installed before 1 July 2026. We froze the modelled cohort at June for that check.

For each study we calculated signed imports less exports from 16:00 to 21:00 NEM time. Each site has a copy without a battery and keeps the same underlying load and PV. The study compares distinct groups of real homes. Dwelling type, tariff mix and study weights are not observed in the model."""
        )
        q = t["qed_nem"]
        self.add(
            table(
                [
                    "Period",
                    "Model",
                    "Signed gap (kW/home)",
                    "Imports only (kW/home)",
                    "Model share",
                    "AEMO share",
                    "Regional MAE (kW/home)",
                ],
                [
                    [
                        z.study,
                        LABELS[z.model],
                        num(z.weighted_gap_kw, 3),
                        num(z.imports_only_gap_kw, 3),
                        num(z.weighted_percent, 1) + "%",
                        str(int(z.reference_percent)) + "%",
                        num(z.regional_mae_kw, 3),
                    ]
                    for z in q.itertuples()
                ],
            )
        )
        self.html.append(charts.household(q))
        self.add("### Can rounding explain the difference?")
        ranges = t["household_ranges"].query("model=='passive'")
        self.add(
            table(
                [
                    "Study",
                    "PV only, implied",
                    "PV only, model",
                    "With battery, implied",
                    "With battery, model",
                ],
                [
                    [
                        row.study,
                        f"{row.pv_low_kw:.3f} to {row.pv_high_kw:.3f}",
                        num(row.model_pv_kw, 3),
                        f"{row.battery_low_kw:.3f} to {row.battery_high_kw:.3f}",
                        num(row.model_battery_kw, 3),
                    ]
                    for row in ranges.itertuples()
                ],
            )
        )
        z = ranges.set_index("study").loc["Q3"]
        self.add(
            f"""All figures are average evening net imports in kW per home. For Q3, even the bottom of the implied range for a battery home is {z.battery_low_kw:.3f} kW. The passive model gives {z.model_battery_kw:.3f} kW. The model also starts with too little net demand for PV-only homes relative to this benchmark. Check the no-battery load and evening discharge separately before adjusting participation rates.

The source workbooks were unavailable. These ranges use the published differences and percentages, assuming both refer to the same group means and are rounded to the nearest 0.1 kW and one percentage point. Divide the difference by the fractional reduction to infer PV-only imports, then subtract the difference to infer imports with batteries. The ranges account for rounding alone. They exclude sampling uncertainty and differences between the two populations."""
        )
        self.add("### The four Q2 regional benchmarks")
        raw = t["qed"].query("study=='Q2'").set_index(["region", "model"])
        self.add(
            table(
                ["Region", "AEMO (kW/home)", "Passive", "Tariffs", "VPP"],
                [
                    [
                        NAMES[r],
                        num(raw.loc[(r, "passive"), "reference_kw"], 1),
                        *[
                            num(raw.loc[(r, m), "signed_gap_kw"], 3)
                            for m in ("passive", "tariff", "vpp")
                        ],
                    ]
                    for r in NAMES
                ],
            )
        )
        self.add(
            """The AEMO NEM-wide gap is rounded to 0.7 kW per household in both quarters. The model’s high percentage reduction suggests a mismatch in the no-battery evening load, the simulated discharge, the population mix, or a combination. A match on kW alone would miss that problem. These comparisons never tune the correction. Tasmania has no Q2 regional reference."""
        )

    def events(self):
        t = self.tables
        self.section(4, "What limits response to a price spike?")
        d = t["price_events"].query("region=='SA1'")
        self.add(
            """A price spike is a regional half-hour with an average dispatch price of at least $300/MWh. An alert means the pre-dispatch price crossed that threshold. A simulated action means gross discharge exceeded one quarter of enrolled VPP power. A price alert, a battery action and a confirmed operator dispatch are different events.

### South Australian forecasts on held-out dates"""
        )
        self.add(
            table(
                [
                    "Lead",
                    "High-price rows",
                    "Alerts",
                    "Hits",
                    "False alerts",
                    "Recall",
                    "Precision",
                    "Simulated actions on spikes",
                ],
                [
                    [
                        BANDS[z.band],
                        int(z.events),
                        int(z.alerts),
                        int(z.hits),
                        int(z.false_alerts),
                        pct(z.recall),
                        pct(z.precision),
                        int(z.action_on_spikes),
                    ]
                    for z in d.itertuples()
                ],
            )
        )
        total = d.events.sum() - d.action_on_spikes.sum()
        self.add(
            f"""Across {int(total)} high-price rows without a simulated action, the price forecast missed the threshold in **{int(d.missed_forecast_no_action.sum())}**. For {int(d.low_energy_seen_no_action.sum())} more there was insufficient stored energy above reserve in the active segment to sustain the action for half an hour. The remaining {int(d.enough_energy_seen_no_action.sum())} had energy available. Export limits, power limits, the next prices and the terminal energy value can still affect the decision. This is a diagnostic of the controller. It does not establish how many real VPP events were missed."""
        )
        self.add("### Matched replay of realised prices")
        if "sa_replay" in t:
            q = t["sa_replay"]
            self.add(
                table(
                    [
                        "SA replay",
                        "High-price intervals",
                        "Above 25% power",
                        "Episodes",
                        "Started below 20% charge",
                    ],
                    [
                        [
                            z.model,
                            int(z.high_price_steps),
                            int(z.above_quarter),
                            int(z.episodes),
                            int(z.below_20pct_soc),
                        ]
                        for z in q.itertuples()
                    ],
                )
            )
            self.add(
                """The table uses exactly the same episode starts in both historical runs after the common warm-up. V2 used a retrospective controller. V3’s state reconstruction reacts to the observed price, including a direct high-price rule. More action is partly a design choice. The separate forward model uses issued prices and a six-hour optimiser."""
            )
        g = t["spike_details"].query("region=='SA1'").dropna(subset=["rebound_24h_mwh"])
        no_more = g[~g.later_event_within_24h]
        self.add(
            f"""For each episode we restarted a second simulation from the same incoming charge, replaced that episode’s decision prices with $80/MWh, and left later prices and settlement unchanged. The median incremental reduction was {num(g.incremental_mwh.median())} MWh. The median amount added back in the next six hours was {num(g.rebound_6h_mwh.median())} MWh and over 24 hours it was {num(g.rebound_24h_mwh.median())} MWh. Only {len(no_more)} of {len(g)} complete 24-hour windows had no later spike. Avoid adding overlapping recoveries as though they were observed energy."""
        )
        self.html.append(charts.events(t["spike_details"]))

    def physics(self):
        t = self.tables
        self.section(5, "Does the simulated energy balance?")
        fields = [
            "device_violation",
            "ac_power_mw",
            "meter_mw",
            "battery_mwh",
            "stock_mwh",
            "loss_mwh",
        ]
        results = pd.concat([t["accounting"][fields], t["forecast_physics"][fields]])
        peak = results[["battery_mwh", "stock_mwh"]].abs().to_numpy().max()
        consistency = t["query_invariance"]
        tol = self.facts["physics_tolerance"]
        self.add(
            f"""The maximum stored-energy discrepancy, including fleet changes, was **{peak:.2e} MWh** across the replay and forecast checks. The tolerance was {tol:.0e} MWh. Extending both ends of the June query changed the common output by at most {num(consistency.max_difference.max(),6)} in the five regional checks.

Each representative device makes one signed decision. Charging draws first on actual surplus solar. Only the remainder can be grid charging. We apply export constraints, curtailment and import clipping at the household meter before adding sites. Opposite actions at different homes are allowed. Incoming and retiring capacity add or remove stored energy explicitly."""
        )
        rr = t["resolution"].query("model=='vpp'")
        base = rr.query("after=='native' and before=='30min'").set_index("region")
        sub = rr.query("after=='substeps'").set_index("region")
        price = rr.query("after=='native' and before=='clock'").set_index("region")
        timing = rr.query("after=='clock'").set_index("region")
        self.add("### The five-minute check")
        self.add(
            table(
                [
                    "Region",
                    "Blocks",
                    "Substeps",
                    "Local clock",
                    "Native price",
                    "Total MAE",
                    "Maximum gap",
                ],
                [
                    [
                        NAMES[r],
                        num(base.loc[r, "blocks"], 0),
                        num(sub.loc[r, "mae_mw"], 3),
                        num(timing.loc[r, "mae_mw"], 3),
                        num(price.loc[r, "mae_mw"], 3),
                        num(base.loc[r, "mae_mw"], 3),
                        num(base.loc[r, "max_mw"], 2),
                    ]
                    for r in NAMES
                ],
            )
        )
        self.add(
            """All differences are in MW for the VPP scenario. Each half-hour contains six distinct interval ends. The historical check holds regional rooftop generation and temperature at the enclosing half-hour’s value. It then changes the integration step, site clock and native price in sequence. Absolute contributions can offset one another. This comparison measures sensitivity to time resolution. Neither run has metered battery power as a reference."""
        )
        self.add("### Which assumptions matter most?")
        q = (
            t["sensitivities"]
            .query("window=='systematic'")
            .pivot(index="case", columns="region", values="mean_abs_shift_mw")
        )
        names = {
            "capacity_plus_5pct": "5% more fleet",
            "load_plus_15pct": "15% more load",
            "pv_minus_15pct": "15% less PV",
            "zero_export": "No exports allowed",
            "reserve_plus_10pp": "10 pp more reserve",
            "vpp_unavailable": "VPP inactive",
            "flat_price_path": "Flat $80/MWh path",
            "no_terminal_value": "No terminal value",
            "midday_off": "No midday take-up",
            "double_settlement": "Double settlement price",
        }
        self.add(
            table(
                ["Assumption", *NAMES.values()],
                [
                    [label, *[num(q.loc[k, r], 2) for r in NAMES]]
                    for k, label in names.items()
                ],
            )
        )
        self.add(
            """Entries are mean absolute shifts in the physical demand effect, in MW. The stress test samples every 37th eligible origin, rotating through all times of day. It also examines days with forecast price spikes separately in the evidence. The alternative setting applies to the state and future path unless it is explicitly a path or settlement shock. Doubling the settlement price changes meter economics without changing dispatch. A zero-export case is an extreme sensitivity."""
        )
        reg = t["registration_revisions"]
        old = reg[(reg["product"] == "battery-capacity") & (reg.age_months == 0)]
        stock = t["stock_scenarios"]
        self.add("### Registration delay")
        self.add(
            f"""Between the two CER releases, the same five regions’ {pd.Timestamp(old.installation_month.iloc[0]).strftime('%B %Y')} registrations changed from **{num(old.earlier.sum(),0)} to {num(old.latest.sum(),0)} MWh**. The latest release is incomplete evidence about final stock. Applying the pooled ratio once to only its newest month would add {num(stock.change_mwh.sum(),0)} MWh to the base estimate. The assumption stays outside the default stock."""
        )
        self.add(
            table(
                [
                    "Region",
                    "Reference MWh",
                    "One-step MWh",
                    "Change",
                    "Mean shift (MW)",
                    "Max shift (MW)",
                ],
                [
                    [
                        NAMES[z.region],
                        num(z.reference_mwh, 0),
                        num(z.completion_mwh, 0),
                        pct(z.relative_change),
                        num(z.mean_abs_shift_mw, 2),
                        num(z.max_abs_shift_mw, 2),
                    ]
                    for z in stock.itertuples()
                ],
            )
        )
        self.add(
            f"The last two columns refer to the six-hour scenario starting {clock(stock.origin.iloc[0])}. The base combines an earlier reconciled fleet with reported additions and a 5% assumption for non-scheme coverage. That uplift has a different purpose from registration delay. One pair of releases cannot identify the full revision curve."
        )

    def method(self):
        t = self.tables
        self.section(6, "How the comparison works")
        q = t["samples"].query("partition!='buffer'")
        labels = dict(
            train="Train",
            selection="Select",
            calibration="Calibrate",
            alert="Tune alerts",
            evaluation="Evaluate",
        )
        self.add(
            table(
                [
                    "Phase",
                    "First decision",
                    "Last decision",
                    "Scheduled",
                    "Matched",
                    "Share",
                ],
                [
                    [
                        labels[z.partition],
                        day(z.start),
                        day(z.last),
                        num(z.scheduled, 0),
                        num(z.matched, 0),
                        pct(z.coverage, 2),
                    ]
                    for z in q.itertuples()
                ],
            )
        )
        self.add(
            """Each decision creates a complete twelve-step forecast in all five regions. Paths crossing the next phase boundary are excluded. The last permissible decision is six hours before the last target. This is a chronological test of v3. V2 research had already examined these dates.

### What information can enter a decision?"""
        )
        names = dict(
            pd="Price", pv="Rooftop PV", weather="Temperature", demand="Demand"
        )
        ip = t["input_coverage"]
        self.add(
            table(
                [
                    "Input",
                    "Runs",
                    "Candidate origins",
                    "Usable paths",
                    "Missing",
                    "Verified at historical origin",
                ],
                [
                    [
                        names[z.product],
                        num(z.runs, 0),
                        num(z.origins, 0),
                        num(z.matched, 0),
                        num(z.missing, 0),
                        num(z.historic_measured, 0),
                    ]
                    for z in ip.itertuples()
                ],
            )
        )
        timing = t["timing"]
        self.add(
            table(
                [
                    "Input",
                    "Median age (min)",
                    "95th percentile",
                    "Oldest (min)",
                    "Earlier complete run",
                    "Quarantined runs",
                ],
                [
                    [
                        names[z.product],
                        num(z.median_age_min),
                        num(z.p95_age_min),
                        num(z.max_age_min),
                        int(z.earlier_complete_issue),
                        int(z.quarantined),
                    ]
                    for z in timing.itertuples()
                ],
            )
        )
        self.add(
            f"""The input audit includes warm-up and phase buffers. {num(sum(self.facts['input_counts'].values()),0)} source files supply prices, rooftop forecasts, operational demand forecasts and outcomes, and explicit IFS temperature runs. A complete product comes from one run across the regions and horizon. The selection process quarantined {int(timing.quarantined.sum())} mixed-version bulletins. The earlier-run column counts decisions where the newest nominally available issue lacked a coherent path. A missing price, PV, weather or lagged-demand input can remove the whole path.

Historical pre-dispatch uses a change timestamp and the market sequence as an availability proxy. Market inputs receive a five-minute delay allowance. The 12 UTC IFS weather run receives ten hours and uses one representative location per region. We interpolate hourly temperature within the same run. Older fleet estimates have a 45-day month-close lag and still contain later registration revisions. The historical state uses observed inputs only through one hour before origin, then advances with an earlier issued path. Live forecasts require an actual receipt in addition to the source issue time.

### Site and controller assumptions

Four installation eras contain twelve weighted residential types, five operating groups and a separate commercial type per era. Regional power, energy and reference load and PV weights reconcile to the modelled stock. The default commercial energy fraction is one twenty-first. The model uses 88% round-trip efficiency, 95% maximum charge, a 5 kW residential export limit and heterogeneous reserve levels. Power and energy are not interchangeable.

Tariffs use the local civil midpoint, including daylight saving. Only a scenario fraction has a free midday plan. NSW and south-east Queensland use 11 am to 2 pm and South Australia uses noon to 3 pm from July 2026. Victoria uses 11 am to 2 pm from October. Charging approximates a 24 kWh cap with a conservative 8 kW total import allowance. The assumed ordinary tariff periods and adoption rates are not observations.

An active VPP solves a finite-horizon meter-cost problem with continuous signed actions and a 21-point approximation to future stored-energy value. The illustrative cost inputs are $180/MWh above wholesale for imports, $42/MWh for discharge wear and $125/MWh terminal energy value. The availability assumption is 72% of enrolled residential power. No automatic reserve notice or extra dispatchable-load deduction is applied. No claim about realised operator revenue follows.

### Selection, uncertainty and release

Separate models are estimated for every region and lead band. Persistence, previous-day and previous-week demand, unchanged AEMO and a regularised control model compete as non-battery references. Each physical variant adds impact, time-of-day interactions and change from its first lead to the same control. Demand coefficients and scaling are estimated once on training dates. The lowest selection-period MAE chooses each contender.

June errors set symmetric demand intervals using a finite-sample absolute-error quantile. July sets the alert threshold to maximise F1 subject to a false-positive ceiling. Peak timing, ramp errors, episode precision and recall, false alerts, seasonal and delivery-period results are retained in separate tables. Time dependence means achieved coverage must be checked on later data.

For the numerical screen we require at least {self.cfg['min_eval_days']} evaluation days and {pct(self.cfg['min_matched_coverage'],0)} matched coverage, a {pct(self.cfg['minimum_relative_gain'],0)} gain over the strongest simpler model, a positive lower bound against the preselected baseline, peak MAE within {pct(self.cfg['peak_mae_tolerance'],0)} of the reference, interval coverage within {num(100*self.cfg['coverage_tolerance'],0)} percentage points of target, width no more than {pct(self.cfg['interval_width_tolerance'],0)} larger, recall of at least {pct(self.cfg['minimum_event_recall'],0)} and a false-positive rate at most {pct(self.cfg['max_false_positive_rate'],0)}. Paired comparisons use {self.cfg['bootstrap_draws']} seven-day block resamples.

**Decision.** Retain AEMO, keep the physical paths for scenarios and continue recording new vintages. Before another selection exercise, collect diverse seasons of forward demand pairs and independent, representative meter or aggregator observations. First check the evening no-battery load and VPP availability against those observations. Any revised model needs a new, predeclared evaluation period."""
        )

    def sources(self):
        self.section(7, "Sources, files and reproduction")
        self.add(
            """- AEMO provides [operational demand](https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/operational-demand-data), the [half-hour archives](https://nemweb.com.au/Reports/ARCHIVE/Operational_Demand/), [rooftop PV](https://nemweb.com.au/Reports/ARCHIVE/ROOFTOP_PV/), [pre-dispatch reports](https://nemweb.com.au/Reports/CURRENT/PredispatchIS_Reports/) and [monthly price tables](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/). The cached v2 market panel supplies historical prices, rooftop and weather for the conditional state and resolution checks.
- AEMO’s [Q2 2026 study, pp. 11–12](https://www.aemo.com.au/-/media/files/major-publications/qed/2026/qed-q2-2026.pdf#page=11) and [Q3 2026 study, p. 13](https://www.aemo.com.au/-/media/files/major-publications/qed/2026/qed-q3-2026.pdf#page=13) provide distinct household references. No household microdata were available to match their samples exactly.
- [Clean Energy Regulator postcode data](https://cer.gov.au/markets/reports-and-data/small-scale-installation-postcode-data) supply month-specific additions. Geography uses a postcode approximation, with ACT in NSW. Earlier installations are inherited from the frozen reconciled fleet.
- ECMWF IFS temperature forecasts were obtained through [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api). Weather data attribution goes to ECMWF and Open-Meteo under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The experiment converts timestamps to NEM time and interpolates to half-hours. The source service has separate usage terms.
- The [Solar Sharer Offer](https://www.energymadeeasy.gov.au/hot-topics/solar-sharer-offer-what-you-need-to-know) and [Victorian Midday Power Saver](https://www.energy.vic.gov.au/households/save-energy-and-money/victorian-midday-power-saver) describe the optional windows and allowances. Regional take-up, reserve, availability, tariff costs and other behavioural inputs are assumptions.
"""
        )
        self.add(
            """The evidence archive contains the error tables, paired uncertainty, seasonal and delivery-period cuts, demand and price events, diagnostic residuals, stock revisions, scenario shifts and an example forecast with its source runs. It includes file hashes. Large source archives, individual fitted coefficients and prediction panels stay in the local research store.

Run `python -m btm_battery_v3 report` from the repository root to assemble the current validated evidence. For a presentation-only rebuild from the frozen compact files, use `python -m btm_battery_v3.report --render-only`. The local `verify` command checks the model store as well as the report."""
        )
        self.parts.append(
            "[Evidence ZIP](evidence.zip) · [Input and output hashes](manifest.json) · [Execution guide](../../btm_battery_v3/README.md) · [Latest regional example](evidence/latest_issue.csv)"
        )
        payload = base64.b64encode((self.output / "evidence.zip").read_bytes()).decode(
            "ascii"
        )
        csv = base64.b64encode(
            (self.output / "evidence/latest_issue.csv").read_bytes()
        ).decode("ascii")
        self.html.append(
            '<div class="downloads"><a download="btm-v3-evidence.zip" href="data:application/zip;base64,'
            + payload
            + '">Download all evidence</a><a download="btm-v3-issue.csv" href="data:text/csv;base64,'
            + csv
            + '">Download the forecast example</a></div></section>'
        )
        self.html.append(
            f"<footer>BTM battery research v3 &nbsp;·&nbsp; Built {day(now())} &nbsp;·&nbsp; Fixed NEM time (UTC+10) &nbsp;·&nbsp; Research only</footer>"
        )

    def render(self):
        self.intro()
        self.demand()
        self.issue()
        self.households()
        self.events()
        self.physics()
        self.method()
        self.sources()
        page = render_page(TITLE, "\n".join(self.html))
        return "\n\n".join(self.parts) + "\n", page


def generator_files():
    folder = Path(__file__).parent
    return {
        k: hash_file(folder / k)
        for k in (
            "report.py",
            "charts.py",
            "evidence.py",
            "theme/report.css",
            "theme/report_theme.py",
        )
    }


def render(output=OUTPUT):
    output = Path(output)
    dest, index = checked_evidence(output)
    pack(output)
    doc = Brief(output)
    text, page = doc.render()
    atomic(output / "REPORT.md", text.encode())
    atomic(output / "index.html", page.encode())
    if checked_evidence(output)[1] != index:
        raise ValueError("Evidence changed while rendering")
    files = ["REPORT.md", "index.html", "evidence.zip", "evidence.json"]
    m = dict(
        report=TITLE,
        classification="research only",
        built_nem=now(),
        theme="editorial-html-report/1.0",
        annual_cutoff=doc.facts["sample_end"],
        forward_checked=doc.facts["forward"]["last_cutoff"],
        runtime=doc.facts["runtime"],
        model_runs=doc.facts["output_manifests"],
        evidence_count=len(index),
        data_inputs="evidence.json",
        generator=generator_files(),
        original_input_ids=doc.facts["source_manifest"],
        outputs={k: hash_file(output / k) for k in files},
        rebuild="python -m btm_battery_v3.report --render-only",
    )
    save(output / "manifest.json", m)
    return output / "index.html"


def build(root=DEFAULT, output=OUTPUT):
    with stage(Path(root), "report") as result:
        collect(root, output)
        path = render(output)
        from .verify import verify_report

        result.update(verify_report(output))
        return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-only", action="store_true")
    print(render() if parser.parse_args().render_only else build())
