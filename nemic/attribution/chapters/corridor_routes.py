"""Route chapters share measurement conventions, not a national mechanism conclusion."""
import pandas as pd
from nemic.attribution.chapters.corridor_exhibits import NETWORK, SPLITS, cash_curve, data, direction, fmt, surface, table, trace
from nemic.attribution.report import aud, pct

SOURCES = [(f'corridor_{key}', label, f'evidence/corridor_{key}.csv') for key,label in (
    ('case_plants','Native cleared MW of named endpoint price-setting units'),
    ('persistence_pressure','Release at like elapsed duration under different preceding pressure'),
    ('case_unit_terms','Five-minute unit contributions and unresolved balance in eligible cases'),
    ('equation_allocation_coverage','Eligible and excluded onsets for local-unit allocation'),
    ('offer_cases','Selected actual offers, effective times and observed endpoint setters'))] + [
    ('corridor_review','Dated source review, search terms and limits of the public chronology','../../execution/congestion_attribution_v1/CORRIDOR_SOURCE_REVIEW.md'),
    ('aer_q225','AER, Electricity prices above A$5,000/MWh, April to June 2025, pp. 5–8 and Tables 1–3','https://www.aer.gov.au/publications/reports/performance/prices-above-5000mwh-april-june-2025'),
]
ROUTES = {
    'QNI': ('Gas supply on one side, an evening ramp on the other', ('QLDNSW','NSWQLD'),
        'Brisbane and Sydney gas prices provide a dated fuel comparison. A cheaper Brisbane gas day would support southbound transfer only if Queensland units supplied additional MW rather than displacing Queensland coal. In reverse, NSW midday solar can meet local demand, be absorbed locally or cross into Queensland. Directlink faces the same endpoint prices.',
        'The AER distinguishes April and May 2025 network limitations from the June combination of widespread demand, low wind and unavailable coal. The same NSW price premium need not imply the same source of supply.', 'aer_q225'),
    'Directlink': ('A second northern path need not carry the marginal MW', ('QLDNSW','NSWQLD'),
        'The metered northern border and the controllable converter are different measurement points. Gas in Queensland and solar in New South Wales create the same regional contrasts as for QNI. A change in local load between the measurement points could nevertheless alter Directlink border flow without a matching change in converter dispatch.',
        'Compare Directlink with QNI at the same minute, in the same signed direction. Neither a low flow nor the title of a local incident report establishes a converter instruction. That explanation requires an independent target or telemetry and local load.', 'terranora15'),
    'VNI': ('Which region supplied the NSW ramp?', ('VICNSW','NSWVIC'),
        'When NSW demand rises after grid wind and solar fall, Victoria can increase coal or hydro output, Snowy can supply within NSW, or QNI can bring power from Queensland. Northbound VNI flow distinguishes only part of that balance. In the reverse direction, pumping can absorb NSW solar and can also change a network limit through its location.',
        'On 28 May 2025 Mt Piper 1 attempted to return from a planned outage but did not return as expected (AER, Table 2). A failed return is not a new loss of online output. A systematic test needs the prior expected return as well as the subsequent availability measurement.', 'aer_q225'),
    'Heywood': ('Surplus SA wind and the ability to import after sunset', ('SAVIC','VICSA'),
        'South Australian wind can supply Victoria or displace South Australian gas. If Victorian wind rises at the same time, or storage absorbs the surplus, the eastbound change may be small. In reverse, a rise in SA demand net of grid renewables tests the pull on Victorian supply. Compare the same clocks on Murraylink.',
        'Distributed solar reduces operational demand, but operational demand does not measure load armed for under-frequency shedding. Two equally sunny hours cannot by themselves identify a protection constraint. An effective equation, armed load and the available import headroom are distinct observations.', 'ufls20'),
    'Murraylink': ('Inland generation and a second route into South Australia', ('VICSA','SAVIC'),
        'The westbound contrast uses available solar at inland Victorian units linked to the dated network equations. Statewide solar is not a substitute. Eastbound, SA wind faces the same Victorian demand as on Heywood; different flows on the two paths can still reflect different local network conditions.',
        'A scheme that permits more transfer before a contingency has not necessarily operated. Test the applicable equation against local generation and the signed change on Heywood. Without independent scheme telemetry retain the local movement, not a claim about a particular runback.', 'capabilities24'),
    'Basslink': ('Cable reversals separate mainland incentives from Tasmanian supply', ('TASVIC','VICTAS'),
        'A Victorian evening ramp can draw Tasmanian wind and hydro north. On a sunny Victorian afternoon the reverse flow can meet Tasmanian load while conserving water. Previously observed stored GWh and available turbine MW measure different constraints; neither is the offered value of water.',
        'Losing an import and losing an export impose different balancing requirements on Tasmania. Compare same-direction operation separately from reversals, outages and zero flows. A local reserve price or a high Victorian price does not identify a cable restriction.', 'fcas25'),
}
PRESSURE = {'gas_basis':'Brisbane less Sydney gas price, negative versus nonnegative on evening gas days', 's_solar_available':'high versus low source available solar at midday', 's_wind_available':'high versus low source available wind', 'd_residual_ramp':'large versus small destination residual-demand ramp', 's_inland_solar_available':'high versus low available inland solar at electrically linked Victorian units'}


def primary_summary(r, ev, asset, side):
    primary=data(ev,'primary',asset,side)
    rep=primary[primary.split.eq('replication')].iloc[0]
    pressure=PRESSURE.get(rep.exposure, str(rep.exposure).replace('_',' '))
    change=f'{rep.effect*100:+.2f} percentage points' if pd.notna(rep.effect) else 'not estimable'
    r.p(f'{direction(side)}: {pressure}. The replication difference in next-hour onset incidence was {change} ({fmt(rep.matched_hours)} matched hours; {fmt(rep.exposed_days)} exposed and {fmt(rep.control_days)} control days). Decision: {rep.status}. Dispatch evidence: {rep.mechanism_status}.', 'corridor_primary','corridor_pathways')
    r.table('Comparable hours and uncertainty, '+direction(side),'Exposed minus matched controls in percentage points (pp), not a share of congestion attributed to the exposure. The interval is a seven-day block bootstrap. Balance is the largest absolute standardised difference after matching.', ['Period','Exposed h','Matched h','Match rate','Max imbalance','Difference (pp)','95% interval (pp)'],[[SPLITS[q.split],fmt(q.exposed_hours),fmt(q.matched_hours),pct(q.match_fraction),fmt(q.max_abs_smd,2),fmt(100*q.effect,2),f'{fmt(100*q.ci_low,2)} to {fmt(100*q.ci_high,2)}'] for q in primary.itertuples()],'corridor_primary','corridor_balance')
    if pd.notna(rep.reason): r.p('Reason for the decision: '+str(rep.reason).rstrip('.')+'.','corridor_primary')
    removed=rep.get('leave_week_reversals')
    if pd.notna(removed):
        quality=rep.get('high_quality_effect')
        r.p(f'Removing a single week reversed the estimated sign in {fmt(removed)} of {fmt(rep.get("weeks_tested"))} omissions. Restricting both arms to higher-quality observations produced {fmt(100*quality,2) if pd.notna(quality) else "no estimate"}'+(' percentage points' if pd.notna(quality) else '')+f' from {fmt(rep.get("high_quality_hours"))} matched hours. These checks qualify the result; they are not additional primary tests.', 'corridor_primary','corridor_falsification')
    measures={'s_change_output_gas':'Origin gas output change', 's_change_dispatch':'Origin generation change', 's_change_solar':'Origin solar output change', 's_change_wind':'Origin wind output change', 'flow_growth_mw':'Directional flow growth', 'limit_contraction_mw':'Directional limit contraction', 'binding_min':'Economically binding minutes', 'origin_price':'Origin price', 'destination_price':'Destination price', 'positive_cash':'Positive pool cash', 'negative_cash':'Negative pool cash'}
    path=data(ev,'pathways',asset,side); path=path[path.contrast.eq('primary') & path.split.eq('replication') & path.endpoint.isin(measures)].copy(); path['measure']=path.endpoint.map(measures)
    table(r,'pathways','From dispatch to money, '+direction(side),SPLITS['replication']+'. Each row uses complete endpoint measurements for its matched sets. Values are means, not a counterfactual supply curve. Tasmanian cash here is notional.',path,[('measure','Measure'),('units','Unit'),('matched_hours','Matched h'),('exposed_mean','Exposed'),('control_mean','Controls'),('effect','Difference')],2)
    diagnostic_labels={'documented_topology':'Different documented network state at like pressure',
                       'gas_continuous_per_dollar':'Per A$1/GJ higher source-minus-destination gas basis',
                       'gas_bottom_vs_top_quintile':'Low versus high gas basis', 'prior_hydro_storage':'High versus low prior hydro inventory',
                       'ufls_relay_load':'High versus low verified load armed for shedding'}
    sec=data(ev,'secondary',asset,side)
    sec=sec[sec.split.eq('replication') & sec.contrast.isin(diagnostic_labels)].copy()
    sec['comparison']=sec.contrast.map(diagnostic_labels); sec['difference']=100*sec.effect
    table(r,'secondary','Network and fuel alternatives, '+direction(side),f'{SPLITS["replication"]}. Diagnostics only: differences in onset incidence in percentage points, per A$1/GJ for the continuous basis row. They do not qualify as independent replication tests.',sec,[('comparison','Comparison'),('exposed_days','Exposed days'),('control_days','Control days'),('matched_hours','Matched h'),('difference','Difference (pp)'),('status','Status'),('reason','Limits')],2)


def worked(r,ev,asset,side):
    cases=data(ev,'cases',asset,side); tr=data(ev,'case_trace',asset,side)
    table(r,'cases','Case selection, '+direction(side),f'{NETWORK}. NEM interval ends. A named near-limit case without a confirmed dual is unconfirmed and is excluded from onset counts.',cases,[('case','Case'),('time','Event'),('analogue_time','Comparison'),('eligible_intervals','Eligible intervals'),('reason','Selection rule')])
    pairs=data(ev,'case_pairs',asset,side)
    nearest=set(pd.to_datetime(pairs[['nearest_time','nearest_contrast_time']].stack().dropna()))
    for c in cases.itertuples():
        if pd.isna(c.time): continue
        fallback=pd.Timestamp(c.time) in nearest
        if not fallback and c.case not in ('median onset','unconfirmed near setter','cheap gas with and without dispatch response','contrary cheap gas with and without dispatch response'): continue
        if fallback: r.p('Nearest documented case only. The registered exposure and contrary-day comparison did not qualify; this timeline does not establish the proposed mechanism.', 'corridor_case_pairs')
        sample=tr[tr.case.eq(c.case)]; zero=sample[sample.minutes.eq(0)&sample['sample'].eq('event')]
        if len(zero):
            z=zero.iloc[0]; prior=sample[sample.minutes.eq(-30)&sample['sample'].eq('event')]; hour=sample[sample.minutes.eq(60)&sample['sample'].eq('event')]
            if side=='QLDNSW':
                r.p(f'The contemporaneous Brisbane-minus-Sydney hub basis was {aud(z.gas_basis,2)}/GJ. Hourly Queensland gas dispatch was {fmt(z.s_output_gas)} MW across {fmt(z.s_participating_gas)} participating units, against {fmt(z.s_output_coal)} MW of coal. These are fuel-day and hourly observations, not five-minute innovations. The parallel route carried {fmt(z.other_route_flow)} scheduled MW towards NSW.', 'corridor_case_trace','corridor_supplement_sources')
            if asset=='Basslink':
                r.p(f'The last eligible Tasmanian system storage observation was {fmt(z.prior_storage_gwh)} GWh. Hydro dispatch was {fmt(z.s_output_hydro)} MW at the origin and {fmt(z.d_output_hydro)} MW at the destination. A prior stock level does not establish the value of water in the price.', 'corridor_case_trace','corridor_supplement_sources')
            r.p(f'At {z.time} the schedule was {fmt(z.flow)} MW towards the destination against a reported {fmt(z.limit)} MW limit. Headroom was {fmt(z.headroom)} MW. The source price was {aud(z.origin_price,2)}/MWh and the destination price {aud(z.destination_price,2)}/MWh. The asset contributed {aud(z.signed_asset_cash)} signed; the positive directional pool was {aud(z.positive_cash)}. For Basslink before regulation these are metered notionals.', 'corridor_case_trace')
            if len(prior):
                pre=prior.iloc[0]; r.p(f'Over the preceding half-hour, headroom consumption was {fmt(pre.headroom-z.headroom,1)} MW: {fmt(z.flow-pre.flow,1)} MW of flow growth plus {fmt(pre.limit-z.limit,1)} MW of limit contraction. Reported setter at the start: {fmt(pre.version_key)}. At the selected end: {fmt(z.version_key)}. A switch is not a generator contribution.', 'corridor_case_trace')
            if len(hour):
                end=hour.iloc[0]; status={1:'confirmed economically binding',0:'observed nonbinding'}.get(end.binding,'unknown'); r.p(f'One hour later the directional status was {status}; scheduled flow was {fmt(end.flow)} MW and the destination premium was {aud(end.spread,2)}/MWh.', 'corridor_case_trace')
        trace(r,sample,asset,side,c.case)
        plants=data(ev,'case_plants',asset,side); plants=plants[plants.case.eq(c.case)&plants.minutes.eq(0)]
        if not plants.empty:
            table(r,'case_plants','Named units setting endpoint prices at the selected clocks','Cleared energy MW at the centre of each case window. Selection identifies price setters, not necessarily a plant that moved the boundary. The download carries the native five-minute track.',plants,[('sample','Clock'),('time','Interval end'),('DUID','Unit'),('cleared_mw','Cleared MW')])
    terms=data(ev,'case_unit_terms',asset,side); terms=terms[terms.measured_terms.gt(0)]
    if not terms.empty:
        table(r,'case_unit_terms','Measured unit terms on an unchanged setter',f'{NETWORK}. Directional limit change in MW, not headroom consumption. The unresolved amount is retained rather than assigned to the largest unit.',terms,[('time','NEM end'),('largest_duid','Largest measured unit'),('largest_duid_change_mw','Unit term (MW)'),('local_duid_change_mw','All measured local terms (MW)'),('rhs_change_mw','RHS (MW)'),('unresolved_mw','Unresolved (MW)')])


def render(r,ev):
    for asset,(title,sides,geography,rival,source) in ROUTES.items():
        r.section('corridor-'+asset.lower(),asset+': '+title)
        cov=data(ev,'coverage',asset).groupby('direction')[['eligible_days','usable_days','known_intervals','eligible_intervals','binding_intervals']].sum()
        r.bullets([f'{direction(d)}: {fmt(cov.loc[d,"binding_intervals"])} confirmed binding intervals; status known for {fmt(cov.loc[d,"known_intervals"])} of {fmt(cov.loc[d,"eligible_intervals"])} intervals on {fmt(cov.loc[d,"usable_days"])} of {fmt(cov.loc[d,"eligible_days"])} delivery days ({NETWORK}).' for d in sides], 'corridor_coverage')
        monthly=data(ev,'coverage',asset); worst=monthly.assign(observed=monthly.known_intervals/monthly.eligible_intervals).sort_values(['observed','month','direction']).iloc[0]
        r.callout('context','Coverage and precision',f'The least complete month-direction was {worst.month}, {direction(worst.direction)}: {fmt(worst.known_intervals)} of {fmt(worst.eligible_intervals)} five-minute statuses known. Intervals without a verified status do not enter the nonbinding population.', 'corridor_coverage')
        r.p(geography,source,'corridor_protocol'); r.p(rival,source,'corridor_review')
        sibling={'QNI':'Directlink','Directlink':'QNI','Heywood':'Murraylink','Murraylink':'Heywood'}.get(asset)
        if sibling:
            target='#corridor-'+sibling.lower()
            r.doc.html.append(f'<p>Same border and regional prices: <a href="{target}">compare {sibling}</a>.</p>')
            r.doc.md.append(f'Same border and regional prices: [compare {sibling}]({target}).')
        for side in sides:
            r.subsection(asset.lower()+'-'+side.lower(),direction(side)+': pressure, transfer and price')
            primary_summary(r,ev,asset,side)
            z=data(ev,'physical_states',asset,side)
            table(r,'physical_states','How the path ran by season and clock block',f'{NETWORK}, {direction(side)}. Flow, limit and headroom are separate medians in MW; they need not subtract exactly. Near means headroom below the larger of 10 MW and 5% of a nonnegative limit. Sensitivities at 5, 25 and 50 MW are in the download.',z,[('season','Season'),('block','Block'),('usable_flow','Flow intervals'),('forward','Forward'),('zero','Zero'),('reverse','Reverse'),('forced','Forced opposite'),('near','Near limit'),('counter_price','Counter-price'),('flow_p50','Flow MW'),('limit_p50','Limit MW'),('headroom_p50','Headroom MW')])
            n=int(z.binding_intervals.sum()); named=int(z.confirmed_named.sum()); other=int(z.positive_bind_other.sum())
            r.p(f'At {fmt(n)} confirmed binding ends, the reported setter was confirmed in {fmt(named)}'+(f' ({pct(named/n)})' if n else '')+f'; another linked binding equation appeared in {fmt(other)}. These groups can overlap. Independently, {fmt(z.near5.sum())}, {fmt(z.near25.sum())} and {fmt(z.near50.sum())} ends met the 5, 25 and 50 MW proximity tests. Near-boundary ends need not be economically binding.', 'corridor_physical_states')
            surface(r,data(ev,'surface',asset,side),asset,side)
            causes=data(ev,'flow_causes',asset,side)
            table(r,'flow_causes','How the headroom was consumed',f'{NETWORK}, {direction(side)}. Half-hour change at confirmed onsets; components are signed medians and need not sum to median consumption. Split dates are specified in the methods.',causes,[('split','Period'),('cause_class','Classification'),('onsets','Onsets'),('days','Days'),('median_flow_growth_mw','Flow growth (MW)'),('median_limit_contraction_mw','Limit contraction (MW)')])
            spells=data(ev,'spell_timing',asset,side)
            table(r,'spell_timing','Which spells lasted another half hour?',f'{NETWORK}, {direction(side)}. Risk sets contain only confirmed onsets still binding at the given age. A missing next observation censors, rather than demonstrates release.',spells,[('split','Period'),('elapsed_min','Age (min)'),('still_binding','At risk'),('release_within_30','Released'),('censored_within_30','Censored'),('days','Onset days'),('flow_mw','Flow (MW)'),('limit_mw','Limit (MW)'),('spread','Spread (A$/MWh)')])
            risk=data(ev,'persistence_pressure',asset,side)
            risk=risk[risk.elapsed_min.eq(60)&risk.split.eq('replication')]
            if not risk.empty:
                table(r,'persistence_pressure','After an hour of binding, did the restriction release?',f'{SPLITS["replication"]}, {direction(side)}. At the same 60-minute spell age, measure releases in the next half-hour. The denominator for the fraction excludes cases censored during follow-up; pressure is measured in the preceding hour.',risk.assign(release=risk.release_fraction.map(pct)),[('preceding_primary','Prior pressure'),('still_at_risk','At risk'),('released_next30','Released'),('censored_next30','Censored'),('release','Release fraction')])
            worked(r,ev,asset,side)
        r.callout('context','How we know','Open the five-minute trace for the two endpoint prices, hourly fuel output, other-path flow and contemporaneous equations. Check the monthly coverage before interpreting the frequency of those events. The unit allocation has a stricter, separately counted reconstruction test.', 'corridor_case_trace','corridor_equation_allocation_coverage','corridor_offer_cases')
        cash_curve(r,ev,asset,sides,data(ev,'cases',asset))
        false=data(ev,'falsification',asset); false=false[false.split.eq('replication') & false.endpoint.isin(['flow_growth_mw','sibling_flow_growth_mw'])]
        if not false.empty:
            table(r,'falsification','Does the flow signature also occur on another clock or path?',f'{SPLITS["replication"]}. Matched mean differences in signed flow growth (MW). Pseudo-onsets compare the same clock seven days earlier or later on observed nonbinding days. The sibling check uses the contemporaneous parallel path.',false,[('direction','Direction'),('check','Comparison'),('matched_hours','Matched h'),('exposed_mean','Exposed MW'),('control_mean','Comparison MW'),('effect','Difference MW')])
        r.downloads('corridor_cases','corridor_case_trace','corridor_case_plants','corridor_coverage','corridor_surface')
