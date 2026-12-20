"""Regression tests for the bid stack MMSDM transport, streaming and storage."""

import hashlib
import io
import zipfile
from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import polars as pl
import pytest
import requests

from bidstack.ingest import http_stream as http
from bidstack.ingest import stage_a_runner as runner
from bidstack.ingest.compact_d import process_compact_d_month
from bidstack.ingest.dudetail_mlf import normalize_dudetailsummary
from bidstack.ingest.transform import (
    BAND_COLS, KNOT_COLS, PRICE_COLS, VRE_REGIME_COLS, compute_interval_rrn_curves,
    compute_vre_lgc_regimes, ladder_curves, unpack_uint16_mw, verify_additive_rollups,
)


def response(status, headers, data):
    r = MagicMock(status_code=status, headers=headers)
    r.__enter__.return_value = r
    r.iter_content.return_value = data
    return r


def test_mock_range_stream(monkeypatch):
    monkeypatch.setattr(http.time, "sleep", lambda _: None)
    def interrupted():
        yield b"ab"
        raise requests.ConnectionError()
    session = MagicMock()
    session.get.side_effect = [
        response(200, {"Content-Length": "6", "ETag": "abc"}, interrupted()),
        response(206, {"Content-Range": "bytes 2-5/6", "ETag": "abc"}, [b"cdef"]),
    ]
    stream = http.ResumableRangeStream("https://example.invalid", session=session)
    assert b"".join(stream) == b"abcdef"
    headers = session.get.call_args.kwargs["headers"]
    assert (headers["Range"], headers["If-Range"]) == ("bytes=2-", "abc")
    assert stream.stats.sha256 == hashlib.sha256(b"abcdef").hexdigest()
    assert stream.stats.retries == stream.stats.range_resumes == 1


@pytest.mark.parametrize("status,content_range", [(200, ""), (206, "bytes 1-4/5")])
def test_invalid_resume(monkeypatch, status, content_range):
    monkeypatch.setattr(http.time, "sleep", lambda _: None)
    session = MagicMock()
    session.get.side_effect = [
        response(200, {"Content-Length": "5"}, [b"ab"]),
        response(status, {"Content-Range": content_range}, [b"cde"]),
    ]
    stream = http.ResumableRangeStream("https://example.invalid", session=session)
    with pytest.raises(RuntimeError, match="Range"):
        b"".join(stream)
    assert stream.stats.sha256 == ""


def zipped(csv):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("note.txt", b"ignore")
        z.writestr("test.CSV", csv)
    data = buf.getvalue()
    session = MagicMock()
    session.get.return_value = response(200, {"Content-Length": str(len(data))},
                                        (data[i:i+7] for i in range(0, len(data), 7)))
    return session, hashlib.sha256(data).hexdigest()


def test_mmsdm_sections_quotes_filters_and_live_hash():
    session, sha = zipped('C,START\r\nI,BID,DAY,3,DUID,BIDTYPE,NOTE,PRICEBAND1\r\n'
                          'D,BID,DAY,3,A,ENERGY,"quoted, field",75\r\n'
                          'D,BID,DAY,3,B,FCAS,ENERGY,42\r\n'
                          'I,BID,DAY,4,BIDTYPE,DUID,PRICEBAND1,NOTE\r\n'
                          'D,BID,DAY,4,ENERGY,B,-50,"two\nlines"\r\nC,END')
    df, stats = runner.parse_mmsdm_csv_stream(
        "mock", keep_cols=("DUID", "PRICEBAND1"), numeric_cols=("PRICEBAND1",),
        filter_col="BIDTYPE", filter_val="ENERGY", session=session)
    assert stats.sha256 == sha
    assert df.to_dict("list") == {"DUID": ["A", "B"], "PRICEBAND1": [75, -50]}


def test_invalid_section():
    sess, _ = zipped("I,BID,DAY,3,DUID\nD,BID,PER,3,X\n")
    with pytest.raises(ValueError, match="I header"):
        runner.parse_mmsdm_csv_stream("mock", keep_cols=("DUID",), session=sess)


def test_real_period_header_layout_with_split_chunks():
    cols = ["SETTLEMENTDATE", "DUID", "BIDTYPE", "DIRECTION", "INTERVAL_DATETIME",
            "BIDSETTLEMENTDATE", "OFFERDATE", "PERIODID", "VERSIONNO", "MAXAVAIL",
            "FIXEDLOAD", "ROCUP", "ROCDOWN", "ENABLEMENTMIN", "ENABLEMENTMAX",
            "LOWBREAKPOINT", "HIGHBREAKPOINT", *BAND_COLS, "LASTCHANGED"]
    values = {k: "1" for k in cols}
    values.update(SETTLEMENTDATE='"2024/08/01 00:00:00"', DUID="UNIT", BIDTYPE="ENERGY",
                  DIRECTION="GEN", INTERVAL_DATETIME='"2024/08/01 04:05:00"',
                  OFFERDATE='"2024/08/01 03:56:51"', MAXAVAIL="6", BANDAVAIL8="6")
    row = "D,BID,BIDPEROFFER_D,3," + ",".join(values[c] for c in cols)
    raw = ("C,START\nI,BID,BIDPEROFFER_D,3," + ",".join(cols) + "\r\n" + row + "\r\n" +
           row.replace("ENERGY", "RAISE6SEC") + "\r\nC,END").encode()
    chunks = (raw[i:i+5] for i in range(0, len(raw), 5))
    result = pl.concat(list(runner._period_batches(chunks, runner.PER_KEEP_COLS,
                        ("MAXAVAIL", *BAND_COLS), "BIDTYPE", "ENERGY")))
    assert result.height == 1
    assert result["BANDAVAIL8"].item() == 6
    assert result["INTERVAL_DATETIME"].item() == pd.Timestamp("2024-08-01 04:05")


def test_ladder_kernel_matches_reference():
    rng = np.random.default_rng(34)
    prices = rng.integers(-150, 151, (50, 10)).astype(float)
    prices[:, 0] = 75
    indices = rng.integers(50, size=1000)
    vols = rng.integers(0, 70, size=(1000, 11))
    factors = rng.choice([1., .95, 1.05], size=50)
    lgc = rng.choice([0., 5., 45.], size=50)
    df = pd.DataFrame(prices[indices], columns=PRICE_COLS)
    df[["MAXAVAIL", *BAND_COLS]] = vols
    df["effective_lf"] = factors[indices]
    rrn = compute_interval_rrn_curves(df).iloc[:, :14]
    vre = compute_vre_lgc_regimes(df, lgc[indices])
    np.testing.assert_allclose(ladder_curves(prices, factors, lgc, indices, vols).T,
                               pd.concat([rrn, vre], axis=1).to_numpy())


def sample_month():
    day = pd.DataFrame([dict(SETTLEMENTDATE="2025-01-01", BIDTYPE="ENERGY", DIRECTION=side, DUID=u,
                             OFFERDATE="2024-12-31 11:01:01", **dict.fromkeys(PRICE_COLS, 75.))
                        for u, side in [("A", "GEN"), ("B", "GEN"), ("C", "GEN"), ("A", "LOAD")]])
    per = []
    for u, side in day[["DUID", "DIRECTION"]].values:
        for i in range(24):
            if i in (1, 13, 14):
                continue
            per.append(dict(SETTLEMENTDATE="2025-01-01", BIDTYPE="ENERGY", DIRECTION=side, DUID=u,
                            INTERVAL_DATETIME=pd.Timestamp("2025-01-01 15:05")+pd.Timedelta(minutes=5*i),
                            OFFERDATE="2025-01-01 10:00:00", MAXAVAIL=10., **dict.fromkeys(BAND_COLS, 1.)))
    dud = normalize_dudetailsummary(pd.DataFrame([
        dict(DUID=u, REGIONID="NSW1", START_DATE="2024-01-01", END_DATE="2999-01-01",
             DISPATCHTYPE="BIDIRECTIONAL" if u == "A" else "GENERATOR",
             TRANSMISSIONLOSSFACTOR=1., DISTRIBUTIONLOSSFACTOR=None, SECONDARY_TLF=.5)
        for u in "ABC"]))
    roster = pd.DataFrame([dict(DUID=u, model_entity="thermal" if u=="A" else "solar",
                                reporting_bucket="bucket", region_id="NSW1", is_vre_pool=u!="A",
                                cohort_tier="flagship" if u=="A" else "residual",
                                fuel="gas" if u=="A" else "solar",
                                valid_from="2024-01-01", valid_to="2026-01-01") for u in "ABC"])
    lgc = pd.DataFrame({"calendar_date": [pd.Timestamp("2025-01-01")], "lgc_spot_interp": [10.]})
    return day, pd.DataFrame(per), dud, roster, lgc


def test_parquet_rollups_and_reversible_gaps(tmp_path):
    result = process_compact_d_month(*sample_month())
    path = tmp_path / "station.parquet"
    result.entity_hourly_gen.to_parquet(path, compression="zstd", compression_level=9, index=False)
    hr = pd.read_parquet(path)
    assert hr.intervals.tolist() == [11, 11] and hr.partial_flag.all()
    assert len(result.entity_evening_hh_gen) == 6
    assert result.load_hourly.q_75.tolist() == [0]
    assert result.load_hourly.q_150.tolist() == [10]
    assert result.vre_lgc_hourly[list(VRE_REGIME_COLS)].sum(axis=1).item() == 20
    for col in ["maxavail_mw", "offered_mw", *KNOT_COLS]:
        assert hr[col+"_u16"].dtype == np.uint16
        hr[col] = unpack_uint16_mw(hr[col+"_u16"])
    audit = verify_additive_rollups(hr, time_col="hour_start", tol_mw=0)
    assert audit["max_regional_maxavail_mw"] == 30
    assert hr.q_75.sum() == 30
    assert result.flagship_10band_changes.interval_count.tolist() == [1, 11, 9]
    assert len(result.flagship_10band_daily) == 1


def test_fail_closed_on_metadata_and_native_duplicates():
    day, per, dud, roster, lgc = sample_month()
    roster.loc[2, "reporting_bucket"] = "different"
    with pytest.raises(ValueError):
        process_compact_d_month(day, per, dud, roster, lgc)
    with pytest.raises(ValueError, match="Duplicate native"):
        process_compact_d_month(day, pd.concat([per, per.iloc[:1]]), dud, sample_month()[3], lgc)


def test_midnight_effective_factors_and_price_identity():
    day, per, dud, roster, lgc = sample_month()
    day = day.iloc[:1]
    per = pd.concat([per.iloc[:1]] * 12, ignore_index=True)
    per["INTERVAL_DATETIME"] = pd.date_range("2025-01-01 23:35", periods=12, freq="5min")
    dud = dud.loc[dud.DUID == "A"]
    date = pd.Timestamp("2025-01-02")
    dud = pd.concat([dud.assign(end_ts=date), dud.assign(start_ts=date, lf_gen=.9)])
    r = process_compact_d_month(day, per, dud, roster, lgc)
    assert r.flagship_10band_changes.interval_count.tolist() == [6, 6]
    assert r.flagship_10band_changes.effective_lf.tolist() == [1, .9]
    assert r.entity_hourly_gen.empty
    assert r.entity_evening_hh_gen.empty


def test_pilot_gates_and_strict_projection_threshold():
    def month(ym, size):
        start = pd.Timestamp(ym.replace("_", "-") + "-01 04:00")
        end = start + pd.offsets.MonthBegin()
        packed = {"max_rollup_diff_mw": 0.0}
        audit = dict(first_interval_start=str(start), last_interval_start=str(end-pd.Timedelta(minutes=5)),
                     native_intervals=start.days_in_month*288, regions=list(runner.NEM_REGIONS),
                     unregistered_gen_duids=[], missing_lf_duids=[],
                     rollup_uint16_roundtrip=packed, rollup_evening_uint16=packed,
                     join=dict(input_per_rows=100, unmatched_rows=0, quarantined_multi_ladder_keys=0))
        return dict(month=ym, total_month_parquet_mb=3., audit=audit,
                    outputs={"flagship_10band/changes": {"bytes": size}},
                    sources={k: {"sha256": "a"*64, "bytes": 1} for k in
                             ("dudetailsummary", "biddayoffer_d", "bidperoffer_d")})

    results = {ym: month(ym, 1_500_000) for ym in runner.PILOT}
    assert runner._pilot(results)["passed"] and runner._pilot(results)["keep_10band"]
    results["2026_06"] = month("2026_06", 1_600_000)
    assert not runner._pilot(results)["keep_10band"]
    results["2026_06"]["audit"]["join"]["unmatched_rows"] = 1
    assert not runner._pilot(results)["passed"]


def test_http_csv_split_multibyte_and_crlf():
    data = "a,b\r\nD,\u00e9\nD,tail".encode()
    assert list(http.iter_csv_lines_from_chunks(iter(bytes([b]) for b in data))) == ["a,b", "D,\u00e9", "D,tail"]


def test_calendar_blocks_rejoin_the_trading_month_and_apply_95pct():
    result = {}
    for ym, gaps in [("2024_09", 9), ("2024_10", 4)]:
        first = pd.Timestamp(ym.replace("_", "-") + "-01 13:00")
        result[ym] = {"coverage": dict(expected_intervals=first.days_in_month*288,
                                       missing_interval_starts_nem=list(pd.date_range(first, periods=gaps, freq="5min")))}
    audit = runner._calendar_coverage(result)
    assert audit["B1_overnight"]["excluded_dates"] == ["2024-09-01", "2024-11-01"]
    assert audit["B3_solar_trough"]["excluded_dates"] == ["2024-09-01"]
    assert audit["B3_solar_trough"]["partial_dates"] == ["2024-10-01"]


def test_transition_zero_capacity_and_double_count_guard():
    day, per, dud, roster, lgc = sample_month()
    old = day.iloc[:1].assign(DUID="LEGACY")
    day = pd.concat([day, old], ignore_index=True)
    overlap = per[(per.DUID == "A") & (per.DIRECTION == "GEN")].assign(DUID="LEGACY", MAXAVAIL=0.)
    per = pd.concat([per, overlap], ignore_index=True)
    dud["STATIONID"] = dud.DUID
    dud = pd.concat([dud, dud.iloc[:1].assign(DUID="LEGACY", DISPATCHTYPE="GENERATOR",
                                               end_ts=pd.Timestamp("2025-01-01"))], ignore_index=True)
    r = process_compact_d_month(day, per, dud, roster, lgc)
    assert r.audit["bdu_transitions"][0]["overlapping_zero_mw"] == len(overlap)
    assert r.audit["unregistered_gen_rows"] == 0
    assert r.entity_hourly_gen.maxavail_mw_u16.sum() == 60
    per.loc[per.DUID.eq("LEGACY"), "MAXAVAIL"] = 1.
    with pytest.raises(ValueError, match="Overlapping BDU"):
        process_compact_d_month(day, per, dud, roster, lgc)

