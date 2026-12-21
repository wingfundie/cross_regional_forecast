"""The as-of 20 December research note. Rebuild from the compact evidence alone."""
from __future__ import annotations
from datetime import datetime,timezone
import pandas as pd
import numpy as np
from .common import REPORT, EVIDENCE, read
from .storage import WORKBOOK,measure
from .profiles import FIRST,LAST
from .outputs import csv
from .presentation import Book,pct,signed,number as n,band
from .runner import own

S=["S1","S2","S3","S4","S5"]
ALL=S+["S0"]
REG=["NSW1","QLD1","SA1","VIC1"]
WINDOW="22 September to 20 December 2026"
HOLD="1 October to 20 December 2026"

def one(x,**terms):
    for k,v in terms.items():x=x.loc[x[k].eq(v)]
    if len(x)!=1:raise ValueError(("nonunique evidence",terms,len(x)))
    return x.iloc[0]

def groups(end=LAST):
    z=csv("group_guide")
    return z.loc[z.as_at.eq(end)].set_index("strategy").loc[ALL]
def when(t):
    return pd.Timestamp(t).strftime("%d %b %H:%M").lstrip("0")
def stamp(x):
    if pd.isna(x):return "n.a."
    return f"{int(x)//60}:{int(x)%60:02d}"
def fraction(a,b):
    return n(a)+" / "+n(b)
def aud(x,nplaces=2):
    return ("−" if x<0 else "")+"A$"+n(abs(x),nplaces)

def opening(b,u,summary):
    g=groups()
    late=g.loc["S2"]
    clock=one(csv("release_summary"),sample="latest",strategy="S2")
    ok=g.loc[S]
    a=one(csv("warning_full"),window="all",signal="T30",region="mainland",threshold=300)
    policy=csv("policy_full")
    v=one(policy,sample="all",window="evening",plan="T30")
    d=one(policy,sample="all",window="day",plan="T30")
    test=csv("assignment_retest").query("sample=='all classified'").set_index("strategy")
    y=one(csv("supply_reference"),level="group total",strategy="S2",interval_end="18:00")
    assert len(u)==75 and ok.units.sum()==59 and ok.mw.sum()==9115 and len(test)==5 and a.onsets==76
    build=datetime.now(timezone.utc).strftime("%d %B %Y")
    b.lead(
        f"{n(late.units)} batteries with {n(late.mw)} MW of export capacity routinely shifted supply into lower price bands just before delivery. On ordinary evenings from 22 September to 20 December, they offered {pct(clock.prior_share)} of available MW at or below A$300/MWh half an hour out and {pct(clock.final_share)} by dispatch. Availability and band prices stayed fixed across all revisions for these {n(clock.through)} unit-intervals.",
        ["Australia · Four mainland regions","1 July to 20 December 2026","Five-minute intervals · UTC+10","Historical study · Built "+build],
        [("DUIDs with a supported pattern",fraction(ok.units.sum(),len(u)),n(ok.stable.sum())+" meet the higher stability test"),
         ("Rated export covered",n(ok.mw.sum())+" MW",pct(ok.mw.sum()/u.mw.sum())+" of the study register"),
         ("Late additions at 18:00",n(y.net_p50)+" MW","Median net change for S2 over 21 days"),
         ("Spike starts flagged at T−30",fraction(a.warned_onsets,a.onsets),"Regional price above A$300/MWh")],
        "Historical market research. A DUID is a dispatchable unit identifier. These groups describe observed offers and submission patterns. They cannot identify private contracts, software, motive or conduct. Cash estimates exclude contracts, costs and price feedback.",
        [("The distinction persisted",f"With September labels fixed, the median late-release unit (S2) made a large price-band shift in {pct(test.loc['S2','t30_release'])} of comparable evening intervals. The early-supply group (S1) recorded {pct(test.loc['S1','t30_release'])}."),
         ("Most releases came in the final five minutes",f"Across {n(clock.clean_released)} sustained S2 increases with unchanged capacity and prices, {pct(clock.last_300)} arrived in the last five minutes. The median lead was {n(clock.lead_p50)} seconds before the interval began."),
         ("Waiting cost more than it earned",f"Holding back up to 20% of energy capacity for a price warning reduced average simulated energy value by {aud(-v.gain)} per MW-day in the evening and {aud(-d.gain)} over a full trading day.")])
    b.resources([(REPORT/"duid_groups.csv","DUID register"),(WORKBOOK,"Excel workbook"),(REPORT/"evidence.zip","Evidence and methods")],True)
    b.add('<p class="small narrow">Enlarge a chart to read its labels. Swipe across enlarged charts and wide tables. The report and its downloads work offline.</p>')
    b.p("The register contains the latest assessment and the earlier labels used for testing. The workbook includes regional and group supply estimates for each evening interval. All three downloads are embedded in the HTML edition.",small=True)

def assessment(b,z):
    b.section("assessment","Assessment","Keep the two layers and test the commercial story separately")
    b.p("The proposal gets an important distinction right. A bid submission has a timestamp and a set of offers. Two operators can submit at almost the same second while offering very different quantities. Another pair can reach the same final price distribution through different sequences of revisions. A useful classification preserves both distinctions.",1)
    b.p("For a bidirectional unit, a positive target calls for export and a negative target calls for charging. Price bands give the quantities offered at each price, subject to the declared maximum. The market operator also considers availability, ramps, frequency services and network limits. The price bands alone cannot tell us how much a battery supplied.",2,5,8,9)
    b.table("Proposal|Where the inference fails|Change used here",[
      ("Identify the algorithm","Common clocks, shared connections and reporting templates can coincide across operators.","Estimate submission families independently. Check them against historical affiliations and shifted dates. Keep names out of the labels."),
      ("Separate commercial and compliance rebids","A reason can mention storage while the offer also changes price-band quantities. The text cannot establish a legal purpose.","Compare accepted versions for the same delivery. Count availability, technical and band changes separately and retain overlap."),
      ("Classify from the final stack","A low applied price can hide a higher offer just before dispatch. A lower quantity can reflect less available MW.","Replay T−60, T−30, T−15 and the version used. Trace intermediate changes on matched deliveries."),
      ("Combine capture and retention into one index","The proposed score uses spike outcomes to identify the units later tested on those spikes. Near-zero or negative cash can destabilise the ratio.","Use four routine-day ranks. Test later starting storage, discharge and cash on common opportunities. Keep missing ranks unassigned."),
      ("Assume five distinct commercial types","Duration, region and service obligations can move offers together. A cluster cannot reveal a hedge or system protection contract.","Use observable thresholds for the register. Test soft groupings, alternative cluster counts, resamples and changes over time."),
      ("Validate with a classifier","Explaining a label built from the same inputs is circular. A switch can reflect commissioning or seasonality.","Measure later offers and price events. Compare against recent unit history and check errors after removing group information."),
      ("Turn the replay into a bid rule","Revised forecasts and the final bid are unavailable at many decision times. Holding energy has an opportunity cost.","Use dated forecast runs, constrain the energy path, and compare with both the original schedule and the same delay without a warning.")
      ],words=(0,1,2))
    b.p("The supplied study uses a June 2026 event as an illustration. The systematic bid replay here begins in July. June contributes prior activity for the eligibility screen only. The October cases were known when this research began. The earlier label cut prevents mechanical leakage, although the exercise remains retrospective.",1)
    b.p("The public NEMPulse catalogue supports a monthly cross-check. I could not verify a documented public endpoint giving the proposed strategy labels, private score or contract categories. The thresholds below are study choices. The analysis uses published bid rules and the regulator’s guidance to interpret changes without making compliance findings.",3,4,11,12)
    b.callout("**Decision.** Use offer timing to identify likely revisions and recent same-time history to estimate MW. The price warnings do not justify a standing reserve. Moving a later sale forward after a warning looks better, but a single battery-day with network pressure accounts for about 91% of the apparent gain.")

def patterns(b,u):
    g=groups()
    b.section("patterns","Offer groups","The final offer hides when the volume moved")
    b.p(f"The latest register covers {WINDOW}. S1 and S2 finish with similar shares at or below A$300/MWh. S1 generally gets there earlier. S2 often shifts quantity across the threshold during the final half-hour, while leaving the declared maximum and the price ladder unchanged at the two endpoints.")
    b.p("A large release means that the MW offered at or below the threshold increased by at least 20% of the matched positive maximum for the same delivery. The release rate divides those changes by comparable evening slots. T−30 means 30 minutes before the five-minute interval starts. The applied offer is the version AEMO records as used for that interval.",6)
    b.table("Pattern|DUIDs|Export MW|MWh|Stable|T−30|Applied|Releases|Cycles/day|FCAS",
        [[k+"  "+r["name"],n(r.units),n(r.mw),n(r.mwh),n(r.stable),pct(r.t30_cheap),pct(r.peak_cheap),pct(r.t30_release),n(r.cycles,2),pct(r.fcas_intensity)] for k,r in g.iterrows()])
    b.p("Capacity is summed. Operating measures are medians across units on qualifying routine days. T−30 uses the earlier declared maximum, applied uses total clipped offered MW, and releases require a matched pair. FCAS means frequency control ancillary services. Its intensity is the daily average of the largest enabled service relative to rated export MW. Missing values are shown as n.a.",small=True)
    b.p("The opening comparison asks a different question. It counts each available MW on deliveries where the maximum and price ladder stayed fixed through every revision. This removes changes in availability from the comparison and gives more weight to larger batteries. The timing section reports both endpoints on that common basis.",small=True)
    b.figure("offer_timing","group_guide","Evening supply before and at dispatch",
             "AEMO offer versions and dispatch tracking for 16:00 to 21:00. Each DUID gets one vote in its group median.")
    b.sub("How the codes are assigned")
    b.p("After the evidence gate, apply the rules in the order below. A unit may satisfy more than one condition. The register retains the separate flags. Read the primary code with the continuous measures.")
    b.table("Order|Observed condition|How to use the group",[
        ("S4 · FCAS-active","The largest enabled service averages at least 35% of rated MW.","Check service direction, energy headroom and enablement before attributing small energy offers to price expectations."),
        ("S2 · Late release","Large releases in at least 25% of comparable evening slots.","Use a positive late revision scenario. Check persistence through the most recent weeks and allow for unavailable MW."),
        ("S1 · Early supply","At least 70% of earlier maximum MW is offered at or below A$300/MWh at T−30.","Use the recent applied profile as the central estimate. Test reductions in maximum MW and low storage separately."),
        ("S3 · Higher offers","At most 40% of the clipped evening stack is at or below A$300/MWh at dispatch.","Run a higher-price supply scenario. Check whether price, storage and transmission constraints could explain the lower output."),
        ("S5 · Mixed offers","Other supported units.","Use the individual curve. The group contains units close to several different thresholds."),
        ("S0 · Limited evidence","One or more evidence requirements fail.","Leave out of peer estimates. Check the reason in the register before using an individual observation.")
    ],words=(0,1,2))
    b.table("Code|DUIDs on 20 December|NSW|QLD|SA|VIC",
        [[k,r.duids,*[n(r[v]) for v in REG]] for k,r in g.iterrows()],names=(1,))
    b.p("S0 covers eight units still below the prior activity requirement, three with no open day, three with short histories and one each with thin daytime load or matched revision data. A new or little-used battery can enter this category even if its first few days look distinctive.")
    b.resources([("region_groups","Group membership by region"),("unit_coverage","Unit eligibility and storage checks")])
    b.sub("Price bands, charging and energy use")
    b.p("The five export bands separate offers up to A$100/MWh, the next A$200, the next A$700, the remaining higher prices and the top tier. The top tier starts at the greater of A$15,000/MWh and 90% of the highest price in the unit’s own ladder. This definition avoids treating a modest maximum bid as a market ceiling. It does not establish that a high offer is unavailable.")
    b.figure("price_bands","strategy_membership","Composition of the clipped evening stack",
             "AEMO energy offers. Each band is an equal-unit mean of within-unit volume shares. A group mean can differ from the median applied share above.")
    b.table("Group|Buy ≥ $50|Daytime charge|Evening export|Storage at 16:00|At 20:00|Storage sample|Late removals",
        [[k,pct(r.load50_rated),pct(r.solar_fraction),pct(r.evening_fraction),pct(r.soc_at16),pct(r.soc_at20),fraction(r.soc_at16_n,r.units),pct(r.t30_remove)] for k,r in g.loc[S].iterrows()])
    b.p("The buy measure uses MW bid at A$50/MWh or more from 10:00 to 15:00, divided by rated charging MW. Daytime charge and evening export are fractions of estimated daily energy in the corresponding window. A late removal is the reverse of a release. Storage medians use only supported traces.")
    b.figure("day_clock","group_half_hours","How charging and export differ across the day",
             "Matched five-minute offers and dispatch records grouped into half-hours starting at the displayed time. Averages use nameplate MW and include open and closed periods where the directional screen permits them.")
    b.p(f"The median S3 battery cycled {n(g.at['S3','cycles'],2)} times per routine day, compared with {n(g.at['S1','cycles'],2)} in S1. High evening offers can coexist with substantial daily discharge. The group has {int(g.at['S3','SA1'])} of its {n(g.at['S3','units'])} units in South Australia, which makes geographic matching important.")
    b.resources([("duid_half_hours","Daily profiles by DUID"),("current_profiles","Detailed latest profiles")])

def explorer(b):
    b.section("units","DUID explorer","Check the individual battery behind each group")
    b.p("Search by DUID, site or participant and select a row to inspect the unit. The headline measures use the latest 90 days. The event comparison uses the 30 September label. Switch the chart between the September sample, the later test and the latest 90 days. Timing families beginning with E are estimated separately from the offer codes.")
    b.explorer()
    b.p("Stability measures how often a classification survives resampling and alternative rule choices within its own window. A stable December label can differ from a stable September label. For S0, any measured values are descriptive and carry no primary classification.",small=True)
    g=groups(FIRST)
    b.table("Group|DUIDs on 30 September|MW",[[k,v.duids,n(v.mw)] for k,v in g.iterrows()],names=(1,),detail="View the original membership used to evaluate later outcomes")
    b.resources([("transitions","Group transitions"),("membership_persistence","Weekly label history"),("strategy_history","Rolling unit measures")])

def supply(b):
    b.section("supply","Five-minute MW","Use a distribution for late supply")
    x=csv("supply_reference")
    a=x[x.interval_end.eq("18:00")]
    r=one(a,level="group total",strategy="S2")
    b.p(f"In the interval ending at 18:00 from 30 November to 20 December, the 11 S2 units added a median {n(r.net_p50)} MW at or below A$300/MWh between T−30 and dispatch. The 10th and 90th percentiles were {n(r.net_p10)} and {n(r.net_p90)} MW. This is a historical distribution over 21 days. Availability changes, closures and offsets between units are included.")
    b.table("At 18:00|DUIDs|Rated MW|T−30 median|Applied median|Net P10|Net P50|Net P90|Mean net",
      [[k,n(f.units),n(f.mw),n(f.prior_p50),n(f.applied_p50),n(f.net_p10),n(f.net_p50),n(f.net_p90),n(f.net_mean)]
       for level,keys in [("regional total",REG),("group total",S)] for k in keys
       for f in [one(a,level=level,**({"region":k} if level=="regional total" else {"strategy":k}))]])
    b.p("All volume columns are MW. Each row sums the units within that region or pattern on each date before the percentiles are calculated. The first four rows and last five describe the same fleet. The median of the daily changes can differ from the difference between the two medians.",small=True)
    b.figure("late_supply","supply_reference","Distribution of late changes in offered MW",
        "AEMO offer history for the 59 supported units. These are five-minute interval ends. Each band spans the middle 80% of the 21 daily changes. A negative value means volume left the price range.")
    b.p("For a historical scenario, choose one region and delivery interval and use its daily distribution. If the starting value already contains the typical applied amount, adding the late movement again double counts it. A public user generally sees unit-level revisions after delivery. The earlier stack in this replay measures historical behaviour. It was unavailable as a live competitor feed.",14,15)
    b.sub("How much depends on two NSW batteries?")
    units=a[a.level.eq("unit") & a.strategy.eq("S2")].sort_values(["mw","duid"],ascending=[False,True])
    pair=units.head(2)
    first,second=pair.duid.tolist()
    stress=csv("s2_sensitivity")
    at=stress[stress.interval_end.eq("18:00")].set_index("omitted")
    omit=first+" "+second
    remaining=at.loc[omit]
    panel=csv("s2_changes")
    whole_evening=panel[[first,second]].to_numpy().sum()/panel.group_net_mw.sum()
    if not pair.region.eq("NSW1").all():raise ValueError("locations of the two largest S2 units changed")
    b.p(f"{first} and {second} are the two largest S2 units by rated export MW. They contributed {n(pair.net_mean.sum())} MW of the group’s {n(r.net_mean)} MW average net increase at 18:00, or {pct(pair.net_mean.sum()/r.net_mean)}. Across all 60 evening slots their combined share was {pct(whole_evening)}.")
    difference=panel[panel.interval_end.eq("18:00")].set_index("day")[[first,second]].sum(axis=1)
    b.figure("supply_concentration","s2_changes","Each day’s late addition with and without the two largest units",
        f"AEMO energy offers. The vertical distance measures the combined contribution of {first} and {second}. On 3 December they removed {n(-difference.loc['2026-12-03'])} MW from the price range. On 4 December their net change was zero.")
    b.table("Omitted at 18:00|DUIDs left|Rated MW left|Mean net|Net P10|Net P50|Net P90|Std. dev.",
        [[label,n(row.units),n(row.mw),n(row.net_mean),n(row.net_p10),n(row.net_p50),n(row.net_p90),n(row.net_sd)]
         for k,label in [("none","None"),(first,first),(second,second),(omit,"Both")] for row in [at.loc[k]]])
    b.p(f"Summing the other nine batteries on each of the same 21 days gave a median increase of {n(remaining.net_p50)} MW. The middle 80% ran from {n(remaining.net_p10)} to {n(remaining.net_p90)} MW. For an evening supply estimate, model the two large units separately and add the remaining units only once. These totals hold all other offers fixed. They cannot predict how the market would have responded to an outage.")
    b.p("All changes and sample standard deviations are in MW. The downloads repeat these calculations at every evening interval and omit each of the 11 units in turn.",small=True)
    b.resources([("s2_sensitivity","Supply without selected units"),
                 ("evening_reference","Five-minute unit medians and quartiles")])


def timing(b,u):
    b.section("rebids","Rebid timing","Measure the revision that persisted")
    s=read(EVIDENCE/"reconciliation.json")
    msg=csv("message_types").sort_values("messages",ascending=False)
    changed=msg.loc[msg.move.eq("bands only")].iloc[0]
    b.p(f"AEMO records both directions for a bidirectional unit. Pairing the two directions gave {n(s['messages'])} distinct energy submissions. Of these, {n(s['intra'])} were rebids during the trading day. The analysis compares each accepted version with the preceding one across deliveries that were still in the future, including versions later superseded.",2,3,14)
    b.table("What changed|Messages|Share|Mentioned storage|Mentioned price|Used in dispatch",
        [[r.move.capitalize(),n(r.messages),pct(r.share),n(r.mentions_storage),n(r.mentions_price),n(r.tracked)] for r in msg.itertuples()])
    b.p(f"Of {n(changed.messages)} band-only messages, {n(changed.mentions_storage)} mentioned storage and {n(changed.mentions_price)} mentioned price. One message can mention both. A pure quantity change can reflect physical limits. The free text and a category code cannot by themselves establish a commercial or compliance reason.",4)
    b.p(f"{n(s['large'])} intraday messages moved at least 20% of the same positive maximum across A$300/MWh in either export direction on at least one forthcoming delivery. {n(s['late'])} touched a delivery starting less than 30 minutes later. Those counts are messages. One message can change many deliveries, and repeated messages can change a single delivery.")
    b.resources([("message_types","Revision anatomy"),("arrival_counts","Arrival relative to the gate"),("unit_message_counts","Message counts by unit")])
    b.sub("Every intervening version matters")
    w=csv("release_summary")
    g=w[w["sample"].eq("latest")].set_index("strategy").loc[S]
    late=g.loc["S2"]
    audit=csv("release_audit")
    b.p(f"The within-interval check expands {n(audit.rows.sum())} matched paths across all evening slots and high-price intervals in the study. It starts at T−30 and follows accepted versions up to the version AEMO actually used. If the increase was reversed, time runs from the final crossing that remained above the 20% threshold. A later unrelated update leaves that crossing time unchanged.")
    b.table("Group|Matched|Constant throughout|Releases|Release rate|Median lead|Last 5 min|Last 1 min|Reversed",
       [[k,n(r.matched),n(r.through),n(r.clean_released),pct(r.clean_rate),stamp(r.lead_p50),pct(r.last_300),pct(r.last_60),n(r.reversed)] for k,r in g.iterrows()])
    b.p("Latest routine evenings. These rates pool deliveries, so busy units have more weight than in the group medians. The stricter test requires the same positive maximum and price ladder throughout. Lead is minutes and seconds before interval start. Reversed counts paths that crossed the threshold and finished below it. The two final time windows overlap.",small=True)
    check=w[w["sample"].eq("retest")].set_index("strategy").loc[S]
    b.table("Group|Latest T−30|Applied|Change, points|Later matches|T−30|Applied|Change, points",
        [[k,pct(r.prior_share),pct(r.final_share),signed(r.share_change*100),n(check.at[k,"through"]),
          pct(check.at[k,"prior_share"]),pct(check.at[k,"final_share"]),signed(check.at[k,"share_change"]*100)]
         for k,r in g.iterrows()])
    b.p("Both shares divide the sum of offers at or below A$300/MWh by exactly the same sum of available MW. The second comparison gives counts of matched deliveries over 1 October to 20 December using the original September labels. Both windows include small shifts and reductions as well as large releases.",small=True)
    b.p(f"For S2, {n(late.excluded)} paths passed the endpoint test but had an intervening availability or ladder change. Excluding those paths barely changed the pooled release rate, from {pct(late.rate,2)} to {pct(late.clean_rate,2)}. Half the surviving increases became persistent with {n(late.lead_p50,0)} seconds or less to go. An additional update followed the sustained increase in {pct(late.later_update/late.clean_released)} of cases.")
    b.figure("release_clock","release_distribution","When a large increase became persistent",
        "Each curve includes only sustained releases on routine evenings with no change in the price ladder or declared maximum. The steps use 30-second bins. The table uses exact seconds and includes the window boundary. S1 has far fewer releases than S2.")
    z=csv("release_units")
    z=z[z["sample"].eq("latest")&z.strategy.eq("S2")].sort_values("lead_p50")
    lab=u.set_index("duid")
    b.table("S2 DUID|Region|MW|Clean matches|Releases|Rate|Lead P25|Median|P75|Last 5 min",
        [[r.duid,r.region,n(lab.at[r.duid,"mw"]),n(r.through),n(r.clean_released),pct(r.clean_rate),stamp(r.lead_p25),stamp(r.lead_p50),stamp(r.lead_p75),pct(r.last_300)] for r in z.itertuples()])
    b.p("A lead of 1:30 means 90 seconds before delivery. Quartiles describe the observed timing of completed increases. Visibility in the later market archive does not make an individual bidder’s action visible to others at that time.",small=True)
    b.resources([("release_units","Release timing by DUID"),("release_summary","All-version sensitivity"),("release_distribution","Lead distribution in 30-second bins"),("release_audit","Reconstruction checks")])

def changes(b,u):
    b.section("change","Persistence","The labels survive a later test, but individual units change")
    first=groups(FIRST)
    c=csv("assignment_retest")
    t=c[c["sample"].eq("all classified")].set_index("strategy").loc[S]
    b.p("The first 90-day window ran from 3 July to 30 September. Removing each region’s days above A$300/MWh left 55 units with sufficient history. The next table keeps those original groups fixed and recalculates the same measures on ordinary days from 1 October to 20 December. Every one of the 55 again met the evidence requirements.")
    b.table("30 Sep group|Units|Earlier releases|Later releases|Later T−30|Later applied|Later FCAS|Later cycles/day",
       [[k,n(r.units),pct(first.at[k,"t30_release"]),pct(r.t30_release),pct(r.t30_cheap),pct(r.peak_cheap),pct(r.fcas_intensity),n(r.cycles,2)] for k,r in t.iterrows()])
    b.p(f"The late-release median remained high even after shifting the measurement window. S2’s middle half ranged from {pct(t.at['S2','t30_release_q1'])} to {pct(t.at['S2','t30_release_q3'])}. For S1 the same range was {pct(t.at['S1','t30_release_q1'])} to {pct(t.at['S1','t30_release_q3'])}. This supports the distinction between earlier and later offering.")
    b.resources([("assignment_retest","Retest by original group"),("assignment_retest_units","Retest by original DUID")])
    switches=u.transition.eq("different label")
    late=u.loc[u.strategy.eq("S2")&u.sep_strategy.ne("S2"),"duid"]
    unchanged=u.transition.eq("same label").sum()
    b.p(f"Reapplying the rules on 20 December returned the same label for {n(unchanged)} of the original 55 and a different label for {n(switches.sum())}. Four more units gained enough history. {', '.join(sorted(late))} entered S2. BBATTERY1 moved from S2 to S1 and PIBESS1 from S2 to S4.")
    changes=csv("change_candidates")
    mr=one(changes,layer="strategy",duid="MRNBESS1")
    bb=one(changes,layer="strategy",duid="BBATTERY1")
    b.p(f"Mornington, MRNBESS1, moved from {pct(mr.release_before)} to {pct(mr.release_after)} releases around the week of 9 October. Its pre-change history was too thin for a primary September label. BBATTERY1 moved from {pct(bb.release_before)} to {pct(bb.release_after)} around 7 August. A rolling 90-day label responds more slowly than an abrupt change in weekly behaviour.")
    b.figure("week_changes","weekly","Contrasting changes in weekly offer timing",
        "Weekly routine observations from the reconstructed energy offers. Changes are fitted retrospectively. A line break reflects missing support. A date does not identify a vendor switch or a contract rollover.")
    by=changes.groupby("layer").strong.agg(["size","sum"])
    b.p(f"A penalised search identified {n(by.at['strategy','size'])} offer changes and {n(by.at['execution','size'])} submission changes. Of these, {n(by.at['strategy','sum'])} and {n(by.at['execution','sum'])} respectively persisted under the alternative penalties. The search minimises within-segment variation in weekly measures with at least three weeks per segment. These are candidate changes. Overlapping windows, commissioning and seasonal shifts can all contribute.")
    b.sub("Stability inside a window")
    weak=u[u.confidence.eq("sensitive")].duid
    b.p(f"At the latest cut, {n(u.confidence.eq('stable').sum())} units were stable, {n(u.confidence.eq('moderate').sum())} moderate and {n(len(weak))} sensitive. The sensitive names are {', '.join(sorted(weak))}. Stable requires at least 45 qualifying days, the same assignment in 85% of 100 circular week-block resamples and 80% agreement across 15 rule variations. Moderate requires at least 65% on each agreement measure.")
    q=csv("sensitivity")
    q=q[q.as_at.eq(LAST)].set_index("test")
    b.p(f"Lowering the early-supply threshold from 70% to 60% retained {pct(q.at['early_60','same'])} of the codes. Moving the earlier snapshot to 60 minutes retained {pct(q.at['lead_60','same'])}. Changing the large-move threshold from 20% to either 10% or 30% left every latest primary code intact.")
    b.resources([("change_candidates","Potential breaks and before-and-after measures"),("sensitivity","Rule and lead sensitivity"),("group_resampling","Resampling frequencies")])


def warning(b):
    b.section("events","Price warnings","Most spikes began without a 30-minute warning")
    x=csv("event_support")
    v=x.set_index("segment").loc["mainland"]
    b.p(f"Across the four mainland regions from {HOLD}, {n(v.bars)} regional five-minute prices exceeded A$300/MWh on {n(v.days)} trading dates. Group successive exceedances in each region until the gap exceeds an hour. That leaves {n(v.onset)} episode starts. A price forecast above the same threshold flags a start. An unwarned start can still be anticipated by a participant using other information.")
    b.table("Region or interval start|Slots > $300|Dates|Starts|No T−30 flag|Mapped starts|Slots > $1,000|Peak $/MWh",
        [[r.segment,n(r.bars),n(r.days),n(r.onset),n(r.unwarned),n(r.resolved_start),n(r.severe),n(r.peak,2)] for r in x.itertuples()])
    b.p("Each region and time slice is a separate cut of the same observations. Dates and episodes overlap across rows. Mapped means that every marginal constraint has a known equation version for that time. Each DUID must still pass the export-direction screen.",small=True)
    w=csv("warning_full").query("window=='all' and region=='mainland'")
    b.p("The forecast tests count missed starts and false positives on all 93,312 regional intervals. Predispatch supplies a day-ahead half-hour price. P5 supplies a five-minute price for the same delivery at each later cut. A signal can be useful during an episode and still arrive too late to anticipate its start.")
    b.table("Threshold|Forecast|Alerts|Correct|False|Missed|Recall|Precision|Starts warned",
      [[aud(r.threshold,0),{"D1":"Day ahead","T30":"T−30","T15":"T−15","T5":"T−5"}[r.signal],n(r.alerts),n(r.hits),n(r.false_alerts),n(r.misses),pct(r.recall),pct(r.precision),fraction(r.warned_onsets,r.onsets)] for r in w.sort_values("threshold",kind="stable").itertuples()])
    a=one(w,threshold=300,signal="T30")
    b.p(f"At T−30, {n(a.hits)} exceedances were correctly flagged, but only {n(a.warned_onsets)} were episode starts. {n(a.false_alerts)} signals were false positives. No forecast cut flagged the first interval of any of the 11 episodes above A$1,000/MWh at that higher threshold. A lower threshold could still give some warning. No interval in the 16:00 to 21:00 window exceeded A$1,000/MWh.")
    b.p(f"The network screen removes every unit when an equation cannot be resolved at an interval. It leaves {n(v.resolved)} of {n(v.bars)} spike intervals and {n(v.resolved_unwarned)} of {n(v.unwarned)} unwarned starts before unit-specific exclusions. December contributes all the unresolved equations. The resulting sample underrepresents South Australia and some very high prices.",8)
    b.resources([("event_support","Support and exclusions"),("warning_full","Forecast accuracy by region and lead"),("onset_warnings","All episode starts"),("event_warnings","All high-price intervals")])

def outcomes(b):
    b.section("outcomes","Spike test","Higher routine offers did not predict more output at surprise starts")
    tests=csv("matched_event_tests")
    test=lambda g,k,src="unwarned":one(tests,source=src,group=g,metric=k)
    v=test("S3","utilisation")
    b.p(f"The proposal predicts that a battery saving energy for unexpected prices will enter spikes with more stored energy and earn a premium. A single interval cannot tell us the operator’s objective. We can test whether these units held more energy, supplied more at the start and earned enough over the day to cover ordinary losses. At unwarned starts, the dispatch estimate for S3 was {n(-100*v.delta,1)} percentage points below S1 on {n(v.dates)} matched dates.")
    b.p("These comparisons use the September classifications. First average within group at each common region, date and five-minute delivery. Then average matched differences within region and trading date, giving each region-date one vote. The duration check also requires a common duration band below 1.5 hours, 1.5 to below 3 hours, or at least 3 hours.")
    b.figure("matched_output","matched_event_tests","Discharge relative to early-supply units",
        "AEMO dispatch replay. Differences use the first price above A$300/MWh without a T−30 warning. Bars are 95% intervals from 3,000 resamples of complete trading dates, retaining all regions on each draw.")
    rows=[]
    for key in S[1:]:
        a=test(key,"utilisation")
        t=test(key,"utilisation","unwarned_duration")
        j=test(key,"soc_primary")
        rows.append([key+" vs S1",n(a.dates),signed(a.delta*100),band(a.lo,a.hi),n(t.dates),signed(t.delta*100),band(t.lo,t.hi),signed(j.delta*100),n(j.dates)])
    b.table("Contrast|Dates|Output|95% range|Days matched by h|Output by h|95% range|Entry storage|SOC dates",rows)
    b.p("All differences are percentage points. Output is estimated export MWh divided by rated MW times one twelfth of an hour. Entry storage is the initial state of charge (SOC) divided by energy capacity. Storage requires its own quality screen. The duration comparison can change both the matched sample and the estimate.",small=True)
    sev=test("S3","utilisation","severe")
    b.p(f"The duration check leaves the dispatch estimate for S3 negative. That result is sensitive to which units have complete four-second measurements, as the next section shows. The S5 difference shrinks sharply and its range crosses zero. At prices above A$1,000/MWh, S3 and S1 have just {n(sev.dates)} common dates. Results at that level are descriptive. No interval is shown for fewer than eight distinct dates, and the many contrasts are exploratory.")
    b.sub("A high price per exported MWh can coexist with low output")
    u=csv("event_group_results")
    f=u[(u["sample"]=="above_300")&u["mask"].eq("screened")&u.version.eq("frozen")].set_index("strategy").loc[S]
    b.table("Group|Unit slots|Dates|Discharge|Entry SOC|T−30 / MW|Applied / MW|A$ / export MWh|A$ / exposed MWh",
        [[k,n(a.unit_bars),n(a.dates),pct(a.delivered),pct(a.soc),pct(a.pre_offer),pct(a.applied_offer),n(a.value_per_discharge_mwh,1),n(a.value_per_exposed_mwh,1)] for k,a in f.iterrows()])
    b.p("This table pools screened observations above A$300/MWh, including later intervals. Each group faces a different mix of prices. The two values divide the same estimated net spot cash, including charging, by estimated discharge MWh or all rated exposure MWh. A large number in the first column can reflect very little energy sold. Neither measure is a realised sale price.")
    ctrl=csv("clock_control_tests")
    a=one(ctrl,sample="unwarned",group="all",comparison="clock",metric="discharge")
    z=one(ctrl,sample="unwarned",group="all",comparison="state",metric="discharge")
    b.p(f"The same battery also supplies a control. At unwarned starts, estimated output averaged {pct(a.actual)} against {pct(a.reference)} for the same unit and time on earlier ordinary days. Requiring the same 25-point starting storage band at T−30 gave {pct(z.actual)} against {pct(z.reference)} across {n(z.unit_bars)} observations. Each reference needs 12 earlier examples. The fleet can respond to a spike even when higher-offer units do not outperform their peers.")
    b.resources([("event_group_results","Screened, mapped and unrestricted results"),("clock_control_tests","Same-unit controls"),("event_paths","Profiles around the first interval"),("event_observations","DUID event evidence")])

def readings(b):
    b.section("measured","Measured output","Check the discharge estimate against four-second readings")
    summary=csv("telemetry_summary")
    tests=csv("telemetry_matches")
    def total(mask="all",sample="spikes"):
        return one(summary,level="total",key="all",sample=sample,mask=mask)
    def entry(group,metric,screen="screened",sample="unwarned"):
        return one(tests,source=sample,screen=screen,group=group,metric=metric)
    all_slots=total()
    strict=total("frozen screened")
    start=total("frozen screened","unwarned")
    high=total("frozen screened","severe")
    b.p(f"A five-minute dispatch target can overstate or understate power through the interval. AEMO publishes four-second measurements for Frequency Performance Payments (FPP) on the following day. The check covers all {n(all_slots.dates)} high-price dates in the later sample. The measurements play no part in assigning the groups, setting thresholds or choosing a forecast.",5,18,19,20)
    b.p(f"Of {n(all_slots.slots)} unit-intervals, {n(all_slots.complete)} had matching identifiers and all 75 readings in good condition. The comparison requires the same DUID and participant, the latest available version, a distinct reading every four seconds from second 4 through second 300, and a good quality flag on every reading. No incomplete five-minute average is used. At unwarned starts, {pct(start.coverage)} of the screened observations with September labels passed.")
    gaps=csv("telemetry_gaps")
    b.p(f"On 25 November AEMO reported an FPP interruption from 13:00 and a return to normal operation from 19:55. The two next-day files lack {n(len(gaps))} relevant interval ends, affecting {n(gaps.units.sum())} unit-intervals. The first file matched its weekly archive member by name, size and checksum. Elsewhere {n(all_slots.no_match)} unit-intervals lacked a direct match and {n(all_slots.quality_excluded)} failed the power or quality test. No further rows were lost to participant mismatches or incomplete sets of timestamps.",21,22)
    b.table("Sample|Passed / slots|Coverage|Dates|Ramp export|Measured export|Mean abs. gap",
        [[label,fraction(r.complete,r.slots),pct(r.coverage),n(r.support),pct(r.ramp_fraction),pct(r.observed_fraction),n(100*r.rate_mae,2)]
          for label,r in [("All registrations",all_slots),("Screened, fixed labels",strict),
                          ("Unwarned starts",start),("Above A$1,000",high)]])
    b.p("The last two rows are subsets of the screened September cohort. For each reading, positive MW times four seconds estimates export, and negative MW gives charging separately. Divide the sums by 3,600 to obtain MWh. Both export columns use the same complete observations and the same total rated energy exposure. The last column is the mean absolute difference in percentage points across unit-intervals. These are operational measurements. They cannot establish metered settlement or the reason for an individual deviation.",18,small=True)
    b.sub("Did the way we measured output change the comparison?")
    compare=[]
    for label,group,setting in [("S2 vs S1","S2","screened"),("S3 vs S1","S3","screened"),
        ("S3 vs S1, duration","S3","duration"),("S4 vs S1","S4","screened"),
        ("S5 vs S1","S5","screened"),("High vs low retention","upper","screened")]:
        rr=lambda k:entry(group,k,setting)
        hi=rr("observed_gen")
        compare.append([label,n(hi.dates),n(hi.strata),signed(100*rr("utilisation").delta),signed(100*rr("ramp_overlap").delta),
                        signed(100*hi.delta),band(hi.lo,hi.hi),band(rr("conservative").delta,rr("favourable").delta)])
    b.table("Unwarned starts|Dates|Matches|Full ramp|Paired ramp|Measured|95% range|Missing stress",compare)
    b.p("All differences use percentage points of rated export. Full ramp includes the entire screened sample. Paired ramp and measured compare the same batteries on each side where readings are complete. Matches count common region-intervals, split by duration where indicated. Ranges resample trading dates. In the stress calculation, only missing exports are assigned zero on one side and rated output on the other, then the assignments are reversed. These two scenarios are deliberately extreme. They are separate from the measured series.",small=True)
    primary=entry("S3","observed_gen")
    young=entry("S3","ramp_overlap")
    dated=entry("S3","observed_gen","duration")
    full=entry("S3","utilisation","duration")
    common=entry("S3","ramp_overlap","duration")
    b.p(f"For S3 relative to S1 the comparable ramp estimate is {signed(100*young.delta)} points and the measured difference is {signed(100*primary.delta)}. Even the missing-data scenario most favourable to S3 leaves a negative point estimate without matching duration. The estimate for S2 spans zero in the measured sample.")
    b.callout(f"**Matching duration changes the conclusion.** Requiring a comparable number of storage hours gives {signed(100*full.delta)} points in the full dispatch replay. Restricting that same calculation to units with complete measurements gives {signed(100*common.delta)} points. Substituting the four-second readings gives {signed(100*dated.delta,2)} points, with a 95% range of {band(dated.lo,dated.hi)}. Most of the shift comes from which batteries and dates remain. There is no reliable evidence here that S3 has an inherent advantage or disadvantage for otherwise comparable batteries.")
    b.resources([("telemetry_summary","Coverage and energy"),("telemetry_units","Measurements by DUID"),
       ("telemetry_matches","Output sensitivities"),("telemetry_gaps","Missing event times")])
    b.sub("What survives a weekly refresh?")
    rolling=csv("trailing_tests")
    def test(code,metric="observed_gen",match="region"):
        return one(rolling,group=code,metric=metric,match=match,sample="unwarned")
    b.p("Each weekly update uses the last completed 90-day window and omits regional event days. Only windows ending before the delivery day qualify. To isolate reassignment, the comparison uses the same supported battery pool and keeps only deliveries where both groups appear under both sets of labels. Units can switch sides. All rows below use complete four-second observations at unwarned starts.")
    rows=[]
    for group,scope in [("S2","region"),("S3","region"),("S3","duration"),("S4","region"),("S5","region")]:
        r=test(group,match=scope)
        rows.append([group+" vs S1"+(", duration" if scope=="duration" else ""),n(r.dates),n(r.strata),
                     signed(100*r.frozen),signed(100*r["rolling"]),band(r.rolling_lo,r.rolling_hi),
                     signed(100*r.change),band(r.change_lo,r.change_hi)])
    b.table("Output gap|Dates|Matches|September|Weekly|Weekly 95%|Change|Change 95%",rows)
    b.p("All differences are percentage points. Change is the weekly gap less the fixed gap on the same opportunities. The date resampling keeps both estimates together. A missing range indicates fewer than eight dates. The S5 result is especially sensitive to reassignment.",small=True)
    soc=test("S3","soc_primary")
    cash=test("S3","measured_cash_mw")
    b.p(f"The S3 gap persists under weekly labels on common deliveries. With duration matched as well, only {n(test('S3',match='duration').dates)} dates remain. Under weekly labels, initial storage was {signed(soc['rolling']*100)} points higher in S3, with a range of {band(soc.rolling_lo,soc.rolling_hi)}. The estimated spot value of measured power differed by {aud(cash['rolling'])} per rated MW at the start. This compares the first five minutes. Other sales or contracts could change the daily outcome.")
    b.resources([("trailing_tests","Fixed and weekly comparisons"),("trailing_cells","Common regional dates")])

def retention(b):
    b.section("retention","Storage test","The expected reward for conserving energy was missing")
    c=csv("retention_coverage")
    b.p("The proposal’s arbitrage versus spike index combines a ratio of event and ordinary capture, an offer share and an idle storage measure. The first component depends on the outcomes being tested. Extreme prices and a weak or negative ordinary denominator can dominate the result. The replacement ranks each battery on four earlier routine measures with equal weight.",1)
    b.p("A high rank means fewer discharge cycles, more evening intervals at 60% charge or above, and smaller quantities at or below A$300/MWh when at least half charged, measured separately at T−30 and dispatch. Each component uses its September empirical percentile. A missing component leaves the score blank. The ranks describe behaviour. A bidder’s private value of stored energy remains unknown.")
    b.table("Rank|DUIDs|MW|NSW|QLD|SA|VIC|Members",
      [[k.capitalize(),n(r.units),n(r.mw),*[n(r[l]) for l in REG],r.duids] for k,r in c.set_index("band").loc[["upper","middle","lower","unknown"]].iterrows()],names=(7,))
    b.p("Upper begins at two thirds and lower ends at one third. Averaging four ranks means the bands need not be equal in size. Seven South Australian batteries lack complete storage support, and no South Australian battery qualifies for the lower band. Direct upper-versus-lower estimates therefore come from the other three regions.")
    x=csv("retention_tests")
    labels=[("Ordinary energy","ordinary","cash_rate",1,"A$ / MW-day"),("Ordinary total","ordinary","combined_rate",1,"A$ / MW-day"),
            ("Initial SOC","first no warning","soc_clean",100,"points"),("Discharge","first no warning","utilisation",100,"points"),
            ("Net energy value","first no warning","cash_mw",1,"A$ / MW per slot")]
    rows=[]
    for title,s,k,scale,unit in labels:
        a,t=[one(x,source=s+j,metric=k) for j in ["","_duration"]]
        rows.append([title,unit,n(a.dates),signed(a.delta*scale,2),band(a.lo,a.hi,scale,2),n(t.dates),signed(t.delta*scale,2),band(t.lo,t.hi,scale,2)])
    b.table("Upper less lower|Units|Dates|Difference|95% range|Dates by h|By duration|95% range",rows)
    b.p("The last three rows use the first unwarned interval of each episode. Initial storage was slightly higher on the point estimate, with a range spanning zero. The upper band gave up ordinary energy value and supplied less at the initial spike. Matching duration narrows the discharge gap and its range then crosses zero. The data do not establish compensation for the routine cost.")
    b.p("This score also loses overlap as the fleet changes. Holding the September percentile reference fixed, only three units were in the lower band on 20 December. Requiring both bands to appear under both fixed and updated ranks leaves three dates for initial storage at unwarned starts and just one with comparable four-second output. This is too little evidence to treat the rank as a durable trading signal.")
    direct=one(x,source="first no warning_raw",metric="soc_clean")
    loose=one(x,source="first no warning_mapped",metric="soc_clean")
    b.p(f"The storage inference is sensitive to the network screen. The unrestricted difference is {signed(100*direct.delta)} points. Applying known directional flags while retaining dates with incomplete equations gives {signed(100*loose.delta)} points. The stricter mapped sample above gives a smaller estimate. None of these screens identifies the commercial reason for holding energy.")
    r=one(csv("afternoon_checks"),sample="high and idle",group="all")
    b.p(f"A separate test examined the first high-price interval from noon to 17:00. Only {n(r.observations)} supported unit-days on {n(r.days)} dates combined at least 60% storage with an absolute target under 5% of rating. In {n(r.later_export)} of them, the unit exported at least 0.2 MWh per rated MW from 17:00 to 21:00. A later spike occurred in {n(r.later_spike)}. There is too little independent evidence to infer a hedge obligation.")
    b.resources([("retention_tests","Retention contrasts and sensitivities"),("retention_coverage","Rank support"),("afternoon_checks","Later export checks"),("afternoon_opportunities","Afternoon observations")])


def cases(b):
    b.section("cases","Event replay","Stored energy can coexist with zero export availability")
    peaks=csv("case_peaks")
    x=csv("case_units")
    NSW=one(peaks,end="2026-10-12 14:20:00")
    start=one(csv("case_fleet"),day="2026-10-12",end="2026-10-12 14:10:00")
    b.p("The October New South Wales case illustrates the distinction between charge, availability, offered MW and the dispatch solution. The regulator’s review provides the regional context. The unit-level comparisons below come from the reconstructed AEMO records, including S0 and constrained units for this physical description.",10,14,15)
    b.table("Interval end|Region|Price|P5 T−30|Available|≤ $300|Export target|Est. export|SOC < 25%|Mapped",
        [[when(r.end),r.region,n(r.RRP,2),n(r.p5_30,2),n(r.g_cap),n(r.g_q300),n(r.export_target,1),n(r.ramp_gen_mw,1),fraction(r.soc_low,r.soc_valid),"Yes" if r.network_complete else "No"] for r in peaks.itertuples()])
    b.p("Selected regional maxima and tied intervals in 2026. Prices are A$/MWh. All four quantity columns are MW. Positive targets exclude charging loads. Estimated export is the average positive MW along a linear ramp from initial power to target. The low-storage count uses valid readings only.",small=True)
    b.p(f"On 12 October, the interval ending 14:10 settled at {aud(start.RRP)}/MWh against a T−30 price of {aud(start.p5_30)}. At 14:20 NSW reached {aud(NSW.RRP,0)}/MWh. The corresponding T−30 warning was already {aud(NSW.p5_30)}/MWh. The surprise at the beginning and the later high-price intervals were different forecasting problems.")
    b.figure("october_day","case_fleet","New South Wales on 12 October",
        "AEMO five-minute prices, bid versions, dispatch targets and screened initial storage. All registered bidirectional units are included in the physical totals. The T−30 estimate is for the same delivery.")
    b.p(f"At 14:20 the fleet declared {n(NSW.g_cap)} MW available for export and offered {n(NSW.g_q300)} MW at or below A$300/MWh. Positive targets totalled {n(NSW.export_target)} MW. A price far above the threshold can dispatch higher bands. More MW in a high band cannot by itself be read as a refusal to generate.")
    w=x[x.day.eq("2026-10-12")&x.duid.isin(["WTAHB1","ORABESS1","NESBESS1","ERB02"])].sort_values(["duid","end"])
    b.table("DUID|Interval end|Sep group|Initial SOC|Available MW|≤ $300 MW|Signed target MW|Export flag",
         [[r.duid,when(r.end),r.frozen,pct(r.soc),n(r.g_cap),n(r.g_q300),n(r.target,1),"Network" if r.grid_down else ("Other" if r.other_down else "None mapped")] for r in w.itertuples()])
    at=one(x,duid="WTAHB1",end="2026-10-12 14:20:00")
    after=one(x,duid="WTAHB1",end="2026-10-12 14:30:00")
    b.p(f"Waratah, WTAHB1, had {pct(at.soc)} initial storage, zero declared export MW and a {n(at.target)} MW target at 14:20. Ten minutes later it declared {n(after.g_cap)} MW with a {n(after.target)} MW target. Orana, ORABESS1, received its full 76 MW declared export target at both times despite starting below 20% charge. Both had the same S2 label on 30 September.")
    meters=csv("telemetry_intervals")
    before=one(meters,duid=at.duid,end=at.end)
    after_scan=one(meters,duid=after.duid,end=after.end)
    b.figure("measured_power","telemetry_october","Two batteries during the October episode",
        "AEMO four-second power for the complete half-hour, with the estimated linear path for each five-minute interval. The panels use different MW scales. The dashed line is a research estimate of the path from initial MW to the target.")
    b.p(f"During the interval ending at 14:20, Waratah’s measured power ranged from {n(before.power_min,1)} to {n(before.power_max,1)} MW. Average net export was {n(before.mean_power,2)} MW. At 14:30 its target was {n(after.target)} MW, the linear path averaged {n(after_scan.net_ramp,1)} MW, and measured power averaged {n(after_scan.mean_power,1)} MW. The target is for the end of the interval. Regulation, frequency response and ramp behaviour can all affect the path.",5,18,20)
    ic=one(csv("october_interconnector"),end="2026-10-12 14:20:00")
    b.p(f"The network equation {ic.CONSTRAINTID} was marginal at 14:20. The directional screen flagged {n(NSW.grid_down)} NSW units for network pressure and {n(NSW.other_down)} for other constraints. The signed VIC1-NSW1 dispatch flow was {n(ic.MWFLOW)} MW and the Victorian price was {aud(ic.VIC1)}/MWh. AEMO’s interconnector flows and reported limits are part of the dispatch solution. They do not measure the maximum secure physical transfer capacity or prove the cause of a particular unit’s target.",8,10)
    b.p("The morning cases show a different constraint. At 07:20 on 10 October, 17 of 18 valid NSW storage readings were below one quarter. At 06:35 on 15 December, 12 of 14 valid South Australian readings were below one quarter. The latter interval has an unresolved equation, so it appears in the physical replay and the sensitivity analysis only.")
    b.resources([("case_units","Individual units at regional peaks"),("case_intervals","Full case timelines"),("october_interconnector","NSW and Victoria flows"),("event_constraints","Marginal equation terms")])

def clocks(b):
    b.section("timing","Submission families","Similar submission times can accompany different offers")
    z=csv("execution_validation")
    main=z[z.method.eq("full")].set_index("as_at")
    g=csv("timing_guide").query("as_at==@LAST")
    m=one(csv("cross_layer_tests"),as_at=LAST)
    v=main.loc[LAST]
    b.p(f"Of {n(v.n)} units with sufficient submission history, {n(v.linked)} linked to {n(v.communities)} timing families in the latest window. E01 contained nine late-release units, two FCAS-active units and one mixed unit. E02 split evenly between FCAS-active and mixed units. {n(m.multi_strategy)} of the {n(m.families)} families contained multiple supported offer patterns.")
    b.figure("execution_clocks","execution_density","Submission phase and offer group by family",
       "AEMO acceptance times grouped into five-second bins. Each row is one family, and the counts at right describe its members. Similarity measures observed execution only.")
    b.table("Family|Units|Participants|Regions|S1|S2|S3|S4|S5|S0|DUIDs",
        [[r.family,n(r.units),n(r.participants),n(r.regions),*[n(getattr(r,k)) for k in ALL],r.duids] for r in g.sort_values("family",key=lambda a:a.replace({"E0":"EZ"})).itertuples()],names=(10,),detail="View all submission families and their DUID members")
    b.p("EU means enough history but no retained community. E0 means limited history. The code numbers are aligned between windows by overlapping members, so gaps in numbering are possible. A DUID needs 21 routine dates, at least 150 intraday rebids, and messages on 15 dates. The profile records the second within a repeating five-minute cycle.")
    b.p("The graph assigns 38% weight to circular timing similarity, 27% to the eight most common normalised explanation templates, 7% to reference format, 18% to excess coincidence within three seconds, and 10% to residual co-movement in offered MW. Coincidence is compared with shifts of one to four weeks in either direction. Residuals remove time-of-day averages and account for forecast revisions, residual demand, storage and capacity. That component uses complete forecast coverage through November.")
    b.p("An edge requires reciprocal membership in the six nearest neighbours and a score of at least 0.36. Leiden community detection groups connected units. Repeating the analysis without text, with timing alone, and with different edge thresholds checks whether the pattern survives routine design choices.")
    b.sub("Historical affiliations are an imperfect check")
    b.p("The reference is a published historical affiliation table for a subset of units. Only the 30 matched DUIDs with supported historical assignments enter the pair check. A pair counts as a predicted match only if the units are in the same linked community. Affiliations can change and several operators can use similar workflows.",13)
    rows=[]
    for end in [FIRST,LAST]:
        for key,name in [("full","Full"),("clock","Timing only"),("no_text","Without text")]:
            r=one(z,as_at=end,method=key)
            rows.append([end,name,n(r.ref_n),fraction(r.correct_pairs,r.linked_pairs),pct(r.precision),fraction(r.correct_pairs,r.known_same),pct(r.recall),n(r.ari,3)])
    b.table("Window end|Similarity|DUIDs|Correct / linked|Precision|Found / known|Recall|Adjusted Rand",rows)
    b.p(f"The timing and offer partitions are associated. For {n(m.units)} common linked units, normalised mutual information was {n(m.nmi,3)} compared with a within-region permutation median of {n(m.null_median,3)} over {n(m.permutations)} shuffles. The permutation probability was {n(m.permutation_p,4)}. Shared dispatch times and operating conditions can produce association. The match rates are too weak for identifying a current vendor, coordinated behaviour or a change of provider.")
    b.resources([("timing_guide","Family membership at both dates"),("execution_pairs","Pair scores and edge decisions"),("execution_validation","Historical affiliation tests"),("execution_sensitivity","Graph sensitivity"),("cross_layer_tests","Within-region permutations")])

def clustering(b):
    b.section("models","Clustering","Offer patterns overlap in a continuous feature space")
    b.p("The independent statistical check fitted only the 55 supported September units. It adjusted for region and duration and combined six groups of inputs. Supply and operating use each received 23% weight, revisions 18%, price-curve shape 15%, services 13% and charging 8%. These weights are design choices. Removing each block in turn tests dependence on that choice.")
    b.p("The curve comparison uses cumulative export and import bids at common price points. Prices observed more often in the earlier market receive more weight in the absolute-distance calculation. A convex archetype model expresses each unit as a mixture of extreme profiles. The weights measure resemblance. They carry no probability of a particular commercial objective.")
    z=csv("model_selection")
    a=z[z.method.eq("archetypes")].sort_values("k")
    b.table("Archetypes|Smallest group|Explained|Silhouette|Refit agreement|Refit Rand|Rand vs rules|Selection score",
      [[n(r.k),n(r.smallest),pct(r.explained),n(r.silhouette,3),pct(r.refit_match),n(r.refit_ari,3),n(r.ari_rules,3),n(r.criterion,3)] for r in a.itertuples()])
    winner=a.loc[a.criterion.idxmax()]
    b.p(f"For eligible models the score weights agreement across 32 refits at 55%, silhouette separation at 25% and explained variation at 20%. The five-profile fit narrowly leads. Its silhouette is only {n(winner.silhouette,3)} and its adjusted Rand agreement with the observable codes is {n(winner.ari_rules,3)}. A score near zero on the latter means little extra agreement beyond chance. The model cannot establish five natural types.")
    out=one(z,method="HDBSCAN")
    b.p(f"Alternative fits included k-means, Gaussian mixtures on principal components and density clustering. The density method left {n(out.noise)} of the 55 units outside its clusters. The register therefore uses transparent operating rules. The soft weights, the gap between the two largest weights and alternative assignments remain available for readers who want to test a different partition.")
    b.resources([("model_selection","All competing partitions"),("partition_comparisons","Unit assignments by model"),("archetype_weights","Soft membership weights"),("market_curve_weights","Price-curve weights")])


def money(b):
    b.section("value","Operating value","More active frequency service participation need not mean more cash")
    f=csv("operating_results")
    f=f[f.assignment.eq("frozen")]
    normal=f[f["sample"].eq("ordinary")].set_index("strategy").loc[S]
    events=f[f["sample"].eq("event days")].set_index("strategy").loc[S]
    comparison=csv("matched_ordinary_tests")
    b.p("The operating replay covers every registered day for the 55 September units during the following 81 days, including closures. It estimates energy value from the signed power path and the regional price. FCAS value adds enabled MW times the service price times five minutes for each of the ten services. A large enabled quantity earns little on a low-price service day.",5,7,9)
    b.table("Group|Ordinary days¹|Energy|FCAS|Combined|D−1 energy|Perfect energy|Event days¹|Event energy|Event FCAS",
        [[k,n(r.unit_days),n(r.cash_rate,2),n(r.fcas_cash_rate,2),n(r.combined_rate,2),n(r.pd_value_rate,2),n(r.perfect_value_rate,2),n(events.at[k,"unit_days"]),n(events.at[k,"cash_rate"],2),n(events.at[k,"fcas_cash_rate"],2)] for k,r in normal.iterrows()])
    b.p("¹ Counts are unit-days. Values are average A$ per rated export MW per trading day with equal unit-day weights. Ordinary means no regional interval above A$300/MWh. Event-day values include the full day, including charging. The two energy benchmarks omit services and assume nameplate access.",small=True)
    rows=[]
    for k in S[1:]:
        a,t=[one(comparison,group=k,source="ordinary_duration",metric=v) for v in ["cash_rate","combined_rate"]]
        rows.append([k+" vs S1",n(a.regions),n(a.dates),signed(a.delta,2),band(a.lo,a.hi,1,2),signed(t.delta,2),band(t.lo,t.hi,1,2)])
    b.table("Contrast|Regions|Dates|Energy gap|95% range|Combined gap|95% range",rows)
    b.p("These are matched ordinary dates and duration bands, in the same A$ per MW-day units. S2’s energy disadvantage narrows when services are included and the combined interval crosses zero. The two estimates still mix different sites, owners, outages, starting inventories and contracts. They cannot rank the returns from running an asset under a different bidding policy.")
    b.resources([("operating_results","Value by group and sample"),("matched_ordinary_tests","Matched daily comparisons"),("season_economics","Season splits"),("region_economics","Regional splits"),("monthly_economics","Unit-month totals")])
    b.sub("Energy schedules provide a consistent reference")
    a=csv("solver_checks")
    x=csv("benchmark_exceptions")
    b.p(f"Each of the 11,712 unit-days has two price-taking energy schedules. The day-ahead schedule uses the earlier predispatch run in 48 half-hours and holds MW constant for the six five-minute settlements. The second uses all 288 realised prices. Both start and end half full, apply 86% round-trip efficiency split equally between directions, respect rated charge and discharge MW, and limit internal discharge to 1.5 times energy capacity.")
    b.p(f"At non-positive model prices the energy-only solver bars discharge. It avoids a simultaneous charge and discharge artefact, but the forecast and hindsight optimisers then have different feasible sets. The forecast plan beat this restricted hindsight value on {n(len(x))} unit-days. A relaxed time-sharing calculation contained both values on all days. The fast inventory solver agreed within a cent with {n(len(a))} separate HiGHS linear-program checks.")
    b.p("These benchmarks impose daily inventories and omit actual unit outages, ramps, network dispatch, withheld technical information, warranty limits and bid effects on market prices. The calculated cash on a historical unit can sit above or below the model reference. Calling every difference an avoidable loss would overstate what the operator could have captured.")
    b.resources([("solver_checks","Energy optimiser reconciliation"),("benchmark_exceptions","Restricted-model exceptions"),("bound_checks","Relaxed bound checks")])
    b.sub("A separate test values the ability to offer services")
    z=csv("joint_summary")
    j=one(z,availability="all",sample="all")
    severe=one(z,availability="all",sample="severe region-day")
    b.p(f"The joint comparison covers {n(j.unit_days)} unit-days across all 12 dates with mainland prices above A$1,000/MWh in the full July to December sample and seven additional comparison dates. {n(j.positive_days)} unit-days included positive FCAS availability. The exercise uses the actual offered energy limits and FCAS enablement curves. Those future conditions would be unknown to a day-ahead forecaster.",9)
    slices=[("all","all","All selected"),("all","ordinary region-day","Ordinary"),("all","other event region-day","Other events"),
            ("all","severe region-day","Above $1,000"),("offered FCAS","all","FCAS available"),("no offers","all","No service offered")]
    b.table("Region-day sample|Unit-days|Proxy total|D−1 joint|Perfect energy|Perfect joint|Service increment|64 to 128",
        [[label,n(r.unit_days),*[n(r[k],2) for k in ["combined_rate","pd_joint_rate","perfect_only_rate","perfect_joint_rate","service_option_rate","grid_gain_rate"]]]
         for typ,key,label in slices for r in [one(z,availability=typ,sample=key)]])
    b.p("A$ per MW-day, weighted by rated MW. The last two rows split the same selected sample by service offers. Perfect energy here uses the same half-hour power limits as the joint model. The service increment subtracts that matched energy-only optimum from the joint optimum. It measures an opportunity under the model. Actual service payments can differ.",small=True)
    b.p("The dynamic program chooses half-hour energy and five-minute service volumes. It respects the observed trapezia, shared directional headroom, charge limits and the cycle budget. Regulation is tested in quarter increments of available capability. Contingency products each share headroom with regulation rather than assuming all contingency services are activated at once. Actual activation energy, dispatch pricing and network reclearing are outside this model.")
    b.p(f"Dividing the energy store into 32, 64 and 128 steps gave hindsight values of {aud(j.perfect_joint_32_rate)}, {aud(j.perfect_joint_64_rate)} and {aud(j.perfect_joint_rate)} per MW-day. The last refinement added {aud(j.grid_gain_rate)} overall and {aud(severe.grid_gain_rate)} on severe region-days. Observed proxies exceeded even the finest hindsight comparison on {n(j.exceedances)} unit-days. The discretisation and fixed terminal conditions matter most at the extremes.")
    b.resources([("joint_summary","Joint model by sample"),("matched_optimisation","Unit-day solutions at three resolutions")])
    b.sub("External reconciliation")
    ext=csv("external_summary")
    a=ext[ext["sample"].eq("similar capacity and coverage")]
    b.p(f"Across {n(a.duids.sum())} comparable unit-months, the monthly rank correlation between the reconstructed combined proxy and NEMPulse’s reported actual value ranged from {n(a.rank_correlation.min(),3)} to {n(a.rank_correlation.max(),3)}. Median absolute monthly gaps ranged from {aud(a.median_abs_gap.min(),0)} to {aud(a.median_abs_gap.max(),0)}. The check requires comparable status, no commissioning flag, matching day counts and power and energy ratings within 5%.",11,12)
    b.p("A high rank correlation partly reflects the size of the assets. The provider’s accounting, calendar cut, loss factors, telemetry and optimisation assumptions can differ. A midnight-boundary comparison is included where the previous trading day is available. December is a partial month in both comparisons.")
    b.resources([("external_summary","Monthly cross-check"),("external_comparison","Comparison by DUID and month")])


def trading(b):
    b.section("policy","Strategy replay","A high-price warning did not pay for a standing reserve")
    f=csv("policy_full")
    def case(plan,window,sample="all"):return one(f,window=window,plan=plan,sample=sample)
    d=case("T30","day")
    e=case("T30","evening")
    h=case("T30","day","extreme")
    b.p("The commercial hypothesis needs a decision rule with a measurable cost. This test starts with the same feasible day-ahead energy schedule for each of 55 batteries on 81 dates. It defers planned export until a price warning or a mandatory release time. It asks whether that timing adjustment adds gross energy value at unchanged market prices.")
    b.table("Step|Evening test|Full trading-day test",[
        ("Start holding","16:00","04:00"),
        ("Stop new deferrals","19:00","02:00 the next day"),
        ("Begin mandatory release","20:00","03:00 the next day"),
        ("Clear deferred inventory by","21:00","04:00 the next day"),
        ("Main price trigger","P5 above A$300/MWh at T−30","Same forecast and threshold"),
        ("Maximum extra inventory","20% of rated MWh above the original plan","Same limit subject to storage and export headroom")
    ],words=(0,1,2))
    b.p("For each delivery, the rule can use only its own forecast and the earlier plan. It keeps all original charging, total exported energy and terminal charge fixed. It only releases into non-charging slots with positive day-ahead prices and spare export capacity. A backwards feasibility check limits the amount carried so later charging can still fit. An alert can stop a new deferral or release energy already held.")
    b.p("The clock-only comparison uses the same storage limit, delivery window and feasibility constraints with no price trigger. The test excludes service revenue, bidding restrictions, physical ramping, availability outages and any movement in clearing prices from changing supply. The full-day version was added after observing that every severe interval in the assessment fell outside the evening window.")
    plans=[("clock","Clock only"),("T30","30 min"),("T15","15 min"),("T5","5 min"),("T30_high","30 min, $1,000"),("T30_small","30 min"),("T30_large","30 min")]
    rows=[]
    for k,title in plans:
        a,t=case(k,"evening"),case(k,"day")
        rows.append([title,pct(a.reserve,0),signed(a.gain,2),band(a.lo,a.hi,1,2),signed(t.gain,2),band(t.lo,t.hi,1,2),signed(t.against_clock,2)])
    b.table("Signal|Limit|Evening Δ|95% range|Full day Δ|95% range|Day vs clock",rows)
    b.p(f"Mean change in A$ per MW-day from the original energy plan, {aud(d.base)} per MW-day. Except where specified the price threshold is A$300/MWh. Every row has {n(d.observations)} unit-days in each window. Both the 10% and 30% clock controls are included in the downloads.",small=True)
    b.figure("timing_test","policy_full","How waiting changes estimated energy value",
      "AEMO vintage prices and the fixed-throughput schedule replay. Each point compares both schedules on identical unit-days. Bars resample complete trading dates and show 95% ranges.")
    x=one(csv("date_blocks"),contrast="day T30 minus baseline",block=7)
    y=one(csv("date_blocks"),contrast="evening T30 minus baseline",block=7)
    b.p(f"The evening T−30 rule changed {n(e.changed)} schedules. It earned more on {n(e.won)}, less on {n(e.lost)}, and had an average effect of {aud(e.gain)} per MW-day. The full-day rule earned more on {n(d.won)} unit-days but lost on {n(d.lost)}. It improved on clock-only timing by {aud(d.against_clock)} and still fell short of the unmodified plan by {aud(-d.gain)}.")
    b.p(f"The full-day gain was {aud(h.gain)} on {n(h.observations)} unit-days above A$1,000/MWh, spread over only {n(h.dates)} dates. The interval runs from {aud(h.lo)} to {aud(h.hi)}. On {n(case('T30','day','ordinary').observations)} ordinary unit-days the same rule lost {aud(-case('T30','day','ordinary').gain)}. Selecting only the severe days reverses the impression of the strategy.")
    b.p(f"Across the full fleet, evening deferral helped on {n(y.positive_days)} dates and full-day deferral on {n(x.positive_days)}. A seven-day block resample put the evening change between {aud(y.lo)} and {aud(y.hi)} and the full-day change between {aud(x.lo)} and {aud(x.hi)} per MW-day. Removing 12 October left the full-day result at {aud(case('T30','day','without Oct 12').gain)}.")
    sa=case("T30","evening","SA1")
    b.p(f"The full-day reserve reduced average value for each of the 55 batteries. In the evening trial, only the 13 South Australian units showed a positive average. Their regional change of {aud(sa.gain)} per MW-day has a range of {aud(sa.lo)} to {aud(sa.hi)}. The gains on 30 October and 16 December together exceeded the entire region’s net gain. The 13 units shared those prices, so they offer little independent confirmation.")
    b.callout("**Strategy implication.** Use the original energy schedule as the benchmark for this test. Do not adopt an automatic 20% reserve on the strength of these warnings. A battery with a contracted obligation, different efficiency, extra operating limits or a better forecast requires its own replay. This result does not test every possible value of flexibility.")
    b.resources([("policy_units","Main rule by DUID"),("policy_days","Region and date evidence"),("date_blocks","Contiguous-day uncertainty"),("timing_policy","Original October and November trial")])

def advance_sales(b):
    b.section("advance","Earlier sales","One battery on one day drove the gain from earlier sales")
    cases=csv("response_tests")
    def test(rule="T30",sample="all"):
        return one(cases,rule=rule,sample=sample)
    main=test()
    out=test(sample="without Oct 12")
    trim=test(sample="without best 3 dates")
    late=test(sample="November onwards")
    impact=one(csv("response_panel"),duid="LIMBESS1",day="2026-10-12")
    share=impact.gain/(main.gain*main.observations)
    b.p("Could a battery keep the day-ahead schedule and move a sale forward only when an attractive price comes into view? This follow-up came after the reserve test. It uses the same 55 units and 81 trading days. It provides an exploratory comparison, with no new holdout period.")
    b.p("At T−30, if the five-minute forecast exceeds A$300/MWh, look for a later planned export with a lower day-ahead price. Move the cheapest feasible sale first, taking the earlier one in a tie. Require a positive day-ahead price now, spare export capacity and no planned charging in this interval. Draw at most 20% of rated MWh below the original storage path. Recheck every intermediate energy balance, preserve daily throughput and finish at the original charge. Future warnings and actual prices play no role in the edit.")
    b.p(f"The rule changed {n(main.changed)} of {n(main.observations)} schedules. {n(main.won)} earned more, {n(main.lost)} earned less and one broke even to the tolerance used. Of {n(main.increases)} net increases in scheduled export, {n(main.true_increases)} coincided with prices over A$300/MWh. The additions were worth {aud(main.additions)} per MW-day. Reducing later sales cost {aud(-main.offsets)}, leaving {aud(main.gain)}.")
    rows=[]
    for k,label in [("day_ahead","Day-ahead only"),("T30","T−30"),("T15","T−15"),("T5","T−5"),("T30_high","T−30, $1,000"),
                    ("T30_small","T−30, 10% draw"),("T30_large","T−30, 30% draw"),("T30_evening","T−30, evening")]:
        r=test(k)
        e=test(k,"without Oct 12")
        rows.append([label,n(r.changed),n(r.days_ahead),signed(r.gain,2),band(r.lo,r.hi,1,2),signed(e.gain,2),band(e.lo,e.hi,1,2)])
    b.table("Trigger|Edits¹|Dates ahead|Change|95% range|Ex 12 Oct|95% range",rows)
    b.p("¹ Edits count battery-days. Dates ahead count trading days with a positive mean. Changes from the day-ahead schedule are in A$ per MW-day. Each row includes unchanged schedules. The final two columns remove 12 October. The day-ahead control feeds the original price forecast back into the rule. The evening variant moves sales only within 16:00 to 21:00.",small=True)
    b.p(f"One simulated battery-day accounted for {pct(share)} of the main rule’s total gain under equal unit weights. Removing 12 October lowered the gain to {aud(out.gain)} per MW-day. Removing the three strongest trading dates gave {aud(trim.gain)}. From November onwards the estimate was {aud(late.gain)} with a range of {aud(late.lo)} to {aud(late.hi)}. These tests describe concentration. They are unsuitable as rules for choosing dates.")
    b.figure("warning_sale","response_limits","What the model assumed for LIMBESS1 on 12 October",
        "The original schedule had zero export in these eight intervals. Bars show the hypothetical average MW. Diamonds show the historical end target and circles show the mean of 75 good four-second readings. The 14:30 reading failed the quality screen. RRP is the regional reference price.")
    q=csv("response_limits")
    d=q[q.duid.eq("LIMBESS1")&q.day.eq("2026-10-12")&q.increase]
    assert len(d)==8 and d.export_flag.all() and d.planned_mwh.eq(0).all()
    b.p(f"The rule moved {n(impact.moved,1)} MWh from late evening into eight high-price intervals at LIMBESS1. The model used the full {n(impact.mw)} MW in every one. The site had enough declared MW, yet every addition coincided with a network term opposing export. The historical target was zero in {n(d.target.abs().lt(.01).sum())} of the eight. This casts doubt on access to those prices. The original dispatch cannot tell us what a different bid would have cleared.",8)
    b.sub("How much survives a check against the dispatch record?")
    stress=csv("response_stress").query("sample=='all'").set_index("screen")
    checks=[("all","No check"),("known_clear","No known export pressure on increases"),("mapped","Every changed interval mapped"),
            ("cap_ok","Both schedules within declared limits"),("increase_ok","Limits and direction on increases"),("changed_ok","Limits and direction on every change")]
    b.table("Retrospective check|Kept days¹|Dates|Adds|Cuts|Equal units|95% range|MW weighted",
       [[label,n(r.retained),n(r.active_dates),n(r.added),n(r.reduced),signed(r.gain,3),
          band(r.lo,r.hi,1,3),signed(r.weighted,3)] for k,label in checks for r in [stress.loc[k]]],words=(0,))
    b.p("¹ Battery-days with an edit. These checks are separate. A failed check removes every change on the unit-day, including the offsetting sale. That day reverts to the original plan and remains in the denominator. Mean differences use A$ per MW-day. Weighting by rated MW uses the rating recorded on that day. The date ranges refer to the equal-unit result.",small=True)
    b.p("The limits check requires the larger of original and edited export MW to fit both the declared maximum and dispatch availability at the changed delivery. The directional check requires complete marginal equation coverage, no intervention and no opposing flag for that movement. A reduction requires room to move in the opposite direction. The known-pressure check allows unresolved equations. The published quantities and constraints were observed after the decision. These checks cannot be applied prospectively as written.")
    matched=stress.loc["changed_ok"]
    b.callout(f"**Keep the warning rule experimental.** Only {n(matched.retained)} of {n(main.changed)} edited battery-days passed the check on every change. The remaining average gain was below one cent per MW-day. This diagnostic cannot establish a tradable return. A forward test would need timely forecasts, plant limits, executable offers, dispatch and price feedback.")
    b.sub("The same decisions by September offer group")
    fixed=csv("policy_full")
    def delay(k,window):return one(fixed,window=window,plan="T30",sample=k)
    results=[]
    for k in S+["all"]:
        a=delay(k,"evening")
        t=delay(k,"day")
        c=test(sample=k)
        r=one(csv("response_stress"),sample=k,screen="changed_ok")
        results.append([k,n(c.units),n(c.observations),n(c.base,2),signed(a.gain,2),signed(t.gain,2),
                        signed(c.gain,2),n(c.changed),n(r.retained),signed(r.gain,3)])
    b.table("Group|Units|Days¹|Original|Evening hold|Day hold|Advance|Edits¹|Kept¹|Checked Δ",results)
    b.p("¹ Unit-days. Original is the plan’s simulated value. Remaining dollar columns are changes in A$ per rated MW-day with equal unit weights. All use a 20% limit and the same T−30 trigger. Checked Δ restores the original plan on unit-days that fail any changed-delivery check. Site size, region, duration and exposure differ across groups. These are alternative schedules for the registered batteries. They do not reveal the owners’ actual trading decisions.",small=True)
    w=csv("response_weights").query("sample=='all'").set_index("quantity")
    b.p(f"Weighting by rated export MW gives {aud(w.at['evening','weighted'])} for the evening hold, {aud(w.at['full','weighted'])} for the full-day hold and {aud(w.at['gain','weighted'])} for advancing sales before the limits check. The large change in the last estimate reflects the influence of a single 50 MW unit under equal weights.")
    b.resources([("response_tests","Trigger comparisons"),("response_units","Results by DUID"),("response_blocks","Date uncertainty"),
                 ("response_stress","Limits checks"),("response_weights","Capacity weights"),("response_changes","Schedule changes")])

def forecasts(b):
    b.section("forecast","Forecast use","Recent unit history is a stronger starting point than the group alone")
    f=csv("adaptive_results")
    q=f[f.cut.eq("all")].set_index("model")
    a=q.loc["median21"]
    t=q.loc["T30_with_group"]
    b.p("The target is the applied export offer at or below A$300/MWh as a share of rated export MW. Every evening slot counts, including closures. All predictive comparisons use the 55 supported September DUIDs. A unit’s lag history stops two trading days before delivery. No contemporaneous bid, storage reading, target, constraint flag or actual price enters those predictors.")
    old=csv("offer_transfer").query("cut=='whole'").set_index("model")
    b.p(f"An initial fixed-profile test from 15 October to 30 November scored {n(old.at['unit_clock','rows'])} observations. Absolute error was {n(100*old.at['group_clock','mae'],2)} percentage points for the group clock and {n(100*old.at['unit_clock','mae'],2)} for the September unit profile. Using the unit’s own two-day lag gave {n(100*old.at['lag_two_days','mae'],2)}. Giving the diagnostic access to its private T−30 stack reduced error to {n(100*old.at['private_T30','mae'],2)} points. That last result is unavailable to a public forecaster.")
    b.p("The next test expanded the recent history and added predispatch price, P5 price, residual demand and revisions available at each nominal cut. Gradient-boosted trees were fitted on 1 to 12 October, selected on 13 to 18 October, calibrated for an 80% interval on 19 to 25 October and tuned for an alert on 26 to 31 October. November supplies 30 evaluation dates. This follow-up reused the period for a different comparison, so it remains exploratory.")
    b.figure("forecast_comparison","adaptive_results","Absolute error in the final offer",
        "Each method uses the same 99,000 evening unit-intervals. A lower error is better. Forecast-vintage models are historical simulations with unverified receipt times.")
    names=[("d2","Two days earlier"),("d7","One week earlier"),("median7","7-day median"),("median21","21-day median"),
        ("D1_with_group","Day ahead + group"),("T30_history","T−30 without group"),("T30_with_group","T−30 + group"),("T15_with_group","T−15 + group")]
    b.table("Model|MAE, points|MAE, MW|Skill vs D−2|Coverage|Width, points|Recall|Precision|False alerts",
       [[label,n(r.mae*100,2),n(r.mw_mae,1),pct(r.skill_d2),pct(r.coverage),n(100*r.width,1),pct(r.recall),pct(r.precision),n(r.false_alert)] for k,label in names for r in [q.loc[k]]])
    b.p("MAE is mean absolute error per unit-interval. Skill is one minus the ratio of MAEs. An alert here predicts at least half of rated MW in the price range. Each model has its own October threshold selected for the best harmonic mean of precision and recall. These alerts address offered volume. The price warnings above address a separate target.",small=True)
    b.p(f"The 21-day median cut error by {pct(a.skill_d2)} relative to the two-day lag. Adding the September offer code to the T−30 tree helped by {n(100*t.lift_group,3)} points, with a date resampling range of {n(100*t.lift_low,3)} to {n(100*t.lift_high,3)} points. The simpler 21-day median still beat that tree by {n(100*(t.mae-a.mae),2)} points.")
    splits=f[(f.model=="median21")&f.cut.isin(["strategy","region","delivery"])]
    b.table("21-day median|Slice|Slots|MAE, points|Skill vs D−2|Coverage|Width, points",
        [[r.cut.capitalize(),r.sample,n(r.rows),n(r.mae*100,2),pct(r.skill_d2),pct(r.coverage),n(100*r.width,1)] for r in splits.itertuples()],
        detail="Check November performance by group, region and delivery time")
    b.p("The 80% interval is wide. S4 reached only 75.2% coverage in November, and the late evening had the largest error. Marginal coverage averaged across batteries does not guarantee useful uncertainty bounds for a particular site or high-price interval.")
    b.sub("The quantity and the chance of a revision need different estimates")
    g=csv("later_results")
    agg=csv("later_regional")
    def pick(y,k,w="Nov-Dec"):return one(g,window=w,target=y,method=k)
    def regional(y,k):return one(agg,window="Nov-Dec",region="all",target=y,method=k).mae
    b.p("A second test measures 165,000 unit-intervals from 1 November to 20 December. It also asks how many MW cross the threshold from T−30 to dispatch and whether a large release occurs. The net change includes availability moves. For the binary target every slot counts and a release requires matched positive availability and price ladder. This denominator differs from the conditional release rates used for classification.")
    rows=[]
    for k,title in [("lag2","Two days earlier"),("lag7","One week earlier"),("median21","21-day median"),("mean21","21-day mean"),
                    ("region_peer","Region peers"),("strategy_peer","Offer-group peers"),("strategy_blend","Own mean + peers")]:
        v=pick("release",k)
        rows.append([title,n(100*pick("applied",k).loss,2),n(100*pick("net",k).loss,2),n(regional("applied",k),1),
           n(regional("net",k),1),n(v.loss,4),pct(v.recall),pct(v.precision)])
    b.table("Estimate|Offer MAE|Move MAE|Region offer MW|Region move MW|Brier score|Recall|Precision",rows)
    b.p("The first two errors use percentage points of rated MW for individual DUIDs. Regional errors are mean absolute MW errors after summing the 55 covered units within each region and interval. A Brier score is the mean squared error of a binary probability. Lower is better. Peer averages exclude the unit itself and use only same-time history through D−2. The blend gives 21 parts to the unit and three to its September offer group.",small=True)
    blend=pick("release","strategy_blend")
    b.p(f"At the unit level the 21-day median had the lowest error for both the final offer and the change. It also improved on the two-day lag by {pct(pick('applied','median21','2026-12').skill_lag)} in December alone. At regional scale, summing recent means gave {n(regional('applied','mean21'),1)} MW error against {n(regional('applied','median21'),1)} MW for summed medians. Errors can offset between batteries, so the best individual estimator need not give the best aggregate.")
    b.p(f"Adding a small group weight to the unit mean lowered release probability error by {n(blend.lift_mean21,4)} on a Brier basis, with a date resampling range of {n(blend.low,4)} to {n(blend.high,4)}. At a {pct(blend.threshold,0)} alert threshold, it identified {n(blend.true_hit)} releases, missed {n(blend['miss'])} and raised {n(blend.false_alert)} false alerts. The benefit is modest. A group average alone performed worse than the unit’s recent frequency.")
    b.p("For a practical research baseline, use recent same-time medians for individual offered MW and check the regional sum of means separately. Keep the peer blend as a challenger for the probability of a large move. Validate it on later dates with measured data arrival times before operational use. No issue-time service or bid submission has been set up.")
    b.resources([("later_results","Later individual tests"),("later_regional","Regional errors"),("later_units","DUID errors"),("offer_transfer","Initial comparison"),("adaptive_selection","October model selection")])


def methods(b,u,s):
    b.section("method","Methods","What was observed and where the evidence runs out")
    b.p(f"The study covers {n(s['dates'])} complete NEM trading days from 1 July to 20 December 2026. The register contains {len(u)} scheduled bidirectional DUIDs with {n(u.mw.sum())} MW of rated export and {n(u.mwh.sum(),1)} MWh of storage at the latest cut. There are {n(s['unit_days'])} registered unit-days and {n(s['unit_bars'])} five-minute unit observations. The data contain Queensland, New South Wales, Victoria and South Australia. Tasmanian prices were retained for market checks but there was no corresponding eligible unit in the study register.",14,15,16)
    b.table("Question|Definition and consequence",[
      ("Which units count?","Use the scheduled bidirectional register effective at 04:00 each day. Of the 75 DUIDs, 74 have a battery fuel entry. MVSES1 has a solar entry and registered storage. It is in S0. Non-scheduled KEPBG1, KEPBL1 and MOORABS1 are outside the study."),
      ("What changed in December?","The November standing-data issue includes some forward-effective records. December uses those records and daily cross-checks. A later registration, capacity revision or new equation absent from that issue may be missed."),
      ("Which clock?","All times use fixed UTC+10. A trading day runs from 04:00 to 04:00. The first interval ends at 04:05 and the last ends the next morning at 04:00. Hours refer to interval starts unless an end is shown. Delivery times retain all five-minute observations."),
      ("Which version?","Link each energy direction to the accepted header and its complete sparse delivery ranges. Use the dispatch tracking record for the applied version. Reconstruct the earlier snapshot from the last accepted version at or before each cut. A previous trading-day default is flagged separately."),
      ("How are bands clipped?","Retain the cheapest export bands first and the highest willingness to pay for import first. Stop at the declared maximum. Keep nominal band prices for classification. A second check applies directional loss factors at the regional price threshold."),
      ("What counts as routine?","Exclude the entire trading day for the DUID’s region if any price exceeds A$300/MWh. Use 90 calendar days at each primary cut, with the same definitions for rolling updates. The price and value tests retain the omitted event days."),
      ("When is past activity adequate?","A prior day must have met both one equivalent discharge cycle over seven days and four over 28 days. The test uses a 3 June warm-up and takes effect the following day. A prior crossing remains valid. The date indicates data eligibility. The start of commercial operation may differ."),
      ("Which records qualify?","Require a complete, intervention-free day with at least 12 open intervals. A group needs at least 21 qualifying routine days, 300 usable evening supply slots, 300 daytime charging offer slots and 300 matched T−30 slots."),
      ("How is charge treated?","Initial stored MWh divided by registered capacity. Omit missing, negative or above 105% readings and flat runs of 12 or more slots with at least six material power readings. Require 90% usable storage and at least ten good days. The high-charge offer measures also need 60 qualifying slots."),
      ("How is the grid handled?","Match marginal equations by ID, effective date and version to their connection-point energy coefficients. A positive factor under an upper bound or a negative factor under a lower bound flags possible export pressure. Reverse the signs for import. Equality can affect both. Local signals without an assigned sign are screened conservatively.")
      ],words=(0,1))
    b.p("The direction checks describe a possible constraint on movement. The absence of a mapped directional term does not prove the unit could dispatch freely. The study does not reconstruct every power-system constraint or run an alternative market clearing. A timestamp shared by two units gives no evidence by itself of improper conduct.",4,8)
    b.sub("From the target to the cash proxy")
    b.p("For each interval, integrate the positive and negative portions of a linear path from initial MW to the signed dispatch target. If power crosses zero, integrate both triangles. Equivalent cycles divide estimated export MWh by registered storage MWh. The activity gate uses the positive part of interval-average MW for continuity with the warm-up data. The main discharge estimate integrates the sign crossing exactly.",5)
    b.p("The spot proxy multiplies the regional price by export MWh times the export loss factor less import MWh times the import loss factor. The export calculation uses the secondary transmission factor where present and otherwise the primary factor. Imports use the primary factor. Both include the distribution factor. Enabled MW can earn separate FCAS payments across services, while the intensity indicator uses the maximum to avoid counting simultaneous services as distinct blocks of power.",7,9)
    b.p("Initial power and target MW do not give actual metered settlement. State estimates can be revised. Unseen charging efficiency, control error, ancillary activation, station auxiliaries, local obligations, co-location, contracts, degradation and funding costs can all change value. These cash figures are estimates of gross market exposure.")
    b.sub("Price runs and availability")
    p=csv("predispatch_issues")
    delay=csv("delayed_runs")
    runs=csv("extension_runs")
    checks=csv("extension_archives")
    b.p(f"The D−1 benchmark uses the previous day’s 13:30-labelled predispatch file for each of {n(len(p))} trading days. It contains 48 subsequent half-hours per region and follows the 12:30 day-ahead cut-off. It is a possible later adjustment reference. It cannot represent the information available at the original gate. A five-minute forecast at T−30 uses a nominal run 35 minutes before the interval end.",3,14,15)
    b.p(f"Monthly forecast records cover July through November. The December extension processed {n(len(runs))} complete five-region runs. Two nominal releases had later file-generation times. The affected {n(len(delay))} region and horizon records used earlier coherent runs for the same target. The extension independently reconciled all 251 files previously selected for December spike checks. The complete denominator is used for warning accuracy and the timing simulation.")
    b.p("The source register distinguishes the forecast run, recorded processing or report generation, archive modification and the date fetched for this study. The actual historical publication and receipt timestamp at a participant is unavailable. The archive replay is conditional on timely receipt. It supplies no verified operational forecast or executable pre-dispatch order.")
    b.sub("Checks and exclusions")
    a=s["network"]
    b.table("Control|Coverage|Result",[
      ("Accepted version pairs",n(s["joined_headers"])+" headers",n(s["sparse_rows"])+" sparse ranges, with no duplicated GEN and LOAD counting"),
      ("Dispatch tracking",n(s["unit_bars"])+" unit intervals",n(s["standing"])+" carried intervals. No missing same-day version match"),
      ("Effective offer files",n(s["effective_checks"])+" directions",n(s["comparators"])+" dates including every severe mainland date"),
      ("Additional band check",n(s["checked_bands"])+" directions",n(s["mismatched_bands"])+" differences across matched ten-band records"),
      ("Regional dispatch prices",n(s["prices"])+" region intervals",n(s["price_differences"])+" price mismatches in the independent comparison"),
      ("Marginal equations",n(a["binding_rows"])+" observations",n(a["matched"])+" resolved and "+n(a["unknown"])+" unresolved"),
      ("Conservative screen",n(s["network_missing_times"])+" times",n(s["unknown_unit_bars"])+" unit observations excluded where equation coverage was incomplete"),
      ("Initial storage",n(s["storage_clean"])+" usable",pct(s["storage_clean"]/s["unit_bars"])+" of interval records. Quality failures can overlap"),
      ("Activity support",n(s["valid_days"])+" days",n(s["soc_checked"])+" valid days with sufficient storage readings"),
      ("Price extension",n(len(checks))+" source records",n(len(runs))+" five-minute forecast runs with retained hashes")
    ],words=(0,1,2))
    b.sub("Where the execution differs from the proposal")
    b.table("Proposed method|What was run and why",[
      ("Hawkes model for submission times","Compare near-simultaneous submissions with shifted weeks and residual changes in offered MW. A shared response to a published dispatch cycle can look like one unit triggering another. The analysis estimates excess coincidence without attributing influence."),
      ("Classifier with SHAP explanations","Predict later applied offers with and without the earlier group indicator. Explaining the fitted labels can describe a partition. The later test measures how much the label helps someone estimating supply."),
      ("Optimise energy and FCAS together","Use full-sample energy schedules and a separate joint calculation on 19 dates with matched energy limits. The joint grid and observed service offers limit its interpretation. It cannot provide a fleet-wide estimate of lost profit."),
      ("PELT and daily Bayesian change alerts","Solve the penalised weekly segmentation exactly over the short history and vary the penalty. The exercise identifies dates to review. There is too little subsequent history to calibrate a daily alarm for a change in contract or software."),
      ("Reclear the market after changing bids","Keep prices fixed in the timing experiment. Alternative market prices would require a validated dispatch model, complete equation coverage and assumptions about how other bidders would respond. The study makes no price-impact estimate.")
    ],words=(0,1))
    b.p("The sample covers Winter, Spring and part of Summer. It cannot establish full-season persistence or an annual return. Distinct delivery periods within a price episode share a common shock. Matched tests resample dates together across regions, and the alternative one-, seven- and fourteen-day blocks test serial dependence for daily contrasts. Bootstrap ranges are descriptive and do not correct for searching across many groups.")
    b.p("The study runs independently of interconnector forecasting models. No model bundle, DUID classification or historical input has been promoted to live use. A credible follow-up requires a new seasonal sample, actual receipt logs and the battery’s verified operating constraints.")
    b.resources([("daily_reconciliation","Daily joins and file digests"),("constraint_coverage","Equation support"),("unmapped_versions","Unresolved versions"),("storage_checks","Storage quality by unit"),("vintage_coverage","Forecast coverage by lead")])

def bibliography(b):
    b.section("sources","Evidence","Sources, attribution and reusable evidence")
    b.p("The complete evidence download at the top includes the table catalogue, the DUID field dictionary, the study protocol, reproducing code and checksums. It excludes the raw NEMWEB archives and large local calculations. The single HTML file includes the charts, the explorer and all its downloads. Source links require a connection.")
    b.p("AEMO data are drawn from NEMWEB and the monthly market archive. Individual source URLs, original archive members, collection times and SHA-256 hashes are in the evidence register. Some current-release URLs rotate. The original digests identify the actual inputs used here.",14,15,16)
    b.p("The monthly comparison uses NEMPulse data derived from AEMO under CC BY 4.0. The study matched units, filtered coverage and calculated differences and correlations. All classifications, scenarios, charts and interpretations are independent research.",11,12,17)
    b.resources([("catalog","Table catalogue"),("register_fields","Register definitions"),("sources","Primary source register"),("extension_archives","December archive register"),("extension_runs","Forecast file digests"),("telemetry_sources","Four-second file digests")])
    b.add('<p><a href="#top">Return to the downloads ↑</a></p>')
    b.bibliography()

def run():
    with own("report"):
        measure(72_000_000,"offline research note")
        b=Book()
        u=pd.read_csv(REPORT/"duid_groups.csv")
        a=read(EVIDENCE/"reconciliation.json")
        opening(b,u,a)
        assessment(b,a)
        patterns(b,u)
        explorer(b)
        supply(b)
        timing(b,u)
        changes(b,u)
        warning(b)
        outcomes(b)
        readings(b)
        retention(b)
        cases(b)
        money(b)
        trading(b)
        advance_sales(b)
        forecasts(b)
        clocks(b)
        clustering(b)
        methods(b,u,a)
        bibliography(b)
        b.save()
        print("Usage",measure(stage="report built")["bytes"])
if __name__=="__main__":run()

