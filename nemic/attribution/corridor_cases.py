"""Select on a declared population. A worked example is not an estimate of prevalence."""
from functools import lru_cache
import numpy as np
import pandas as pd

from nemic.attribution.corridor_io import DATA, OUTAGE, VAL, WORK
from nemic.attribution.corridor_market import FIVE, unique
from nemic.attribution.corridor_states import phys_month

HOUR=pd.Timedelta(hours=1)
SIBLING={'QNI':'Directlink','Directlink':'QNI','Heywood':'Murraylink','Murraylink':'Heywood'}
AER='https://www.aer.gov.au/publications/reports/performance/prices-above-5000mwh-april-june-2025'
AEMO='https://www.aemo.com.au/-/media/files/electricity/nem/security_and_reliability/congestion-information/2024/interconnector-capabilities.pdf'
PEC='https://electranet.com.au/news/first-stage-of-critical-electricity-interconnector-turned-on/'
INCIDENT='https://www.aemo.com.au/-/media/files/electricity/nem/market_notices_and_events/power_system_incident_reports/2025/trip-of-multiple-transmission-lines-connected-to-mullumbimby-substation.pdf'
ROUTES={
    'QNI':('QNI; Liddell; Armidale; Sep 2024 to Jun 2025','June 2025 price-event chronology; Table 1 separates April/May network events from June high demand. A high NSW price alone is not a QNI constraint.',AER),
    'Directlink':('Directlink; Terranora; Mullumbimby; Sep 2024 to Jun 2025','March 2025 Mullumbimby incident report identified. No independent stream for converter target and metering-boundary load; the incident does not establish a converter action.',INCIDENT),
    'VNI':('VNI; Murray; Snowy; Sep 2024 to Jun 2025','The AER records an unsuccessful Mt Piper return on 28 May (section 3.2). Could absence of an anticipated restart matter more than a fresh availability loss?',AER),
    'Heywood':('Heywood; South East; Robertstown; Sep 2024 to Jun 2025','Stage 1 operating by 11 April 2025. Publication establishes no interval-specific hold-point release or independent earlier PEC meter.',PEC),
    'Murraylink':('Murraylink; Red Cliffs; Monash; Sep 2024 to Jun 2025','Regional transfers precede separate PEC representation; a planning capability is not runback operation. Check other metered links and dated equations.',PEC),
    'Basslink':('Basslink; George Town; Loy Yang; Sep 2024 to Jun 2025','Regulator documents June high prices in Tasmania but does not establish cable binding. Check reserve availability, direction and exact dual separately.',AER)}


def driver(asset,d):
    if d=='QLDNSW':return 'gas_basis',-1,'evening'
    if d in ('NSWQLD','NSWVIC','VICTAS'):return 's_solar_available',1,'midday'
    if d in ('TASVIC','VICNSW') or (asset=='Heywood' and d=='VICSA'):return 'd_residual_ramp',1,None
    if d=='SAVIC':return 's_wind_available',1,None
    return 's_inland_solar_available',1,'midday'


def context(h,asset,d):
    key,sign,block=driver(asset,d);v=h.get(key,pd.Series(np.nan,index=h.index))
    ref=h[h.split.eq('discovery')].assign(value=v)
    q=ref.groupby(['season','block']).value.quantile([.2,.8]).unstack()
    groups=pd.MultiIndex.from_frame(h[['season','block']]);lo,hi=(pd.Series(q[p].reindex(groups).to_numpy(),index=h.index) for p in (.2,.8))
    exposed=(v.lt(0) if key=='gas_basis' else v.ge(hi)&hi.gt(lo)); exposed=exposed & (True if not block else h.block.eq(block))
    return key,sign*v,exposed.where(v.notna())


def unexplained(h,asset,d):
    """No observed registered trigger among measured antecedents; never claim no cause."""
    _,_,primary=context(h,asset,d)
    out=primary.eq(False) & h.coverage_day & h.pre_topology.eq('no linked actual-outage record')
    required=['d_residual_ramp','s_wind_available','s_solar_available','d_coal_loss','pre_d_other_imports']
    groups=[h.season,h.block]
    for col in required:
        v=h[col]; hi=v.groupby(groups).transform('quantile',.8);lo=v.groupby(groups).transform('quantile',.2)
        out &= v.notna() & ~(hi.gt(lo) & v.ge(hi))
    return out


def analogue(s,h,stamp):
    if pd.isna(stamp):return pd.NaT
    t=(stamp-FIVE).floor('h'); r=h.loc[t]; delta=stamp-t
    g=h[h.index.normalize().to_series(index=h.index).ne(t.normalize()) & (h.index-t).to_series(index=h.index).abs().le('35d') & h.hour.eq(t.hour) & h.weekend.eq(r.weekend) & h.season.eq(r.season) & h.split.eq(r.split) & h.pre_topology.eq(r.pre_topology) & h.binding_min.eq(0) & h.coverage_day]
    cols=['pre_'+side+'_'+k for side in ('s','d') for k in ('demand','vre_available','thermal_available','other_imports')]+['pre_headroom']; ref=h[h.split.eq('discovery')][cols]; scale=ref.quantile(.75)-ref.quantile(.25); cols=scale.index[scale.gt(0) & r[cols].notna()];g=g.dropna(subset=cols); dist=g[cols].sub(r[cols]).div(scale[cols]).pow(2).sum(axis=1);return dist.idxmin()+delta if len(dist) and len(cols) else pd.NaT


def choose(s,h,extra=()):
    a,d=s.asset.iat[0],s.direction.iat[0]; key,v,trig=context(h,a,d); dh=h[h.split.eq('discovery')]; dh=dh.assign(signal=v,trigger=trig)
    ds=s[s.split.eq('discovery')]; k=(ds.index-FIVE).floor('h');quiet=unexplained(dh,a,d).reindex(k).set_axis(ds.index);cand=ds[ds.onset & quiet.eq(True)]; claimed=set(); rec=[]
    def add(label,pop,score,reason,discovery=False,paired=False):
        z=score.reindex(pop.index).dropna();z=z[~(z.index-FIVE).normalize().isin(claimed)] if discovery else z
        stamp=z.idxmax() if len(z) else pd.NaT
        if discovery and pd.notna(stamp): claimed.add((stamp-FIVE).normalize())
        rec.append(dict(asset=a,direction=d,case=label,time=stamp,eligible_intervals=len(z),reason=reason if len(z) else 'No eligible observations: '+reason,analogue_time=analogue(s,h,stamp) if paired else pd.NaT))
    add('discovery: unexplained by nominated pressure',cand,cand.consumed_mw,'Largest onset consumption without the primary, a linked prior outage, or high receiving ramp, source wind/solar, receiving coal availability loss or other imports. Each screened antecedent must be measured; unscreened causes remain possible.',True)
    strong=dh[dh.trigger.eq(True)&dh.binding_min.eq(0)&dh.incidence.notna()]; strong=strong.set_axis(strong.index+FIVE);add('discovery: unfulfilled pressure',strong,strong.signal,'Strongest nominated exposure with twelve observed nonbinding ends in the following hour.',True)
    low=ds[ds.flow.le(ds.flow.quantile(.25))];add('discovery: discordant spread',low,low.spread.abs(),'Largest absolute spread in lowest signed-flow quartile.',True)
    on=s[s.onset].dropna(subset=['consumed_mw']);
    if len(on):add('median onset',on,-(on.consumed_mw-on.consumed_mw.median()).abs(),'Confirmed onset closest to median consumption.',paired=True)
    else:
        near=s[s.near.eq(True)&s.setter.notna()];add('unconfirmed near setter',near,-near.headroom.abs(),'No confirmed onset; nearest named reported boundary only.',paired=True)
    low=s[s.flow.le(s.flow.quantile(.25))];add('discordant spread',low,low.spread.abs(),'Lowest signed-flow quartile; maximum absolute spread.')
    for label,stamp in extra:
        if pd.notna(stamp):rec.append(dict(asset=a,direction=d,case=label,time=stamp,eligible_intervals=np.nan,reason='Selected independently from the complete cash-episode or matched exposure population.',analogue_time=pd.NaT))
    return pd.DataFrame(rec)


def nrm_asof(z):
    names={'SETTLEMENTDATE':'time','NRM_DATETIME':'nrm_calculated','DIRECTIONAL_INTERCONNECTORID':'direction','NRM_ACTIVATED_FLAG':'nrm_activated','NRMCONSTRAINT_BLOCKED_FLAG':'nrm_blocked','NEGRESIDUE_CURRENT_TI':'negative_residue_ti'}
    z=z[list(names)].rename(columns=names)
    for col in ('time','nrm_calculated'):z[col]=pd.to_datetime(z[col])
    z['direction']=z.direction.str.replace('1','',regex=False).str.replace('_','',regex=False)
    for col in ('nrm_activated','nrm_blocked','negative_residue_ti'):z[col]=pd.to_numeric(z[col],errors='coerce')
    z=unique(z,['time','direction','nrm_calculated'])
    z=z[z.nrm_calculated.le(z.time)].sort_values('nrm_calculated')
    keys=['time','direction'];z['nrm_vintages_before_end']=z.groupby(keys).nrm_calculated.transform('size')
    return z.drop_duplicates(keys,keep='last')


@lru_cache(maxsize=24)
def nrm(month):
    cols=['SETTLEMENTDATE','NRM_DATETIME','DIRECTIONAL_INTERCONNECTORID','NRM_ACTIVATED_FLAG','NRMCONSTRAINT_BLOCKED_FLAG','NEGRESIDUE_CURRENT_TI']
    files=list((VAL/'tables/NEGATIVE_RESIDUE').glob(f'*{month.strftime("%Y%m")}010000*.parquet'))
    z=pd.concat([pd.read_parquet(p,columns=cols) for p in files]) if files else pd.DataFrame(columns=cols)
    return nrm_asof(z)


def trace(s,h,cases,link,sign):
    records=[]; origin,dest=(link['from_region'][:-1],link['to_region'][:-1]) if sign==1 else (link['to_region'][:-1],link['from_region'][:-1]); asset=link['name'];direction=s.direction.iat[0]
    cols=['flow','metered','limit','headroom','origin_price','destination_price','spread','binding','positive_cash','negative_cash','signed_asset_cash','setter','version_key','setter_lhs','setter_rhs','setter_marginalvalue','flow_growth_mw','limit_contraction_mw','cause_class','intervention_period','admin_period','reason']
    windows=[]
    for c in cases.itertuples():
        for sample,stamp in [('event',c.time),('analogue',c.analogue_time)]:
            if pd.isna(stamp):continue
            g=s.loc[stamp-2*HOUR:stamp+2*HOUR,cols].copy();g['minutes']=(g.index-stamp)/pd.Timedelta(minutes=1);g['case']=c.case;g['sample']=sample;windows.append(g.reset_index())
    if not windows:return pd.DataFrame(columns=['asset','direction','case','sample','minutes','time',*cols])
    allrows=pd.concat(windows,ignore_index=True);allrows['month']=(allrows.time-FIVE).dt.to_period('M');allrows['hour_start']=(allrows.time-FIVE).dt.floor('h')
    for month,g in allrows.groupby('month'):
        src=WORK/str(month); times=pd.DatetimeIndex(g.time.unique());filters=[('time','in',list(times.to_pydatetime()))]; flags=pd.read_parquet(src/'binding_equations.parquet',filters=[*filters,('asset','==',asset),('direction','==',direction)]);flags=flags[flags.MARGINALVALUE.abs().gt(1e-9)&~flags.violation&~flags.discretionary];flags['label']=flags.CONSTRAINTID+' v'+flags.VERSIONNO.astype(str);g=g.copy();g['equations']=g.time.map(flags.groupby('time').label.agg('; '.join));g['equation_meaning']=g.time.map(flags.groupby('time').DESCRIPTION.agg(lambda a:'; '.join(a.dropna().astype(str).unique())));
        nx=nrm(month);g=g.merge(nx[nx.direction.eq(direction)].drop(columns='direction'),on='time',how='left',validate='many_to_one'); ph=phys_month(month);sibling=SIBLING.get(asset);g['other_route_flow']=g.time.map(sign*ph[sibling]) if sibling else np.nan
        for name in ph.columns:g[name+'_native_mw']=g.time.map(ph[name])
        area=pd.read_parquet(src/'endpoints.parquet',filters=filters); hrs=g.hour_start.unique(); hh=h.reindex(hrs+pd.Timedelta(hours=1));hh.index=hrs
        prices=pd.read_parquet(DATA/f'price_setter/{month}.parquet',filters=[('interval_end','in',list(times.to_pydatetime()))]); prices=prices[prices.increase.ne(0)]
        for side,r in [('s',origin),('d',dest)]:
            xx=area[area.region.eq(r)].set_index('time');
            for col in ['demand','residual','wind_available','solar_available','wind','solar','bdu_charge','bdu_discharge','raise6_local_req','lower6_local_req']:g[side+'_'+col]=g.time.map(xx[col])
            for col in ['output_gas','participating_gas','output_coal','output_hydro','output_battery','available_coal','available_gas']:
                name=side+'_'+col;g[name]=g.hour_start.map(hh[name]) if name in hh else np.nan
            ss=prices[prices.region.eq(r)];g[side+'_price_setters']=g.time.map(ss.groupby('interval_end').DUID.agg(lambda s:';'.join(sorted(set(s.dropna().astype(str))))))
        for col in ['gas_basis','prior_storage_gwh','iona_inventory_tj','iona_supply_tj','lng_demand_tj','rbp_pre_mdq_tj_day','msp_pre_mdq_tj_day','pre_topology']:g[col]=g.hour_start.map(h[col]) if col in h else np.nan
        g['asset']=asset;g['direction']=direction;records.append(g)
    return pd.concat(records,ignore_index=True).drop(columns='month')


def freeze_rows(cases,trace_frame,h,asset,direction):
    terms,text,url=ROUTES[asset]; out=[dict(candidate='Document chronology',source=url,test=text,coverage=terms,outcome='Case lead only; no rate estimated from incident or spike reports.')]
    if asset=='VNI':out.append(dict(candidate='Delayed restart rather than new coal loss',source=AER+' (August 2025 report, section 3.2, Table 2)',test='Compare actual returns after an independently dated expected restart against achieved returns at like NSW demand. Expected sign: later restart raises potential import pressure. Falsifier: replacement generation fully absorbs it.',coverage='28 May 2025 Mt Piper 1. Availability and dispatch show actual status, not promised restart time for other units.',outcome='Documented case; no representative historical planned-return vintage to replicate this comparison.'))
    for c in cases[cases.case.str.startswith('discovery:')].itertuples():
        at=trace_frame[(trace_frame['case']==c.case)&trace_frame.minutes.eq(0)] if len(trace_frame) else pd.DataFrame();eq=at.equations.dropna().iloc[0] if len(at) and at.equations.notna().any() else 'no confirmed published equation at selected time'
        out.append(dict(candidate=c.case,source='Complete dispatch archive; signed flow, regional and settlement records',test=c.reason,coverage=f'{c.eligible_intervals:g} candidate ends; selected {c.time}',outcome=eq+'; descriptive selection, not an independent effect test.'))
    return pd.DataFrame(out).assign(asset=asset,direction=direction)
