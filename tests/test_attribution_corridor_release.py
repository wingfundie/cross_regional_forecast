"""Release gates operate on synthetic clocks and identities, not fitted or held-out results."""
import json
import zipfile

import pandas as pd
import pytest

from nemic.attribution import package, verify
from nemic.attribution.common import sha


def _quarter(monkeypatch):
    monkeypatch.setattr(verify, 'QUARTERS', ('2022Q1',))
    monkeypatch.setattr(verify, 'DIRECTIONS', {'QLDNSW': None, 'VICTAS': None})
    records, states, archive = [], [], []
    for d, names in [('QLDNSW', ['neither','Directlink only','QNI only','both','unknown']),
                     ('VICTAS',['nonbinding','binding','unknown'])]:
        key = dict(direction=d, notional=d=='VICTAS', quarter='2022Q1')
        n = 90*288
        records.append(dict(**key, eligible_intervals=n, cash_known_intervals=n, positive_cash=1234567890.4,
                            negative_cash=-7, signed_cash=1234567883.4, unit_cash=450))
        for i, name in enumerate(names):
            states.append(dict(**{k:(0 if i and k not in key else v) for k,v in records[-1].items()},state=name))
        archive.append(dict(**key, band='all', substate='all', quarter_intervals=n, ledger_total_aud=1234567890,
                            cash_per_unit_aud=450))
    return tuple(map(pd.DataFrame,(records,states,archive)))


def test_offsetting_state_errors_not_hidden_by_archive_rounding(monkeypatch):
    q,s,v = _quarter(monkeypatch)
    verify._cash_audit(q,s,v)  # Archive rounds to 10 significant digits; state partition does not.
    s.loc[0,['positive_cash','signed_cash']] += .02
    with pytest.raises(ValueError,match='state partition in A'):
        verify._cash_audit(q,s,v)


def test_duplicate_quarter_cannot_replace_missing_notional(monkeypatch):
    q,s,v = _quarter(monkeypatch)
    with pytest.raises(ValueError,match='duplicate, missing or unexpected'):
        verify._cash_audit(pd.concat([q.iloc[:1]]*2),s,v)


def test_missing_zero_cash_state_is_not_exhaustive(monkeypatch):
    q,s,v = _quarter(monkeypatch)
    with pytest.raises(ValueError,match='physical-state partition'):
        verify._cash_audit(q,s[s.state.ne('both')],v)


@pytest.mark.parametrize('deps', ["<img srcset='small.png 1x, https://invalid.example/image 2x'>",
                                  "<div style=\"background:url(https://invalid.example/image)\"></div>",
                                  "<link rel='stylesheet' href='styles.css'>"])
def test_offline_gate_includes_secondary_sources(tmp_path,monkeypatch,deps):
    monkeypatch.setattr(verify,'REPORT',tmp_path)
    (tmp_path/'small.png').touch()
    (tmp_path/'styles.css').write_text("@import 'https://invalid.example/fonts.css';")
    (tmp_path/'report.html').write_text(deps)
    with pytest.raises(ValueError,match='non-offline'):
        verify.check_page('report.html')


def test_older_local_only_report_needs_no_corridor_caches(tmp_path,monkeypatch):
    report = tmp_path/'report'; report.mkdir()
    monkeypatch.setattr(verify,'ROOT',tmp_path); monkeypatch.setattr(verify,'REPORT',report)
    (report/'report.html').write_text('<h2 id="methods">Methods</h2><a href="#methods">Methods</a>')
    (report/'report.md').write_text('Methods and scope.')
    index={p.relative_to(tmp_path).as_posix():verify.manifest_sha(p) for p in report.iterdir()}
    (report/'manifest.json').write_text(json.dumps({'sha256':index}))
    verify.main([])
    (report/'report.md').write_text('Modified after rendering.')
    with pytest.raises(ValueError,match='hash mismatch'):
        verify.main([])


def test_public_data_cannot_leak_machine_path_or_query_credential(tmp_path):
    target=tmp_path/'sources.csv'
    target.write_text('data:image/png;base64,'+'AkIa'+'aAbB'*4)
    verify._privacy(target)
    for bad in ('C:'+r'\Users\Example\secret.csv','https://example.org/archive?access_'+'token=sample12345678','AK'+'IA'+'A1'*8):
        target.write_text('source\n'+bad)
        with pytest.raises(ValueError,match='private path or credential'):
            verify._privacy(target)


def test_missing_release_zip_never_implies_membership(tmp_path,monkeypatch):
    monkeypatch.setattr(package,'OUT',tmp_path)
    path = tmp_path/'legacy.zip'
    with zipfile.ZipFile(path,'w') as archive:
        archive.writestr('INDEX.csv','path,bytes,sha256\ndata/v1.csv,3,'+'0'*64+'\n')
    record={'zips':{path.name:{'sha256':sha(path)}, 'unavailable.zip':{'sha256':'1'*64}}}
    assert package._released_members(record)=={(path.name,'data/v1.csv'):'0'*64}
    record['zips'][path.name]['sha256']='1'*64
    with pytest.raises(ValueError,match='differs from recorded release'):
        package._released_members(record)


def test_directional_reader_claim_cannot_use_parallel_path_numbers(tmp_path,monkeypatch):
    from bs4 import BeautifulSoup
    monkeypatch.setattr(verify, 'REPORT', tmp_path)
    monkeypatch.setattr(verify, 'PAIRS', {('Directlink','QLDNSW')})
    ev = tmp_path/'evidence'; ev.mkdir()
    pd.DataFrame([dict(asset='Directlink', direction='QLDNSW', split='replication', effect=.013,
                       status='not replicated')]).to_csv(ev/'corridor_primary.csv', index=False)
    pd.DataFrame([dict(asset='Directlink', direction='QLDNSW', binding_intervals=1, known_intervals=280,
                       eligible_intervals=288, usable_days=1, eligible_days=1)]).to_csv(ev/'corridor_coverage.csv', index=False)
    text = ('<h2 id="corridor-directlink">Directlink</h2><ul><li>QLD to NSW: 1 confirmed binding intervals; '
            'status known for 280 of 288 intervals on 1 of 1 delivery days</li></ul>'
            '<h3 id="directlink-qldnsw">Pressure</h3><p>The replication difference in next-hour onset incidence '
            'was +1.30 percentage points (25 matched hours). Decision: not replicated.</p>')
    verify._printed_claims(BeautifulSoup(text,'html.parser'))
    with pytest.raises(ValueError,match='printed primary effect'):
        verify._printed_claims(BeautifulSoup(text.replace('+1.30','+4.70'),'html.parser'))


def test_null_input_becoming_available_invalidates_checkpoint(tmp_path,monkeypatch):
    monkeypatch.setattr(verify,'ROOT',tmp_path)
    native = tmp_path/'native.csv'
    verify._checked({'native.csv':None},sha,'source',nullable=True)
    native.write_text('observations\\n')
    with pytest.raises(ValueError,match='previously absent input'):
        verify._checked({'native.csv':None},sha,'source',nullable=True)
    index={'native.csv':sha(native)}
    native.write_text('changed\\n')
    with pytest.raises(ValueError,match='hash mismatch'):
        verify._checked(index,sha,'month',nullable=True)
