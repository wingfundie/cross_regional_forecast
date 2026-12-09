"""Run discovery first, then one frozen held-out comparison. Never bind acquisition to rendering."""
from __future__ import annotations
from collections import defaultdict
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd

from nemic.attribution import corridor_accounting as money
from nemic.attribution.common import DIRECTIONS, EVIDENCE, MONTHS, manifest_sha
from nemic.attribution.corridor_io import DATA, LINKS, NETWORK, OUTAGE, PROTOCOL, ROOT, WORK, digest, fingerprint, rel, save_json, save_table, split
from nemic.attribution.corridor_cases import choose, context, freeze_rows, trace, unexplained
from nemic.attribution.corridor_diagnostics import FORECAST, case_pairs, enrich, offer_cases, plant_cases, screens, seasonal_surface, source_records
from nemic.attribution.corridor_exposures import economic_hours, regional_month
from nemic.attribution.corridor_states import distributions, duid_balance, episodes, phys_month, read_direction, timing

CODE=Path(__file__).parent
BASE_CODE=[CODE/(n+'.py') for n in ('corridor_comparison','corridor_cases','corridor_diagnostics','corridor_states','corridor_exposures')]
SOURCE_REVIEW=PROTOCOL.with_name('CORRIDOR_SOURCE_REVIEW.md')
DISC=NETWORK[[split(m)=='discovery' for m in NETWORK]]


def dep_paths():
    yield from BASE_CODE
    yield from (CODE/n for n in ('corridor_inference.py','corridor_accounting.py','corridor_supplements.py'))
    yield from money.dependencies()
    yield from (WORK/'supplements').glob('*')
    yield from (PROTOCOL,SOURCE_REVIEW,OUTAGE/'offer_revisions.parquet',WORK/'sources.json')
    yield from FORECAST.glob('*.json')
    yield from (WORK/str(m)/'checkpoint.json' for m in MONTHS)


def persist(ev):
    outputs={}
    for k,frame in ev.items():
        path=EVIDENCE/f"corridor_{k.removeprefix('corridor_')}.csv"
        save_table(path,frame)
        outputs[rel(path)]=manifest_sha(path)
    return outputs


def combine(parts):
    return {k:pd.concat(xs,ignore_index=True) for k,xs in parts.items() if xs and any(len(x.columns) for x in xs)}


def monthly_hours(m,link,sign,g):
    name=link['name'];d=link['sra_fwd' if sign==1 else 'sra_rev'];origin,dest=link['from_region'][:-1],link['to_region'][:-1]
    if sign==-1:origin,dest=dest,origin
    pool=g[['positive_cash','negative_cash']].reset_index();return enrich(economic_hours(m,link,d,g.reset_index(),pool,origin,dest,regional_month(m),phys_month(m)),m,origin,dest)


def cached_hours(s,link,sign,months,key):
    out=[]
    for m in months:
        sig=hashlib.sha256((key+digest(WORK/str(m)/'checkpoint.json')).encode()).hexdigest()[:16];p=WORK/'hours'/f'{m}_{link["slug"]}_{sign}_{sig}.parquet'
        if p.exists():h=pd.read_parquet(p)
        else:
            h=monthly_hours(m,link,sign,s[s.month.eq(m)]);save_table(p,h)
        out.append(h)
    return pd.concat(out,ignore_index=True)


def counted(s):
    g=s.groupby(['asset','direction','month']);out=g.agg(eligible_intervals=('binding','size'),known_intervals=('binding','count'),binding_intervals=('binding','sum'),eligible_days=('date','nunique'),source_run_intervals=('source_rows','count'),version_missing=('version_missing','sum'),exact_setter=('setter_exact','sum')).reset_index();out['month']=out.month.astype(str)
    use=s[s.binding.notna()].groupby('month').date.nunique();out['usable_days']=out.month.map({str(k):v for k,v in use.items()}).fillna(0).astype(int);out['unknown_intervals']=out.eligible_intervals-out.known_intervals;return out


def families(s,h,months,link,d):
    quiet=unexplained(h,link['name'],d)
    ids=s.index[s.onset & quiet.reindex((s.index-pd.Timedelta('5min')).floor('h')).set_axis(s.index).eq(True)]
    rows=[]
    for m in months:
        ts=ids[(ids-pd.Timedelta('5min')).to_period('M')==m];
        if not len(ts):continue
        z=pd.read_parquet(WORK/str(m)/'binding_equations.parquet',columns=['time','LIMITTYPE','DESCRIPTION','CONSTRAINTID','MARGINALVALUE','discretionary','violation'],filters=[('asset','==',link['name']),('direction','==',d),('time','in',list(ts.to_pydatetime()))]); z=z[z.MARGINALVALUE.abs().gt(1e-9)&~z.discretionary&~z.violation];z['day']=(z.time-pd.Timedelta('5min')).dt.normalize();rows.append(z)
    if not rows or not any(len(r) for r in rows):return pd.DataFrame([dict(asset=link['name'],direction=d,family=None,days=0,onsets=0,rank=0,meaning='No verified family at an uncovered discovery onset.')])
    x=pd.concat(rows,ignore_index=True);x['family']=x.LIMITTYPE.fillna('unclassified');out=x.groupby('family').agg(days=('day','nunique'),onsets=('time','nunique'),first=('time','min'),equations=('CONSTRAINTID','nunique')).sort_values(['days','first'],ascending=[False,True]).reset_index();out['rank']=np.arange(len(out))+1;out['meaning']=out.family.map(x.sort_values('time').groupby('family').DESCRIPTION.first());return out.assign(asset=link['name'],direction=d)


def duration_pressure(s,ep,h):
    a,d=s.asset.iat[0],s.direction.iat[0]
    _,_,exposed=context(h,a,d)
    pieces=[]
    for age in (0,30,60,120):
        z=ep[ep.confirmed_onset & ep.minutes.gt(age)].copy()
        t=pd.DatetimeIndex(z.start+pd.Timedelta(minutes=age))
        pressure=exposed.reindex((t-pd.Timedelta('5min')).floor('h')).to_numpy()
        z['preceding_primary']=pd.Series(pressure,index=z.index).map({True:'exposed',False:'not exposed'}).fillna('unobserved')
        z['released']=z.minutes.le(age+30) & z.release_observed
        z['censored']=z.minutes.le(age+30) & ~z.release_observed
        z['flow_mw']=s.flow.reindex(t).to_numpy();z['limit_mw']=s.limit.reindex(t).to_numpy()
        z['at_risk_cash_aud']=s.positive_cash.reindex(t).to_numpy()
        out=z.groupby(['split','preceding_primary']).agg(still_at_risk=('start','size'),days=('date','nunique'),released_next30=('released','sum'),censored_next30=('censored','sum'),mean_flow_mw=('flow_mw','mean'),mean_limit_mw=('limit_mw','mean'),mean_interval_pool_aud=('at_risk_cash_aud','mean')).reset_index()
        out['release_fraction']=out.released_next30/(out.still_at_risk-out.censored_next30).replace(0,np.nan)
        pieces.append(out.assign(asset=a,direction=d,elapsed_min=age))
    return pd.concat(pieces,ignore_index=True)


def discovery(hour_key):
    f=WORK/'discovery.json'
    inputs=[*BASE_CODE,CODE/'corridor_inference.py',PROTOCOL,SOURCE_REVIEW,*(WORK/str(m)/'checkpoint.json' for m in DISC),*(WORK/'supplements').glob('*')]
    key,hashes=fingerprint(inputs)
    if f.exists():
        old=json.loads(f.read_text());
        if old['dependency_key']==key and all(digest(ROOT/p)==h for p,h in old['outputs'].items()):return old
    parts=defaultdict(list)
    for link in LINKS:
        for sign in (1,-1):
            d=link['sra_fwd' if sign==1 else 'sra_rev'];s=read_direction(link,sign,DISC);hours=cached_hours(s,link,sign,DISC,hour_key).set_index('time',drop=False);c=choose(s,hours);c=c[c.case.str.startswith('discovery:')];tr=trace(s,hours,c,link,sign);ff=families(s,hours,DISC,link,d);reg=freeze_rows(c,tr,hours,link['name'],d)
            top=ff.iloc[0];extra=dict(asset=link['name'],direction=d,candidate='Unexplained family: '+str(top.family),source='Observed discharge-equation duals on discovery onset days',test='Rank all families by distinct onset days outside the primary exposure; verify with an independent antecedent, not the same dual.',coverage=f'{top.days} distinct days; {top.onsets} onsets',outcome='Family observed, not a newly demonstrated initiating exposure. '+str(top.meaning));parts['discovery_register'].append(pd.concat([reg,pd.DataFrame([extra])],ignore_index=True));parts['discovery_families'].append(ff);parts['discovery_days'].append(c);parts['discovery_trace'].append(tr)
            print(f'discovery: {link["name"]} {d}',flush=True)
    tables=combine(parts)
    if f.exists():
        # A downstream repair may change a shared module. Recompute discovery only
        # and refuse to replace any previously frozen selection or observation.
        fresh={rel(EVIDENCE/f'corridor_{k}.csv'):hashlib.sha256(v.to_csv(index=False,lineterminator='\n').encode()).hexdigest() for k,v in tables.items()}
        if fresh!=old['outputs']:raise ValueError('Discovery changed after freeze; do not evaluate this as the original experiment.')
        previous_hash=digest(f)
        save_json(WORK/'freezes'/(previous_hash+'.json'),old)
    else:
        previous_hash=None
    outputs=persist(tables)
    record=dict(dependency_key=key,inputs=hashes,outputs=outputs,months=list(map(str,DISC)),promoted_extra_tests=[],rule='Case leads lacking an independent replicated exposure remain case-only. No additional primary nominated after discovery.')
    if previous_hash:record['prior_freeze_with_identical_evidence']=previous_hash
    save_json(f,record)
    return record


def compare():
    from nemic.attribution.corridor_inference import infer
    key,inputs=fingerprint(dep_paths());manifest=WORK/'comparison.json';hour_key,_=fingerprint([CODE/'corridor_states.py',CODE/'corridor_exposures.py',CODE/'corridor_diagnostics.py',*(WORK/'supplements').glob('*')]);
    if manifest.is_file():
        old=json.loads(manifest.read_text());
        if old['dependency_key']==key and all((ROOT/p).exists() and manifest_sha(ROOT/p)==v for p,v in old['outputs'].items()):print('compare: verified evidence cache',flush=True);return
    frozen=discovery(hour_key);print('Frozen discovery before replication: '+digest(WORK/'discovery.json'),flush=True)
    ev=money.accounting();aud=ev['pool_reconciliation'];failed=aud[~aud.reconciled_complete];
    if len(failed) or len(aud)!=152:
        save_table(WORK/'cash_gate.csv',aud);raise ValueError(f'Cash release gate failed: {len(failed)} failed, {len(aud)}/152 quarterly cells. See local cash_gate.csv.')
    parts=defaultdict(list);all_hours=[]
    for link in LINKS:
        for sign in (1,-1):
            a=link['name'];d=link['sra_fwd' if sign==1 else 'sra_rev']
            s=read_direction(link,sign,NETWORK);hours=cached_hours(s,link,sign,NETWORK,hour_key)
            hr=hours.set_index('time',drop=False);pair=case_pairs(hours,s)
            cash=ev['highest_cash_episodes'];hit=cash[cash.scope.eq('direction')&cash.name.eq(d)]
            extra=[('highest complete direction cash episode',x) for x in hit.start.dropna()]
            border_cash=cash[cash.scope.eq('border') & cash.name.eq(DIRECTIONS[d][0])]
            extra.extend(('highest complete border cash episode',x) for x in border_cash.start.dropna())
            if len(pair):
                for r in pair.itertuples():
                    extra.extend([(r.case,r.time),('contrary '+r.case,r.contrast_time),('documented alternative: '+r.case,r.nearest_time),('documented ordinary analogue: '+r.case,r.nearest_contrast_time)])
            c=choose(s,hr,extra); c=c[~c.case.str.startswith('discovery:')];tr=trace(s,hr,c,link,sign);ep=episodes(s);parts['coverage'].append(counted(s));parts['physical_states'].append(distributions(s));parts['spell_timing'].append(timing(s,ep));q=ep[ep.confirmed_onset];parts['flow_causes'].append(q.groupby(['asset','direction','split','cause_class']).agg(onsets=('start','size'),days=('date','nunique'),median_flow_growth_mw=('flow_growth_mw','median'),median_limit_contraction_mw=('limit_contraction_mw','median')).reset_index());parts['cases'].append(c);parts['case_trace'].append(tr);parts['case_pairs'].append(pair);parts['offer_cases'].append(offer_cases(c,tr));parts['surface'].append(seasonal_surface(hours));sup,ss=screens(hours);parts['suppression'].append(sup);parts['process_screens'].append(ss);alloc=[]
            parts['persistence_pressure'].append(duration_pressure(s,ep,hr))
            parts['case_plants'].append(plant_cases(tr))
            for m,g in s.groupby('month'):
                z=duid_balance(g,link,sign,m);idx=g[g.onset].index;parts['equation_allocation_coverage'].append(pd.DataFrame([dict(asset=a,direction=d,month=str(m),confirmed_onsets=len(idx),exact_version_unchanged=g.loc[idx,'same_equation'].sum(),both_ends_reconstruct=g.loc[idx,'allocation_quality'].sum(),terms_with_independent_mw=z.measured_terms.gt(0).sum())]));alloc.append(z)
            alloc=pd.concat(alloc,ignore_index=True);targets=c.time.dropna();parts['case_unit_terms'].append(alloc[alloc.time.isin(targets)]); valid=alloc[alloc.measured_terms.gt(0)];parts['unit_term_summary'].append(valid.groupby(['asset','direction']).agg(observations=('time','size'),local_duid_change_mw=('local_duid_change_mw','median'),rhs_change_mw=('rhs_change_mw','median'),unresolved_mw=('unresolved_mw','median')).reset_index());all_hours.append(hours);print(f'comparison: {a} {d}',flush=True)
    ev.update(combine(parts));ev.update(infer(pd.concat(all_hours,ignore_index=True)));ev['supplement_sources']=source_records();cov=ev['coverage'];missing=cov.groupby('asset').binding_intervals.sum().reindex([l['name'] for l in LINKS]).fillna(0).eq(0)
    if missing.any():raise ValueError('No incumbent research release: unobserved binding on '+', '.join(missing.index[missing]))
    prof=dict(inputs)
    for m in MONTHS:
        record=json.loads((WORK/str(m)/'checkpoint.json').read_text());prof.update(record['inputs']);prof.update(record['outputs'])
    ev['provenance']=pd.DataFrame([dict(path=p,sha256=h,stage='corridors',status='absent' if h is None else 'identified') for p,h in sorted(prof.items())])
    outputs={**frozen['outputs'],**persist(ev)}
    source=EVIDENCE/'corridor_sources.csv'
    outputs[rel(source)]=manifest_sha(source)
    outputs.update(persist({'evidence_hashes':pd.DataFrame(sorted(outputs.items()),columns=['path','sha256'])}))
    save_json(manifest,dict(dependency_key=key,inputs=inputs,outputs=outputs,months=list(map(str,MONTHS)),discovery_sha256=digest(WORK/'discovery.json')))
    print(f'compare: {len(outputs)} hashed evidence files; {len(aud)} reconciled cells',flush=True)
