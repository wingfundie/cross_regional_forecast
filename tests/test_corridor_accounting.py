import numpy as np
import pandas as pd
import pytest

from nemic.attribution import corridor_accounting as ca
from nemic.attribution.corridor_states import annotate
from nemic.attribution.corridor_market import FIVE


def test_unknown_sibling_never_lends_a_binding_label_to_pool_state():
    w=pd.DataFrame({'QNI':[0,1,0,1,np.nan,1],'Directlink':[0,0,1,1,1,np.nan]});states,any_binding=ca._states(w)
    assert states.tolist()==['neither','QNI only','Directlink only','both','unknown','unknown']
    assert any_binding.tolist()==[0,1,1,1,1,1]
    with pytest.raises(ValueError):ca._states(w.assign(QNI=2))


def test_quarter_cent_and_archival_rounding_have_separate_gates():
    q=pd.DataFrame([dict(direction='QLDNSW',notional=False,quarter='2022Q2',positive_cash=123456789.149,negative_cash=-500.,signed_cash=123456289.149,unit_cash=123456.5215,eligible_intervals=2,cash_known_intervals=2)])
    states=q.assign(state='unknown');ref=pd.DataFrame([dict(direction='QLDNSW',notional=False,quarter='2022Q2',band='all',substate='all',quarter_intervals=2,ledger_total_aud=123456789.1,cash_per_unit_aud=123456.5215)])
    result=ca._audit(q,states,ref).iloc[0];assert result.reconciled_complete and result.partition_error_aud==0
    with pytest.raises(ValueError,match='quarter partition'):ca._audit(q,states.assign(positive_cash=q.positive_cash+.011),ref)
    assert not ca._audit(q.assign(cash_known_intervals=1),states.assign(cash_known_intervals=1),ref).iloc[0].reconciled_complete


def test_mid_window_version_switch_precludes_unchanged_equation_allocation():
    t=pd.date_range('2025-01-02 00:05',periods=7,freq='5min');z=pd.DataFrame(dict(time=t,flow=90.,limit=100.,headroom=10.,binding=0.,setter='A',setter_effective=pd.Timestamp('2024-09-01'),setter_versionno=1.,setter_rhs=110.,setter_lhs=100.,setter_factor=1.,setter_exact=True,setter_violationdegree=0.,discretionary=False,intervention_period=False,admin_period=False,violation=False,ambiguous=False));assert annotate(z,1).allocation_quality.iloc[-1]
    z.loc[3,'setter_versionno']=2;assert not annotate(z,1).allocation_quality.iloc[-1]
    assert not annotate(z.drop(3),1).allocation_quality.iloc[-1]


def test_zero_cap_excess_at_exactly_300(monkeypatch):
    t=pd.date_range('2025-01-02 00:05',periods=2,freq=FIVE);monkeypatch.setattr(ca,'clock',lambda m:t)
    p=pd.DataFrame(dict(time=t,direction='VICNSW',notional=False,signed_cash=0.,positive_cash=0.,negative_cash=0.,metered_export_mwh=0.,unit_cash=0.,origin_price=300.,destination_price=[300.,100.],clipped=[0.,-200.],cap_difference=0.))
    s=pd.DataFrame(dict(time=t,direction='VICNSW',asset='VNI',signed_asset_aud=0.));m=pd.DataFrame(dict(time=t,asset='VNI',METEREDMWFLOW=0.,MWLOSSES=0.));b=pd.DataFrame(dict(time=t,direction='VICNSW',asset='VNI',binding=0.))
    frame,_=ca._direction(pd.Period('2025-01'),'VICNSW',p,s,m,b)
    assert frame.price_band.tolist()==['exactly 300 (neither above)']*2
    with pytest.raises(ValueError,match='signed two-leg excess'):
        ca._direction(pd.Period('2025-01'),'VICNSW',p.assign(clipped=p.clipped-1,cap_difference=1.),s,m,b)


def test_negative_residue_vintage_preserves_before_end_revision_only():
    from nemic.attribution.corridor_cases import nrm_asof
    z=pd.DataFrame(dict(SETTLEMENTDATE='2024-11-22 11:25',DIRECTIONAL_INTERCONNECTORID='NSW1_QLD1',NRM_DATETIME=['2024-11-22 11:15:26','2024-11-22 11:17:23','2024-11-22 11:26:00'],NRM_ACTIVATED_FLAG=['0','1','0'],NRMCONSTRAINT_BLOCKED_FLAG='',NEGRESIDUE_CURRENT_TI=[-522.46,-206.72,-300.]))
    result=nrm_asof(z).iloc[0]
    assert (result.direction,result.nrm_activated,result.negative_residue_ti,result.nrm_vintages_before_end)==('NSWQLD',1,-206.72,2)
    with pytest.raises(ValueError,match='Conflicting duplicate'):
        nrm_asof(pd.concat([z,z.iloc[[1]].assign(NRM_ACTIVATED_FLAG='0')]))


def test_equation_without_unit_terms_keeps_the_unattributed_change(tmp_path,monkeypatch):
    from nemic.attribution import corridor_states as states
    m=pd.Period('2025-01');p=tmp_path/'data/constraint_qni_2y/months'/str(m);p.mkdir(parents=True)
    t=pd.Timestamp('2025-01-02 12:00');key='Q|2024-01-01 00:00:00|1'
    pd.DataFrame(dict(time=[t],upper_version_key=key,upper_constraint='Q',conditional_upper=80.)).to_parquet(p/'constraint_features_5min.parquet')
    pd.DataFrame(dict(version_key=['other'],DUID=['X'],FACTOR=2.,ic_factor=1.)).to_parquet(p/'unit_sensitivities.parquet')
    s=pd.DataFrame(dict(time=[t],asset='QNI',direction='NSWQLD',onset=True,allocation_quality=True,version_key=key,rhs_change_mw=-12.,limit_contraction_mw=20.)).set_index('time')
    monkeypatch.setattr(states,'ROOT',tmp_path)
    x=states.duid_balance(s,{'slug':'qni'},1,m).iloc[0]
    assert x.measured_terms==0 and np.isnan(x.local_duid_change_mw) and x.unresolved_mw==-8.
