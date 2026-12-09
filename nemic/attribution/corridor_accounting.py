"""Directional pre-loop pools, independent binding spells and the separate commissioning case.

All money is observed gross A$, before fees. A pool is counted once; signed asset
rows are constituents, never extra units. Unknown observations stay out of sums,
whose known and eligible counts travel with them. Nothing in this module writes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from nemic.attribution.common import BLOCKS, CAP_STRIKE, DIRECTIONS, EVIDENCE, MONTHS, ROOT
from nemic.attribution.corridor_io import LINKS, NETWORK, WORK
from nemic.attribution.corridor_market import FIVE, clock, unique

V1 = EVIDENCE / 'residue_bands_quarterly.csv'
REGULATED = ROOT / 'reports/congestion_drivers/evidence/quarter_regulated_q3_settlement.csv'
MILESTONES = ROOT / 'local_exports/pec_limits_v1/downloads/transitions.csv'
NATIVE = ROOT / 'data/forecast_experiments/congestion_drivers/native'
PEC_DAYS = pd.date_range('2026-10-01', '2026-11-22')
NOTIONAL = frozenset(('VICTAS', 'TASVIC'))
CASH = ['positive_cash', 'negative_cash', 'signed_cash', 'unit_cash']
KEYS = ['direction', 'notional']
METERS = {'PEC.metered': 'pec_nsw_to_sa_mw', 'VNI.metered': 'vni_vic_to_nsw_mw',
          'Heywood.metered': 'heywood_vic_to_sa_mw', 'Murraylink.metered': 'murraylink_vic_to_sa_mw'}
PEC_COLUMNS = {**METERS, **{r + '.price': r.lower() + '_price_aud_mwh' for r in ('NSW', 'SA', 'VIC')}}
AMOUNTS = [*CASH, 'metered_export_mwh', 'signed_asset_gains_aud', 'signed_asset_offsets_aud',
           'cash_known_intervals', 'energy_known_intervals', 'eligible_intervals', 'all_assets_binding_known_intervals',
           'any_binding_known_intervals', 'any_binding_hours']


def dependencies():
    """Extra inputs outside the monthly checkpoint (the vintage v1 CSV is in that checkpoint)."""
    yield REGULATED
    yield MILESTONES
    for day in PEC_DAYS:
        yield NATIVE / f'{day:%Y-%m-%d}.parquet'


def _sum(frame, keys, cols):
    return frame.groupby(keys, sort=False, observed=True, dropna=False)[cols].sum(min_count=1).reset_index()


def _assert_equal(a, b, label, tol=1e-8):
    if not np.allclose(a, b, atol=tol, rtol=0, equal_nan=True):
        raise ValueError(f'{label}: inconsistent observations or coverage')


def _wide(frame, col, times, assets):
    w = frame.pivot(index='time', columns='asset', values=col)
    if not w.index.isin(times).all() or not w.columns.isin(assets).all():
        raise ValueError(f'{col}: unexpected time or asset')
    return w.reindex(index=times, columns=assets).astype(float)


def _states(w):
    """A known positive proves *any* binding, but cannot identify an unknown sibling."""
    known = w.notna().all(axis=1)
    if not (w.isna() | w.isin([0, 1])).all().all():
        raise ValueError('Unexpected binding observation')
    active = w.eq(1).any(axis=1)
    any_binding = active.astype(float).where(known | active)
    if len(w.columns) == 2:
        a, b = w.columns
        states = ['neither', a + ' only', b + ' only', 'both', 'unknown']
        codes = (w[a].fillna(0) + 2*w[b].fillna(0)).where(known, 4).astype(int)
    else:
        states = ['nonbinding', 'binding', 'unknown']
        codes = w.iloc[:, 0].fillna(2).astype(int)
    return pd.Series(pd.Categorical.from_codes(codes, states), index=w.index), any_binding


def _state_totals(x):
    # A category with no rows in an exhaustive count contributes zero to an
    # observed subtotal. An occupied state with no dollar observations is unknown.
    g = x.groupby('state', observed=True)[AMOUNTS].sum(min_count=1)
    absent = x.state.cat.categories.difference(g.index)
    g = g.reindex(x.state.cat.categories)
    g.loc[absent, :] = 0
    return g.rename_axis('state').reset_index()


def _direction(month, direction, pools, signed, phys, obs):
    times = clock(month)
    parts = [lk for lk in LINKS if direction in (lk['sra_fwd'], lk['sra_rev'])]
    assets = [lk['name'] for lk in parts]
    x = pools[pools.direction.eq(direction)].set_index('time', verify_integrity=True)
    if not x.index.isin(times).all() or not x.notional.eq(direction in NOTIONAL).all():
        raise ValueError(f'{direction}: pool clock or regime mismatch')
    x = x.reindex(times)
    x['notional'] = direction in NOTIONAL
    w = _wide(obs.loc[obs.direction.eq(direction)], 'binding', times, assets)
    s = _wide(signed.loc[signed.direction.eq(direction)], 'signed_asset_aud', times, assets)
    m = _wide(phys.loc[phys.asset.isin(assets)], 'METEREDMWFLOW', times, assets)
    m *= [1 if direction == lk['sra_fwd'] else -1 for lk in parts]
    loss = _wide(phys.loc[phys.asset.isin(assets)], 'MWLOSSES', times, assets)
    all_sum = lambda v: v.sum(axis=1, min_count=len(assets))
    x['signed_asset_gains_aud'] = all_sum(s.clip(lower=0))
    x['signed_asset_offsets_aud'] = all_sum(s.clip(upper=0))
    _assert_equal(x.signed_cash, all_sum(s), 'sum before clipping')
    _assert_equal(x.positive_cash, x.signed_cash.clip(lower=0), 'positive pool')
    _assert_equal(x.negative_cash, x.signed_cash.clip(upper=0), 'negative pool')
    x['state'], x['any_binding'] = _states(w)
    x['eligible_intervals'] = 1
    x['cash_known_intervals'] = x.signed_cash.notna().astype(int)
    x['energy_known_intervals'] = x.metered_export_mwh.notna().astype(int)
    x['all_assets_binding_known_intervals'] = w.notna().all(axis=1).astype(int)
    x['any_binding_known_intervals'] = x.any_binding.notna().astype(int)
    x['any_binding_hours'] = x.any_binding/12
    x['day'] = (times-FIVE).normalize()
    x['month'] = str(month)
    x['quarter'] = str(month.asfreq('Q'))
    x['direction'] = direction
    x['spread'] = x.destination_price - x.origin_price
    _assert_equal(x.spread, x.clipped + x.cap_difference, 'same-clock swap decomposition')
    _assert_equal(x.cap_difference, (x.destination_price-CAP_STRIKE).clip(lower=0) - (x.origin_price-CAP_STRIKE).clip(lower=0), 'signed two-leg excess')
    price_max = x[['origin_price', 'destination_price']].max(axis=1, skipna=False)
    x['price_band'] = np.select([price_max.isna(), price_max.gt(CAP_STRIKE), price_max.eq(CAP_STRIKE)],
                                ['unknown', 'above 300', 'exactly 300 (neither above)'], default='both below 300')
    x['signed_meter_mwh'] = all_sum(m)/12
    x['border_losses_mwh'] = all_sum(loss)/12  # physical border, not an allocation of losses to two claimants
    _assert_equal(x.signed_meter_mwh.clip(lower=0), x.metered_export_mwh, 'directional net export volume', tol=2e-4)
    x['signed_meter_mwh'] = x.signed_meter_mwh.astype(float)
    records = []
    for a in assets:
        v = s[a]; b = w[a]
        records.append(dict(asset=a, direction=direction, notional=direction in NOTIONAL,
                            month=str(month), quarter=str(month.asfreq('Q')), eligible_intervals=len(x),
                            signed_known_intervals=v.count(), binding_known_intervals=b.count(),
                            asset_binding_hours=b.sum(min_count=1)/12,
                            signed_asset_aud=v.sum(min_count=1), gross_asset_gains_aud=v.clip(lower=0).sum(min_count=1),
                            signed_asset_offsets_aud=v.clip(upper=0).sum(min_count=1),
                            positive_spread_nonpositive_asset_intervals=(x.spread.gt(0) & v.le(0)).sum(),
                            price_and_asset_known_intervals=(x.spread.notna() & v.notna()).sum(),
                            metered_known_intervals=m[a].count(), signed_meter_mwh=m[a].sum(min_count=1)/12,
                            same_direction_export_mwh=m[a].clip(lower=0).sum(min_count=1)/12))
    return x, records


def _tracking(x):
    """Two-leg, fixed 1 MW price legs vs one dated unit; no optimisation or hedge P&L."""
    cols = ['spread', 'clipped', 'cap_difference', 'metered_export_mwh', 'border_losses_mwh', 'unit_cash', 'signed_cash']
    known = x[cols].notna().all(axis=1)
    t = x[['price_band']].copy()
    t['eligible_intervals'] = 1
    t['joint_known_intervals'] = known.astype(int)
    t['exporting_intervals'] = x.metered_export_mwh.gt(0).astype(float).where(known)
    t['fixed_1mw_swap_aud'] = x.spread/12
    t['fixed_1mw_clipped_aud'] = x.clipped/12
    t['fixed_1mw_two_leg_cap_aud'] = x.cap_difference/12
    t['unit_cash_aud'] = x.unit_cash
    t['unit_minus_fixed_swap_aud'] = x.unit_cash - t.fixed_1mw_swap_aud
    t['fixed_1mw_dest_cap_aud'] = (x.destination_price-CAP_STRIKE).clip(lower=0)/12
    t['fixed_1mw_origin_cap_aud'] = (x.origin_price-CAP_STRIKE).clip(lower=0)/12
    t['volume_times_two_leg_cap_aud'] = x.metered_export_mwh*x.cap_difference
    t['volume_times_clipped_spread_aud'] = x.metered_export_mwh*x.clipped
    t['metered_net_export_mwh'] = x.metered_export_mwh
    t['border_losses_mwh'] = x.border_losses_mwh
    t['volume_times_spread_aud'] = x.metered_export_mwh*x.spread
    t['signed_pool_minus_lossless_proxy_aud'] = x.signed_cash - t.volume_times_spread_aud
    # This residual also contains settlement allocation and valuation differences;
    # total border losses are reported alongside, not assigned an invented price.
    t.loc[~known, t.columns.difference(['price_band', 'joint_known_intervals', 'eligible_intervals'])] = np.nan
    return _sum(t, ['price_band'], list(t.columns[1:]))


RUN_CASH = ['positive_cash', 'negative_cash', 'signed_asset_gains_aud', 'signed_asset_offsets_aud']


def _runs(x):
    """Compress a direction or border to contiguous known status runs (unknown = -1)."""
    state = x.any_binding.fillna(-1)
    groups = (state.ne(state.shift()) | x.index.to_series().diff().ne(FIVE)).cumsum()
    frame = x[RUN_CASH].copy()
    frame['start'] = frame['end'] = x.index
    frame['status'] = state
    frame['intervals'] = 1
    frame['cash_known'] = frame[RUN_CASH].notna().all(axis=1).astype(int)
    g = frame.groupby(groups, sort=False)
    return g.agg(start=('start', 'first'), end=('end', 'last'), status=('status', 'first'),
                 intervals=('intervals', 'sum'), cash_known=('cash_known', 'sum')).join(g[RUN_CASH].sum(min_count=1)).reset_index(drop=True)


def _episodes(pieces):
    """Rejoin monthly segments, then admit only six known pre-ends and a known release."""
    r = pd.concat(pieces, ignore_index=True).sort_values('start')
    consecutive = r.start.sub(r.end.shift()).eq(FIVE)
    groups = (~consecutive | r.status.ne(r.status.shift())).cumsum()
    g = r.groupby(groups, sort=False)
    r = g.agg(start=('start','first'), end=('end','last'), status=('status','first'),
              intervals=('intervals','sum'), cash_known=('cash_known','sum')).join(g[RUN_CASH].sum(min_count=1))
    r['confirmed_onset'] = r.status.shift().eq(0) & r.intervals.shift().ge(6) & r.start.sub(r.end.shift()).eq(FIVE)
    r['observed_release'] = r.status.shift(-1).eq(0) & r.start.shift(-1).sub(r.end).eq(FIVE)
    r = r[r.status.eq(1)].drop(columns='status').copy()
    r['complete_cash_episode'] = r.confirmed_onset & r.observed_release & r.cash_known.eq(r.intervals)
    r['onset_day'] = (r.start-FIVE).dt.normalize()
    return r.reset_index(drop=True)


def _rounded_tolerance(values):
    # Ten significant digits, not ten decimal places. Zero has no inferred scale.
    mag = values.abs().where(values.ne(0))
    return .01 + (.5 * 10.**(np.floor(np.log10(mag))-9)).where(values.ne(0), 0.)


def _audit(quarter, states, reference):
    keys = KEYS + ['quarter']
    part = _sum(states, keys, [*CASH, 'eligible_intervals', 'cash_known_intervals'])
    a = quarter.merge(part, on=keys, validate='one_to_one', suffixes=('', '_in_states'))
    if len(a) != len(quarter):
        raise ValueError('Missing quarter state partition')
    for col in [*CASH, 'eligible_intervals', 'cash_known_intervals']:
        # Structural zero for an empty category is not evidence for any cash in an entirely unobserved quarter.
        if col in CASH:
            a[col+'_in_states'] = a[col+'_in_states'].where(a.cash_known_intervals.gt(0))
        _assert_equal(a[col], a[col+'_in_states'], f'quarter partition: {col}', .01 if col in CASH else 0)
    a['partition_error_aud'] = a.positive_cash_in_states-a.positive_cash
    a['partition_tolerance_aud'] = .01
    v = reference[reference.band.eq('all') & reference.substate.eq('all')][keys+['quarter_intervals','ledger_total_aud','cash_per_unit_aud']]
    a = a.merge(v, on=keys, how='left', validate='one_to_one')
    for col, ref, prefix in [('positive_cash', 'ledger_total_aud', 'pool'), ('unit_cash', 'cash_per_unit_aud', 'unit')]:
        a[prefix+'_archive_difference_aud'] = a[col]-a[ref]
        a[prefix+'_archive_tolerance_aud'] = _rounded_tolerance(a[ref])
    within = a.pool_archive_difference_aud.abs().le(a.pool_archive_tolerance_aud) & a.unit_archive_difference_aud.abs().le(a.unit_archive_tolerance_aud)
    complete = a.cash_known_intervals.eq(a.eligible_intervals) & a.eligible_intervals.eq(a.quarter_intervals)
    a['archive_amounts_within_tolerance'] = within
    a['reconciled_complete'] = within & complete
    a['status'] = np.select([a.ledger_total_aud.isna(), a.cash_known_intervals.eq(0), ~within, ~complete],
                            ['missing v1 reference','no known cash','amount outside tolerance','incomplete source coverage'], default='reconciled')
    return a


def _concentrations(days, label, keys, value):
    records = []
    for group, d in days.groupby(keys, sort=False):
        group = group if isinstance(group, tuple) else (group,)
        for sample, mask in [('all', np.ones(len(d), bool)), ('2022', d.day.dt.year.eq(2022)), ('ex-2022', d.day.dt.year.ne(2022))]:
            dates = d.loc[mask].dropna(subset=[value]).sort_values([value, 'day'], ascending=[False, True])
            n = len(dates); total = dates[value].sum(min_count=1)
            for fraction in (.01, .05):
                k = int(np.ceil(fraction*n)); top = dates[value].iloc[:k].sum(min_count=1)
                records.append({**dict(zip(keys,group)), 'population':label, 'sample':sample, 'top_fraction':fraction,
                                'eligible_days':int(np.sum(mask)), 'known_days':n, 'top_days':k, 'total_positive_aud':total,
                                'top_positive_aud':top, 'top_share':top/total if total > 0 else np.nan})
    return pd.DataFrame(records)


def _case_evidence(runs):
    coverage, eligible = [], []
    for (scope, name, notional), pieces in runs.items():
        ep = _episodes(pieces)
        observed = pd.concat(pieces, ignore_index=True)
        complete = ep[ep.complete_cash_episode].copy()
        coverage.append(dict(scope=scope, name=name, notional=notional, observed_binding_runs=len(ep),
                             eligible_intervals=int(observed.intervals.sum()),
                             any_binding_known_intervals=int(observed.loc[observed.status.ne(-1),'intervals'].sum()),
                             cash_known_intervals=int(observed.cash_known.sum()),
                             confirmed_onsets=int(ep.confirmed_onset.sum()), known_releases=int(ep.observed_release.sum()),
                             complete_cash_episodes=len(complete), independent_onset_days=complete.onset_day.nunique()))
        eligible.append(complete.assign(scope=scope, name=name, notional=notional))
    eligible = pd.concat(eligible, ignore_index=True)
    keys = ['scope', 'name', 'notional']
    day = _sum(eligible.rename(columns={'onset_day':'day'}), keys+['day'], RUN_CASH+['intervals'])
    day['cash_rank_within_route'] = day.groupby(keys).positive_cash.rank(ascending=False, method='min')
    cases = (eligible.sort_values(['positive_cash','start'], ascending=[False,True]).drop_duplicates(keys))
    counts = pd.DataFrame(coverage)
    cases = counts.merge(cases[keys+['start','end','intervals',*RUN_CASH]], on=keys, how='left', validate='one_to_one')
    cases['status'] = np.where(cases.start.isna(), 'no fully observed confirmed episode with complete cash', 'observed')
    # Settled border against settled border. A concurrent pair of sibling bindings
    # is just one run and each *directional* pool enters its border total once.
    population = counts[counts.scope.eq('border') & ~counts.notional].copy()
    amounts = day[day.scope.eq('border') & ~day.notional].groupby('name').positive_cash.sum(min_count=1)
    population['complete_episode_positive_aud'] = population.name.map(amounts)
    dated = population.complete_episode_positive_aud.notna()
    for col, label in [('independent_onset_days', 'frequency'), ('complete_episode_positive_aud','cash')]:
        population[label+'_rank'] = population[col].where(dated).rank(ascending=False, method='min')
        total = population.loc[dated, col].sum(min_count=1)
        population[label+'_share'] = population[col].where(dated)/total if total > 0 else np.nan
    population['cash_less_frequency_share'] = population.cash_share - population.frequency_share
    population['absolute_rank_gap'] = (population.frequency_rank-population.cash_rank).abs()
    population['absolute_share_gap'] = population.cash_less_frequency_share.abs()
    population['selected'] = False
    cand = population.dropna(subset=['absolute_share_gap']).sort_values(['absolute_rank_gap','absolute_share_gap','name'], ascending=[False, False, True])
    if len(cand) >= 2 and cand.iloc[0].absolute_share_gap > 0:
        population.loc[cand.index[0],'selected'] = True
    return cases, day, population


def _pec():
    # Only published milestones (not the equation-derived state inferred from neighbouring rows).
    t = pd.read_csv(MILESTONES, parse_dates=['time'])
    names = ['Separate dispatch representation','New settlements rule','Equipment commissioning notice','NSW security control']
    t = t[t.milestone.isin(names)][['time','milestone','evidence','source_url']].sort_values('time')
    if list(t.milestone) != names or not t.time.is_unique or t.source_url.isna().any():
        raise ValueError('Commissioning chronology missing, duplicated or inconsistent')
    metrics = list(PEC_COLUMNS.values()) + ['net_sa_import_across_three_metered_paths_mw']
    pieces = []
    for day in PEC_DAYS:
        path = NATIVE / f'{day:%Y-%m-%d}.parquet'
        grid = pd.date_range(day+FIVE, periods=288, freq=FIVE, name='time')
        exists = path.is_file()
        if exists:
            z = pd.read_parquet(path)
            if not isinstance(z.index,pd.DatetimeIndex) or z.index.tz is not None or not z.index.is_unique or not z.index.isin(grid).all():
                raise ValueError(f'Invalid native commissioning clock: {day.date()}')
            x = z.reindex(index=grid, columns=list(PEC_COLUMNS)).rename(columns=PEC_COLUMNS)
        else:
            x = pd.DataFrame(np.nan, index=grid, columns=PEC_COLUMNS.values())
        x['eligible_intervals'] = 1
        x['source_intervals'] = grid.isin(z.index).astype(int) if exists else 0
        x['net_sa_import_across_three_metered_paths_mw'] = x[['pec_nsw_to_sa_mw','heywood_vic_to_sa_mw','murraylink_vic_to_sa_mw']].sum(axis=1,min_count=3)
        x['joint_intervals'] = x[metrics].notna().all(axis=1).astype(int)
        for c in PEC_COLUMNS.values():
            x[c+'_known'] = x[c].notna().astype(int)
        x.loc[x.joint_intervals.eq(0),metrics] = np.nan
        x['day'] = day; x['clock_block'] = (grid-FIVE).hour.map(BLOCKS)
        pieces.append(x.reset_index())
    x = pd.merge_asof(pd.concat(pieces,ignore_index=True), t[['time','milestone']], on='time', direction='backward')
    x['milestone'] = x.milestone.fillna('no verified milestone')
    counts = ['eligible_intervals','source_intervals','joint_intervals',*[c+'_known' for c in PEC_COLUMNS.values()]]
    def summarize(keys):
        g = x.groupby(keys, sort=False)
        out = g[counts].sum().join(g[metrics].mean()).join(g.day.nunique().rename('eligible_days'))
        good = x.joint_intervals.eq(1)
        days = x[good].groupby(keys).day.nunique()
        out['usable_days'] = days.reindex(out.index, fill_value=0)
        return out.reset_index()
    daily = summarize(['day','milestone','clock_block'])
    # Compare equal NEM clock blocks; actual dates qualify observations, not
    # causal operating-stage effects or evidence of financial PEC allocation.
    block = summarize(['milestone','clock_block']).merge(t.rename(columns={'time':'effective_interval_end'}),on='milestone',how='left',validate='many_to_one')
    block = block.sort_values(['clock_block','effective_interval_end'])
    block['prior_milestone'] = block.groupby('clock_block').milestone.shift()
    block = block.join(block.groupby('clock_block')[metrics].diff().add_prefix('change_vs_prior_stage_'))
    return daily, block


def _regulated():
    x = pd.read_csv(REGULATED)
    x = x[x.direction.isin(NOTIONAL) & x.quarter.eq('2026Q3')].copy()
    if set(x.direction) != NOTIONAL or len(x) != 2:
        raise ValueError('First regulated Basslink quarter is absent or duplicated')
    x['notional'] = False
    x['coverage_fraction'] = x.observed_intervals/x.expected_intervals
    x['unit_identity_error_aud'] = x.gross_settled_aud_per_unit-x.settled_pool_aud*x.unit_proportion
    return x


def accounting() -> dict[str, pd.DataFrame]:
    monthly, states, daily, bands, hedges, assets = [], [], [], [], [], []
    runs = {}
    for month in MONTHS:
        base = WORK / str(month)
        pools = unique(pd.read_parquet(base/'pools.parquet'), ['time','direction'])
        signed = unique(pd.read_parquet(base/'signed_assets.parquet', columns=['time','direction','asset','signed_asset_aud']), ['time','direction','asset'])
        phys = unique(pd.read_parquet(base/'physical.parquet', columns=['time','asset','METEREDMWFLOW','MWLOSSES']), ['time','asset'])
        bcols = ['time','direction','asset','binding']
        network = month in NETWORK
        obs = unique(pd.read_parquet(base/'directional.parquet', columns=bcols), bcols[:3]) if network else pd.DataFrame(columns=bcols)
        if not set(pools.direction).issubset(DIRECTIONS):
            raise ValueError(f'{month}: unexpected settlement direction')
        border_sides = {}
        for d, (border, _, _, _) in DIRECTIONS.items():
            x, rec = _direction(month,d,pools,signed,phys,obs)
            assets.extend(rec)
            meta = dict(direction=d, notional=d in NOTIONAL, month=str(month), quarter=str(month.asfreq('Q')))
            monthly.append({**meta, **x[AMOUNTS].sum(min_count=1).to_dict()})
            states.append(_state_totals(x).assign(**meta))
            daily.append(_sum(x, ['day'], AMOUNTS).assign(**meta))
            bands.append(_sum(x, ['price_band'], AMOUNTS).assign(**meta))
            hedges.append(_tracking(x).assign(**meta))
            if network:
                slim = x[['any_binding', *RUN_CASH]]
                runs.setdefault(('direction',d,d in NOTIONAL),[]).append(_runs(slim))
                if border not in border_sides:
                    border_sides[border] = slim
                else:
                    other = border_sides.pop(border)
                    both = slim[RUN_CASH] + other[RUN_CASH]
                    flags = pd.concat([slim.any_binding,other.any_binding],axis=1)
                    both['any_binding'] = flags.max(axis=1,skipna=False).where(~flags.eq(1).any(axis=1),1.)
                    runs.setdefault(('border',border,d in NOTIONAL),[]).append(_runs(both))
    mon = pd.DataFrame(monthly); q = _sum(mon, KEYS+['quarter'], AMOUNTS)
    sm = pd.concat(states,ignore_index=True)
    sq = _sum(sm, KEYS+['quarter','state'], AMOUNTS)
    # A structural zero in month A must not mask an occupied but unobserved
    # state in month B, including early quarters with no network coverage.
    occupied = sq.eligible_intervals.gt(0)
    sq.loc[occupied & sq.cash_known_intervals.eq(0), [*CASH,'signed_asset_gains_aud','signed_asset_offsets_aud']] = np.nan
    sq.loc[occupied & sq.energy_known_intervals.eq(0), 'metered_export_mwh'] = np.nan
    sq.loc[occupied & sq.any_binding_known_intervals.eq(0), 'any_binding_hours'] = np.nan
    audit = _audit(q,sq,pd.read_csv(V1))
    days = pd.concat(daily,ignore_index=True).sort_values(['direction','day'])
    for col in [*CASH,'metered_export_mwh','any_binding_hours','eligible_intervals','cash_known_intervals']:
        days['running_observed_'+col] = days.groupby(KEYS)[col].cumsum()
    cases, epdays, divergence = _case_evidence(runs)
    complete_days = days.assign(complete_day_positive_aud=days.positive_cash.where(days.cash_known_intervals.eq(days.eligible_intervals)))
    dc = _concentrations(complete_days,'complete delivery days',KEYS,'complete_day_positive_aud')
    ec = _concentrations(epdays,'complete binding episode cash grouped by onset day',['scope','name','notional'],'positive_cash')
    asset = pd.DataFrame(assets)
    ak = KEYS+['asset','quarter']
    b = pd.concat(bands,ignore_index=True)
    b['sample'] = np.where(b.month.str.startswith('2022-'), '2022', 'ex-2022')
    h = pd.concat(hedges,ignore_index=True)
    hk = KEYS+['quarter','price_band']
    pec_days, pec_stages = _pec()
    return {'pool_monthly':mon, 'pool_quarterly':q, 'pool_state_monthly':sm, 'pool_state_quarterly':sq,
            'pool_reconciliation':audit, 'asset_cash_monthly':asset,
            'asset_cash_quarterly':_sum(asset,ak,[c for c in asset if c not in ak+['month']]),
            'cash_daily':days, 'price_band_quarterly':_sum(b,KEYS+['quarter','price_band'],AMOUNTS),
            'price_band_eras':_sum(b,KEYS+['sample','price_band'],AMOUNTS),
            'cash_tracking':_sum(h,hk,[c for c in h if c not in hk+['month']]),
            'cash_day_concentration':dc, 'episode_day_concentration':ec, 'cash_episode_days':epdays,
            'highest_cash_episodes':cases, 'episode_cash_divergence':divergence, 'pec_daily_blocks':pec_days,
            'pec_stage_blocks':pec_stages, 'basslink_regulated_quarter':_regulated()}
