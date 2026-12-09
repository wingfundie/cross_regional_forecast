"""Audit the released page, source/checkpoint chain, frozen comparisons and cash identities."""
import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import unquote, urlsplit

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

from nemic.attribution.common import DIRECTIONS, MONTHS, NOTIONAL_BEFORE, REPORT, ROOT, manifest_sha, sha

MONTH_NAMES = tuple(map(str, MONTHS))
NETWORK = MONTH_NAMES[MONTH_NAMES.index('2024-09'):]
QUARTERS = tuple(map(str, pd.period_range('2021Q4', '2026Q2', freq='Q')))
ASSETS = {'QNI': ('NSWQLD','QLDNSW'), 'Directlink': ('NSWQLD','QLDNSW'), 'VNI': ('NSWVIC','VICNSW'),
          'Heywood': ('SAVIC','VICSA'), 'Murraylink': ('SAVIC','VICSA'), 'Basslink': ('VICTAS','TASVIC')}
PAIRS = {(a,d) for a, directions in ASSETS.items() for d in directions}
CASH = ['positive_cash','negative_cash','signed_cash','unit_cash']
COUNTS = ['cash_known_intervals','eligible_intervals']
LOADS = {'script': ('src',), 'link': ('href',), 'img': ('src','srcset'), 'source': ('src','srcset'), 'iframe': ('src',),
         'audio': ('src',), 'video': ('src','poster'), 'object': ('data',), 'embed': ('src',), 'use': ('href','xlink:href'),
         'image': ('href','xlink:href'), 'base': ('href',), 'track': ('src',)}
PRIVATE = re.compile(r'(?i)(?:\b[a-z]:[/\\]+(?:users|documents and settings|temp|windows)[/\\]|/(?:Users|home)/[^/\s]+/|'
                     r'~[/\\]\.(?:ssh|aws|config)[/\\]|\\\\[A-Za-z0-9_-]+\\(?:users|homes|c\$)\\|'
                     r'(?:obsidian|local|skill|history|session|agent)://|-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|'
                     r'(?-i:github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{32,}|AKIA[A-Z0-9]{16})|'
                     r'\bBearer\s+[A-Za-z0-9._~+/=-]{18,}|https?://[^/\s:@]+:[^/\s@]+@|'
                     r'[?&](?:access_token|api_key|token|signature|x-amz-signature)=[^&\s"<>]{8,})')
HASH = re.compile(r'[0-9a-f]{64}')


def _path(rel):
    if not isinstance(rel, str) or not rel or any(c in rel for c in ('\\',':','\x00')) or PureWindowsPath(rel).drive or PurePosixPath(rel).is_absolute() or '..' in PurePosixPath(rel).parts:
        raise ValueError(f'invalid repository-relative artifact path: {rel!r}')
    path = ROOT / rel
    if not path.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError(f'artifact escapes repository: {rel}')
    return path


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _checked(mapping, digest, label, cache=None, nullable=False):
    _require(isinstance(mapping, dict) and mapping, f'{label}: empty or invalid hash manifest')
    for rel, expected in mapping.items():
        path = _path(rel)
        if nullable and expected is None:
            _require(not path.exists(), f'{label}: previously absent input now exists: {rel}')
            continue
        _require(isinstance(expected,str) and HASH.fullmatch(expected) and path.is_file(), f'{label}: missing artifact or invalid SHA-256: {rel}')
        if cache is not None:
            if rel not in cache:
                cache[rel] = digest(path)
            actual = cache[rel]
        else:
            actual = digest(path)
        _require(actual == expected, f'{label}: hash mismatch: {rel}')


def check_hashes():
    manifest = json.loads((REPORT / 'manifest.json').read_text('utf-8'))['sha256']
    _checked(manifest, manifest_sha, 'report')
    return len(manifest)


def _link(url, base, resource=False):
    u = urlsplit(url.strip())
    if u.scheme == 'data' and resource:
        return None
    if not resource and (u.scheme in ('http','https','mailto') or u.netloc and not u.scheme):
        return None
    if u.scheme or u.netloc or '\\' in u.path or u.path.startswith('/'):
        raise ValueError(f'{base.name}: non-offline or invalid URL: {url[:120]}')
    if u.path:
        target = (base.parent / unquote(u.path)).resolve()
        if not (target.is_relative_to(ROOT.resolve()) or target.is_relative_to(REPORT.resolve())) or not target.is_file():
            raise ValueError(f'{base.name}: broken local link: {url[:120]}')
        return target
    return None


def _css_urls(css):
    return [u.strip(" \t\r\n'\"") for u in re.findall(r'url\(\s*([^)]*)\)', css, re.I)] + re.findall(r'''@import\s+["']([^"']+)["']''', css, re.I)


def check_page(name, require_corridors=False):
    base = REPORT / name
    page = BeautifulSoup(base.read_text('utf-8'), 'html.parser')
    ids = {tag['id'] for tag in page.find_all(id=True)}
    styles = [(base, s.get_text()) for s in page.find_all('style')] + [(base, t['style']) for t in page.select('[style]')]
    for tag in page.find_all(list(LOADS)):
        for attr in LOADS[tag.name]:
            value = tag.get(attr, '').strip()
            if not value:
                continue
            urls = [value] if attr != 'srcset' else re.findall(r'(?:^|,\s*)(data:[^\s]+|[^,\s]+)', value)
            for url in urls:
                target = _link(url, base, resource=True)
                if target and target.suffix.lower() == '.css':
                    styles.append((target,target.read_text('utf-8')))
    seen = set()
    while styles:
        path, css = styles.pop()
        for url in _css_urls(css):
            target = _link(url, path, resource=True)
            if target and target.suffix.lower() == '.css' and target not in seen:
                seen.add(target)
                styles.append((target,target.read_text('utf-8')))
    anchors = links = 0
    for tag in page.find_all('a', href=True):
        href = tag['href']
        target = _link(href, base)
        if target:
            links += 1
        fragment = unquote(urlsplit(href).fragment)
        if fragment and (href.startswith('#') or target == base.resolve()):
            anchors += 1
            _require(fragment in ids, f'{name}: unresolved anchor #{fragment}')
    _require(not require_corridors or 'corridor-network' in ids, f'{name}: missing corridor network chapter')
    if 'corridor-network' in ids:
        _printed_claims(page)
    return anchors, links, len(page.select(".interactive-exhibit script[type='application/json']"))


def check_markdown():
    base = REPORT / 'report.md'
    text = base.read_text('utf-8')
    targets = set(re.findall(r'\]\(([^)\s]+)\)', text))
    targets |= set(re.findall(r'(?<![\w/.])((?:\.\./)*[\w./-]*evidence/[\w./-]+\.(?:csv|json))', text))
    return sum(_link(t, base) is not None for t in targets)


def _csv(name, fields=()):
    path = REPORT / 'evidence' / name
    frame = pd.read_csv(path)
    missing = set(fields) - set(frame)
    _require(not missing, f'{name}: missing columns {sorted(missing)}')
    return frame


def _keys(frame, cols, expected, label):
    keys = list(frame[cols].itertuples(index=False, name=None))
    actual = set(keys)
    _require(len(keys) == len(actual) and actual == expected,
             f'{label}: duplicate, missing or unexpected keys on {cols}; missing={sorted(expected-actual)[:4]}, extra={sorted(actual-expected)[:4]}')


def _close(a, b, tol, label):
    a, b = np.asarray(a,dtype=float), np.asarray(b,dtype=float)
    _require((np.isfinite(a) & np.isfinite(b) & (np.abs(a-b) <= tol)).all(), f'{label}: missing, nonfinite or outside tolerance')


def _cash_audit(q, states, reference):
    keys = ['direction','notional','quarter']
    expected = {(d,d in NOTIONAL_BEFORE,t) for d in DIRECTIONS for t in QUARTERS}
    _keys(q,keys,expected,'quarterly cash')
    archive = reference.loc[reference.band.eq('all') & reference.substate.eq('all')]
    _keys(archive,keys,expected,'archived all-band cash')
    cells = set()
    for d, n, t in expected:
        assets = sorted(a for a, sides in ASSETS.items() if d in sides)
        labels = {'nonbinding','binding','unknown'} if len(assets)==1 else {'neither','both','unknown',*(a+' only' for a in assets)}
        cells.update((d,n,t,s) for s in labels)
    _keys(states,[*keys,'state'],cells,'quarterly physical-state partition')
    counts = states[COUNTS]
    _require(counts.notna().all().all() and counts.ge(0).all().all() and (counts%1).eq(0).all().all() and counts.eligible_intervals.eq(counts.cash_known_intervals).all(),'state partition: incomplete cash coverage')
    _require(np.isfinite(states[CASH]).all().all(), 'state partition: missing observed cash or structural zero')
    _close(states.signed_cash, states.positive_cash+states.negative_cash,.01,'state signed cash')
    _require(states.positive_cash.ge(0).all() and states.negative_cash.le(0).all(), 'state partition: wrong sign')
    sums = states.groupby(keys)[CASH+COUNTS].sum().sort_index()
    q = q.set_index(keys).sort_index(); v = archive.set_index(keys).sort_index()
    _close(sums[CASH],q[CASH],.01,'state partition in A$')
    _close(sums[COUNTS],q[COUNTS],0,'state partition in intervals')
    _close(q.cash_known_intervals,q.eligible_intervals,0,'complete cash coverage')
    calendar = [sum(m.days_in_month*288 for m in MONTHS if str(m.asfreq('Q')) == t) for t in QUARTERS]
    _close(q.eligible_intervals,q.index.get_level_values('quarter').map(dict(zip(QUARTERS,calendar))),0,'full delivery clock')
    _close(q.eligible_intervals,v.quarter_intervals,0,'archive intervals')
    for new, old in [('positive_cash','ledger_total_aud'),('unit_cash','cash_per_unit_aud')]:
        magnitude = np.abs(v[old].to_numpy(dtype=float)); tol = np.full(len(v),.01); mask = magnitude > 0
        tol[mask] += .5 * 10**(np.floor(np.log10(magnitude[mask]))-9)
        _close(q[new],v[old],tol,'10-significant-digit v1 '+old)


def _coverage(cov, primary):
    _keys(cov,['asset','direction','month'],{(*pair,m) for pair in PAIRS for m in NETWORK},'binding coverage')
    _keys(primary,['asset','direction','split'],{(*pair,s) for pair in PAIRS for s in ('discovery','replication')},'primary tests')
    counts = cov[['known_intervals','binding_intervals','usable_days']]
    _require(np.isfinite(counts).all().all() and counts.ge(0).all().all() and (counts % 1).eq(0).all().all(), 'invalid coverage counts')
    days = pd.PeriodIndex(cov.month,freq='M').days_in_month
    _close(cov.eligible_intervals,days*288,0,'eligible interval clock'); _close(cov.eligible_days,days,0,'eligible days')
    _require((cov.binding_intervals.le(cov.known_intervals) & cov.known_intervals.le(cov.eligible_intervals) &
              cov.known_intervals.le(cov.usable_days*288) & cov.usable_days.le(cov.known_intervals) & cov.usable_days.le(cov.eligible_days)).all(), 'inconsistent known/binding/day counts')
    _require(cov.groupby('asset').binding_intervals.sum().gt(0).all(),'core research gate: incumbent without verified binding')
    _require(primary.status.isin(['untestable','not replicated','replicated association']).all() and primary.mechanism_status.notna().all(), 'missing primary disposition')
    _require(primary.loc[primary.status.ne('replicated association'),'reason'].notna().all(), 'missing primary suppression reason')
    for (a,d), group in primary.groupby(['asset','direction']):
        if not group.status.eq('replicated association').any():
            continue
        g = group.set_index('split'); r = g.loc['replication']; effect = g.effect
        ok = (group.status.eq('replicated association').all() and g.exposed_days.ge(20).all() and g.control_days.ge(20).all()
              and g.match_fraction.ge(.6).all() and g.max_abs_smd.le(.2).all() and effect.prod(skipna=False)>0
              and np.isfinite([r.ci_low,r.ci_high]).all()
              and r.ci_low <= r.ci_high and (r.ci_low>0 or r.ci_high<0) and 0 <= r.q_value <= .10)
        _require(ok,f'{a} {d}: replicated label fails protocol gates')


def _hash_table(frame, nullable=False):
    _require(not frame.path.isna().any() and frame.path.is_unique,'hash register has missing or repeated paths')
    return {r.path:None if nullable and pd.isna(r.sha256) else r.sha256 for r in frame.itertuples()}


def _confined_keys(paths, directory, label):
    _require(all(_path(rel).parent == directory for rel in paths),f'{label}: unexpected output location')


def _check_chain(work, report_hashes):
    def load(path):
        return json.loads(path.read_text('utf-8'))
    def rel(path):
        return path.relative_to(ROOT).as_posix()
    raw = {}
    def inputs(rec,label):
        mapping = rec['inputs']; key = hashlib.sha256(json.dumps(mapping,sort_keys=True).encode()).hexdigest()
        _require(rec['dependency_key'] == key, f'{label}: invalid dependency key')
        _checked(mapping,sha,label,raw,nullable=True)
        return mapping
    cmpfile = work/'comparison.json'; discfile = work/'discovery.json'
    comp, disc, sources = load(cmpfile), load(discfile), load(work/'sources.json')
    _require(rel(cmpfile) in report_hashes,'report did not commit the comparison manifest')
    _require(comp['months'] == list(MONTH_NAMES) and set(sources)==set(MONTH_NAMES),'comparison or source clock differs')
    _require(comp['discovery_sha256']==sha(discfile) and disc['months']==list(NETWORK[:10]),'missing or changed discovery freeze')
    required_inputs = set(rel(work/m/'checkpoint.json') for m in MONTH_NAMES)
    pins = lambda x: {p for p in x if p.endswith('/checkpoint.json')}
    _require(pins(comp['inputs']) == required_inputs and pins(disc['inputs']) == {rel(work/m/'checkpoint.json') for m in NETWORK[:10]},'wrong checkpoint cohort in comparison or discovery')
    frozen = inputs(disc,'discovery'); observed = dict(inputs(comp,'comparison'))
    _require(all(not any(f'/{m}/' in p for m in NETWORK[10:]) for p in frozen), 'discovery refers to post-discovery month')
    for m in MONTH_NAMES:
        rec = load(work/m/'checkpoint.json'); ins = inputs(rec,m)
        split = 'discovery' if m in NETWORK[:10] else 'replication' if m in NETWORK[-10:] else 'descriptive'
        _require(rec['month']==m and rec['split']==split and sources[m]=={'dependency_key':rec['dependency_key'],'inputs':ins,'split':split}, f'{m}: source/checkpoint provenance mismatch')
        outputs = rec['outputs']; names = {'physical','pools','signed_assets'}
        if m in NETWORK:
            names.update(('endpoints','units','unit_exclusions','directional','binding_equations','observation_coverage'))
        _require({rel(work/m/(n+'.parquet')) for n in names}.issubset(outputs),f'{m}: missing monthly table')
        _confined_keys(outputs,work/m,m); _checked(outputs,sha,m,raw)
        observed.update(ins); observed.update(outputs)
    outputs = comp['outputs']; ev = REPORT/'evidence'; hashes = rel(ev/'corridor_evidence_hashes.csv')
    _require(set(outputs)=={rel(p) for p in ev.glob('corridor_*.csv')},'comparison outputs do not cover all public corridor tables')
    _require(all(report_hashes.get(p)==v for p,v in outputs.items()),'public output missing from report manifest')
    _require(all(outputs.get(p)==v for p,v in disc['outputs'].items()) and rel(ev/'corridor_discovery_register.csv') in disc['outputs'],'frozen discovery output changed or missing')
    _require(_hash_table(_csv('corridor_evidence_hashes.csv',['path','sha256'])) == {p:v for p,v in outputs.items() if p!=hashes},'compact evidence hash register incomplete')
    prov = _csv('corridor_provenance.csv',['path','sha256','stage'])
    _require(prov.stage.notna().all() and _hash_table(prov,True)==observed,'public provenance does not match comparison and monthly checkpoint inputs/outputs')
    src = _csv('corridor_sources.csv',['publisher','product','units','resolution','transformation','source_url','received_utc','native_bytes','raw_sha256','local_input','input_sha256','status'])
    for row in src.dropna(subset=['input_sha256']).itertuples():
        _require(observed.get(row.local_input) == row.input_sha256, 'source register: native input hash mismatch')
    supplements = _csv('corridor_supplement_sources.csv',['publisher','product','status','source_url','received_utc','raw_sha256','local_input','transformation','units','resolution'])
    for row in supplements.dropna(subset=['local_input','raw_sha256']).itertuples():
        if row.status != 'metadata only':
            _require(observed.get(row.local_input)==row.raw_sha256,'supplement register: raw hash differs from identified input')


def _printed_claims(page):
    """Check reader-visible numbers against the evidence for this route, not its parallel sibling."""
    primary = _csv('corridor_primary.csv').query("split == 'replication'").set_index(['asset','direction'],verify_integrity=True)
    coverage = _csv('corridor_coverage.csv').groupby(['asset','direction']).sum(numeric_only=True)
    for a,d in sorted(PAIRS):
        heading = page.find(id=f'{a.lower()}-{d.lower()}')
        route = page.find(id='corridor-'+a.lower())
        _require(heading and route,f'missing report chapter for {a} {d}')
        c, r = coverage.loc[(a,d)], primary.loc[(a,d)]
        origin,dest = DIRECTIONS[d][2:]
        summary = route.find_next('ul')
        expected = (f'{origin} to {dest}: {c.binding_intervals:,.0f} confirmed binding intervals; status known for '
                    f'{c.known_intervals:,.0f} of {c.eligible_intervals:,.0f} intervals on {c.usable_days:,.0f} of {c.eligible_days:,.0f} delivery days')
        _require(summary and expected in summary.get_text(' ',strip=True),f'{a} {d}: printed coverage differs from evidence')
        change = f'{r.effect*100:+.2f} percentage points' if pd.notna(r.effect) else 'not estimable'
        para = heading.find_next('p')
        _require(para and f'incidence was {change} (' in para.get_text() and f'Decision: {r.status}.' in para.get_text(),
                 f'{a} {d}: printed primary effect or disposition differs from evidence')


def _privacy(path):
    if path.suffix.lower() in ('.csv','.md','.json','.html','.tsv','.txt','.py','.js','.css'):
        # Chunked search covers long chart/trace lines without loading them again.
        with path.open(encoding='utf-8') as stream:
            tail = ''
            while chunk := stream.read(1 << 20):
                value = tail+chunk
                _require(not PRIVATE.search(value), f'{path.name}: possible private path or credential; inspect locally')
                tail = value[-512:]


def check_corridors():
    from nemic.attribution.package import DOCS, _public_artifacts
    from nemic.attribution.chapters.corridor_network import EVIDENCE as report_tables
    ev = REPORT/'evidence'; work = ROOT/'data/congestion_attribution_v1/corridors'
    manifest = json.loads((REPORT/'manifest.json').read_text('utf-8'))['sha256']
    required = set(report_tables) | set('pool_state_monthly asset_cash_monthly price_band_quarterly cash_episode_days case_unit_terms equation_allocation_coverage offer_cases sources supplement_sources discovery_days discovery_trace persistence_pressure case_plants'.split())
    missing = [k for k in required if not (ev/f'corridor_{k}.csv').is_file()]
    _require(not missing,f'missing corridor evidence: {sorted(missing)}')
    _check_chain(work,manifest)
    q = _csv('corridor_pool_quarterly.csv',['direction','notional','quarter',*CASH,*COUNTS])
    st = _csv('corridor_pool_state_quarterly.csv',['direction','notional','quarter','state',*CASH,*COUNTS])
    _cash_audit(q,st,_csv('residue_bands_quarterly.csv'))
    aud = _csv('corridor_pool_reconciliation.csv',['direction','notional','quarter','reconciled_complete'])
    _keys(aud,['direction','notional','quarter'],set(q[['direction','notional','quarter']].itertuples(index=False,name=None)),'printed reconciliation')
    _require(aud.reconciled_complete.eq(True).all(),'unreconciled archival quarter')
    reg = _csv('corridor_basslink_regulated_quarter.csv',['direction','notional','quarter','unit_identity_error_aud'])
    _keys(reg,['direction','notional','quarter'],{(d,False,'2026Q3') for d in NOTIONAL_BEFORE},'separate regulated quarter')
    _close(reg.unit_identity_error_aud,0,.01,'regulated unit entitlement')
    _coverage(_csv('corridor_coverage.csv',['asset','direction','month','eligible_intervals','known_intervals','binding_intervals','eligible_days','usable_days']),
              _csv('corridor_primary.csv',['asset','direction','split','status','reason','mechanism_status']))
    release = DOCS/'corridor_release_inventory.csv'
    registered = _hash_table(pd.read_csv(release)); public = {r['path']:r['sha256'] for r in _public_artifacts()}
    _require(registered == public,'public release inventory missing, stale or includes unrelated artifacts')
    for rel in public:
        _privacy(_path(rel))
    _privacy(release)
    return len(registered)


def main(argv=None):
    argparse.ArgumentParser(prog='python -m nemic.attribution verify', description=__doc__).parse_args(argv)
    hashes = check_hashes()
    corridor_files = any((REPORT/'evidence').glob('corridor_*.csv'))
    anchors, links, charts = check_page('report.html',require_corridors=corridor_files)
    cited = check_markdown()
    manifest = json.loads((REPORT/'manifest.json').read_text('utf-8'))
    corridor_page = 'corridor-network' in (REPORT/'report.md').read_text('utf-8')
    corridor_files = corridor_files or any(p.endswith('/corridors/comparison.json') for p in manifest['sha256'])
    if corridor_files or corridor_page:
        _require(corridor_page, 'missing corridor report chapters')
        public = check_corridors()
        print(f'verify: {public} public release artifacts; frozen discovery, monthly dependencies, 12 directional comparisons and 152 cash cells verified')
    print(f'verify: {hashes} manifest hashes match; {charts} interactive charts; {anchors} page anchors, {links} local links and {cited} Markdown targets resolve')
