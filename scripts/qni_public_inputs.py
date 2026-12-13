"""Cache small public AEMO inputs. Run from the repository root."""

import hashlib
import io
import json
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nemic.common import DATA, get

CACHE = DATA / "qni_public_q3"
STORES = [
    DATA / p
    for p in (
        "raw",
        "constraint_qni_2y/raw",
        "line_outage_risk_v1/raw/supplements",
        "forecast_experiments/conditional_regimes_v1/raw",
        "pec_limits_v1/raw/standing",
    )
]
LINKS = ["NSW1-QLD1", "N-Q-MNSP1", "VIC1-NSW1"]
IC = "DISPATCHINTERCONNECTORRES"
DAILY = "https://nemweb.com.au/Reports/ARCHIVE/DispatchIS_Reports/"
BASE = "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/"


def fetch(name, url):
    for folder in STORES:
        p = folder / name
        if p.exists():
            return p.read_bytes(), str(p.relative_to(DATA.parent))
    return get(url).content, url


def collect(task):
    table, date = task
    ym = date.strftime("%Y%m")
    daily = table == "daily"
    tag = date.strftime("%Y%m%d") if daily else ym
    file = CACHE / f"{table}_{tag}.parquet"
    meta = file.with_suffix(".json")
    if file.exists() and meta.exists():
        if (
            hashlib.sha256(file.read_bytes()).hexdigest()
            == json.loads(meta.read_text())["extract_sha256"]
        ):
            return
    if daily:
        name = f"PUBLIC_DISPATCHIS_{tag}.zip"
        url = DAILY + name
    else:
        name = (
            f"PUBLIC_DVD_{table}_{ym}010000.zip"
            if ym < "202408"
            else f"PUBLIC_ARCHIVE#{table}#FILE01#{ym}010000.zip"
        )
        url = BASE + date.strftime("%Y/MMSDM_%Y_%m/MMSDM_Historical_Data_SQLLoader/DATA/") + quote(name)
    blob, source = fetch(name, url)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if daily:
            rows = []
            headers = set()
            for member in z.namelist():
                with zipfile.ZipFile(io.BytesIO(z.read(member))) as inner:
                    for line in inner.read(inner.namelist()[0]).splitlines():
                        if line.startswith(b"I,DISPATCH,INTERCONNECTORRES,"):
                            headers.add(line)
                        elif line.startswith(b"D,DISPATCH,INTERCONNECTORRES,"):
                            rows.append(line)
            assert len(headers) == 1
            csv = b"\n".join([headers.pop()] + rows)
        else:
            csv = z.read(z.namelist()[0]).split(b"\n", 1)[1]
    df = pd.read_csv(io.BytesIO(csv), dtype=str, encoding="cp1252", keep_default_na=False)
    df = df[df.iloc[:, 0].eq("D")].iloc[:, 4:].copy()
    if "INTERCONNECTORID" in df:
        df = df[df.INTERCONNECTORID.isin(LINKS)]
    assert len(df) and df.memory_usage(deep=True).sum() < 180_000_000
    if "SETTLEMENTDATE" in df:
        df = df[
            "SETTLEMENTDATE INTERCONNECTORID RUNNO INTERVENTION LASTCHANGED MWFLOW EXPORTLIMIT IMPORTLIMIT EXPORTGENCONID IMPORTGENCONID".split()
        ]
    buf = df.to_parquet(index=False, compression="zstd")
    assert len(buf) < (500_000 if daily else 8_000_000)
    file.write_bytes(buf)
    info = dict(
        table=table,
        period=tag,
        source=source,
        url=url,
        bytes=len(blob),
        sha256=hashlib.sha256(blob).hexdigest(),
        extract_sha256=hashlib.sha256(buf).hexdigest(),
        rows=len(df),
        file=file.name,
    )
    if "SETTLEMENTDATE" in df:
        info.update(first=df.SETTLEMENTDATE.min(), last=df.SETTLEMENTDATE.max())
    meta.write_text(json.dumps(info))
    print(file.name, len(df), flush=True)


if __name__ == "__main__":
    CACHE.mkdir(exist_ok=True)
    jobs = [(IC, d) for d in pd.date_range("2022-03-01", "2026-10-01", freq="MS")]
    jobs += [("INTERCONNECTORCONSTRAINT", pd.Timestamp(y, 6, 1)) for y in range(2024, 2027)]
    jobs += [("GENCONSETINVOKE", d) for d in pd.date_range("2023-12-01", "2026-10-01", freq="MS")]
    jobs += [("GENCONSET", d) for d in pd.date_range("2022-09-01", "2026-09-01", freq="MS")]
    jobs += [("daily", d) for d in pd.date_range("2026-06-01", "2026-10-01")]
    with ThreadPoolExecutor(4) as pool:
        results = [pool.submit(collect, j) for j in jobs]
        for j, f in zip(jobs, results):
            if f.exception():
                print(j, f.exception(), flush=True)
        assert all(f.exception() is None for f in results)
