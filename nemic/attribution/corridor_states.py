"""Five-minute observed states. Changes in scheduled transfer and changes in the boundary are separate."""
from functools import lru_cache

import numpy as np
import pandas as pd

from nemic.attribution.common import BLOCKS
from nemic.attribution.corridor_io import NETWORK, NOS, ROOT, VAL, WORK, split
from nemic.attribution.corridor_market import FIVE, consume, spell_flags, unique
from nemic.experiments.constraint_pressure_v2 import season_of


def exact_previous(s, minutes):
    return s.reindex(s.index-pd.Timedelta(minutes=minutes)).set_axis(s.index)


def annotate(s, sign):
    s = s.set_index('time',verify_integrity=True).sort_index()
    c=consume(s.flow,s.limit,exact_previous(s.flow,30),exact_previous(s.limit,30))
    s=s.join(c).join(spell_flags(s.binding))
    err=(exact_previous(s.headroom,30)-s.headroom-s.consumed_mw).abs()
    if err.max()>1e-8: raise ValueError('Directional headroom identity failed')
    s['date']=(s.index-FIVE).normalize(); s['month']=s.date.dt.to_period('M'); s['split']=s.month.map(split)
    s['season']=season_of(s.index-FIVE); s['block']=pd.Series((s.index-FIVE).hour,index=s.index).map(BLOCKS)
    s['version_key']=s.setter.fillna('')+'|'+s.setter_effective.dt.strftime('%Y-%m-%d %H:%M:%S')+'|'+s.setter_versionno.astype('Int64').astype(str)
    s['prior_version_key']=exact_previous(s.version_key,30)
    s['reconstructed']=s.flow + sign*(s.setter_rhs-s.setter_lhs)/s.setter_factor.where(s.setter_factor.ne(0))
    s['reconstruction_error']=(s.reconstructed-s.limit).abs()
    ok=s.setter_exact & s.setter_violationdegree.eq(0) & s.reconstruction_error.le(np.maximum(5.,.02*s.limit.abs()))
    adjacent=s.index.to_series().diff().eq(FIVE) & s.version_key.eq(s.version_key.shift()) & s.version_key.notna()
    s['same_equation']=adjacent.rolling(6,min_periods=6).sum().eq(6)
    clean=s.setter_exact & ~(s.discretionary | s.intervention_period | s.admin_period | s.violation | s.ambiguous)
    s['allocation_quality']=ok & exact_previous(ok,30).eq(True) & s.same_equation & clean.rolling(7,min_periods=7).sum().eq(7)
    s['rhs_change_mw']=((s.setter_rhs-exact_previous(s.setter_rhs,30))*sign/s.setter_factor).where(s.allocation_quality)
    return s


def episodes(s):
    active=s.binding.eq(1); contiguous=s.index.to_series().diff().eq(FIVE)
    first=active & ~(active.shift(fill_value=False) & contiguous)
    ids=first.cumsum().where(active); g=s[active].groupby(ids[active])
    if not active.any():return pd.DataFrame(columns=['start','end','date','minutes','confirmed_onset','release_observed','consumed_mw','cause_class','asset','direction','split'])
    z=g.agg(start=('date','first'),minutes=('binding','size'),asset=('asset','first'),direction=('direction','first'),split=('split','first'))
    z['start']=s.index[first];z['end']=z.start+(z.minutes-1)*FIVE;z['minutes']*=5;z['date']=(z.start-FIVE).dt.normalize()
    z['confirmed_onset']=s.onset.reindex(z.start).to_numpy(); z['release_observed']=s.binding.reindex(z.end+FIVE).eq(0).to_numpy()
    for c in ['cause_class','consumed_mw','flow_growth_mw','limit_contraction_mw','flow','headroom','limit','spread','origin_price','destination_price','version_key','prior_version_key']:
        z[c]=s[c].reindex(z.start).to_numpy()
    return z.reset_index(drop=True)


@lru_cache(maxsize=2)
def phys_month(month):
    return pd.read_parquet(WORK/str(month)/'physical.parquet',columns=['time','asset','MWFLOW']).pivot(index='time',columns='asset',values='MWFLOW')


def read_direction(link,sign,months):
    d=link['sra_fwd' if sign==1 else 'sra_rev']; filters=[('asset','==',link['name']),('direction','==',d)]
    s=annotate(pd.concat([pd.read_parquet(WORK/str(m)/'directional.parquet',filters=filters) for m in months],ignore_index=True),sign)
    pools=pd.concat([pd.read_parquet(WORK/str(m)/'pools.parquet',filters=[('direction','==',d)]) for m in months],ignore_index=True).set_index('time',verify_integrity=True)
    s=s.join(pools[['positive_cash','negative_cash','unit_cash']]);s['signed_asset_cash']=pd.concat([pd.read_parquet(WORK/str(m)/'signed_assets.parquet',columns=['time','signed_asset_aud'],filters=filters).set_index('time').signed_asset_aud for m in months]);s['meter_divergence']=s.metered-s.flow
    return s


def distributions(s):
    keys=['asset','direction','season','block'];g=s.groupby(keys,observed=True)
    out=g.agg(eligible=('binding','size'),usable_flow=('flow','count'),known_binding=('binding','count'),binding_intervals=('binding','sum'),onsets=('onset','sum'),eligible_days=('date','nunique'),near=('near','sum'),near5=('near_5','sum'),near25=('near_25','sum'),near50=('near_50','sum'),forced=('forced_opposite','sum'),counter_price=('counter_price','sum'),matches_setter=('matches_setter','sum'),meter_divergence_mw=('meter_divergence','mean'))
    for n,mask in [('forward',s.flow.gt(0)),('reverse',s.flow.lt(0)),('zero',s.flow.eq(0)),('positive_bind_other',s.binding.eq(1)&s.other_binding_count.gt(0)),('confirmed_named',s.binding.eq(1)&s.matches_setter)]: out[n]=mask.groupby([s[k] for k in keys]).sum()
    out['usable_days']=s[s.binding.notna()].groupby(keys).date.nunique().reindex(out.index,fill_value=0)
    for c in ['flow','limit','headroom','spread','origin_price','destination_price']:
        for q in [.1,.5,.9]: out[f'{c}_p{int(100*q)}']=g[c].quantile(q)
    return out.reset_index()


def timing(s, spells):
    rows=[]
    for split_name,g in spells[spells.confirmed_onset].groupby('split'):
        for age in (0,30,60,120):
            cohort=g[g.minutes.gt(age)]; idx=pd.DatetimeIndex(cohort.start+pd.Timedelta(minutes=age))
            z=s.reindex(idx); ended=cohort.minutes.le(age+30) & cohort.release_observed
            censored=cohort.minutes.le(age+30) & ~cohort.release_observed
            rows.append(dict(asset=s.asset.iat[0],direction=s.direction.iat[0],split=split_name,elapsed_min=age,still_binding=len(z),release_within_30=int(ended.sum()),censored_within_30=int(censored.sum()),days=cohort.date.nunique(),flow_mw=z.flow.mean(),limit_mw=z.limit.mean(),spread=z.spread.mean(),pool_cash_aud=z.positive_cash.sum(min_count=1)))
    return pd.DataFrame(rows,columns=['asset','direction','split','elapsed_min','still_binding','release_within_30','censored_within_30','days','flow_mw','limit_mw','spread','pool_cash_aud'])


def duid_balance(s,link,sign,month):
    m=ROOT/f'data/constraint_{link["slug"]}_2y/months'/str(month); side='upper' if sign==1 else 'lower'
    f=pd.read_parquet(m/'constraint_features_5min.parquet',columns=['time',side+'_version_key',side+'_constraint','conditional_'+side]).set_index('time')
    z=s[s.onset & s.allocation_quality].copy(); z=z[z.version_key.eq(f[side+'_version_key'].reindex(z.index))]
    columns=['time','asset','direction','version_key','eligible_terms','measured_terms','local_duid_change_mw','rhs_change_mw','limit_change_mw','unresolved_mw','largest_duid','largest_duid_change_mw']
    if z.empty:return pd.DataFrame(columns=columns)
    terms=pd.read_parquet(m/'unit_sensitivities.parquet',columns=['version_key','DUID','FACTOR','ic_factor'],filters=[('version_key','in',list(z.version_key.unique()))]);terms=unique(terms,['version_key','DUID'])
    if terms.DUID.dropna().empty:
        # A valid reported boundary need not have a retained unit term. The RHS
        # change is still observable; do not fabricate a local generation effect.
        out=z[['asset','direction','version_key','rhs_change_mw']].reset_index()
        out['limit_change_mw']=-z.limit_contraction_mw.to_numpy()
        out['unresolved_mw']=out.limit_change_mw-out.rhs_change_mw
        return out.assign(eligible_terms=0,measured_terms=0,local_duid_change_mw=np.nan,largest_duid=None,largest_duid_change_mw=np.nan)[columns]
    a=z.reset_index()[['time','asset','direction','version_key','rhs_change_mw','limit_contraction_mw']].merge(terms,on='version_key',how='left')
    u=pd.read_parquet(NOS/f'dispatchload/{month}.parquet',columns=['time','DUID','TOTALCLEARED'],filters=[('DUID','in',a.DUID.dropna().unique().tolist())]);u=unique(u,['time','DUID'])
    a=a.merge(u,on=['time','DUID'],how='left').merge(u.assign(time=u.time+pd.Timedelta(minutes=30)).rename(columns={'TOTALCLEARED':'prior'}),on=['time','DUID'],how='left')
    a['delta']=-sign*a.FACTOR/a.ic_factor*(a.TOTALCLEARED-a.prior)
    # The historical pressure table contains only its leader's DUID terms. Reject numerical
    # allocations that cannot be independently reproduced for that same equation and interval.
    press=pd.read_parquet(m/'unit_pressure_5min.parquet',columns=['time','direction','constraint','DUID','capacity_impact_mw'],filters=[('direction','==',side),('time','in',list(z.index.to_pydatetime()))]);a['constraint']=a.version_key.str.split('|',regex=False).str[0]
    a=a.merge(press.drop(columns='direction'),on=['time','constraint','DUID'],how='left',validate='many_to_one'); agree=np.isclose(a.delta,a.capacity_impact_mw,atol=.01,rtol=1e-4);a['delta']=a.delta.where(agree)
    out=[]
    for stamp,g in a.groupby('time'):
        values=g.delta.dropna(); row=g.iloc[0]; total=values.sum(min_count=1); largest=g.loc[values.abs().idxmax()] if len(values) else None
        residual=-row.limit_contraction_mw-row.rhs_change_mw-values.sum()
        out.append((stamp,row.asset,row.direction,row.version_key,g.DUID.nunique(),len(values),total,row.rhs_change_mw,-row.limit_contraction_mw,residual,largest.DUID if largest is not None else None,largest.delta if largest is not None else np.nan))
    return pd.DataFrame(out,columns=columns)
