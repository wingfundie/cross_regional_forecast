"""Frozen hourly contrasts. No acquisition, interval reconstruction or report I/O.

The estimand gives each matched exposure hour weight one, split equally among its
controls. Uncertainty is conditional on those matches. Resample whole calendar
weeks in both arms together, retaining control reuse and the gas-day clock.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Contrast:
    exposure: str
    mode: str = 'tails'
    block: str | None = None
    response: str | None = None


GAS = Contrast('gas_basis', 'negative', 'evening', 's_change_output_gas')
SOLAR = Contrast('s_solar_available', block='midday', response='s_change_solar')
WIND = Contrast('s_wind_available', response='s_change_wind')
PRIMARY = {
    ('QNI', 'QLDNSW'): GAS, ('Directlink', 'QLDNSW'): GAS,
    ('QNI', 'NSWQLD'): SOLAR, ('Directlink', 'NSWQLD'): SOLAR,
    ('VNI', 'NSWVIC'): SOLAR,
    ('VNI', 'VICNSW'): Contrast('d_residual_ramp', response='s_change_coal_hydro'),
    ('Heywood', 'VICSA'): Contrast('d_residual_ramp', response='s_change_dispatch'),
    ('Heywood', 'SAVIC'): WIND, ('Murraylink', 'SAVIC'): WIND,
    ('Murraylink', 'VICSA'): Contrast('s_inland_solar_available', block='midday'),
    ('Basslink', 'TASVIC'): Contrast('d_residual_ramp', response='s_change_output_hydro'),
    ('Basslink', 'VICTAS'): SOLAR,
}
SIBLING = {'QNI': 'Directlink', 'Directlink': 'QNI', 'Heywood': 'Murraylink', 'Murraylink': 'Heywood'}
BASE = tuple(f'pre_{s}_{c}' for s in 'sd' for c in ('demand', 'vre_available', 'thermal_available', 'other_imports')) + ('pre_headroom',)
NO_RECORD = 'no linked actual-outage record'
ARM_LABEL = {'tails': 'discovery P80 and above vs P20 and below', 'low': 'discovery P20 and below vs P80 and above',
             'negative': 'negative vs nonnegative basis', 'flag': 'published red/amber vs green',
             'duration': 'fourth vs first consecutive completed high destination-residual hour (discovery P80)',
             'topology': 'documented linked outage vs no linked actual-outage record at matched pressure',
             'slope': 'continuous increase, first differences among all matched hours'}
SPLITS = ('discovery', 'replication')
PATH = ('incidence', 'binding_min', 'flow', 'limit', 'headroom', 'flow_growth_mw', 'limit_contraction_mw',
        'origin_price', 'destination_price', 'spread', 'positive_cash', 'negative_cash', 's_gas_price', 'd_gas_price',
        'gas_basis', 's_participating_gas', 's_change_coal_hydro', 's_change_dispatch',
        'lng_demand_tj', 'iona_supply_tj') + tuple(
    f'{s}_{c}' for s in 'sd' for c in ('demand', 'residual', 'wind_available', 'solar_available', 'available_coal',
    'available_gas', 'wind', 'solar', 'output_gas', 'output_coal', 'output_hydro', 'output_battery',
    'undispatched_available_mw', 'change_output_gas', 'change_output_coal', 'change_output_hydro',
    'change_output_battery', 'change_solar', 'change_wind'))

def _unit(column):
    c = column.removeprefix('sibling_')
    if c in ('gas_basis', 's_gas_price', 'd_gas_price'): return 'A$/GJ'
    if c.endswith('_price') or c == 'spread': return 'A$/MWh'
    if c.endswith('_cash'): return 'A$ per outcome hour'
    if c.endswith('_mwh'): return 'MWh'
    if c.endswith('_gwh'): return 'GWh'
    if c.endswith('_tj'): return 'TJ'
    if c.endswith('_tj_day'): return 'TJ/day'
    if c.endswith('_warning'): return 'red/amber flag (0/1)'
    if c.endswith('_temperature'): return 'degrees C'
    if 'participating_gas' in c: return 'units online'
    if c == 'incidence': return 'incidence fraction'
    if c == 'binding_min': return 'minutes per outcome hour'
    return 'MW'


@lru_cache(maxsize=64)
def _draws(n):
    return np.random.default_rng(17).multinomial(n, np.full(n, 1/n), size=1000).astype(float)



def _controls(exposure):
    # The pre-ramp levels explicitly remain in the demand-ramp design. Neither
    # contemporaneous ramp constituents nor post-exposure MW enter the distance.
    omit = {exposure}
    for s in 'sd':
        if (exposure in {f'{s}_solar_available', f'{s}_inland_solar_available', f'{s}_wind_available'}
                or exposure.startswith('weather_gap_')):
            omit.add(f'pre_{s}_vre_available')
        if exposure in (f'{s}_available_coal', f'{s}_coal_loss', f'{s}_available_gas'):
            omit.add(f'pre_{s}_thermal_available')
    return [c for c in BASE if c not in omit]


def _secondary(asset, direction, primary):
    """Diagnostics are fixed by geography, never selected on replication effects."""
    yield 'documented_topology', Contrast(primary.exposure, 'topology', primary.block)
    if primary == GAS:
        yield 'gas_continuous_per_dollar', Contrast('gas_basis', 'slope', 'evening')
        yield 'gas_bottom_vs_top_quintile', Contrast('gas_basis', 'low', 'evening')
    if 'QLD' in direction:
        yield 'pre_gasday_lng_nomination', Contrast('pre_gasday_lng_nomination_tj')
        for product in ('rbp_pre_mdq_tj_day', 'rbp_pre_linepack_warning'):
            yield product, Contrast(product, 'flag' if product.endswith('warning') else 'tails')
    if 'NSW' in direction:
        for product in ('msp_pre_mdq_tj_day', 'msp_pre_linepack_warning'):
            yield product, Contrast(product, 'flag' if product.endswith('warning') else 'tails')
    if any(r in direction for r in ('SA', 'VIC', 'NSW')):
        yield 'prior_southern_gas_inventory', Contrast('iona_inventory_tj')
    for side in 'sd':
        for c in ('coal_loss', 'available_gas', 'wind_available', 'solar_available', 'battery_prior4_mwh',
                  'reported_storage_mwh', 'residual_ramp', 'temperature', 'other_imports'):
            name = ('pre_' if c == 'other_imports' else '') + f'{side}_{c}'
            if name != primary.exposure:
                yield name, Contrast(name)
        if (side == 's' and direction.startswith(('SA', 'TAS'))) or (side == 'd' and direction.endswith(('SA', 'TAS'))):
            for c in ('raise6_local_req', 'lower6_local_req', 'raise6_enabled', 'lower6_enabled',
                      'raise6_available', 'lower6_available', 'rooftop'):
                yield f'{side}_{c}', Contrast(f'{side}_{c}')
    for minutes in (60, 180):
        yield f'weather_gap_{minutes}m', Contrast(f'weather_gap_{minutes}m')
    yield 'duration_fourth_vs_first', Contrast('d_residual', 'duration')
    if asset == 'Basslink':
        yield 'prior_hydro_storage', Contrast('prior_storage_gwh')
    if asset in ('Heywood', 'Murraylink'):
        yield 'ufls_relay_load', Contrast('verified_ufls_relay_mw')
    for name in ('deliverable_offer_depth', 'coherent_forecast_revision', 'weather_gap_30m'):
        yield name, Contrast(name)


def _derived(x):
    x = x.sort_values('time').reset_index(drop=True)
    for col, parts in [('s_change_coal_hydro', ('s_change_output_coal', 's_change_output_hydro')),
                       ('s_change_dispatch', ('s_change_output_coal', 's_change_output_hydro', 's_change_output_gas'))]:
        if all(c in x for c in parts):
            x[col] = x[list(parts)].sum(axis=1, min_count=len(parts))
    # Hold fundamentals from before the four-hour history in the duration test.
    if 'd_residual' in x:
        coord = pd.MultiIndex.from_arrays([x.split, x.time-pd.Timedelta(hours=4)])
        fields = [c for c in BASE if c in x]
        past = x[fields].set_axis(pd.MultiIndex.from_frame(x[['split','time']])).reindex(coord)
        x = pd.concat([x, past.set_axis(x.index).add_prefix('before4_')], axis=1)
    # Geographic divergence in *changes*, not temperatures assumed to change a rating.
    if {'s_wind_available', 'd_wind_available'} <= set(x):
        gap = (x.s_wind_available - x.d_wind_available).set_axis(x.time)
        for minutes in (60, 180):
            shifted = x.time - pd.Timedelta(minutes=minutes)
            same = x.split.set_axis(x.time).reindex(shifted).to_numpy() == x.split.to_numpy()
            x[f'weather_gap_{minutes}m'] = np.where(same, gap.to_numpy() - gap.reindex(shifted).to_numpy(), np.nan)
    return x


def _number(x, name):
    return x[name].to_numpy(dtype=float, na_value=np.nan) if name in x else np.full(len(x), np.nan)


def _arms(x, c, thresholds):
    v = _number(x, c.exposure)
    both = np.isfinite(v)
    if c.block:
        both &= x.block.eq(c.block).to_numpy(dtype=bool, na_value=False)
    if c.mode == 'topology':
        documented = (x.pre_topology.notna() & ~x.pre_topology.eq(NO_RECORD)).to_numpy(dtype=bool, na_value=False)
        return both & documented, both & x.pre_topology.eq(NO_RECORD).to_numpy(dtype=bool, na_value=False)
    if c.mode == 'negative':
        return both & (v < 0), both & (v >= 0)
    if c.mode == 'flag':
        return both & (v == 1), both & (v == 0)
    if c.mode == 'slope':
        return both, both
    keys = pd.MultiIndex.from_frame(x[['season', 'block']]); cuts = thresholds.reindex(keys)
    lo, hi = cuts.p20.to_numpy(), cuts.p80.to_numpy()
    if c.mode == 'duration':
        usable = both & (hi > lo) & x.coverage_day.eq(True).to_numpy(dtype=bool, na_value=False)
        state = pd.Series(np.where(usable, v >= hi, np.nan), index=pd.DatetimeIndex(x.time))
        # Require an observed non-high predecessor; missing time censors elapsed duration.
        prior = [state.reindex(state.index-pd.Timedelta(hours=h)).to_numpy() for h in range(1,5)]
        now = state.to_numpy() == 1
        return now & (prior[0]==1) & (prior[1]==1) & (prior[2]==1) & (prior[3]==0), now & (prior[0]==0)
    comparable = both & (hi > lo)
    high, low = comparable & (v >= hi), comparable & (v <= lo)
    return (low, high) if c.mode == 'low' else (high, low)


def _cuts(x, c):
    valid = x.split.eq('discovery') & x.coverage_day.eq(True)
    if c.block:
        valid &= x.block.eq(c.block)
    g = x.loc[valid, ['season', 'block', c.exposure]].dropna().groupby(['season', 'block'], observed=True)[c.exposure]
    return pd.concat([g.quantile(.2).rename('p20'), g.quantile(.8).rename('p80'), g.size().rename('discovery_hours')], axis=1)


def _scales(discovery, controls):
    """Ignore verified constants; a zero-IQR nonconstant must match exactly."""
    scales, exact = {}, []
    for col in controls:
        v = _number(discovery, col); v = v[np.isfinite(v)]
        if not v.size:
            return {}, [], f'no eligible discovery observations for matching field {col}'
        if v.min() != v.max():
            lo, hi = np.quantile(v, [.25, .75]); scale = hi - lo
            if scale:
                scales[col] = scale
            else:
                exact.append(col)
    return scales, exact, ''


class Cohort:
    """Clock-aligned, within-split neighbourhood; earlier timestamps win ties."""
    def __init__(self, x):
        self.x = x.reset_index(drop=True)
        self.t = pd.DatetimeIndex(x.time).to_numpy(dtype='datetime64[h]')
        offsets = np.r_[np.arange(-35, 0), np.arange(1, 36)].astype('timedelta64[D]')
        target = self.t[:, None] + offsets
        self.neighbours = np.searchsorted(self.t, target).astype(np.int32)
        self.covered = (x.coverage_day.eq(True) & x.known.eq(12)).to_numpy(dtype=bool, na_value=False)
        self.eligible = self.covered & (_number(x, 'eligible_starts') > 0) & np.isfinite(_number(x, 'incidence'))
        if len(x):
            np.minimum(self.neighbours, len(x)-1, out=self.neighbours)
            bad = self.t[self.neighbours] != target
            for col in ('season', 'weekend', 'hour'):
                labels = pd.factorize(x[col])[0]
                bad |= (labels[:, None] != labels[self.neighbours]) | (labels[:, None] == -1)
            self.neighbours[bad] = -1
        self.topology = pd.factorize(x.pre_topology)[0]

    def match(self, arm, other, controls, scales, exact, c, quality=False):
        x = self.x
        usable = self.eligible & (self.topology >= 0)
        for col in controls:  # missing constants must not turn unknowns into controls
            usable &= np.isfinite(_number(x, col))
        if quality:
            usable &= x.high_quality.eq(True).to_numpy(dtype=bool, na_value=False)
        a = np.flatnonzero(arm & usable); b = other & usable
        n = self.neighbours[a]; ok = (n >= 0) & b[n]
        if c.mode != 'topology':
            ok &= self.topology[a, None] == self.topology[n]
        elif c.exposure == 'gas_basis':
            v = _number(x, c.exposure); ok &= (v[a, None] < 0) == (v[n] < 0)
        for col in exact:
            v = _number(x, col); ok &= v[a, None] == v[n]
        dist = np.zeros(n.shape)
        for col, scale in scales.items():
            v = _number(x, col); dist += ((v[a, None] - v[n]) / scale)**2
        dist[~ok] = np.inf
        # Stable sort: offsets run from -35 to +35, excluding the exposure day.
        idx = np.argsort(dist, axis=1, kind='stable')[:, :5]
        k = np.take_along_axis(n, idx, axis=1)
        k[~np.take_along_axis(ok, idx, axis=1)] = -1
        has = k[:, 0] >= 0
        return a[has], k[has], arm & usable, b


def _pairs(x, a, k, column):
    """Drop the entire matched set for a missing diagnostic; no silent reweighting."""
    v = _number(x, column); valid = k >= 0
    good = np.isfinite(v[a]) & (~valid | np.isfinite(v[k])).all(axis=1)
    av = v[a[good]]; ix = k[good]; mask = valid[good]
    cv = np.where(mask, v[ix], 0.).sum(axis=1) / mask.sum(axis=1)
    return good, av, cv


def _weights(k, n):
    mask = k >= 0
    w = np.broadcast_to(1. / mask.sum(axis=1)[:, None], k.shape)
    return np.bincount(k[mask], weights=w[mask], minlength=n)


def _week_ids(dates):
    # 1970-01-05 was a Monday. Missing calendar days do not close the gap.
    days = np.asarray(dates, dtype='datetime64[D]').astype('int64')
    return (days - 4) // 7


def _summary(x, a, k, column, day='day', uncertainty=True):
    good, av, cv = _pairs(x, a, k, column)
    n = len(av)
    out = dict(endpoint=column, matched_hours=n, exposed_mean=np.nan, control_mean=np.nan,
               effect=np.nan, ci_low=np.nan, ci_high=np.nan, p_value=np.nan, leave_week_reversals=0,
               weeks_tested=0, leave_week_min=np.nan, leave_week_max=np.nan, pair_p20=np.nan, pair_p80=np.nan,
               bootstrap_valid_draws=0)
    if not n:
        return out
    effect = (av - cv).mean()
    lo, hi = np.quantile(av - cv, [.2, .8]); out.update(exposed_mean=av.mean(), control_mean=cv.mean(), effect=effect,
                                                        pair_p20=lo, pair_p80=hi)
    if not uncertainty:
        return out
    a = a[good]; k = k[good]; cw = _weights(k, len(x)); weeks = _week_ids(x[day]); v = _number(x, column)
    used = cw > 0; bins = weeks - min(weeks[a].min(), weeks[used].min()); b = bins[used]
    last = max(bins[a].max(), b.max()) + 1
    stats = np.column_stack([np.bincount(i, weights=w, minlength=last) for i, w in
                            ((bins[a], av), (bins[a], None), (b, cw[used]*v[used]), (b, cw[used]))])
    def contrast(s):
        ok = (s[:, 1] > 1e-8) & (s[:, 3] > 1e-8)
        return s[ok, 0]/s[ok, 1] - s[ok, 2]/s[ok, 3]
    active = (stats[:, 1] + stats[:, 3]) > 0
    if active.sum() < 2:
        return out
    deleted = contrast(stats.sum(axis=0) - stats[active]); out['weeks_tested'] = len(deleted)
    if len(deleted):
        out.update(leave_week_reversals=int((deleted*effect < -1e-14).sum()), leave_week_min=deleted.min(), leave_week_max=deleted.max())
    # Resample both arms jointly, including any empty weeks inside the sample.
    boot = contrast(_draws(last) @ stats); out['bootstrap_valid_draws'] = len(boot)
    if len(boot) >= 950:  # Do not base inference on draws that discard an arm.
        out['ci_low'], out['ci_high'] = np.quantile(boot, [.025, .975])
        out['p_value'] = (1 + (np.abs(boot - effect) >= abs(effect)-1e-14).sum()) / (1 + len(boot))
    return out


def _balance(x, controls, aa, bb, a, k):
    rows = []
    for col in controls:
        v = _number(x, col); v1, v0 = v[aa], v[bb]
        if not len(v1) or not len(v0):
            continue
        scale = np.sqrt((v1.var() + v0.var()) / 2)
        # If the arms are different constants their balance is not zero.
        def std(d):
            return d/scale if scale else (0. if abs(d) < 1e-12 else np.copysign(np.inf, d))
        _, av, cv = _pairs(x, a, k, col)
        rows.append(dict(control=col, unmatched_exposed=v1.mean(), unmatched_control=v0.mean(),
                         matched_exposed=av.mean() if len(av) else np.nan, matched_control=cv.mean() if len(cv) else np.nan,
                         smd_pre=std(v1.mean()-v0.mean()), smd_post=std((av-cv).mean()) if len(av) else np.nan))
    return rows


def _empty(reason):
    return dict(exposed_hours=0, eligible_exposed_hours=0, eligible_control_hours=0, matched_hours=0, match_fraction=np.nan,
                exposed_days=0, control_days=0, max_abs_smd=np.nan, effect=np.nan, ci_low=np.nan, ci_high=np.nan,
                p_value=np.nan, q_value=np.nan, status='untestable', reason=reason, replicated=False,
                mechanism_status='not established')


def _bh(values):
    p = np.asarray(values, dtype=float); q = np.full(len(p), np.nan); ix = np.flatnonzero(np.isfinite(p))
    ix = ix[np.argsort(p[ix], kind='stable')]; n = len(ix)
    if n:
        q[ix] = np.minimum(1., np.minimum.accumulate((p[ix]*n/np.arange(1, n+1))[::-1])[::-1])
    return q


def _slope(x, a, k, column):
    """Matched first-difference slope, with each exposure's total pair weight one.

    Redraw the endpoint gas-day weeks jointly. A cross-week pair requires both
    weeks in a draw; an intra-week pair is redrawn with its single shared week.
    """
    good, _, _ = _pairs(x, a, k, column); a, k = a[good], k[good]
    mask = k >= 0; i, j = np.nonzero(mask); src, dest = a[i], k[i, j]
    basis, y = _number(x, 'gas_basis'), _number(x, column)
    dx = basis[src] - basis[dest]
    weights = 1 / mask.sum(axis=1)[i]
    xy, xx = weights*dx*(y[src]-y[dest]), weights*dx*dx
    if not xx.sum():
        return np.nan, np.nan, np.nan
    effect = xy.sum()/xx.sum()
    weeks = _week_ids(x.gas_day); lo = min(weeks[src].min(), weeks[dest].min())
    u, v = weeks[src]-lo, weeks[dest]-lo; n = max(u.max(), v.max())+1
    if n < 2: return effect, np.nan, np.nan
    weights = _draws(n)
    def totals(terms):
        matrix = np.bincount(n*u+v, terms, minlength=n*n).reshape(n,n)
        diagonal = matrix.diagonal().copy()
        np.fill_diagonal(matrix, 0.)
        return np.einsum('ij,jk,ik->i', weights, matrix, weights) + weights @ diagonal
    den = totals(xx); valid = den > 0
    if valid.sum() < 950: return effect, np.nan, np.nan
    ci = np.quantile(totals(xy)[valid]/den[valid], [.025,.975])
    return effect, *ci


def _falsification(x, c, a, k, meta):
    """Compare signatures at actual exposed onsets and verified nonbinding analogues."""
    idx = pd.DatetimeIndex(x.time); v = _number(x, 'binding_min')
    actual = _number(x, 'onsets')[a] > 0
    out = []; cols = list(dict.fromkeys([c.exposure, c.response, 'flow_growth_mw', 'spread']))
    for label in ('minus_7d', 'plus_7d', 'matched_nonbinding'):
        onset = a[actual]
        if label == 'matched_nonbinding':
            comp = k[actual].copy(); comp[(comp >= 0) & (v[comp] != 0)] = -1
        else:
            shift = -7 if label == 'minus_7d' else 7
            comp = idx.get_indexer(idx[onset] + pd.Timedelta(days=shift))[:, None]
            valid = ((comp >= 0) & (v[comp] == 0) & x.coverage_day.eq(True).to_numpy()[comp]
                     & x.known.eq(12).to_numpy()[comp]); comp[~valid] = -1
        available = (comp >= 0).any(axis=1)
        for col in cols:
            if col is None or col not in x:
                continue
            good, av, cv = _pairs(x, onset[available], comp[available], col)
            out.append(dict(**meta, check=label, endpoint=col, eligible_hours=len(onset), matched_hours=len(av),
                            exposed_mean=av.mean() if len(av) else np.nan, control_mean=cv.mean() if len(cv) else np.nan,
                            effect=(av-cv).mean() if len(av) else np.nan))
    return out


def _analyse(x, spec, cohort, cuts, controls, scales, exact, issue, meta, primary, output):
    a0, b0 = _arms(x, spec, cuts)
    row = dict(**meta, **_empty(issue)); row['exposed_hours'] = int(a0.sum())
    row['source_covered_exposed_hours'] = int((a0 & cohort.covered).sum())
    row['registered_block_hours'] = len(x) if not spec.block else int(x.block.eq(spec.block).sum())
    row['observed_exposure_hours'] = int((np.isfinite(_number(x, spec.exposure)) &
                                         (True if not spec.block else x.block.eq(spec.block))).sum())
    if issue:
        return row
    a, k, aa, bb = cohort.match(a0, b0, controls, scales, exact, spec)
    gas = spec.exposure in ('gas_basis', 'pre_gasday_lng_nomination_tj', 'iona_inventory_tj') or spec.exposure.startswith(('rbp_pre_', 'msp_pre_'))
    day = 'gas_day' if gas else 'day'
    counted_days = x[day].to_numpy(); used = k[k >= 0]; n = len(a); frac = n/a0.sum() if a0.any() else np.nan
    base = _number(x, 'incidence'); obs, ctrl = base[aa], base[bb]
    row.update(matched_hours=n, match_fraction=frac, eligible_exposed_hours=int(aa.sum()), eligible_control_hours=int(bb.sum()),
               exposed_days=len(np.unique(counted_days[a])), control_days=len(np.unique(counted_days[used])),
               distinct_control_hours=len(np.unique(used)), control_uses=len(used), max_control_reuse=np.bincount(used).max() if len(used) else 0,
               unmatched_exposed_mean=obs.mean() if len(obs) else np.nan, unmatched_control_mean=ctrl.mean() if len(ctrl) else np.nan,
               unmatched_effect=obs.mean()-ctrl.mean() if len(obs) and len(ctrl) else np.nan, day_clock=day)
    row['observed_control_hours'] = int(b0.sum())
    row['covered_control_hours'] = int((b0 & cohort.covered).sum())
    if not n:
        row['reason'] = ('no measured exposure hours in the registered block' if not row['observed_exposure_hours'] else
                         'no qualifying exposure (including missing or tied discovery cutoffs)' if not a0.any() else
                         'no complete covered at-risk exposed or control hours' if not aa.any() or not bb.any() else
                         'no eligible different-day neighbour in the frozen strata/window')
        return row
    balance = _balance(x, controls, aa, bb, a, k); row['max_abs_smd'] = max((abs(v['smd_post']) for v in balance), default=np.nan)
    if primary or spec.mode == 'topology':
        output['balance'].extend(dict(**meta, **v) for v in balance)
    result = _summary(x, a, k, 'incidence', day)
    for col in ('exposed_mean','control_mean','effect','ci_low','ci_high','p_value','bootstrap_valid_draws','leave_week_reversals','weeks_tested','leave_week_min','leave_week_max'):
        row[col] = result[col]
    if spec.mode == 'slope':
        row.update(zip(('effect', 'ci_low', 'ci_high'), _slope(x, a, k, 'incidence')))
        row.update(p_value=np.nan, endpoint='incidence per A$1/GJ increase in source-minus-destination basis',
                   leave_week_reversals=np.nan, weeks_tested=np.nan, leave_week_min=np.nan, leave_week_max=np.nan)
    row.update(status='diagnostic association' if not primary else 'estimated', reason='')
    if spec.mode == 'slope' and not np.isfinite(row['effect']):
        row.update(status='untestable', reason='no within-neighbourhood basis variation')
    if not primary:
        if spec.mode in ('topology','low','slope','duration'):
            columns = (spec.exposure, 's_change_output_gas', 's_change_output_coal', 'flow', 'flow_growth_mw',
                       'limit_contraction_mw','binding_min','origin_price','destination_price','spread','positive_cash','negative_cash')
            if spec.mode == 'duration':
                columns += ('s_change_output_battery','d_change_output_battery','s_battery_prior4_mwh','d_battery_prior4_mwh')
            for col in columns:
                if col not in x or (spec.mode == 'slope' and col == spec.exposure): continue
                z = _summary(x, a, k, col, day, uncertainty=spec.mode!='slope')
                if spec.mode == 'slope':
                    z.update(zip(('effect','ci_low','ci_high'), _slope(x, a, k, col)))
                    z.update(pair_p20=np.nan, pair_p80=np.nan)
                output['pathways'].append(dict(**meta, **z))
        return row
    output['pathways'].append(dict(**meta, **result))
    for col in dict.fromkeys((*PATH, spec.exposure, spec.response)):
        if col is None or col == 'incidence' or col not in x:
            continue
        z = _summary(x, a, k, col, day); output['pathways'].append(dict(**meta, **z))
        if col == spec.response:
            row.update(response_endpoint=col, response_effect=z['effect'], response_exposed=z['exposed_mean'])
        if col == 'flow_growth_mw':
            row.update(flow_growth_effect=z['effect'], flow_growth_exposed=z['exposed_mean'])
    qa, qk, _, _ = cohort.match(a0, b0, controls, scales, exact, spec, quality=True)
    quality = _summary(x, qa, qk, 'incidence', day); row['high_quality_effect'] = quality['effect']
    row['high_quality_hours'] = quality['matched_hours']; row['high_quality_reversal'] = (quality['effect']*row['effect'] < 0) if len(qa) else None
    output['falsification'].append(dict(**meta, check='high_quality_both_arms', **quality))
    output['falsification'].extend(_falsification(x, spec, a, k, meta))
    for col in ('sibling_incidence', 'sibling_flow', 'sibling_flow_growth_mw'):
        if col in x:
            output['falsification'].append(dict(**meta, check='contemporaneous_sibling', **_summary(x, a, k, col, day)))
    return row


def _decide(primary):
    reps = primary.split.eq('replication'); primary.loc[reps, 'q_value'] = _bh(primary.loc[reps, 'p_value'])
    for _, pair in primary.groupby(['asset', 'direction'], sort=False):
        d, r = (pair[pair.split.eq(s)].iloc[0] for s in SPLITS)
        reasons = []
        for s, z in [('discovery', d), ('replication', r)]:
            if z.status == 'untestable':
                reasons.append(f'{s}: {z.reason}'); continue
            if min(z.exposed_days, z.control_days) < 20: reasons.append(f'{s}: fewer than 20 distinct days per arm')
            if not z.match_fraction >= .60: reasons.append(f'{s}: match fraction below 60%')
            if not z.max_abs_smd <= .20: reasons.append(f'{s}: imbalance above 0.2 or unmeasured')
        if not d.effect*r.effect > 0: reasons.append('no common nonzero effect direction')
        if not (r.ci_low > 0 or r.ci_high < 0): reasons.append('replication interval includes zero or is unavailable')
        if not r.q_value <= .10: reasons.append('BH 10% gate not met')
        replicated = not reasons
        for i, z in pair.iterrows():
            primary.loc[i, 'replicated'] = replicated
            if z.status != 'untestable':
                primary.loc[i, 'status'] = 'replicated association' if replicated else 'not replicated'
                primary.loc[i, 'reason'] = '; '.join(reasons)
            response = z.get('response_effect', np.nan); level = z.get('response_exposed', np.nan)
            if z.status == 'untestable': label = 'untestable: no comparable covered observations'
            elif not np.isfinite(response): label = 'upstream dispatch response unmeasured'
            elif not (response > 0 and level > 0):
                label = 'no positive gas dispatch response' if z.exposure == 'gas_basis' else 'no positive upstream dispatch response'
            elif not (z.get('flow_growth_effect', np.nan) > 0 and z.get('flow_growth_exposed', np.nan) > 0):
                label = 'dispatch response without additional directional flow growth'
            elif not (np.isfinite(z.effect) and z.effect > 0): label = 'dispatch and flow response without higher confirmed onset incidence'
            elif not replicated: label = 'observed dispatch and flow response; binding association not replicated'
            elif z.get('leave_week_reversals', 0) or z.get('high_quality_reversal') == True:
                label = 'association sensitive to week or version quality; mechanism unresolved'
            elif not all(v.get('response_effect', np.nan) > 0 and v.get('response_exposed', np.nan) > 0
                         and v.get('flow_growth_effect', np.nan) > 0 and v.get('flow_growth_exposed', np.nan) > 0 for v in (d, r)):
                label = 'upstream and flow response not consistent in both splits'
            else: label = 'pathway consistent with a replicated association; not a causal mechanism estimate'
            primary.loc[i, 'mechanism_status'] = label


def infer(hours: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Compare completed-hour exposures to next-hour outcomes, never across splits."""
    tables = {k: [] for k in ('primary', 'secondary', 'pathways', 'balance', 'thresholds', 'falsification')}
    key = ['asset', 'direction', 'time']
    if hours.duplicated(key).any():
        raise ValueError('Duplicate asset/direction/time in economic hours')
    groups = hours.groupby(key[:2], sort=False, observed=True).indices
    in_sample = hours.split.isin(SPLITS).to_numpy()
    for (asset, direction), primary in PRIMARY.items():
        g = groups.get((asset, direction)); specs = [('primary', primary), *_secondary(asset, direction, primary)]
        if g is not None:
            x = _derived(hours.iloc[g[in_sample[g]]]); sibling = groups.get((SIBLING.get(asset), direction))
            if sibling is not None:
                fields = ['split','time','known','coverage_day',*(c for c in ('incidence','flow','flow_growth_mw') if c in hours)]
                sibling = hours[fields].iloc[sibling].set_index(['split','time']); coord = pd.MultiIndex.from_frame(x[['split','time']])
                for col in ('incidence','flow','flow_growth_mw'):
                    if col in sibling:
                        x['sibling_'+col] = sibling[col].where(sibling.coverage_day.eq(True) & sibling.known.eq(12)).reindex(coord).to_numpy()
            cohorts = {s: Cohort(x[x.split.eq(s)]) for s in SPLITS}
            discovery = cohorts['discovery'].x
            covered = discovery.loc[discovery.coverage_day.eq(True)]
            design = {None: covered, **{b: covered.loc[covered.block.eq(b)] for b in ('midday','evening')}}
        for name, spec in specs:
            prim = name == 'primary'; meta = dict(asset=asset, direction=direction, contrast=name, exposure=spec.exposure, mode=spec.mode,
                                                   block=spec.block or 'all', units='incidence fraction per A$1/GJ' if spec.mode=='slope' else 'incidence fraction')
            meta['arm_definition'] = ARM_LABEL[spec.mode]
            meta['exposure_units'] = _unit(spec.exposure)
            dest = tables['primary' if prim else 'secondary']; missing = g is None or spec.exposure not in x
            if missing:
                issue = 'asset-direction hours unavailable' if g is None else f'no hourly measurement: {spec.exposure}'
                dest.extend(dict(**meta, split=s, **_empty(issue)) for s in SPLITS); continue
            controls = _controls(spec.exposure)
            if spec.mode == 'duration': controls = ['before4_'+col for col in controls]
            if spec.mode == 'topology': controls = list(dict.fromkeys([*controls, spec.exposure]))
            scales, exact, issue = _scales(design[spec.block], controls)
            cuts = None
            if spec.mode in ('tails', 'low', 'duration'):
                cuts = _cuts(x, spec)
                tables['thresholds'].extend(dict(**{k:v for k,v in meta.items() if k!='block'}, **v) for v in cuts.reset_index().to_dict('records'))
            for s, cohort in cohorts.items():
                dest.append(_analyse(cohort.x, spec, cohort, cuts, controls, scales, exact, issue, dict(**meta, split=s), prim, tables))
    result = {f'corridor_{name}': pd.DataFrame(rows) for name, rows in tables.items()}
    # Even an entirely unsupported population emits parseable empty CSV tables.
    schemas = dict(pathways=['split','endpoint','matched_hours','exposed_mean','control_mean','effect','ci_low','ci_high'],
                   balance=['split','control','smd_pre','smd_post'], thresholds=['season','block','p20','p80','discovery_hours'],
                   falsification=['split','check','endpoint','eligible_hours','matched_hours','effect'])
    for name, fields in schemas.items():
        table = result['corridor_'+name]
        if not len(table):
            result['corridor_'+name] = pd.DataFrame(columns=['asset','direction','contrast','exposure','units',*fields])
        elif name in ('pathways','falsification'):
            table['units'] = table.endpoint.map(_unit)
            if name == 'pathways':
                slope = table['mode'].eq('slope'); table.loc[slope,'units'] += ' per A$1/GJ'
        elif name == 'thresholds':
            table['units'] = table.exposure.map(_unit)
        else:
            table['units'] = table.control.map(_unit)
    for name in ('primary','secondary'):
        table = result['corridor_'+name]; effect = table.effect
        table['observed_direction'] = np.select([effect.gt(0), effect.lt(0), effect.eq(0)],
                                                ['higher','lower','no measured difference'], default='not estimable')
    _decide(result['corridor_primary'])
    return result
