"""Realised hourly context is separate from completed-hour contrast exposures."""
from datetime import datetime
from functools import lru_cache

import numpy as np
import pandas as pd

from nemic.attribution.common import BLOCKS, GAS_HUB
from nemic.attribution.corridor_io import DATA, EVIDENCE, LINKS, NETWORK, NOS, OUTAGE, ROOT, WORK, split
from nemic.attribution.corridor_market import FIVE, complete_means, unique
from nemic.experiments.constraint_pressure_v2 import season_of

HOUR = pd.Timedelta(hours=1)
CITY = {'QLD':'Brisbane','NSW':'Sydney','VIC':'Melbourne','TAS':'Hobart','SA':'Adelaide'}


@lru_cache(1)
def gas():
    x = pd.read_csv(EVIDENCE / 'context/gas_daily.csv',parse_dates=['date'])
    if not x.unit.eq('A$/GJ').all(): raise ValueError('Unexpected gas price units')
    return unique(x[['date','series','value']],['date','series']).pivot(index='date',columns='series',values='value')


@lru_cache(1)
def slow():
    folder = WORK / 'supplements'; out = {}
    def product(name):
        import json
        receipt = folder / (name+'.json')
        if not receipt.is_file(): return None
        r = json.loads(receipt.read_text()); return folder / r['local_file'] if r.get('sha256') else None
    p = product('hydro_storage')
    if p:
        x = pd.read_excel(p,header=None)
        col, = [i for i in x.columns if x.iloc[2,i]=='System' and 'historical consistency' in str(x.iloc[0,i])]
        if not x.iloc[0].astype(str).str.strip().eq('Energy in Storage (GWh)').any(): raise ValueError('Unverified storage units')
        y = x.loc[x.iloc[:,0].map(lambda v:isinstance(v,datetime)),[0,col]].set_index(0)[col].astype(float)
        out['prior_storage_gwh'] = y.rename_axis('date').sort_index()
    p = product('gas_actual')
    if p:
        x = pd.read_csv(p,parse_dates=['GasDate']); x = x[x.GasDate.between('2024-08-01','2026-06-30')]
        lng = x[x.FacilityType.eq('LNGEXPORT') & x.State.eq('QLD')]
        out['lng_demand_tj'] = lng.groupby('GasDate').Demand.sum(min_count=1)
        iona = x[x.FacilityType.eq('STOR') & x.FacilityName.eq('Iona UGS')]
        out['iona_inventory_tj'] = iona.groupby('GasDate').HeldInStorage.sum(min_count=1)
        out['iona_supply_tj'] = iona.groupby('GasDate').Supply.sum(min_count=1)
    p = product('gas_nominations')
    if p:
        x = pd.read_csv(p,parse_dates=['Gasdate','LastUpdated']); x=x[x.Gasdate.between('2024-08-01','2026-06-30')]
        x = x[x.LastUpdated.lt(x.Gasdate+6*HOUR) & x.FacilityType.eq('LNGEXPORT') & x.State.eq('QLD')]
        out['pre_gasday_lng_nomination_tj'] = x.groupby('Gasdate').Demand.sum(min_count=1)
    p=product('gas_capacity')
    if p:
        cap=pd.read_csv(p,parse_dates=['FromGasDate','ToGasDate','LastUpdated'])
        dates=pd.date_range('2024-08-01','2026-06-30')
        for name,entry,exit_ in [('RBP','Wallumbilla1 Delivery Stream','Gibson Island Delivery Stream'),('MSP','MSP Inlet Delivery Stream','Wilton Delivery Stream')]:
            streams=cap[(cap.FacilityName==name)&(cap.CapacityType=='MDQ')&(cap.ReceiptLocationName==entry)&(cap.DeliveryLocationName==exit_)].sort_values('LastUpdated')
            result={}
            for t in dates:
                dated=streams[streams.FromGasDate.le(t)&streams.ToGasDate.ge(t)&streams.LastUpdated.lt(t+6*HOUR)]
                if len(dated):
                    last=dated.loc[dated.LastUpdated.eq(dated.LastUpdated.iloc[-1]),'OutlookQuantity'].unique()
                    if len(last)==1: result[t]=last[0]
            out[name.lower()+'_pre_mdq_tj_day']=pd.Series(result,dtype=float)
    p=product('gas_linepack')
    if p:
        lp=pd.read_csv(p,parse_dates=['GasDate','LastUpdated'])
        for name in ('RBP','MSP'):
            z=lp[lp.FacilityName.eq(name)&lp.LastUpdated.lt(lp.GasDate+6*HOUR)].sort_values('LastUpdated').drop_duplicates('GasDate',keep='last')
            out[name.lower()+'_pre_linepack_warning']=z.set_index('GasDate').Flag.map({'GREEN':0.,'AMBER':1.,'RED':1.})
    return out


@lru_cache(1)
def topology_sources():
    sets = pd.read_parquet(ROOT/'data/nos_regime_v1/episode_sets.parquet')
    outages = pd.read_parquet(OUTAGE/'outage_ledger.parquet',columns=['OUTAGEID','actual_start','actual_end','verified','asset','withdrawn'])
    z = sets.merge(outages[outages.verified & ~outages.withdrawn.astype(bool)].dropna(subset=['actual_start','actual_end']),on='OUTAGEID')
    z['begin'] = z[['set_start','actual_start']].max(axis=1); z['end'] = z[['set_end','actual_end']].min(axis=1)
    return z[z.end.gt(z.begin)]


def topology(month, link, hours):
    root = ROOT / f'data/constraint_{link["slug"]}_2y/standing'
    iv = pd.read_parquet(root / 'GENCONSETINVOKE.parquet',columns=['GENCONSETID','STARTINTERVALDATETIME','ENDINTERVALDATETIME'])
    for name in ('STARTINTERVALDATETIME','ENDINTERVALDATETIME'):
        iv[name] = pd.to_datetime(iv[name].replace({'9999/12/31 00:00:00':pd.Timestamp.max.strftime('%Y/%m/%d %H:%M:%S'), '':None}))
    sets = topology_sources(); low,high = hours.min()-2*HOUR,hours.max()+HOUR
    sets = sets[sets.end.ge(low) & sets.begin.le(high)].merge(iv[iv.STARTINTERVALDATETIME.le(high) & (iv.ENDINTERVALDATETIME.isna() | iv.ENDINTERVALDATETIME.ge(low))],on='GENCONSETID')
    members = pd.read_parquet(root / 'GENCONSET.parquet',columns=['GENCONSETID','GENCONID','EFFECTIVEDATE','VERSIONNO']); members['EFFECTIVEDATE']=pd.to_datetime(members.EFFECTIVEDATE); members['VERSIONNO']=pd.to_numeric(members.VERSIONNO)
    f = pd.read_parquet(NOS/'standing/SPDINTERCONNECTORCONSTRAINT.parquet',columns=['INTERCONNECTORID','GENCONID','FACTOR'],filters=[('INTERCONNECTORID','==',link['ic_id'])]); ids=set(f.loc[pd.to_numeric(f.FACTOR).ne(0),'GENCONID'])
    groups = {n:g for n,g in members[members.GENCONSETID.isin(sets.GENCONSETID)].groupby('GENCONSETID')}
    labels = [set() for _ in hours]
    for row in sets.itertuples():
        start=max(row.begin,row.STARTINTERVALDATETIME); end=min(row.end,row.ENDINTERVALDATETIME) if pd.notna(row.ENDINTERVALDATETIME) else row.end
        g=groups.get(row.GENCONSETID); lo,hi=hours.searchsorted([start,end],side='left')
        if g is None or lo>=hi: continue
        versions=g[g.EFFECTIVEDATE.le(end)].groupby(['EFFECTIVEDATE','VERSIONNO'],sort=True).GENCONID.agg(set)
        for j in range(lo,hi):
            applicable=versions[versions.index.get_level_values(0)<=hours[j]]
            if len(applicable) and ids.intersection(applicable.iloc[-1]): labels[j].add(row.GENCONSETID)
    return pd.Series([';'.join(sorted(a)) or 'no linked actual-outage record' for a in labels],index=hours)


@lru_cache(maxsize=132)
def prior_topology(month,asset):
    link=next(lk for lk in LINKS if lk['name']==asset)
    hours=pd.date_range(month.start_time-HOUR,(month+1).start_time-2*HOUR,freq='h')
    return topology(month,link,hours)


@lru_cache(maxsize=22)
def regional_month(month):
    directory=WORK / str(month); x=pd.read_parquet(directory/'endpoints.parquet'); u=pd.read_parquet(directory/'units.parquet')
    excl=pd.read_parquet(directory/'unit_exclusions.parquet'); reg=pd.read_parquet(DATA/'reference/unit_registry.parquet')
    u['fuel']=u.fuel.replace({'brown_coal':'coal','black_coal':'coal'})
    u['online'] = u.net_mw.gt(.5)
    tech=u.groupby(['region','hour_start','fuel'],observed=True).agg(output=('net_mw','sum'),available=('available_mw','sum'),participating=('online','sum')).unstack('fuel')
    tech.columns=['_'.join(c) for c in tech.columns]; tech=tech.rename_axis(index=['region','time']).reset_index();tech['time']+=HOUR
    # Unknown registrations remain visible; an unidentified DUID is not assigned a fuel or a trip.
    pax=excl[excl.reason.eq('partial unit-hour')].merge(reg[['DUID','region','fuel','valid_from','valid_to']],on='DUID',how='left');pax=pax[pax.hour_start.ge(pax.valid_from) & (pax.valid_to.isna() | pax.hour_start.lt(pax.valid_to))]
    pax['fuel']=pax.fuel.replace({'brown_coal':'coal','black_coal':'coal'}); pax['time']=pax.hour_start+HOUR
    for fuel,g in pax.groupby('fuel'):
        bad=pd.MultiIndex.from_frame(tech[['region','time']]).isin(pd.MultiIndex.from_frame(g[['region','time']]))
        tech.loc[bad,[c for c in tech if c.endswith('_'+fuel)]]=np.nan
    weather=pd.read_parquet(ROOT/'data/processed/drivers.parquet',columns=[c for r,city in CITY.items() for c in [f'{r}_{city}__temperature_2m',f'{r}1__rooftop']]); out={}
    for r,g in x.groupby('region'):
        g=g.set_index('time').sort_index().drop(columns='region'); h=complete_means(g,'1h');h['residual_ramp']=g.residual.reindex(h.index)-g.residual.reindex(h.index-HOUR).set_axis(h.index);h['vre_available']=h.wind_available+h.solar_available
        h=h.join(tech[tech.region.eq(r)].set_index('time').drop(columns='region'))
        for fuel in ('gas','coal'):
            if not reg.loc[reg.region.eq(r),'fuel'].isin(['black_coal','brown_coal'] if fuel=='coal' else ['gas']).any():
                h['available_'+fuel] = 0.
                h['output_'+fuel] = 0.
        h['thermal_available']=h.available_coal+h.available_gas
        for col,src in [('temperature',f'{r}_{CITY[r]}__temperature_2m'),('rooftop',f'{r}1__rooftop')]:
            h[col]=weather[src].reindex(h.index)
        out[r]=h
    return out


def inland_solar(month, x):
    ids = ['KARSF1','WEMENSF1','YATSF1']
    root = ROOT / 'data/constraint_murraylink_2y/months' / str(month)
    sensitivity = pd.read_parquet(root/'unit_sensitivities.parquet',columns=['version_key','DUID','FACTOR'],filters=[('DUID','in',ids)])
    z = x[x.setter_exact].copy()
    z['version_key'] = z.setter+'|'+z.setter_effective.dt.strftime('%Y-%m-%d %H:%M:%S')+'|'+z.setter_versionno.astype('Int64').astype(str)
    z = z.reset_index()[['time','version_key']].merge(sensitivity[sensitivity.FACTOR.ne(0)],on='version_key')
    z['hour_start'] = (z.time-FIVE).dt.floor('h')
    units=pd.read_parquet(WORK/str(month)/'units.parquet',columns=['hour_start','DUID','available_mw'],filters=[('DUID','in',ids)])
    z=z.merge(units,on=['hour_start','DUID'],how='left',validate='many_to_one')
    by=z.groupby(['hour_start','DUID']).agg(n=('time','nunique'),mw=('available_mw','first')).reset_index()
    grouped=by.groupby('hour_start')
    total=grouped.mw.sum(min_count=1).where(grouped.n.min().eq(12) & grouped.mw.count().eq(grouped.size()))
    total.index+=HOUR
    return total


def economic_hours(month,link, direction, panel, pools, origin, destination, regional, physical):
    x=panel.set_index('time').sort_index(); hour=(x.index-FIVE).floor('h'); hours=pd.DatetimeIndex(hour.unique(),name='time'); rows={}
    prior=regional[origin]; dest=regional[destination]
    for side,h in [('s',prior),('d',dest)]:
        for col in ['demand','residual','residual_ramp','wind_available','solar_available','wind','solar','undispatched_available_mw','available_coal','output_coal','available_gas','output_gas','participating_gas','output_hydro','output_battery','reported_storage_mwh','thermal_available','temperature','rooftop','raise6_enabled','lower6_enabled','raise6_local_req','lower6_local_req','raise6_available','lower6_available']:
            if col in h: rows[f'{side}_{col}']=h[col].reindex(hours)
        for col in ['demand','vre_available','thermal_available']:
            rows['pre_'+side+'_'+col]=h[col].reindex(hours-HOUR).to_numpy()
    # Compare the preceding hour's production with the next, not with a daily hub price repeated at every interval.
    for side,h in [('s',prior),('d',dest)]:
        for col in ['output_gas','output_hydro','output_battery','output_coal','wind','solar']:
            if col in h: rows[side+'_change_'+col]=h[col].reindex(hours+HOUR).to_numpy()-h[col].reindex(hours).to_numpy()
    gas_day=(hours-6*HOUR).normalize(); gg=gas()
    rows['s_gas_price']=gg[GAS_HUB[origin]].reindex(gas_day).to_numpy();rows['d_gas_price']=gg[GAS_HUB[destination]].reindex(gas_day).to_numpy();rows['gas_basis']=rows['s_gas_price']-rows['d_gas_price']
    for key,s in slow().items():
        if key=='prior_storage_gwh': rows[key]=s.reindex((hours-pd.Timedelta(days=1)).normalize(),method='ffill',tolerance=pd.Timedelta(days=8)).to_numpy()
        else: rows[key]=s.reindex(gas_day-(pd.Timedelta(days=1) if key=='iona_inventory_tj' else pd.Timedelta(0))).to_numpy()
    rows['pre_headroom']=x.headroom.reindex(hours-HOUR).to_numpy();rows['pre_topology']=prior_topology(month,link['name']).reindex(hours-HOUR).to_numpy()
    if link['name']=='Murraylink' and origin=='VIC':
        rows['s_inland_solar_available']=inland_solar(month,x).reindex(hours)
    rows['high_quality']=x.setter_exact.groupby(hour).sum().eq(12) & ~x.version_missing.groupby(hour).any()
    for side,h in [('s',prior),('d',dest)]:
        rows[side+'_coal_loss']=h.available_coal.reindex(hours-HOUR).to_numpy()-h.available_coal.reindex(hours).to_numpy()
        rows[side+'_battery_prior4_mwh']=h.output_battery.rolling(4,min_periods=4).sum().reindex(hours) if 'output_battery' in h else np.nan
    o=pd.Series(0.,index=physical.index);d=o.copy()
    for lk in LINKS:
        if lk['name']==link['name']:continue
        f=physical[lk['name']];a,b=lk['from_region'][:-1],lk['to_region'][:-1]
        if origin in (a,b): o=o+f*(1 if b==origin else -1)
        if destination in (a,b): d=d+f*(1 if b==destination else -1)
    for side,net in [('s',o),('d',d)]: rows['pre_'+side+'_other_imports']=complete_means(net,'1h').reindex(hours-HOUR).to_numpy()
    g=x.groupby(hour); rows['known']=g.binding.count();rows['eligible_starts']=g.eligible.sum();rows['onsets']=g.onset.sum();rows['incidence']=rows['onsets'].div(rows['eligible_starts'].where(rows['eligible_starts'].gt(0))).where(rows['known'].eq(12));rows['binding_min']=g.binding.sum(min_count=12)*5
    for col in ['flow','limit','headroom','spread','origin_price','destination_price','flow_growth_mw','limit_contraction_mw']:
        rows[col]=g[col].mean().where(g[col].count().eq(12))
    pp=pools.set_index('time').reindex(x.index);rows['positive_cash']=pp.positive_cash.groupby(hour).sum(min_count=12);rows['negative_cash']=pp.negative_cash.groupby(hour).sum(min_count=12)
    rows.update(day=hours.normalize(),gas_day=gas_day,hour=hours.hour,season=season_of(hours),block=hours.hour.map(BLOCKS),weekend=hours.weekday>=5,split=split(month),asset=link['name'],direction=direction)
    rows['coverage_day']=x.source_rows.notna().groupby((x.index-FIVE).normalize()).sum().reindex(rows['day']).to_numpy()==288
    return pd.DataFrame(rows,index=hours).reset_index()
