"""Dependency-addressed monthly artifacts and bounded writes for the corridor study."""
from __future__ import annotations

import hashlib
import io
import json
import os
import sqlite3
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

import pandas as pd

from nemic.attribution.common import DATA, EVIDENCE, MONTHS, ROOT, manifest_sha, reserve, sha
from nemic.constraint_longitudinal import archive_url
from nemic.experiments.constraint_pressure_v2 import load_cfg

WORK = DATA / 'corridors'
PROTOCOL = ROOT / 'execution/congestion_attribution_v1/CORRIDOR_PROTOCOL.md'
VAL = ROOT / 'data/valuation_v2'
OUTAGE = ROOT / 'data/line_outage_risk_v1'
NOS = ROOT / 'data/nos_binding_v1'
LINKS = load_cfg()['links']
NETWORK = MONTHS[MONTHS >= pd.Period('2024-09')]


def split(month):
    if pd.Period('2024-09') <= month <= pd.Period('2025-06'):
        return 'discovery'
    if pd.Period('2025-09') <= month <= pd.Period('2026-06'):
        return 'replication'
    return 'descriptive'


@contextmanager
def writer():
    WORK.mkdir(parents=True, exist_ok=True)
    reserve(8192)
    db = sqlite3.connect(WORK / 'writer.sqlite', timeout=0)
    try:
        db.execute('BEGIN EXCLUSIVE')
        yield
    finally:
        db.close()


def write_bytes(path, buf):
    reserve(len(buf))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part')
    try:
        with tmp.open('wb') as f:
            f.write(buf)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def save_table(path, frame):
    if path.suffix == '.csv':
        write_bytes(path, frame.to_csv(index=False, lineterminator='\n').encode())
    else:
        with io.BytesIO() as buf:
            frame.to_parquet(buf, index=False, compression='zstd')
            write_bytes(path, buf.getbuffer())


def save_json(path, obj):
    write_bytes(path, json.dumps(obj, sort_keys=True, indent=2, allow_nan=False).encode() + b'\n')


def rel(p):
    return p.relative_to(ROOT).as_posix()


def digest(p):
    st = p.stat()
    return _digest(p, st.st_size, st.st_mtime_ns)


@lru_cache(maxsize=None)
def _digest(path, size, mtime):
    return sha(path)


def fingerprint(paths):
    items = {rel(p): digest(p) if p.is_file() else None for p in sorted(set(paths))}
    return hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest(), items


def native(month, table):
    return sorted((ROOT / 'data/tables' / table).glob(f'*{month.strftime("%Y%m")}010000.parquet'))


def archive(month):
    name = archive_url(month, 'DISPATCHCONSTRAINT').split('/')[-1].replace('%23', '#')
    original = OUTAGE / 'raw/supplements' / name
    return original if original.is_file() else WORK / 'archives' / name


def dependencies(month):
    code = Path(__file__).parent
    paths = [*(code / n for n in ('corridors.py','corridor_io.py','corridor_market.py','bands.py')), code / 'common.py', code / 'stack.py', code / 'analysis.py',
             ROOT / 'nemic/valuation/settlement.py', ROOT / 'nemic/congestion/quarter.py',
             ROOT / 'nemic/experiments/constraint_pressure_v2.py', ROOT / 'configs/constraint_pressure_v2.json',
             ROOT / 'GLOSSARY.md', PROTOCOL, VAL / 'panel/prices.parquet', VAL / 'panel/interconnectors.parquet',
             VAL / 'settlement/settled_compact.parquet', VAL / 'settlement/directional_5min.parquet',
             EVIDENCE / 'context/basslink_loss_shares.csv', EVIDENCE / 'residue_bands_quarterly.csv',
             *native(month, 'DISPATCHPRICE'), *native(month, 'DISPATCHINTERCONNECTORRES')]
    if month in NETWORK:
        paths.extend([code / 'corridor_equations.py', *native(month, 'DISPATCHREGIONSUM'), DATA / f'dispatch/{month}.parquet',
                      DATA / f'dispatch/{month}.json', DATA / f'price_setter/{month}.parquet',
                      DATA / 'reference/unit_registry.parquet', ROOT / 'data/processed/drivers.parquet',
                      EVIDENCE / 'context/gas_daily.csv', EVIDENCE / 'context/sources.json',
                      OUTAGE / 'constraint_observations.parquet', OUTAGE / 'supplement_constraint_observations.parquet',
                      OUTAGE / f'supplements/DISPATCHCONSTRAINT_{month}.json', archive(month),
                      NOS / f'dispatchload/{month}.parquet', NOS / 'standing/GENCONDATA.parquet',
                      NOS / 'standing/SPDINTERCONNECTORCONSTRAINT.parquet', OUTAGE / 'outage_ledger.parquet',
                      ROOT / 'data/nos_regime_v1/episode_sets.parquet'])
        for link in LINKS:
            root = ROOT / f'data/constraint_{link["slug"]}_2y'
            paths.extend(root / 'months' / str(month) / (n + '.parquet') for n in
                         ['constraint_features_5min', 'unit_pressure_5min', 'unit_sensitivities'])
            paths.extend(root / 'standing' / (n + '.parquet') for n in ['GENCONSET', 'GENCONSETINVOKE'])
        paths.extend((VAL / 'tables/NEGATIVE_RESIDUE').glob(f'*{month.strftime("%Y%m")}010000*.parquet'))
    return paths


def sources():
    """Freeze data identities without computing an effect or treating a missing input as zero."""
    records, hashes = [], {}
    originals = {v['file'].removesuffix('.zip'): v for v in json.loads((ROOT / 'data/manifest.json').read_text())}
    for m in MONTHS:
        key, entries = fingerprint(dependencies(m))
        hashes[str(m)] = {'dependency_key': key, 'inputs': entries, 'split': split(m)}
        for product, units in [('DISPATCHPRICE', 'A$/MWh'), ('DISPATCHINTERCONNECTORRES', 'MW'), ('DISPATCHREGIONSUM', 'MW')]:
            files = native(m, product)
            if product == 'DISPATCHREGIONSUM' and m not in NETWORK:
                continue
            for p in files or [None]:
                meta = originals.get(p.stem, {}) if p else {}
                records.append(dict(month=str(m), publisher='AEMO', product=product, resolution='5 min', units=units,
                                    transformation='Pricing run; interval end in fixed UTC+10', source_url=meta.get('url'),
                                    native_bytes=meta.get('bytes'), raw_sha256=meta.get('sha256'), received_utc=None,
                                    local_input=rel(p) if p else None, input_sha256=digest(p) if p else None,
                                    status='cached' if p else 'not available'))
        if m in NETWORK:
            for product, path, metadata, resolution, units in [
                ('DISPATCHCONSTRAINT', archive(m), OUTAGE / f'supplements/DISPATCHCONSTRAINT_{m}.json', '5 min', 'equation native; dual A$/MWh'),
                ('DISPATCHLOAD', DATA / f'dispatch/{m}.parquet', DATA / f'dispatch/{m}.json', 'hour from 5 min', 'MW')]:
                meta = json.loads(metadata.read_text()) if metadata.exists() else {}
                expected = meta.get('raw_sha256') or meta.get('sha256')
                if path.is_file() and product == 'DISPATCHCONSTRAINT' and expected and digest(path) != expected:
                    raise ValueError(f'{m} {product}: cached original differs from receipt SHA-256')
                records.append(dict(month=str(m), publisher='AEMO', product=product, units=units, resolution=resolution,
                                    transformation='Complete source before filtering' if product == 'DISPATCHCONSTRAINT' else 'Dated unit registry; complete hours only',
                                    source_url=meta.get('url', archive_url(m, product)), native_bytes=path.stat().st_size if product == 'DISPATCHCONSTRAINT' and path.exists() else meta.get('bytes'),
                                    raw_sha256=expected, received_utc=meta.get('received_utc') or meta.get('retrieved_at'),
                                    local_input=rel(path), input_sha256=entries[rel(path)], status='cached' if path.is_file() else 'not available'))
    save_table(EVIDENCE / 'corridor_sources.csv', pd.DataFrame(records))
    save_json(WORK / 'sources.json', hashes)
    print(f'sources: {len(hashes)} months, {len(records)} source records', flush=True)
    return hashes


def checkpoint(month, build):
    key, inputs = fingerprint(dependencies(month))
    directory = WORK / str(month)
    meta = directory / 'checkpoint.json'
    if meta.exists():
        old = json.loads(meta.read_text())
        if key == old['dependency_key'] and all((ROOT / p).is_file() and digest(ROOT / p) == h for p, h in old['outputs'].items()):
            return
    outputs = {}
    for name, frame in build(month):
        path = directory / f'{name}.parquet'
        save_table(path, frame)
        outputs[rel(path)] = digest(path)
    save_json(meta, {'month': str(month), 'split': split(month), 'dependency_key': key, 'inputs': inputs, 'outputs': outputs})
    print(f'panel: {month}, {len(outputs)} checked artifacts', flush=True)
