"""Descriptive bid, control and payout summaries. No fitted revenue attribution."""
from collections import Counter, defaultdict
from statistics import fmean
from .stages import eligible

FIELDS = ("floor","low","at_300","high","near_voll","avail","low_limited","target")
GROUP = ("region","anchor","direction","portfolio","technology")

PORTFOLIO_LABELS = {
    "CLEANCO": "CleanCo",
    "CleanCo": "CleanCo",
    "B2PS": "Braemar 2 (B2PS)",
    "NEWGEN": "Braemar 1 (NEWGEN)",
    "DELTA": "Vales Point (DELTA)",
    "SITHE": "Smithfield (SITHE)",
    "ERMPOWER": "Oakey (ERMPOWER)",
    "EEQGEN": "EEQGEN",
    "QGCSALE1": "QGC (QGCSALE1)",
    "CAPTPL": "Callide / Millmerran (CAPTPL)",
    "METPL": "Millmerran (METPL)",
    "GSPOWER": "GSPOWER",
    "RATCHTOW": "Townsville (RATCHTOW)",
    "YARWUN": "Yarwun (YARWUN)",
}


def portfolio_label(name):
    if not name:
        return "Unverified"
    return PORTFOLIO_LABELS.get(str(name), str(name))


def classify_rebid_theme(reason):
    text = (reason or "").upper()
    if any(k in text for k in ("OUTAGE", "CAPABILITY", "FURNACE", "FAN", "EMISSION", "FILTER", "CONDENSATE", "TUBE", "TRIP", "UNIT", "PLANT", "MILL", "BOILER", "DERAT")):
        return "Plant / Outage & Capability"
    if any(k in text for k in ("P5 ", "P5MIN", "MARKET CONDITION CHANGED", "RRP CHANGE", "DEMAND ")):
        return "P5 / Market-Condition Auto-Rebid"
    if any(k in text for k in ("PD ", "PD@", "PRICE FORECAST", "INTERNAL MODEL", "OPERATING PROFILE", "PRE-DISPATCH")):
        return "PD Price / Forecast Response"
    if any(k in text for k in ("AMBIENT", "TEMP", "COAL CV", "FUEL", "WEATHER", "SOLAR", "WIND")):
        return "Ambient / Fuel / Thermal Limit"
    if any(k in text for k in ("CONTRACT", "PORTFOLIO", "HEDGE", "COMMERCIAL")):
        return "Contract / Portfolio Position"
    return "Other / General Rebid"


def daily_impact(e):
    rows=[]
    for region in ("QLD1","NSW1"):
        d=[r for r in e["daily"] if r["region"]==region]
        b=[r for r in e["blocks"] if r["region"]==region]
        hits=[r for r in b if r["first_pd"]>300]
        if len(d)!=7 or any(r["day_impact"] is None or r["cap_impact"] is None for r in d):
            raise ValueError("Seven matched days required")
        rows.append(dict(region=region, first=fmean(r["pd_avg"] for r in d),
                         realised=fmean(r["actual_avg"] for r in d),
                         reduction=fmean(r["day_impact"] for r in d),
                         payout=sum(r["pd_cap"] for r in d), actual=sum(r["actual_cap"] for r in d),
                         lost=sum(r["cap_impact"] for r in d), hits=len(hits),
                         full_fades=sum(r["dispatch_max"]<300 for r in hits),
                         maximum=max(r["dispatch_max"] for r in b),
                         interval_count=sum(r["n_dispatch"] for r in b),
                         days_6_11=sum(r["cap_impact"] for r in d if r["day"][-2:] in ("06","11"))))
    return rows


def delta(row,k):
    a,b=row.get("before_"+k),row.get("after_"+k)
    return b-a if a is not None and b is not None else None


def aggregate(rows):
    totals=dict(observations=len(rows),duids=len({r["duid"] for r in rows}),
                deliveries=len({r["target"] for r in rows}))
    for k in FIELDS:
        moves=[delta(r,k) for r in rows]
        totals[k+"_delta"]=sum(moves) if moves and None not in moves else None
    for k in ("released","redistributed","new_offered","removed_offered"):
        totals[k]=sum(r[k] for r in rows)
    return totals


def comparison(e):
    by_target=defaultdict(dict)
    portfolio=defaultdict(list)
    marked={(r["region"],r["target"]) for r in e["blocks"] if r.get("event_id")}
    for r in e["movements"]:
        k=r["region"],r["target"]
        if not eligible(r):
            continue
        if r["anchor"]=="first" and r["direction"]=="GEN":
            by_target[k][r["duid"]]=r
        if k in marked:
            portfolio[tuple(r.get(s) for s in GROUP)].append(r)
    e["portfolios"]=[{**dict(zip(GROUP,k)),**aggregate(rs)} for k,rs in portfolio.items()]
    e["portfolios"].sort(key=lambda r:(r["anchor"],r["direction"],-r["released"],r["region"],str(r["portfolio"])))
    pairs=[]
    for c in e["controls"]:
        a=by_target[c["region"],c["control_for"]]
        b=by_target[c["region"],c["target"]]
        common=sorted(a.keys() & b.keys())
        if not common:
            continue
        x,y=aggregate([a[u] for u in common]),aggregate([b[u] for u in common])
        pairs.append(dict(region=c["region"],target=c["control_for"],quiet=c["target"],duids=len(common),
                          release=x["released"],control_release=y["released"],
                          low=x["low_delta"],control_low=y["low_delta"],
                          available=x["low_limited_delta"],control_available=y["low_limited_delta"]))
    e["pairs"]=pairs
    result=[]
    for region in ("QLD1","NSW1"):
        p=[r for r in pairs if r["region"]==region]
        if not p:
            continue
        result.append(dict(region=region,n=len(p),controls=len({r["quiet"] for r in p}),
                           **{k:fmean(r[k] for r in p) for k in
                              ("release","control_release","low","control_low","available","control_available")},
                           difference=fmean(r["available"]-r["control_available"] for r in p)))
    e["contrast"]=result
    return by_target


def event_tables(e,by_target):
    """Use one observation per first-run exceedance. Report separate denominators for each metric."""
    fields=("released","low_limited_delta","avail_delta","target_delta","demand_relief","vre_relief","import_relief")
    network={(r["region"],r["target"]):r for r in e["fundamentals"] if r["anchor"]=="first"}
    revisions=defaultdict(list)
    for r in e.get("revisions",[]):
        if r["direction"]=="GEN" and (r.get("released") or 0)>0 and r.get("participant_verified"):
            revisions[r["region"],r["target"]].append(r)
    blocks=[]
    groups=defaultdict(list)
    portfolios=defaultdict(list)
    for b in e["blocks"]:
        if b["first_pd"]<=300:
            continue
        k=b["region"],b["target"]
        matched=list(by_target.get(k,{}).values())
        for unit in matched:
            portfolios[b["region"],unit.get("portfolio"),unit["technology"]].append(unit)
        totals=aggregate(matched) if matched else {}
        bridge=network.get(k,{})
        row={s:b.get(s) for s in ("day","region","target","first_pd","dispatch_mean","dispatch_max",
                                    "cap_impact","revision_gap","durable_washout_issue","washout_lead_minutes")}
        row.update({s:totals.get(s) if s in totals else bridge.get(s) for s in fields})
        row["matched_units"]=len(matched)
        # Compare the chronology of submitted changes with the last sustained
        # price reversal. Repeated submissions cannot be added to the net release.
        released={r["duid"]:r for r in matched if r["released"]>0}
        candidates=[r for r in revisions[k] if r["duid"] in released and
                    b["first_issue"]<r["offer_time"]<=(released[r["duid"]].get("offer_time") or "")]
        row["first_repricing"]=min((r["offer_time"] for r in candidates),default=None)
        row["units_releasing"]=len(released)
        row["units_with_timed_repricing"]=len({r["duid"] for r in candidates})
        pivot=b.get("durable_washout_issue") if b.get("washout_terminal_supported") else None
        row["repricing_order"]=None
        if pivot and released and len(released)==row["units_with_timed_repricing"]:
            row["repricing_order"]=("before" if row["first_repricing"]<pivot else
                                    "after" if row["first_repricing"]>pivot else "same timestamp")
        for tech in ("coal","gas","hydro","liquid","battery"):
            cohort=[m for m in matched if m["technology"]==tech]
            row[tech+"_units"]=len(cohort)
            row[tech+"_released"]=sum(m["released"] for m in cohort) if cohort else None
        blocks.append(row)
        groups[b["day"],b["region"]].append(row)
    e["exceedances"]=blocks
    e["event_days"]=[]
    for (day,region),rows in sorted(groups.items()):
        stats=dict(day=day,region=region,n=len(rows),cap_impact=sum(r["cap_impact"] for r in rows))
        for key in (*fields,"matched_units","coal_released","gas_released","hydro_released","liquid_released"):
            values=[r[key] for r in rows if r[key] is not None]
            stats["n_"+key]=len(values)
            stats[key]=fmean(values) if len(values)==len(rows) else None
        e["event_days"].append(stats)
    e["event_portfolios"]=[]
    for (region,name,tech),units in portfolios.items():
        total=aggregate(units)
        n=total["deliveries"]
        fields=("released","low_limited_delta","avail_delta","target_delta")
        e["event_portfolios"].append(dict(region=region,portfolio=name,technology=tech,deliveries=n,
            duids=total["duids"],observations=total["observations"],
            **{k:total[k]/n if total[k] is not None else None for k in fields}))
    e["event_portfolios"].sort(key=lambda r:(r["region"],-abs(r["low_limited_delta"] or 0),str(r["portfolio"])))


def cases(e,by_target):
    out=[]
    events={(r["region"],r["target"]):r for r in e.get("exceedances",[])}
    for d in sorted(e["daily"],key=lambda d:-d["cap_impact"]):
        if d["cap_impact"]<=0:
            continue
        blocks=[b for b in e["blocks"] if b["region"]==d["region"] and b["day"]==d["day"]]
        b=max(blocks,key=lambda r:r["cap_impact"])
        name=b["region"],b["target"]
        matched=list(by_target[name].values())
        summary=(f"The first forecast was ${b['first_pd']:,.2f}/MWh. The six prices averaged "
                 f"${b['dispatch_mean']:,.2f}/MWh and peaked at ${b['dispatch_max']:,.2f}/MWh. "
                 f"This half-hour accounted for ${b['cap_impact']:,.2f}/MW of the daily cap difference.")
        if b.get("revision_gap"):
            summary+=" Incomplete revisions prevent a reliable washout time."
        elif b.get("washout_terminal_supported"):
            summary+=f" The final sustained move below $300 began at {b['durable_washout_issue']} NEM."
            if b.get("reappearance_count"):
                summary+=f" The forecast had returned above the strike {b['reappearance_count']} times."
            timing=events.get(name,{})
            if timing.get("repricing_order") in ("before","after"):
                summary+=(f" Among matched generators with a net release, the earliest observed downward "
                          f"crossing in a submitted bid was at {timing['first_repricing']} NEM, "
                          f"{timing['repricing_order']} the sustained price reversal.")
        if matched:
            s=aggregate(matched)
            summary+=(f" Across {len(matched)} matched generator-side offers, volume below $300 after applying "
                      f"each unit’s availability changed by {s['low_limited_delta']:+,.0f} MW. "
                      f"At least {s['released']:,.0f} MW moved from above to below $300 within individual ladders.")
            top=max(matched,key=lambda r:r["released"])
            if top["released"]>0:
                summary+=f" The largest such move was {top['duid']} ({top['portfolio']}, {top['released']:,.0f} MW)."
            changes=[r for r in matched if delta(r,"low_limited") is not None and delta(r,"avail") is not None]
            if changes:
                driver=max(changes,key=lambda r:abs(delta(r,"low_limited")))
                if abs(delta(driver,"low_limited"))>=1:
                    summary+=(f" The largest change in available volume below $300 came from {driver['duid']} "
                              f"({driver['portfolio']}, {driver['technology']}) at {delta(driver,'low_limited'):+,.0f} MW. "
                              f"Its maximum availability changed by {delta(driver,'avail'):+,.0f} MW.")
        fund=next((r for r in e["fundamentals"] if (r["region"],r["target"])==name and r["anchor"]=="first"),None)
        if fund:
            rel=[f"{k.upper() if k=='vre' else k} {fund[k+'_relief']:+,.0f} MW" for k in ("demand","vre","import") if fund[k+"_relief"] is not None]
            if rel:
                summary+=" Changes in regional conditions, with positive values indicating relief, were "+", ".join(rel)+"."
        out.append(dict(day=b["day"],region=b["region"],target=b["target"],title=f"{b['region']} · {b['target'][:16]}",
                        summary=summary))
    return out


def _sum_present(rows, col):
    total = 0.0
    found = False
    for r in rows:
        v = r.get(col)
        if v is not None:
            total += float(v)
            found = True
    return total if found else None


def stack_summaries(e):
    """Build spike-period stack-shift tables for gas/fleet, batteries (BESS), portfolios and rebid themes."""
    blocks = e.get("blocks") or []
    spike_keys = {(b["region"], b["target"]): b for b in blocks if (b.get("first_pd") or 0) > 300}
    if not spike_keys:
        e["fleet_stacks"], e["gas_days"], e["bess_summary"], e["bess_units"], e["portfolio_stacks"], e["rebid_themes"] = {}, {}, {}, {}, {}, []
        return

    movs = [r for r in (e.get("movements") or []) if r.get("anchor") == "first" and (r.get("region"), r.get("target")) in spike_keys]
    val_gen = [r for r in movs if r.get("validated") and r.get("direction") == "GEN"]

    fleet_stacks, gas_days, bess_summary, bess_units, portfolio_stacks = {}, {}, {}, {}, {}

    for reg in ("QLD1", "NSW1"):
        reg_spikes = {t for (rg, t) in spike_keys if rg == reg}
        hh = len(reg_spikes)
        if not hh:
            continue

        # 1. Fleet technology stacks (Gas, Coal, Hydro, Liquid)
        rr = [r for r in val_gen if r.get("region") == reg]
        tech_rows = []
        for tech in ("gas", "coal", "hydro", "liquid"):
            tr = [r for r in rr if r.get("technology") == tech]
            if not tr:
                continue
            duids = len({r["duid"] for r in tr})
            b_av = (_sum_present(tr, "before_avail") or 0.0) / hh
            a_av = (_sum_present(tr, "after_avail") or 0.0) / hh
            b_low = (_sum_present(tr, "before_low_limited") or 0.0) / hh
            a_low = (_sum_present(tr, "after_low_limited") or 0.0) / hh
            b_off_low = (_sum_present(tr, "before_low") or 0.0) / hh
            a_off_low = (_sum_present(tr, "after_low") or 0.0) / hh
            b_off_hi = (_sum_present(tr, "before_high") or 0.0) / hh
            a_off_hi = (_sum_present(tr, "after_high") or 0.0) / hh
            b_off_cap = (_sum_present(tr, "before_near_voll") or 0.0) / hh
            a_off_cap = (_sum_present(tr, "after_near_voll") or 0.0) / hh
            rel = (_sum_present(tr, "released") or 0.0) / hh
            b_t = (_sum_present(tr, "before_target") or 0.0) / hh
            a_t = (_sum_present(tr, "after_target") or 0.0) / hh
            d_low = a_low - b_low
            d_av = a_av - b_av
            if d_low >= 25:
                role = "ease"
                if tech == "gas" and b_low < 40:
                    role_txt = f"Major Contributor · {a_low/max(b_low,1):.0f}× Cheap Supply ({d_low:+.0f} MW)"
                elif d_av >= 30 and rel >= 30:
                    role_txt = f"Major Contributor · Repriced +{rel:.0f} & Avail {d_av:+.0f}"
                elif rel >= 30:
                    role_txt = f"Contributor · +{rel:.0f} MW Repriced <$300"
                else:
                    role_txt = f"Contributor · {d_low:+.0f} MW <$300 Supply"
            elif d_low <= -25:
                if rel >= 50:
                    role = "mix"
                    role_txt = f"Mixed · +{rel:.0f} MW Repriced, Avail {d_av:+.0f} MW"
                else:
                    role = "tight"
                    role_txt = f"Tightened · {d_low:+.0f} MW <$300 Supply"
            else:
                role = "mix"
                role_txt = "Static · Parked Near Cap" if a_low < 1 else f"Modest Shift ({d_low:+.0f} MW)"
            tech_rows.append(dict(
                tech=tech.title(), u=duids, deliveries=hh,
                bAv=round(b_av, 1), aAv=round(a_av, 1),
                bLow=round(b_low, 1), aLow=round(a_low, 1),
                bOffLow=round(b_off_low, 1), aOffLow=round(a_off_low, 1),
                bOffHi=round(max(0.0, b_off_hi - b_off_cap), 1), aOffHi=round(max(0.0, a_off_hi - a_off_cap), 1),
                bOffCap=round(b_off_cap, 1), aOffCap=round(a_off_cap, 1),
                rel=round(rel, 1), bT=round(b_t, 1), aT=round(a_t, 1),
                role=role, roleTxt=role_txt,
            ))
        fleet_stacks[reg] = tech_rows

        # Gas day breakdown (All spikes + top mega-spike days)
        g_all = [r for r in rr if r.get("technology") == "gas"]
        g_days = []
        if g_all:
            g_days.append(dict(
                lbl=f"All {hh} Spikes",
                bLow=round((_sum_present(g_all, "before_low_limited") or 0.0) / hh, 1),
                aLow=round((_sum_present(g_all, "after_low_limited") or 0.0) / hh, 1),
                rel=round((_sum_present(g_all, "released") or 0.0) / hh, 1),
                bT=round((_sum_present(g_all, "before_target") or 0.0) / hh, 1),
                aT=round((_sum_present(g_all, "after_target") or 0.0) / hh, 1),
            ))
            by_day = defaultdict(list)
            for r in g_all:
                by_day[r["day"]].append(r)
            for day_str in sorted(by_day):
                d_rows = by_day[day_str]
                d_hh = len({r["target"] for r in d_rows})
                if d_hh >= 4:
                    g_days.append(dict(
                        lbl=f"{day_str[5:]} ({d_hh} HH)",
                        bLow=round((_sum_present(d_rows, "before_low_limited") or 0.0) / d_hh, 1),
                        aLow=round((_sum_present(d_rows, "after_low_limited") or 0.0) / d_hh, 1),
                        rel=round((_sum_present(d_rows, "released") or 0.0) / d_hh, 1),
                        bT=round((_sum_present(d_rows, "before_target") or 0.0) / d_hh, 1),
                        aT=round((_sum_present(d_rows, "after_target") or 0.0) / d_hh, 1),
                    ))
        gas_days[reg] = g_days

        # 2. Batteries (BESS) — Interval-6 stacks & PD->Dispatch cleared targets
        b_gen = [r for r in movs if r.get("technology") == "battery" and r.get("region") == reg and r.get("direction") == "GEN"]
        b_load = [r for r in movs if r.get("technology") == "battery" and r.get("region") == reg and r.get("direction") == "LOAD"]
        if b_gen:
            b_duids = len({r["duid"] for r in b_gen})
            a_av = (_sum_present(b_gen, "after_avail") or 0.0) / hh
            a_low = (_sum_present(b_gen, "after_low_limited") or 0.0) / hh
            a_cap = (_sum_present(b_gen, "after_near_voll") or 0.0) / hh
            b_t = (_sum_present(b_gen, "before_target") or 0.0) / hh
            a_t = (_sum_present(b_gen, "after_target") or 0.0) / hh
            load_av = (_sum_present(b_load, "after_avail") or 0.0) / hh if b_load else 0.0
            load_t = (_sum_present(b_load, "after_target") or 0.0) / hh if b_load else 0.0
            ambig = sum(1 for r in b_gen if r.get("before_status") == "ambiguous_tracker_direction")
            # Per-day cleared surge on top spike days
            day_surges = {}
            by_bday = defaultdict(list)
            for r in b_gen:
                by_bday[r["day"]].append(r)
            for d_str, d_rows in sorted(by_bday.items()):
                d_hh = len({r["target"] for r in d_rows})
                if d_hh >= 4:
                    day_surges[d_str[5:]] = round(((_sum_present(d_rows, "after_target") or 0.0) - (_sum_present(d_rows, "before_target") or 0.0)) / d_hh, 1)
            bess_summary[reg] = dict(
                units=b_duids, deliveries=hh, ambigRows=ambig,
                aAv=round(a_av, 1), aLow=round(a_low, 1), aHi=round(max(0.0, a_av - a_low), 1),
                aCap=round(a_cap, 1), bT=round(b_t, 1), aT=round(a_t, 1), dT=round(a_t - b_t, 1),
                loadAv=round(load_av, 1), loadT=round(load_t, 1), daySurges=day_surges,
            )
            by_u = defaultdict(list)
            for r in b_gen:
                by_u[r["duid"]].append(r)
            u_list = []
            for duid, urows in by_u.items():
                u_av = (_sum_present(urows, "after_avail") or 0.0) / hh
                u_low = (_sum_present(urows, "after_low_limited") or 0.0) / hh
                u_bt = (_sum_present(urows, "before_target") or 0.0) / hh
                u_at = (_sum_present(urows, "after_target") or 0.0) / hh
                if u_av < 1 and abs(u_at - u_bt) < 1:
                    continue
                plant = urows[0].get("plant") or duid
                plant = plant.replace(" Battery Energy Storage System (BESS)", " BESS").replace(" Battery Energy Storage System", " BESS").replace(" Energy Storage System", " BESS")
                u_list.append(dict(
                    duid=duid, name=plant, part=urows[0].get("registry_participant") or "",
                    aAv=round(u_av, 1), aLow=round(u_low, 1), aHi=round(max(0.0, u_av - u_low), 1),
                    bT=round(u_bt, 1), aT=round(u_at, 1), dT=round(u_at - u_bt, 1),
                ))
            u_list.sort(key=lambda x: (-x["dT"], -x["aAv"]))
            bess_units[reg] = u_list

        # 3. Portfolio stack shifts & washout contributions (normalised labels)
        by_port = defaultdict(list)
        for r in rr:
            p_name = portfolio_label(r.get("portfolio"))
            by_port[(p_name, r.get("technology") or "other")].append(r)
        p_rows = []
        for (p_name, tech), prows in by_port.items():
            duids = len({r["duid"] for r in prows})
            b_av = (_sum_present(prows, "before_avail") or 0.0) / hh
            a_av = (_sum_present(prows, "after_avail") or 0.0) / hh
            b_low = (_sum_present(prows, "before_low_limited") or 0.0) / hh
            a_low = (_sum_present(prows, "after_low_limited") or 0.0) / hh
            rel = (_sum_present(prows, "released") or 0.0) / hh
            b_t = (_sum_present(prows, "before_target") or 0.0) / hh
            a_t = (_sum_present(prows, "after_target") or 0.0) / hh
            d_low = a_low - b_low
            d_av = a_av - b_av
            d_t = a_t - b_t
            if abs(d_low) < 5 and rel < 5 and abs(d_t) < 10:
                continue
            if d_low >= 15:
                role = "ease"
                if d_av >= 25 and rel >= 20:
                    role_txt = f"Helped · Added Avail ({d_av:+.0f}) + Repriced (+{rel:.0f})"
                elif rel >= 20 and d_av <= 10:
                    role_txt = f"Helped · Repriced Down (+{rel:.0f} MW)"
                elif d_av >= 25:
                    role_txt = f"Helped · Added Avail ({d_av:+.0f} MW)"
                else:
                    role_txt = f"Helped · Shifted {d_low:+.0f} MW <$300"
            elif d_low >= 5:
                role = "ease" if d_av >= -20 else "mix"
                role_txt = f"Mixed · +{rel:.0f} Repriced, {d_av:+.0f} Avail" if role == "mix" else f"Helped · Modest Supply ({d_low:+.0f} MW)"
            elif d_low <= -15:
                role = "tight"
                if d_av <= -20:
                    role_txt = f"Tightened · Availability Drop ({d_av:+.0f} MW)"
                else:
                    role_txt = f"Tightened · Shifted {abs(d_low):.0f} MW Above $300"
            else:
                role = "mix"
                role_txt = f"Neutral / Mixed ({d_low:+.0f} MW)"
            p_rows.append(dict(
                name=p_name, tech=tech.title(), u=duids, deliveries=hh,
                bLow=round(b_low, 1), aLow=round(a_low, 1), dLow=round(d_low, 1),
                bHi=round(max(0.0, b_av - b_low), 1), aHi=round(max(0.0, a_av - a_low), 1),
                bAv=round(b_av, 1), aAv=round(a_av, 1), dAv=round(d_av, 1),
                rel=round(rel, 1), bT=round(b_t, 1), aT=round(a_t, 1), dT=round(d_t, 1),
                role=role, roleTxt=role_txt,
            ))
        p_rows.sort(key=lambda x: (-x["dLow"], -x["rel"], x["name"]))
        portfolio_stacks[reg] = p_rows

    # 4. Rebid reason themes
    marked = {(b.get("region"), b.get("target")) for b in blocks if b.get("event_id")}
    controls = {(c.get("region"), c.get("target")) for c in (e.get("controls") or [])}
    theme_counts = defaultdict(lambda: {"marked": 0, "control": 0, "examples": Counter()})
    for rev in (e.get("revisions") or []):
        reason = rev.get("reason")
        if not reason:
            continue
        theme = classify_rebid_theme(reason)
        k = (rev.get("region"), rev.get("target"))
        if k in marked:
            theme_counts[theme]["marked"] += 1
        elif k in controls or rev.get("is_control"):
            theme_counts[theme]["control"] += 1
        else:
            theme_counts[theme]["marked"] += 1
        theme_counts[theme]["examples"][reason] += 1
    rebid_themes = []
    for theme, info in sorted(theme_counts.items(), key=lambda kv: -(kv[1]["marked"] + kv[1]["control"])):
        top_ex = info["examples"].most_common(1)[0][0] if info["examples"] else ""
        rebid_themes.append(dict(
            theme=theme, marked=info["marked"], control=info["control"],
            total=info["marked"] + info["control"], top_example=top_ex[:120],
        ))

    e["fleet_stacks"] = fleet_stacks
    e["gas_days"] = gas_days
    e["bess_summary"] = bess_summary
    e["bess_units"] = bess_units
    e["portfolio_stacks"] = portfolio_stacks
    e["rebid_themes"] = rebid_themes
