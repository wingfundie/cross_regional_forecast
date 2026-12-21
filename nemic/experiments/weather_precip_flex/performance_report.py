"""Offline performance edition for the December 2026 weather study. No fitting or acquisition."""

import base64
from datetime import date
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import plotly
from plotly.offline import get_plotlyjs

from . import report
from .flex_model import cooling

ROOT, OUTPUT, RESULTS = report.ROOT, report.OUTPUT, report.RESULTS
HERE = Path(__file__).parent
FORWARD = ROOT / "results/weather_precip_flex/forward"
CONVERTER = ROOT / "reports/interregional_valuation_research_v3/convert_markdown.mjs"
LINTER = ROOT / ".agents/skills/virtual-barrels-analysis/scripts/lint_virtual_barrels.py"
MD = "PERFORMANCE_REPORT.md"
HTML = "performance_report.html"
MANIFEST = "performance_manifest.json"
KEY = ["valid_date_aest", "site", "model", "lead_days"]
PRIMARY = "panel=='common' and condition=='elev_p85_prior'"
GENERAL = "bust_era5_3c"
LABELS = {
    "walkforward_series": "Elevated forecasts, airport checks and downside quantiles",
    "oos_summary": "Lead and provider scores by outcome and estimator",
    "coverage": "Error and lower-tail coverage by fold and season",
    "reliability": "Observed and predicted frequencies by risk bin",
    "dec14_15_hourly": "Sydney and Bankstown hourly temperatures, rain and wind",
    "case_cascades": "Forecast revisions and corresponding warnings",
    "conditional": "Conditional quantile losses and interval checks",
    "surface": "Timing and moisture response grid",
    "drivers": "Feature additions and permutation tests",
    "nem": "Regional sensitivities, observed contrasts and forecast revisions",
    "live_forward_snapshot": "GFS forecasts and paired GEFS percentiles",
}


def checked(path, expected):
    digest = report.digest(path)
    if digest != expected:
        raise ValueError(f"SHA256 mismatch for {path}")
    return digest


def snapshot(sources):
    # Preserve the edition after 'latest' rolls to a new day.
    base = FORWARD / "20261221_093915_UTC"
    if not base.exists():
        base = FORWARD / "latest"
    manifest = base / "forward_manifest.json"
    meta = json.loads(manifest.read_bytes())
    sources[manifest] = checked(
        manifest, "d94988c4e57a79f89243bf6b6c0584111503e9abdd53d8def71160802f2b51d8"
    )

    def read(name):
        path = base / name
        sources[path] = checked(path, meta["files_sha256"][name])
        return pd.read_csv(path).query("model=='gfs_seamless'")

    key = ["forward_date_aest", "lead_days_actual", "mapped_model_lead", "site", "state", "model"]
    day = read("forward_summary.csv")[key + ["tmax_c", "implied_tmax_q10_c"]]
    ens = read("forward_ensemble_context.csv")
    d = day.merge(ens, on=key, validate="1:1")
    dates = pd.date_range("2026-12-22", periods=7).strftime("%Y-%m-%d").tolist()
    if (
        meta["delivery_dates"] != dates
        or len(d) != 42
        or not d.ens_n_members.eq(31).all()
        or not d.ensemble_model.eq("gfs025").all()
        or not d.groupby("site").size().eq(7).all()
        or not np.allclose(d.tmax_c, d.det_tmax_c)
        or d.ens_tmax_p10.isna().any()
    ):
        raise ValueError("Expected the complete 22–28 December 2026 GFS and GEFS snapshot")
    d["gap_c"] = d.implied_tmax_q10_c - d.ens_tmax_p10
    return d[key + ["tmax_c", "implied_tmax_q10_c", "ens_n_members", "ens_tmax_p10", "gap_c"]]


def hourly_case(path, daily, params):
    cols = [
        "hour_aest",
        "temperature_2m",
        "precipitation",
        "wind_direction_10m",
        "era5_temperature_2m",
        "era5_precipitation",
        "era5_wind_direction_10m",
        "metar_temp_c",
        "metar_wind_dir",
        "metar_rain_wx",
        "cloud_cover",
        "era5_cloud_cover",
        "wbd",
    ]
    h = pd.read_parquet(
        path,
        columns=KEY + cols,
        filters=[
            ("valid_date_aest", ">=", date(2026, 12, 14)),
            ("state", "=", "NSW"),
            ("lead_days", "=", 3),
        ],
    )
    h["valid_date_aest"] = h.valid_date_aest.astype(str)
    h = h.sort_values(KEY + ["hour_aest"]).reset_index(drop=True)
    h["conditional_c"] = np.nan
    cases = daily.set_index(KEY)
    for key, g in h.groupby(KEY):
        if g.hour_aest.tolist() != list(range(24)):
            raise ValueError(f"Incomplete day {key}")
        a = cases.loc[key]
        if a.era5_precip_peak_mm < 1 or not 8 <= a.era5_precip_onset_hr <= 16:
            continue
        regime = (
            "coupled_shift" if a.era5_cooling_wind_frac - a.cooling_wind_frac >= 0.25 else "convective"
        )
        p = next(row for row in params if row["state"] == "NSW" and row["regime"] == regime)
        coef = [p[k] for k in ("beta_pre", "gamma_max", "lambda_per_hr", "delta_frontal_c")]
        pre = g[g.hour_aest.between(6, a.era5_precip_onset_hr - 1)]
        cloud = (pre.era5_cloud_cover.clip(0, 100) - pre.cloud_cover.clip(0, 100)).mean()
        delta = cooling(
            coef,
            g.hour_aest.to_numpy(),
            a.era5_precip_onset_hr,
            a.era5_precip_peak_mm,
            g.wbd.to_numpy(),
            cloud,
        )
        h.loc[g.index, "conditional_c"] = g.temperature_2m + delta
    h["model"] = h.model.map(report.MODELS)
    return h


def replay(cache, sources):
    paths = {}
    for name, info in cache.phases[1]["inputs"].items():
        path = RESULTS.parent / "processed" / name
        paths[name] = path
        sources[path] = checked(path, info["sha256"])
    extra = [
        "metar_tmax_c",
        "d0_tmax_c",
        "era5_tmax_c",
        "intermodel_tmax_spread",
        "tmax_c",
        "precip_peak_mm",
        "era5_precip_peak_mm",
        "era5_precip_onset_hr",
        "era5_cooling_wind_frac",
        "cooling_wind_frac",
        "p85_prior_c",
    ]
    d = pd.read_parquet(paths["daily_event_panel_2024_2026.parquet"], columns=KEY + extra)
    d["valid_date_aest"] = d.valid_date_aest.astype(str)
    hourly = hourly_case(paths["hourly_aligned_2024_2026.parquet"], d, cache.phases[1]["hourly_fit"])
    path = RESULTS / "phase3_oos_predictions.csv"
    sources[path] = checked(path, cache.expected[path.name])
    o = pd.read_csv(path, low_memory=False, float_precision="round_trip").query(PRIMARY).copy()
    o = o.merge(d[KEY + extra[:4]], on=KEY, validate="1:1")
    np.testing.assert_allclose(o.tmax_c + o.delta_era5_c, o.era5_tmax_c)
    if len(o) != 5052 or not cache.phases[2]["leakage_audit_pass"]:
        raise ValueError("Unexpected Phase 3 edition or failed leakage audit")
    for label, field in [("q10", "q10"), ("q25", "q25"), ("risk", GENERAL), ("wet", "precip_bust_3c")]:
        o[label] = o[field + "__M1_regularized_logit_or_qr"]
    o["rain"] = o.precip_bust_3c.astype(str).map({"False": 0, "True": 1}).astype(int)
    cases = {
        "2026-02-01": ["Bankstown"],
        "2026-02-22": ["Melbourne"],
        "2026-10-22": ["Amberley"],
        "2026-12-14": ["Sydney", "Bankstown"],
        "2026-12-15": ["Sydney", "Bankstown"],
    }
    c = pd.concat([d[(d.valid_date_aest == day) & d.site.isin(sites)] for day, sites in cases.items()])
    c = c[c.model != "icon_seamless"].merge(
        o[KEY + ["risk", "wet", "q10", "q25"]], how="left", on=KEY, validate="1:1"
    )
    for f in (c, o):
        f["model"] = f.model.map(report.MODELS)
    o = o.sort_values(KEY)
    cols = KEY + [
        "state",
        "fold",
        "tmax_c",
        "era5_tmax_c",
        "metar_tmax_c",
        "delta_era5_c",
        "rain",
        "q10",
        "q25",
    ]
    return o[cols], c, hourly


def metrics(o):
    rows = []
    month = pd.to_datetime(o.valid_date_aest).dt.month
    season = ((month % 12) // 3).map(dict(enumerate(["Summer", "Autumn", "Winter", "Spring"])))
    for dim, group in [
        ("fold", o.fold),
        ("season", season),
        ("replay", pd.Series("all", index=o.index)),
    ]:
        for key, g in o.groupby(group):
            y = g.delta_era5_c
            rows.append(
                dict(
                    group=dim,
                    period=key,
                    n=len(g),
                    mae=y.abs().mean(),
                    bias=y.mean(),
                    busts=(y <= -3).sum(),
                    rain=g.rain.sum(),
                    q10=(y <= g.q10).mean(),
                    q25=(y <= g.q25).mean(),
                    width=(g.q25 - g.q10).mean(),
                    inside=((y >= g.q10) & (y <= g.q25)).mean(),
                    crossings=(g.q10 > g.q25).sum(),
                )
            )
    return pd.DataFrame(rows)


def scores(cache):
    def pooled(name):
        return cache.read("phase3_" + name).query(PRIMARY + " and fold=='all' and state=='all'").copy()

    ladder = pooled("classification_scores")
    ladder["method"] = ladder.method.str[:2]
    ladder["model"] = ladder.model.map(report.MODELS)
    ladder["target"] = ladder.target.map(report.TARGETS)
    summary = ladder[
        [
            "model",
            "lead_days",
            "target",
            "method",
            "n",
            "events",
            "pr_auc",
            "ece",
            "top10_precision",
            "top10_recall",
            "top10_false_alerts",
            "delta_pr_auc_lo",
        ]
    ]
    bins = pooled("reliability_bins").query("target==@GENERAL and n>0 and method.str.startswith('M1')")
    b = (
        bins.assign(predicted=bins.n * bins.mean_probability)
        .groupby("bin_lo", as_index=False)[["predicted", "events", "n"]]
        .sum()
    )
    b["forecast"] = b.predicted / b.n
    b["observed"] = b.events / b.n
    q = (
        pooled("quantile_scores")
        .query("method.str.startswith('M1')")
        .groupby("target")
        .pinball_skill.mean()
    )
    holdout = (
        cache.read("phase2_oos_scores")
        .query(
            "condition=='elev_p85_frozen' and scope=='pooled' and split=='test' and provider=='all' "
            "and verification=='delta_era5_c' and subset in ['all','new_peak_rain_from_dry'] "
            "and quantile in [0.1,0.5]"
        )
        .copy()
    )
    holdout["estimator"] = holdout.estimator.str[:2]
    return (
        summary,
        b,
        q,
        holdout[
            [
                "subset",
                "state",
                "lead_days",
                "estimator",
                "n",
                "quantile",
                "pinball_skill",
                "pinball_loss",
                "coverage_q05_q50",
                "width_q05_q50_c",
            ]
        ],
    )


def drivers(cache):
    grid = cache.read("phase2_flex_surface_grid").query("target=='delta_era5_c' and arrival!='No Rain'")
    grid = grid.assign(fit=grid.estimator.str[:2]).query("fit=='M3' or regime=='convective'")
    surface = grid.groupby(
        ["fit", "heat", "regime", "onset_rel_peak_hr", "precip_peak_mm"], as_index=False
    )[["q10", "q50"]].mean()
    a = cache.read("phase3_feature_ablation").query(
        PRIMARY + " and target==@GENERAL and state=='all' and fold=='all' "
        "and method.str.startswith('M1') and stage!='climate'"
    )
    ab = (
        a.groupby("stage")
        .agg(cells=("model", "size"), ap=("pr_auc", "mean"), change=("increment_pr_auc", "mean"))
        .loc[["own", "ring", "spread", "drift"]]
    )
    ab["name"] = ["Own weather", "Local ring", "Disagreement", "Drift"]
    imp = cache.read("phase3_feature_importance").query(
        PRIMARY + " and target==@GENERAL and stage!='climate' and kind=='feature'"
    )
    labels = {
        "det_minus_other_model_tmax": "Own vs peers",
        "role": "Coast / inland",
        "tmax_minus_p85_prior": "Heat above P85",
        "state": "State",
        "cos_doy": "Season (cos)",
        "sin_doy": "Season (sin)",
        "intermodel_tmax_spread": "Tmax spread",
        "cloud_peak_mean": "Peak cloud",
    }
    rank = imp.groupby("name").importance.agg(cells="size", change="mean").query("cells>=5")
    rank = rank.sort_values("change", ascending=False).reset_index()
    rank["name"] = rank.name.map(labels)
    return surface, pd.concat(
        [ab.assign(test="Addition"), rank.assign(test="Permutation")], ignore_index=True
    )


def demand(cache):
    phase = cache.phases[3]
    m = cache.read("phase4_mw_flex_matrix").query("start_c==32 and end_c==27")
    storm = m.query("window=='afternoon' and scenario=='storm'").set_index("region")
    n = storm[["thermal_mw", "cloud_mw", "net_mw"]].copy()
    n["offset"] = n.cloud_mw / -n.thermal_mw
    n["evening_mw"] = m.query("window=='evening' and scenario=='dry'").set_index("region").net_mw
    w = pd.DataFrame(phase["washouts"])
    for prefix, label in [("verified", "Hot Forecast Verified"), ("bust", "Precip-Timing Bust")]:
        g = w[w.outcome == label].set_index("region")
        for col in ("n_days", "n_price", "median_peak_rrp", "median_peak_mw"):
            n[prefix + "_" + col] = g[col]
    for col in (
        "matched_diff_mean_peak_mw",
        "matched_diff_mean_peak_mw_lo95",
        "matched_diff_mean_peak_mw_hi95",
    ):
        n[col] = g[col]
    filt = "window=='afternoon' and subset=='era5_precip_bust'"
    pdx = pd.DataFrame(phase["predispatch"]).query(filt).set_index("region")
    st = pd.DataFrame(phase["stpasa"]).query(filt + " and lead_days==3").set_index("region")
    n["pd_n"], n["pd_mw"] = pdx.n, pdx.mean_revision_mw
    n["st_n"], n["st_mw"], n["st_actual"] = st.n_d1, st.d1_minus_early_mw, st.n_actual
    return n.reset_index()


def tables(data):
    def fmt(headers, rows):
        return report.table(headers.split("|"), rows)

    a = data["oos_summary"]
    m = a.query("method=='M1' and target=='All busts'")
    ap = a.groupby(["target", "method"]).pr_auc.mean().unstack()
    g = data["coverage"].iloc[:5]
    n = data["nem"]
    f = data["live_forward_snapshot"]
    t = data["case_cascades"]
    cases = t.query(
        "(valid_date_aest=='2026-12-14' and model=='ECMWF' and "
        "((lead_days==3 and site=='Bankstown') or (lead_days==5 and site=='Sydney'))) or "
        "(valid_date_aest=='2026-12-15' and model=='GFS' and "
        "(lead_days==3 or (lead_days==2 and site=='Bankstown')))"
    )
    return {
        "folds": fmt(
            "Fold|Rows|Busts|MAE °C|≤ q10|≤ q25",
            [
                [r.period, r.n, r.busts, f"{r.mae:.2f}", f"{r.q10:.1%}", f"{r.q25:.1%}"]
                for r in g.itertuples()
            ],
        ),
        "leads": fmt(
            "Forecast|Rows|PR-AUC|Precision|Recall|False alerts|ECE",
            [
                [
                    f"{r.model} D{r.lead_days}",
                    r.n,
                    f"{r.pr_auc:.3f}",
                    f"{r.top10_precision:.1%}",
                    f"{r.top10_recall:.1%}",
                    f"{r.top10_false_alerts:.0f}",
                    f"{r.ece:.1%}",
                ]
                for r in m.itertuples()
            ],
        ),
        "risks": fmt(
            "December · site|Forecast|High °C|Bust|Rain bust|q10 °C|q25 °C|Error °C",
            [
                [
                    r.valid_date_aest[-2:] + " " + r.site,
                    f"{r.model} D{r.lead_days}",
                    f"{r.tmax_c:.1f}",
                    f"{r.risk:.1%}",
                    f"{r.wet:.1%}",
                    f"{r.q10:.1f}",
                    f"{r.q25:.1f}",
                    f"{r.era5_tmax_c-r.tmax_c:.1f}",
                ]
                for r in cases.itertuples()
            ],
        ),
        "ladder": fmt(
            "Target|Events|B1 rain|B2 spread|M1 logit|M2 trees",
            [
                [
                    k,
                    a.loc[(a.target == k) & (a.method == "M1"), "events"].sum(),
                    *(f"{ap.loc[k, j]:.3f}" for j in ["B1", "B2", "M1", "M2"]),
                ]
                for k in report.TARGETS.values()
            ],
        ),
        "thermal": fmt(
            "Region|Dry MW|Cloud MW|Offset|Storm MW|Evening MW",
            [
                [
                    r.region,
                    f"{r.thermal_mw:,.0f}",
                    f"{r.cloud_mw:+,.0f}",
                    f"{r.offset:.1%}",
                    f"{r.net_mw:,.0f}",
                    f"{r.evening_mw:,.0f}",
                ]
                for r in n.itertuples()
            ],
        ),
        "market": fmt(
            "Region|Days V / B|Matched Δ MW [95% interval]|Median RRP V → B|PD MW (n)|ST PASA MW (n)",
            [
                [
                    r.region,
                    f"{r.verified_n_days} / {r.bust_n_days}",
                    f"{r.matched_diff_mean_peak_mw:,.0f} [{r.matched_diff_mean_peak_mw_lo95:,.0f}, {r.matched_diff_mean_peak_mw_hi95:,.0f}]",
                    f"{r.verified_median_peak_rrp:.0f} → {r.bust_median_peak_rrp:.0f}",
                    f"{r.pd_mw:+.0f} ({r.pd_n})",
                    f"{r.st_mw:+.0f} ({r.st_n})",
                ]
                for r in n.itertuples()
            ],
        ),
        "examples": fmt(
            "December · site|GFS °C|Implied q10 °C|GEFS P10 °C|Gap °C",
            [
                [
                    r.forward_date_aest[-2:] + " " + r.site,
                    f"{r.tmax_c:.1f}",
                    f"{r.implied_tmax_q10_c:.2f}",
                    f"{r.ens_tmax_p10:.2f}",
                    f"{r.gap_c:+.2f}",
                ]
                for r in f.itertuples()
                if (r.site, r.lead_days_actual) in {("Melbourne", 1), ("Amberley", 5), ("Bankstown", 7)}
            ],
        ),
    }


ARTICLE = r"""# When the forecast high fails

Forecast versus realised temperature, model performance and grid demand in New South Wales, Queensland and Victoria. All hours use fixed Australian Eastern Standard Time (UTC+10).

- An early change can stop daytime heating before a storm arrives. On 14 December 2026, Bankstown reached 30.2°C in ERA5 against a three-day ECMWF forecast of 39.2°C, with just 0.2 mm of peak rain.
- Of 5,052 elevated forecasts, 991 missed high by at least 3°C. Only 176 of those misses qualified as rain associated. The advance model ranked general misses more reliably than rain timing.
- Realised temperature reached or fell below the estimated tenth percentile 13.5% of the time. The model understated downside risk, particularly in early 2026.
- In a 32°C to 27°C afternoon scenario, weaker sunlight offsets 58.4% to 74.7% of the modelled fall in grid demand. The evening calculation assumes no solar change.

## I · From forecast vintages to grid demand

A forecast maximum depends on how long the surface can keep heating. Cloud reduces the incoming energy, evaporation cools unsaturated air and a wind change can replace the air mass. Once the high has passed, the same processes can reduce evening load without changing the daily maximum. The study separates the size of a specified shock from the probability that a forecast will miss. [1, 2]

[Exhibit 1 · The information available at each stage](performance_report.html#exhibit-1)

### Phase 1 · Measure the heat available to lose

The unit is a site, delivery date, provider and nominal lead. D3 means the archive offset three days before delivery. The six sites pair Sydney with Bankstown, Brisbane with Amberley and Melbourne with Laverton. The study requires 24 valid temperatures and takes the maximum over 09:00 to 20:00 inclusive. For hourly forecast $F_h$ and ERA5 temperature $T_h$, negative error means the day finished cooler than forecast.

$$
F=\max_{9\le h\le20}F_h,\qquad y=\Delta T_{\max}=\max_{9\le h\le20}T_h-F
$$

At each hour, cap dewpoint at the air temperature, $D=\min(T,T_d)$. The Magnus–Tetens approximation gives saturation pressure in hPa. The calculation uses surface pressure $P$ where available and otherwise assumes 1013.25 hPa.

$$
e_s(T)=6.112\exp\left(\frac{17.67T}{T+243.5}\right),\qquad e=e_s(D)
$$

$$
\gamma(w)=0.00066(1+0.00115w)
$$

$$
e_s(T_w)-\gamma(T_w)P(T-T_w)=e_s(D)
$$

Bisect the interval from $D$ to $T$ 28 times, raising the lower bound when the left side is below the right. The midpoint gives wet-bulb temperature. The gap to dry-bulb temperature measures evaporative cooling potential, while specific humidity measures moisture in grams per kilogram.

$$
\mathrm{WBD}=T-T_w,\qquad q_2=\frac{622e}{P-0.378e}
$$

Peak exposure includes all nine preceding-hour rain amounts $p_h$ labelled 08:00 to 16:00. Weighting by positive solar elevation gives a mean hourly amount. A millimetre near midday therefore carries more weight than a millimetre near sunrise. Latitude, solar declination and hour angle enter as $\phi,\delta,H_h$.

$$
w_h=\max(0,\sin\phi\sin\delta+\cos\phi\cos\delta\cos H_h)
$$

$$
P_{\rm peak}=\sum_{h=8}^{16}p_h,\qquad P_{\rm sol}=\frac{\sum_{h=8}^{16}w_hp_h}{\sum_{h=8}^{16}w_h}
$$

From 06:00 to 23:00, onset is the first hour with at least 0.5 mm or a cumulative 1 mm. A negative shift means earlier rain. The measured shift is undefined if either onset is absent.

$$
\Delta\tau_{\rm onset}=\tau_{\rm obs}-\tau_{\rm fcst}
$$

The long GFS census tests whether a cool miss of at least 3°C with at least 1 mm of ERA5 peak rain became more common in the year ending 15 December 2026. For elevated forecasts, the site intercept, seasonal harmonics and standardised moisture and climate controls distinguish a recent-period change from a different mix of days. With day angle $a_t=2\pi\,\mathrm{DOY}_t/365.25$, recent indicator $R_t$ and site $i$, the fitted log odds are

$$
\begin{gathered}
H_t=\sum_{k=1}^2(b_k\sin ka_t+c_k\cos ka_t)\\
\operatorname{logit}\Pr(Y_{i,t}=1)=\alpha_i+\beta R_t+H_t+\theta^\top Z_{i,t}
\end{gathered}
$$

$$
Z_{i,t}=z\left(q_2^{\rm ERA5},T_d^{\rm ERA5},\mathrm{SOI}_{-1\,\rm month},\mathrm{AAO}_{-1\,\rm day}\right)
$$

The Southern Oscillation and Antarctic Oscillation indices enter with delivery-date lags. Every state's weekly refit interval for the odds ratio $e^\beta$ includes one. This retrospective test uses realised moisture and cannot supply advance warning. [1]

### Phase 2 · Translate a weather change into cooling

Start with the mean forecast wet-bulb gap $W$ from 11:00 to 16:00. Let $P'$ be scenario peak rain in millimetres and $\tau_{\rm rel}$ the arrival hour less the forecast peak hour. Rain has diminishing incremental influence as the surface gets wetter. Earlier arrival leaves more time for cooling.

$$
\sigma(v)=\frac{1}{1+e^{-v}}
$$

$$
\operatorname{dose}(x)=W\left(1-e^{-\ln(1+P')}\right)\sigma\left(-\frac{\tau_{\rm rel}}{3}\right)
$$

M2 uses this dose. M3 adds the change in cooling-wind frequency $\Delta U$ to the offset and shortwave change to the controls. Estimate the exposure slopes by least squares with forecast and location controls, then cap each slope at zero. For exposure vector $A$, the shared offset and residual target at probability $q$ are

$$
\begin{gathered}
O=A^\top\min(\hat\gamma,0)\\
b_q=Q_q(y-O),\quad z=y-O-b_q
\end{gathered}
$$

Pinball loss penalises a forecast above the outcome more heavily at low quantiles. The boosted trees use the exact subgradient with respect to the tree prediction $f$ and a positive curvature approximation.

$$
\rho_q(u)=u(q-\mathbb{1}_{u<0}),\qquad u=z-f
$$

$$
\begin{gathered}
g=\mathbb{1}_{f>z}-q,\quad h_{\rm approx}=0.16\\
\tilde q=O+b_q+f_q(x)
\end{gathered}
$$

Holding other inputs fixed, more rain cannot increase the fitted error and later arrival cannot decrease it. Sorting the four fitted values within a row imposes an isotonic ordering without fitting a separate calibrator.

$$
\hat q_{05}\le\hat q_{10}\le\hat q_{25}\le\hat q_{50}
$$

The hourly curve treats cloud before onset separately. Let $C_*$ be the mean cloud change in percentage points from 06:00 until just before onset $\tau$. After arrival, evaporative cooling builds towards a fraction of the instantaneous wet-bulb gap. The half hour allows cooling in the arrival hour. Only the coupled wind regime permits a frontal term $d_f$.

$$
G_h=\gamma_{\max}\frac{P'}{P'+2}(F_h-T_{w,h})
$$

$$
R_h=1-\exp\{-\lambda(h-\tau+0.5)\}
$$

$$
\hat T(h)=F_h+\begin{cases}
\beta C_* & h<\tau,\\
-G_h R_h-d_f & h\ge\tau.
\end{cases}
$$

On 436 rainy holdout cases over 74 dates, mean absolute error from 12:00 to 18:00 fell from 2.41°C to 2.24°C. A flat shift still estimated the daily maximum better, with 2.06°C error against 2.30°C for relaxation. The coupled fits had only six or seven training dates per state. [2]

### Phase 3 · Assess fragility before the weather arrives

For each provider and lead $L$, the historical model sees only forecast fields. The heat group includes the excess over the site's 85th percentile, computed over a centred 31-day seasonal window using years before the proxy issue year. Local physics includes moisture, cloud, wind and forecast rain. The nearby ring samples four GFS points about 120 km from the coastal site. [3]

$$
\begin{gathered}
B=\{\text{heat, calendar, geography}\}\\
\mathcal F_L=B\cup\{\text{local physics, peers}\}\cup R_L\cup D_L
\end{gathered}
$$

Here $R_L$ adds ring and available instability information at D1 to D3. Drift $D_L$ compares the current forecast with older offsets in the following sets. D5 has neither group.

$$
J_1=\{3,2\},\quad J_2=\{5,3\},\quad J_3=\{5\},\quad J_5=\varnothing
$$

$$
D_L=\{x_L-x_j:j\in J_L,\ x\in\{F,P_{\rm peak},\tau\}\}
$$

An allowlist excludes outcomes, later revisions and realised weather. Climate enters a separate sensitivity. Training medians fill missing linear inputs before standardisation. For binary label $Y_i$ and logit $z_i=\alpha+x_i^\top\beta$, the M1 classifier uses L2 shrinkage.

$$
\min_{\alpha,\beta}\sum_i[\ln(1+e^{z_i})-Y_iz_i]+\frac{\|\beta\|_2^2}{2C},\qquad C=0.07
$$

Historical M1 returns direct probabilities. The M2 LightGBM classifier fits a Platt adjustment on the final quarter of training dates after a seven-day gap. The separate forward M1 bundle also uses chronological calibration. A single-class calibration split leaves the transformation at identity. [3, 5]

$$
\hat p_{\rm cal}=\sigma(az+b)
$$

For advance downside, M1 instead fits independent linear quantiles with an L1 penalty on slopes. Adding the predicted error to the original high gives a temperature percentile, which can still be breached.

$$
\begin{gathered}
u_i=y_i-\alpha-x_i^\top\beta,\quad q\in\{0.10,0.25\}\\
\min_{\alpha,\beta}\frac{1}{n}\sum_i\rho_q(u_i)+0.012\|\beta\|_1
\end{gathered}
$$

$$
T_{10}=F+\hat q_{10}(y\mid\mathcal F_L)
$$

### Phase 4 · Separate cooling demand from lost rooftop generation

Regional weights minimise 2025 validation error separately for afternoon and evening. The model averages dewpoint and shortwave radiation equally across the two sites. Temperature weights can differ because the hottest inland hours need not coincide with the regional peak. [4]

$$
T_{\rm reg}=(1-w_{\rm in})T_{\rm coast}+w_{\rm in}T_{\rm inland}
$$

Writing $T=T_{\rm reg}$ and $[x]_+=\max(0,x)$, the cooling slopes change at four knots. Separate terms capture heating below 18°C and moisture during hot hours.

$$
Z=\left(([T-\kappa]_+)_{\kappa\in\{22,26,30,34\}},[18-T]_+,\frac{T_d[T-24]_+}{20}\right)
$$

The design $X$ combines these terms with shortwave $s=S/100$, its interaction with time in years from January 2026, trend, weekday, hour and seasonal effects. The regional ridge fit uses complete hourly means of operational demand $M$.

$$
\min_{\alpha,\beta}\sum_i(M_i-\alpha-X_i\beta)^2+60\|\beta\|_2^2
$$

At the January reference date the shortwave coefficient converts less sunlight into additional grid load. The offset ratio measures how much of the thermal saving disappears.

$$
\begin{gathered}
\Delta M_{\rm cloud}=\beta_s\Delta S/100\\
\Delta M_{\rm grid}=\Delta M_{\rm thermal}+\Delta M_{\rm cloud}
\end{gathered}
$$

$$
\mathrm{Offset}=\frac{\Delta M_{\rm cloud}}{|\Delta M_{\rm thermal}|}
$$

## II · Forecast versus realised temperature

### The gap between a hot forecast and a verified high

The common replay runs from 22 March 2025 to 15 December 2026. Training expands across five folds, each separated from evaluation by seven clear days. A site can contribute several leads on the same day. The 5,052 rows therefore count forecasts, with repeated exposure to the same weather systems. [3]

[Exhibit 2 · Forecast highs and independent airport checks](performance_report.html#exhibit-2)

A verified high finishes less than 1.5°C below forecast or warmer. Intermediate misses remain visible between that threshold and a 3°C bust. A rain bust requires a bust and at least 1 mm of extra peak rain or 2 mm of extra daily rain. The narrower timing target needs at least 1 mm more peak rain and either onset at least two hours earlier or a shift from below 0.5 mm to at least 1 mm. D0 instead measures a downward forecast revision of at least 3°C.

Airport METAR maxima provide a second temperature check for Sydney, Melbourne, Brisbane and Amberley. These points represent their station environments. Bankstown and Laverton have no paired station in the panel. The chart uses open markers for available airport observations.

### Where the lower tail was too shallow

The original highs averaged 1.96°C of absolute error. The issue-date linear models reduced pinball loss against unconditional training quantiles by @q10@ at q10 and @q25@ at q25, averaging the eight provider and lead cells equally. Yet the share reaching q10 ranged from 7.4% to 17.8% by fold. Skill and calibration answer different questions.

[Exhibit 3 · Realised errors against the advance downside bands](performance_report.html#exhibit-3)

@folds@

The q10 to q25 interval averaged 0.90°C in signed width and contained 14.4% of outcomes, close to its nominal 15%. Independent fits crossed on 51 rows. The chart preserves each prediction as issued in the replay. Summer absolute error averaged 2.51°C against 1.11°C in Winter. A pooled threshold would hide that seasonal difference.

### Two different failures in Sydney

On Monday 14 December 2026, the airport already reported southerly wind at 05:00. At 08:00 it reported 190° while ECMWF D3 still had 322° at Sydney. That forecast reached 181° at 13:00, five hours after the 08:00 observation. Comparing with 07:00 gives a six-hour gap. Neither comparison pinpoints the first arrival. GFS already had southerly flow that morning. ERA5 peak rain was only 0.2 mm at both sites. [1, 3]

[Exhibit 4 · The early southerly and the following afternoon storm](performance_report.html#exhibit-4)

The two selected Monday ECMWF forecasts put general risk at 62% to 76% and rain-bust risk at 2% to 16%. The Bankstown high at D3 exceeded its seasonal threshold by 8.5°C despite only 1°C of model spread. The Sydney D5 forecast reached 42°C. Both outcomes fell below their predicted tenth percentiles. Other leads gave much weaker warnings.

@risks@

On Tuesday 15 December, GFS predicted 39.2°C to 43.3°C across the three rows above with no peak rain. Sydney's D3 high was 13.8°C above the lowest model. ERA5 rain reached the onset threshold at 14:00 and airport weather codes indicated rain or storm activity. Airport wind turned from 40° at 14:00 to 170° at 15:00. The inland and coastal grids did not turn at the same time.

Across the three Tuesday rows the probability of any bust ranged from 98.4% to 99.9%. The D3 rain-bust estimates reached 79% at Bankstown and 98% at Sydney. Bankstown D2 gave only 40% despite its larger temperature error. The D3 downside estimates span −8.3°C at Bankstown q25 to −12.6°C at Sydney q10. Bankstown's actual D3 and D2 misses were 7.9°C and 10.8°C. Sydney's D3 miss was only 4.4°C.

With realised rain and cloud supplied, the GFS D3 hourly relaxation gave a Sydney maximum of @peak@°C against 34.8°C in ERA5. The difference was under 1°C, but the curve missed by @hour@°C at 16:00. The airport maximum of 29°C also sat well below the ERA5 high. At Bankstown, 0.9 mm of peak rain fell below the hourly model's 1 mm eligibility threshold. A close daily maximum gives limited assurance about the path of afternoon demand. [2]

### Follow each revision to its comparator

The February and October examples were selected for large changes. Bankstown on 1 February cooled from a GFS D5 high of 39.6°C to 31.8°C at D0, yet ERA5 reached only 27.5°C. Melbourne on 22 February reached 26.2°C against 26.0°C at D0. At Amberley on 22 October the corresponding readings were 20.3°C and 20.0°C. Revisions can resolve much of a miss or leave a sizeable residual. [1]

[Exhibit 5 · Five 2026 events across successive forecast vintages](performance_report.html#exhibit-5)

The two December dates each include both NSW sites. The final two points are separate checks on the forecasts. No missing airport reading is replaced with a neighbouring station.

### Ranking, reliability and conditional skill

The baseline using only forecast rain and cloud is B1. B2 uses the model minimum relative to the forecast, temperature spread and maximum predicted peak rain. Average precision weights precision by each increase in recall. Reliability compares mean probabilities with event frequencies in ten probability bins. [3]

$$
\begin{gathered}
\mathrm{AP}=\sum_j\mathrm{Precision}_j\,\Delta\mathrm{Recall}_j\\
\mathrm{ECE}=\sum_b\frac{n_b}{n}|\bar p_b-\bar Y_b|
\end{gathered}
$$

[Exhibit 6 · Benchmark scores, probability calibration and conditional loss](performance_report.html#exhibit-6)

@ladder@

For general busts, the logistic fit beat B2 with a positive lower paired 95% bound in six of eight cells. Only one timing cell cleared that test. The mean cell calibration error was 3.0 percentage points. Pooling rows within bins for the chart gives larger cells more weight.

@leads@

Precision, recall and false alerts use the highest-ranked tenth within each pooled cell, splitting ties fractionally. These retrospective counts would require a separately tuned threshold before live use. The contrast between GFS and ECMWF also reflects different event frequencies.

The Phase 2 comparison instead supplies observed weather shocks. Its benchmark B0 uses state and lead training quantiles. A positive value means a reduction in matched mean pinball loss.

$$
\mathrm{Skill}_q=1-\frac{\bar\rho_{q,\rm model}}{\bar\rho_{q,\rm B0}}
$$

From 8 October 2025 to 15 December 2026 the full M3 response improved median loss by 28.4% and q10 loss by 27.95% across 4,415 cases. Its q05 to median band covered 46.0% at a mean width of 3.01°C. On the 249 newly wet cases from dry forecasts, median skill reached 39.9%. These conditional scores measure the translation of a known shock. [2]

## III · What changes the forecast

### Timing, humidity and wind

The scenario starts at 35°C with a 15:00 maximum and no forecast rain. Each cell averages fitted quantiles equally across states, site roles, providers and leads. Shortwave change stays at zero. The 17:00 and 19:00 columns impose an effective dose beyond the 08:00 to 16:00 window and are extrapolations. [2]

[Exhibit 7 · Cooling surfaces and advance predictive drivers](performance_report.html#exhibit-7)

At 8 mm in dry air, moving rain from 17:00 to 11:00 deepens median M2 cooling by 1.76°C using unrounded estimates. Raising the wet-bulb gap from 5°C to 12°C adds 2.71°C at 11:00 and 2.91°C at 09:00. In M3, increasing the cooling-wind fraction by 0.5 at 11:00 adds 0.78°C in humid air and 0.91°C in dry air. Adding contrasts from the two fits would count some cooling twice.

### Which information survives the forecast cutoff

Starting from local physics and calendar terms, adding the nearby ring reduced average precision by 0.007. Peer disagreement then added 0.048 and older forecast drift cost 0.007. These are paired increments. The ring and drift comparisons use six cells because D5 has neither. The disagreement comparison includes all eight. [3]

Permuting one input at a time in the tree model puts the gap to peer forecasts and coastal versus inland location ahead of raw spread among frequently reported inputs. Shuffling heat above seasonal P85 cost 0.055 across eight cells. The ranking includes variables appearing in at least five cells' retained lists. Correlated predictors can substitute for one another.

The regularised logistic fit can estimate a common slope from many days. A tree dividing rare timing events among small leaves has fewer examples per split. That is a plausible explanation for the observed ranking, although the experiment does not isolate the effect of regularisation. Two or three deterministic paths cannot measure the share of outcomes on either side of a narrow onset threshold. A historical test would need coherent member paths, for example all 31 GEFS and 51 ECMWF ENS members separately.

## IV · How much cooling reaches the grid

### The rooftop solar offset

In the National Electricity Market, air conditioning and rooftop solar move grid demand in opposite directions during a storm. Hold dewpoint and calendar terms fixed and cut temperature from 32°C to 27°C. The storm afternoon also loses 250 W/m² of shortwave radiation. The evening response uses its own fitted slopes and no radiation change. [4]

@thermal@

[Exhibit 8 · Regional demand effects and the seven-day forward screen](performance_report.html#exhibit-8)

The afternoon window covers interval ends after noon through 16:00. Evening covers ends after 17:00 through 20:00. Without the solar offset, modelled evening demand falls by 1,316 to 1,899 MW. The radiation coefficient includes associated weather effects, so the implied solar offset is a sensitivity rather than a metered PV estimate.

### What actually happened to peaks and revisions

Across October to March observations, select the D2 or D3 forecast closest to the median among forecasts meeting P85 or 30°C. Verified days (V) and rain busts (B) use one forecast per region and day. The table compares mean peak MW within each season, weighted by bust days, with weekly bootstrap intervals. Median peak regional reference prices use available days in Australian dollars per MWh. Demand and price can peak in different half hours.

@market@

Peak prices fell in all three group comparisons. The price sample includes only 13 NSW, 14 Queensland and nine Victorian rain days. Outages and other market conditions remain uncontrolled. Each half hour requires all six five-minute readings and the combined noon to 20:00 peak requires all 16 halves.

In a separate partial 2026 archive, mean afternoon Predispatch revisions (late less early) and short-term projected assessment of system adequacy (ST PASA) revisions (D1 less D3 demand at the 50% level) were positive in every region on qualifying rain busts. Predispatch uses a proxy lead to the first afternoon interval. Restricting the window to after 13:00 flips Victoria to −9 MW. No same-day ST PASA intervals were available and Queensland had no matched actuals for those five pairs. [4]

### A single forward snapshot, 22 to 28 December 2026

The 21 December retrieval at 19:39 AEST pairs six GFS sites with 31-member GEFS forecasts. The ensemble is a separate comparator, independent of the fitted correction but related to GFS. The saved model uses D3 parameters on day four and D5 on days six and seven. The gap below is the implied tenth percentile less the ensemble tenth percentile. [5]

@examples@

These three selected differences round to 0.2°C to 0.5°C in magnitude. Across all 42 pairs the median absolute gap was @gap@°C and the largest was @maxgap@°C. The seven delivery days have no realised outcomes in this snapshot. Agreement between two forecasts cannot certify prospective coverage.

## V · Research boundaries and reproduction

### Limitations register

- Historical numerical weather prediction offsets can combine cycles. Publication and first receipt remain unverified. The feature checks establish nominal chronology only.
- ERA5 is gridded reanalysis. Airport temperature and weather codes supply a local check. Confirm amounts and onset against quality-controlled Bureau of Meteorology gauges before revising event definitions.
- A deterministic spread is a proxy. Archive complete ensemble cycles, member identities, actual receipt times and hashes before testing a probability model for storm timing.
- The AEMO archives cover parts of 2026. Matched comparisons are descriptive. The ridge regressions use realised weather and have limited support above 34°C.
- This research has no production route or scheduled service. A prospective evaluation would freeze alert thresholds, use separate selection and calibration periods and pass only out-of-fold weather forecasts to the demand model.

### Reproduce the edition

Run the following command from the repository root with the frozen phase outputs, aligned panels and December forward snapshot available. It uses the local Node.js renderer, embedded KaTeX fonts, Plotly and Playwright Chromium. It performs no model fitting or weather requests.

~~~powershell
python scripts/run_weather_precip_flex.py --stage performance_report
~~~

The following commands belong to the separate forward workflow. The first updates inputs, the second refits the research bundle and the third retrieves a new seven-day forecast. Preserve the December inputs before refreshing. A later run does not reproduce the original issue.

~~~powershell
python scripts/run_weather_precip_flex.py --stage refresh
python scripts/run_weather_precip_flex.py --stage train_bundle
python scripts/run_weather_precip_flex.py --stage forecast --horizon-days 7
~~~

### Sources and evidence

1. Open-Meteo Previous Runs and ERA5, Iowa Environmental Mesonet airport reports, Bureau of Meteorology Southern Oscillation Index and NOAA Climate Prediction Center Antarctic Oscillation series. Phase 1 site panels and weekly trend tests, March 2021 to December 2026. Common hourly alignment begins 14 March 2024.
2. Weather precipitation study, Phase 2 conditional surfaces, fitted hourly response coefficients and holdout loss tables. Training through 30 September 2025, evaluation through 15 December 2026.
3. Weather precipitation study, Phase 3 common-panel prior-year P85 replay, out-of-sample predictions, reliability bins, paired scores and feature tests, March 2025 to December 2026.
4. Australian Energy Market Operator, dispatch regional demand and prices from September 2023, Predispatch and ST PASA extracts for parts of 2026. Phase 4 matched contrasts and conditional demand matrix. Focal demand windows end on 1 September 2026 for Queensland and 22 November for NSW and Victoria. Peak price coverage ends on 1 September.
5. Open-Meteo deterministic and ensemble products, 21 December 2026 retrieval. Research bundle fitted separately from historical evaluation. The accompanying performance manifest records source and output SHA-256 digests.

@downloads@
"""


def markdown(data, q):
    h = data["dec14_15_hourly"].query(
        "site=='Sydney' and model=='GFS' and valid_date_aest=='2026-12-15' and hour_aest>=9 and hour_aest<=20"
    )
    gap = data["live_forward_snapshot"].gap_c.abs()
    items = dict(
        tables(data),
        peak=f"{h.conditional_c.max():.2f}",
        hour=f"{(h.conditional_c-h.era5_temperature_2m)[h.hour_aest==16].abs().item():.2f}",
        gap=f"{gap.median():.2f}",
        maxgap=f"{gap.max():.2f}",
        q10=f"{q.q10:.1%}",
        q25=f"{q.q25:.1%}",
        downloads="\n".join(f"- [{label}](evidence/perf_{key}.csv)" for key, label in LABELS.items()),
    )
    return re.sub(r"@(\w+)@", lambda match: items[match[1]], ARTICLE).replace("~~~", "```")


def architecture():
    blocks = [
        (15, 12, "Forecast vintages", "ECMWF · GFS · ICON"),
        (373, 12, "Fixed AEST", "Hourly paths · complete days"),
        (194, 121, "01   Weather physics", "Heat · humidity · rain timing"),
        (15, 232, "02   Specified shock", "Cooling surface · hourly path"),
        (194, 340, "03   Advance warning", "Forecasts only · risk and tails"),
        (373, 232, "04   NEM response", "Thermal load · solar offset"),
        (194, 452, "Seven-day briefing", "Site risk · regional MW scenarios"),
    ]
    paths = [
        "M347 52H373",
        "M539 92V105H360V121",
        "M360 201V216H181V232",
        "M360 201V216H539V232",
        "M360 201V340",
        "M181 312V492H194",
        "M539 312V492H526",
        "M360 420V452",
    ]
    svg = [
        '<svg viewBox="0 0 720 544" role="img" aria-label="Forecast alignment branches into '
        'conditional cooling, advance warnings and grid sensitivities for a seven-day briefing">',
        '<defs><marker id="arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">'
        '<path d="M0 0L6 3L0 6Z" fill="#007869"/></marker></defs>',
    ]
    for path in paths:
        svg.append(
            f'<path d="{path}" fill="none" stroke="#007869" stroke-width="2" marker-end="url(#arrow)"/>'
        )
    for i, (x, y, title, desc) in enumerate(blocks):
        fill, ink = ("#15364c", "#fff") if i in (2, 6) else ("#edf6f6", "#15364c")
        svg.append(
            f'<g transform="translate({x} {y})" fill="{ink}" text-anchor="middle">'
            f'<rect width="332" height="80" rx="5" fill="{fill}"/>'
            f'<text x="166" y="33" font-size="23" font-weight="bold">{title}</text>'
            f'<text x="166" y="61" font-size="20">{desc}</text></g>'
        )
    return "".join(svg) + "</svg>"


def exhibit(match):
    i, title = match.groups()
    body = (
        architecture()
        if i == "1"
        else (
            '<div class="controls"></div><div class="note" aria-live="polite"></div>'
            '<div class="legend"></div><div class="plot"></div>'
        )
    )
    return (
        f'<figure class="exhibit" id="exhibit-{i}"><figcaption><small>Exhibit {i}</small>'
        f"{title}</figcaption>{body}</figure>"
    )


def encoded(path):
    return base64.b64encode(path.read_bytes()).decode("ascii")


def render(dest, data, sources):
    proc = subprocess.run(
        [shutil.which("node.exe") or "node", str(CONVERTER), str(dest / MD)],
        encoding="utf8",
        capture_output=True,
    )
    if proc.returncode:
        raise ValueError(proc.stderr)
    info = json.loads(proc.stderr)
    modules = Path(info["modRoot"])
    kdir = modules / "katex/dist"
    for path in [
        CONVERTER,
        kdir / "katex.mjs",
        kdir / "katex.min.css",
        modules / "marked/lib/marked.esm.js",
    ]:
        sources[path] = report.digest(path)

    def face(match):
        block = match[0]
        path = kdir / re.search(r"url\((fonts/[^)]+\.woff2)\)", block)[1]
        sources[path] = report.digest(path)
        return re.sub(
            r"src:[^;}]+", f'src:url(data:font/woff2;base64,{encoded(path)}) format("woff2")', block
        )

    css = re.sub(r"@font-face\{[^}]+\}", face, (kdir / "katex.min.css").read_text(encoding="utf8"))
    if "url(fonts/" in css:
        raise ValueError("Unresolved KaTeX font")
    css += (HERE / "performance.css").read_text(encoding="utf8")
    body, count = re.subn(
        r'<p><a href="performance_report.html#exhibit-\d">Exhibit (\d) · (.*?)</a></p>',
        exhibit,
        proc.stdout,
    )
    if count != 8 or info["math"] <= 25:
        raise ValueError(f"Unexpected exhibits ({count}) or formula count ({info['math']})")
    nav = []
    for index, (anchor, label) in enumerate(
        [
            ("mechanics", "Mechanics"),
            ("replay", "Replay"),
            ("drivers", "Drivers"),
            ("demand", "Demand"),
            ("audit", "Audit"),
        ],
        1,
    ):
        body = body.replace("<h2>", f'<h2 id="{anchor}">', 1)
        nav.append(f'<a href="#{anchor}"><span>0{index} · </span>{label}</a>')
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace(
        "</table>", "</table></div>"
    )
    for key in data:
        file = f"perf_{key}.csv"
        body = body.replace(
            f'href="evidence/{file}"',
            f'download="{file}" href="data:text/csv;base64,{encoded(dest / "evidence" / file)}"',
        )
    payload = (
        "{"
        + ",".join(
            f'"{key}":{df.to_json(orient="records", double_precision=9)}' for key, df in data.items()
        )
        + "}"
    )
    js = (HERE / "performance.js").read_text(encoding="utf8")
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>When the forecast high fails | Weather and NEM demand</title>
<style>{css}</style></head><body>
<header><div>Interflow &nbsp; / &nbsp; Weather &amp; demand</div><div>Research only · 21 Dec 2026</div></header>
<nav aria-label="Contents"><div>{''.join(nav)}</div></nav>
<main>{body}</main>
<script type="application/json" id="observations">{payload}</script>
<script>{get_plotlyjs()}</script><script>{js}</script></body></html>"""
    (dest / HTML).write_bytes(page.encode())
    return info["math"]


def browser_audit(path, formulas):
    from playwright.sync_api import sync_playwright

    checks = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width, height in [(1440, 900), (390, 844)]:
            page = browser.new_page(viewport=dict(width=width, height=height))
            errors, requests = [], []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.route(
                re.compile(r"^https?:"),
                lambda route: (requests.append(route.request.url), route.abort()),
            )
            page.goto(path.as_uri(), wait_until="load")
            try:
                page.wait_for_selector("body[data-ready=true]", timeout=15000)
            except Exception:
                print(errors, requests)
                raise
            page.evaluate("document.fonts.ready")
            result = page.evaluate(
                """() => ({
              formulas: document.querySelectorAll('.katex').length,
              errors: document.querySelectorAll('.katex-error').length,
              raw_math: document.body.innerText.includes('$$'),
              external: document.querySelectorAll('script[src],link[href]').length,
              overflow: Math.max(document.documentElement.scrollWidth-innerWidth,
                ...[...document.querySelectorAll('.math-display,.table-wrap')].map(el=>el.scrollWidth-el.clientWidth)),
              broken: [...document.querySelectorAll('a[href^="#"]')].filter(a=>!document.getElementById(a.hash.slice(1))).length,
              exhibits: [...document.querySelectorAll('figure')].filter(f=>{
                const rect=f.querySelector('svg').getBoundingClientRect();
                return rect.width>0 && rect.height>0;
              }).length
            })"""
            )
            if result != dict(
                formulas=formulas, errors=0, raw_math=False, external=0, overflow=0, broken=0, exhibits=8
            ):
                raise ValueError(result)
            for i in (4, 5, 6, 7, 8):
                selector = page.locator(f"#exhibit-{i} select").first
                for j in range(1, selector.locator("option").count()):
                    selector.select_option(index=j)
                    page.wait_for_selector(f'#exhibit-{i}[data-ready="true"]', timeout=5000)
            if errors or requests or page.evaluate("document.documentElement.scrollWidth>innerWidth"):
                raise ValueError((errors, requests, "Check layout"))
            checks[f"{width}x{height}"] = dict(result, console_errors=len(errors), network=len(requests))
            page.close()
        browser.close()
    return dict(status="passed", viewports=checks)


def run(output=OUTPUT):
    output = Path(output).resolve()
    cache = report.Cache(RESULTS)
    # The case narrative describes a frozen edition. Never attach it to a later research run.
    expected = [
        "6e4fbe8f52f09ec9d4fbcf7b94c53200b537bbfa2418909ced3b921d09c0cdc1",
        "31f26703c0664de76a5bd1d9e1305548c18c8a91062b370e885a017157925a18",
        "53d8b4369747c3700c954fc15077b2852eb059b64b3e479d8172b690ad3b9055",
        "e6696fddac231de3c2ae6a66bccf2b2837c1e0854ea4ba2c816dbd4f016e92c0",
    ]
    for name, checksum in zip(report.PHASES, expected, strict=True):
        if cache.sources[name + ".json"] != checksum:
            raise ValueError(f"December 2026 performance edition requires the archived {name} manifest")
    sources = {
        p: report.digest(p)
        for p in (
            Path(__file__),
            HERE / "performance.js",
            HERE / "performance.css",
            HERE / "report.py",
            HERE / "flex_model.py",
            LINTER,
            ROOT / "execution/weather_precip_flex/METHODOLOGY.md",
            ROOT / "execution/weather_precip_flex/RUNBOOK.md",
            OUTPUT / "REPORT.md",
        )
    }
    live = snapshot(sources)
    o, cases, hourly = replay(cache, sources)
    summary, bins, q, holdout = scores(cache)
    surface, feature = drivers(cache)
    data = dict(
        walkforward_series=o,
        oos_summary=summary,
        coverage=metrics(o),
        reliability=bins,
        dec14_15_hourly=hourly,
        case_cascades=cases,
        conditional=holdout,
        surface=surface,
        drivers=feature,
        nem=demand(cache),
        live_forward_snapshot=live,
    )
    sources.update({RESULTS / name: digest for name, digest in cache.sources.items()})
    with TemporaryDirectory() as temp:
        dest = Path(temp)
        ev = dest / "evidence"
        ev.mkdir()
        for key, frame in data.items():
            frame.to_csv(ev / f"perf_{key}.csv", index=False, float_format="%.6g", lineterminator="\n")
        size = sum(f.stat().st_size for f in ev.iterdir())
        if size >= 500_000:
            raise ValueError(f"Evidence exceeds compact budget at {size} bytes")
        (dest / MD).write_bytes(markdown(data, q).encode())
        lint = subprocess.run(
            [sys.executable, str(LINTER), str(dest / MD), "--strict-emdash", "--json"],
            capture_output=True,
            encoding="utf8",
        )
        if lint.returncode:
            raise ValueError(lint.stdout + lint.stderr)
        formulas = render(dest, data, sources)
        audit = browser_audit(dest / HTML, formulas)
        files = [dest / MD, dest / HTML, *sorted(ev.iterdir())]
        manifest = dict(
            research_only=True,
            receipt_time_verified=False,
            http_calls=0,
            katex_formula_count=formulas,
            exhibit_count=8,
            chart_count=7,
            plotly_version=plotly.__version__,
            evidence_bytes=size,
            linter=json.loads(lint.stdout),
            playwright=audit,
            sources_sha256={p.relative_to(ROOT).as_posix(): h for p, h in sources.items()},
            files_sha256={p.relative_to(dest).as_posix(): report.digest(p) for p in files},
        )
        (dest / MANIFEST).write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode())
        (output / "evidence").mkdir(exist_ok=True, parents=True)
        for p in [*files, dest / MANIFEST]:
            shutil.copyfile(p, output / p.relative_to(dest))
    print(f"{output / HTML} | {formulas} formulas | 8 exhibits | {size} evidence bytes | QA passed")
    return manifest
