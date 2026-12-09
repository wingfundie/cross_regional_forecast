"""Only synthetic hours. The inference module must not open study artifacts."""
import numpy as np
import pandas as pd
import pytest

from nemic.attribution.corridor_inference import (
    BASE, GAS, Cohort, Contrast, _arms, _bh, _controls, _cuts, _summary, infer,
)


def hours(n=85, start='2024-09-01', split='discovery', asset='QNI', direction='QLDNSW'):
    t = pd.date_range(start, periods=n, freq='D') + pd.Timedelta(hours=18)
    cheap = np.arange(n) % 2 == 0
    x = pd.DataFrame(dict(time=t, day=t.normalize(), gas_day=t.normalize(), hour=18, season='spring',
                          block='evening', weekend=t.weekday >= 5, split=split, asset=asset, direction=direction,
                          gas_basis=np.where(cheap, -1., 1.), eligible_starts=10, onsets=cheap.astype(int),
                          incidence=cheap.astype(float) / 10, known=12, coverage_day=True, high_quality=True,
                          binding_min=cheap.astype(float)*5, pre_topology='no linked actual-outage record',
                          flow_growth_mw=np.where(cheap, 15., 0.), s_change_output_gas=0., spread=100.))
    for c in BASE:
        x[c] = 5.
    return x


def test_covered_at_risk_matches_do_not_cross_strata_and_ties_are_earliest():
    x = hours(100); arm = np.zeros(len(x), bool); i = 50; arm[i] = True
    controls = ~arm.copy(); x.loc[20, 'coverage_day'] = False; x.loc[21, 'known'] = 11
    x.loc[22, 'eligible_starts'] = 0; x.loc[23, 'pre_topology'] = 'linked outage'; x.loc[24, 'season'] = 'summer'
    x.loc[25, 'pre_headroom'] = np.nan; c = Cohort(x)
    a, k, _, _ = c.match(arm, controls, BASE, {}, [], GAS)
    expected = [j for j in range(len(x)) if 0 < abs(j-i) <= 35 and x.weekend[j] == x.weekend[i]
                and j not in (20,21,22,23,24,25)][:5]
    assert a.tolist() == [i] and k[0].tolist() == expected
    # The observed exposure, post-hour outcomes and contemporaneous headroom cannot move neighbours.
    x['origin_price'] = np.arange(len(x))*1000; x['flow'] = -x.origin_price
    x.loc[expected, 'gas_basis'] = 123.; x['headroom'] = x.flow
    a2, k2, _, _ = Cohort(x).match(arm, controls, BASE, {}, [], GAS)
    np.testing.assert_array_equal(k, k2); np.testing.assert_array_equal(a, a2)


def test_frozen_tail_thresholds_and_exclusion_of_pressure_components():
    x = hours(10); x['s_solar_available'] = np.arange(10.); x['block'] = 'midday'
    y = x.iloc[:3].assign(split='replication', s_solar_available=[1., 4., 8.]); both = pd.concat([x, y], ignore_index=True)
    c = Contrast('s_solar_available', block='midday'); cuts = _cuts(both, c)
    assert cuts.iloc[0].p20 == pytest.approx(1.8) and cuts.iloc[0].p80 == pytest.approx(7.2)
    high, low = _arms(y, c, cuts); assert high.tolist() == [False,False,True] and low.tolist() == [True,False,False]
    assert 'pre_s_vre_available' not in _controls('s_inland_solar_available')
    assert 'pre_d_thermal_available' not in _controls('d_coal_loss')
    assert {'pre_d_demand','pre_d_vre_available'} <= set(_controls('d_residual_ramp'))
    assert not _arms(y, c, cuts.assign(p80=cuts.p20))[0].any()


def test_block_bootstrap_accounts_for_reused_controls_and_influential_week():
    x = hours(42, start='2024-09-02'); x['incidence'] = .1
    x.loc[:6,'incidence'] = .9; x.loc[14:20,'incidence'] = 0.
    a = np.r_[np.arange(7), np.arange(14,21)]; k = np.tile(np.array([35,36,-1,-1,-1]), (len(a),1))
    # With all controls in one calendar week, too many resamples lose an entire arm.
    z = _summary(x, a, k, 'incidence'); assert np.isnan(z['ci_low']) and z['leave_week_reversals'] == 1
    k = np.tile([7,14,21,28,35], (len(a),1)); z = _summary(x, a, k, 'incidence')
    # Calendar blocks, not a separate independent resampling of repeated control hours.
    assert z['weeks_tested'] == 6 and z['effect'] == pytest.approx(.45-.08)
    assert z['effect'] == _summary(x, a, k, 'incidence')['effect']


def test_bh_family_excludes_untested_but_not_weak_tests():
    q = _bh([.026,.04,np.nan,.001,.95]); np.testing.assert_allclose(q, [.052,.04*4/3,np.nan,.004,.95], equal_nan=True)


def test_replicated_incidence_without_dispatch_is_not_a_gas_mechanism():
    x = pd.concat([hours(), hours(start='2025-09-01', split='replication')], ignore_index=True)
    sib = x.assign(asset='Directlink', incidence=0., onsets=0, binding_min=0., flow_growth_mw=-2.)
    result = infer(pd.concat([x, sib], ignore_index=True)); raw = result['corridor_primary']
    r = raw.query("asset=='QNI' and direction=='QLDNSW' and split=='replication'").iloc[0]
    assert r.replicated and r.effect == pytest.approx(.1)
    assert r.mechanism_status == 'no positive gas dispatch response'
    assert r.control_days >= 20 and r.exposed_days >= 20
    s = result['corridor_secondary'].query("asset=='QNI' and direction=='QLDNSW' and split=='replication'")
    assert s.query("mode=='slope'").iloc[0].effect == pytest.approx(-.05)
    assert s.query("mode=='low'").iloc[0].effect == pytest.approx(.1)
    f = result['corridor_falsification'].query("asset=='QNI' and split=='replication'")
    assert f.query("endpoint=='sibling_incidence'").iloc[0].effect == 0.
    assert f.query("check=='plus_7d' and endpoint=='gas_basis'").iloc[0].effect == -2.
    assert set(raw.query("asset=='Basslink'").status) == {'untestable'}


def test_missing_coverage_cannot_be_borrowed_from_another_split():
    d = hours(34); r = hours(34, start='2025-09-01', split='replication'); r.loc[r.gas_basis >= 0, 'coverage_day'] = False
    x = infer(pd.concat([d,r], ignore_index=True))['corridor_primary']; z = x.query("asset=='QNI' and direction=='QLDNSW' and split=='replication'").iloc[0]
    assert z.status == 'untestable' and z.matched_hours == 0 and not z.replicated and np.isnan(z.effect)
    with pytest.raises(ValueError, match='Duplicate'):
        infer(pd.concat([d, d.iloc[[0]]], ignore_index=True))


def test_topology_comparison_varies_outage_at_like_pressure_and_reports_version_sensitivity():
    x = hours(); documented = np.arange(len(x)) % 4 < 2
    x.loc[documented, 'pre_topology'] = 'linked set A'
    x.loc[documented, 'incidence'] += .2
    x.loc[x.gas_basis.ge(0), 'high_quality'] = False
    x['rbp_pre_linepack_warning'] = np.where(np.arange(len(x)) % 3, 1., 0.)
    result = infer(x); s = result['corridor_secondary'].query("asset=='QNI' and direction=='QLDNSW' and split=='discovery'")
    assert s.query("mode=='topology'").iloc[0].effect == pytest.approx(.2)
    assert s.query("exposure=='rbp_pre_linepack_warning'").iloc[0].day_clock == 'gas_day'
    p = result['corridor_primary'].query("asset=='QNI' and direction=='QLDNSW' and split=='discovery'").iloc[0]
    assert p.high_quality_hours == 0 and np.isnan(p.high_quality_effect)


def test_duration_comparison_censors_unobserved_history():
    x = hours(6); x['time'] = pd.date_range('2024-09-01 12:00', periods=6, freq='h')
    x['d_residual'] = [1., 9., 9., 9., 9., 9.]; spec = Contrast('d_residual', 'duration')
    cuts = pd.DataFrame({'season':['spring'], 'block':['evening'], 'p20':[2.], 'p80':[8.]}).set_index(['season','block'])
    fourth, first = _arms(x, spec, cuts)
    assert np.flatnonzero(fourth).tolist() == [4] and np.flatnonzero(first).tolist() == [1]
    interrupted = x.drop(2); assert not _arms(interrupted, spec, cuts)[0].any()
