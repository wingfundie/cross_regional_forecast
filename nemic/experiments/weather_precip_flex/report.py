"""Render the weather study exclusively from cached phase result files."""

from datetime import datetime, timezone
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import markdown
import numpy as np
import pandas as pd
import plotly
from plotly.offline import get_plotlyjs
from plotly.utils import PlotlyJSONEncoder

from . import report_theme as theme

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "data/weather_precip_flex/results"
OUTPUT = ROOT / "reports/weather_precip_flex"
PHASES = (
    "phase1_events_and_trends",
    "phase2_flex_models",
    "phase3_fragility_models",
    "phase4_nem_bridge",
)
MODELS = {"ecmwf_ifs025": "ECMWF", "gfs_seamless": "GFS", "icon_seamless": "ICON"}
REGIMES = {"convective": "Convective", "coupled_shift": "Frontal shift"}
TARGETS = {
    "bust_era5_3c": "All busts",
    "precip_bust_3c": "Rain",
    "precip_timing_bust_3c": "Timing",
    "rerate_3c": "D0",
}
NAV = {
    "data": "Coverage",
    "events": "Event census",
    "flex": "Temperature",
    "risk": "Early warning",
    "nem": "NEM demand",
    "methods": "Methods",
    "evidence": "Downloads",
}
LIMITS = [
    "Research only. Previous-run offsets may combine model runs. Historical publication and receipt times are unverified.",
    "ERA5 is reanalysis. Airport weather codes cannot establish local gauge amounts or exact rain onset.",
    "Deterministic model disagreement is a proxy for uncertainty. The study has no full ensemble distribution.",
    "AEMO forecast archives cover parts of 2026 only. Cloud coefficients combine solar and other weather associations.",
]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Cache:
    def __init__(self, root):
        self.root = root
        self.sources, self.expected, self.phases = {}, {}, []
        for name in PHASES:
            path = root / (name + ".json")
            raw = path.read_bytes()
            self.sources[path.name] = sha256(raw).hexdigest()
            data = json.loads(raw)
            self.phases.append(data)
            for file, item in data.get("csv_sha256", data.get("outputs", {})).items():
                self.expected[file] = item if isinstance(item, str) else item["sha256"]
        panels = self.phases[0]["panels"]
        for phase in self.phases[1:]:
            for name, info in phase["inputs"].items():
                key = Path(name).stem
                if key in panels and panels[key]["sha256"] != info["sha256"]:
                    raise ValueError(f"Conflicting phase inputs for {key}")
        self.evidence = {}

    def read(self, name):
        from io import BytesIO

        file = name + ".csv"
        raw = (self.root / file).read_bytes()
        if sha256(raw).hexdigest() != self.expected[file]:
            raise ValueError(f"SHA256 mismatch for {file}")
        self.sources[file] = self.expected[file]
        return pd.read_csv(BytesIO(raw))

    def save(self, name, frame, label):
        if frame.empty:
            raise ValueError(f"No evidence for {name}")
        self.evidence[name + ".csv"] = (frame, label)
        return frame


def table(headers, rows):
    def line(row):
        return "| " + " | ".join("—" if pd.isna(v) else str(v) for v in row) + " |"

    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(row) for row in rows)])


def trace(name, x, y, kind="bar", **kwargs):
    return dict(type=kind, name=name, x=list(x), y=list(y), **kwargs)


def ci(values, low, high):
    return dict(
        type="data",
        symmetric=False,
        array=list(high - values),
        arrayminus=list(values - low),
        thickness=1.4,
    )


def view(unit, traces, **layout):
    return dict(unit=unit, traces=traces, layout=layout)


def event_section(c):
    trend = c.read("phase1_trends").query("condition=='elev_p85' and lead=='all' and window=='last12'")
    wet = trend.query("target=='era5' and state!='all'").set_index("state")
    timing = trend.query("target=='timing' and state=='all'").set_index("model")
    c.save("trends", trend, "Elevated forecasts · prior and recent rates")
    annual = c.save(
        "matched_years",
        c.read("phase1_matched_years").query(
            "condition=='elev_p85' and target=='era5' and lead=='all' and state!='all'"
        ),
        "Matched calendar windows",
    )
    odds = c.save(
        "controlled_odds",
        c.read("phase1_regressions").query(
            "condition=='elev_p85' and lead=='all' and window=='last12' and target=='era5' and response=='wet_event' and spec=='B' and state!='all'"
        ),
        "Adjusted log odds and weekly refits",
    ).set_index("state")
    matched = c.save(
        "matched_metros",
        c.read("phase1_agreement").query("condition=='elev_p85' and window=='last12' and lead=='all'"),
        "Same-site and lead timing changes",
    )
    joint = matched[matched.state == "all"].iloc[0]
    breaks = c.save(
        "breaks",
        c.read("phase1_pettitt").query("condition=='elev_p85' and target=='era5' and lead=='all'"),
        "Pettitt change-point tests",
    )
    ratios = np.exp(odds[["coef", "refit_lo", "refit_hi"]])
    views = {
        "Prior and recent": view(
            "Wet busts per 100 elevated forecasts",
            [trace(k.title(), wet.index, wet[k + "_wet_rate"] * 100) for k in ("prior", "recent")],
        ),
        "1 Sep – 15 Dec each year": view(
            "Wet busts per 100 elevated forecasts",
            [trace(s, g.year.astype(str), 100 * g.wet_rate) for s, g in annual.groupby("state")],
        ),
        "Adjusted odds": view(
            "Odds ratio · weekly refit 95% CI",
            [
                trace(
                    "Spec B",
                    ratios.index,
                    ratios.coef,
                    "scatter",
                    mode="markers",
                    marker={"size": 12},
                    error_y=ci(ratios.coef, ratios.refit_lo, ratios.refit_hi),
                )
            ],
            shapes=[
                dict(
                    type="line",
                    xref="paper",
                    x0=0,
                    x1=1,
                    y0=1,
                    y1=1,
                    line=dict(dash="dot", color="#657385"),
                )
            ],
        ),
        "Timing reratings": view(
            "Strict reratings per 100 elevated forecasts",
            [
                trace(k.title(), timing.index.map(MODELS), timing[k + "_wet_rate"] * 100)
                for k in ("prior", "recent")
            ],
        ),
    }
    a = c.save(
        "mechanisms",
        c.read("phase1_taxonomy").query("condition=='elev_p85' and target in ['d0','era5']"),
        "Attribution by model, lead and state",
    )
    counts = a.groupby("target").sum(numeric_only=True)
    labels = ["Shift / new", "Other rain", "Cloud / wind", "Other"]
    reasons = counts[
        [
            "precip_higher_shifted_or_new_peak",
            "precip_higher_other_timing",
            "cloud_or_dry_wind_shift",
            "other_thermal_synoptic",
        ]
    ]
    m = c.save(
        "airports",
        c.read("phase1_metar").query("panel=='common' and condition=='all'"),
        "Airport temperature and rain checks",
    ).set_index("station")
    pooled = m.loc["all"]
    views2 = {
        "Mechanism shares": view(
            "Share of classified cases (%)",
            [
                trace(label, labels, 100 * reasons.loc[k] / reasons.loc[k].sum())
                for k, label in [("d0", "D0 revision"), ("era5", "ERA5 bust")]
            ],
        ),
        "Airport checks": view(
            "ERA5 vs airport error correlation",
            [
                trace(
                    "Airports",
                    100 * m.rain_share,
                    m.wet_corr,
                    "scatter",
                    mode="markers+text",
                    text=m.index.tolist(),
                    textposition=["bottom center" if k == "all" else "top center" for k in m.index],
                    marker=dict(size=10),
                )
            ],
            xaxis=dict(type="linear", title=dict(text="Wet cases with rain codes (%)"), range=[70, 105]),
            yaxis=dict(range=[0, 1.1]),
        ),
    }
    cases = c.save("recent_cases", c.read("phase1_recent_cases"), "Recent extreme revisions and errors")
    recent = cases.valid_date_aest.max()[:4]
    top = cases[cases.valid_date_aest.str.startswith(recent)].nsmallest(5, "delta")
    body = f"""The long GFS series measures a **rain-associated miss**. The forecast must reach the site's 85th percentile (P85) within a 31-day seasonal window, ERA5 Tmax must finish at least 3°C lower, and ERA5 must record at least 1 mm during 08–16. Before the common panel, only forecast temperature is available. A wet outcome alone cannot identify a forecast timing error.

The latest twelve months start on 16 December 2025. Earlier observations form the reference. Each site and lead counts separately. The annual comparison holds the calendar window fixed to reduce seasonal distortion.

{table(["State","Prior wet / n","Recent wet / n","Change (pp)","95% CI (pp)","Adjusted OR [95% CI]"],(
[s,f"{v.prior_wet_events} / {v.prior_n}",f"{v.recent_wet_events} / {v.recent_n}",f"{100*v.wet_event_diff:+.2f}",f"{100*v.wet_event_lo:+.2f} to {100*v.wet_event_hi:+.2f}",f"{ratios.at[s,'coef']:.2f} [{ratios.at[s,'refit_lo']:.2f}, {ratios.at[s,'refit_hi']:.2f}]"] for s,v in zip(wet.index,wet.itertuples())))}

[[1]]

The adjusted logit controls for seasonality, site, realised specific humidity and dewpoint, plus lagged SOI and AAO. Each odds interval includes one. Victoria warrants monitoring, but the data do not establish a structural break. Full-period P85 here is descriptive. A separate Pettitt test of rolling three-month rates permutes counts within each calendar month. State p-values range from {breaks[breaks.state!="all"].p.min():.3f} to {breaks[breaks.state!="all"].p.max():.3f}.

### What changed between forecasts?

For D1–D3 the comparison ends at D0. For D5 the trend test ends at D1. Strict timing requires at least 1 mm extra peak rain with onset at least two hours earlier or a newly wet peak (previously under 0.5 mm, now at least 1 mm). The model samples differ because ICON covers metros only.

{table(["Model","Prior n","Prior rate","Recent n","Recent rate","Change [95% CI], pp"],([MODELS[k],v.prior_n,f"{v.prior_wet_rate:.2%}",v.recent_n,f"{v.recent_wet_rate:.2%}",f"{v.wet_event_diff*100:+.2f} [{v.wet_event_lo*100:+.2f}, {v.wet_event_hi*100:+.2f}]"] for k,v in zip(timing.index,timing.itertuples())))}

Restricting all three providers to the same elevated metro forecasts leaves {joint.prior_n} earlier and {joint.recent_n} recent cases. Changes are {", ".join(f"{label} {100*joint[key+'_diff']:+.2f} pp" for key,label in MODELS.items())}. The directions differ and all three paired intervals span zero.

### Attribution and independent checks

The census below uses D0 for every lead. After strict timing, the rule assigns other increases of at least 1 mm in the peak or 2 mm in the day, then cooling from cloud, radiation or wind, then residual thermal or synoptic changes. ICON has cloud alone for the third category. This ordering assigns one explanation per complete case.

{table(["Comparison",*labels,"Missing"],([name,*reasons.loc[k],counts.at[k,"unavailable"]] for k,name in [("d0","D0 revision"),("era5","ERA5 bust")]))}

[[2]]

Across all temperatures on the common panel, airports reported rain, drizzle or thunderstorms in **{pooled.rain_hits:.0f} of {pooled.rain_n:.0f}** wet busts ({pooled.rain_share:.1%}). Signed Tmax errors correlate at **r = {pooled.wet_corr:.3f}** in that subset. Both errors share the original forecast. The airport observations check direction and rain occurrence, with repeated leads per storm.

### Largest shifted or newly wet cases in {recent}

{table(["AEST date","Site","Model","Comparison","ΔT °C","D0 °C","ERA5 °C","Peak rain mm, before → after"],([v.valid_date_aest,v.site,MODELS[v.model],f"D{v.lead_days} → {v.target.upper()}",f"{v.delta:+.1f}",v.d0_tmax_c,v.era5_tmax_c,f"{v.precip_peak_mm:g} → {v.target_precip_peak_mm:g}"] for v in top.itertuples()))}

The largest changes explain why individual storms stand out. Compare D0 with ERA5 before interpreting a downward forecast revision as a realised miss. The case ranking includes all temperatures."""
    return body, views, views2, wet


def flex_section(c):
    grid = (
        c.read("phase2_flex_surface_grid").query("target=='delta_era5_c' and arrival!='No Rain'").copy()
    )
    grid["fit"] = grid.estimator.str[:2]
    dims = ["fit", "state", "heat", "regime", "wbd_peak_mean", "onset_rel_peak_hr", "precip_peak_mm"]
    surface = c.save(
        "surfaces",
        grid.groupby(dims, as_index=False)[["q10", "q50"]].mean(),
        "Mean conditional quantiles by scenario",
    )
    views = {}
    for (fit, state, heat, regime, wbd), g in surface.groupby(dims[:5], sort=False):
        if fit == "M2" and regime == "coupled_shift":
            continue
        for q in ("q50", "q10"):
            m = g.pivot(index="precip_peak_mm", columns="onset_rel_peak_hr", values=q)
            label = f"{state} · {q} · {heat} {wbd}° · {REGIMES[regime]} · {fit}"
            views[label] = view(
                "Peak rain (mm)",
                [
                    dict(
                        type="heatmap",
                        x=[f"{int(v):+d}" if v else "0" for v in m.columns],
                        y=m.index.astype(str).tolist(),
                        z=m.values.tolist(),
                        colorscale=[[0, "#15345d"], [0.5, "#398caa"], [0.85, "#d6ece9"], [1, "#fff2cf"]],
                        zmin=surface[["q10", "q50"]].min().min(),
                        zmax=surface[["q10", "q50"]].max().max(),
                        texttemplate="%{z:.1f}",
                        textfont=dict(size=12),
                        hovertemplate="%{x} h · %{y} mm<br>ΔT %{z:.2f}°C<extra></extra>",
                        showscale=False,  # Each cell already reports its signed temperature change.
                    )
                ],
                xaxis=dict(type="category", title=dict(text="Hours from forecast peak")),
                yaxis=dict(type="category"),
            )
    views = dict(
        sorted(views.items(), key=lambda pair: ("M3" not in pair[0], "q50" not in pair[0], pair[0]))
    )
    dose = (
        surface.query("precip_peak_mm==8")
        .groupby(["fit", "heat", "regime", "onset_rel_peak_hr"])
        .q50.mean()
    )
    dry = dose["M2", "dry", "convective"]
    humid = dose["M2", "humid", "convective"]
    shift = dry[2] - dry[-4]
    wind = [
        dose["M3", h, "convective", -4] - dose["M3", h, "coupled_shift", -4] for h in ["humid", "dry"]
    ]
    scores = c.save(
        "holdout",
        c.read("phase2_oos_scores").query(
            "condition=='elev_p85_frozen' and scope=='pooled' and split=='test' and provider=='all' and subset=='all' and verification=='delta_era5_c'"
        ),
        "Conditional holdout scores by state and lead",
    )
    overall = scores.query("state=='all' and lead_days==0")
    skill = overall[overall.estimator.str.startswith("M3")].set_index("quantile").pinball_skill
    profiles = c.save("profiles", c.read("phase2_stylized_hourly_profiles"), "Hourly scenario paths")
    paths = {}
    for (city, reg), g in profiles.groupby(["city", "regime"], sort=False):
        base = g.drop_duplicates("hour_aest")
        lines = [
            trace(
                "Dry",
                base.hour_aest,
                base.baseline_c,
                "scatter",
                mode="lines",
                line=dict(color="#344257", dash="dot"),
            )
        ]
        for onset, z in g.groupby("onset_hr"):
            lines.append(trace(f"{onset:02d}:00", z.hour_aest, z.flexed_c, "scatter", mode="lines"))
        paths[f"{city} · {REGIMES[reg]}"] = view(
            "Temperature (°C)", lines, xaxis=dict(title="Hour ending · AEST", type="linear", dtick=2)
        )
    for (state, q), g in scores.query("state!='all' and lead_days>0 and quantile in [0.1,0.5]").groupby(
        ["state", "quantile"]
    ):
        paths[f"Holdout skill · {state} · q{int(q*100)}"] = view(
            "Pinball skill vs B0 (%)",
            [
                trace(k[:2], ["D" + str(v) for v in z.lead_days], 100 * z.pinball_skill)
                for k, z in g.groupby("estimator")
                if not k.startswith("M1")
            ],
        )
    hourly = (
        c.save("hourly_errors", c.read("phase2_hourly_truncation"), "Hourly validation errors")
        .query("state=='all' and regime=='all' and subset=='all_peak_rain'")
        .set_index("method")
    )
    train, start, end = c.phases[1]["splits"]["test"]
    full = overall.query("quantile==0.5")
    verdict = (
        f"Earlier rain cuts off daytime heating. M3 reduces median pinball loss by {skill[.5]:.1%} and q10 loss by {skill[.1]:.2%} against the training baseline. "
        f"In dry air, moving 8 mm from two hours after the peak to four hours before it deepens M2 cooling by {shift:.2f}°C."
    )
    body = f"""Wet-bulb depression (WBD) is the gap between air and wet-bulb temperature. A larger gap leaves more room for evaporative cooling. Earlier cloud can suppress solar heating before rain arrives. Wind can then replace the warm air mass. Late rain may cool the evening while leaving the day's maximum intact.

The grid starts from a dry 35°C forecast peaking at 15:00. M2 uses precipitation and thermodynamics. M3 adds wind and shortwave changes. Each cell averages fitted quantiles equally over coastal and inland sites, models and leads. The surface holds the radiation shock at zero. The +2 and +4 hour columns move an effective dose outside its fitted 08–16 window and are extrapolations.

[[3]]

### What changes at 8 mm?

* **Timing.** For dry air (WBD 12°C), M2 median ΔT changes from {dry[2]:+.2f}°C at 17:00 to {dry[-4]:+.2f}°C at 11:00.
* **Humidity.** Against WBD 5°C, the dry M2 surface cools an additional {humid[-4]-dry[-4]:.2f}°C at 11:00 and {humid[-6]-dry[-6]:.2f}°C at 09:00.
* **Wind.** At 11:00 the M3 frontal proxy adds {wind[0]:.2f}°C in humid air and {wind[1]:.2f}°C in dry air. This paired contrast changes the cooling-wind fraction by 0.5. M2 and M3 estimate separate responses. Adding effects across fits would double-count cooling.

### Does the curve improve the forecast?

Three expanding validation folds precede training through {train}. The final {start} to {end} holdout follows a seven-day purge. Selection uses a frozen seasonal P85. The benchmark B0 uses unconditional training quantiles by state and lead. M1 fits splines. M2 and M3 constrain the direction of the response and sort predicted quantiles within each row. Skill is one minus the ratio of matched pinball losses.

{table(["Fit","Cases","Median loss °C","Median skill","q10 skill","q05–50 coverage","Width °C"],([v.estimator[:2],v.n,f"{v.pinball_loss:.3f}",f"{v.pinball_skill:.1%}",f"{overall.loc[(overall.estimator==v.estimator)&(overall['quantile']==.1),'pinball_skill'].item():.2%}",f"{v.coverage_q05_q50:.1%}",f"{v.width_q05_q50_c:.2f}"] for v in full.itertuples()))}

The q05–50 band has nominal coverage of 45%. These are conditional errors given realised weather shocks. They measure how to translate a scenario into temperature, leaving the chance of that scenario to the next section.

[[4]]

The hourly model fits pre-onset cloud suppression and a saturating post-onset response. On {hourly.at['raw','n_cases']} rainy cases over {hourly.at['raw','n_dates']} dates it lowers 12–18 hourly MAE from {hourly.at['raw','peak_mae_c']:.2f} to {hourly.at['relaxation','peak_mae_c']:.2f}°C. A flat adjustment still has lower Tmax MAE ({hourly.at['flat_shift','tmax_mae_c']:.2f} vs {hourly.at['relaxation','tmax_mae_c']:.2f}°C). The shape matters more for hourly load than for estimating a single maximum."""
    return body, views, paths, verdict, skill[0.5]


def risk_section(c):
    def pooled(name):
        return (
            c.read("phase3_" + name)
            .query("panel=='common' and condition=='elev_p85_prior' and fold=='all' and state=='all'")
            .copy()
        )

    scores = c.save(
        "classification",
        pooled("classification_scores"),
        "Out-of-sample classification and paired intervals",
    )
    scores = scores.assign(fit=scores.method.str[:2])
    mean = scores.groupby(["target", "fit"]).pr_auc.mean().unstack().loc[list(TARGETS)]
    m1 = scores.query("fit=='M1'")
    general = m1.query("target=='bust_era5_3c'")
    gfs = general.query("model=='gfs_seamless'")
    q = c.save("quantiles", pooled("quantile_scores"), "Ex-ante quantile scores")
    qskill = q[q.method.str.startswith("M1")].groupby("target").pinball_skill.mean()
    ab = c.save(
        "ablation",
        pooled("feature_ablation").query("target=='bust_era5_3c'"),
        "Cumulative feature group changes",
    )
    bins = pooled("reliability_bins").query("target=='bust_era5_3c' and n>0")
    bins = c.save(
        "reliability",
        bins[bins.method.str.startswith("M1")].copy(),
        "Reliability bins by provider and lead",
    )
    b = (
        bins.assign(total=bins.n * bins.mean_probability)
        .groupby("bin_lo")[["total", "events", "n"]]
        .sum()
    )
    imp = c.save(
        "importance",
        c.read("phase3_feature_importance").query(
            "panel=='common' and condition=='elev_p85_prior' and target=='bust_era5_3c' and stage!='climate' and kind=='feature'"
        ),
        "LightGBM permutation checks",
    )
    heat = imp[imp.name == "tmax_minus_p85_prior"]
    steps = ["ring", "spread", "drift", "climate"]
    change = ab.groupby(["stage", "method"]).increment_pr_auc.mean().unstack().loc[steps]
    views = {
        "Benchmark ladder": view(
            "Average precision (PR-AUC)",
            [
                trace(name, list(TARGETS.values()), mean[k])
                for k, name in zip(
                    ["B1", "B2", "M1", "M2"], ["B1 Rain", "B2 Models", "M1 Logit", "M2 Trees"]
                )
            ],
        ),
        "Feature additions": view(
            "Change in average precision",
            [trace(k[:2], [s.title() for s in steps], change[k]) for k in change],
        ),
        "M1 calibration": view(
            "Observed frequency (%)",
            [
                trace("Ideal", [0, 100], [0, 100], "scatter", mode="lines", line=dict(dash="dot")),
                trace(
                    "M1",
                    100 * b.total / b.n,
                    100 * b.events / b.n,
                    "scatter",
                    mode="markers+lines",
                    customdata=list(b.n),
                    hovertemplate="Forecast %{x:.1f}%<br>Observed %{y:.1f}%<br>n = %{customdata}<extra></extra>",
                ),
            ],
            xaxis=dict(title=dict(text="Mean probability (%)"), type="linear", range=[0, 100]),
            yaxis=dict(range=[0, 100]),
        ),
    }
    ap = general.pr_auc.mean()
    verdict = (
        f"General ≥3°C misses are predictable in archive replay. Logistic regression averages {ap:.3f} PR-AUC. "
        f"GFS reaches {gfs.pr_auc.min():.2f}–{gfs.pr_auc.max():.2f} with {gfs.top10_precision.min():.0%}–{gfs.top10_precision.max():.0%} top-decile precision. "
        "Strict timing and D0 revisions rarely show a reliable gain over raw model disagreement."
    )
    body = f"""This replay uses only nominally available features. Each model and lead has its own expanding fit with seven clear days before evaluation. P85 uses years before the proxy issue year. The common sample spans {len(c.phases[2]['folds']['common'])} evaluation folds. A row represents a forecast, so the same weather system may contribute multiple errors.

B1 uses forecast rain and cloud. B2 uses the model minimum relative to the forecast, the spread and maximum peak rain. M1 is regularised logistic regression. M2 is LightGBM with a separate training-period calibration step. Climate variables enter a sensitivity test only. The table gives equal weight to each model × lead cell after pooling its evaluation folds. PR-AUC uses average precision.

{table(["Outcome","Events / rows","B1","B2","M1","M2","Clear M1 gains vs B2"],(
[TARGETS[t],f"{z.events.sum()} / {z.n.sum()}",*[f"{mean.at[t,k]:.3f}" for k in ["B1","B2","M1","M2"]],f"{(z.delta_pr_auc_lo>0).sum()} / {len(z)}"] for t in TARGETS for z in [m1[m1.target==t]]))}

[[5]]

A clear gain requires a positive lower bound on the paired 95% interval for M1 minus B2. The rain target includes both precipitation categories. Strict timing uses only the first. D0 includes every lead. Positive average differences can coexist with weak evidence at individual leads.

Adding model disagreement lifts M1 average precision by {change.loc["spread"].filter(like="M1").item():+.3f} after the available local and ring features. Ring and drift omit D5. In a separate tree permutation check, removing information about heat above seasonal P85 costs {heat.importance.mean():.3f} on average across {len(heat)} reported cells. Correlated inputs limit interpretation of these rankings.

### General misses by provider and lead

{table(["Provider","Lead","Cases","Event rate","PR-AUC","Precision¹","Recall¹","False alerts¹","ECE (pp)"],([MODELS[v.model],f"D{v.lead_days}",v.n,f"{v.rate:.1%}",f"{v.pr_auc:.3f}",f"{v.top10_precision:.1%}",f"{v.top10_recall:.1%}",f"{v.top10_false_alerts:g}",f"{100*v.ece:.1f}"] for v in general.itertuples()))}

¹ Highest-ranked tenth within each replay, with fractional ties. A live alert threshold would need separate tuning. Expected calibration error (ECE) averages **{general.ece.mean()*100:.1f} percentage points** across cells. The reliability view instead pools counts within probability bins, so large cells contribute more.

Using the same forecast information, M1 linear quantile regression improves pinball loss by **{qskill['q10']:.1%} at q10** and **{qskill['q25']:.1%} at q25** against unconditional training quantiles. These scores concern the full temperature error distribution. They do not certify the timing of a storm."""
    return body, views, verdict, ap


def nem_section(c):
    phase = c.phases[3]
    matrix = c.save("mw_scenarios", c.read("phase4_mw_flex_matrix"), "Thermal and cloud components")
    focus = matrix.query("start_c==32 and end_c==27")
    dry, storm, evening = [
        focus[(focus.window == w) & (focus.scenario == s)].set_index("region").sort_index()
        for w, s in [("afternoon", "dry"), ("afternoon", "storm"), ("evening", "dry")]
    ]
    offset = storm.cloud_mw / -storm.thermal_mw
    views = {
        "32°C → 27°C": view(
            "Change in operational load (MW)",
            [
                trace(label, d.index, d.net_mw)
                for label, d in [("Dry PM", dry), ("Storm PM", storm), ("Evening", evening)]
            ],
        )
    }
    wash = c.save("washouts", pd.DataFrame(phase["washouts"]), "Realised peaks and weekly intervals")
    wash = wash[wash.outcome.isin(["Hot Forecast Verified", "Precip-Timing Bust"])]
    for field, title, unit in [
        ("median_peak_mw", "Realised demand", "Median peak (MW)"),
        ("median_peak_rrp", "Realised prices", "Median peak RRP ($/MWh)"),
    ]:
        views[title] = view(
            unit,
            [
                trace(
                    "Hot verified" if name.startswith("Hot") else "Rain bust",
                    g.region,
                    g[field],
                    error_y=ci(g[field], g[field + "_lo95"], g[field + "_hi95"]),
                )
                for name, g in wash.groupby("outcome")
            ],
        )
    model = c.save(
        "demand_response", pd.DataFrame(phase["sensitivity"]), "Regional load sensitivity and benchmarks"
    ).query("composite=='optimized'")
    pdx = c.save(
        "predispatch", pd.DataFrame(phase["predispatch"]), "Predispatch revisions by weather cohort"
    ).query("subset=='era5_precip_bust'")
    pas = c.save("stpasa", pd.DataFrame(phase["stpasa"]), "ST PASA vintage comparisons").query(
        "lead_days==3 and subset=='era5_precip_bust'"
    )
    audit = pdx.merge(pas, on=["region", "window"], suffixes=("_pd", "_st"), validate="1:1")
    verdict = (
        f"For a 32°C to 27°C change, afternoon cloud offsets {offset.min():.1%}–{offset.max():.1%} of the thermal load reduction. "
        f"With no evening solar shock, demand falls by {abs(evening.net_mw.max()):,.0f}–{abs(evening.net_mw.min()):,.0f} MW. "
        "Both AEMO archives show upward mean afternoon revisions on rain busts in the full afternoon window."
    )

    def interval(row, key):
        return f"{row[key]:,.0f} [{row[key+'_lo95']:,.0f}, {row[key+'_hi95']:,.0f}]"

    body = f"""### The storm-cloud rooftop PV paradox

A cooler afternoon reduces air-conditioning demand. Storm cloud can cut rooftop generation, leaving the grid to supply more of the remaining load. A one-for-one conversion from temperature to net demand misses that second term.

The regional ridge model holds calendar and dewpoint fixed. At 32°C → 27°C the storm scenario reduces shortwave radiation by {abs(storm.shortwave_delta_w_m2.iloc[0])} W/m² in (12,16]. The (17,20] scenario imposes no solar change. The implied offset is cloud MW divided by the magnitude of thermal MW. This is a sensitivity calculation. The solar coefficient also absorbs correlated weather and does not isolate metered PV.

{table(["Region","Dry PM MW","Cloud MW","Offset","Storm PM MW","Evening MW"],([k,f"{dry.at[k,'net_mw']:,.0f}",f"{storm.at[k,'cloud_mw']:+,.0f}",f"{offset[k]:.1%}",f"{storm.at[k,'net_mw']:,.0f}",f"{evening.at[k,'net_mw']:,.0f}"] for k in dry.index))}

[[6]]

### Realised warm-season peaks

Each October–March region-day uses the D2 or D3 GFS or ECMWF forecast nearest the eligible median, after applying either P85 or 30°C. Verified days finish less than 1.5°C below forecast or warmer. Rain busts include both rain mechanisms. The table gives medians of independent (12,20] peak demand and regional reference price (RRP), with weekly 95% bootstrap intervals. Prices may peak in a different half hour.

{table(["Region","Outcome","Days / priced","Peak MW [95% CI]","Peak $/MWh [95% CI]"],([v.region,"Verified" if v.outcome.startswith("Hot") else "Rain bust",f"{v.n_days} / {v.n_price}",interval(v,"median_peak_mw"),interval(v,"median_peak_rrp")] for _,v in wash.iterrows()))}

Within each region and season-year, the mean peak difference (bust minus verified, weighted by bust days) is {", ".join(v.region+" "+interval(v,"matched_diff_mean_peak_mw")+" MW" for _,v in wash[wash.outcome.str.startswith("Precip")].iterrows())}. The price intervals are wide. Weather, outages and market conditions can move together, so these contrasts cannot establish a causal price effect.

### Holdout demand fit

Temperature weights minimise validation MAE in 2025 on a five-percentage-point grid. The complement of the inland weight applies to the coast. Fits through December 2025 use temperature hinges, moisture, solar radiation, hour, calendar and trend terms. Matched 2026 MAE skill compares with the preceding week and a pre-2026 seasonal median. Realised weather enters every regression.

{table(["Region","Window","Inland","Last test","Hours","MAE MW","vs week","vs seasonal"],([v.region,v.window,f"{v.inland_weight:.0%}",v.last_test[:10],v.n_test,f"{v.mae_mw:,.0f}",f"{v.lag_7d_skill:.1%}",f"{v.seasonal_skill:.1%}"] for v in model.itertuples()))}

### AEMO revisions on ERA5 rain busts

The pilot selects days with a qualifying D2 or D3 miss before summarising demand forecasts. Each snapshot is one complete report. Predispatch compares late minus early peaks. The full afternoon is a proxy using leads to the first interval end (23.75–24 hours and 1–4 hours). Evening uses 24–36 and 1–4 hours across all intervals. ST PASA compares D1 minus D3 DEMAND50. The archive contains **{phase['stpasa_same_day_intervals']} same-day ST PASA intervals**.

{table(["Region","Window","PD n","Mean Δ MW","PD down","ST pairs","ST mean Δ MW","ST actual n"],([v.region,v.window,v.n_pd,f"{v.mean_revision_mw:+.0f}",f"{v.share_revised_down:.0%}",v.n_d1,f"{v.d1_minus_early_mw:+.0f}",v.n_actual_st] for v in audit.itertuples()))}

The sign is sensitive to the delivery window. In the stricter (13,16] Predispatch comparison the mean change is {", ".join(f"{v.region} {v.mean_revision_mw:+.0f} MW" for v in pdx[pdx.window.str.contains("strict")].itertuples())}. Thin samples, unequal forecast horizons and missing actuals preclude an operational ranking. ST PASA DEMAND10 and DEMAND90 are upper and lower scenario envelopes."""
    return body, views, verdict, offset


def coverage(c):
    phase, _, _, market = c.phases
    panels = phase["panels"]
    common = panels["daily_event_panel_2024_2026"]
    sources = [
        ("GFS long · site-days × lead", panels["daily_long_gfs_panel_2021_2026"]),
        ("Multi-model · site-days × lead", common),
        ("Aligned common hours", panels["hourly_aligned_2024_2026"]),
        ("ERA5 hours", market["inputs"]["era5_hourly_2021_2026.parquet"]),
        ("NEM actual half hours", market["inputs"]["nem_actual_demand_30min.parquet"]),
        ("Predispatch", market["inputs"]["nem_predispatch_demand.parquet"]),
        ("ST PASA", market["inputs"]["nem_stpasa_demand.parquet"]),
    ]

    def duration(item):
        return ((pd.Timestamp(item["last"]) - pd.Timestamp(item["first"])).days + 1) / 365.25

    missing = common["missing"]
    sample = c.save("coverage", c.read("phase1_coverage"), "Coverage by lead, state and provider")
    totals = sample.groupby(["panel", "model"]).sum(numeric_only=True, min_count=1)
    return f"""All comparisons use fixed AEST (UTC+10) throughout summer. Open-Meteo previous-run offsets supply forecast histories. ERA5 provides a gridded verification field and IEM METAR reports provide airport checks. The NEM bridge uses local AEMO archives. These tables overlap and use different units of observation. Adding them would count the same weather repeatedly.

{table(["Panel","First AEST date","Last AEST date","Rows","Issue days"],([name,item['first'],item['last'],f"{item['rows']:,}",item.get('issue_days','—')] for name,item in sources))}

The long series spans {duration(sources[0][1]):.1f} years and the common panel spans {duration(common):.2f} years. Sydney and Bankstown, Brisbane and Amberley, Melbourne and Laverton form the coastal and inland pairs. GFS and ECMWF cover both sites. ICON supplies metro temperature, rain and cloud only. The GFS ring samples four cardinal directions about 120 km from each metro at D1–D3. D5 lacks ring and older drift information.

{table(["Panel","Model","Rows","Invalid Tmax","Missing daily rain","No airport Tmax","Missing water column"],([panel,MODELS[model],int(v.rows),int(v.rows-v.valid),"—" if pd.isna(v.precip) else int(v.rows-v.precip),int(v.rows-v.metar),int(v.rows-v.tcwv)] for (panel,model),v in totals.iterrows()))}

Hourly labels retain the supplied time. Rain and radiation refer to the preceding hour. A valid day requires 24 unique temperatures for a 09–20 maximum. Rain onset begins at 06:00 with the first 0.5 mm hour or 1 mm cumulative total. A solar-elevation weighted 08–16 measure gives more weight to rain near midday. Missing readings invalidate the affected window. Dry days have no onset.

The common panel has {missing['precip_peak_mm']:,} missing peak rain values and {missing['ring_precip_peak_max']:,} missing ring maxima. Phase 1 flagged {phase['audit']['negative_precip']:,} negative precipitation values, {phase['audit']['cloud_outside_bounds']:,} out-of-range cloud values and {phase['audit']['era5_supersaturated']:,} supersaturated ERA5 values. Derived variables floor rain at zero, bound cloud to 0–100% and cap dewpoint at air temperature.

NEM half hours require six complete five-minute observations, separately for load and price. Two adjacent half hours form each hourly demand mean. Daylight saving does not shift the windows. The archive endpoints describe available rows, with regional gaps visible in the holdout table. AEMO report creation is a proxy for issue time. Receipt is unavailable.

{table(["Archive","Issue days by month in 2026"],([name,", ".join(f"{k[-2:]} ({n})" for k,n in item["issue_days_by_month"].items())] for name,item in sources[-2:]))}"""


def methods(c):
    return (
        "\n\n".join(LIMITS)
        + f"""

The event models use {c.phases[0]['draws']:,} ISO-week bootstrap draws with full refits for pooled-lead odds. Risk intervals use {c.phases[2]['draws']:,} paired seven-day resamples. NEM comparisons use {c.phases[3]['draws']:,} weekly draws within season. Confidence intervals are exploratory with no multiplicity correction. Sparse tails and overlapping forecast cases limit precision. Regional temperature sensitivity above 34°C has limited support.

### Proposed operational validation

1. **BOM gauges.** Register station ID, coordinates, distance, elevation, instrument and active dates for each site. Retain original interval boundaries, accumulation units, quality flags, trace codes, revisions, publication and first receipt in UTC with file hashes. Australian METAR p01m is zero or unreported here. Keep its weather codes as an independent occurrence check. Build complete interval-ending hourly gauge totals in AEST, flag missing intervals, then repeat the same onset and peak rules. Compare gauge and ERA5 labels on identical complete cases, separately by station and season.
2. **GEFS via Icechunk.** Pin a read-only repository snapshot per retrieval. Store snapshot ID, provider, model version, initialisation, lead, valid time, grid coordinates, member ID, variable, units, publication time, first receipt and checksum. Target the full 31-member GEFS and 51-member ECMWF ENS sets as separate products. Verify expected member IDs per cycle and difference cumulative precipitation within each run and member, handling accumulation resets explicitly. Reject incomplete cycles and preserve prior snapshots.
3. **Replay before promotion.** Gate on both publication and receipt at the issue cutoff. Use one coherent cycle per product across sites. Derive member-wise Tmax, onset relative to peak, rain dose, WBD, shortwave and wind changes before computing event probabilities and quantiles. Freeze a versioned feature contract. Compare the ensemble challenger with B2, persistence, seasonal references and matched AEMO vintages using purged walk-forward splits. Separate selection, calibration, alert tuning and final evaluation. Report lead and seasonal skill, false alerts, precision, recall, coverage, width and sample counts. Feed only out-of-fold weather forecasts to the demand model."""
    )


CHARTS = [
    (
        "Are rain-associated misses more frequent?",
        "Phase 1 · Select calendar windows, odds or model revisions. Odds of one indicate no change.",
        "trends",
    ),
    (
        "What accompanies a sharp fall?",
        "Phase 1 · P85 cases with complete attribution. Airport points use all temperatures. The pooled point includes all four stations.",
        "mechanisms",
    ),
    (
        "How rain timing changes the daily maximum",
        "Phase 2 · Mean ΔTmax in °C. Choose a state, quantile, wet-bulb depression, regime and model. More negative values mean deeper cooling.",
        "surfaces",
    ),
    (
        "When the heating curve breaks",
        "Phase 2 · Synthetic dry day, 8 mm and 30 percentage points more cloud before onset. The 19:00 arrival extrapolates. Choose holdout skill for measured performance. B0 is the zero line.",
        "profiles",
    ),
    (
        "Which risks can be ranked in advance?",
        "Phase 3 · Select average precision, successive additions to the feature set or M1 reliability for general busts.",
        "classification",
    ),
    (
        "How much of the cooling reaches the grid?",
        "Phase 4 · The first view is modelled. Switch to realised group medians for demand and price with weekly 95% intervals.",
        "mw_scenarios",
    ),
]

JS = """
document.querySelectorAll('figure').forEach((figure,i)=>{
    const select=figure.querySelector('select'), plot=figure.querySelector('.plot');
    function draw(){
        const v=panels[i][select.value], extra=v.layout;
        const small=plot.clientWidth<520;
        const axis={gridcolor:'#fff',automargin:true,zerolinecolor:'#91a0b6',tickfont:{size:small?10:12}};
        const layout={
            autosize:true, plot_bgcolor:'#ececf3', paper_bgcolor:'#fff',
            margin:{t:10,r:small?13:32,l:small?53:74,b:55},
            font:{family:'Segoe UI, Arial, sans-serif',size:12,color:'#334459'},
            colorway:['#276a9b','#c48730','#16837c','#805eac','#b04c5e','#687d92'],
            legend:{orientation:'h',x:0,y:1.03,yanchor:'bottom',font:{size:small?10:12}},
            hovermode:'closest',dragmode:false,
            ...extra,
            xaxis:{...axis,type:'category',...extra.xaxis},
            yaxis:{...axis,title:{text:v.unit,font:{size:12}},...extra.yaxis}
        };
        return Plotly.react(plot,structuredClone(v.traces),layout,{responsive:true,displayModeBar:false,scrollZoom:false});
    }
    select.addEventListener('change',draw);
    draw();
});
"""


def chart(i, views):
    title, note, file = CHARTS[i - 1]
    options = "".join(f"<option>{escape(key)}</option>" for key in views)
    controls = (
        f'<label class="view">View<select aria-label="{escape(title)}">{options}</select></label>'
        f'<div class="plot" id="plot-{i}" aria-label="{escape(title)}"></div>'
    )
    return theme.figure_html(controls, f"{i:02}   /   {title}", note, f"evidence/{file}.csv")


def compose(c):
    data = coverage(c)
    events, v1, v2, wet = event_section(c)
    flex, v3, v4, q2, skill = flex_section(c)
    risk, v5, q3, ap = risk_section(c)
    nem, v6, q4, offset = nem_section(c)
    panels = [v1, v2, v3, v4, v5, v6]
    cutoff = c.phases[0]["panels"]["daily_event_panel_2024_2026"]["last"]
    q1 = (
        f"No widespread increase. NSW and Queensland were nearly flat. Victoria rose from {wet.at['VIC','prior_wet_rate']:.1%} to {wet.at['VIC','recent_wet_rate']:.1%}, "
        "but the interval includes no change. Several severe 2026 cases stand out against this mixed record."
    )
    cards = [
        ("Are wet misses becoming more common?", q1),
        ("How does rain lower the maximum?", q2),
        ("Can we see the risk in advance?", q3),
        ("What reaches the NEM?", q4),
    ]
    title = "When rain interrupts the heat"
    accent = "Temperature misses and NEM demand"
    dek = "Rain can stop a hot day warming before its forecast peak. Cloud also cuts rooftop generation, so the largest reduction in grid demand can come later."
    tags = ["Research only", "NSW · QLD · VIC", f"Weather through {cutoff}", "AEST · UTC+10"]
    html = theme.hero("AUSTRALIAN ELECTRICITY   /   WEATHER RESEARCH", title, accent, dek, tags)
    html += "<nav>" + "".join(f'<a href="#{k}">{v}</a>' for k, v in NAV.items()) + "</nav>"
    html += (
        '<div class="metrics">'
        + "".join(
            theme.metric(*item)
            for item in [
                (
                    "Recent wet busts · VIC",
                    f"{wet.at['VIC','recent_wet_rate']:.1%}",
                    "Elevated GFS forecasts",
                ),
                ("Median pinball skill", f"{skill:.1%}", "Conditional M3 vs B0"),
                ("General bust PR-AUC", f"{ap:.3f}", "M1 · archive replay"),
                ("Cloud offset", f"{offset.min():.0%}–{offset.max():.0%}", "Modelled afternoon range"),
            ]
        )
        + "</div>"
    )
    html += (
        '<h2>Executive summary</h2><div class="findings">'
        + "".join(theme.finding(i, *item) for i, item in enumerate(cards, 1))
        + "</div>"
    )
    scope = "A cool bust means the verifying daily maximum falls at least 3°C below forecast. A rerating is a change between forecasts. D1, D2, D3 and D5 denote nominal days ahead. Historical receipt times remain unverified."
    html += f'<p class="callout">{scope}</p><p class="small narrow">Swipe across wide tables to read all columns.</p>'
    md = [
        f"# {title}  \n{accent}",
        dek,
        " · ".join(tags),
        "## Executive summary",
        *(f"### {i}. {k}\n\n{v}" for i, (k, v) in enumerate(cards, 1)),
        scope,
    ]
    links = [
        "The offline HTML includes all plots and data required to display them. Keep the evidence directory alongside the report for downloads. The [build manifest](manifest.json) records checksums and the UTC build time. Rebuild with \x60python scripts/run_weather_precip_flex.py --stage report\x60."
    ]
    links.append(
        "\n".join(
            f"* [{label}](evidence/{name}) ({len(frame):,} rows)"
            for name, (frame, label) in c.evidence.items()
        )
    )
    sections = [
        ("1. Coverage and ground truth", data),
        ("2. Event census and trend tests", events),
        ("3. Rain timing and the daily temperature curve", flex),
        ("4. Advance warning of a cool bust", risk),
        ("5. Demand, rooftop solar and AEMO revisions", nem),
        ("6. Methods, limits and operational next steps", methods(c)),
        ("Evidence and provenance", "\n\n".join(links)),
    ]
    for anchor, (heading, body) in zip(NAV, sections, strict=True):
        part = markdown.markdown(body, extensions=["tables"])
        part = part.replace("<table>", '<div class="table-wrap" tabindex="0"><table>').replace(
            "</table>", "</table></div>"
        )
        for i, views in enumerate(panels, 1):
            marker = f"[[{i}]]"
            if marker in body:
                part = part.replace(f"<p>{marker}</p>", chart(i, views))
                caption, note, file = CHARTS[i - 1]
                body = body.replace(
                    marker,
                    f"**[Figure {i} · {caption}](index.html#plot-{i})**  \n{note} [Data](evidence/{file}.csv)",
                )
        html += f'<section id="{anchor}"><h2>{heading}</h2>{part}</section>'
        md.extend([f"## {heading}", body])
    payload = json.dumps(panels, cls=PlotlyJSONEncoder, ensure_ascii=False).replace("<", r"\u003c")
    html += "<script>const panels=" + payload + ";\n" + JS + "</script>"
    return "\n\n".join(md) + "\n", theme.render_page(title, html), cutoff


class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.figures = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "figure":
            self.figures += 1
        if tag == "a":
            self.links.append(attrs["href"])
        if "src" in attrs or (tag == "link" and not attrs.get("href", "").startswith("data:")):
            raise ValueError(f"External resource in {tag}")


def validate(html, files):
    audit = Audit()
    audit.feed(html)
    audit.close()
    if len(set(audit.ids)) != len(audit.ids) or any("#" + k not in audit.links for k in NAV):
        raise ValueError("Invalid navigation")
    for link in audit.links:
        if not (link[1:] in audit.ids if link.startswith("#") else link in files):
            raise ValueError(f"Broken link {link}")
    if (
        audit.figures != 6
        or get_plotlyjs() not in html
        or any(f"<p>[[{i}]]</p>" in html for i in range(1, 7))
    ):
        raise ValueError("Incomplete charts")
    return dict(
        embedded_plotly=True,
        external_resources=0,
        figures=audit.figures,
        links_checked=len(audit.links),
        unique_ids=len(audit.ids),
        anchors_resolved=True,
    )


def run(output=OUTPUT, results=RESULTS):
    output = Path(output)
    cache = Cache(Path(results))
    md, html, cutoff = compose(cache)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as temp:
        tmp = Path(temp)
        (tmp / "evidence").mkdir()
        for name, (frame, _) in cache.evidence.items():
            frame.to_csv(tmp / "evidence" / name, index=False, float_format="%.10g", lineterminator="\n")
        for name, content in [("REPORT.md", md), ("index.html", html)]:
            (tmp / name).write_text(content, encoding="utf8", newline="\n")
        files = {p.relative_to(tmp).as_posix(): digest(p) for p in sorted(tmp.rglob("*")) if p.is_file()}
        checks = validate(html, set(files) | {"manifest.json"})
        manifest = dict(
            built_utc=datetime.now(timezone.utc).isoformat(),
            weather_cutoff=cutoff,
            research_only=True,
            receipt_time_verified=cache.phases[2]["receipt_time_verified"],
            limitations=LIMITS,
            source_sha256=cache.sources,
            files_sha256=files,
            offline_checks=checks,
            generator_sha256={
                name: digest(Path(__file__).with_name(name))
                for name in ("report.py", "report_theme.py", "report.css")
            },
            versions=dict(
                plotly=plotly.__version__, pandas=pd.__version__, markdown=markdown.__version__
            ),
            rebuild="python scripts/run_weather_precip_flex.py --stage report",
        )
        (tmp / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
        (output / "evidence").mkdir(exist_ok=True)
        for name in [*files, "manifest.json"]:
            (tmp / name).replace(output / name)
    print(output / "index.html")
    return manifest
