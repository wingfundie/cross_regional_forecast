"""Native pricing-run observations and separate pool cash; no allocation of a pool to its sibling assets."""
from functools import lru_cache

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from nemic.attribution.common import BLOCKS, CAP_STRIKE, DIRECTIONS, FIRST_INTERVAL_END, LAST_INTERVAL_END
from nemic.attribution.corridor_io import DATA, EVIDENCE, LINKS, ROOT, VAL, native
from nemic.attribution.stack import unit_hours
from nemic.attribution.bands import unit_proportion
from nemic.experiments.constraint_pressure_v2 import load_market_panels, season_of
from nemic.valuation.settlement import asset_residue

FIVE = pd.Timedelta(minutes=5)


def unique(x, keys):
    dup = x.duplicated(keys, keep=False)
    if not dup.any():
        return x
    clean = x.drop_duplicates()
    conflict = clean.duplicated(keys, keep=False)
    if conflict.any():
        raise ValueError(f'Conflicting duplicate {keys}: {clean.loc[conflict, keys].iloc[0].to_dict()}')
    return clean


def clock(month):
    return pd.date_range(month.start_time + FIVE, (month + 1).start_time, freq=FIVE, name='time')


def sliced(path, month, columns=None):
    return pd.read_parquet(path, columns=columns, filters=[('time', '>', month.start_time), ('time', '<=', (month + 1).start_time)])


def native_run(month, table, id_col, values):
    files = native(month, table)
    if not files:
        raise FileNotFoundError(f'{month}: required native {table} pricing run is missing')
    pieces = []
    for f in files:
        cols = ['SETTLEMENTDATE', 'RUNNO', 'INTERVENTION', id_col, *values]
        names = pq.ParquetFile(f).schema_arrow.names
        x = pd.read_parquet(f, columns=[c for c in cols if c in names])
        x = x.reindex(columns=cols)
        x['time'] = pd.to_datetime(x.SETTLEMENTDATE, format='%Y/%m/%d %H:%M:%S')
        x = x[(x.time > month.start_time) & (x.time <= (month + 1).start_time)]
        pieces.append(x)
    x = unique(pd.concat(pieces, ignore_index=True), ['time', id_col, 'RUNNO', 'INTERVENTION'])
    intervention = x.loc[pd.to_numeric(x.INTERVENTION).eq(1), 'time'].unique()
    x = x[pd.to_numeric(x.INTERVENTION).eq(0) & pd.to_numeric(x.RUNNO).eq(1)].copy()
    x['intervention_period'] = x.time.isin(intervention)
    return x


@lru_cache(1)
def inherited():
    return load_market_panels(str(FIRST_INTERVAL_END), str(LAST_INTERVAL_END))


def physical(month):
    p, _, _ = inherited()
    times = clock(month)
    cols = ['MWFLOW', 'METEREDMWFLOW', 'MWLOSSES', 'IMPORTLIMIT', 'EXPORTLIMIT', 'IMPORTGENCONID', 'EXPORTGENCONID']
    raw = native_run(month, 'DISPATCHINTERCONNECTORRES', 'INTERCONNECTORID', cols)
    rawp = native_run(month, 'DISPATCHPRICE', 'REGIONID', ['RRP', 'APCFLAG', 'MARKETSUSPENDEDFLAG'])
    rawp['RRP'] = pd.to_numeric(rawp.RRP)
    prices = rawp.pivot(index='time', columns='REGIONID', values='RRP').reindex(times)
    if not np.allclose(prices, p.reindex(index=times, columns=prices.columns), equal_nan=True, rtol=1e-7, atol=1e-6):
        raise ValueError(f'{month}: native prices disagree with the valuation panel')
    admin = rawp.assign(flag=rawp[['APCFLAG', 'MARKETSUSPENDEDFLAG']].apply(pd.to_numeric).fillna(0).ne(0).any(axis=1)).pivot(index='time', columns='REGIONID', values='flag')
    original = unique(sliced(VAL / 'panel/interconnectors.parquet', month, ['time', 'INTERCONNECTORID', 'INTERVENTION', *cols]), ['time', 'INTERCONNECTORID', 'INTERVENTION'])
    base = original[original.INTERVENTION.eq(0)].set_index(['time', 'INTERCONNECTORID']).sort_index()
    ref = raw.set_index(['time', 'INTERCONNECTORID']).sort_index()
    observed = ref.reindex(base.index)
    for col in cols[:5]:
        if not np.allclose(pd.to_numeric(observed[col]), base[col], equal_nan=True, rtol=1e-6, atol=1e-5):
            raise ValueError(f'{month}: native {col} disagrees with valuation pricing run')
    # The v1 valuation cache sometimes retained the intervention run instead of the pricing
    # run. Use native run 0 for physical comparisons; retain the v1 meter separately for cash.
    base = ref[cols].copy()
    base[cols[:5]] = base[cols[:5]].apply(pd.to_numeric)
    valuation = unique(original, ['time','INTERCONNECTORID']).set_index(['time','INTERCONNECTORID'])
    base['v1_metered_mw'] = valuation.METEREDMWFLOW
    base['v1_losses_mw'] = valuation.MWLOSSES
    base['v1_intervention'] = valuation.INTERVENTION
    blocks = []
    for link in LINKS:
        x = base.xs(link['ic_id'], level='INTERCONNECTORID').reindex(times).copy()
        a, b = link['from_region'], link['to_region']
        x['asset'] = link['name']; x['price_from'] = prices[a]; x['price_to'] = prices[b]
        x['native_interval_end'] = ref.xs(link['ic_id'], level='INTERCONNECTORID').SETTLEMENTDATE
        x['intervention_period'] = ref.xs(link['ic_id'], level='INTERCONNECTORID').intervention_period
        x['admin_period'] = admin[a] | admin[b]
        blocks.append(x.reset_index())
    return pd.concat(blocks, ignore_index=True)


def oriented(x, sign):
    f = sign * x.MWFLOW
    c = sign * (x.EXPORTLIMIT if sign == 1 else x.IMPORTLIMIT)
    h = c - f
    spread = sign * (x.price_to - x.price_from)
    out = pd.DataFrame({'flow': f, 'limit': c, 'headroom': h, 'metered': sign * x.METEREDMWFLOW,
                        'loss_mw': x.MWLOSSES, 'spread': spread, 'origin_price': x.price_from if sign == 1 else x.price_to,
                        'destination_price': x.price_to if sign == 1 else x.price_from,
                        'setter': x.EXPORTGENCONID if sign == 1 else x.IMPORTGENCONID})
    out['forced_opposite'] = c.lt(0).where(c.notna()); out['counter_price'] = (f * spread).lt(0).where((f * spread).notna())
    out['near'] = (c.ge(0) & h.lt(np.maximum(10., .05 * c))).where(h.notna())
    for threshold in (5, 25, 50):
        out[f'near_{threshold}'] = (c.ge(0) & h.lt(threshold)).where(h.notna())
    out['flow_sign'] = np.sign(f)
    return out


def consume(flow, capacity, flow_pre, capacity_pre):
    gained, lost = flow - flow_pre, capacity_pre - capacity
    net = gained + lost
    positives = gained.clip(lower=0) + lost.clip(lower=0)
    label = np.select([net.isna(), net.le(0), gained.gt(2 / 3 * positives), lost.gt(2 / 3 * positives)],
                      ['censored', 'no net consumption', 'flow-led', 'limit-led'], default='mixed')
    return pd.DataFrame({'flow_growth_mw': gained, 'limit_contraction_mw': lost, 'consumed_mw': net, 'cause_class': label})


def spell_flags(binding):
    """On a native time index; unobserved ends remain unknown, including inside a spell."""
    idx = binding.index
    s = binding.reindex(pd.date_range(idx.min(), idx.max(), freq=FIVE))
    prior = s.eq(0).rolling(6, min_periods=6).sum().shift().eq(6)
    active = s.eq(1)
    return pd.DataFrame({'eligible': prior & s.notna(), 'onset': prior & active,
                         'binding_age_min': (active.groupby((~active).cumsum()).cumsum() * 5).where(active),
                         'release': s.eq(0) & active.shift(fill_value=False)}).reindex(idx)


def complete_means(series, freq):
    n = pd.Timedelta(freq) // FIVE
    grouped = series.resample(freq, closed='right', label='right')
    return grouped.mean().where(grouped.count().eq(n))


def pooled(values):
    signed = values.sum(axis=1, min_count=values.shape[1])
    return pd.DataFrame({'signed_cash': signed, 'positive_cash': signed.clip(lower=0), 'negative_cash': signed.clip(upper=0)})


def cash(month, phys):
    times = clock(month)
    st = unique(sliced(VAL / 'settlement/settled_compact.parquet', month), ['time', 'INTERCONNECTORID', 'REGIONID'])
    _, _, archival = inherited()
    baseline = archival.reindex(times)
    quarter = month.asfreq('Q'); frames, contributions = [], []
    for direction, (_, _, a, b) in DIRECTIONS.items():
        assets = [lk for lk in LINKS if direction in (lk['sra_fwd'], lk['sra_rev'])]
        physical_rows = [phys[phys.asset.eq(lk['name'])].set_index('time').reindex(times) for lk in assets]
        x = physical_rows[0]
        leg = oriented(x, 1 if a + '1' == assets[0]['from_region'] else -1)
        src, dst = leg.origin_price, leg.destination_price
        parts = []
        notional = assets[0]['name'] == 'Basslink'
        for lk, px in zip(assets, physical_rows):
            g = st[st.INTERCONNECTORID.eq(lk['ic_id']) & st.REGIONID.eq(a + '1')].set_index('time').reindex(times)
            if notional:
                effective = pd.read_csv(EVIDENCE / 'context/basslink_loss_shares.csv', parse_dates=['effective_date']).set_index('effective_date')
                share = effective.from_region_loss_share.reindex(times, method='ffill')
                prices = px[['price_from','price_to']].set_axis(['TAS1','VIC1'],axis=1)
                meter = px[['v1_metered_mw','v1_losses_mw']].set_axis(['METEREDMWFLOW','MWLOSSES'],axis=1)
                r = asset_residue(prices, meter, 'TAS1', 'VIC1', share, 'METEREDMWFLOW')
                transfer = meter.METEREDMWFLOW * DIRECTIONS[direction][1]
                signed = r.where(transfer.gt(0), 0.).where(transfer.notna() & r.notna())
            else:
                signed = g.SURPLUSVALUE
            parts.append(signed.rename(lk['name']))
            contributions.append(pd.DataFrame({'asset':lk['name'], 'direction':direction, 'signed_asset_aud':signed,
                                               'settlement_run':np.nan if notional else g.SETTLEMENTRUNNO}).reset_index())
        out = pooled(pd.concat(parts, axis=1)); out['direction'] = direction; out['notional'] = notional
        out['origin_price'] = src; out['destination_price'] = dst; out['clipped'] = dst.clip(upper=CAP_STRIKE) - src.clip(upper=CAP_STRIKE)
        out['cap_difference'] = (dst - CAP_STRIKE).clip(lower=0) - (src - CAP_STRIKE).clip(lower=0)
        if not np.allclose(dst - src, out.clipped + out.cap_difference, atol=1e-9, rtol=0, equal_nan=True):
            raise ValueError(f'{month} {direction}: interval swap identity')
        if not notional:
            for side, col in [('pos','positive_cash'), ('neg','negative_cash')]:
                known = out[col].notna()
                if not np.allclose(out.loc[known,col], baseline.loc[known, direction+'_'+side], atol=1e-8, rtol=0):
                    raise ValueError(f'{month} {direction}: independent {side} cash differs from settled ledger')
        proportion, notional_terms = unit_proportion(direction,quarter)
        if notional != notional_terms:
            raise ValueError(f'{month} {direction}: settlement regime differs from entitlement')
        out['unit_cash'] = out.positive_cash * proportion
        out['metered_export_mwh'] = sum(px.METEREDMWFLOW * (1 if direction == lk['sra_fwd'] else -1) for lk, px in zip(assets, physical_rows)).clip(lower=0) / 12
        frames.append(out.reset_index())
    return pd.concat(frames, ignore_index=True), pd.concat(contributions, ignore_index=True)


REGION = {'TOTALDEMAND':'demand','SS_WIND_UIGF':'wind_available','SS_SOLAR_UIGF':'solar_available',
          'SS_WIND_CLEAREDMW':'wind','SS_SOLAR_CLEAREDMW':'solar','BDU_ENERGY_STORAGE':'reported_storage_mwh',
          'BDU_CLEAREDMW_GEN':'bdu_discharge','BDU_CLEAREDMW_LOAD':'bdu_charge',
          'RAISE6SECLOCALREQ':'raise6_local_req','LOWER6SECLOCALREQ':'lower6_local_req',
          'RAISE6SECLOCALDISPATCH':'raise6_enabled','LOWER6SECLOCALDISPATCH':'lower6_enabled',
          'RAISE6SECACTUALAVAILABILITY':'raise6_available','LOWER6SECACTUALAVAILABILITY':'lower6_available'}


def endpoints(month):
    x = native_run(month, 'DISPATCHREGIONSUM', 'REGIONID', REGION)
    x = x.rename(columns=REGION).rename(columns={'REGIONID':'region'})
    x[list(REGION.values())] = x[list(REGION.values())].apply(pd.to_numeric)
    x['region'] = x.region.str.removesuffix('1')
    x['residual'] = x.demand - x.wind - x.solar
    x['undispatched_available_mw'] = x.wind_available + x.solar_available - x.wind - x.solar
    cols = ['time','region','residual','undispatched_available_mw',*REGION.values()]
    return x[cols]


def stack(month):
    d = unique(pd.read_parquet(DATA / f'dispatch/{month}.parquet'), ['DUID','hour_start'])
    reg = pd.read_parquet(DATA / 'reference/unit_registry.parquet')
    good, missing = unit_hours(d[d.intervals.eq(12)], reg)
    partial = d[d.intervals.ne(12)][['DUID','hour_start','intervals']].assign(reason='partial unit-hour')
    unknown = missing[['DUID','hour_start']].assign(intervals=12, reason='no dated registry row')
    return good, pd.concat([partial, unknown], ignore_index=True)
