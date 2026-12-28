import hashlib
import io
import json
from zipfile import ZipFile, ZIP_DEFLATED

import pytest

from nemic import ingest
from nemic.valuation.acquire import extract_all


def archive(**entries):
    out = io.BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        for name, payload in entries.items():
            z.writestr(name, payload)
    return out.getvalue()


def test_streaming_keeps_member_order_versions_and_issue_times(monkeypatch):
    price = (b'\xef\xbb\xbfI,DISPATCH,PRICE,1,REGION,PRICE\r\n'
             b'D,DISPATCH,PRICE,1,"Q,LD",-20,extra\r\n'
             b'I,DISPATCH,PRICE,2,REGION,PRICE\r\nD,DISPATCH,PRICE,2,NSW\r\n')
    vintage = (b'C,AEMO,PREDISPATCHIS,,,2026/01/31,23:30:00\r\n'
               b'I,PREDISPATCH,INTERCONNECTOR_SOLN,1,MW\r\n'
               b'D,PREDISPATCH,INTERCONNECTOR_SOLN,1,-70\r\n')
    raw = archive(**{"one.csv": price, "two.ZIP": archive(**{"a.CSV": vintage})})
    assert list(ingest.members(io.BytesIO(raw))) == [price, vintage]
    original = ZipFile.read

    def no_csv_copy(self, name, *args, **kwargs):
        assert not name.lower().endswith(".csv")
        return original(self, name, *args, **kwargs)

    monkeypatch.setattr(ZipFile, "read", no_csv_copy)
    tables = ingest.extract(io.BytesIO(raw), ["DISPATCHPRICE", "PREDISPATCHINTERCONNECTORRES"])
    assert tables["DISPATCHPRICE"].values.tolist() == [["Q,LD", "-20"], ["NSW", ""]]
    assert tables["PREDISPATCHINTERCONNECTORRES"].values.tolist() == [["-70", "2026/01/31 23:30:00"]]
    assert extract_all(io.BytesIO(raw))["DISPATCH_PRICE"].equals(tables["DISPATCHPRICE"])


def test_valuation_retains_multiline_fields_and_replaces_invalid_bytes():
    data = b'I,SET,ITEM,1,NOTE\r\nD,SET,ITEM,1,"A\r\nB\xff"\r\n'
    raw = archive(**{"data.csv": data})
    assert extract_all(io.BytesIO(raw))["SET_ITEM"].iat[0, 0] == "A\r\nB\ufffd"
    with pytest.raises(UnicodeDecodeError):
        ingest.extract(io.BytesIO(raw))


def test_cached_download_rehashes_in_blocks(tmp_path, monkeypatch):
    monkeypatch.setattr(ingest, "RAW", tmp_path)
    monkeypatch.setattr(ingest, "DATA", tmp_path)
    path = tmp_path / "week.zip"
    monkeypatch.setattr(type(path), "read_bytes", lambda self: pytest.fail("whole file read"))
    for payload in (b"x" * (2**20 + 5), b"y" * (2**20 + 5)):
        path.write_bytes(payload)
        assert ingest.download("local/week.zip") == path
        record = json.loads((tmp_path / "manifest_records/week.zip.json").read_text())
        assert record["sha256"] == hashlib.sha256(payload).hexdigest()
        assert record["bytes"] == len(payload)
