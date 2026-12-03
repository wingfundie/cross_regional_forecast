"""Check observable branch boundaries and precedence against hand-derived values."""

import pandas as pd
import pytest

from experiment import conditional_scores, exact_path, forced_pairs, mean_before_formula, observed_cases, projection


@pytest.fixture
def values():
    return {
        'NO_OF_BLKRG_CAP_IS': 2,
        'day_gate': 1,
        'metro_gate': 1,
        'SA_ASEFS2_DEF_HDRESS': 10000,
        'PERIOD_ID_01': 1,
        'SA_SAPN_CONTRL_PV': 0,
        'SA_ASEFS2': 0,
        'linear_base': 1000,
        'state_max': 220,
        'metro_max': 100,
    }


def test_ordinary_max_uses_state_at_tie_and_switches_above(values):
    tie = exact_path(dict(values, SA_SAPN_CONTRL_PV=400))
    assert tie['rhs'] == pytest.approx(736)
    assert tie['branch'] == 'state'
    above = exact_path(dict(values, SA_SAPN_CONTRL_PV=401))
    assert above['rhs'] == pytest.approx(735.64)
    assert above['branch'] == 'metro'
    below, above = map(exact_path, forced_pairs(values)['ordinary_pv_switch_endpoints'])
    assert below['branch'] == 'state' and above['branch'] == 'metro'
    assert below['rhs'] - above['rhs'] == pytest.approx(.370502692998)


def test_override_period_and_capacitor_precedence(values):
    override = dict(values, SA_ASEFS2_DEF_HDRESS=500)
    assert exact_path(override)['rhs'] == pytest.approx(700)
    assert exact_path(dict(override, PERIOD_ID_01=0))['rhs'] == pytest.approx(736)
    assert exact_path(dict(override, metro_gate=0, day_gate=0))['rhs'] == pytest.approx(736)
    bypass = exact_path(dict(override, NO_OF_BLKRG_CAP_IS=1, metro_gate=0, day_gate=0))
    assert bypass['rhs'] == 10000
    assert bypass['override_active']
    assert bypass['branch'] == 'capacitor bypass'


def test_each_path_evaluated_before_averaging(values):
    pair = (values, dict(values, NO_OF_BLKRG_CAP_IS=1))
    conditional_values = [exact_path(path)['rhs'] for path in pair]
    assert conditional_values == [736, 10000]
    assert sum(conditional_values) / 2 == 5368
    assert mean_before_formula(pair) == 736


def test_rooftop_projection_rejects_late_issue_or_archive_time():
    ends = pd.Series(pd.date_range('2026-01-01 00:00', periods=16, freq='D'))
    original = pd.DataFrame({'end': ends, 'actual': [10] * 14 + [5000, 5000],
                             'issue': ends + pd.Timedelta(minutes=25), 'modified': ends + pd.Timedelta(minutes=30)})
    origin = pd.Timestamp('2026-01-20')
    original.loc[14, 'issue'] = origin
    original.loc[15, 'modified'] = origin
    result = projection(original, pd.Timestamp('2026-02-20'), origin)
    assert result.entered_pv == 10
    assert result.last_published == pd.Timestamp('2026-01-14 00:30')
    with pytest.raises(ValueError):
        projection(original.iloc[1:], pd.Timestamp('2026-02-20'), origin)


def test_real_switch_rows_remain_matched_at_all_five_leads():
    cases, switches = observed_cases()
    assert len(switches) == 7
    early = switches[switches.window.eq('early_bypass_on')].iloc[0]
    assert early.rhs_jump_mw == pytest.approx(9133.987489)
    assert early.NO_OF_BLKRG_CAP_IS == 1 and early.prior_NO_OF_BLKRG_CAP_IS == 2
    native, _ = conditional_scores(cases)
    pv = native[native.method.eq('as_of_geometry_pv')]
    assert pv.groupby('lead_days').size().to_dict() == {8: 36, 10: 36, 21: 36, 42: 36, 56: 36}
    assert not pv.predicted_branch.eq('capacitor bypass').any()
    retrospective = native[native.method.eq('oracle_caps')]
    actual_bypass = retrospective.actual_branch.eq('capacitor bypass')
    assert actual_bypass.sum() == 70
    assert actual_bypass.eq(retrospective.predicted_branch.eq('capacitor bypass')).all()
