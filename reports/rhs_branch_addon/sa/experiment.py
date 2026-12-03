"""Evaluate conditioned SA MAXG branches against dispatch and same-clock baselines."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from collect import HERE, LEADS, RAW, SOLAR, TOL
from long_solar import light
from replay import rhs

PV_MULTIPLIER = 1 + 65 / 2228
PV_WEIGHT = .36
MAX_WEIGHT = 1.2
CAP = 'NO_OF_BLKRG_CAP_IS'
OVERRIDE = 'SA_ASEFS2_DEF_HDRESS'
PERIOD = 'PERIOD_ID_01'
CONTROLLED = 'SA_SAPN_CONTRL_PV'
ENTERED = 'SA_ASEFS2'
GATES = [CAP, 'day_gate', 'metro_gate', OVERRIDE, PERIOD]
SCENARIO_FIELDS = [*GATES, ENTERED, CONTROLLED, 'linear_base', 'state_max', 'metro_max']
BYPASS = 'capacitor bypass'


@dataclass(frozen=True)
class Projection:
    entered_pv: float
    low_pv: float
    high_pv: float
    last_published: pd.Timestamp


def projection(readings, slot, origin):
    same_clock = readings.end.dt.time.eq(slot.time())
    eligible = readings.issue.lt(origin) & readings.modified.lt(origin) & readings.end.lt(origin)
    hist = readings.loc[same_clock & eligible].sort_values('end').tail(14)
    if len(hist) < 14:
        raise ValueError(f'Insufficient rooftop observations for {slot} at {origin}')
    historical_light = light(hist.end)
    delivery_light, = light([slot])
    adjusted = hist.actual.to_numpy()
    if delivery_light >= .08 and historical_light.min() >= .08:
        adjusted = adjusted / historical_light * delivery_light
    low, point, high = np.quantile(adjusted, [.1, .5, .9])
    return Projection(float(point), float(low), float(high), max(hist.issue.max(), hist.modified.max()))


def override_active(values):
    return values[OVERRIDE] < 10000 and values[OVERRIDE] * values[PERIOD] > 0


def branch_margin(values, dpv):
    return ((MAX_WEIGHT * values['metro_max'] + PV_WEIGHT * dpv)
            * values['day_gate'] * values['metro_gate'] - MAX_WEIGHT * values['state_max'])


def exact_path(values):
    value, branch, dpv = rhs(values)
    return {'rhs': value, 'branch': branch, 'override_active': override_active(values),
            'margin_mw': branch_margin(values, dpv), 'caps': values[CAP], 'dpv': dpv}


def mean_before_formula(paths):
    return rhs({key: sum(path[key] for path in paths) / len(paths) for key in SCENARIO_FIELDS})[0]


def observed_cases():
    cases = pd.read_csv(HERE / 'transition_replays.csv', parse_dates=['end'])
    exact = pd.DataFrame(exact_path(row) for row in cases.to_dict('records'))
    assert cases.published_rhs.sub(exact.rhs).abs().max() < TOL
    assert cases.active_branch.eq(exact.branch).all()
    assert cases.marginal.eq(0).all()
    cases['outer_margin_mw'] = exact.margin_mw
    cases['override_active'] = exact.override_active
    month_file = RAW / 'month_screen.csv'
    if month_file.exists():
        monthly = pd.read_csv(month_file, parse_dates=['end']).set_index('end')
        cases['mms_rhs'] = cases.end.map(monthly.mms_rhs)
        assert cases.mms_rhs.notna().all() and cases.published_rhs.sub(cases.mms_rhs).abs().max() < TOL
    shifts = cases.groupby('window').shift()
    is_switch = shifts.active_branch.notna() & cases.active_branch.ne(shifts.active_branch)
    transitions = cases.loc[is_switch, ['window', 'end', 'active_branch', 'published_rhs', CAP, 'day_gate', 'metro_gate',
                                        'state_max', 'metro_max', 'state_max_winner', 'metro_max_winner',
                                        'day_flag_positive_inputs', 'dpv', 'outer_margin_mw', 'override_active']].copy()
    for key in transitions.columns.difference(['window']):
        transitions['prior_' + key] = shifts.loc[is_switch, key]
    transitions['rhs_jump_mw'] = transitions.published_rhs - transitions.prior_published_rhs
    return cases, transitions


def conditional_scores(cases):
    anchors = pd.read_csv(HERE / 'transition_anchors.csv', parse_dates=['end', 'delivery_end', 'member_time', 'publication_cycle', 'origin'])
    assert set(anchors.lead_days) == set(LEADS)
    assert len(anchors) == 3 * len(LEADS) * 12
    assert anchors.member_time.lt(anchors.origin).all() and anchors.publication_cycle.lt(anchors.origin).all()
    assert anchors.end.lt(anchors.origin).all()
    actual = cases.set_index(['window', 'end'], verify_integrity=True)
    rooftop = pd.read_csv(SOLAR / 'original_sa_readings.csv', parse_dates=['end', 'issue', 'modified'])
    rows = []
    cache = {}
    for row in anchors.to_dict('records'):
        delivery = row['delivery_end']
        window = row['window']
        origin = row['origin']
        real = actual.loc[(window, delivery)]
        slot = delivery.ceil('30min')
        if (slot, origin) not in cache:
            cache[(slot, origin)] = projection(rooftop, slot, origin)
        solar = cache[(slot, origin)]
        as_of = dict(row, **{ENTERED: solar.entered_pv})
        projected = exact_path(as_of)
        pv_endpoints = [exact_path(dict(as_of, **{ENTERED: value})) for value in (solar.low_pv, solar.high_pv)]
        two_cap_path = dict(as_of, **{CAP: 2})
        one_cap_path = dict(as_of, **{CAP: 1})
        both_online = exact_path(two_cap_path)
        one_online = exact_path(one_cap_path)
        cap_oracle = exact_path(dict(as_of, **{CAP: real[CAP]}))
        gate_oracle = exact_path(dict(as_of, **{gate: real[gate] for gate in GATES}))
        prior_elsewhere_oracle = exact_path(dict(real, **{ENTERED: solar.entered_pv}))
        routes = {
            'as_of_carry': (row['published_rhs'], row['active_branch'], 'as_of_proxy'),
            'as_of_geometry_pv': (projected['rhs'], projected['branch'], 'as_of_proxy'),
            'oracle_caps': (cap_oracle['rhs'], cap_oracle['branch'], 'delivery_oracle'),
            'oracle_discrete_gates': (gate_oracle['rhs'], gate_oracle['branch'], 'delivery_oracle'),
            'oracle_all_except_entered_pv': (prior_elsewhere_oracle['rhs'], prior_elsewhere_oracle['branch'], 'delivery_oracle'),
            'exact_delivery_replay': (real.calculated_rhs, real.active_branch, 'delivery_exact'),
        }
        keys = dict(window=window, origin=origin, lead_days=row['lead_days'], end=delivery, slot=slot,
                    anchor_end=row['end'], member_time=row['member_time'], publication_cycle=row['publication_cycle'],
                    last_pv_publication=solar.last_published, actual_rhs=real.published_rhs, actual_branch=real.active_branch,
                    actual_caps=real[CAP], actual_marginal=real.marginal, forecast_pv=solar.entered_pv,
                    lower_forecast_pv=solar.low_pv, upper_forecast_pv=solar.high_pv,
                    lower_pv_rhs=min(path['rhs'] for path in pv_endpoints), upper_pv_rhs=max(path['rhs'] for path in pv_endpoints),
                    low_pv_branch=pv_endpoints[0]['branch'], high_pv_branch=pv_endpoints[1]['branch'],
                    two_caps_rhs=both_online['rhs'], two_caps_branch=both_online['branch'], one_cap_rhs=one_online['rhs'],
                    naive_mean_cap_input_rhs=mean_before_formula([two_cap_path, one_cap_path]),
                    illustrative_mean_cap_path_rhs=(both_online['rhs'] + one_online['rhs']) / 2)
        for method, (value, branch, availability) in routes.items():
            rows.append(dict(**keys, method=method, availability=availability, forecast_rhs=value, predicted_branch=branch))
    result = pd.DataFrame(rows).sort_values(['window', 'lead_days', 'method', 'end'])
    result['error'] = result.forecast_rhs - result.actual_rhs
    result['actual_switch'] = result.groupby(['window', 'lead_days', 'method']).actual_branch.shift().ne(result.actual_branch)
    result['predicted_switch'] = result.groupby(['window', 'lead_days', 'method']).predicted_branch.shift().ne(result.predicted_branch)
    starts = result.groupby(['window', 'lead_days', 'method']).cumcount().eq(0)
    result.loc[starts, ['actual_switch', 'predicted_switch']] = False
    return result, anchors


def summarize(group):
    blocks = group.groupby('slot').agg(n=('end', 'nunique'), error=('error', 'mean'))
    blocks = blocks[blocks.n == 6]
    actual_bypass = group.actual_branch.eq(BYPASS)
    predicted_bypass = group.predicted_branch.eq(BYPASS)
    switch_hit = int((group.actual_switch & group.predicted_switch & group.actual_branch.eq(group.predicted_branch)).sum())
    return pd.Series(dict(native_rows=len(group), halfhours=len(blocks), halfhour_mae_mw=blocks.error.abs().mean(),
                          five_minute_mae_mw=group.error.abs().mean(), five_minute_p95_mw=group.error.abs().quantile(.95),
                          five_minute_bias_mw=group.error.mean(), branch_hits=int(group.predicted_branch.eq(group.actual_branch).sum()),
                          bypass_hits=int((actual_bypass & predicted_bypass).sum()), bypass_false=int((~actual_bypass & predicted_bypass).sum()),
                          bypass_missed=int((actual_bypass & ~predicted_bypass).sum()), actual_switches=int(group.actual_switch.sum()),
                          predicted_switches=int(group.predicted_switch.sum()), exact_switch_hits=switch_hit))


def forced_pairs(row):
    ordinary = dict(row, **{CAP: 2, OVERRIDE: 10000, PERIOD: 1, 'day_gate': 1, 'metro_gate': 1})
    bypass = dict(ordinary, **{CAP: 1})
    override = dict(ordinary, **{OVERRIDE: 500})
    disabled = dict(ordinary, day_gate=0, metro_gate=0)
    pairs = {
        'capacitor_2_to_1': (ordinary, bypass),
        'override_10000_to_500': (ordinary, override),
        'override_positive_period_to_zero': (override, dict(override, **{PERIOD: 0})),
        'day_and_metro_off': (ordinary, disabled),
        'simultaneous_capacitor_override_and_metro_off': (ordinary, dict(bypass, **{OVERRIDE: 500, 'metro_gate': 0, 'day_gate': 0})),
    }
    crossing_pv = ((MAX_WEIGHT * (ordinary['state_max'] - ordinary['metro_max']) / PV_WEIGHT) - ordinary[CONTROLLED]) / PV_MULTIPLIER
    if crossing_pv >= 1:
        low = dict(ordinary, **{ENTERED: crossing_pv - 1})
        high = dict(ordinary, **{ENTERED: crossing_pv + 1})
        pairs['ordinary_pv_switch_endpoints'] = (low, high)
    return pairs


def forced_scores(anchors):
    rows = []
    for row in anchors.to_dict('records'):
        for mechanism, paths in forced_pairs(row).items():
            left, right = map(exact_path, paths)
            expected = (left['rhs'] + right['rhs']) / 2
            naive = mean_before_formula(paths)
            rows.append(dict(lead_days=row['lead_days'], window=row['window'], anchor_end=row['end'], mechanism=mechanism,
                             left_rhs=left['rhs'], right_rhs=right['rhs'], left_branch=left['branch'], right_branch=right['branch'],
                             left_override=left['override_active'], right_override=right['override_active'],
                             left_entered_pv=paths[0][ENTERED], right_entered_pv=paths[1][ENTERED],
                             left_margin=left['margin_mw'], right_margin=right['margin_mw'],
                             hypothetical_equal_weight_rhs=expected, mean_inputs_rhs=naive, mean_input_error=naive - expected,
                             prior_published_rhs=row['published_rhs'], right_change=right['rhs'] - left['rhs']))
    return pd.DataFrame(rows)


def timing_scores(native):
    points = native[native.method.eq('as_of_geometry_pv') & native.window.str.startswith('late_bypass')]
    runs = []
    for _, window in points.groupby(['window', 'lead_days']):
        observed_bypass = window.actual_branch.eq(BYPASS)
        start, = window.loc[observed_bypass.ne(observed_bypass.shift()) & window.end.ne(window.end.min()), 'end']
        entry = window.window.iloc[0] == 'late_bypass_on'
        for offset in [-15, -5, 0, 5, 15]:
            path = window.copy()
            at_or_after = path.end.ge(start + pd.Timedelta(minutes=offset))
            bypass = at_or_after if entry else ~at_or_after
            path['predicted_branch'] = path.two_caps_branch.where(~bypass, BYPASS)
            path['forecast_rhs'] = path.two_caps_rhs.where(~bypass, path.one_cap_rhs)
            path['error'] = path.forecast_rhs - path.actual_rhs
            path['assumed_switch_timing_error_minutes'] = offset
            path['predicted_switch'] = path.predicted_branch.ne(path.predicted_branch.shift()) & path.end.ne(path.end.min())
            runs.append(path)
    all_runs = pd.concat(runs, ignore_index=True)
    return all_runs.groupby(['window', 'lead_days', 'assumed_switch_timing_error_minutes']).apply(summarize, include_groups=False)


def scenario_diagnostics(native):
    paths = native[native.method.eq('as_of_geometry_pv')].copy()
    paths['actual_bypass'] = paths.actual_branch.eq(BYPASS)
    paths['pv_endpoints_include_actual_branch'] = paths.actual_branch.eq(paths.low_pv_branch) | paths.actual_branch.eq(paths.high_pv_branch)
    paths['cap_paths_include_actual_branch'] = paths.actual_branch.eq(paths.two_caps_branch) | paths.actual_bypass
    values = ['two_caps_rhs', 'one_cap_rhs', 'naive_mean_cap_input_rhs', 'illustrative_mean_cap_path_rhs']
    paths[values] = paths[values].subtract(paths.actual_rhs, axis=0).abs()
    return paths.groupby(['lead_days', 'actual_bypass']).agg(
        n=('end', 'size'), pv_endpoint_branch_hits=('pv_endpoints_include_actual_branch', 'sum'),
        cap_path_branch_hits=('cap_paths_include_actual_branch', 'sum'),
        assumed_two_caps_mae_mw=('two_caps_rhs', 'mean'), assumed_one_cap_mae_mw=('one_cap_rhs', 'mean'),
        naive_average_inputs_mae_mw=('naive_mean_cap_input_rhs', 'mean'),
        illustrative_average_outputs_mae_mw=('illustrative_mean_cap_path_rhs', 'mean'))


def main():
    cases, transitions = observed_cases()
    transitions.to_csv(HERE / 'observed_switches.csv', index=False)
    native, anchors = conditional_scores(cases)
    native.to_csv(HERE / 'transition_paths.csv', index=False)
    native.groupby(['window', 'lead_days', 'method', 'availability']).apply(summarize, include_groups=False).to_csv(HERE / 'transition_scores.csv')
    native.groupby(['lead_days', 'method', 'availability']).apply(summarize, include_groups=False).to_csv(HERE / 'pooled_scores.csv')
    timing_scores(native).to_csv(HERE / 'switch_timing_scores.csv')
    scenario_diagnostics(native).to_csv(HERE / 'scenario_diagnostics.csv')
    forced = forced_scores(anchors)
    forced.groupby(['lead_days', 'mechanism']).agg(
        pairs=('right_change', 'size'), mean_change_mw=('right_change', 'mean'), min_change_mw=('right_change', 'min'),
        max_change_mw=('right_change', 'max'), mae_mean_inputs_mw=('mean_input_error', lambda e: e.abs().mean()),
        max_abs_mean_input_error_mw=('mean_input_error', lambda e: e.abs().max()),
    ).to_csv(HERE / 'forced_scores.csv')
    forced.groupby(['lead_days', 'mechanism']).head(1).to_csv(HERE / 'forced_examples.csv', index=False)
    print(f'{len(cases)} exact additional dispatch cases, {len(transitions)} observed outer branch changes, {len(anchors)} pre-origin anchors')


if __name__ == '__main__':
    main()
