"""Stage `context`: daily gas hub prices, LGC, coal and AUDUSD context series, and dated policy events.

Automated series (gas, coal, AUDUSD) are re-fetched and rewritten only when their values change.
LGC prices and policy events are transcribed by hand from cited documents and are validated, never fetched.
"""
import argparse
import hashlib
import io
import math
import time

import pandas as pd
import requests

from nemic.attribution.common import EVIDENCE, GAS_HUB, MONTHS, write_json
from nemic.common import session

CONTEXT = EVIDENCE / "context"
FIRST_DAY, LAST_DAY = pd.Timestamp("2021-10-01"), pd.Timestamp("2026-06-30")
QUARTERS = pd.period_range("2021Q4", "2026Q2", freq="Q")

STTM_URL = "https://www.aemo.com.au/-/media/files/gas/sttm/data/sttm-price-and-withdrawals.xlsx"
DWGM_URL = "https://www.aemo.com.au/-/media/files/gas/dwgm/dwgm-prices-and-demand.xlsx"
PINK_SHEET_URL = ("https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/"
                  "related/CMO-Historical-Data-Monthly.xlsx")
AUDUSD_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=EXUSAL"

STTM_HUBS = {"STTM_SYD": "SYD", "STTM_BRI": "BRI", "STTM_ADL": "ADL"}
assert set(STTM_HUBS) | {"DWGM"} == set(GAS_HUB.values())
DWGM_HOUR = 6

FILES = {
    "gas_daily": ("date", ["date", "series", "measure", "value", "unit", "source_url", "retrieved", "method"]),
    "coal_newc_monthly": ("period", ["period", "series", "measure", "value", "unit", "source_url", "retrieved", "method"]),
    "lgc_quarterly": ("period", ["period", "series", "measure", "value", "unit", "source_url", "retrieved", "method", "note"]),
    "policy_events": ("date", ["date", "date_precision", "series", "region", "event", "source_url", "retrieved", "method"]),
}
METHODS = {"automated", "transcribed"}


def fetch(http, url, attempts=5):
    """The Wayback Machine and FRED rate-limit or drop long transfers, so those failures wait and retry."""
    for attempt in range(1, attempts + 1):
        try:
            response = http.get(url, timeout=300)
        except requests.RequestException:
            if attempt == attempts:
                raise
            time.sleep(30 * attempt)
            continue
        if response.status_code not in (429, 503) or attempt == attempts:
            break
        time.sleep(float(response.headers.get("Retry-After", 30 * attempt)))
    response.raise_for_status()
    return response.content, response.url


def fetch_archived(http, url):
    """AEMO answers scripts with HTTP 403, so its files are read from the Wayback Machine's newest capture."""
    return fetch(http, f"https://web.archive.org/web/29991231id_/{url}")


def capture_archived(http, url):
    """Ask the Wayback Machine for a fresh capture when the newest one ends before the study window does."""
    return fetch(http, f"https://web.archive.org/save/{url}")


def sttm_rows(content, source_url, retrieved):
    sheets = pd.read_excel(io.BytesIO(content), sheet_name=None)
    rows = []
    for series, hub in STTM_HUBS.items():
        sheet = sheets[f"{hub} price and withdrawals"]
        rows.append(pd.DataFrame({
            "date": pd.to_datetime(sheet["DateTime"]).dt.normalize(),
            "series": series, "measure": "ex_ante_market_price",
            "value": pd.to_numeric(sheet[f"{hub} exante_price"], errors="raise"),
        }))
    return _stamp(pd.concat(rows), "A$/GJ", source_url, retrieved)


def dwgm_rows(content, source_url, retrieved):
    prices = pd.read_excel(io.BytesIO(content), sheet_name="Prices")
    prices = prices[prices["Hour"] == DWGM_HOUR]
    frame = pd.DataFrame({
        "date": pd.to_datetime(prices["Gas_Date"]).dt.normalize(),
        "series": "DWGM", "measure": "6am_beginning_of_day_market_price",
        "value": pd.to_numeric(prices["Price"], errors="raise"),
    })
    return _stamp(frame, "A$/GJ", source_url, retrieved)


def pink_sheet_rows(content, source_url, retrieved):
    sheet = pd.read_excel(io.BytesIO(content), sheet_name="Monthly Prices", header=4)
    sheet = sheet.rename(columns={sheet.columns[0]: "month"}).iloc[1:]
    frame = pd.DataFrame({
        "period": pd.PeriodIndex(sheet["month"].str.replace("M", "-"), freq="M").astype(str),
        "series": "COAL_AUS_WB", "measure": "world_bank_coal_australian_newcastle_fob",
        "value": pd.to_numeric(sheet["Coal, Australian"], errors="coerce"),
    })
    return _stamp(frame, "US$/t", source_url, retrieved)


def audusd_rows(content, source_url, retrieved):
    sheet = pd.read_csv(io.BytesIO(content))
    frame = pd.DataFrame({
        "period": pd.to_datetime(sheet["observation_date"]).dt.to_period("M").astype(str),
        "series": "AUDUSD", "measure": "fed_h10_monthly_average_usd_per_aud",
        "value": pd.to_numeric(sheet["EXUSAL"], errors="coerce"),
    })
    return _stamp(frame, "US$/A$", source_url, retrieved)


def _stamp(frame, unit, source_url, retrieved):
    return frame.assign(unit=unit, source_url=source_url, retrieved=retrieved, method="automated")


# canonical url, served by AEMO behind bot protection, parser, output file
SOURCES = [
    (STTM_URL, True, sttm_rows, "gas_daily"),
    (DWGM_URL, True, dwgm_rows, "gas_daily"),
    (PINK_SHEET_URL, False, pink_sheet_rows, "coal_newc_monthly"),
    (AUDUSD_URL, False, audusd_rows, "coal_newc_monthly"),
]


def refresh(http, retrieved):
    sources, frames = [], {}
    for url, archived, parse, name in SOURCES:
        content, read_url = (fetch_archived if archived else fetch)(http, url)
        rows = parse(content, read_url, retrieved)
        if archived and rows["date"].max() < LAST_DAY:
            content, read_url = capture_archived(http, url)
            rows = parse(content, read_url, retrieved)
        sources.append({"canonical_url": url, "read_url": read_url, "bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest(), "retrieved": retrieved})
        frames.setdefault(name, []).append(rows)
    gas = pd.concat(frames["gas_daily"])
    gas = gas[gas["date"].between(FIRST_DAY, LAST_DAY)].assign(date=lambda f: f["date"].dt.strftime("%Y-%m-%d"))
    coal = pd.concat(frames["coal_newc_monthly"])
    coal = coal[coal["period"].isin(MONTHS.astype(str))]
    return {"gas_daily": gas, "coal_newc_monthly": coal}, sources


def write_if_changed(name, frame):
    """Keep the committed file, with its original retrieval stamps, when the values are unchanged."""
    key, columns = FILES[name]
    path = CONTEXT / f"{name}.csv"
    frame = frame[columns].sort_values(["series", key]).reset_index(drop=True)
    if path.exists():
        old = pd.read_csv(path, dtype={key: str})
        value_columns = [key, "series", "measure", "value", "unit"]
        if old[value_columns].round(6).equals(frame[value_columns].round(6)):
            return False
    frame.to_csv(path, index=False, lineterminator="\n")
    return True


def expected_keys(name):
    if name == "gas_daily":
        return pd.date_range(FIRST_DAY, LAST_DAY).strftime("%Y-%m-%d")
    if name == "coal_newc_monthly":
        return MONTHS.astype(str)
    if name == "lgc_quarterly":
        return QUARTERS.astype(str)
    return None


def validate(name):
    """Return a list of problems with a committed context CSV; empty means valid."""
    key, columns = FILES[name]
    path = CONTEXT / f"{name}.csv"
    if not path.exists():
        return [f"{name}: missing {path}"]
    frame = pd.read_csv(path, dtype={key: str})
    problems = [f"{name}: missing column {c}" for c in columns if c not in frame.columns]
    if problems:
        return problems
    if frame.empty:
        return [] if name == "lgc_quarterly" else [f"{name}: no rows"]
    duplicated = frame.duplicated([key, "series"] + (["event"] if name == "policy_events" else []))
    if duplicated.any():
        problems.append(f"{name}: {int(duplicated.sum())} duplicate rows")
    if not frame["method"].isin(METHODS).all():
        problems.append(f"{name}: method outside {sorted(METHODS)}")
    if not frame["source_url"].astype(str).str.startswith("http").all():
        problems.append(f"{name}: source_url missing")
    if pd.to_datetime(frame["retrieved"], errors="coerce").isna().any():
        problems.append(f"{name}: unparseable retrieved")
    if name == "policy_events":
        if pd.to_datetime(frame["date"], format="%Y-%m-%d", errors="coerce").isna().any():
            problems.append(f"{name}: unparseable date")
        if frame["event"].astype(str).str.strip().eq("").any():
            problems.append(f"{name}: empty event")
        if not frame["date_precision"].isin({"day", "month"}).all():
            problems.append(f"{name}: date_precision outside day/month")
        return problems
    values = pd.to_numeric(frame["value"], errors="coerce")
    if values.isna().any() or not values.map(math.isfinite).all():
        problems.append(f"{name}: {int(values.isna().sum())} non-numeric values")
    expected = set(expected_keys(name))
    for series, group in frame.groupby("series"):
        missing = expected - set(group[key])
        extra = set(group[key]) - expected
        if missing:
            problems.append(f"{name}/{series}: {len(missing)} missing {key}s, first {min(missing)}")
        if extra:
            problems.append(f"{name}/{series}: {len(extra)} {key}s outside the window, first {min(extra)}")
    return problems


def summary():
    lines = []
    for name, (key, _) in FILES.items():
        path = CONTEXT / f"{name}.csv"
        if not path.exists():
            continue
        frame = pd.read_csv(path, dtype={key: str})
        if name == "policy_events":
            lines.append(f"{name}: {len(frame)} events {frame['date'].min()}..{frame['date'].max()}")
            continue
        expected = expected_keys(name)
        for series, group in frame.groupby("series"):
            missing = len(set(expected) - set(group[key]))
            lines.append(f"{name}/{series}: {len(group)} rows {group[key].min()}..{group[key].max()} "
                         f"missing={missing} unit={group['unit'].iat[0]} method={'/'.join(sorted(group['method'].unique()))}")
    gas = pd.read_csv(CONTEXT / "gas_daily.csv", parse_dates=["date"])
    means = gas.assign(q=gas["date"].dt.to_period("Q")).pivot_table(index="q", columns="series", values="value")
    lines.append("gas quarterly means (A$/GJ):\n" + means.loc["2025Q4":"2026Q1"].round(2).to_string())
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m nemic.attribution context")
    parser.add_argument("--validate-only", action="store_true", help="skip network fetches")
    args = parser.parse_args(argv)
    CONTEXT.mkdir(parents=True, exist_ok=True)
    if not args.validate_only:
        http = session()
        retrieved = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")
        frames, sources = refresh(http, retrieved)
        changed = [name for name, frame in frames.items() if write_if_changed(name, frame)]
        if changed:
            write_json(CONTEXT / "sources.json", sources)
        print(f"rewritten: {changed or 'none (values unchanged)'}")
    problems = [p for name in FILES for p in validate(name)]
    print(summary())
    if problems:
        raise SystemExit("context validation failed:\n" + "\n".join(problems))
    print("context: all files valid")
