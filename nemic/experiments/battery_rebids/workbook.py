"""Prepare exact source extracts and run the one Artifact Tool workbook builder."""
from __future__ import annotations
import os
from pathlib import Path
import subprocess,json,sys
import pandas as pd
from .common import DATA,REPORT,EVIDENCE,ROOT,HERE,dump,sha
from .profiles import FIRST,LAST
from .outputs import csv
from .storage import WORKBOOK,measure
from .runner import own

PREVIEW=DATA/"workbook"
PRICE="https://nemweb.com.au/Reports/CURRENT/Public_Prices/"
MMS="https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/"
OFFERS="https://nemweb.com.au/Reports/CURRENT/Next_Day_Offer_Energy_SPARSE/"
DISPATCH="https://nemweb.com.au/Reports/CURRENT/Next_Day_Dispatch/"

def tab(name,frame,columns,preview,colour):
    specs=[x.split("|") for x in columns.strip().splitlines()]
    data=frame[[c[0] for c in specs]].copy()
    # JSON nulls remain empty cells, distinct from valid numerical zeros.
    records=json.loads(data.to_json(orient="values",double_precision=12))
    return dict(name=name,rows=records,preview=preview,color=colour,
                columns=[dict(key=s[0],title=s[1],width=int(s[2]),kind=s[3] if len(s)>3 else "") for s in specs])

def workbook_data():
    f=pd.read_csv(REPORT/"duid_groups.csv")
    g=csv("group_guide")
    g=g[g.as_at.eq(LAST)].sort_values("strategy",key=lambda v:v.replace({"S0":"SZ"}))
    p=csv("policy_full")
    p=p[p["sample"].isin(["all","ordinary","spike","extreme","S1","S2","S3","S4","S5","NSW1","SA1","VIC1","QLD1"])].copy()
    p["window"]=p["window"].map({"day":"Full day","evening":"Evening"})
    d=csv("change_candidates")
    d["largest_signal"]=d.largest_signal.replace({"sin":"Arrival phase","cos":"Arrival phase","h":"Wording diversity",
        "log_rate":"Rebid frequency","q300":"Applied share","earlier":"T−30 share","release":"Late release",
        "willing":"Daytime demand","cycles":"Daily cycling","fcas_peak":"FCAS intensity","peak_headroom":"Available MW"})
    d["layer"]=d.layer.map({"strategy":"Offers","execution":"Timing"})
    d["evidence"]=d.strong.map({True:"Both checks",False:"Primary only"})
    d=d.sort_values(["duid","first_week_after","layer"])
    names={"T30":"30 min · $300","clock":"Clock","T15":"15 min · $300","T30_high":"30 min · $1,000",
           "T5":"5 min · $300","T30_large":"30 min · $300","T30_small":"30 min · $300","clock_small":"Clock","clock_large":"Clock"}
    p=p.assign(rule=p.plan.map(names),share=p.reserve)
    if p.rule.isna().any() or p.window.isna().any():raise ValueError("policy labels")
    p["priority"]=p["sample"].map({"all":0,"ordinary":1,"spike":2,"extreme":3}).fillna(4)
    p=p.sort_values(["priority","sample","window","share","rule"])
    earlier=csv("response_units").sort_values(["strategy","region","duid"])
    leg=csv("response_panel")
    rest=leg[leg.day.ne("2026-10-12")].groupby("duid").gain.mean()
    earlier["without_oct"]=earlier.duid.map(rest)
    r=csv("supply_reference")
    r=r[r.level.ne("unit")].copy()
    r=r.sort_values(["level","region","strategy","period"])
    r["level"]=r.level.map({"regional group":"Within region","regional total":"Region","group total":"Group"})
    if r.level.isna().any() or not r.days.eq(21).all():raise ValueError("reference labels")
    codes=f[["strategy","duid","region","mw","confidence"]].copy()
    f["timing_similarity"]=f["link_stability"].where(~f.family.isin(["EU","E0"]))
    f["shared_site"]=f.shared_cp.map({True:"Yes",False:"No"})
    f["co_site"]=f.co_located.map({True:"Yes",False:"No"})
    f["soc_quality"]=f.soc_usable.map({True:"Pass",False:"Thin"})
    tabs=[
        tab("DUIDs",f,"""
duid|DUID|118
name|Station or site|360
region|Region|96
strategy|Group|91
strategy_name|Offer pattern|166
mw|Export MW|118|int
mwh|Energy MWh|132|dec
confidence|Stability|127
family|Timing|98
sep_strategy|30 Sep group|135
reason|Support check|210
normal_days|Routine days|132|int
transition|Since September|171
hours|Hours|99|dec
load_mw|Import MW|117|int
participant|Participant ID|144
station|Station ID|115
connection|Connection ID|143
co_site|Co-located|121
shared_site|Shared point|132
fuel|Fuel in register|192
first|First in sample|148|date
last|Last in sample|148|date
""","A1:I15","#1D6C73"),
        tab("Offers",f,"""
duid|DUID|113
strategy|Group|92
normal_days|Routine days|132|int
t30_cheap|At T−30|115|pct
peak_cheap|Applied|112|pct
t30_release|Late release|128|pct
t30_remove|Late removal|135|pct
late_eligible|Matched slots|146|int
cycles|Cycles/day|116|two
fcas_intensity|FCAS / MW|128|pct
peak_cap|Max / MW|128|pct
peak_cheap_rated|Applied / MW|139|pct
peak_low|≤ $100|103|pct
peak_100_300|$100 to $300|145|pct
peak_300_1000|$300 to $1,000|151|pct
peak_tail|High tier|116|pct
peak_top|Ceiling tier|128|pct
solar_fraction|Daytime charge|155|pct
evening_fraction|Evening export|152|pct
load50_rated|Buy ≥ $50 / MW|155|pct
rebids_day|Rebids/day|118|dec
high_cheap|High SOC offer|148|pct
peak_full|SOC ≥ 60%|132|pct
clean_soc|Clean storage|137|pct
soc_quality|SOC support|134
block_stability|Block match|134|pct
rule_stability|Rule match|127|pct
retention_rank|Retention index|153|two
corner|Archetype|120
weight|Largest weight|153|pct
path_through|Matched all versions|187|int
path_clean_released|Sustained releases|166|int
path_clean_rate|Strict rate|121|pct
path_lead_p25|Lead P25 sec|139|dec
path_lead_p50|Median lead sec|157|dec
path_lead_p75|Lead P75 sec|139|dec
path_last_300|Last 5 min|131|pct
path_reversed|Reversed|124|int
path_prior_share|Strict T−30|140|pct
path_final_share|Strict applied|154|pct
path_share_change|Strict change|144|pct
""","A1:J15","#1D6C73"),
        tab("Replay",f,"""
duid|DUID|118
region|Region|102
sep_strategy|30 Sep group|136
ordinary_unit_days|Usual days|128|int
ordinary_cash_rate|Energy $/MW/day|181|cash
ordinary_fcas_cash_rate|FCAS $/MW/day|171|cash
ordinary_cycles|Cycles/day|128|two
spike_dates|Spike dates|121|int
spike_unit_bars|Spike slots|123|int
spike_delivered|Spike output|136|pct
spike_soc|Spike SOC|121|pct
spike_soc_count|SOC sample|125|int
spike_pre_offer|T−30 / MW|133|pct
spike_applied_offer|Applied / MW|139|pct
onset_dates|Start dates|123|int
onset_delivered|Start output|143|pct
extreme_dates|Extreme dates|150|int
extreme_delivered|Extreme output|155|pct
all_spike_unit_bars|All spike slots|147|int
all_spike_delivered|All output|121|pct
event_support|Event support|187
test_offer_mae|Offer MAE|120|pct
test_net_mae|Move MAE|120|pct
test_release_brier|Release Brier|142|three
test_evening_gain|Evening gain $|145|cash
test_day_gain|Full day gain $|145|cash
test_advance_gain|Advance gain $|155|cash
""","A1:I15","#324F7E"),
        tab("Measured",f,"""
duid|DUID|122
region|Region|92
sep_strategy|30 Sep group|141
spike_unit_bars|Screened slots|139|int
fpp_complete|Complete|111|int
fpp_support|Dates|89|int
fpp_coverage|Coverage|115|pct
fpp_ramp_fraction|Ramp export|135|pct
fpp_observed_fraction|Measured export|164|pct
fpp_rate_mae|Absolute gap|136|pct
fpp_start_slots|Unwarned starts|164|int
fpp_start_complete|Complete starts|159|int
fpp_start_support|Start dates|139|int
fpp_start_ramp_fraction|Start ramp|138|pct
fpp_start_observed_fraction|Start measured|162|pct
all_spike_unit_bars|All slots|122|int
fpp_all_complete|All complete|137|int
fpp_all_observed_fraction|All measured|149|pct
""","A1:J15","#236465"),
        tab("Execution",f,"""
duid|DUID|118
family|Timing|99
strategy|Group|102
sep_family|30 Sep timing|145
timing_days|Routine days|144|int
timing_messages|Rebids|119|int
timing_per_day|Rebids/day|129|dec
modal_second|Modal second|144|int
mode_share|Modal share|136|pct
concentration|Concentration|156|two
degree|Links|94|int
timing_similarity|Link stability|149|pct
last_execution_break|Last robust shift|156|date
last_strategy_break|Offer shift|138|date
""","A1:J15","#324F7E"),
        tab("Shifts",d,"""
duid|DUID|119
layer|Series|123
first_week_after|Week starting|150|date
largest_signal|Main change|185
evidence|Penalty check|152
weeks_before|Weeks before|141|int
weeks_after|Weeks after|132|int
release_before|Release before|152|pct
release_after|Release after|148|pct
earlier_before|T−30 before|136|pct
earlier_after|T−30 after|124|pct
q300_before|Applied before|149|pct
q300_after|Applied after|151|pct
submissions_before|Rebids/day before|175|dec
submissions_after|Rebids/day after|168|dec
clock_s_before|Phase before (s)|164|dec
clock_s_after|Phase after (s)|161|dec
""","A1:I15","#324F7E"),
        tab("Policy",p,"""
rule|Signal|160
window|Window|120
share|Store limit|123|pct
sample|Sample|110
dates|Dates|100|int
observations|Unit-days|120|int
changed|Plan moved|124|int
base|Day-ahead $|136|cash
value|Alternative $|145|cash
gain|Gain $|115|cash
lo|Low 95% $|139|cash
hi|High 95% $|138|cash
against_clock|vs clock $|133|cash
lift_low|vs clock low $|149|cash
lift_high|vs clock high $|154|cash
won|Higher|103|int
lost|Lower|102|int
""","A1:K15","#324F7E"),
        tab("Advance",earlier,"""
duid|DUID|128
region|Region|109
strategy|30 Sep group|148
days|Days|85|int
changed|Days edited|129|int
base|Day-ahead $|139|cash
reserve|Deferral gain $|157|cash
gain|Advance gain $|165|cash
without_oct|Ex 12 Oct gain $|170|cash
increases|Additions|121|int
true_increases|Above $300|132|int
reductions|Reductions|138|int
advanced_mwh|Moved MWh|139|dec
peak_fraction|Max draw|131|pct
""","A1:I15","#236465"),
        tab("Supply",r,"""
level|Scope|137
region|Region|93
strategy|Group|84
interval_end|End NEM|107
units|DUIDs|90|int
mw|Rated MW|105|int
prior_p50|T−30 MW|108|dec
applied_p50|Applied MW|127|dec
net_p10|Net P10 MW|122|dec
net_p50|Net P50 MW|126|dec
net_p90|Net P90 MW|126|dec
average_add_mw|Release MW|125|dec
release_per_slot|All slots|119|pct
release_given_match|Matched|119|pct
available_p50|Available MW|143|dec
net_mean|Net mean MW|133|dec
days|Days|85|int
""","A1:K15","#1D6C73")
    ]
    for t in tabs:
        if len(t["rows"])==0:raise ValueError(t["name"])
    check=g[["strategy","name","units","mw","stable","mwh"]].to_dict("records")
    if int(g.units.sum())!=len(codes) or int(g.mw.sum())!=int(codes.mw.sum()):raise AssertionError("independent group check")
    return dict(tabs=tabs,groups=check,asof=LAST,cut=FIRST,rows=len(f),export=int(f.mw.sum()),energy=f.mwh.sum(),
                citations=[["NEM registration and prices",MMS],["Energy offer versions",OFFERS],["Targets, storage and FCAS",DISPATCH],
                           ["Regional price records",PRICE],["Five-minute forecasts","https://nemweb.com.au/Reports/CURRENT/P5_Reports/"],
                           ["Predispatch prices","https://nemweb.com.au/Reports/CURRENT/PredispatchIS_Reports/"],
                           ["Four-second FPP power","https://nemweb.com.au/Reports/CURRENT/FPPDAILY/"]])

def run():
    with own("workbook"):
        measure(18_000_000,"spreadsheet")
        PREVIEW.mkdir(parents=True,exist_ok=True)
        WORKBOOK.parent.mkdir(parents=True,exist_ok=True)
        payload=workbook_data()
        dump(PREVIEW/"research.json",payload)
        home=Path(os.environ.get("BATTERY_NODE_HOME",Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/node"))
        env=dict(os.environ,ARTIFACT_TOOL_DOCS=str(home/"node_modules/@oai/artifact-tool/docs/spreadsheets"))
        node=home/"bin"/("node.exe" if os.name=="nt" else "node")
        # Running the sole builder on stdin resolves packages in the bundled runtime.
        proc=subprocess.run([str(node),"--input-type=module","-",str(PREVIEW),str(WORKBOOK)],
            input=(HERE/"workbook.mjs").read_bytes(),env=env,cwd=home,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (PREVIEW/"build.log").write_bytes(proc.stdout)
        if proc.returncode:
            print(proc.stdout.decode("utf-8","replace")[-2200:])
            raise RuntimeError("Spreadsheet build failed")
        sidecar=WORKBOOK.with_suffix(".xlsx.inspect.ndjson")
        if sidecar.is_file():
            sidecar.replace(PREVIEW/sidecar.name)
        print("Verified workbook",sha(WORKBOOK),WORKBOOK.stat().st_size,measure(stage="spreadsheet done")["bytes"])

if __name__=="__main__":run()
