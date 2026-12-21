"""Data contracts for the BTM research pipeline. No network or local data."""

from __future__ import annotations
import json
import numpy as np
import pandas as pd
import pytest

from btm_battery_v3.vintages import (
    STEP,
    FIVE,
    Book,
    check_grid,
    decisions,
    half_hours,
    nem_time,
    ARCHIVE,
    MEASURED,
)
from btm_battery_v3.storage import REGIONS, SITES, weather_url
from btm_battery_v3.sources import forecast_csv, pd_runs, weather
from btm_battery_v3.drivers import clocks
from btm_battery_v3.fleet import regional_months, registered_additions
from btm_battery_v3.jobs import stage

T = pd.Timestamp("2026-10-15 12:00")


def book(product="pd"):
    records = []
    for i in range(4):
        issue = T - pd.Timedelta(minutes=[55, 25, 10, -5][i])
        receipt = T - pd.Timedelta(minutes=[54, 18, -5, 1][i])
        records.append(
            dict(
                product=product,
                source="https://nemweb.com.au/observed",
                run_id=f"R{i}",
                issued=issue,
                receipt=receipt,
                proxy_ready=issue + pd.Timedelta(minutes=5),
                first_end=T - STEP,
                sha256="a" * 64,
                member_hash=f"{i}" * 64,
                version=f"v{i}",
                raw_issue=str(issue),
            )
        )
    return Book(
        product,
        pd.DataFrame(records),
        np.broadcast_to(np.arange(4, dtype=float)[:, None, None], (4, 16, 5)).copy(),
    )


def test_late_receipt_and_future_issue_mutations_do_not_change_decision():
    b = book()
    before = b.select([T])
    assert before.index.run_id.item() == "R1"
    assert before.index.age_minutes.item() == 25
    assert before.index.eligible_at.item() == T - pd.Timedelta(minutes=18)
    assert b.select([T], mode=ARCHIVE).index.run_id.item() == "R2"
    b.paths[2:] = 100_000
    np.testing.assert_array_equal(before.values, b.select([T]).values)
    assert b.select([T + STEP]).index.run_id.item() == "R3"


def test_incomplete_region_invalidates_full_horizon_and_every_region(tmp_path):
    b = book("pv")
    b.paths[1, 13, 4] = np.nan
    assert not b.select([T]).values.any()
    b.write(tmp_path)
    loaded = Book.load(tmp_path)
    np.testing.assert_equal(loaded.paths, b.paths)
    (tmp_path / "paths.npy").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Damaged"):
        Book.load(tmp_path)
    b.paths[0, 3, 2] = np.nan
    with pytest.raises(ValueError, match="no coherent"):
        b.select([T])
    s = b.select([T], strict=False)
    assert not s.ok.any() and np.isnan(s.values).all()


def test_product_coverage_and_no_proxy_in_measured_mode():
    books = {p: book(p) for p in ("weather", "pd", "demand", "pv")}
    result = decisions(books, [T])
    assert set(result) == set(books)
    b = books["demand"]
    b.index["receipt"] = T + STEP
    assert not b.select([T], strict=False, mode=MEASURED).ok[0]
    assert b.select([T], mode=ARCHIVE).ok.all()
    with pytest.raises(ValueError):
        decisions(books, [T])
    books.pop("demand")
    with pytest.raises(ValueError):
        decisions(books, [T])
    with pytest.raises(ValueError):
        b.select([T + FIVE])
    with pytest.raises(ValueError):
        b.select([T, T])
    with pytest.raises(ValueError):
        b.select([T], mode="unverified")


@pytest.mark.parametrize(
    "field", ["raw_issue", "receipt", "member_hash", "product", "version"]
)
def test_mandatory_metadata(field):
    b = book()
    with pytest.raises(ValueError):
        Book(b.product, b.index.drop(columns=field), b.paths)


def test_nem_interval_end_grid_and_six_native_observations():
    assert nem_time("2026-10-15 02:00+00:00") == T
    assert nem_time("2026-10-15 13:00+11:00") == T
    times = pd.date_range(T + FIVE, periods=12, freq=FIVE)
    d = pd.DataFrame({"x": np.arange(12.0)}, index=times)
    q = half_hours(d, ["x"])
    assert list(q.x) == [2.5, 8.5]
    assert list(q.index) == [T + STEP, T + 2 * STEP]
    for bad in (
        d.iloc[1:],
        d.iloc[:-1],
        d.drop(times[4]),
        pd.concat([d, d.iloc[-1:]]),
        d.iloc[::-1],
    ):
        with pytest.raises(ValueError):
            half_hours(bad, ["x"])
    with pytest.raises(ValueError):
        check_grid(times, T + FIVE, T + 13 * FIVE, FIVE)
    d.loc[times[0], "x"] = np.nan
    with pytest.raises(ValueError):
        half_hours(d, ["x"])


@pytest.mark.parametrize(
    "region,date,expected",
    [
        ("NSW1", "2026-06-30 11:30", False),
        ("NSW1", "2026-07-01 11:30", True),
        ("QLD1", "2026-10-15 10:30", False),
        ("NSW1", "2026-10-15 10:30", True),
        ("SA1", "2026-07-01 12:30", False),
        ("SA1", "2026-07-01 13:00", True),
        ("VIC1", "2026-09-30 11:30", False),
        ("VIC1", "2026-10-01 11:30", True),
        ("TAS1", "2026-12-20 12:30", False),
        ("NSW1", "2026-10-15 13:30", False),
    ],
)
def test_dated_midday_eligibility_and_dst(region, date, expected):
    assert bool(clocks([date], region)[3][0]) == expected


def test_repeated_local_hour_preserves_distinct_nem_intervals():
    times = pd.date_range("2026-04-05 01:30", periods=4, freq=STEP)
    civil = clocks(times, "NSW1")[0]
    assert civil[0] == civil[2] and len(civil) == 4
    assert not clocks(times, "QLD1")[0].has_duplicates


def test_mixed_demand_versions_are_quarantined():
    meta = dict(product="demand", url="bulletin", receipt_time=str(T), sha256="a" * 64)
    rows = [
        "C,NEMPUBLIC,REPORT,AEMO,DATA,2026/10/15,11:42:00,7",
        "I,OPERATIONAL_DEMAND,FORECAST,1,REGIONID,LOAD_DATE,INTERVAL_DATETIME,OPERATIONAL_DEMAND_POE50",
    ]
    for j, r in enumerate(REGIONS):
        rows.append(
            f"D,OPERATIONAL_DEMAND,FORECAST,1,{r},2026/10/15 11:{40+j%2}:00,2026/10/15 12:30:00,1200"
        )
    record, path = forecast_csv("\n".join(rows).encode(), "one", "b" * 64, meta, FIVE)
    assert record["version"].startswith("rejected:") and np.isnan(path).all()
    rec, ok = forecast_csv(
        "\n".join(rows).replace("11:41", "11:40").encode(), "one", "b" * 64, meta, FIVE
    )
    assert rec["run_id"] == "7" and (ok[1] == 1200).all()


def test_pd_prices_are_real_leads_and_lastchanged_is_not_receipt():
    meta = dict(
        product="pd",
        url="PREDISP_ALL_DATA",
        receipt_time="2026-12-05 02:00:00",
        sha256="a" * 64,
    )
    rows = [
        "C,NEMPUBLIC,REPORT,AEMO,DATA,2026/11/07,12:00:00,1",
        "PREDISPATCHSEQNO,RUNNO,REGIONID,INTERVENTION,PERIODID,DATETIME,RRP,LASTCHANGED",
    ]
    for step, when in enumerate(["04:30", "05:00", "05:30"], 1):
        for r in REGIONS:
            rows.append(
                f"2026101501,1,{r},0,{step},2026/10/15 {when}:00,{step*10},2026/10/15 04:01:35"
            )
    rec, x = next(pd_runs("\n".join(rows).encode(), "archive", "b" * 64, meta, FIVE))
    assert rec["issued"] == pd.Timestamp("2026-10-15 04:01:35")
    assert rec["receipt"] == pd.Timestamp(meta["receipt_time"])
    assert rec["issue_basis"] == "LASTCHANGED proxy"
    assert x[:3, 2].tolist() == [10, 20, 30]
    with pytest.raises(ValueError, match="disagree"):
        next(
            pd_runs(
                "\n".join(rows).replace("05:30", "06:00").encode(),
                "archive",
                "b" * 64,
                meta,
                FIVE,
            )
        )


def test_explicit_weather_run_and_site_order():
    meta = dict(
        url=weather_url(pd.Timestamp("2026-10-14 12:00")),
        sha256="a" * 64,
        receipt_time=str(T),
        product="weather",
    )
    data = [
        dict(
            latitude=a,
            longitude=b,
            utc_offset_seconds=0,
            hourly_units={"temperature_2m": "°C"},
            hourly=dict(
                time=["2026-10-14T12:00", "2026-10-14T13:00"],
                temperature_2m=[16.0, 20.0],
            ),
        )
        for a, b in SITES
    ]
    rec, vals = weather(json.dumps(data).encode(), meta, pd.Timedelta(hours=10))
    assert rec["issued"] == pd.Timestamp("2026-10-14 22:00")
    assert rec["proxy_ready"] == pd.Timestamp("2026-10-15 08:00")
    assert vals[:, 2].tolist() == [16, 18, 20]
    with pytest.raises(ValueError):
        weather(json.dumps(data[::-1]).encode(), meta, STEP)


def test_registration_snapshot_preserves_installation_month():
    d = pd.DataFrame(
        {
            "postcode": ["0200", "2000", "4000", "3000", "5000", "7000", "6000"],
            "Jul 2025 - X": [1, 2, 3, 4, 5, 6, 100],
            "Aug 2025 - X": [3, 4, 5, 6, 7, 8, 100],
        }
    )
    q = regional_months(d)
    assert q.NSW1.to_list() == [3, 7] and q.shape == (2, 5)
    f = {"battery-capacity": q * 22, "battery-installations": q}
    one = pd.DataFrame(
        [
            dict(age_months=0, product=k, region=r, earlier=1, latest=2)
            for k in f
            for r in REGIONS
        ]
    )
    first = registered_additions(f, None)
    second = registered_additions(f, one)
    for a, b in zip(first, second):
        np.testing.assert_equal(a.iloc[0].to_numpy(), b.iloc[0].to_numpy())
        np.testing.assert_allclose(a.iloc[1].to_numpy() * 2, b.iloc[1].to_numpy())
    with pytest.raises(ValueError):
        regional_months(d.rename(columns={"Aug 2025 - X": "Sep 2025 - X"}))

    # Noninteger completion factors must not truncate source counts.
    partial = one.assign(
        earlier=3,
        latest=4,
        earlier_release_end=q.index[0],
        latest_release_end=q.index[-1],
    )
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        adjusted = registered_additions(f, partial)
    for a, b in zip(first, adjusted):
        np.testing.assert_allclose(b.iloc[-1], a.iloc[-1] * 4 / 3)
    assert q.NSW1.tolist() == [3, 7] and np.issubdtype(q.NSW1.dtype, np.integer)
    with pytest.raises(ValueError, match="consecutive"):
        registered_additions(
            f, partial.assign(earlier_release_end=pd.Timestamp("2025-06-30"))
        )
    with pytest.raises(ValueError, match="comparison"):
        registered_additions(f, partial.assign(earlier=0))


def test_stock_release_chain_uses_distinct_months_and_preserves_history(
    tmp_path, monkeypatch
):
    from btm_battery_v3 import capture, fleet
    from btm_battery_v3.storage import key, read, save

    cases = iter(
        [
            ("2026-10-31", "2026-11-21"),
            ("2026-11-30", "2026-12-21"),
            ("2026-11-30", "2026-12-22"),
            ("2026-12-31", "2027-01-21"),
        ]
    )

    def download(*args, **kwargs):
        return dict(receipt_time=receipt, month=month)

    def frames(root, record):
        return dict(
            pv_month=pd.Timestamp(record["sources"]["battery-capacity"]["month"])
        )

    monkeypatch.setattr(capture, "fetch", download)
    monkeypatch.setattr(capture, "release_frames", frames)
    monkeypatch.setattr(fleet, "release_frames", frames)
    releases = []
    for month, receipt in cases:
        releases.append(capture.fresh_stock(tmp_path, refresh=True))
    oct_, nov, revision, dec = releases
    assert "previous_release" not in oct_
    assert nov["previous_release"] == revision["previous_release"] == key(oct_)
    assert dec["previous_release"] == key(revision)
    assert fleet.prior_release(tmp_path, nov, frames(None, nov)) == frames(None, oct_)
    assert fleet.prior_release(tmp_path, dec, frames(None, dec)) == frames(
        None, revision
    )
    path = tmp_path / "stock" / (key(oct_) + ".json")
    save(path, {**read(path), "received": "2028-01-01"})
    with pytest.raises(ValueError, match="predecessor"):
        fleet.prior_release(tmp_path, nov, frames(None, nov))


def test_stage_ownership_and_recovery(tmp_path):
    with stage(tmp_path, "parse"):
        with pytest.raises(RuntimeError, match="already has a worker"):
            with stage(tmp_path, "parse"):
                pass
    with stage(tmp_path, "parse"):
        pass
    assert (
        json.loads((tmp_path / "jobs/parse/status.json").read_text())["state"]
        == "complete"
    )


def test_locked_status_mirror_does_not_interrupt_ledger(tmp_path, monkeypatch):
    from btm_battery_v3 import jobs

    original = jobs.save
    attempts = []

    def transient(path, entry):
        attempts.append(entry["state"])
        if len(attempts) < 4:
            raise PermissionError("Windows read sharing")
        original(path, entry)

    monkeypatch.setattr(jobs.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(jobs, "save", transient)
    with jobs.stage(tmp_path, "locked"):
        pass
    log = tmp_path / "jobs/locked/events.jsonl"
    assert len(attempts) == 5 and len(log.read_bytes().splitlines()) == 2
    assert jobs.last_event(log)["state"] == "complete"
    with log.open("ab") as f:
        f.write(b'{"state":"partial')
    assert jobs.last_event(log)["state"] == "complete"
