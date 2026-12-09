"""Shared monthly MMS extraction. Never infer a negative observation from the outage selection."""
from __future__ import annotations

import json
import zipfile
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as csv
import pyarrow.parquet as pq

from nemic.attribution.common import reserve
from nemic.attribution.corridor_io import LINKS, NOS, OUTAGE, ROOT, VAL, WORK, archive, digest, save_json
from nemic.attribution.corridor_market import FIVE, clock, oriented, unique
from nemic.common import session
from nemic.constraint_longitudinal import archive_url

VKEY = ['CONSTRAINTID','EFFECTIVEDATE','VERSIONNO']
VALUES = ['LHS','RHS','MARGINALVALUE','VIOLATIONDEGREE']
RENAME = {'SETTLEMENTDATE':'time','GENCONID_EFFECTIVEDATE':'EFFECTIVEDATE','GENCONID_VERSIONNO':'VERSIONNO'}


def normal_keys(df):
    x = df.rename(columns={'GENCONID':'CONSTRAINTID', **RENAME})
    x['EFFECTIVEDATE'] = pd.to_datetime(x.EFFECTIVEDATE)
    x['VERSIONNO'] = pd.to_numeric(x.VERSIONNO)
    return x


@lru_cache(1)
def standing():
    directory = NOS / 'standing'
    factors = normal_keys(pd.read_parquet(directory / 'SPDINTERCONNECTORCONSTRAINT.parquet'))
    ids = [lk['ic_id'] for lk in LINKS]
    factors = factors[factors.INTERCONNECTORID.isin(ids)][VKEY+['INTERCONNECTORID','FACTOR']].copy()
    factors['FACTOR'] = pd.to_numeric(factors.FACTOR)
    factors = unique(factors, VKEY + ['INTERCONNECTORID'])
    eq = normal_keys(pd.read_parquet(directory / 'GENCONDATA.parquet', columns=['GENCONID',*VKEY[1:],'CONSTRAINTTYPE','LIMITTYPE','DESCRIPTION']))
    return factors, unique(eq, VKEY)


def coefficient(factor, sense):
    return (factor * sense.map({'<=':1, '>=':-1, 'LE':1, 'GE':-1})).replace(0, np.nan)


def acquire(month):
    path = archive(month)
    if path.is_file():
        return path
    url = archive_url(month,'DISPATCHCONSTRAINT')
    meta = WORK / 'receipts' / f'{month}.json'
    if meta.exists() and json.loads(meta.read_text()).get('status') in (403, 429):
        return None
    # No automatic network retries, including redirects to a quota notice.
    from datetime import datetime, timezone
    import requests
    s = session(); s.mount('https://', requests.adapters.HTTPAdapter(max_retries=0))
    try:
        with s.get(url, timeout=(10,90), stream=True) as r:
            record = {'url':r.url, 'status':r.status_code, 'received_utc':datetime.now(timezone.utc).isoformat(),
                      'headers':{k:v for k,v in r.headers.items() if k.lower() in ('content-type','content-length','etag','last-modified','retry-after')}}
            if not r.ok:
                save_json(meta, record); return None
            path.parent.mkdir(parents=True, exist_ok=True); tmp = path.with_suffix('.part')
            try:
                with tmp.open('wb') as f:
                    for block in r.iter_content(8 << 20):
                        reserve(len(block)); f.write(block)
                record.update(bytes=tmp.stat().st_size, raw_sha256=digest(tmp))
                if not zipfile.is_zipfile(tmp):
                    raise ValueError(f'{url}: response is not an MMS archive')
                tmp.replace(path); save_json(meta, record)
            finally:
                tmp.unlink(missing_ok=True)
    finally:
        s.close()
    return path


def batches(path, relevant, coverage):
    """Validate trailer and CRC on exhaustion. A time sentinel is counted before ID filtering."""
    fields = ['SETTLEMENTDATE','RUNNO','INTERVENTION','CONSTRAINTID','GENCONID_EFFECTIVEDATE','GENCONID_VERSIONNO',*VALUES,'DISPATCHINTERVAL','DUID','LASTCHANGED']
    ids = pa.array(sorted(relevant)); trailer = []
    def invalid(row):
        if row.text.startswith('C,"END OF REPORT",') or row.text.startswith('C,END OF REPORT,'):
            trailer.append(int(row.text.rsplit(',',1)[-1])); return 'skip'
        return 'error'
    types = {k: pa.float64() if k in VALUES else pa.string() for k in fields}
    seen = 0
    WORK.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=WORK) as scratch, zipfile.ZipFile(path) as z:
        name, = [n for n in z.namelist() if n.upper().endswith('.CSV')]
        with z.open(name) as f:
            reader = csv.open_csv(f, read_options=csv.ReadOptions(skip_rows=1, block_size=8<<20),
                parse_options=csv.ParseOptions(invalid_row_handler=invalid),
                convert_options=csv.ConvertOptions(include_columns=fields, column_types=types, strings_can_be_null=True))
            remaining = 0
            for batch in reader:
                seen += batch.num_rows
                price = pc.and_(pc.equal(batch['RUNNO'], '1'),pc.equal(batch['INTERVENTION'],'0'))
                for item in pc.value_counts(pc.filter(batch['SETTLEMENTDATE'],price)).to_pylist():
                    stamp = item['values']; coverage[stamp] = coverage.get(stamp,0) + item['counts']
                b = batch.filter(pc.is_in(batch['CONSTRAINTID'], value_set=ids))
                days = pc.utf8_slice_codeunits(b['SETTLEMENTDATE'], start=0, stop=10)
                for day in pc.unique(days).to_pylist():
                    # Archives can interleave later pricing runs for earlier timestamps.
                    # Day partitioning puts conflicting keys in the same deduplication pass.
                    folder = Path(scratch) / day.replace('/','-')
                    folder.mkdir(exist_ok=True)
                    table = pa.Table.from_batches([b.filter(pc.equal(days, day))])
                    buf = pa.BufferOutputStream()
                    pq.write_table(table,buf,compression='zstd')
                    compressed = buf.getvalue()
                    if len(compressed) > remaining:
                        remaining = max(32 << 20,len(compressed)); reserve(remaining)
                    with (folder / f'{seen}.parquet').open('wb') as target:
                        target.write(compressed)
                    remaining -= len(compressed)
        if trailer != [seen + 3]:
            raise ValueError(f'{path.name}: {seen} data records, MMS trailer {trailer}')
        for folder in sorted(Path(scratch).iterdir()):
            yield unique(pd.read_parquet(folder),fields[:4])


def selected(month):
    frames = []
    for n in ['constraint_observations','supplement_constraint_observations']:
        path = OUTAGE / (n + '.parquet')
        f = pd.read_parquet(path, columns=['time',*VKEY,*VALUES,'INTERVENTION','RUNNO'],
                            filters=[('time','>',month.start_time),('time','<=',(month+1).start_time)])
        frames.append(f)
    return unique(pd.concat(frames, ignore_index=True), ['time',*VKEY,'RUNNO','INTERVENTION'])


def invoked_ids(month):
    root = ROOT / 'data/constraint_qni_2y/standing'
    inv = pd.read_parquet(root / 'GENCONSETINVOKE.parquet', columns=['GENCONSETID','STARTINTERVALDATETIME','ENDINTERVALDATETIME'])
    # The open-ended 9999/12/31 sentinel is a valid MMS upper bound, outside pandas' ns range.
    start = inv.STARTINTERVALDATETIME.replace('', None)
    end = inv.ENDINTERVALDATETIME.replace('', None)
    sets = inv.loc[start.le((month+1).start_time.strftime('%Y/%m/%d %H:%M:%S')) &
                   (end.gt(month.start_time.strftime('%Y/%m/%d %H:%M:%S')) | end.isna()), 'GENCONSETID']
    membership = pd.read_parquet(root / 'GENCONSET.parquet', columns=['GENCONSETID','GENCONID'])
    return set(membership.loc[membership.GENCONSETID.isin(sets),'GENCONID'])


def observations(month, phys):
    factors, eq = standing()
    selected_rows = selected(month)
    path = acquire(month)
    times = clock(month)
    lookups, states, events = {}, {}, []
    by_asset = {lk['ic_id']:lk for lk in LINKS}
    eq = eq.set_index(VKEY, verify_integrity=True)
    factor_indexes = {asset: g.set_index(VKEY, verify_integrity=True)[['FACTOR']] for asset,g in factors.groupby('INTERCONNECTORID')}
    for lk in LINKS:
        x = phys[phys.asset.eq(lk['name'])].set_index('time').reindex(times)
        for sign in [1,-1]:
            key = (lk['ic_id'],sign); out = oriented(x,sign)
            out['intervention_period'] = x.intervention_period; out['admin_period'] = x.admin_period
            out['asset'] = lk['name']; out['direction'] = lk['sra_fwd' if sign == 1 else 'sra_rev']
            for col in ['setter_observed','matches_setter','version_missing','ambiguous','violation','discretionary']:
                out[col] = False
            out['setter_exact'] = False
            out['setter_effective'] = pd.NaT
            for col in ['VERSIONNO','FACTOR',*VALUES]:
                out['setter_'+col.lower()] = np.nan
            out['binding_count'] = 0; out['other_binding_count'] = 0
            lookups[key] = out.setter
            states[key] = out
    known = {a:set(g.CONSTRAINTID) for a,g in factors.groupby('INTERCONNECTORID')}
    setters = set(phys.IMPORTGENCONID.dropna()) | set(phys.EXPORTGENCONID.dropna())
    for asset, lk in by_asset.items():
        known[asset].update(phys.loc[phys.asset.eq(lk['name']), ['EXPORTGENCONID','IMPORTGENCONID']].stack().unique())
    ids = set(factors.CONSTRAINTID) | setters | invoked_ids(month) | set(selected_rows.CONSTRAINTID)
    cov = {}
    chunks = batches(path, ids, cov) if path else [selected_rows]
    for chunk in chunks:
        if path:
            chunk = normal_keys(chunk); chunk['time'] = pd.to_datetime(chunk.time)
        chunk = chunk[pd.to_numeric(chunk.RUNNO).eq(1) & pd.to_numeric(chunk.INTERVENTION).eq(0) & chunk.time.isin(times)]
        # A named setter without its publication is unknown even if the regional spread is wide.
        named = chunk[chunk.CONSTRAINTID.isin(setters) & chunk.MARGINALVALUE.notna()]
        for key, lookup in lookups.items():
            hit = named.CONSTRAINTID.eq(named.time.map(lookup))
            z = named.loc[hit].join(factor_indexes[key[0]],on=VKEY).join(eq[['CONSTRAINTTYPE']],on=VKEY).set_index('time')
            state = states[key]
            state.loc[z.index,'setter_observed'] = True
            state.loc[z.index,'setter_effective'] = z.EFFECTIVEDATE
            state.loc[z.index,'setter_exact'] = (key[1]*coefficient(z.FACTOR,z.CONSTRAINTTYPE)).gt(0)
            for col in ['VERSIONNO','FACTOR',*VALUES]:
                state.loc[z.index,'setter_'+col.lower()] = z[col].astype(float)
        active = chunk[chunk.MARGINALVALUE.abs().gt(1e-9) | chunk.MARGINALVALUE.isna() | chunk.VIOLATIONDEGREE.abs().gt(1e-9)].copy()
        if active.empty:
            continue
        obs = active.join(eq, on=VKEY)
        for asset,lk in by_asset.items():
            candidates = obs[obs.CONSTRAINTID.isin(known[asset])]
            if candidates.empty:
                continue
            g = candidates.join(factor_indexes[asset], on=VKEY)
            a = coefficient(g.FACTOR,g.CONSTRAINTTYPE)
            unknown = g.FACTOR.isna() | g.CONSTRAINTTYPE.isna() | g.MARGINALVALUE.isna()
            for sign in (1,-1):
                key = asset,sign; state = states[key]
                if unknown.any(): state.loc[g.loc[unknown,'time'].unique(),'version_missing'] = True
                amb = ~unknown & a.isna()
                if amb.any(): state.loc[g.loc[amb,'time'].unique(),'ambiguous'] = True
                directional = (sign*a).gt(0) & ~unknown
                z = g.loc[directional].copy()
                if z.empty: continue
                z['asset'] = lk['name']; z['direction'] = lk['sra_fwd' if sign == 1 else 'sra_rev']
                z['signed_factor'] = a[directional]; z['matches_setter'] = z.CONSTRAINTID.eq(z.time.map(lookups[key]))
                z['violation'] = z.VIOLATIONDEGREE.abs().gt(1e-9)
                z['discretionary'] = z.DESCRIPTION.fillna('').str.contains(r'negative residu|discretionary|discretional',case=False) | z.CONSTRAINTID.str.startswith('#R')
                for col in ['violation','discretionary','matches_setter']:
                    state.loc[z.loc[z[col],'time'].unique(),col] = True
                valid = z[~z.violation & ~z.discretionary & z.VIOLATIONDEGREE.notna() & z.MARGINALVALUE.abs().gt(1e-9)]
                counts = valid.groupby('time').size(); state.loc[counts.index,'binding_count'] += counts
                other = valid[~valid.matches_setter].groupby('time').size(); state.loc[other.index,'other_binding_count'] += other
                events.append(z[['time','asset','direction',*VKEY,'CONSTRAINTTYPE','DESCRIPTION','LIMITTYPE','RUNNO','INTERVENTION','FACTOR','signed_factor',*VALUES,'matches_setter','discretionary','violation']])
    sentinel = pd.Series(cov,dtype='int64',name='source_rows'); sentinel.index = pd.to_datetime(sentinel.index)
    for state in states.values():
        state['source_rows'] = sentinel.reindex(times); state['selected_archive_only'] = path is None
        state['version_missing'] |= state.setter_observed & ~state.setter_exact
        excluded = state[['intervention_period','admin_period','violation','discretionary']].any(axis=1)
        negative = state.source_rows.gt(0) & state.setter_observed & state.headroom.notna() & ~state.version_missing & ~state.ambiguous & ~excluded
        state['binding'] = np.where(excluded,np.nan,np.where(state.binding_count.gt(0),1.,np.where(negative,0.,np.nan)))
        state['reason'] = np.select([excluded,state.binding.eq(1),state.source_rows.isna(),state.version_missing,state.ambiguous,~state.setter_observed,state.headroom.isna()],
                                    ['excluded run or control','exact directional dual','no complete source run','missing factor, version or dual','ambiguous orientation','no published directional setter observation','missing physical telemetry'],default='observed covered run')
    yield 'directional', pd.concat([x.reset_index() for x in states.values()],ignore_index=True)
    yield 'binding_equations', pd.concat(events,ignore_index=True) if events else pd.DataFrame(columns=['time','asset','direction',*VKEY,*VALUES])
    yield 'observation_coverage', pd.DataFrame({'time':times,'pricing_run_rows':sentinel.reindex(times).to_numpy(),
        'selected_equations':selected_rows.groupby('time').CONSTRAINTID.nunique().reindex(times).to_numpy()})
