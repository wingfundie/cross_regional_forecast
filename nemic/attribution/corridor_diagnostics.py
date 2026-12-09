"""Conditional process screens and their missing measurements; no additional primary endpoints."""
from functools import lru_cache
import json
import numpy as np
import pandas as pd
from nemic.attribution.corridor_io import DATA, EVIDENCE, OUTAGE, ROOT, WORK, digest, rel
from nemic.attribution.corridor_market import FIVE
from nemic.attribution.corridor_cases import AER, PEC, driver, context

FORECAST=ROOT/'data/forecast_experiments/qni_vni_fundamentals_v3/sources/pdpasa'
MISSING={'forecast revisions':'Two regional runs for one delivery interval with independent actual pre-delivery receipt times are required. The retained PDPASA report-generation clock is a publication proxy, not a receipt.',
         'start readiness and offer depth':'Selected daily and period bids document particular participants and hours only. No representative pre-event all-unit deliverable offered stack.',
         'industrial flexible load':'Regional demand does not identify an industrial process or its independent schedule.',
         'battery duration':'Prior net dispatched MWh and reported aggregate BDU storage are distinct; neither is complete unit-specific usable state of charge.',
         'site thermal ratings':'Regional temperature alone is not a dated line rating or evidence that the rating changed.'}


def source_records():
    rows=[];folder=WORK/'supplements'
    for p in sorted(folder.glob('*.json')):
        m=json.loads(p.read_text());name=m['product'];src=folder/m['local_file'] if m.get('local_file') else None
        if m.get('sha256') and (not src or not src.is_file() or digest(src)!=m['sha256']):
            raise ValueError('External supplement identity changed: '+name)
        rules={
            'hydro_storage':('weekly','GWh','Last system observation strictly before delivery date; maximum age eight days.'),
            'gas_actual':('gas day','TJ','Prior Iona inventory; contemporaneous LNG demand and Iona withdrawals diagnostic only.'),
            'gas_nominations':('gas day','TJ','Filter LNGEXPORT and revision before gas day. Missing coverage is unknown.'),
            'gas_linepack':('gas day','adequacy flag','Submitted RBP/MSP flag dated before gas day; not realised supply.'),
            'gas_capacity':('gas day','TJ/day','Last pre-gas-day record for each named receipt/delivery MDQ stream only.'),
            'aer_q2_events':('selected event','A$/MWh and MW','April to June 2025 report, August 2025 edition. Tables 1–3 are case chronology, not a population of binding events.')}
        resolution,units,rule=rules[name]
        rows.append(dict(publisher=m['publisher'],product=name,source_url=m['url'],received_utc=m['received_utc'],bytes=m.get('bytes'),raw_sha256=m.get('sha256'),local_input=rel(src) if src and src.is_file() else None,status=m['status'],resolution=resolution,units=units,transformation=rule))
        from nemic.attribution.corridor_exposures import slow
        observed=slow()
        series={'hydro_storage':'prior_storage_gwh','gas_actual':'iona_supply_tj','gas_nominations':'pre_gasday_lng_nomination_tj','gas_linepack':'rbp_pre_linepack_warning','gas_capacity':'rbp_pre_mdq_tj_day'}.get(name)
        usable=observed.get(series,pd.Series(dtype=float)).dropna()
        rows[-1].update(usable_dated_observations=len(usable),first_usable_date=usable.index.min() if len(usable) else None,last_usable_date=usable.index.max() if len(usable) else None,coverage_series=series or 'AER selected events, April–June 2025')
    for p in sorted(FORECAST.glob('*.json')):
        v=json.loads(p.read_text()); rows.append(dict(publisher='AEMO',product='PDPASA metadata audit',source_url=v['url'],received_utc=v['retrieved_at'],raw_sha256=v['raw_sha256'],local_input=rel(p),resolution='run/delivery',units='MW',status='metadata only',transformation=v.get('interpretation','Original archive metadata; no historical receipt inferred.')))
    return pd.DataFrame(rows)


@lru_cache(maxsize=2)
def native_context(month):
    return pd.read_parquet(WORK/str(month)/'endpoints.parquet').set_index(['region','time']).sort_index()


def enrich(h,m,origin,destination):
    x=native_context(m);t=pd.DatetimeIndex(h.time); data={}
    for side,r in [('s',origin),('d',destination)]:
        z=x.loc[r];
        for n in (30,60,180):
            for fuel in ('wind','solar'):
                a=z[fuel+'_available']; data[f'{side}_{fuel}_change_{n}']=a.reindex(t).to_numpy()-a.reindex(t-pd.Timedelta(minutes=n)).to_numpy()
    return pd.concat([h,pd.DataFrame(data,index=h.index)],axis=1)


def seasonal_surface(h):
    a,d=h.asset.iat[0],h.direction.iat[0];k,_,_=driver(a,d);v=h.get(k,pd.Series(np.nan,index=h.index)); disc=h.split.eq('discovery'); z=h.copy();z['pressure']=k
    for col,data in [('pressure_bin',v),('headroom_bin',h.pre_headroom)]:
        q=data[disc].quantile([.2,.8]);z[col]=np.where(data.isna(),'unobserved',np.where(data.le(q.iloc[0]),'low',np.where(data.ge(q.iloc[1]),'high','middle')))
    z['valid_risk']=z.eligible_starts.where(z.incidence.notna());z['valid_onsets']=z.onsets.where(z.incidence.notna());g=z.groupby(['asset','direction','pressure','pressure_bin','headroom_bin','split']); out=g.agg(hours=('time','size'),usable_hours=('incidence','count'),eligible_days=('day','nunique'),eligible_starts=('valid_risk','sum'),onsets=('valid_onsets','sum'),binding_min=('binding_min','mean'),mean_flow=('flow','mean'),positive_cash=('positive_cash','mean')).reset_index();out['incidence']=out.onsets/out.eligible_starts.where(out.eligible_starts.gt(0));return out


def screens(h):
    a,d=h.asset.iat[0],h.direction.iat[0]; rows=[]; stat=[];disc=h.split.eq('discovery');names=['rbp_pre_mdq_tj_day','msp_pre_mdq_tj_day','rbp_pre_linepack_warning','msp_pre_linepack_warning','prior_storage_gwh','pre_gasday_lng_nomination_tj','iona_inventory_tj','pre_d_other_imports','s_battery_prior4_mwh','d_battery_prior4_mwh','s_raise6_local_req','d_raise6_local_req','s_lower6_local_req','d_lower6_local_req','s_coal_loss','d_coal_loss']
    names+= [f'{side}_{fuel}_change_{n}' for side in ('s','d') for fuel in ('solar','wind') for n in (30,60,180)]
    for name in names:
        v=h.get(name,pd.Series(np.nan,index=h.index));lo,hi=v[disc].quantile([.2,.8]);i=h.incidence.notna() & h.coverage_day
        for label,g in h.groupby('split'):
            x=g.index; l=x[i.loc[x] & v.loc[x].le(lo) & (lo<hi)]; u=x[i.loc[x]&v.loc[x].ge(hi)&(lo<hi)];stat.append(dict(asset=a,direction=d,mechanism=name,split=label,p20=lo,p80=hi,known_exposure_hours=v.loc[x].count(),eligible_hours=len(x),low_hours=len(l),high_hours=len(u),low_days=h.loc[l,'day'].nunique(),high_days=h.loc[u,'day'].nunique(),low_incidence=h.loc[l,'incidence'].mean(),high_incidence=h.loc[u,'incidence'].mean(),low_flow_mw=h.loc[l,'flow'].mean(),high_flow_mw=h.loc[u,'flow'].mean(),low_binding_min=h.loc[l,'binding_min'].mean(),high_binding_min=h.loc[u,'binding_min'].mean(),high_origin_price=h.loc[u,'origin_price'].mean(),high_destination_price=h.loc[u,'destination_price'].mean()))
        rows.append(dict(asset=a,direction=d,mechanism=name,disposition='descriptive screen' if lo<hi else 'not estimable',reason='Fixed discovery quintiles; complete eligible hours only; unadjusted, not a replicated mechanism.' if lo<hi else 'Discovery quintiles tied or exposure missing. No contrast.',known_hours=v.count(),eligible_hours=len(v)))
    for k,v in MISSING.items():rows.append(dict(asset=a,direction=d,mechanism=k,disposition='case only or not estimable',reason=v,known_hours=np.nan,eligible_hours=len(h)))
    special={'Directlink':('converter versus meter','No independent converter target/local border-load time series in the matched register.'),'Murraylink':('runback operation','Effective equation can describe a scheme. No independent interval flag establishes it actually operated.'),'Heywood':('UFLS headroom','Rooftop output observed; no independent load-armed-for-shedding and protection-setting telemetry.'),'Basslink':('scheduled reversal','A zero crossing is observed; it does not identify a cable command or reserve shortfall.')}
    if a in special:
        k,v=special[a];rows.append(dict(asset=a,direction=d,mechanism=k,disposition='not estimable',reason=v,known_hours=np.nan,eligible_hours=len(h)))
    return pd.DataFrame(rows),pd.DataFrame(stat)


def case_pairs(h,s):
    a,d=h.asset.iat[0],h.direction.iat[0];rows=[];h=h.set_index('time');cheap=h.gas_basis.lt(0) & h.block.eq('evening') & h.coverage_day & h.s_change_output_gas.notna() if 's_change_output_gas' in h else pd.Series(False,index=h.index)
    if a in ('QNI','Directlink') and d=='QLDNSW':
        on=h[cheap & h.onsets.gt(0) & h.s_change_output_gas.gt(0) & h.flow_growth_mw.gt(0)];ct=h[cheap&h.s_change_output_gas.le(0)&h.binding_min.eq(0)];picked=pd.NaT;other=pd.NaT
        for t,r in on.sort_index().iterrows():
            ok=ct[ct.day.ne(r.day)&ct.hour.eq(r.hour)&ct.season.eq(r.season)&ct.weekend.eq(r.weekend)&ct.split.eq(r.split)&ct.pre_topology.eq(r.pre_topology)&(ct.index-t).to_series(index=ct.index).abs().le('35d')];dist=(ok.d_residual_ramp-r.d_residual_ramp).abs().dropna()
            if len(dist):picked=t;other=dist.idxmin();break
        rows.append(dict(asset=a,direction=d,case='cheap gas with and without dispatch response',eligible_hours=len(on),contrary_hours=len(ct),time=picked,contrast_time=other,reason='Same evening clock, topology, season and day type; closest NSW residual ramp. Selected for illustration only.' if pd.notna(picked) else 'No paired cheap-basis hours met observed response, onset, different-day and topology requirements.'))
        row=rows[-1];row.update(nearest_time=pd.NaT,nearest_contrast_time=pd.NaT,nearest_reason='Full comparison available.')
        if pd.notna(picked):
            first=s.index[s.onset & (s.index>picked) & (s.index<=picked+pd.Timedelta(hours=1))].min()
            row.update(time=first,contrast_time=other+(first-picked))
        else:
            valid=s[s.binding.eq(1)];hours=(valid.index-FIVE).floor('h');ix=valid.index[hours.isin(h.index[cheap])]
            row.update(nearest_time=ix.min(),nearest_reason=f'{len(ix)} confirmed five-minute ends inside cheap-basis evenings with measured gas response. Earliest such end only; does not establish the complete chain.' if len(ix) else 'No documented binding end in a cheap-basis evening with measured QLD gas response.')
    if a=='Heywood' and d=='VICSA':
        rows.append(dict(asset=a,direction=d,case='like rooftop output at different protection headroom',eligible_hours=0,contrary_hours=0,time=pd.NaT,contrast_time=pd.NaT,reason='No independent armed UFLS headroom telemetry. Similar rooftop MW and different reported limits cannot verify the protection comparison.'))
        tags=[]
        for m in s.month.unique():
            z=pd.read_parquet(WORK/str(m)/'binding_equations.parquet',columns=['time','DESCRIPTION','MARGINALVALUE','violation','discretionary'],filters=[('asset','==',a),('direction','==',d)])
            z=z[z.DESCRIPTION.str.contains(r'UFLS|under.?frequency load shed',case=False,na=False)&z.MARGINALVALUE.abs().gt(1e-9)&~z.violation&~z.discretionary]
            tags.extend(z.time)
        sig=s[s.index.isin(tags)&s.binding.eq(1)];stamps=sig.index.to_series().groupby((sig.index-FIVE).floor('h')).first()
        controls=h[h.coverage_day & h.binding_min.eq(0)&h.d_rooftop.notna()&h.d_demand.notna()];best=None
        for hour,t in stamps.items():
            if hour not in h.index:continue
            r=h.loc[hour];g=controls[controls.hour.eq(r.hour)&controls.season.eq(r.season)&controls.split.eq(r.split)&controls.day.ne(r.day)&controls.pre_topology.eq(r.pre_topology)&controls.d_demand.sub(r.d_demand).abs().le(.1*abs(r.d_demand))&(controls.index-hour).to_series(index=controls.index).abs().le('35d')]
            delta=(g.d_rooftop-r.d_rooftop).abs().dropna()
            if len(delta):
                match=delta.idxmin();candidate=(delta.loc[match],t,match+(t-hour))
                if best is None or candidate<best:best=candidate
        row=rows[-1];row.update(nearest_time=best[1] if best else sig.index.min(),nearest_contrast_time=best[2] if best else pd.NaT,nearest_reason=f'{len(stamps)} hours contain a confirmed UFLS-family dual. '+(f'Closest observed SA rooftop output differs by {best[0]:.2f} MW under like demand, hour, topology and season. Armed load remains unobserved.' if best else 'No comparable covered different-day ordinary hour. A dated family observation, if present, is case evidence only.'))
    return pd.DataFrame(rows)


def offer_cases(cases,tr):
    cols=['asset','direction','case','time','DUID','effective_interval','offer_timestamp','known_prior','ramp_up','ramp_down','offered_max','online_setter_evidence','at_or_below_300_mw','above_300_mw','status']
    output=[]
    if tr.empty:return pd.DataFrame(columns=cols)
    selected=tr[tr.minutes.eq(0)&tr['sample'].eq('event')].copy()
    selected['month']=(selected.time-FIVE).dt.to_period('M').astype(str)
    keys=['SETTLEMENTDATE','DUID','DIRECTION','OFFERDATE','VERSIONNO']
    prices=[f'PRICEBAND{i}' for i in range(1,11)]
    amounts=[f'BANDAVAIL{i}' for i in range(1,11)]
    p=OUTAGE/'offer_revisions.parquet'
    for m,g in selected.groupby('month'):
        dates=g.time.dt.strftime('%Y/%m/%d %H:%M:%S').unique().tolist()
        filters=[('source_month','==',m),('BIDTYPE','==','ENERGY')]
        z=pd.read_parquet(p,columns=[*keys,'INTERVAL_DATETIME','ROCUP','ROCDOWN','MAXAVAIL',*amounts],filters=[*filters,('INTERVAL_DATETIME','in',dates),('source_table','==','BIDPEROFFER_D')])
        z['time']=pd.to_datetime(z.INTERVAL_DATETIME);z['offer_timestamp']=pd.to_datetime(z.OFFERDATE)
        z=z[z.offer_timestamp.lt(z.time)].sort_values('offer_timestamp').drop_duplicates(['time','DUID','DIRECTION'],keep='last')
        if len(z):
            daily=pd.read_parquet(p,columns=[*keys,*prices],filters=[*filters,('source_table','==','BIDDAYOFFER_D'),('DUID','in',z.DUID.unique().tolist())]).drop_duplicates()
            z=z.merge(daily,on=keys,how='left',validate='many_to_one')
            cost=z[prices].apply(pd.to_numeric,errors='coerce').to_numpy();mw=z[amounts].apply(pd.to_numeric,errors='coerce').to_numpy()
            known=np.isfinite(cost).all(axis=1)&np.isfinite(mw).all(axis=1)
            z['base']=np.where(known,np.where(cost<=300,mw,0.).sum(axis=1),np.nan)
            z['cap']=np.where(known,np.where(cost>300,mw,0.).sum(axis=1),np.nan)
        for r in g.itertuples():
            setters=set(str(r.s_price_setters).split(';'))|set(str(r.d_price_setters).split(';'))
            q=z[z.time.eq(r.time)&z.DUID.isin(setters)]; prefix=[r.asset,r.direction,r.case,r.time]
            if len(q):
                for b in q.itertuples():
                    output.append([*prefix,b.DUID,b.time,b.offer_timestamp,True,b.ROCUP,b.ROCDOWN,b.MAXAVAIL,True,b.base,b.cap,'Selected period offer; band depth only on exact effective daily version, not deliverable system depth.'])
            else:
                output.append([*prefix,*([None]*10),'No verified selected period offer for this interval and endpoint setter.'])
    return pd.DataFrame(output,columns=cols)


def plant_cases(tr):
    """Actually cleared MW for the named endpoint price setters, not their offered volumes."""
    cols=['asset','direction','case','sample','time','minutes','DUID','cleared_mw','selection']
    pieces=[]
    if tr.empty:return pd.DataFrame(columns=cols)
    for _,g in tr.groupby(['asset','direction','case','sample']):
        center=g[g.minutes.eq(0)]
        if center.empty:continue
        duids=sorted({d for name in ['s_price_setters','d_price_setters'] for cell in center[name].dropna() for d in str(cell).split(';') if d})
        if not duids:continue
        for m,x in g.groupby((g.time-FIVE).dt.to_period('M')):
            u=pd.read_parquet(ROOT/f'data/nos_binding_v1/dispatchload/{m}.parquet',columns=['time','DUID','TOTALCLEARED'],filters=[('time','in',list(pd.DatetimeIndex(x.time).to_pydatetime())),('DUID','in',duids)])
            u=u.rename(columns={'TOTALCLEARED':'cleared_mw'}).drop_duplicates()
            if u.duplicated(['time','DUID']).any():raise ValueError(f'Conflicting selected plant dispatch in {m}')
            z=x[cols[:6]].merge(u,on='time',how='inner',validate='one_to_many')
            z['selection']='Endpoint price setter at event center; cleared energy MW on the native clock.'
            pieces.append(z)
    return pd.concat(pieces,ignore_index=True)[cols] if pieces else pd.DataFrame(columns=cols)
