"""Build the Q3 dispatch readout, matched sensitivities and offline evidence."""

from pathlib import Path
from base64 import b64encode
from zipfile import ZipFile, ZIP_DEFLATED
import json
import markdown
import pandas as pd
from q3_dispatch import CACHE, OUT, GRID, ORDER, sha


def table(d, columns):
    return d[list(columns)].rename(columns=columns).to_markdown(index=False, floatfmt=".2f")


def report():
    r, a, c = [pd.read_csv(OUT / (name + ".csv")) for name in ("metrics", "attribution", "changes")]
    x, f = [pd.read_parquet(CACHE / f"{tag}_half_hours.parquet") for tag in ["flex", "fixed"]]
    for df in [x, f]:
        assert df.index.equals(GRID[5::6]) and df.index.is_unique
    main = "model=='flex' and sample=='main' and period=='Q3'"
    s = r.query(main).set_index("case")
    att = a.query(main).copy()
    ch = c.query(main).set_index(["before", "after"])
    for field in ["flow", "nsw", "qld", "nsw_output", "qld_output", "spread"]:
        assert (
            abs(
                att[field + "_mae_delta"].sum()
                - (s.loc["ALL", field + "_mae"] - s.loc["P", field + "_mae"])
            )
            < 1e-5
        )
    att["range"] = [f"{lo:+.2f} to {hi:+.2f}" for lo, hi in zip(att.flow_lo, att.flow_hi)]
    att["gain"] = -att.flow_mae_delta
    ab = table(
        att,
        dict(
            factor="Forecast",
            flow_mae_delta="Flow MW",
            range="95% flow range",
            nsw_mae_delta="NSW A$/MWh",
            qld_mae_delta="QLD A$/MWh",
        ),
    )
    movements = ch.loc[[("P", k) for k in ["Q", "T", "V", "ALL"]]].reset_index()
    movements["after"] = ["QNI", "Terranora", "VNI", "All three"]
    moved = table(
        movements,
        dict(
            after="Switch",
            flow_mean_abs_change="Flow MW",
            nsw_output_mean_abs_change="NSW output MW",
            nsw_battery_mean_abs_change="NSW batteries MW",
            nsw_mean_abs_change="NSW A$/MWh",
            qld_mean_abs_change="QLD A$/MWh",
        ),
    )

    def scores(z):
        return table(
            z.reset_index(),
            dict(
                case="Case",
                n="Half-hours",
                flow_mae="Flow MW",
                nsw_output_mae="NSW output MW",
                nsw_mae="NSW A$/MWh",
                qld_mae="QLD A$/MWh",
                spread_mae="Spread A$/MWh",
            ),
        )

    mixes = scores(s.loc[ORDER])
    extra = r.query("model=='flex' and sample=='all_scenarios' and period=='Q3'").set_index("case")
    alts = scores(
        extra.loc[
            [
                "ALL",
                "VNI_90d",
                "QNI_90d",
                "Terranora_90d",
                "Terranora_two_year",
                "actual_VNI",
                "actual_QNI",
                "actual_Terranora",
                "observed_inputs",
            ]
        ]
    )
    event = pd.Timestamp("2026-08-09 09:30")
    m = x["actual.common"]
    screened = m & x["actual.pass_all_six"]
    cross = m & f["actual.common"]
    assert (m.sum(), cross.sum(), screened.sum()) == (4406, 4330, 879)
    rows = []

    def compare(data, mask, name):
        row = dict(sample=name, n=int(mask.sum()))
        for field in ["flow", "nsw", "qld", "nsw_output"]:
            for key in ["P", "ALL"]:
                row[field + "_" + key] = (
                    (data.loc[mask, key + "." + field] - data.loc[mask, "actual." + field]).abs().mean()
                )
        rows.append(row)

    compare(x, m, "Full comparison")
    for mon in (7, 8, 9):
        compare(x, m & x["actual.date"].dt.month.eq(mon), ["July", "August", "September"][mon - 7])
    clock = x.index.hour * 60 + x.index.minute
    compare(x, m & (clock > 960) & (clock <= 1260), "16:00–21:00")
    compare(x, screened, "Control screen")
    compare(x, screened & (x.index != event), "Screen minus 9 Aug 09:30")
    compare(x, cross, "Flexible renewables")
    compare(f, cross, "Fixed renewables")
    comp = pd.DataFrame(rows)
    comp.to_csv(OUT / "sensitivity.csv", index=False)

    def pairtable(frame):
        t = frame.copy()
        for key in ["flow", "nsw", "qld"]:
            t[key] = [f"{a:.2f} → {b:.2f}" for a, b in zip(t[key + "_P"], t[key + "_ALL"])]
        return table(
            t, dict(sample="Sample", n="Half-hours", flow="Flow MW", nsw="NSW A$/MWh", qld="QLD A$/MWh")
        )

    event_table = pd.DataFrame(
        [
            dict(
                case=key,
                **{name: x.at[event, key + "." + name] for name in ["vni", "flow", "nsw_output", "nsw"]},
            )
            for key in ["actual", "P", "ALL", "VNI_90d", "actual_VNI"]
        ]
    )
    event_table.to_csv(OUT / "august_event.csv", index=False)
    et = table(
        event_table,
        dict(case="Case", vni="VNI MW", flow="Flow MW", nsw_output="NSW output MW", nsw="NSW A$/MWh"),
    )
    content = f"""# What changed in Q3 dispatch?

**VNI supplied 63% of the reduction in transfer error.** Together, the three recommended forecasts lowered mean absolute error for combined NSW–Queensland flow from **199.36 to 178.06 MW** across 4,406 matching half-hours. All three months improved. NSW price accuracy depended on how the model treated renewables and scarce supply.

This is a **conditional two-region economic dispatch replay**. It clears real final energy offers against historical unit conditions every five minutes. Only the three border inputs are forecast. The results measure their effect inside this simplified dispatch model. They cannot establish live forecasting performance or replicate the full five-region NEMDE solution.

[Download the evidence and scripts](evidence.zip)

## How much did each forecast help?

The table shows changes in mean absolute error (MAE). **Negative means better.** Each change averages the forecast's incremental contribution over all six orders of switching the three forecasts on from persistence. This divides interactions among the forecasts and adds to the total before rounding.

{ab}

The estimated flow gain for QNI is less certain than the other two. Its range includes zero. Ranges are percentiles of 2,000 paired resamples of seven consecutive market days, wrapping across quarter-end. They describe sensitivity within this quarter.

## How much dispatch actually moved

These are mean absolute changes in simulated half-hour values when switching one forecast on alone from persistence. They measure movement, regardless of whether it helped accuracy. NSW battery output is signed net injection and forms part of the NSW total. QLD output moved by the same magnitude as combined flow because its residual demand was fixed.

{moved}

VNI changes the regional energy balance directly. Its forecast moved NSW imports from Victoria by 225.75 MW on average in absolute terms. The two northern links instead change the range of feasible transfers and only move dispatch when the new range affects the solution.

## The eight combinations

P repeats the last complete half-hour strictly before the 30 June 2026 04:00 NEM origin, ending 03:30. Q replaces both QNI limits with **two_years_p50**. T replaces Terranora export with **latest_120d_p50** and signed import with **latest_90d_mean**. V uses **two_years_mean** for net imports over VIC1–NSW1. Letters combine switches. ALL uses the three recommendations. Each forecast uses the market month, weekday or weekend, and half-hour ending time from the prior study. All six five-minute intervals receive the same forecast.

All error columns are MAE against observed dispatch, including the NSW minus QLD price spread.

{mixes}

ALL had the lowest transfer error among these eight. V alone had the lowest NSW price error and TV the lowest QLD price error. With ALL, average simulated prices were A$80.06/MWh in NSW and A$63.73/MWh in QLD. Observed averages were A$74.20 and A$60.98/MWh respectively.

## When the result held

Each cell reads persistence → recommended, in MAE. The evening window includes half-hours ending 16:30 through 21:00. September delivered the largest flow gain but QLD price MAE rose by A$7.50/MWh.

{pairtable(comp.iloc[:5])}

## Price risk and model sensitivity

Re-clearing with historical limits and VNI produced MAEs of 46.16 MW for transfer and A$4.17 and A$3.82/MWh for NSW and QLD over all 4,416 half-hours. A stricter screen requires this control to reproduce combined flow within 35 MW and both prices within A$10/MWh in **each** five-minute interval. Only 13,212 of 26,496 intervals and 879 complete half-hours qualified. This retrospective subset is selective and uses realised outcomes.

{pairtable(comp.iloc[5:])}

The last two rows compare identical half-hours across two dispatch specifications. The main model permits downward redispatch of semi-scheduled generation up to its observed output. Holding that generation fixed increased infeasible five-minute runs with ALL from 11 to 280. Either way transfer error fell by about 24 MW on the shared sample. **The price improvement did not survive both specifications.**

### The false spike on 9 August, half-hour ending 09:30

{et}

The recommended VNI forecast had NSW exporting 104 MW to Victoria when it actually imported 788 MW. The northern border supplied another 202 MW less than observed. NSW had to find about 1,094 MW more from its adjustable fleet. This pushed the simulated NSW price to A$23,200/MWh. The event stays in all headline results. Removing just that half-hour reverses the screened NSW price comparison.

Across the main sample, ALL missed both actual NSW half-hours above A$300/MWh and produced seven false alarms. The largest 1% of errors contributed 48% of NSW absolute price error. **Do not use these prices as a validated scarcity signal.**

## Which alternative deserves another quarter?

**Keep the northern recommendations and test VNI's 90-day mean next.** With the other inputs unchanged, it cut transfer MAE by a further 14.79 MW and NSW price MAE by A$9.13/MWh on the smaller, common 18-scenario sample. It also lowered screened transfer MAE from 194.77 to 169.89 MW on 878 half-hours. This comparison uses Q3 2026 for selection and needs a fresh holdout.

{alts}

The 90d rows replace the named input with its latest 90-day mean, for both endpoints where applicable. Terranora_two_year uses both two-year medians. The actual rows supply the named observed five-minute input in place of the recommendation. They measure sensitivity to perfect information. Observed_inputs supplies all three observed inputs. These cases still re-clear supply. Two further diagnostics in the CSVs test absolute import magnitudes and static ratings with zero VNI exchange.


## Dispatch assumptions and checks

- **Scope.** Market days from 1 July through 30 September, fixed UTC+10. Interval endings run from 1 July 04:05 to 1 October 04:00. Each date is the interval ending minus 4 hours 5 minutes, rounded down to a day. An eligible half-hour requires all six dispatches. The main sample is feasible for all eight switches and the observed control. The alternative comparison requires all 18 cases.
- **Energy balance.** F is northbound NSW to Queensland transfer over QNI and Terranora together. V is net Victorian supply into NSW. NSW adjustable generation equals its observed level plus the change in F minus the change in V. Queensland generation changes by the negative of the change in F. Residual demand, other injections and historical losses stay fixed. There is no incremental link loss model or Victorian re-clear.
- **Network.** F lies between the sums of the signed lower and upper endpoints. The two parallel links have no unique split here, so attribution measures the effect of each input on total transfer. Reported limits are dispatch outputs and can imply forced flow. They do not measure maximum secure transfer capacity. In 270 intervals an observed pair crossed, including small rounding differences. In controls using that pair the affected link was pinned to its observed flow. No forecast pair crossed.
- **Offers.** Final ten-band energy offers, with prices adjusted for unit loss factors, are matched by trading date, unit, service and direction following [AEMO's BIDDAYOFFER_D key definition, section 5.9.2](https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024_markedup.pdf#page=83). Online scheduled generators, bidirectional storage and eligible downward renewable bids can move within initial MW ramps, availability and bid volumes. Fast-start modes, minimum loads and observed regulation plus maximum contingency awards restrict the range. Storage also uses initial energy and efficiency. Units outside the eligible range stay at observed dispatch.
- **Clearing.** Each interval starts from historical conditions. Clear the pooled merit order with equal-price quantities shared proportionally, then enforce the border range and re-clear each region if constrained. No commitment optimization, sequential storage simulation, generic network constraints or frequency-service co-optimization. Final bids and unit conditions were unavailable at the June origin.
- **Coverage.** Persistence had 25 infeasible five-minute solves and ALL had 11, leaving 4,409 and 4,412 complete half-hours individually. The latter imbalance totalled 136.57 MWh in absolute terms. It represents model infeasibility, with no inference about actual unserved energy. No artificial shortage price was assigned.
- **Verification.** Two renewable specifications × 18 cases × 26,496 intervals gave 953,856 solves. All 844 sampled linear programs agreed on objective within 0.00000002. One marginal price differed by A$2.50/MWh at a bid breakpoint on 4 August at 13:40. The dispatch uses the last accepted band at the breakpoint.

## Reproduction and data

The evidence ZIP includes sources.csv with SHA-256 digests, archive coverage and [AEMO MMSDM archive](https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/) links. The October DISPATCHLOAD digest covers the downloaded prefix only. The local native dispatch panel supplies the observed prices, flows and limits. The previous study supplies forecast_profiles.csv. Both are listed in sources.csv.

Run from the project root with those local dependencies available, using Python 3.11 and the project environment. The first step fetches missing offer, registration and unit state extracts. The next steps build both stacks, solve, score and regenerate this report.

    python -B scripts/q3_dispatch_inputs.py
    python -B scripts/q3_dispatch_stack.py
    python -B scripts/q3_dispatch.py
    python -B scripts/q3_dispatch_score.py
    python -B scripts/q3_dispatch_report.py

Use metrics.csv for MAE, bias (simulation minus observation), tails and price events. Changes.csv records direct switches, attribution.csv shares the interactions, and coverage.csv records infeasibility. In half_hours.csv and fixed_half_hours.csv, filter actual.common for the eight-way comparison and actual.common_all for alternatives. Intersect either with actual.pass_all_six for the control screen. Slack records absolute model imbalance in MW. Blank price or output cells indicate incomplete half-hours. The LP checks, matched sensitivities and August example are included.
"""
    md = OUT / "dispatch_report.md"
    md.write_text(content, encoding="utf8")
    files = (
        sorted(p for p in OUT.glob("*.csv") if p.name != "lp_checks.csv")
        + [md]
        + sorted(Path("scripts").glob("q3_dispatch*.py"))
    )

    def digest(paths):
        return {p.name: sha(p.read_bytes()) for p in paths}

    bundle = OUT / "evidence.zip"
    with ZipFile(bundle, "w", compression=ZIP_DEFLATED) as archive:
        for p in files:
            archive.write(p, arcname=p.name)
        archive.writestr("sha256.json", json.dumps(digest(files), indent=2))
    payload = b64encode(bundle.read_bytes()).decode()
    body = markdown.markdown(content, extensions=["tables"])
    body = body.replace(
        'href="evidence.zip"', f'download="evidence.zip" href="data:application/zip;base64,{payload}"'
    )
    body = body.replace("<table>", '<div class="scroll" tabindex="0"><table>').replace(
        "</table>", "</table></div>"
    )
    bars = "".join(
        f'<div class="row"><b>{v.factor}</b><span><i style="width:{v.gain/15*100:.2f}%"></i></span><strong>{v.gain:.2f} MW</strong></div>'
        for v in att.itertuples()
    )
    chart = (
        f"<figure><figcaption>Reduction in combined transfer MAE by forecast</figcaption>{bars}</figure>"
    )
    body = body.replace("<h2>", chart + "<h2>", 1)
    css = """
    *{box-sizing:border-box}body{margin:0;background:#f8f7f2;color:#172d3d;font:17px/1.56 system-ui,sans-serif}
    main{max-width:1000px;margin:auto;padding:42px 36px 90px}h1,h2{font-family:Georgia,serif;line-height:1.1;letter-spacing:-.03em}
    h1{font-size:clamp(42px,6vw,70px);margin:18px 0 24px;max-width:790px}
    h2{font-size:clamp(30px,4vw,42px);margin:48px 0 18px;border-top:1px solid #b2c3c5;padding-top:26px}
    p,li{max-width:825px;overflow-wrap:anywhere}li{margin:12px 0}p:first-of-type{font-size:1.21em}
    a{color:#00655d}a[download]{display:inline-block;background:#133647;color:white;padding:12px 18px;border-radius:5px;text-decoration:none;font-weight:650}
    header{font-size:13px;letter-spacing:.12em;color:#02655a;font-weight:800}
    .scroll,pre{overflow:auto}table{white-space:nowrap;font-size:14px;width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
    th,td{padding:10px 12px;border-bottom:1px solid #dce3e5}th{background:#17394b;color:white}
    tr:nth-child(odd){background:#fff}tbody tr:hover{background:#d5f2e6}td:first-child,th:first-child{position:sticky;left:0;background:#e0ebeb;color:#113445;font-weight:650}
    figure{background:white;padding:24px;margin:30px 0}figcaption{font-weight:700;margin-bottom:18px}.row{display:grid;grid-template-columns:6em 1fr 6em;align-items:center;gap:10px;margin:11px 0;font-variant-numeric:tabular-nums}.row strong{text-align:right}
    .row span{background:#ecf1f2}.row i{display:block;height:20px;background:#15766c}.row:last-child i{background:#143e54}
    pre{background:#143e54;color:white;padding:16px;font-size:14px}
    @media(max-width:620px){main{padding:26px 15px 50px}body{font-size:16px}figure{padding:14px}.row{font-size:13px;gap:6px}ul{padding-left:18px}table{font-size:13px}td,th{padding:9px}}
    @media print{.scroll{overflow:visible}table{font-size:9px}td,th{padding:4px}a[download]{display:none}figure,tr{break-inside:avoid}}
    """
    page = OUT / "dispatch_report.html"
    page.write_text(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Q3 2026 | NSW and Queensland dispatch</title><style>{css}</style><main><header>NEM &nbsp; / &nbsp; Q3 2026 &nbsp; / &nbsp; DISPATCH REPLAY</header>{body}</main></html>',
        encoding="utf8",
    )
    (OUT / "manifest.json").write_text(json.dumps(digest(files + [bundle, page]), indent=2))
    print(page, bundle.stat().st_size)


if __name__ == "__main__":
    report()
