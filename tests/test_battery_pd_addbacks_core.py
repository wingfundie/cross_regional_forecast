"""Core of battery_pd_addbacks: ingestion, replay, groups and add-backs.

The synthetic tests run a small fleet through every step, from fake NEMWEB files to the finished tables, with
answers worked out by hand. The local tests repeat the published 2026-12-20 study from data on this machine and
are skipped where that data is absent. No test can reach the network: sockets fail here and in worker processes.
"""
from __future__ import annotations

import importlib
import importlib.metadata
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from dataclasses import replace
from email.message import Message
from pathlib import Path

import pandas as pd
import pytest

import battery_pd_addbacks as package
from battery_pd_addbacks.classify import classify_fleet, daily_statistics, label_units, load_statistics
from battery_pd_addbacks.config import COLUMNS, HORIZON_KEYS, MEASURES, ROOT, SCOPES, Assumption, Window
from battery_pd_addbacks.ingest import (Report, cached_facts, file_sha256, load_prices, load_registry, resolve_day, shift,
                                        store_table, trading_days)
from battery_pd_addbacks.replay import load_horizons, read_offers, replay_day

ingest_module = importlib.import_module("battery_pd_addbacks.ingest")  # the package exports a function of this name

LEGACY = (ROOT / "data/battery_rebids_v1", ROOT / "reports/battery_rebids_v1")
needs_local_data = pytest.mark.skipif(not all(p.is_dir() for p in LEGACY), reason="the earlier study is not on this machine")


# --- no network ---------------------------------------------------------------------------------------------

BLOCK_SOCKETS = """
import socket

class Blocked(socket.socket):
    def __init__(self, *args, **kwargs):
        raise OSError("this test may not use the network")

def refuse(*args, **kwargs):
    raise OSError("this test may not use the network")

socket.socket, socket.getaddrinfo = Blocked, refuse
"""


@pytest.fixture(scope="module", autouse=True)
def offline(tmp_path_factory):
    """Make sockets fail in this process and, through ``sitecustomize``, in the workers it starts."""
    hook = tmp_path_factory.mktemp("offline")
    (hook / "sitecustomize.py").write_text(BLOCK_SOCKETS, encoding="utf-8")
    original = socket.socket, socket.getaddrinfo
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("PYTHONPATH", os.pathsep.join(filter(None, [str(hook), os.environ.get("PYTHONPATH")])))
        exec(BLOCK_SOCKETS, {})
        yield
    socket.socket, socket.getaddrinfo = original


# --- a small NEM --------------------------------------------------------------------------------------------
#
# Three registered batteries, one that is not in the register, and a coal unit. Offers repeat every day:
#   ALPHA1 (NSW1) reprices often, so each lead time sees a different version.
#   BRAVO1 (QLD1) makes one offer. Its 16:30 interval used an offer carried over from the day before.
#   DELTA1 (SA1)  moves 25 MW to $50 at 17:45, inside the final 30 minutes for intervals starting by 18:10.

DAY, DAYS = "2026-12-24", ("2026-12-22", "2026-12-23", "2026-12-24")
LADDER = (-1000, 0, 50, 100, 250, 300, 900, 1000, 5000, 15000)
REGISTER = {"ALPHA1": ("NSW1", 100), "BRAVO1": ("QLD1", 50), "DELTA1": ("SA1", 100)}  # region, MW
MWH = 20  # small enough for one day's discharge to pass the activity screen
OFFERS = {  # (unit, side) -> versions as (day offset, time, [(first period, last period, MAXAVAIL, {price: MW})])
    ("ALPHA1", "GEN"): [
        (-1, "12:00:00", [(1, 288, 100, {50: 1, 15000: 99})]),
        (-1, "12:30:00", [(1, 288, 100, {50: 2, 15000: 98})]),
        (-1, "13:00:01", [(1, 288, 100, {50: 3, 15000: 97})]),
        (-1, "17:55:00", [(1, 288, 100, {50: 4, 15000: 96})]),
        (0, "05:55:01", [(1, 288, 100, {50: 5, 15000: 95})]),
        (0, "14:00:00", [(1, 288, 100, {50: 6, 15000: 94})]),
        (0, "17:25:00", [(1, 288, 100, {50: 7, 15000: 93})]),
        (0, "17:45:00", [(1, 288, 100, {50: 8, 15000: 92})]),
        (0, "17:52:00", [(1, 167, 100, {50: 9, 15000: 91}), (168, 288, 60, {50: 30, 250: 40, 900: 50, 15000: 60})])],
    ("BRAVO1", "GEN"): [(-1, "09:00:00", [(1, 288, 40, {100: 20, 300: 15, 1000: 30})])],
    ("BRAVO1", "LOAD"): [(-1, "09:00:00", [(1, 288, 50, {50: 50})])],
    ("DELTA1", "GEN"): [(-1, "09:00:00", [(1, 288, 100, {15000: 100})]),
                        (0, "17:45:00", [(1, 288, 100, {50: 25, 15000: 75})])],
    ("DELTA1", "LOAD"): [(-1, "09:00:00", [(1, 288, 100, {50: 100})])],
    ("GHOST1", "GEN"): [(-1, "09:00:00", [(1, 288, 10, {50: 10})])],
    ("COAL1", "GEN"): [(-1, "09:00:00", [(1, 288, 500, {0: 500})])],
}
SERVICES = [side + speed for side in ("RAISE", "LOWER") for speed in ("REG", "1SEC", "6SEC", "60SEC", "5MIN")]


def moment(day: str, offset: int, clock: str) -> pd.Timestamp:
    return pd.Timestamp(f"{shift(day, offset)} {clock}")


def period_end(day: str, period: int, minutes: int = 5) -> pd.Timestamp:
    return moment(day, 0, "04:00:00") + pd.Timedelta(minutes=minutes * period)


def quoted(at: pd.Timestamp) -> str:
    return f'"{at:%Y/%m/%d %H:%M:%S}"'


def report(*tables: tuple, issued: str = "2026/12/24,04:05:00") -> bytes:
    """An AEMO report from (product, table, version, column names, rows)."""
    lines = [f"C,NEMP.WORLD,TEST,AEMO,PUBLIC,{issued},0000000000000001,TEST,0000000000000001"]
    for product, table, version, columns, rows in tables:
        lines.append(f"I,{product},{table},{version},{columns.replace(' ', ',')}")
        lines += [f"D,{product},{table},{version}," + ",".join(map(str, row)) for row in rows]
    return "\n".join([*lines, f'C,"END OF REPORT",{len(lines) + 1}', ""]).encode()


def zipped(name: str, data: bytes) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, data)
    return stream.getvalue()


def offer_file(day: str, offers: dict = OFFERS) -> bytes:
    ladders, ranges = [], []
    settled = quoted(pd.Timestamp(day))
    for (duid, side), versions in offers.items():
        for offset, clock, parts in versions:
            made = quoted(moment(day, offset, clock))
            why = '"17:25 P change in forecast prices\nI, see the log, page 2"'  # free text can hold a line break
            ladders.append([duid, "ENERGY", settled, made, why, *LADDER, side])
            for first, last, cap, volumes in parts:
                ranges.append([duid, "ENERGY", settled, made, first, last, cap, *(volumes.get(p, 0) for p in LADDER), side])
    ladders.append(["ALPHA1", "RAISEREG", settled, quoted(moment(day, -1, "12:00:00")), "", *LADDER, "GEN"])
    return report(
        ("BIDS", "BIDDAYOFFER", 1, "DUID BIDTYPE SETTLEMENTDATE OFFERDATE REBIDEXPLANATION "
         + " ".join(f"PRICEBAND{i}" for i in range(1, 11)) + " DIRECTION", ladders),
        ("BIDS", "BIDOFFERPERIOD_SPARSE", 2, "DUID BIDTYPE TRADINGDATE OFFERDATETIME PERIODID PERIODIDTO MAXAVAIL "
         + " ".join(f"BANDAVAIL{i}" for i in range(1, 11)) + " DIRECTION", ranges))


def dispatch_file(day: str) -> bytes:
    """Each interval uses the newest offer submitted by its start, with two exceptions for the tests to find."""
    solved, used = [], []
    for duid in ("ALPHA1", "BRAVO1", "DELTA1", "GHOST1", "COAL1"):
        for period in range(1, 289):
            end, start = period_end(day, period), period_end(day, period - 1)
            made = [(moment(day, offset, clock), parts) for offset, clock, parts in OFFERS[duid, "GEN"]]
            at, parts = [(at, parts) for at, parts in made if at <= start][-1]
            bid_day = pd.Timestamp(day)
            if (duid, period) == ("ALPHA1", 169):
                at, parts = made[6]  # dispatch used the 17:25 offer although two newer ones had arrived
            if (duid, period) == ("BRAVO1", 150):
                at, bid_day = moment(day, -2, "08:00:00"), pd.Timestamp(shift(day, -1))
            available = next(cap for first, last, cap, _ in parts if first <= period <= last)
            output = 12 if period <= 100 else 0
            storage = 5.5 if duid in ("ALPHA1", "DELTA1", "GHOST1") else ""  # BRAVO1 is registered but reports none
            regulation = 10 if duid == "BRAVO1" and period <= 144 else 0
            row = [quoted(end), duid, 0, output, output, available, 0, storage, storage, regulation, *[0] * 9]
            solved.append(row)
            if (duid, period) == ("ALPHA1", 10):  # an intervention adds a second run, which is the one that applied
                solved.append([quoted(end), duid, 1, output, 7, *row[5:]])
            used.append([quoted(end), duid, "ENERGY", quoted(bid_day), quoted(at)])
            used.append([quoted(end), duid, "RAISEREG", quoted(bid_day), quoted(at)])
    return report(
        ("DISPATCH", "UNIT_SOLUTION", 6, "SETTLEMENTDATE DUID INTERVENTION INITIALMW TOTALCLEARED AVAILABILITY "
         "MIN_AVAILABILITY INITIAL_ENERGY_STORAGE ENERGY_STORAGE " + " ".join(SERVICES), solved),
        ("DISPATCH", "LOCAL_PRICE", 1, "SETTLEMENTDATE DUID LOCAL_PRICE_ADJUSTMENT LOCALLY_CONSTRAINED",
         [[quoted(period_end(day, 100)), "DELTA1", 3.5, 1]]),
        ("DISPATCH", "OFFERTRK", 1, "SETTLEMENTDATE DUID BIDTYPE BIDSETTLEMENTDATE BIDOFFERDATE", used))


def price_file(day: str) -> bytes:
    """A$100 everywhere, except four SA1 peak intervals at A$400 on the middle day."""
    rows = [[quoted(period_end(day, period)), 1, region, 0,
             400 if (day, region) == (DAYS[1], "SA1") and 157 <= period <= 160 else 100, 0]
            for region in ("NSW1", "QLD1", "SA1", "TAS1", "VIC1") for period in range(1, 289)]
    return report(("DREGION", "", 3, "SETTLEMENTDATE RUNNO REGIONID INTERVENTION RRP MARKETSUSPENDEDFLAG", rows))


def predispatch_file(day: str) -> bytes:
    """A$500 in NSW1 and SA1 from 17:00 to 20:00, and A$90 otherwise. The run also covers today's last hours."""
    rows = [[2026122301, region, 0, 500 if region in ("NSW1", "SA1") and 27 <= half_hour <= 32 else 90,
             quoted(period_end(day, half_hour, 30))]
            for region in ("NSW1", "QLD1", "SA1", "TAS1", "VIC1") for half_hour in range(-20, 49)]
    issued = f"{pd.Timestamp(shift(day, -1)):%Y/%m/%d},13:02:19"
    return report(("PREDISPATCH", "REGION_PRICES", 1, "PREDISPATCHSEQNO REGIONID INTERVENTION RRP DATETIME", rows),
                  issued=issued)


def register_files() -> dict[str, bytes]:
    old, new, never = '"2020/01/01 00:00:00"', '"2026/11/01 00:00:00"', '"2999/12/31 00:00:00"'
    units = [[duid, old, never, "BIDIRECTIONAL", region, f"{duid}_S", "OWNER", "SCHEDULED", new]
             for duid, (region, _) in REGISTER.items()]
    units += [["COAL1", old, never, "GENERATOR", "NSW1", "COAL1_S", "OWNER", "SCHEDULED", new],
              ["ISLAND1", old, never, "BIDIRECTIONAL", "TAS1", "ISLAND1_S", "OWNER", "SCHEDULED", new],
              ["LATER1", '"2026/12/25 00:00:00"', never, "BIDIRECTIONAL", "NSW1", "LATER1_S", "OWNER", "SCHEDULED", new],
              ["GONE1", old, new, "BIDIRECTIONAL", "NSW1", "GONE1_S", "OWNER", "SCHEDULED", new]]
    ratings = [[duid, date, version, mw, MWH, new] for duid, (_, full) in REGISTER.items()
               for date, version, mw in ((old, 1, 1), (new, 9, 2), (new, 10, full))]  # version 10 follows version 9
    stations = [[f"{duid}_S", f'"{duid.title()} Station"', new] for duid in REGISTER]
    return {
        "DUDETAILSUMMARY": report(("PARTICIPANT_REGISTRATION", "DUDETAILSUMMARY", 4, "DUID START_DATE END_DATE DISPATCHTYPE "
                                   "REGIONID STATIONID PARTICIPANTID SCHEDULE_TYPE LASTCHANGED", units)),
        "DUDETAIL": report(("PARTICIPANT_REGISTRATION", "DUDETAIL", 6, "DUID EFFECTIVEDATE VERSIONNO MAXCAPACITY "
                            "MAXSTORAGECAPACITY LASTCHANGED", ratings)),
        "STATION": report(("PARTICIPANT_REGISTRATION", "STATION", 1, "STATIONID STATIONNAME LASTCHANGED", stations))}


class Response(io.BytesIO):
    def __init__(self, data: bytes, content_range: str = "") -> None:
        super().__init__(data)
        self.headers = Message()
        if content_range:
            self.headers["Content-Range"] = content_range


class FakeNemweb:
    """Stands in for ``urlopen``. ``files`` maps addresses to bytes and ``failures`` to errors to raise first."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.failures: dict[str, list[Exception]] = {}
        self.requests: list[urllib.request.Request] = []

    def publish(self, day: str) -> None:
        stamp, issue = day.replace("-", ""), shift(day, -1).replace("-", "")
        for folder, name, data in (
                ("Next_Day_Offer_Energy_SPARSE", f"PUBLIC_NEXT_DAY_OFFER_ENERGY_SPARSE_{stamp}_0000000555", offer_file(day)),
                ("Next_Day_Dispatch", f"PUBLIC_NEXT_DAY_DISPATCH_{stamp}_0000000555", dispatch_file(day)),
                ("Public_Prices", f"PUBLIC_PRICES_{stamp}0000_{stamp}040502", price_file(day)),
                ("PredispatchIS_Reports", f"PUBLIC_PREDISPATCHIS_{issue}1330_{issue}130219", predispatch_file(day))):
            self.files[f"{ingest_module.HOST}/Reports/CURRENT/{folder}/{name}.zip"] = zipped(f"{name}.CSV", data)

    def register(self, month: str = "202611") -> None:
        for table, data in register_files().items():
            self.files[f"{ingest_module.HOST}/Data_Archive/Wholesale_Electricity/MMSDM/{month[:4]}/MMSDM_{month[:4]}_{month[4:]}/"
                       f"MMSDM_Historical_Data_SQLLoader/DATA/PUBLIC_ARCHIVE%23{table}%23FILE01%23{month}010000.zip"] = \
                zipped(f"PUBLIC_ARCHIVE#{table}#FILE01#{month}010000.CSV", data)

    def address(self, fragment: str) -> str:
        return next(url for url in self.files if fragment in url)

    def open(self, request: urllib.request.Request, timeout: float) -> Response:
        url, span = request.full_url, request.get_header("Range")
        self.requests.append(request)
        if self.failures.get(url):
            raise self.failures[url].pop(0)
        listed = [u for u in self.files if u.startswith(url)] if url.endswith("/") else []
        if listed:
            return Response("".join(f'<A HREF="{u.removeprefix(ingest_module.HOST)}">x</A><br>' for u in listed).encode())
        if url not in self.files:
            raise urllib.error.HTTPError(url, 404, "Not Found", Message(), None)
        data = self.files[url]
        if span:
            first, last = map(int, re.fullmatch(r"bytes=(\d+)-(\d+)", span).groups())
            return Response(data[first:last + 1], f"bytes {first}-{min(last, len(data) - 1)}/{len(data)}")
        return Response(data)


@pytest.fixture
def nemweb(monkeypatch):
    site = FakeNemweb()
    site.register()
    monkeypatch.setattr(urllib.request, "urlopen", site.open)
    monkeypatch.setattr(ingest_module.time, "sleep", lambda seconds: None)
    return site


@pytest.fixture
def cfg(tmp_path):
    """The real configuration in an empty folder, so there is no earlier study, over a one-day history."""
    base = package.load_config(root=tmp_path)
    return replace(base, label_days=1, horizon_days=1, workers=1,
                   rules=replace(base.rules, screen_warmup_days=0))


@pytest.fixture
def one_day(cfg, nemweb):
    nemweb.publish(DAY)
    package.ingest(cfg)
    return cfg


def files_under(*folders: Path) -> dict[str, tuple[int, int]]:
    return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for folder in folders for p in folder.rglob("*") if p.is_file()}


# --- configuration and read-only paths ----------------------------------------------------------------------

def test_configuration_loads_and_rejects_an_unknown_group(tmp_path):
    cfg = package.load_config()
    assert (cfg.horizon_days, cfg.label_days, len(cfg.assumptions)) == (50, 90, 16)
    assert cfg.assumption("ERB02").central == "S1" and cfg.assumption("UNKNOWN").is_default
    raw = json.loads((ROOT / "configs/battery_pd_addbacks.json").read_text(encoding="utf-8"))
    raw["assumptions"]["ERB02"]["high"] = "S9"
    (tmp_path / "bad.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(package.IntegrityError, match="ERB02"):
        package.load_config(tmp_path / "bad.json")


@pytest.mark.parametrize("name, folder", [
    ("data", "data/battery_rebids_v1"), ("data", "data/battery_rebids_v1/daily"), ("data", "data"),
    ("data", "data/battery_pd_addbacks/../battery_rebids_v1"),
    ("report", "reports/battery_rebids_v1"), ("report", "reports/battery_rebids_v1/new"), ("report", "reports"),
    ("report", "reports/battery_pd_addbacks_v1/../battery_rebids_v1")])
def test_outputs_may_not_overlap_the_earlier_study(name, folder):
    paths = package.load_config().paths
    with pytest.raises(package.IntegrityError, match="read-only"):
        replace(paths, **{name: paths.root / folder})


# --- ingestion ----------------------------------------------------------------------------------------------

def test_ingest_prepares_a_day(cfg, nemweb):
    nemweb.publish(DAY)
    assert package.available_days(cfg) == ()
    result = package.ingest(cfg)
    assert result.added_days == package.available_days(cfg) == (DAY,)
    assert result.latest_day == DAY and result.unavailable == ()
    assert result.downloaded_bytes == sum(map(len, nemweb.files.values()))
    assert all(r.get_header("User-agent") == ingest_module.USER_AGENT for r in nemweb.requests)

    record = json.loads((cfg.paths.data / "state/sources/pd_20261223.json").read_text(encoding="utf-8"))
    assert record["path"] == "data/battery_pd_addbacks/source/archives/pd_20261223.zip"
    assert record["url"] == nemweb.address("PREDISPATCHIS")
    assert [s.key for s in resolve_day(cfg, DAY).sources] == \
        ["offers_20261224", "dispatch_20261224", "prices_20261224", "pd_20261223"]

    register = load_registry(cfg, DAY)
    assert register.mw.to_dict() == {duid: mw for duid, (_, mw) in REGISTER.items()}
    assert register.loc["BRAVO1", ["region", "participant", "name", "mwh"]].tolist() == ["QLD1", "OWNER", "Bravo1 Station", MWH]

    prices = load_prices(cfg, [DAY]).set_index(["region", "period"])
    assert len(prices) == 4 * 288 and not prices.suspended.any()
    assert prices.pd_rrp["NSW1"].loc[[156, 157, 192, 193]].tolist() == [90, 500, 500, 90]

    dispatch = pd.read_parquet(resolve_day(cfg, DAY).dispatch_table).set_index(["duid", "period"])
    assert len(dispatch) == 5 * 288
    assert (dispatch.target["ALPHA1", 10], dispatch.intervention.sum(), dispatch.local_code.sum()) == (7, 1, 1)
    assert (dispatch.bid_day["BRAVO1", 150], dispatch.bid_day["BRAVO1", 151]) == ("20261223", "20261224")
    assert dispatch.applied["ALPHA1", 168] == pd.Timestamp("2026-12-24 17:52:00")
    assert not list(cfg.paths.root.rglob("*.tmp"))
    assert not [p for p in cfg.paths.root.rglob("*.json") if b"\r" in p.read_bytes()]


def test_repeat_ingest_downloads_nothing_and_reports_unpublished_days(one_day, nemweb):
    before = files_under(one_day.paths.data)
    result = package.ingest(one_day, through="2026-12-25")
    assert (result.added_days, result.latest_day, result.downloaded_bytes) == ((), DAY, 0)
    assert result.unavailable == tuple(f"{kind} 2026-12-25: not published" for kind in ("offers", "dispatch", "prices", "pd"))
    assert files_under(one_day.paths.data) == before
    with pytest.raises(package.PipelineError, match="ISO date"):
        package.ingest(one_day, through="yesterday")


def test_a_day_missing_one_feed_is_not_added(cfg, nemweb):
    nemweb.publish(DAY)
    nemweb.publish("2026-12-25")
    del nemweb.files[nemweb.address("PUBLIC_PRICES_20261225")]
    result = package.ingest(cfg, through="2026-12-25")
    assert result.unavailable == ("prices 2026-12-25: not published",)
    assert package.ingest(cfg, through=DAY).added_days == (DAY,)
    assert not list(cfg.paths.data.rglob("*20261225*"))


def test_an_expired_forecast_is_read_from_its_archive_bundle(cfg, nemweb):
    """NEMWEB keeps Predispatch runs for about two weeks. Older ones are members of large weekly bundles."""
    nemweb.publish(DAY)
    nemweb.publish("2026-12-26")
    expired = nemweb.address("PUBLIC_PREDISPATCHIS_202612231330")
    member = nemweb.files.pop(expired)
    bundle = io.BytesIO()
    with zipfile.ZipFile(bundle, "w") as archive:
        archive.writestr("PUBLIC_PREDISPATCHIS_202612231300_20261223123219.zip", os.urandom(3 << 20))
        archive.writestr(expired.rsplit("/", 1)[1], member)
        archive.writestr("PUBLIC_PREDISPATCHIS_202612231400_20261223133219.zip", os.urandom(3 << 20))
    folder = f"{ingest_module.HOST}/Reports/ARCHIVE/PredispatchIS_Reports"
    nemweb.files[f"{folder}/PUBLIC_PREDISPATCHIS_20261213_20261219.zip"] = b""
    nemweb.files[f"{folder}/PUBLIC_PREDISPATCHIS_20261220_20261226.zip"] = bundle.getvalue()
    result = package.ingest(cfg, through=DAY)
    assert result.added_days == (DAY,)
    assert (cfg.paths.data / "source/archives/pd_20261223.zip").read_bytes() == member
    assert result.downloaded_bytes < 1 << 20  # only the one member was kept, and only its part of the file was read
    ranges = [r.get_header("Range") for r in nemweb.requests if "20261220_20261226" in r.full_url]
    assert ranges and None not in ranges


def test_temporary_failures_are_retried_and_a_damaged_file_is_not_kept(cfg, nemweb):
    nemweb.publish(DAY)
    offers = nemweb.address("SPARSE_20261224")
    nemweb.failures[offers] = [TimeoutError("slow"), urllib.error.HTTPError(offers, 503, "Busy", Message(), None)]
    intact = nemweb.files[nemweb.address("DISPATCH_20261224")]
    nemweb.files[nemweb.address("DISPATCH_20261224")] = intact[:-100]
    result = package.ingest(cfg)
    assert result.added_days == () and "damaged archive" in result.unavailable[0]
    assert not (cfg.paths.data / "state/sources/dispatch_20261224.json").exists()
    nemweb.files[nemweb.address("DISPATCH_20261224")] = intact
    assert package.ingest(cfg).added_days == (DAY,)
    assert [r.full_url for r in nemweb.requests].count(offers) == 3  # two failures and one success, never repeated


def test_an_altered_archive_is_refused(one_day):
    archive = resolve_day(one_day, DAY).offers.path
    data = bytearray(archive.read_bytes())
    data[len(data) // 2] ^= 1
    archive.write_bytes(data)
    with pytest.raises(package.IntegrityError, match="recorded hash"):
        replay_day(one_day, DAY)


# --- replay -------------------------------------------------------------------------------------------------

def test_replay_by_hand(one_day):
    table, audit = load_horizons(one_day, [DAY])
    assert table.shape == (3 * 60, 64) and table.period.agg(["min", "max"]).tolist() == [145, 204]
    offered = table.set_index(["duid", "period"])
    q300 = offered[[f"{h}_q300" for h in HORIZON_KEYS]].set_axis(HORIZON_KEYS, axis=1)

    # The interval ending 18:00 starts at 17:55, and a version submitted exactly at a cut-off counts.
    assert q300.loc[("ALPHA1", 168)].to_dict() == {
        "D1_1230": 2, "D1_1300": 2, "T24h": 4, "T18h": 4, "T12h": 4, "T6h": 5, "T3h": 6, "T1h": 6, "T30m": 7, "T15m": 7,
        "T5m": 8, "app": 60}
    # Bands of 30, 40, 50 and 60 MW fill up to a MAXAVAIL of 60 MW.
    assert offered.loc[("ALPHA1", 168), [f"app_{m}" for m in MEASURES]].tolist() == [60, 60, 30, 60, 60]
    assert offered.loc[("BRAVO1", 168), [f"app_{m}" for m in MEASURES]].tolist() == [40, 40, 20, 35, 40]

    # Dispatch used the 17:25 version at 18:05, so versions from 17:45 on were never standing for it.
    late = q300.loc[("ALPHA1", 169)]
    assert late[["T30m", "app"]].tolist() == [7, 7] and late[["T15m", "T5m"]].isna().all()

    # An offer carried over from an earlier trading day is flagged and left unresolved.
    assert offered.carry[offered.carry].index.tolist() == [("BRAVO1", 150)]
    assert q300.loc[("BRAVO1", 150)].isna().all() and q300.drop([("BRAVO1", 150), ("ALPHA1", 169)]).notna().all(axis=None)

    # GHOST1 stores energy but is not registered. BRAVO1 is registered and stays, though it reports no storage.
    assert audit.unregistered_units == ("GHOST1",) and "BRAVO1" in set(table.duid)
    assert (audit.replayed_days, audit.availability_mismatches) == ((DAY,), 0)
    assert audit.max_applied_diff_mw is None and audit.max_t30_diff_mw is None  # nothing to compare with


def test_replay_is_reused_until_an_input_changes(one_day):
    assert load_horizons(one_day, [DAY])[1].replayed_days == (DAY,)
    assert load_horizons(one_day, [DAY])[1].replayed_days == ()
    assert load_horizons(one_day, [DAY], force=True)[1].replayed_days == (DAY,)
    table = resolve_day(one_day, DAY).dispatch_table
    pd.read_parquet(table).assign(avail=lambda t: t.avail + (t.duid == "DELTA1") * 5).to_parquet(table, index=False)
    _, audit = load_horizons(one_day, [DAY])
    assert (audit.replayed_days, audit.availability_mismatches) == ((DAY,), 60)
    path = replay_day(one_day, DAY)
    path.write_bytes(path.read_bytes() + b" ")
    assert load_horizons(one_day, [DAY])[1].replayed_days == (DAY,)


@pytest.mark.parametrize("failing", [".parquet", ".json"])
def test_an_interrupted_write_is_never_taken_as_valid(one_day, monkeypatch, failing):
    replace_file = os.replace

    def interrupted(source, target):
        if Path(target).suffix == failing:
            raise KeyboardInterrupt
        replace_file(source, target)

    path = replay_day(one_day, DAY)
    with monkeypatch.context() as patch, pytest.raises(KeyboardInterrupt):
        patch.setattr(ingest_module.os, "replace", interrupted)
        replay_day(one_day, DAY, force=True)
    assert not path.with_suffix(".json").exists() and not list(path.parent.glob("*.tmp"))
    assert load_horizons(one_day, [DAY])[1].replayed_days == (DAY,)


def test_a_table_is_reused_only_with_the_same_inputs(tmp_path):
    path = tmp_path / "table.parquet"
    store_table(path, pd.DataFrame({"a": [1]}), {"source": "x"}, {"rows": 1})
    assert cached_facts(path, {"source": "x"}) == {"rows": 1}
    assert cached_facts(path, {"source": "y"}) is None
    sidecar = path.with_suffix(".json")
    record = json.loads(sidecar.read_text(encoding="utf-8"))
    for damaged in ("{", "null", "[]", json.dumps({**record, "facts": []})):
        sidecar.write_text(damaged, encoding="utf-8")
        assert cached_facts(path, {"source": "x"}) is None


@pytest.mark.parametrize("parts, message", [
    ([(1, 100, 10, {50: 10}), (102, 288, 10, {50: 10})], "gap or overlap"),
    ([(1, 150, 10, {50: 10}), (150, 288, 10, {50: 10})], "gap or overlap"),
    ([(1, 200, 10, {50: 10})], "gap or overlap"),
    ([(2, 288, 10, {50: 10})], "do not pair up"),
    ([(1, 288, -10, {50: 10})], "negative"),
    ([(1, 288, "", {50: 10})], "missing")])
def test_malformed_offers_are_refused(parts, message):
    raw = offer_file(DAY, {("BRAVO1", "GEN"): [(-1, "09:00:00", parts)]})
    with pytest.raises(package.IntegrityError, match=message):
        read_offers(Report(raw, "offers"), DAY, ["BRAVO1"], ["GEN"])


def test_a_truncated_or_unexpected_report_is_refused():
    raw = offer_file(DAY)
    with pytest.raises(package.IntegrityError, match="not a complete AEMO report"):
        Report(raw[:-60], "offers")
    with pytest.raises(package.IntegrityError, match="other than 2026-12-23"):
        read_offers(Report(raw, "offers"), "2026-12-23", ["BRAVO1"], ["GEN"])
    with pytest.raises(package.IntegrityError, match="no column STORAGE"):
        Report(raw, "offers").table("BIDDAYOFFER", ["DUID", "STORAGE"])


# --- groups -------------------------------------------------------------------------------------------------

def test_daily_statistics_by_hand(one_day):
    stats = daily_statistics(one_day, DAY).set_index("duid")
    bravo, delta = stats.loc["BRAVO1"], stats.loc["DELTA1"]
    # One of BRAVO1's 60 evening intervals carried over an old offer, so 59 count, each with 35 of 40 MW cheap.
    assert bravo[["peak_n", "peak_base", "peak_cheap"]].tolist() == [59, 59 * 40, 59 * 35]
    assert bravo[["t30_n", "t30_cap", "t30_cheap", "t30_down"]].tolist() == [59, 59 * 40, 59 * 35, 0]
    assert bravo[["mid_n", "any_offer", "obs", "intervention_n"]].tolist() == [60, 287, 288, 0]
    assert bravo.gate_cycles == pytest.approx(100 * 12 / 12 / MWH)  # 12 MW for 100 five-minute intervals
    assert bravo.fcas_peak == pytest.approx(10 / 50 * 144 / 288)
    # DELTA1's 25 MW is applied from period 166 and visible 30 minutes ahead from period 172.
    assert delta[["peak_n", "peak_base", "peak_cheap"]].tolist() == [60, 6000, 25 * 39]
    assert delta[["t30_n", "t30_cap", "t30_cheap", "t30_down"]].tolist() == [60, 6000, 25 * 33, 6]
    assert delta.mid_n == 59  # one daytime interval was held by a local constraint
    assert stats.intervention_n.to_dict() == {"ALPHA1": 1, "BRAVO1": 0, "DELTA1": 0}
    assert not stats.event_day.any()


def steady(duid: str, days: list[str], **changes) -> pd.DataFrame:
    """Statistics for a battery whose supply is early and cheap, which makes it S1 unless ``changes`` says otherwise."""
    row = {"duid": duid, "region": "NSW1", "mw": 100.0, "mwh": 200.0, "peak_n": 60, "peak_base": 6000.0, "peak_cheap": 5400.0,
           "mid_n": 60, "t30_n": 60, "t30_cap": 6000.0, "t30_cheap": 5400.0, "t30_down": 0, "any_offer": 288, "obs": 288,
           "intervention_n": 0, "gate_cycles": 1.0, "fcas_peak": 0.05, "event_day": False, "screened": True,
           "active_day": True, "valid_day": True}
    return pd.DataFrame([{**row, **changes, "day": day} for day in days])


@pytest.mark.parametrize("fcas, release, early, peak, label, margin", [
    (0.35, 0.90, 0.90, 0.10, "S4", 0.00), (0.34, 0.25, 0.90, 0.10, "S2", 0.00), (0.34, 0.20, 0.70, 0.10, "S1", 0.00),
    (0.33, 0.20, 0.69, 0.40, "S3", 0.00), (0.33, 0.20, 0.65, 0.45, "S5", 0.02), (0.50, 0.25, 0.70, 0.40, "S4", 0.15)])
def test_rules_apply_in_order_and_include_their_thresholds(fcas, release, early, peak, label, margin):
    cfg, days = package.load_config(), trading_days(shift(DAY, -29), DAY)
    stats = steady("UNIT1", days, fcas_peak=fcas, t30_n=100, t30_down=round(100 * release), t30_cap=100.0,
                   t30_cheap=100 * early, peak_base=100.0, peak_cheap=100 * peak)
    assert label_units(stats, DAY, cfg).label.to_dict() == {"UNIT1": label}
    fleet = _classified(cfg, stats, {"UNIT1": 50})
    assert fleet.loc["UNIT1", "label"] == label and fleet.loc["UNIT1", "margin"] == pytest.approx(margin)


@pytest.mark.parametrize("changes, reason", [
    ({"active_day": False, "valid_day": False}, "no open day"), ({"screened": False, "valid_day": False}, "activity gate pending"),
    ({"event_day": True}, "short history"), ({"peak_n": 9}, "thin evening supply"), ({"mid_n": 9}, "thin daytime load"),
    ({"t30_n": 9}, "thin matched history")])
def test_thin_evidence_gives_no_group(changes, reason):
    stats = steady("UNIT1", trading_days(shift(DAY, -29), DAY), **changes)
    assert label_units(stats, DAY, package.load_config())[["label", "reason"]].iloc[0].tolist() == ["S0", reason]


def _classified(cfg: package.Config, stats: pd.DataFrame, open_days: dict[str, int]) -> pd.DataFrame:
    """Classify batteries that offered capacity on their first ``open_days`` evenings of the 50-day window."""
    days = trading_days(shift(DAY, -49), DAY)
    horizons = pd.DataFrame([(day, duid, period, 100.0 * (n < count)) for duid, count in open_days.items()
                             for n, day in enumerate(days) for period in range(145, 205)],
                            columns=["day", "duid", "period", "app_cap"])
    registry = pd.DataFrame({"region": "NSW1", "participant": "OWNER", "name": "Station", "mw": 100.0, "mwh": 200.0},
                            index=pd.Index(sorted(open_days), name="duid"))
    return classify_fleet(cfg, Window(tuple(days), shift(DAY, -89), DAY), stats, horizons, registry).set_index("duid")


@pytest.mark.parametrize("valid_from, open_days, status", [
    (-49, 24, "provisional"),  # open in 48% of peak intervals
    (-49, 25, "measured"),  # 50%
    (-48, 50, "provisional"),  # always open, but its first valid day falls inside the window
    (-89, 0, "measured"),  # valid since before the label window, whatever it offered lately
])
def test_a_new_battery_is_promoted_once_its_record_covers_the_window(valid_from, open_days, status):
    stats = pd.concat([steady("OLD1", trading_days(shift(DAY, -120), DAY)),
                       steady("NEW1", trading_days(shift(DAY, valid_from), DAY))])
    new = _classified(package.load_config(), stats, {"OLD1": 50, "NEW1": open_days}).loc["NEW1"]
    assert (new.status, new.label, new.label_basis, new.archetype) == (status, "S1", "rule", "S1")
    assert (new.open_share, new.open_slots) == (open_days / 50, 36 * open_days)
    assert new.first_valid_day == shift(DAY, valid_from)


def test_an_s0_assumption_is_retired_when_evidence_arrives():
    cfg = package.load_config()
    days = trading_days(shift(DAY, -49), DAY)
    # ERB02 starts with an S1 assumption, then its own offers earn S3.
    history = steady("ERB02", days, peak_cheap=600.0, t30_cheap=600.0)
    short = history.assign(valid_day=history.index < cfg.rules.min_days - 1)
    initial = _classified(cfg, short, {"ERB02": 20}).loc["ERB02"]
    assert (initial.label, initial.archetype, initial.status) == ("S0", "S1", "commissioning")
    for count, status in [(24, "provisional"), (25, "measured")]:
        unit = _classified(cfg, history, {"ERB02": count}).loc["ERB02"]
        assert (unit.status, unit.label_basis, unit.open_share, unit.tier) == (status, "rule", count / 50, "")
        assert unit[["label", "assumed_low", "assumed_central", "assumed_high"]].tolist() == ["S3"] * 4


def test_a_battery_that_loses_its_evidence_keeps_its_group():
    days = trading_days(shift(DAY, -150), DAY)
    stats = pd.concat([steady("IDLE1", days[:-85]), steady("IDLE1", days[-85:], active_day=False, valid_day=False),
                       steady("NEW1", days, active_day=False, valid_day=False)])
    cfg = package.load_config()
    fleet = _classified(cfg, stats, {"IDLE1": 0, "NEW1": 0})
    idle, new = fleet.loc["IDLE1"], fleet.loc["NEW1"]
    assert (idle.label, idle.reason, idle.normal_days) == ("S0", "short history", 5)
    assert (idle.archetype, idle.label_basis, idle.status, idle.tier) == ("S1", "carried", "measured", "")
    assert idle.persistence == pytest.approx(16 / 28)  # its 90-day record fell below 21 days 16 days ago
    assert pd.isna(idle.margin)
    default = cfg.default_assumption
    assert (new.status, new.label_basis, new.is_default, new.tier) == ("commissioning", "assumption", True, default.tier)
    assert new[["assumed_low", "assumed_central", "assumed_high"]].tolist() == [default.low, default.central, default.high]


def test_single_column_label_history_never_leaks_across_duids():
    """Regression for B1: exactly label_days (90) gives a 1-column label history; S0 units must not inherit siblings."""
    cfg = package.load_config()
    days = trading_days(shift(DAY, 1 - cfg.label_days), DAY)  # exactly 90 days -> 1 column in history
    stats = pd.concat([
        steady("A_MEAS", days),  # S1
        steady("B_COMM", days, active_day=False, valid_day=False),  # S0 (interleaved after S1)
        steady("C_LATE", days, t30_down=20, t30_cheap=200.0),  # S2
        steady("D_COMM", days, active_day=False, valid_day=False),  # S0 (interleaved after S2)
    ])
    fleet = _classified(cfg, stats, {"A_MEAS": 50, "B_COMM": 0, "C_LATE": 50, "D_COMM": 0})
    assert fleet.loc["A_MEAS", ["status", "label", "archetype"]].tolist() == ["measured", "S1", "S1"]
    assert fleet.loc["C_LATE", ["status", "label", "archetype"]].tolist() == ["measured", "S2", "S2"]
    default = cfg.default_assumption
    for comm in ("B_COMM", "D_COMM"):
        row = fleet.loc[comm]
        assert (row.status, row.label, row.label_basis, row.is_default) == ("commissioning", "S0", "assumption", True)
        assert row[["assumed_low", "assumed_central", "assumed_high"]].tolist() == [default.low, default.central, default.high]


def test_ingest_and_statistics_require_activity_screen_warmup_without_legacy(cfg, nemweb):
    """Fresh installs without legacy warmup.parquet must fetch and require screen_warmup_days before label_days."""
    warmup_cfg = replace(cfg, label_days=2, horizon_days=2, rules=replace(cfg.rules, screen_warmup_days=2))
    # 4 days needed: 2026-12-21..2026-12-24 (2 warmup + 2 label)
    needed = trading_days("2026-12-21", "2026-12-24")
    for day in needed:
        nemweb.publish(day)
    result = package.ingest(warmup_cfg, through="2026-12-24")
    assert result.added_days == tuple(needed)
    stats = load_statistics(warmup_cfg, "2026-12-24")
    assert stats.day.min() == "2026-12-21"
    # Removing a warmup day causes load_statistics to refuse the run.
    (warmup_cfg.paths.data / "daily/20261221/prices.json").unlink()
    with pytest.raises(package.MissingInputError, match="warmup"):
        load_statistics(warmup_cfg, "2026-12-24")


def test_incomplete_regional_interval_is_excluded_from_totals_and_slots():
    """Partially unresolved measured intervals must not silently shrink totals or group-share denominators."""
    from battery_pd_addbacks import analytics
    cfg = package.load_config()
    days = ("2026-12-23", "2026-12-24")
    window = Window(days, "2026-12-23", "2026-12-24")
    units = pd.DataFrame([
        dict(duid="U1", name="U1", participant="P", region="NSW1", mw=100.0, mwh=200.0, hours=2.0, status="measured",
             label="S1", archetype="S1", label_basis="rule", reason="eligible", first_valid_day=days[0], open_share=1.0,
             open_slots=72, normal_days=2, peak_intervals=72, charge_intervals=72, late_intervals=72, peak_cheap=0.9,
             t30_cheap=0.9, t30_release=0.0, fcas_intensity=0.0, margin=0.2, persistence=1.0,
             assumed_low="S1", assumed_central="S1", assumed_high="S1", tier="", owner_note="", basis="", is_default=False),
        dict(duid="U2", name="U2", participant="P", region="NSW1", mw=100.0, mwh=200.0, hours=2.0, status="measured",
             label="S1", archetype="S1", label_basis="rule", reason="eligible", first_valid_day=days[0], open_share=1.0,
             open_slots=72, normal_days=2, peak_intervals=72, charge_intervals=72, late_intervals=72, peak_cheap=0.9,
             t30_cheap=0.9, t30_release=0.0, fcas_intensity=0.0, margin=0.2, persistence=1.0,
             assumed_low="S1", assumed_central="S1", assumed_high="S1", tier="", owner_note="", basis="", is_default=False),
    ])
    periods = range(145, 205)
    rows = []
    for duid in ("U1", "U2"):
        for day in days:
            for period in periods:
                missing = (duid == "U2" and day == days[0] and period == 157)
                row = {"day": day, "duid": duid, "period": period, "carry": False}
                for h in HORIZON_KEYS:
                    val = float("nan") if missing and h == "D1_1230" else (80.0 if h == "app" else 60.0)
                    for m in MEASURES:
                        row[f"{h}_{m}"] = val
                rows.append(row)
    horizons = pd.DataFrame(rows)
    prices = pd.DataFrame([(r, d, p, 100.0, 100.0) for r in ("NSW1", "QLD1", "VIC1", "SA1")
                           for d in days for p in periods], columns=["region", "day", "period", "pd_rrp", "rrp"])
    offers = analytics._measured_offers(window, units, horizons)
    shares = analytics._group_shares(units, offers)
    # On (days[0], 157), only U1 is resolved at D1_1230 (60 MW / 100 MW = 0.60, NOT 60 / 200 = 0.30).
    assert shares.loc[("S1", days[0], 157), ("D1_1230", "q300")] == pytest.approx(0.60)
    totals = analytics._scenario_totals(window, units, offers, shares)
    assert pd.isna(totals["measured", "NSW1"].loc[(days[0], 157), ("D1_1230", "q300")])
    lookup = analytics._lookup(units, totals, prices).set_index(["scenario", "region", "window", "regime", "horizon"])
    assert lookup.loc[("measured", "NSW1", "peak_17_20", "all", "D1_1230"), "slots"] == 71
    assert lookup.loc[("measured", "NSW1", "peak_17_20", "all", "D1_1230"), "add_mean_mw"] == pytest.approx(40.0)
    assert lookup.loc[("measured", "NSW1", "peak_17_20", "all", "D1_1300"), "slots"] == 72


# --- from files to add-backs --------------------------------------------------------------------------------

@pytest.fixture
def small_study(cfg, nemweb):
    """Three prepared days, with evidence limits low enough for a two-day window."""
    for day in DAYS:
        nemweb.publish(day)
    rules = replace(cfg.rules, min_days=1, min_intervals=1, max_unresolved_share=0.01)
    assumed = Assumption("S1", "S1", "S3", "Test tier", "Test owner", "Test basis")
    cfg = replace(cfg, label_days=3, horizon_days=2, rules=rules, assumptions={"ALPHA1": assumed, "RETIRED1": assumed})
    assert package.ingest(cfg).added_days == DAYS
    return cfg


def test_add_backs_by_hand(small_study):
    bundle = package.build_bundle(small_study)
    assert bundle.window == Window(DAYS[1:], DAYS[0], DAYS[2])

    # An intervention keeps ALPHA1 from ever having a valid day. The other two earn their groups in two days.
    units = bundle.units.set_index("duid")
    assert units.status.to_dict() == {"ALPHA1": "commissioning", "BRAVO1": "measured", "DELTA1": "measured"}
    assert units.archetype.to_dict() == {"ALPHA1": "S1", "BRAVO1": "S1", "DELTA1": "S3"}
    assert units.normal_days.to_dict() == {"ALPHA1": 0, "BRAVO1": 2, "DELTA1": 1}  # SA1 had a price event on one day
    assert units.margin["BRAVO1"] == pytest.approx(35 / 40 - 0.70) and units.margin["DELTA1"] == pytest.approx(0.25 - 0.10)
    assert bundle.fleet.set_index("region").loc["NEM"].tolist() == [2, 150, 1, 100, 3, 250]
    assert bundle.fleet.set_index("region").loc["VIC1"].tolist() == [0] * 6

    # Of 36 peak intervals, DELTA1's 25 MW is in 27 at dispatch, 21 at T-30m and 24 at T-15m. BRAVO1 never moves.
    curves = bundle.lookup.set_index(["scenario", "region", "window", "regime", "horizon"])
    peak = curves.xs(("peak_17_20", "all"), level=["window", "regime"])
    gate = peak.xs("D1_1230", level="horizon")
    assert gate.loc[("measured", "NEM"), ["q300_mean_mw", "add_mean_mw", "rem_wave1_mean_mw", "rem_wave2_mean_mw"]].tolist() \
        == pytest.approx([35, 25 * 27 / 36, 25 * 21 / 36, 25 * 6 / 36])
    assert gate.loc[("measured", "NEM"), ["rated_mw", "days", "slots"]].tolist() == [150, 2, 72]
    t15 = peak.loc[("measured", "SA1", "T15m")]
    assert t15[["add_mean_mw", "rem_wave1_mean_mw", "rem_wave2_mean_mw"]].tolist() == pytest.approx([25 * 3 / 36, 0, 25 * 3 / 36])

    # ALPHA1 is scaled to 100 MW from BRAVO1's curve (70% offered cheaply) or, in the High case, from DELTA1's.
    assert gate.loc[("central", "NSW1"), ["q300_mean_mw", "add_mean_mw", "rated_mw"]].tolist() == pytest.approx([70, 0, 100])
    assert [gate.add_mean_mw[scenario, "NEM"] for scenario in ("low", "central", "high")] == pytest.approx([18.75, 18.75, 37.5])
    assert units.loc["ALPHA1", ["add_low_mw", "add_mw", "add_high_mw"]].tolist() == pytest.approx([0, 0, 18.75])
    assert units.loc["DELTA1", ["wave1_mw", "wave2_mw", "add_p10_mw", "add_p90_mw"]].tolist() == pytest.approx(
        [25 * 21 / 36, 25 * 6 / 36, 0, 25])
    bases = bundle.unit_curves.groupby("duid").basis.unique().map(list).to_dict()
    assert bases == {"ALPHA1": ["low", "central", "high", "observed"], "BRAVO1": ["measured"], "DELTA1": ["measured"]}

    # NSW1 was forecast at A$500 and cleared at A$100. SA1 held above A$300 in four intervals on one evening.
    assert bundle.washouts.set_index("region").loc["NSW1"].tolist() == [72, 2, 72, 2, 0, 0, 2]
    assert bundle.washouts.set_index("region").loc["SA1"].tolist() == [72, 2, 68, 2, 4, 1, 1]
    slots = curves.loc[("measured", ["NSW1", "QLD1", "SA1"], "peak_17_20", slice(None), "app"), "slots"]
    assert slots.droplevel(["scenario", "window", "horizon"]).to_dict() == {
        ("NSW1", "all"): 72, ("NSW1", "pd_gt_300_washout"): 72, ("QLD1", "all"): 72, ("QLD1", "pd_le_300"): 72,
        ("SA1", "all"): 72, ("SA1", "pd_gt_300_washout"): 68, ("SA1", "pd_gt_300_spike"): 4}

    half = bundle.half_hours.set_index(["scenario", "region", "half_hour_start"]).loc[("measured", "NEM", "17:30")]
    assert half[["d1_1230_mw", "applied_mw", "add_from_d1_mean", "add_from_d1_p50"]].tolist() == pytest.approx([35, 47.5, 12.5, 12.5])
    groups = bundle.archetypes.set_index("strategy")
    assert groups.loc[["S1", "S3"], ["units", "rated_mw", "D1_1230_q300_pct", "total_add_pct"]].to_numpy().ravel().tolist() \
        == pytest.approx([1, 50, 70, 0, 1, 100, 0, 18.75])
    assert groups.loc["S2", "units"] == 0 and pd.isna(groups.loc["S2", "total_add_pct"])  # unknown, not zero
    assert bundle.regional_strategy[["region", "strategy", "total_add"]].round(2).to_numpy().tolist() == [
        ["NEM", "S1", 0], ["NEM", "S3", 18.75], ["QLD1", "S1", 0], ["SA1", "S3", 18.75]]

    audit = bundle.audit
    assert (audit.measured_unit_intervals, audit.carried_intervals, audit.unresolved_intervals) == (240, 2, 2)
    assert (audit.masked_label_days, audit.unmasked_label_days, audit.label_reference) == (0, 3, None)
    assert (audit.unregistered_units, audit.unused_assumptions) == (("GHOST1",), ("RETIRED1",))
    assert bundle.sources.groupby("kind").size().to_dict() == {"dispatch": 3, "offers": 3, "pd": 3, "prices": 3, "register": 3}
    root = small_study.paths.root
    assert all(file_sha256(root / path) == sha for path, sha in zip(bundle.sources.path, bundle.sources.sha256))


def test_a_build_needs_every_day_of_its_window(small_study):
    with pytest.raises(package.MissingInputError, match="2026-12-25; run ingest"):
        package.build_bundle(small_study, as_of="2026-12-25")
    (small_study.paths.data / "daily/20261223/prices.json").unlink()
    assert package.available_days(small_study) == (DAYS[0], DAYS[2])
    with pytest.raises(package.MissingInputError, match="lacks 2026-12-23"):
        package.build_bundle(small_study)
    with pytest.raises(package.MissingInputError, match="no trading day is prepared"):
        package.build_bundle(replace(small_study, paths=replace(small_study.paths, data=small_study.paths.root / "empty")))


@pytest.mark.parametrize("table", ["dispatch", "prices"])
def test_an_orphan_sidecar_cannot_complete_a_label_day(small_study, table):
    # This day is outside the replay window, but required for the label window.
    (small_study.paths.data / f"daily/20261222/{table}.parquet").unlink()
    assert package.available_days(small_study) == DAYS[1:]
    with pytest.raises(package.MissingInputError, match="lacks 2026-12-22"):
        package.build_bundle(small_study, as_of=DAY)
    repaired = package.ingest(small_study, through=DAY)
    assert (repaired.added_days, repaired.downloaded_bytes) == ((DAYS[0],), 0)
    assert package.available_days(small_study) == DAYS


def test_missing_statistics_inside_the_label_window_are_refused(small_study):
    stats = pd.concat([daily_statistics(small_study, day) for day in (DAYS[0], DAYS[2])])
    legacy = small_study.paths.legacy  # Synthetic study under tmp_path.
    legacy.mkdir(parents=True)
    stats.to_parquet(legacy / "statistics.parquet", index=False)
    pd.DataFrame(columns=["day", "duid", "cycles"]).to_parquet(legacy / "warmup.parquet", index=False)
    with pytest.raises(package.MissingInputError, match="statistics for 2026-12-23"):
        load_statistics(small_study, DAY)
    with pytest.raises(package.MissingInputError, match="2026-12-21"):
        load_statistics(small_study, "2026-12-21")


def test_a_build_stops_when_its_evidence_does_not_hold(small_study):
    strict = replace(small_study, rules=replace(small_study.rules, max_unresolved_share=0.005))
    with pytest.raises(package.IntegrityError, match=r"2 of 240 .* \(BRAVO1 2\)"):
        package.build_bundle(strict)
    unsupported = replace(small_study.assumptions["ALPHA1"], high="S2")
    with pytest.raises(package.IntegrityError, match="no measured battery in S2"):
        package.build_bundle(replace(small_study, assumptions={"ALPHA1": unsupported}))


def test_statistics_are_cached_and_screened_by_past_activity(small_study, monkeypatch):
    stats = load_statistics(small_study, DAY)
    assert stats.groupby("day").screened.all().to_dict() == dict(zip(DAYS, (False, True, True)))
    monkeypatch.setattr("battery_pd_addbacks.classify.daily_statistics", None)  # a second computation would fail
    pd.testing.assert_frame_equal(load_statistics(small_study, DAY), stats)
    with pytest.raises(package.MissingInputError, match="2026-12-25"):
        load_statistics(small_study, "2026-12-25")


def test_evidence_files(small_study, tmp_path):
    bundle = package.build_bundle(small_study)
    before = bundle.lookup.copy()
    written = package.write_evidence(bundle, tmp_path / "evidence")
    assert set(written) == {
        "forward_pd_addbacks", "battery_horizon_register", "battery_unit_curves", "commissioning_s0_assumptions",
        "regional_half_hour_addbacks", "regional_strategy_horizons", "archetype_horizon_curves", "regional_washouts",
        "fleet_summary", "input_sources"}
    assert sorted((tmp_path / "evidence").iterdir()) == sorted(written.values())
    for name, path in written.items():
        raw = path.read_bytes()
        assert path.name == f"{name}.csv" and b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf") and b"-0.0," not in raw
    lookup = pd.read_csv(written["forward_pd_addbacks"])
    assert tuple(lookup.columns) == COLUMNS["lookup"] and len(lookup) == len(bundle.lookup)
    pd.testing.assert_series_equal(lookup.add_mean_mw, bundle.lookup.add_mean_mw.round(1))
    pd.testing.assert_frame_equal(bundle.lookup, before)  # rounding stays in the files
    register = pd.read_csv(written["battery_horizon_register"]).set_index("duid")
    assert register.loc["DELTA1", ["D1_1230_q300_mw", "app_q300_mw"]].tolist() == [0, 18.75]
    assert pd.read_csv(written["commissioning_s0_assumptions"]).duid.tolist() == ["ALPHA1"]
    with pytest.raises(package.IntegrityError, match="read-only"):
        package.write_evidence(bundle, small_study.paths.legacy / "evidence")


def test_the_package_stands_alone():
    code = "import sys, battery_pd_addbacks; print({'nemic', 'requests'} & {name.split('.')[0] for name in sys.modules})"
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "set()"


# --- the published study, from local data -------------------------------------------------------------------

AS_OF = "2026-12-20"
PUBLISHED = {"NEM": (3381.6, 4185.9), "NSW1": (1466.6, 1764.3), "QLD1": (833.3, 1123.5), "VIC1": (794.8, 896.9),
             "SA1": (286.9, 401.2)}  # MW added after the D-1 13:00 run in the peak: measured, Central


def _replay_key() -> str:
    """Changes with any package module, the configuration, Python, or a library that computes or stores the tables."""
    sources = [*sorted((ROOT / "battery_pd_addbacks").rglob("*.py")), ROOT / "configs/battery_pd_addbacks.json"]
    versions = [sys.version, *(importlib.metadata.version(name) for name in ("numpy", "pandas", "pyarrow"))]
    return ingest_module.digest([versions, {p.relative_to(ROOT).as_posix(): file_sha256(p) for p in sources}])[:16]


# Replaying 50 days takes minutes. Keep the tables until something they depend on changes. The package also stores
# each day with digests of its code and inputs, and replays any day that does not match.
KEPT_REPLAYS = ROOT / ".pytest_cache/battery_pd_study" / _replay_key()


def _keep_replays(data: Path) -> None:
    fresh = KEPT_REPLAYS.with_name(f"{KEPT_REPLAYS.name}.{os.getpid()}")
    try:
        shutil.copytree(data, fresh)
        for old in KEPT_REPLAYS.parent.iterdir():
            if old != fresh:
                shutil.rmtree(old, ignore_errors=True)
        fresh.rename(KEPT_REPLAYS)
    except OSError:  # another run is using the folder, so the next run replays again
        shutil.rmtree(fresh, ignore_errors=True)


@pytest.fixture(scope="module")
def study(offline, tmp_path_factory):
    """The study rebuilt in a temporary folder by worker processes, and the state of its sources beforehand."""
    folder = tmp_path_factory.mktemp("study")
    cfg = package.load_config()
    cfg = replace(cfg, paths=replace(cfg.paths, data=folder / "data", report=folder / "report"))
    before = files_under(*LEGACY)
    if KEPT_REPLAYS.is_dir():
        shutil.copytree(KEPT_REPLAYS, cfg.paths.data)
    copied = files_under(cfg.paths.data)
    bundle = package.build_bundle(cfg, as_of=AS_OF)
    if files_under(cfg.paths.data) != copied:
        _keep_replays(cfg.paths.data)
    return cfg, bundle, before


@needs_local_data
def test_published_groups_are_reproduced(study):
    cfg, bundle, _ = study
    published = pd.read_csv(cfg.paths.labels, encoding="utf-8-sig").set_index("duid").strategy
    assert bundle.audit.label_reference == "75/75"
    assert bundle.units.set_index("duid").label.to_dict() == published.to_dict()
    assert bundle.fleet.set_index("region").loc["NEM"].tolist() == [59, 9115, 16, 2617, 75, 11732]


@needs_local_data
def test_replay_equals_the_earlier_study(study):
    audit = study[1].audit
    assert (audit.max_applied_diff_mw, audit.max_t30_diff_mw) == (0.0, 0.0)
    assert audit.measured_unit_intervals == 59 * 50 * 60
    assert (audit.availability_mismatches, audit.missing_at_gate, audit.carried_intervals, audit.unresolved_intervals) == (0,) * 4
    assert (audit.availability_checked, audit.availability_unresolved) == (210480, 3180)
    assert (audit.masked_label_days, audit.unmasked_label_days, audit.unregistered_units) == (90, 0, ())
    assert (audit.statistics_first, audit.warmup_first) == ("2026-07-01", "2026-06-03")


@needs_local_data
@pytest.mark.parametrize("scope", SCOPES)
def test_published_add_backs_are_reproduced(study, scope):
    lookup = study[1].lookup.set_index(["scenario", "region", "window", "regime", "horizon"])
    found = [lookup.add_mean_mw[scenario, scope, "peak_17_20", "all", "D1_1300"] for scenario in ("measured", "central")]
    assert found == pytest.approx(PUBLISHED[scope], abs=0.0501)


@needs_local_data
def test_published_washouts_are_reproduced(study):
    assert study[1].washouts.set_index("region").T.to_dict("list") == {
        "NSW1": [504, 20, 480, 20, 24, 1, 19], "QLD1": [510, 24, 510, 24, 0, 0, 24],
        "VIC1": [366, 21, 353, 21, 13, 2, 19], "SA1": [666, 32, 638, 31, 28, 3, 29]}


@needs_local_data
def test_a_second_build_replays_nothing_and_changes_nothing(study):
    cfg, bundle, _ = study
    cached = files_under(cfg.paths.data)
    assert len(cached) == 2 * 50
    _, audit = load_horizons(cfg, bundle.window.days)
    assert audit.replayed_days == ()
    again = package.build_bundle(cfg, as_of=AS_OF)
    assert files_under(cfg.paths.data) == cached and again.audit == bundle.audit
    for name in COLUMNS:
        pd.testing.assert_frame_equal(getattr(again, name), getattr(bundle, name))


@needs_local_data
def test_our_daily_statistics_agree_with_the_earlier_study(study):
    """These measures do not depend on the constraint mask, so both versions must give the same values."""
    cfg = study[0]
    columns = ["duid", "region", "mw", "mwh", "any_offer", "obs", "intervention_n", "gate_cycles", "fcas_peak", "event_day"]
    theirs = pd.read_parquet(cfg.paths.legacy / "statistics.parquet", columns=[*columns, "day"])
    theirs = theirs[theirs.day == AS_OF].sort_values("duid", ignore_index=True)[columns].astype({"mw": float})
    pd.testing.assert_frame_equal(daily_statistics(cfg, AS_OF)[columns], theirs)


@needs_local_data
def test_the_earlier_study_is_untouched(study):
    assert files_under(*LEGACY) == study[2]
