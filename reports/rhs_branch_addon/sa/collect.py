"""Screen the local monthly constraint solutions and collect bounded XML members."""

import argparse
import csv
import hashlib
import io
import json
import sys
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOLAR = ROOT / 'local_exports/rhs_8_56/solar'
sys.path.insert(0, str(SOLAR))
from replay import EQ, SHARED, readcase
from long_solar import archive

RAW = ROOT / 'data/rhs_replay/sa_branch_addon'
BUDGET = 160_000_000
TOL = 0.00005
BASE = 'https://www.nemweb.com.au/Data_Archive/Wholesale_Electricity/NEMDE/'
LEADS = (8, 10, 21, 42, 56)


def screen_month(path):
    names = ['SETTLEMENTDATE', 'RHS', 'MARGINALVALUE', 'GENCONID_EFFECTIVEDATE', 'GENCONID_VERSIONNO']
    records = []
    token = b',' + EQ.encode() + b','
    with ZipFile(path) as archive_, archive_.open(archive_.namelist()[0]) as stream:
        stream.readline()
        columns = stream.readline().decode().strip().split(',')
        positions = [columns.index(key) for key in names]
        for line in stream:
            if token not in line:
                continue
            row, = csv.reader([line.decode()])
            if row[columns.index('RUNNO')] == '1' and row[columns.index('INTERVENTION')] == '0':
                records.append([row[position] for position in positions])
    result = pd.DataFrame(records, columns=['end', 'mms_rhs', 'mms_marginal', 'effective', 'version'])
    result['end'] = pd.to_datetime(result.end, format='%Y/%m/%d %H:%M:%S')
    result = result.astype({'mms_rhs': float, 'mms_marginal': float, 'version': int}).sort_values('end')
    assert result.end.is_unique
    contiguous = result.end.diff().eq(pd.Timedelta(minutes=5))
    result['mms_change'] = result.mms_rhs.diff().where(contiguous)
    result['bypass_switch'] = result.mms_rhs.eq(10000).ne(result.mms_rhs.shift().eq(10000)) & contiguous
    return result


def fetch_range(url, day, spec):
    path = RAW / f'{day:%Y%m%d}_{spec}.bin'
    if not path.exists():
        available = BUDGET - sum(file.stat().st_size for file in RAW.glob('*.bin'))
        if spec.startswith('-'):
            size = int(spec[1:])
        else:
            lo, hi = map(int, spec.split('-'))
            size = hi - lo + 1
        if size > available:
            raise ValueError('SA XML range budget exhausted')
        blob, content_range = archive.fetch(url, spec, cap=size)
        bounds, total = content_range.removeprefix('bytes ').split('/')
        start, stop = map(int, bounds.split('-'))
        if len(blob) != size or stop - start + 1 != size or (not spec.startswith('-') and bounds != spec):
            raise ValueError(f'Unexpected range response {content_range}')
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        path.with_suffix('.json').write_text(json.dumps({'start': start, 'total': int(total), 'sha256': hashlib.sha256(blob).hexdigest()}))
    blob = path.read_bytes()
    meta = json.loads(path.with_suffix('.json').read_text())
    assert hashlib.sha256(blob).hexdigest() == meta['sha256']
    return meta['start'], blob


def maximum_components(xml, extracted):
    inputs = etree.fromstring(xml).find('NemSpdInputs')
    scada = {item.get('SpdID'): float(item.get('Value')) for item in inputs.iter('ScadaValues') if item.get('Can_Use_Value') == 'True'}
    readings = {'A': scada, 'I': {}, 'T': {}}
    for kind, tag, id_key in [('T', 'Trader', 'TraderID'), ('I', 'Interconnector', 'InterconnectorID')]:
        for item in inputs.iter(tag):
            initial = item.find(f'.//{tag}InitialCondition[@InitialConditionID="InitialMW"]')
            if initial is not None:
                readings[kind][item.get(id_key)] = float(initial.get('Value'))
    result = {}
    for maximum, equation_id in zip(['state_max', 'metro_max'], SHARED[1:3]):
        equation = inputs.find(f'.//GenericEquation[@EquationID="{equation_id}"]')
        stack = [(0.0, [])]
        for term in equation.iter('RHSTerm'):
            kind, operation, tag = [term.get(field) for field in ['SpdType', 'Operation', 'SpdID']]
            if kind == 'U':
                assert operation == 'MAX'
                other = stack.pop()
                stack[-1] = max(stack[-1], other, key=lambda item: item[0])
                continue
            coefficient = float(term.get('Multiplier'))
            if kind == 'C':
                point = (coefficient, [f'constant {coefficient:g}'])
            else:
                point = (coefficient * readings[kind].get(tag, float(term.get('Default'))), [f'{coefficient:g} × {tag}'])
            if operation == 'PUSH':
                stack.append(point)
            elif operation == 'MAX':
                stack[-1] = max(stack[-1], point, key=lambda item: item[0])
            else:
                assert operation is None
                value, components = stack[-1]
                stack[-1] = (value + point[0], components + point[1])
        (value, components), = stack
        assert abs(value - extracted[maximum]) < TOL
        result[maximum + '_winner'] = ' + '.join(components)
    day_tags = ['BNGSF1_IRAD_H', 'BNGSF2_IRAD_H', 'TBSF1_IRAD_H', 'NO_TBSF1_INV']
    result['day_flag_positive_inputs'] = ' | '.join(f'{tag}={scada[tag]:g}' for tag in day_tags if scada.get(tag, 0) > 0)
    return result


def replay_window(start, count, include_maxima=False):
    day = (start - pd.Timedelta(hours=4, minutes=5)).normalize()
    first_n = int((start - day - pd.Timedelta(hours=4)) / pd.Timedelta(minutes=5))
    assert 1 <= first_n <= first_n + count - 1 <= 288
    url = BASE + f'{day:%Y}/NEMDE_{day:%Y_%m}/NEMDE_Market_Data/NEMDE_Files/NemSpdOutputs_{day:%Y%m%d}_loaded.zip'
    tail_offset, tail = fetch_range(url, day, '-131072')
    buffer = io.BytesIO(tail)
    with ZipFile(buffer) as central_directory:
        index = central_directory.infolist()
    selected = {f'nemspdoutputs_{day:%Y%m%d}{n:03d}00.loaded' for n in range(first_n, first_n + count)}
    members = sorted([item for item in index if item.filename.lower() in selected], key=lambda item: item.header_offset)
    if len(members) != count:
        raise ValueError(f'Expected {count} members in {url}, received {len(members)}')
    lo = tail_offset + members[0].header_offset
    last = members[-1]
    next_offsets = [item.header_offset for item in index if item.header_offset > last.header_offset]
    hi = tail_offset + min(next_offsets) - 1 if next_offsets else tail_offset + last.header_offset + last.compress_size + 4096
    offset, block = fetch_range(url, day, f'{lo}-{hi}')
    buffer = io.BytesIO()
    buffer.seek(tail_offset - offset)
    buffer.write(tail)
    buffer.seek(0)
    buffer.write(block)
    records = []
    with ZipFile(buffer) as selected_zip:
        for member in members:
            blob = selected_zip.read(member.filename)
            if blob.startswith(b'PK'):
                with ZipFile(io.BytesIO(blob)) as nested:
                    blob = nested.read(nested.namelist()[0])
            row = readcase(blob, member.filename, url)
            if row is None:
                continue
            if include_maxima:
                row.update(maximum_components(blob, row))
            row['member_time'] = datetime(*member.date_time)
            row['publication_cycle'] = day + pd.Timedelta(days=1, hours=4)
            row['end'] = pd.Timestamp(row['end']).tz_localize(None)
            assert abs(row['calculated_rhs'] - row['published_rhs']) < TOL
            records.append(row)
    return pd.DataFrame(records)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--screen', action='store_true')
    parser.add_argument('--capture', action='store_true')
    parser.add_argument('--anchors', action='store_true')
    parser.add_argument('--outage-audit', action='store_true')
    args = parser.parse_args()
    if args.screen:
        monthly = next((ROOT / 'data/constraint_pilot/raw').glob('*DISPATCHCONSTRAINT*202602*'))
        frame = screen_month(monthly)
        RAW.mkdir(parents=True, exist_ok=True)
        frame.to_csv(RAW / 'month_screen.csv', index=False)
        with monthly.open('rb') as stream:
            source_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
        summary = {
            'source': str(monthly.relative_to(ROOT)),
            'sha256': source_hash,
            'rows': len(frame),
            'first': str(frame.end.min()),
            'last': str(frame.end.max()),
            'effective_versions': frame[['effective', 'version']].drop_duplicates().to_dict('records'),
            'equation_rows_at_10000': int(frame.mms_rhs.eq(10000).sum()),
            'adjacent_rhs_10000_switches': int(frame.bypass_switch.sum()),
            'nonzero_marginal_rows': int(frame.mms_marginal.ne(0).sum()),
        }
        (HERE / 'month_screen.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
        print(summary)
    if args.capture:
        capture()
    if args.anchors:
        capture_anchors()
    if args.outage_audit:
        outage_audit()


def capture():
    windows = pd.read_csv(HERE / 'transition_windows.csv', parse_dates=['start'])
    records = []
    for window in windows.itertuples(index=False):
        target = replay_window(window.start, window.count, include_maxima=True)
        if target.empty:
            print(f'{window.window}: no supported equation rows', flush=True)
            continue
        print(f'{window.window}: {target.active_branch.value_counts().to_dict()}', flush=True)
        records.append(target.assign(window=window.window, role='delivery', lead_days=0, age_days=0, delivery_end=target.end))
    result = pd.concat(records, ignore_index=True)
    result.to_csv(HERE / 'transition_replays.csv', index=False)


def capture_anchors():
    windows = pd.read_csv(HERE / 'transition_windows.csv', parse_dates=['start'])
    windows = windows[windows.window.isin(['ordinary_dusk', 'late_bypass_on', 'late_bypass_off'])]
    path = HERE / 'transition_anchors.csv'
    records = [pd.read_csv(path, parse_dates=['end', 'delivery_end', 'origin'])] if path.exists() else []
    completed = set(zip(records[0].window, records[0].lead_days)) if records else set()
    for window in windows.itertuples(index=False):
        for lead in LEADS:
            if (window.window, lead) in completed:
                continue
            age = 2
            shift = pd.Timedelta(days=lead + age)
            origin = window.start.normalize() - pd.Timedelta(days=lead)
            states = replay_window(window.start - shift, window.count)
            if len(states) != window.count:
                raise ValueError(f'Incomplete same-clock anchor path for {window.window} at {lead} days')
            assert states.member_time.lt(origin).all() and states.publication_cycle.lt(origin).all()
            records.append(states.assign(window=window.window, role='anchor', lead_days=lead, age_days=age,
                                         delivery_end=states.end + shift, origin=origin))
            result = pd.concat(records, ignore_index=True)
            temp = path.with_suffix('.tmp')
            result.to_csv(temp, index=False)
            temp.replace(path)
            print(f'{window.window} {lead} days: {states.active_branch.value_counts().to_dict()}', flush=True)


def outage_audit():
    directory = ROOT / 'data/nos_regime_v1/raw/mmsdm'
    columns = ['OUTAGEID', 'ELEMENTID', 'STARTTIME', 'ENDTIME', 'ACTUAL_STARTTIME', 'ACTUAL_ENDTIME',
               'SUBMITTEDDATE', 'OUTAGESTATUSCODE', 'LASTCHANGED', 'COMPANYREFCODE', 'source_month', 'REASON']
    audits = []
    for month in ['202511', '202512', '202601', '202602']:
        source = directory / f'NETWORK_OUTAGEDETAIL_{month}.parquet'
        data = pd.read_parquet(source, columns=columns, filters=[('ELEMENTID', 'in', ['30793', '30794'])])
        features = data[data.OUTAGEID.isin(['985434', '987949'])].copy()
        if not features.empty:
            with source.open('rb') as stream:
                source_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
            features['source_sha256'] = source_hash
            audits.append(features)
    result = pd.concat(audits, ignore_index=True).sort_values(['OUTAGEID', 'source_month'])
    result['latest_test_origin'] = pd.to_datetime(result.STARTTIME).dt.normalize() - pd.Timedelta(days=min(LEADS))
    result['submitted_after_latest_origin'] = pd.to_datetime(result.SUBMITTEDDATE).gt(result.latest_test_origin)
    assert result.OUTAGEID.nunique() == 2 and result.submitted_after_latest_origin.all()
    result.to_csv(HERE / 'outage_audit.csv', index=False)


if __name__ == '__main__':
    main()
