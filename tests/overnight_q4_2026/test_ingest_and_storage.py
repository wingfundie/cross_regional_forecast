import hashlib
import io
import json
from datetime import date, datetime
from zipfile import ZipFile

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import requests

from overnight_q4_2026 import config as cfg
from overnight_q4_2026 import ingest as ing
from overnight_q4_2026 import storage


def zipped(files):
    data = io.BytesIO()
    with ZipFile(data, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return data.getvalue()


def native(report, table, cols, *records, version=3):
    prefix = f"{report},{table},{version},"
    return f"I,{prefix}{cols}\n" + "".join(f"D,{prefix}{r}\n" for r in records)


def price(when="2026/12/19 23:00:00"):
    return native(
        "DISPATCH",
        "PRICE",
        "SETTLEMENTDATE,REGIONID,INTERVENTION,RRP",
        f'"{when}",SA1,0,103.98765',
        f"{when},NSW1,1,99",
        "2026/12/19 21:00:00,QLD1,0,55",
    )


def test_window():
    day = pd.date_range("2026-10-01 12:00", "2026-10-02 12:00", freq="5min")
    assert sum(map(ing.retained, day)) == 108
    assert sum(ing.evening_date(t) == date(2026, 10, 1) for t in day) == 96
    assert not ing.retained(datetime(2026, 10, 1, 6))
    assert ing.retained(cfg.INGEST_START)
    assert ing.evening_date(cfg.INGEST_START) is None
    assert ing.evening_date(cfg.INGEST_END) == cfg.LAST_NIGHT
    assert ing.retained(cfg.INGEST_END)
    assert not ing.retained(datetime(2026, 12, 20, 6, 5))
    assert not ing.retained(datetime(2026, 12, 20, 22, 5))
    assert (
        ing.evening_date(datetime.fromisoformat("2026-10-02T07:00:00+11:00"))
        == cfg.FIRST_NIGHT
    )


def test_storage_guard(tmp_path):
    (tmp_path / "tables").mkdir()
    (tmp_path / "tables" / "test").write_bytes(b"1234")
    assert storage.enforce_storage_guard(tmp_path, 4) == 4
    with pytest.raises(storage.StorageBudgetExceeded):
        storage.enforce_storage_guard(tmp_path, 3)
    with pytest.raises(storage.StorageBudgetExceeded):
        with storage.atomic_sink(tmp_path / "out", storage.Budget(tmp_path, 5)) as sink:
            sink.write(b"12")
    assert storage.directory_size(tmp_path) == 4


def test_manifest_atomic_and_resume(tmp_path):
    m = storage.Manifest(tmp_path)
    m.record("u", status="complete", outputs={"t": "x.parquet"})
    assert not m.complete("u")
    (tmp_path / "x.parquet").write_bytes(b"data")
    assert storage.Manifest(tmp_path).complete("u")
    original = m.path.read_bytes()
    m.limit = storage.directory_size(tmp_path)
    with pytest.raises(storage.StorageBudgetExceeded):
        m.record("v", status="failed")
    assert m.path.read_bytes() == original
    assert not list(tmp_path.glob("*.partial"))


def test_nested_zip_and_native_rows():
    raw = zipped(
        {
            "PUBLIC_DISPATCHIS_202612192300_01.zip": zipped({"a.CSV": price()}),
            "PUBLIC_DISPATCHIS_202612191405_02.zip": b"invalid daytime zip must never be read",
        }
    )
    with ZipFile(io.BytesIO(raw)) as archive:
        assert list(ing.archive_rows(archive, ("dispatch_price",))) == [
            (
                "dispatch_price",
                dict(
                    SETTLEMENTDATE="2026/12/19 23:00:00",
                    REGIONID="SA1",
                    INTERVENTION="0",
                    RRP="103.98765",
                ),
            )
        ]
    assert ing.keep_inner_zip("PUBLIC_DISPATCHIS_202612200610_123.zip")
    assert not ing.keep_inner_zip("PUBLIC_DISPATCHIS_202612200615_123.zip")
    with pytest.raises(ValueError, match="wrong row length"):
        list(
            ing.mms_rows(
                io.StringIO(price() + "D,DISPATCH,PRICE,3,invalid\n"), cfg.DISPATCH_IS
            )
        )


@pytest.mark.parametrize("kind", ["CONSTRAINT", "CONSTRAINT_SOLUTION"])
def test_constraint_filter(kind):
    data = native(
        "DISPATCH",
        kind,
        "SETTLEMENTDATE,CONSTRAINTID,INTERVENTION,RHS,LHS,MARGINALVALUE",
        *[
            "2026/10/03 22:05:00," + r
            for r in [
                "binding,0,100,0,-0.000002",
                "near,0,20,30,0",
                "ic,0,200,0,0",
                "discard,0,20,9,0.000001",
                "unknown,0,20,,0",
                "intervention,1,100,100,1",
            ]
        ],
    )
    assert [
        r["GENCONID"]
        for _, r in ing.mms_rows(io.StringIO(data), cfg.DISPATCH_IS, {"ic"})
    ] == ["binding", "near", "ic"]


def test_xml():
    node = (
        '<PriceSetting PeriodID="2026-10-02T04:05:00+10:00" RegionID="TAS1" Market="Energy" '
        'Price="96.50581" Unit="MURRAY" DispatchedMarket="ENOF" BandNo="5" Increase="1.06636" '
        'RRNBandPrice="90.5" BandCost="96.505807" />'
    )
    rows = list(
        ing.price_setter_rows(
            io.StringIO(
                "<SolutionAnalysis>"
                + node
                + node.replace("Energy", "R1SE")
                + node.replace("TAS1", "OTHER")
                + node.replace("04:05", "08:05")
                + "</SolutionAnalysis>"
            )
        )
    )
    assert len(rows) == 1
    df = ing.as_table(cfg.SETTERS, rows, "xml").to_pandas()
    assert df.PeriodID[0] == datetime(2026, 10, 2, 4, 5)
    assert df.RRNBandPrice[0] == 90.5 and pd.isna(df.BandPrice[0])
    assert df.BandNo[0] == "5"


def test_bidmove_next_day_unification():
    day = "2026/12/09 00:00:00"
    offer = "2026/12/08 15:03:00"
    end = "2026/12/10 04:00:00"
    daily = native(
        "BID",
        "BIDDAYOFFER_D",
        "SETTLEMENTDATE,DUID,BIDTYPE,OFFERDATE,REBIDEXPLANATION,PRICEBAND1,DIRECTION",
        f'{day},A,ENERGY,{offer},"hello, world",-500,GEN',
    )
    per = native(
        "BID",
        "BIDPEROFFER_D",
        "SETTLEMENTDATE,DUID,BIDTYPE,OFFERDATE,BANDAVAIL1,INTERVAL_DATETIME,DIRECTION",
        f"{day},A,ENERGY,{end},8,{end},GEN",
        f"{day},A,RAISE6SEC,{end},2,{end},GEN",
        f"{day},A,ENERGY,{end},2,2026/12/09 12:00:00,GEN",
        version=4,
    )
    monthly = native(
        "BID",
        "BIDPEROFFER_D",
        "SETTLEMENTDATE,DUID,BIDTYPE,DIRECTION,INTERVAL_DATETIME,OFFERDATE,BANDAVAIL1",
        f"{day},A,ENERGY,GEN,{end},{end},8",
    )
    units = native(
        "DISPATCH",
        "UNIT_SOLUTION",
        "SETTLEMENTDATE,INTERVENTION,DUID,INITIALMW,TOTALCLEARED",
        f"{end},0,A,4,6",
        f"{end},1,A,7,1",
        version=6,
    )
    records = list(ing.mms_rows(io.StringIO(daily + per + units), cfg.MMSDM))
    assert [t for t, r in records] == [
        "bid_day_offer",
        "bid_per_offer",
        "dispatch_load",
    ]
    assert records[1] == next(ing.mms_rows(io.StringIO(monthly), cfg.MMSDM))
    assert records[0][1]["REBIDEXPLANATION"] == "hello, world"
    assert records[1][1]["OFFERDATE"] != records[0][1]["OFFERDATE"]
    for t, r in records:
        result = ing.as_table(t, [r], "test")
        assert result.schema == storage.schema(t)
        assert result["SETTLEMENTDATE"].type == pa.timestamp("ns")
    assert result["TOTALCLEARED"].type == pa.float32()


class Client:
    def __init__(self):
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(url)
        r = requests.Response()
        r.status_code = 503 if len(self.calls) == 1 else 200
        r._content = zipped(
            {
                "native.csv": price(
                    "2026/12/19 23:05:00" if "two" in url else "2026/12/19 23:00:00"
                )
            }
        )
        r._content_consumed = True
        return r


def test_retry_prune_resume_and_incremental_consolidation(tmp_path, monkeypatch):
    client = Client()
    monkeypatch.setattr(ing.time, "sleep", lambda n: None)
    job = ing.Ingest(client, tmp_path)
    table = "dispatch_price"
    url = "https://example.test/one.zip"
    entry = job.source(url, (table,))
    assert len(client.calls) == 2
    assert (
        entry["raw_bytes"] > 0
        and entry["raw_zip_pruned"]
        and entry["extracted_rows"] == 1
    )
    assert len(entry["sha256"]) == hashlib.sha256().digest_size * 2
    assert entry["min_timestamp"] == entry["max_timestamp"] == "2026-12-19 23:00:00"
    assert not list(job.tmp.glob("*.zip"))
    output = job.consolidate(table)
    assert pq.ParquetFile(output).metadata.row_group(0).column(0).compression == "ZSTD"
    resumed = ing.Ingest(client, tmp_path)
    resumed.source(url, (table,))
    assert len(client.calls) == 2
    resumed.source("https://example.test/two.zip", (table,))
    resumed.consolidate(table)
    assert len(pd.read_parquet(output)) == 2
    assert not list(job.tmp.iterdir())
    assert (
        json.loads(job.manifest.path.read_text())[url]["outputs"][table]
        == "tables/dispatch_price.parquet"
    )
    output.unlink()
    assert not resumed.manifest.complete(url)


def test_weather_and_tail(tmp_path):
    raw = tmp_path / "weather.json"
    raw.write_text(
        json.dumps(
            dict(
                utc_offset_seconds=36000,
                hourly_units={"wind_speed_100m": "km/h"},
                hourly={
                    "time": ["2026-12-01T21:00", "2026-12-01T22:00"],
                    **{c: [10, 20] for c in ing.WEATHER_FIELDS},
                },
            )
        )
    )
    rows = list(ing.weather_rows(raw, "NSW1", "archive"))
    assert len(rows) == 3 and rows[1][1]["temp_c"] == 15
    stats = {
        t: {"missing_intervals": {"all": []}}
        for t in (*cfg.DISPATCH_IS, "dispatch_load", "bid_per_offer")
    }
    stats["dispatch_load"]["missing_intervals"]["all"] = ["2026-12-20 04:05:00"]
    tail = ing.tail_metadata(stats, ["Next_Day_Dispatch"])
    assert tail["partial"] and list(tail["missing_intervals"]) == ["dispatch_load"]


def test_standing_tables():
    data = native(
        "SPDICC",
        "NULL",
        "INTERCONNECTORID,EFFECTIVEDATE,VERSIONNO,GENCONID,FACTOR",
        "NSW1-QLD1,2026/11/01 00:00:00,1,C1,-0.33",
    )
    data += native(
        "PARTICIPANT_REGISTRATION",
        "DUDETAILSUMMARY",
        "DUID,REGIONID,START_DATE,END_DATE,TRANSMISSIONLOSSFACTOR",
        "A,NSW1,2026/11/01 00:00:00,2999/12/31 00:00:00,1.005",
    )
    a, b = list(ing.mms_rows(io.StringIO(data), cfg.MMSDM))
    assert a[0] == "spd_ic_constraint" and a[1]["FACTOR"] == "-0.33"
    assert b[1]["END_DATE"] is None and b[1]["END_DATE_RAW"].startswith("2999")


def test_missing_constraint_header_fails_and_prunes(tmp_path):
    client = Client()
    client.calls.append("skip simulated retry")
    job = ing.Ingest(client, tmp_path)
    url = "https://example.test/bad.zip"
    with pytest.raises(ValueError, match="Missing source tables"):
        job.source(url, ("dispatch_price", "dispatch_constraint"))
    entry = storage.Manifest(tmp_path).entries[url]
    assert entry["status"] == "failed" and entry["sha256"] and entry["raw_zip_pruned"]
    assert not list(job.tmp.iterdir())


def test_december_schedule(monkeypatch, tmp_path):
    job = ing.Ingest(None, tmp_path)
    job.sources["dispatch_load"].append("monthly")
    job.manifest.entries["monthly"] = {
        "coverage": {"dispatch_load": {"max_timestamp": "2026-12-01 00:00:00"}}
    }
    urls = {}

    def capture(url, tables, **kwargs):
        assert url not in urls
        urls[url] = kwargs

    def listing(client, url):
        if "DispatchIS" in url:
            return "\n".join(
                f"PUBLIC_DISPATCHIS_{t:%Y%m%d%H%M}_123.zip"
                for t in pd.date_range("2026-12-19", "2026-12-20 08:00", freq="5min")
            )
        prefix = url.split("/")[-2].upper()
        return "\n".join(
            f"PUBLIC_{prefix}_{t:%Y%m%d}_123.zip"
            for t in pd.date_range("2026-11-30", "2026-12-19")
        )

    monkeypatch.setattr(job, "source", capture)
    monkeypatch.setattr(ing, "fetch", listing)
    assert ing.december(job) == ["Next_Day_Dispatch", "Bidmove_Complete"]
    assert len([u for u in urls if "ARCHIVE" in u]) == 18
    current = [u for u in urls if "CURRENT/DispatchIS" in u]
    assert len(current) == 180
    assert current[0].endswith("202612190005_123.zip")
    assert current[-1].endswith("202612200600_123.zip")
    assert [v["after"] for v in urls.values() if v] == [datetime(2026, 12, 1)]
    assert len([u for u in urls if "Bidmove" in u]) == 19
    assert len([u for u in urls if "Next_Day" in u]) == 20
