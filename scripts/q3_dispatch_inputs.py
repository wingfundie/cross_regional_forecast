"""Extract final energy offers and unit dispatch for the northern two regions."""

import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("POLARS_MAX_THREADS", "3")
import polars as pl
import pyarrow.csv as csv
import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nemic.common import DATA, session

CACHE = DATA / "q3_dispatch_2026"
OUT = Path("diagnostics/congestion/analysis/QNI_dispatch_Q3_2026")
CACHE.mkdir(exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
PER = "BIDPEROFFER_D"
DAY = "BIDDAYOFFER_D"
DU = "DUDETAILSUMMARY"
LOAD = "DISPATCHLOAD"
BANDS = ["BANDAVAIL" + str(i) for i in range(1, 11)]
PRICES = ["PRICEBAND" + str(i) for i in range(1, 11)]
KEY = ["DUID", "SETTLEMENTDATE", "BIDTYPE", "DIRECTION", "OFFERDATE", "VERSIONNO"]
FIELDS = {
    PER: KEY + ["INTERVAL_DATETIME", "MAXAVAIL", "FIXEDLOAD", "ROCUP", "ROCDOWN"] + BANDS,
    DAY: KEY + PRICES + ["MINIMUMLOAD", "T1", "T2", "T3", "T4"],
    DU: "DUID REGIONID START_DATE END_DATE DISPATCHTYPE STARTTYPE SCHEDULE_TYPE TRANSMISSIONLOSSFACTOR DISTRIBUTIONLOSSFACTOR SECONDARY_TLF STATIONID".split(),
    LOAD: "SETTLEMENTDATE DUID INTERVENTION RUNNO DISPATCHMODE INITIALMW TOTALCLEARED RAMPUPRATE RAMPDOWNRATE AVAILABILITY LOWERREG RAISEREG RAISE6SEC RAISE60SEC RAISE5MIN RAISE1SEC LOWER6SEC LOWER60SEC LOWER5MIN LOWER1SEC UIGF INITIAL_ENERGY_STORAGE MIN_AVAILABILITY LASTCHANGED".split(),
}
STR = set(KEY + FIELDS[DU] + ["INTERVAL_DATETIME", "LASTCHANGED"])


def sha(b):
    return hashlib.sha256(b).hexdigest()


def download(url, partial):
    import time

    for attempt in range(4):
        try:
            hd = {"Range": "bytes=0-4194303"} if partial else {}
            with session().get(url, headers=hd, timeout=(25, 120), stream=True) as response:
                response.raise_for_status()
                data = bytearray()
                for block in response.iter_content(2**20):
                    data.extend(block)
                    if partial and len(data) >= 4194304:
                        break
                if not data.startswith(b"PK"):
                    raise ValueError("Bad response")
                if not partial and not zipfile.is_zipfile(io.BytesIO(data)):
                    raise ValueError("Incomplete download")
                return data
        except Exception:
            if attempt == 3:
                raise
            time.sleep(3 + attempt * 3)


def extract(table, month, ids=None):
    tag = f"{table}_2026{month:02}"
    target = CACHE / (tag + ".parquet")
    receipt = target.with_suffix(".json")
    if (
        target.exists()
        and receipt.exists()
        and sha(target.read_bytes()) == json.loads(receipt.read_text())["output_sha256"]
    ):
        return pl.read_parquet(target) if table == DU else None
    url = f"https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/MMSDM_2026_{month:02}/MMSDM_Historical_Data_SQLLoader/DATA/PUBLIC_ARCHIVE%23{table}%23FILE01%232026{month:02}010000.zip"
    partial = month == 10 and table == LOAD
    data = download(url, partial)
    print(tag, len(data), "bytes", flush=True)
    if partial:
        a, b = struct.unpack_from("<HH", data, 26)
        decoded = zlib.decompressobj(-15).decompress(data[30 + a + b :])
        file = io.BytesIO(decoded[: decoded.rfind(b"\n") + 1])
    else:
        archive = zipfile.ZipFile(io.BytesIO(data))
        assert len(archive.namelist()) == 1
        file = archive.open(archive.namelist()[0])
    file.readline()
    header = file.readline().decode().strip().split(",")
    columns = FIELDS[table]
    names = ["flag", "rep", "tab", "ver"] + header[4:]
    types = {c: pa.string() if c in STR else pa.float64() for c in columns}
    source = csv.open_csv(
        file,
        read_options=csv.ReadOptions(column_names=names, block_size=8388608, encoding="latin1"),
        parse_options=csv.ParseOptions(
            newlines_in_values=True,
            invalid_row_handler=lambda r: "skip" if r.text.startswith("C,") else "error",
        ),
        convert_options=csv.ConvertOptions(
            column_types=types, include_columns=columns, strings_can_be_null=False
        ),
    )
    frames = []
    for batch in source:
        d = pl.from_arrow(batch)
        if table == DU:
            d = d.filter(pl.col("REGIONID").is_in(["NSW1", "QLD1"]))
        else:
            d = d.filter(pl.col("DUID").is_in(ids))
            if table in [DAY, PER]:
                d = d.filter(pl.col("BIDTYPE") == "ENERGY")
            if partial:
                assert d["SETTLEMENTDATE"].min() < "2026/10/01 04:05:00" or len(frames)
                beyond = d["SETTLEMENTDATE"].max() > "2026/10/01 04:00:00"
                d = d.filter(pl.col("SETTLEMENTDATE") <= "2026/10/01 04:00:00")
            if table == LOAD and month == 7:
                d = d.filter(pl.col("SETTLEMENTDATE") > "2026/07/01 04:00:00")
        frames.append(d)
        if partial and beyond:
            break
    frame = pl.concat(frames)
    stamp = "INTERVAL_DATETIME" if table == PER else ("START_DATE" if table == DU else "SETTLEMENTDATE")
    buf = io.BytesIO()
    frame.write_parquet(buf, compression="zstd")
    assert buf.tell() < 155_000_000
    target.write_bytes(buf.getvalue())
    rec = dict(
        source=url,
        sha256=sha(data),
        bytes=len(data),
        partial=partial,
        output_sha256=sha(buf.getvalue()),
        first=frame[stamp].min(),
        last=frame[stamp].max(),
        rows=len(frame),
    )
    receipt.write_text(json.dumps(rec, indent=2))
    print(tag, len(frame), rec["first"], rec["last"], buf.tell(), flush=True)
    if table == DU:
        return frame


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        regs = list(pool.map(lambda m: extract(DU, m), [7, 8, 9]))
        ids = (
            pl.concat(regs)
            .filter(
                (pl.col("START_DATE") < "2026/10/02")
                & ((pl.col("END_DATE") >= "2026/07/01") | (pl.col("END_DATE") == ""))
            )["DUID"]
            .unique()
            .to_list()
        )
        print("duids", len(ids), flush=True)
        assert len(ids) > 150
        jobs = [(t, m) for m in [7, 8, 9] for t in [DAY, LOAD, PER]] + [(LOAD, 10)]
        tasks = [pool.submit(extract, t, m, ids) for t, m in jobs]
        for task in tasks:
            task.result()
