"""Build a small, shareable day-ahead briefing from a verified monitor snapshot."""

import argparse
from collections import defaultdict
import csv
from datetime import date
import gzip
import json
from math import isclose
from pathlib import Path
import platform
from statistics import median

from pd_washouts.forward import (
    checks,
    drivers,
    evaluation,
    feed,
    market,
    supply,
    native_supply,
)
from pd_washouts.forward.feed import sha, save, pack
from pd_washouts.forward.cap import BASIS, quarter
from scripts.report_theme import report_theme as theme

HERE = Path(__file__).parent
SHARED = HERE.parent / "pd_washouts" / "forward"
REGIONS = ["QLD1", "NSW1"]
CASES = ["A", "B"]


def dollars(x, places=0):
    return "—" if x is None else f"\u0024{x:,.{places}f}"


def signed(x):
    return f"{x:+,.1f}"


def cap_rate(row, day, j):
    """Read one half-hour's contribution, including pre-quarter snapshot formats."""
    contract = quarter(day)
    if row.get("cap_basis"):
        if (
            row["cap_basis"] != BASIS
            or row.get("cap_unit") != "$/MWh"
            or row.get("quarter") != contract.label
            or int(row["quarter_intervals"]) != contract.intervals
        ):
            raise ValueError("Incompatible cap contract")
        return float(row["cap"])
    if int(row.get("n", 1)) != 1:
        raise ValueError("Use individual intervals for old snapshots")
    if row.get("cap_unit", "$/MW") not in ("$/MW", "$/MWh"):
        raise ValueError("Unknown cap unit")
    hours = 0.5 if row.get("cap_unit") == "$/MWh" else 1.0
    return (
        float(row["cap"]) * hours / (contract.days * 24)
        if j <= contract.last_period
        else 0.0
    )


def shortcut(value, b):
    """Scale by the user's $0.88 per full five-minute spike convention."""
    q = quarter(b["day"])
    return value * q.intervals * 0.88 / (b["limits"][1] - 300)


def compose_shift(history, key, case):
    """Decompose the median regional sum. Never take a separate median per unit."""
    profiles = {d: h["series"][key] for d, h in history.items()}
    values = [x[case] for x in profiles.values()]
    if len(values) != 3:
        raise ValueError("The briefing requires three complete reference stacks")
    amount = median(values)
    dates = [d for d, x in profiles.items() if x[case] == amount]
    moves = defaultdict(float)
    for d in dates:
        for u, _, _, a, b in profiles[d]["units"]:
            moves[u] += (a if case == "A" else b) / len(dates)
    if not isclose(sum(moves.values()), amount, abs_tol=1e-6):
        raise ValueError(f"Unreconciled MW at {key}")
    return dates, {u: round(m, 6) for u, m in moves.items() if m}, amount


def read_rows(folder, name):
    with (folder / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def observed_stack(day, profile):
    """Preserve offsetting units, even when a region's net movement is zero."""
    units = [[u, a, b] for u, _, _, a, b in profile["units"] if a or b]
    for i, m in enumerate(CASES, 1):
        if not isclose(sum(u[i] for u in units), profile[m], abs_tol=1e-6):
            raise ValueError(f"Unreconciled {m} generator contributions on {day}")
    return dict(
        date=day,
        seq=profile["seq"],
        matched=len(profile["units"]),
        units=units,
        A=profile["A"],
        B=profile["B"],
    )


def clock(j):
    return (feed.start("2000-01-01") + feed.HALF * j).strftime("%H:%M")


def grid_pair(mw):
    grid = evaluation.GRID
    return (
        max((v for v in grid if v <= mw), default=grid[0]),
        min((v for v in grid if v >= mw), default=grid[-1]),
    )


def validate_snapshot(folder):
    man = json.loads((folder / "manifest.json").read_bytes())
    hashes = {name: sha(folder / name) for name in ("latest.csv", "evidence.json.gz")}
    if any(man["outputs"][name] != digest for name, digest in hashes.items()):
        raise ValueError("Snapshot digest mismatch")
    data = json.loads(gzip.decompress((folder / "evidence.json.gz").read_bytes()))
    runs = data["days"][data["target"]]["runs"]
    if (
        data["ids"] != market.IDS
        or data["sources"] != man["sources"]
        or not runs
        or (runs[-1]["seq"], runs[-1]["run"]) != (man["seq"], man["run"])
        or any([p["j"] for p in run["points"]] != list(range(1, 49)) for run in runs)
    ):
        raise ValueError("Expected a verified, complete day-ahead sensitivity grid")
    if any(
        data["history"][ref]["published"] > runs[0]["issue"] for ref in data["refs"]
    ):
        raise ValueError("Reference stack not published for opening run")
    source = {s["file"]: s for s in data["sources"]}
    for run in runs:
        for k in ("pd", "sens"):
            row = source[run[k]]
            if (
                row["kind"] != k
                or row["issue"] > run["issue"]
                or row["receipt"] > run["receipt"]
                or sha(feed.RAW / row["file"]) != row["sha256"]
            ):
                raise ValueError("Mismatched issue, receipt or source file")
    return man, data, hashes


def interval_cases(data, stacks, diagnostic, availability, latest):
    target = data["days"][data["target"]]["runs"]
    last = target[-1]
    refs = data["refs"]
    for i, region in enumerate(REGIONS):
        for point in last["points"]:
            j = point["j"]
            key = f"{region}/{j}"
            scenarios = []
            for day in refs:
                h = data["history"][day]
                obs = h["series"][f"{key}/{last['k']}"]
                observed_stack(day, obs)
                stack = stacks[day][key]
                driver = diagnostic[f"{day}/{key}"]
                if driver["seq"] != stack["seq"] or stack["seq"] != obs["seq"]:
                    raise ValueError("Vintage mismatch at " + key)
                for m in CASES:
                    row = latest[region, j, m, day]
                    if (
                        row["seq"] != last["seq"]
                        or row["run"] != last["run"]
                        or not isclose(float(row["mw"]), obs[m], abs_tol=1e-6)
                        or not isclose(
                            float(row["base"]), point["z"][0][i], abs_tol=1e-6
                        )
                    ):
                        raise ValueError("Unreconciled historical offer profile")
                    if "low_mw" in row:
                        lo, hi = grid_pair(obs[m])
                        if (lo, hi) != (float(row["low_mw"]), float(row["high_mw"])):
                            raise ValueError("Grid mismatch")
                        line = [a[i] for a in point["z"][1 + 7 * i : 8 + 7 * i]]
                        line.insert(4, point["z"][0][i])
                        for field, mw in [
                            ("low_price", lo),
                            ("high_price", hi),
                            ("price", min([lo, hi], key=abs)),
                        ]:
                            if not isclose(
                                float(row[field]),
                                line[evaluation.GRID.index(mw)],
                                abs_tol=1e-6,
                            ):
                                raise ValueError("Price is not the published scenario")
                        if not isclose(
                            cap_rate(row, data["target"], j),
                            quarter(data["target"]).pd(float(row["price"]), j),
                            abs_tol=1e-8,
                        ):
                            raise ValueError("Inconsistent cap $/MWh")
                units = []
                for uid, party, before, after, why, a, b, delta, u, v, screen in stack[
                    "units"
                ]:
                    units.append(
                        dict(
                            uid=uid,
                            party=party,
                            reason=why,
                            A=a,
                            B=b,
                            change=delta,
                            before=h["ladders"][u],
                            after=h["ladders"][v],
                            screen=screen,
                            st=availability.get(f"{day}/{j}/{uid}"),
                        )
                    )
                shifts = []
                for run in target:
                    hist = h["series"].get(f"{key}/{run['k']}")
                    shifts.append(
                        [hist["A"], hist["B"]]
                        if hist and hist["units"]
                        else [None, None]
                    )
                actual = data["days"][day]["actual"][str(j)][i]
                own = next(
                    r
                    for r in data["days"][day]["runs"]
                    if r["seq"] == stack["seq"] and r["k"] == last["k"]
                )
                own_point = next(p for p in own["points"] if p["j"] == j)
                scenarios.append(
                    dict(
                        **{k: v for k, v in stack.items() if k != "units"},
                        day=day,
                        units=units,
                        A=obs["A"],
                        B=obs["B"],
                        driver=driver,
                        shifts=shifts,
                        actual=actual,
                        own=own_point,
                    )
                )
            yield dict(j=j, end=clock(j), region=region, scenarios=scenarios)


def assemble(folder):
    man, data, hashes = validate_snapshot(folder)
    day = data["target"]
    obj = data["days"][day]
    runs = obj["runs"]
    last = runs[-1]
    latest = {
        (x["region"], int(x["period"]), x["measure"], x["reference"]): x
        for x in read_rows(folder, "latest.csv")
        if x["mode"] == "Remaining"
    }
    p5, st, extra = checks.inputs(
        data.get("hold"), data["refs"], checks.holdout_issues(data)
    )
    print("Reconciling historical offers, paired battery legs and ramp screens")
    stacks = supply.build_supply(data)
    print("Checking driver MW against published prices")
    diagnostic = drivers.build_drivers(data, supply=stacks)
    rows = list(interval_cases(data, stacks, diagnostic, st, latest))
    native = native_supply.build_native(data, stacks)
    for row in rows:
        for case in row["scenarios"]:
            case["native"] = native[case["day"]][f"{row['region']}/{row['j']}"]
    print("Evaluating matched holdout")
    score = evaluation.evaluate(data, p5)
    used = drivers.driver_sources()
    meta = data["history"][data["refs"][0]]["units"]
    payload = dict(
        day=day,
        refs=data["refs"],
        runs=runs,
        seq=last["seq"],
        issue=last["issue"],
        receipt=last["receipt"],
        rows=rows,
        score=score,
        meta=meta,
        p5=p5,
        limits=data["limits"],
        gaps=obj["gaps"],
        pending=obj["pending"],
        errors=data["errors"],
        sources=extra,
        coefficients=used,
        actualHold=data["days"][data["hold"]]["actual"] if data.get("hold") else {},
        timing={d: [v["published"], v["receipt"]] for d, v in data["history"].items()},
    )
    return payload, man, hashes


def overview(b):
    run = b["runs"][-1]
    result = []
    for i, region in enumerate(REGIONS):
        prices = [p["z"][0][i] for p in run["points"]]
        high = sum(x > 300 for x in prices)
        cap = quarter(b["day"]).profile(run["points"], i)
        peak = prices.index(max(prices)) + 1
        result.append(
            dict(region=region, high=high, cap=cap, peak=peak, price=max(prices))
        )
    return result


def changes(b):
    current = b["runs"][-1]
    lines = []
    for i, region in enumerate(REGIONS):
        surviving = [
            clock(p["j"])
            for p in current["points"]
            if p["z"][0][i] > 300 and p["z"][7 + 7 * i][i] >= 300
        ]
        text = f"{region[:3]} has {len(surviving)} high PD periods still at or above $300/MWh in the +500 MW local relief test."
        if surviving:
            text += (
                " These end at "
                + ", ".join(surviving[:-2] + [" and ".join(surviving[-2:])])
                + " NEM."
            )
        if len(b["runs"]) > 1:
            previous = b["runs"][-2]

            def rate(run):
                return quarter(b["day"]).profile(run["points"], i)

            text += f" The projected quarter contribution moved from {dollars(rate(previous),4)} at {previous['issue'][11:16]} to {dollars(rate(current),4)}/MWh at {current['issue'][11:16]}."
        lines.append(text)
    return lines


def summary(b):
    day = date.fromisoformat(b["day"]).strftime("%A %d %B %Y")
    all_stacks = [s for x in b["rows"] for s in x["scenarios"]]
    support = [s["driver"] for s in all_stacks if s["driver"]["residual"] is not None]
    return dict(
        day=day,
        n=len(all_stacks),
        early_change=sum(
            any(n[4] is not None and n[4] != s["B"] for n in s["native"][:5])
            for s in all_stacks
        ),
        opposite=sum(
            any(n[4] is not None and n[4] * s["B"] < 0 for n in s["native"][:5])
            for s in all_stacks
        ),
        native=sum(len(s["native"]) for s in all_stacks),
        known=len(support),
        closed=sum(x["residual"][0] <= 0 <= x["residual"][1] for x in support),
        matched=sum(s["matched"] for s in all_stacks),
        screened=sum(s["screened"] for s in all_stacks),
        registered=sum(s["registered"] for s in all_stacks),
        bdu=sum(s["bduMatched"] for s in all_stacks),
        allBDU=sum(s["bduTotal"] for s in all_stacks),
        checks=sum(
            l["rhsMW"] is not None for s in all_stacks for l in s["driver"]["links"]
        ),
        st=sum(u["st"] is not None for s in all_stacks for u in s["units"]),
    )


def markdown(b, totals, stats):
    contract = quarter(b["day"])
    lines = [
        "# QLD and NSW PD washout",
        "",
        f"Use the [offline charts](index.html) to see which generators moved MW and how the published price tests respond for {stats['day']}.",
        "",
        f"Paired run {b['seq']} issued {b['issue']}, received {b['receipt']} NEM (UTC+10). At capture, {len(b['runs'])} complete pairs and {len(b['pending'])} pending.",
        "",
        "|Region|PD above $300|Peak end|Peak $/MWh|Quarter add $/MWh|At $0.88 per spike|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for t in totals:
        lines.append(
            f"|{t['region'][:3]}|{t['high']}/48|{clock(t['peak'])}|{t['price']:,.2f}|{t['cap']:,.4f}|{shortcut(t['cap'],b):,.4f}|"
        )
    lines += [
        "",
        f"The {contract.label} cap column is the payout contributed by these deliveries. Each five-minute price adds its positive excess above $300 divided by {contract.intervals:,}. The optional shortcut scales each full spike to $0.88. [ASX cap specifications](https://www.asx.com.au/content/dam/asx/markets/trade-our-derivatives-market/derivatives-market-overview/energy-derivatives/australian-electricity-fact-sheet.pdf#page=12).",
        "",
        *changes(b),
        "",
        "## Peak intervals across the three separate days",
        "",
        "A measures minimum repricing across $300. B measures the change in available generation offered below $300. Both use the final five-minute offer only. Positive MW is relief. Read the two cases separately.",
        "",
        "|Region|End|Reference|Case|Shift MW|Test MW|Published $/MWh|Quarter add $/MWh|Excess MW|Largest unit changes (MW)|",
        "|---|---|---|---|---:|---|---|---|---:|---|",
    ]
    for i, t in enumerate(totals):
        row = next(
            x for x in b["rows"] if x["region"] == t["region"] and x["j"] == t["peak"]
        )
        z = b["runs"][-1]["points"][row["j"] - 1]["z"]
        line = [x[i] for x in z[1 + i * 7 : 8 + i * 7]]
        line.insert(4, z[0][i])
        for s in row["scenarios"]:
            for case in CASES:
                shifts = list(dict.fromkeys(grid_pair(s[case])))
                values = [line[evaluation.GRID.index(m)] for m in shifts]
                excess = s[case] - max(-1000, min(500, s[case]))
                top = sorted(
                    [u for u in s["units"] if u[case]], key=lambda u: -abs(u[case])
                )[:3]
                leaders = (
                    ", ".join(f"{u['uid']} {u[case]:+g}" for u in top)
                    or "No matched move"
                )
                fmt = lambda a: " / ".join(f"{v:,.2f}" for v in a)
                adds = " / ".join(f"{contract.pd(v, row['j']):.5f}" for v in values)
                lines.append(
                    f"|{t['region'][:3]}|{row['end']}|{s['day']}|{case}|{s[case]:+g}|{fmt(shifts)}|{fmt(values)}|{adds}|{excess:+g}|{leaders}|"
                )
    lines.extend(
        [
            "",
            "Prices are discrete AEMO demand-offset tests. The exact intermediate response and the effect of any excess MW are unknown. Each PD price represents six five-minute slots. Actuals use each dispatch price separately. The day adds its interval contributions to the quarter.",
            "",
            f"Earlier five-minute B shifts differ from the sixth interval in {stats['early_change']} of {stats['n']} historical region-periods. In {stats['opposite']} at least one had the opposite sign.",
            "",
            f"Across {stats['n']} historical region-periods, {stats['matched']:,} of {stats['registered']:,} mapped non-battery observations matched. {stats['bdu']:,} of {stats['allBDU']:,} battery observations had verified bid pairs. The diagnostic residual includes zero on {stats['closed']} of {stats['known']} supported rows. In {stats['known']-stats['closed']} supported rows the residual excludes zero. For {stats['n']-stats['known']} rows the inverse or subtotal is unavailable.",
            "",
            "## Validation",
            "",
        ]
    )
    for r, v in b["score"]["regions"].items():
        lines.append(
            f"- {r[:3]} keeps {v['scoredSpikes']} of {v['rawSpikes']} high PD issue-deliveries on the common grid. Distinct periods with realised spikes total {v['actualSpikes']}. {v['p5Scores'][0]['n']} periods support a matched P5 comparison."
        )
    lines.extend(
        [
            "",
            "The holdout uses publication times as proxies. One day cannot establish calibration. Verified base and sensitivity re-solves, price-setter files, portfolio contracts and net positions are missing. Generator MW do not establish who caused a price move.",
            "",
            "[AEMO scenario definitions](https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/pre-dispatch-sensitivities.pdf#page=4) and the [input and output hashes](manifest.json) document the evidence.",
            "",
        ]
    )
    return "\n".join(lines)


def render(b, man):
    contract = quarter(b["day"])
    spike = (b["limits"][1] - 300) / contract.intervals
    t = summary(b)
    totals = overview(b)
    metrics = "".join(
        theme.metric(
            f"{r['region'][:3]} above $300",
            f"{r['high']} / 48",
            f"Peak {dollars(r['price'],2)} at {clock(r['peak'])}",
        )
        + theme.metric(
            f"{r['region'][:3]} · {contract.label} cap add",
            dollars(r["cap"], 4),
            f"$/MWh · {dollars(shortcut(r['cap'],b),4)} at $0.88 per spike",
        )
        for r in totals
    )
    hero = theme.hero(
        "Eastern NEM  /  " + t["day"],
        "QLD and NSW",
        "Will the PD spikes wash out?",
        "See which generators moved MW on each reference day. Compare those moves with the prices AEMO tested for each half-hour.",
        [
            f"PD {b['seq']}",
            f"Issued {b['issue']} NEM",
            f"Received {b['receipt']} NEM",
            f"{len(b['runs'])} paired runs",
            (
                f"Pending pairs · {len(b['pending'])}"
                if b["pending"]
                else "Research scenarios"
            ),
        ],
    )
    links = [
        ("day", "Daily profile"),
        ("prices", "Price tests"),
        ("moves", "Generators"),
        ("supply", "Offer curves"),
        ("history", "Historical checks"),
        ("skill", "Forecast skill"),
        ("audit", "Evidence"),
    ]
    nav = "".join(f'<a href="#{key}">{label}</a>' for key, label in links)
    sections = "".join(f'<section id="{key}"></section>' for key, _ in links[:-1])
    css = (HERE / "pd_brief.css").read_text(encoding="utf8")
    code = "\n".join(
        p.read_text(encoding="utf8")
        for p in [SHARED / "engine.js", HERE / "pd_brief.js"]
    )
    encoded = pack(b).decode().replace("<", r"\u003c")
    body = f"""<style>{css}</style>{hero}<nav>{nav}</nav><div class="metrics">{metrics}</div>
    <p class="note">These deliveries add to the {contract.label} cap payout. One five-minute spike at {dollars(b['limits'][1])}/MWh contributes {dollars(spike,4)}/MWh after the $300 strike. The smaller labels use your $0.88 shortcut. Both measures exclude earlier days and premiums.</p>
    <div class="release">{"".join("<p>"+line+"</p>" for line in changes(b))}</div>
    <div class="controls" id="controls"></div><div id="alert" role="status">Loading local observations...</div>
    {sections}
    <section id="audit"><div class="section-kicker">07 / Methods and coverage</div>
    <h2>Which results can you use?</h2>
    <div class="findings">
    {theme.finding(1,"Offer coverage",f"{t['matched']:,} of {t['registered']:,} mapped non-battery observations match across {t['n']} region-periods. {t['screened']:,} have a ramp and reserve screen. The mapping includes loads and inactive units. Each period counts separately.")}
    {theme.finding(2,"Storage and availability",f"{t['bdu']:,} of {t['allBDU']:,} battery records have both verified bid directions. {t['st']:,} conventional matches also have a prior STPASA record. Unmatched MW remain unknown.")}
    {theme.finding(3,"What is unexplained",f"Of {t['n']} historical checks, {t['known']} have an inverse grid comparison. Only {t['closed']} of those residual intervals include zero. {t['checks']} link checks have comparable equation factors.")}
    </div>
    <div class="table-wrap"><table><thead><tr><th>Test</th><th>Evidence</th><th>Conclusion</th></tr></thead><tbody>
    <tr><td>T1. Base replication</td><td>No paired PD and dispatch solver inputs verified</td><td>Untested. No replication rate.</td></tr>
    <tr><td>T2. Shock replication</td><td>Published prices only</td><td>Untested. No 10 MW re-solves.</td></tr>
    <tr><td>T3. Offers versus demand</td><td>No location-matched re-solves</td><td>Equivalence remains an assumption.</td></tr>
    <tr><td>T4. Realised relief</td><td>{t['known']} inverse checks, {t['closed']} include zero residual</td><td>Partial diagnostic. No independent closed relief.</td></tr>
    <tr><td>T5. Forecast skill</td><td>See empirical scores above</td><td>One held-out day cannot validate probabilities.</td></tr>
    <tr><td>T6. Information timing</td><td>Backfilled historical files</td><td>Publication proxy only. No verified live score.</td></tr>
    <tr><td>T7. Two-sided sample</td><td>All periods with six prices</td><td>Includes low PD followed by spikes.</td></tr>
    </tbody></table></div>
    <details open><summary>What the prices mean</summary>
    <p>Each extra MW of supply is treated as one MW less local demand. Constraint location can break that equivalence. Each observed shift is paired with neighbouring published tests. Their prices can reverse and do not bound every intermediate solution. Additional MW outside the grid remain unpriced.</p>
    <p>The trading day starts at 04:00 NEM time (UTC+10). Times mark period ends. The first PD and sensitivity pair sets the frozen profile. Subsequent pairs use the historical MW still to come at the same nominal lead. The primary scenarios keep one date throughout the day. A and B overlap. Adding them would double count offers.</p>
    <p>The <a href="https://www.asx.com.au/content/dam/asx/markets/trade-our-derivatives-market/derivatives-market-overview/energy-derivatives/australian-electricity-fact-sheet.pdf#page=12">ASX $300 base-load cap</a> spreads the positive excess across {contract.intervals:,} five-minute periods in {contract.label} ({contract.days} days). Each five-minute contribution is max(price minus $300, zero) divided by {contract.intervals:,}. A full half-hour at {dollars(b['limits'][1])} contributes {dollars(6*spike,4)}/MWh. Each PD price stands in for six slots. Realised payout uses each dispatch price separately. Add across deliveries only, never across alternative PD runs. Only deliveries inside the selected calendar quarter count. The shortcut divides each positive excess by {dollars(b['limits'][1]-300)} and multiplies by $0.88 per five minutes. A washout needs PD above $300 and all six prices below $300. The forward grid alone cannot establish that event.</p></details>
    <details><summary>Attribution limits and data gaps</summary>
    <p>The regional curve covers matched units in the fixed study mapping. A unit's tracked offer timestamp identifies its version. No independent per-run bid cutoff was verified. The participant on an offer can differ from the commercial controller. No verified tolling, hedge length or planned-outage classification enters the replay. STPASA differences alone cannot establish withdrawal or intent.</p>
    <p>There is no verified price-setter archive for these deliveries in this build. Portfolio totals describe offer changes. Without replicated PD and dispatch solutions, the model cannot separate MW error, offer-versus-demand error and remaining price error. Shapley attribution and finer re-solves remain disabled.</p>
    <p>The three dates provide no seasonal comparison. Longer history, reserve-margin conditioning and verified book positions are needed to estimate a general response. The within-unit analysis below the scores is exploratory.</p></details>
    <details class="sources"><summary>Sources, timing and exports</summary>
    <p>Paired issues use the later file creation time. Receipt is the later local arrival. The source manifest covers {len(man['sources'])} snapshot files, {len(b['sources'])} additional issue-matched archives and {len(b['coefficients'])} standing-constraint files. Target gaps {len(b['gaps'])}, pending pairs {len(b['pending'])}, acquisition errors {len(b['errors'])}.</p>
    <p><a href="https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/dispatch/policy_and_process/pre-dispatch-sensitivities.pdf#page=4">AEMO demand offsets, table 1</a> · <a href="https://nemweb.com.au/Reports/CURRENT/PredispatchIS_Reports/">PD reports</a> · <a href="https://nemweb.com.au/Reports/CURRENT/Predispatch_Sensitivities/">Sensitivities</a> · <a href="https://nemweb.com.au/Reports/CURRENT/P5_Reports/">P5 reports</a> · <a href="https://nemweb.com.au/Reports/CURRENT/STPASA_DUIDAvailability/">STPASA</a> · <a href="https://nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/2026/">NEMDE archive</a></p>
    <div id="files"></div></details></section>
    <footer>Prices and cap exposure in AUD/MWh. Positive offer shifts mean more supply. All plots and downloads run offline.</footer>
    <script id="evidence" type="application/json">{encoded}</script><script>{code}</script>"""
    return theme.render_page(
        "QLD and NSW PD washout | " + t["day"], body, plotly=False
    ), markdown(b, totals, t)


def build(folder, out):
    if checks.storage() + 50_000_000 > checks.CAPACITY:
        raise ValueError("Insufficient remaining space in the 2 GB study budget")
    b, man, inputs = assemble(folder)
    html, md = render(b, man)
    files = [
        Path(__file__),
        HERE / "pd_brief.css",
        HERE / "pd_brief.js",
        SHARED / "engine.js",
        *(
            SHARED / p
            for p in (
                "cap.py",
                "supply.py",
                "native_supply.py",
                "drivers.py",
                "evaluation.py",
                "checks.py",
                "feed.py",
                "history.py",
                "market.py",
            )
        ),
        SHARED.parent / "bids.py",
        Path(theme.__file__),
        Path(theme.__file__).with_name("report.css"),
    ]
    payloads = {"index.html": html.encode(), "REPORT.md": md.encode()}
    import hashlib

    outputs = {k: hashlib.sha256(v).hexdigest() for k, v in payloads.items()}
    manifest = dict(
        target=b["day"],
        cap_unit="$/MWh",
        cap_contract=quarter(b["day"]).metadata(),
        shortcut_per_full_spike=0.88,
        seq=b["seq"],
        header=b["issue"],
        receipt=b["receipt"],
        asof=man["asof"],
        references=b["refs"],
        paired_runs=len(b["runs"]),
        pending_sequences=b["pending"],
        missing_slots=b["gaps"],
        source_count=len(man["sources"]),
        sources=man["sources"],
        supplements=b["sources"],
        standing=b["coefficients"],
        coverage=summary(b),
        snapshot=folder.name,
        snapshot_manifest_sha256=sha(folder / "manifest.json"),
        inputs=inputs,
        generator={p.name: sha(p) for p in files},
        theme=theme.VERSION,
        python=platform.python_version(),
        rebuild=f"python -m scripts.pd_forward_brief --snapshot local_exports/pd_forward/{b['day']}/{folder.name}",
        outputs=outputs,
    )
    payloads["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    if checks.storage() + sum(map(len, payloads.values())) > checks.CAPACITY:
        raise ValueError("Report exceeds remaining study budget")
    for name, content in payloads.items():
        save(out / name, content)
    print(out / "index.html", summary(b), checks.storage(), "study bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    folder = args.snapshot or Path(
        json.loads(Path("local_exports/pd_forward/latest.json").read_bytes())["folder"]
    )
    target = json.loads((folder / "manifest.json").read_bytes())["target"]
    build(
        folder,
        args.out
        or Path("reports/pd_washouts") / (target.replace("-", "") + "_forward"),
    )
