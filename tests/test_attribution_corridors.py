import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from nemic.attribution import corridor_equations as eq
from nemic.attribution.corridor_market import FIVE, complete_means, consume, oriented, pooled, spell_flags, unique
from nemic.attribution.corridor_io import split


def test_southbound_sign_and_consumption_are_independent_of_spread():
    raw=pd.DataFrame(dict(MWFLOW=[-400.,-550.],IMPORTLIMIT=[-600.,-560.],EXPORTLIMIT=100.,METEREDMWFLOW=[-399.,-549.],MWLOSSES=3.,price_from=[100.,160.],price_to=[90.,90.],EXPORTGENCONID='A',IMPORTGENCONID='B'))
    south=oriented(raw,-1); a=consume(south.flow,south.limit,south.flow.shift(),south.limit.shift()).iloc[1]
    assert list(south.headroom)==[200.,10.]
    assert (a.consumed_mw,a.flow_growth_mw,a.limit_contraction_mw,a.cause_class)==(190,150,40,'flow-led')
    raw.loc[1,'IMPORTLIMIT']=20; forced=oriented(raw,-1).iloc[1]
    assert forced['limit']==-20 and forced.forced_opposite and not forced.near
    falling=consume(pd.Series([390.]),pd.Series([600.]),pd.Series([400.]),pd.Series([600.])).iloc[0]
    assert falling.cause_class=='no net consumption'


def test_missing_run_breaks_onset_and_incomplete_half_hour_stays_missing():
    t=pd.date_range('2025-06-30 23:30',periods=9,freq=FIVE); b=pd.Series([0.,0.,0.,0.,0.,0.,1.,np.nan,1.],index=t)
    assert (t[6]-FIVE).date()==t[0].date()
    assert spell_flags(b).onset.tolist()==[False]*6+[True,False,False]
    assert not spell_flags(b.drop(t[3])).onset.any()
    assert complete_means(b.iloc[1:7],'30min').iloc[0]==pytest.approx(1/6)
    assert np.isnan(complete_means(b.iloc[1:7].drop(t[3]),'30min').iloc[0])
    assert split(pd.Period('2025-07'))=='descriptive'


def test_signed_pool_not_asset_entitlement_and_absence_not_zero():
    p=pooled(pd.DataFrame({'qni':[100.,-30.,5.],'directlink':[-40.,10.,np.nan]}))
    assert p.positive_cash.iloc[:2].tolist()==[60.,0.];assert p.negative_cash.iloc[:2].tolist()==[0.,-20.]
    assert pd.isna(p.positive_cash.iloc[2]);assert pd.isna(p.signed_cash.iloc[2])
    a=pd.DataFrame({'time':[1,1],'asset':['QNI','QNI'],'value':[10,10]});assert len(unique(a,['time','asset']))==1
    a.loc[1,'value']=11
    with pytest.raises(ValueError,match='Conflicting duplicate'):unique(a,['time','asset'])


def test_inequality_and_equality_have_distinct_directions():
    a=eq.coefficient(pd.Series([1.,-1.,2.,2.]),pd.Series(['>=','>=','<=','=']))
    assert a.iloc[:3].tolist()==[-1.,1.,2.]; assert pd.isna(a.iloc[3])


def test_shared_archive_keeps_unknown_nonsetter_and_distinct_cobinds(tmp_path,monkeypatch):
    month=pd.Period('2024-09'); stamps=pd.date_range('2024-09-01 00:05',periods=4,freq=FIVE)
    ids=['B','C','A']; factors=pd.DataFrame({'CONSTRAINTID':ids,'EFFECTIVEDATE':pd.Timestamp('2020-01-01'),'VERSIONNO':1,'INTERCONNECTORID':'L','FACTOR':1.})
    standing=factors.drop(columns=['FACTOR','INTERCONNECTORID']).assign(CONSTRAINTTYPE='<=',LIMITTYPE='thermal',DESCRIPTION='Thermal limit')
    monkeypatch.setattr(eq,'LINKS',[dict(name='QNI',ic_id='L',sra_fwd='NSWQLD',sra_rev='QLDNSW')]);monkeypatch.setattr(eq,'standing',lambda:(factors,standing));monkeypatch.setattr(eq,'invoked_ids',lambda m:set());monkeypatch.setattr(eq,'clock',lambda m:stamps);monkeypatch.setattr(eq,'WORK',tmp_path)
    header='I,DISPATCH,CONSTRAINT,5,SETTLEMENTDATE,RUNNO,CONSTRAINTID,DISPATCHINTERVAL,INTERVENTION,RHS,MARGINALVALUE,VIOLATIONDEGREE,LASTCHANGED,DUID,GENCONID_EFFECTIVEDATE,GENCONID_VERSIONNO,LHS'
    lines=['C,AEMO',header];records=[(0,'A',0,1),(1,'C',.4,1),(1,'A',0,1),(1,'B',1.,1),(2,'A',0,2)]
    for n,i,v,version in records:
        t=stamps[n].strftime('%Y/%m/%d %H:%M:%S');lines.append(f'D,DISPATCH,CONSTRAINT,5,{t},1,{i},1,0,100,{v},0,{t},,2020/01/01 00:00:00,{version},100')
    lines.append(f'C,"END OF REPORT",{len(lines)+1}');p=tmp_path/'source.zip'
    with zipfile.ZipFile(p,'w') as z:z.writestr('source.csv','\n'.join(lines)+'\n')
    monkeypatch.setattr(eq,'acquire',lambda m:p);monkeypatch.setattr(eq,'selected',lambda m:pd.DataFrame(columns=['time','CONSTRAINTID']))
    phys=pd.DataFrame(dict(time=stamps,asset='QNI',MWFLOW=0.,IMPORTLIMIT=-100.,EXPORTLIMIT=100.,METEREDMWFLOW=0.,MWLOSSES=0.,price_from=100.,price_to=[120.,100.,150.,1000.],EXPORTGENCONID='A',IMPORTGENCONID='Z',intervention_period=False,admin_period=False))
    frames=dict(eq.observations(month,phys)); s=frames['directional'].query("direction=='NSWQLD'");assert s.binding.iloc[:2].tolist()==[0,1];assert s.binding_count.iloc[1]==2 and not s.matches_setter.iloc[1]
    assert s.binding.iloc[2:].isna().all() and not s.setter_exact.iloc[2]; assert len(frames['binding_equations'])==2
