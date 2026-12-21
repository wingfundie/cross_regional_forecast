"""Field descriptions, compact source and result catalogue, and portable archive."""
from __future__ import annotations
import csv as csvio
from pathlib import Path
import json
import zipfile
import pandas as pd
from .common import HERE,ROOT,STATE,REPORT,EVIDENCE,DATA,sha,read,dump
from .storage import measure,WORKBOOK
from .profiles import write
from .runner import own

FIELDS="""
duid id AEMO dispatchable unit identifier
name text Station or site from standing data
region id NEM pricing region
station id Station identifier
participant id Registered participant identifier
as_at date Latest profile cut
from_day date First date of latest 90-day window
strategy id Primary offer group S1 to S5 or S0 for insufficient evidence
strategy_name text English name of primary group
confidence text Within-window agreement and sample grade
reason text First failed evidence gate or eligible
mw MW Rated export maximum
load_mw MW Magnitude of rated import maximum
mwh MWh Registered energy capacity
hours h Registered energy capacity per rated export MW
co_located flag Wind or solar unit at the same station or connection
shared_cp flag Connection point used by more than one registered unit
registered_days days Trading days present in profile window
open_days days Full days with at least 12 positive-availability slots in either direction and no intervention
usable_days days Open days after the prior activity gate
normal_days days Usable days without a regional price above AUD 300 per MWh
peak_intervals slots Eligible routine evening slots with positive clipped export offers
charge_intervals slots Eligible routine daytime slots with positive clipped charging bids
late_eligible slots Matched evening pairs with identical positive maximum and ladder at both ends
late_releases slots Matched pairs adding at least one fifth of the maximum to export at or below AUD 300
peak_cap share Mean declared evening export availability divided by rated export MW
peak_cheap share Applied evening MW at or below AUD 300 per MWh divided by clipped offered MW
t30_release share Large additions per matched T-30 and applied evening pair
t30_remove share Large removals per matched T-30 and applied evening pair
cap_change share Change in maximum MW among eligible evening T-30 comparisons
peak_cheap_rated share Mean evening MW at or below AUD 300 per MWh divided by rated export MW
high_cheap share Applied evening offer share at or below AUD 300 with at least 50 percent initial storage
peak_full share Eligible evening slots at or above 60 percent of energy capacity
clean_soc share Initial storage passing range and flat-line checks on routine days
soc_usable flag Sufficient storage support for conditioning
hold_60 share At AUD 150 to 280 evening price, at least 60 percent charged and absolute target under 5 percent
soc_at16 share Mean initial charge at 16:00
soc_at20 share Mean initial charge at 20:00
cycles cycles/day Estimated positive export MWh per registered MWh on an average routine day
load50_rated share Mean daytime MW bid at or above AUD 50 per MWh divided by rated import MW
load_release share Matched daytime charge offers adding at least 20 percent of the cap at or above AUD 50
solar_fraction share Estimated charge MWh between 10:00 and 15:00 divided by total charge MWh
evening_fraction share Estimated export MWh between 16:00 and 21:00 divided by total export MWh
fcas_intensity share Average maximum enabled service MW per rated export MW
fcas_frequency share Slots with a positive enablement
rebids_day per_day Accepted intraday energy rebids per routine trading day
applied_rebid_share share Intraday rebids used for at least one dispatch interval
late_messages per_day Material export changes in either direction touching a delivery under 30 minutes ahead
peak_low share Evening clipped export at or below AUD 100 per MWh
peak_100_300 share Evening clipped export over AUD 100 up to 300 per MWh
peak_300_1000 share Evening clipped export over AUD 300 up to 1000 per MWh
peak_tail share Evening clipped export above AUD 1000 below the ceiling tier
peak_top share Evening clipped export at or above the greater of AUD 15000 and 90 percent of the top bid
entropy nats Mean entropy across positive evening bands at or below AUD 300
block_stability share Same label in 100 circular week-block resamples
rule_stability share Same label in 15 alternate rule specifications
early_flag flag T-30 share at least 70 percent
release_flag flag Release proportion at least 25 percent
higher_flag flag Applied share at most 40 percent
fc_flag flag FCAS intensity at least 35 percent
retention_rank score Mean of four oriented percentile ranks relative to September
corner id Largest soft membership component from the September fit
weight share Largest convex component weight
gap share Difference between largest and next largest soft weights
transition text Change in primary code from the September cut
family id Submission community, EU if unlinked or E0 if insufficient
min_support flag Passed timing requirements
timing_days days Qualifying routine days in the timing assessment
timing_messages count Intraday rebids in the timing assessment
timing_per_day per_day Intraday rebids per timing assessment day
modal_second s Most frequent second since the start of a five-minute cycle, 0 to 299
mode_share share Fraction of messages at that second
concentration score Magnitude of the mean circular phase vector
degree count Neighbour links in the retained timing graph
link_stability score Mean Jaccard overlap of peer membership under alternate graph settings
first date First observed register date in the full sample
last date Last observed register date in the full sample
fuel text Energy source recorded for the associated generating unit
registered_mw MW Registered generating capacity, distinct from maximum capacity
connection id Network connection-point identifier
first_eligible date First day passing the prior activity and daily availability tests
storage_clean share Storage readings passing the range and flat-line checks in the full sample
offer_fraction share Intervals with positive declared availability in at least one direction
last_strategy_break date Latest offer change week surviving both alternate penalties
last_execution_break date Latest submission change week surviving both alternate penalties
event_support text Number-of-dates support category for screened assessment spikes
watch text Suggested historical interpretation check
test_offer_mae share Individual absolute error for applied share using a 21-day median
test_net_mae share Individual absolute error for the net late change using a 21-day median
test_release_brier score Brier error for a large release using a 21 to 3 blend of own and group history
test_evening_gain AUD/MW-day Evening deferral less fixed day-ahead schedule at 20 percent and T-30
test_day_gain AUD/MW-day Full trading-day deferral less fixed day-ahead schedule at 20 percent and T-30
test_advance_gain AUD/MW-day Warning-only advance less the same day-ahead schedule at 20 percent and T-30
"""
ECON="""
unit_days days Registered unit-days in sample
cycles cycles/day Daily equivalent discharge cycles
cash_rate AUD/MW-day Mean estimated net energy cash per rated MW
fcas_cash_rate AUD/MW-day Mean FCAS value per rated MW
combined_rate AUD/MW-day Mean energy and FCAS value per rated MW
perfect_value_rate AUD/MW-day Hindsight energy benchmark
pd_value_rate AUD/MW-day Day-ahead forecast plan at realised prices
value_ratio ratio Sum of estimated energy cash divided by sum of hindsight benchmark
cash AUD Estimated net energy cash
fcas_cash AUD Estimated frequency service cash
event_fraction ratio Net energy cash earned above AUD 300 divided by total if positive
severe_cash AUD Net energy cash from slots above AUD 1000 per MWh
"""
EVENTS="""
unit_bars slots Five-minute observations in sample
dates days Distinct trading dates
episodes count Distinct regional price episodes
soc_count slots Observations with supported initial storage
soc share Mean supported initial charge fraction
delivered share Estimated discharge divided by rated MW times exposed hours
target20 share Positive target of at least 20 percent of rating
pre_offer share Mean earlier eligible export at or below AUD 300 divided by rating
applied_offer share Mean applied eligible export at or below AUD 300 divided by rating
repricing_n slots Comparable positive-capacity offer pairs
release share Comparable pairs with a large release
price_weighted ratio Estimated net energy cash divided by loss-adjusted value of full exports at rating
"""
PATHS="""
through slots Evening matched deliveries with unchanged ladder and cap throughout
clean_released slots Sustained releases on those deliveries
clean_rate share Sustained releases divided by all-version matches
lead_p25 s 25th percentile of time from sustained release until delivery begins
lead_p50 s Median time from sustained release until delivery begins
lead_p75 s 75th percentile of time from sustained release until delivery begins
last_300 share Sustained releases within 300 seconds of interval start
reversed slots At least one crossing followed by a final offer below the threshold
prior_share share T-30 export MW at or below AUD 300 divided by the sum of like-for-like maximum MW
final_share share Applied export MW at or below AUD 300 divided by the same like-for-like maximum
share_change share Final minus T-30 share with the same positive maximum and prices through every version
"""
READINGS="""
slots slots All relevant five-minute DUID intervals before the telemetry quality screen
complete slots Direct unit and participant matches with all 75 good four-second observations
support days Distinct trading dates with at least one complete measurement
coverage share Share of eligible DUID intervals with a complete measurement
ramp_fraction share Gross export estimated using the initial-to-target ramp divided by rated exposure on complete observations
observed_fraction share Gross export from four-second FPP readings divided by rated exposure on complete observations
rate_mae share Mean absolute difference between measured and ramp-estimated export as shares of rated exposure
"""

def defs(raw):
    return {k:(unit,note) for k,unit,note in (r.strip().split(" ",2) for r in raw.strip().splitlines())}

def fields():
    basic=defs(FIELDS)
    for minutes in (15,30,60):
        basic[f"t{minutes}_cheap"]=("share",f"Evening MW at or below AUD 300 per MWh divided by maximum MW at T-{minutes}")
    for k,v in {"prior_p50":"earlier amount","applied_p50":"applied amount","net_p10":"10th percentile of the net change",
              "net_p50":"median net change","net_p90":"90th percentile of the net change"}.items():
        basic["at18_"+k]=("MW",("Median " if k.startswith(("prior","applied")) else "")+v+" at or below AUD 300 for the interval ending 18:00")
    records=[]
    for name in pd.read_csv(REPORT/"duid_groups.csv",nrows=0).columns:
        view="Latest 90 days through 20 Dec or latest standing data"
        key=name;lookup=basic
        for prefix,group,source in [
            ("fpp_all_","All regional exceedances including flagged slots",READINGS),
            ("fpp_start_","Screened episode starts without a T-30 warning",READINGS),
            ("fpp_","Screened intervals above 300",READINGS),
            ("all_spike_","All spike intervals, including flagged",EVENTS),
            ("spike_","Screened intervals above 300",EVENTS),
            ("onset_","Screened episode starts above 300",EVENTS),
            ("extreme_","Screened intervals above 1000",EVENTS),
            ("ordinary_","Full days at or below 300",ECON),
            ("assessment_","All registered dates",ECON)]:
            if name.startswith(prefix):
                key=name[len(prefix):];lookup=defs(source);view="1 Oct to 20 Dec. "+group;break
        if name.startswith("path_"):key=name[5:];lookup=defs(PATHS);view="Latest routine evenings. Direct revision paths only"
        if name.startswith("sep_"):key=name[4:];view="3 Jul to 30 Sep, earlier labels"
        if name.startswith("test_"):view="1 Oct to 20 Dec, frozen 55" if name.endswith("_gain") else "1 Nov to 20 Dec, frozen 55"
        if name.startswith("at18_"):view="30 Nov to 20 Dec inclusive, all dates"
        if name in ("offer_fraction","storage_clean","first","last","first_eligible") or name.endswith("_break"):view="Full 1 Jul to 20 Dec"
        unit,note=lookup[key]
        records.append(dict(field=name,unit=unit,sample=view,definition=note))
    write(pd.DataFrame(records),"register_fields")

SECTIONS="""
Measured output|telemetry_sources|AEMO next-day FPP source URLs, byte ranges, member digests, quality counts and projection hashes
Measured output|telemetry_outage telemetry_gaps|25 November file boundaries, market notice sources, verified daily and weekly identity and unavailable observations
Measured output|telemetry_intervals|Five-minute measured output, data quality and the dispatch estimate for every later high-price DUID interval
Measured output|telemetry_units telemetry_summary|Matched four-second coverage, export and import and estimated value by window, unit and group
Measured output|telemetry_october|Waratah and Orana four-second samples with separate linear ramps on 12 October
Measured output|telemetry_matches telemetry_cells|Complete-pair comparisons by common region-day and duration, including missing-data stresses
Measured output|trailing_tests trailing_cells|Fixed and weekly group contrasts on identical supported delivery opportunities, including joint changes by date
Study records|register_fields|Field definitions and sample windows for the main DUID register
Study records|sources extension_runs extension_archives|Original URLs, archive members, timestamps and input SHA-256 digests
Study records|daily_reconciliation effective_bid_checks reconciliation|Daily and aggregate matching counts between offers, tracking and dispatch
Study records|constraint_coverage directional_exclusions unmapped_versions|Equation version coverage, missing mappings and signed masks
Study records|price_coverage predispatch_issues vintage_coverage delayed_runs|Prices, forecast vintages, coverage and use of earlier generations
Study records|storage_checks storage_sensitivity|Storage plausibility, continuity and alternate denominators
Universe|non_scheduled pre_registration_pairs unit_coverage|Eligible history and exclusions by DUID
Universe|group_guide region_groups strategy_membership|Original and latest codes, support, measurements and DUID lists
Universe|current_profiles discovery_profiles full_period_profiles rolling_profiles|Ratios, numerators and activity support for each profile window
Universe|duid_half_hours group_half_hours|Ordinary-day profile in 48 half-hour slots starting at 04:00
Universe|supply_reference evening_reference|21-day quantiles of rated, earlier and applied offers and late movements
Universe|s2_changes|Signed MW changes by late-release DUID over the last 21 evenings, from T-30 to the applied offer at or below AUD 300
Universe|s2_sensitivity|Distribution of daily S2 net MW at each evening slot, leaving out one unit at a time and the two largest by rating
Rebids|message_months message_types unit_message_counts arrival_counts|Paired energy submissions classified by time and changes affecting future deliveries
Rebids|release_audit release_carried|Coverage of all intervening versions and omitted carried defaults
Rebids|release_summary release_units release_distribution|Sustained release times in seconds before delivery, clean rates and reversals
Rebids|revision_response warning_response|Offer changes conditional on nominal forecast prices and revisions
Execution|timing_guide execution_membership execution_density|DUID submission profiles, community codes and phase histograms
Execution|execution_pairs execution_sensitivity execution_validation|Neighbour scores, graph stability and pair validation against historical data
Execution|historical_crosscheck cross_layer_tests cross_layer_groups|Published comparisons and association between timing and offer groups
Persistence|change_candidates change_support weekly|Weekly observations, eligibility and alternative change penalties
Persistence|membership_persistence strategy_history transitions|Earlier code, weekly reassignments and latest membership
Persistence|assignment_retest assignment_retest_units|Ordinary reassessment without relabelling the September cohort
Persistence|group_resampling sensitivity|Circular weekly resampling and alternate threshold or sample definitions
Statistical models|archetypes archetype_weights strategy_centres|Convex profiles, coordinate weights and summary measures
Statistical models|model_selection model_resampling partition_comparisons market_curve_weights|Clustering comparisons, resample results and empirical price mass
High prices|event_calendar event_by_day event_fleet event_periods|Regional price and operating conditions at interval or trading-day scale
High prices|event_support event_warnings onset_warnings|All assessment spikes, episode starts, deadline-specific warnings and support
High prices|public_warning_accuracy warning_full|False alerts, misses, precision, recall and warning totals by cut
High prices|event_group_results event_observations onset_actions|Event results by assignment, screen, DUID and offer action
High prices|duid_event_results duid_all_event_results duid_onsets duid_severe_results|Unit evidence for screened and unrestricted spike samples and episode starts
High prices|event_paths event_path_cells spike_leads|Around onset, group mean paths, final version lead and earlier bid snapshots
High prices|matched_event_tests matched_event_cells|Matched output contrasts and their common region-day cells
High prices|clock_control_tests clock_control_observations|Same-unit time-of-day and storage-conditioned controls
High prices|retention_tests retention_cells retention_coverage|Four-component rank bands, overlap, matched differences and sensitivities
High prices|afternoon_checks afternoon_opportunities|First afternoon spike with later evening dispatch and price
Case studies|case_fleet case_groups case_intervals case_peaks case_units|Selected regional maxima, adjacent five-minute observations and DUID-level details
Case studies|event_constraints october_interconnector|Marginal equation terms and signed NSW and Victoria flows on 12 October
Economics|operating_results monthly_economics season_economics region_economics|Observed proxy, service and alternative schedule values by cohort
Economics|daily_unit_results duid_economics duid_ordinary duid_event_days|DUID value estimates and benchmark exposure
Economics|matched_ordinary_cells matched_ordinary_tests|Group differences within common region-days and duration partitions
Economics|solver_checks bound_checks benchmark_exceptions|Independent linear-program validation, time-sharing bound and exceptions
Economics|joint_summary matched_optimisation|Energy and service optimisation, selected availability and storage grids
Economics|external_comparison external_summary|Comparison against monthly NEMPulse figures, CC BY 4.0 derived from AEMO
Strategy test|timing_policy timing_policy_daily timing_policy_units|Original October and November evening deferral test
Strategy test|policy_full policy_days policy_units|81-day schedule comparisons across two windows and nine timing rules
Strategy test|response_tests response_blocks|Moving a later sale forward after a price warning, with sensitivity to lead, threshold, validation date and block length
Strategy test|response_units response_days response_panel|Earlier sale comparison by DUID, region and date, with matched day-ahead and reserve outcomes
Strategy test|response_changes|Every net five-minute change for the T-30 sale advance, processing time and both sides of the paired energy and value calculation
Strategy test|response_limits response_stress response_weights|Retrospective checks of changed deliveries against availability and directional screens, plus unit and capacity weights
Strategy test|date_blocks|One, seven and fourteen-day bootstrap uncertainty on paired daily differences
Offer forecasting|offer_transfer offer_transfer_daily|Static September profile comparisons with a separate private-information diagnostic
Offer forecasting|adaptive_alert_tuning adaptive_selection adaptive_windows|October model selection, interval and alert tuning
Offer forecasting|adaptive_results adaptive_daily adaptive_units|November offer tests, equal-row absolute errors and alert checks
Offer forecasting|later_results later_daily later_units later_regional|November to 20 December offer, movement and release forecasts, including regional totals
"""

def catalogue():
    cols={}
    for s in SECTIONS.strip().splitlines():
        group,names,description=s.split("|")
        for k in names.split():
            if k in cols:raise ValueError(k)
            cols[k]=(group,description)
    records=[]
    for f in sorted(EVIDENCE.glob("*")):
        if not f.is_file() or f.name=="catalog.csv":continue
        group,note=cols.pop(f.stem)
        if f.suffix==".csv":
            with f.open(encoding="utf-8-sig",newline="") as r:
                data=csvio.reader(r)
                header=next(data)
                rows=sum(1 for _ in data)
        else:header=list(read(f));rows=1
        records.append(dict(section=group,table=f.name,rows=rows,columns=len(header),purpose=note,
             fields=" | ".join(header),bytes=f.stat().st_size,sha256=sha(f)))
    if cols:raise ValueError(("missing outputs",sorted(cols)))
    out=pd.DataFrame(records).sort_values(["section","table"])
    write(out,"catalog")
    return len(out)

def codefiles():
    return sorted(p for p in HERE.rglob("*") if p.is_file() and p.suffix.lower() in {
        ".py",".txt",".json",".mjs",".html",".js",".css"} and "__pycache__" not in p.parts)

PROVENANCE=REPORT/"provenance"
RECORDS=("frozen","price_extension","forward","model_summary","network_final","telemetry_results","response_test")

def preserve_records():
    PROVENANCE.mkdir(exist_ok=True,parents=True)
    for key in RECORDS:
        p=STATE/(key+".json")
        dst=PROVENANCE/p.name
        if p.is_file() and (not dst.is_file() or sha(dst)!=sha(p)):
            dst.write_bytes(p.read_bytes())
        if not dst.is_file():raise FileNotFoundError(dst)

def members():
    items={}
    for f in sorted(EVIDENCE.glob("*")):
        if f.is_file():items["evidence/"+f.name]=f
    items["duid_groups.csv"]=REPORT/"duid_groups.csv"
    for f in codefiles():
        items["reproduce/"+f.relative_to(ROOT).as_posix()]=f
    for f in [ROOT/"tests/test_battery_rebids.py"]:
        items["reproduce/"+f.relative_to(ROOT).as_posix()]=f
    for key in RECORDS:
        p=PROVENANCE/(key+".json")
        items["audit/"+p.name]=p
    items["RUNBOOK.txt"]=HERE/"RUNBOOK.txt"
    items["study_protocol.json"]=HERE/"protocol.json"
    return items

def archive():
    items=members()
    sums={k:sha(v) for k,v in items.items()}
    path=REPORT/"evidence.zip"
    tmp=path.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as out:
        def put(k,data):
            info=zipfile.ZipInfo(k,(2026,12,21,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            out.writestr(info,data,compresslevel=6)
        for k,p in items.items():put(k,p.read_bytes())
        put("SHA256SUMS.json",json.dumps(sums,sort_keys=True,indent=2).encode("utf-8"))
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() is not None:raise ValueError("damaged evidence")
        for k,v in sums.items():
            if sha(z.read(k))!=v:raise ValueError(k)
    tmp.replace(path)
    return path.stat().st_size

def run():
    with own("catalog"):
        measure(34_000_000,"archive")
        preserve_records()
        fields()
        count=catalogue()
        print(count,"tables, zip bytes",archive(),measure(stage="evidence archived")["bytes"])
if __name__=="__main__":run()

