"""Compare original five-minute DispatchIS files with later monthly MMS data."""

import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from extract_dispatch import ABLE, CACHE, OUT, ROOT, UNABLE

DISPATCHIS = "https://www.nemweb.com.au/Reports/ARCHIVE/DispatchIS_Reports/"
SOURCES = {
    "20260204": ROOT / "data/rhs_replay/inventory/dispatchis.zip",
    **{day: ROOT / f"data/raw/PUBLIC_DISPATCHIS_{day}.zip" for day in ("20260801", "20260816", "20260830")},
}


def parse_original(path: Path):
    rows = []
    keys = tuple(f",{key},".encode() for key in (ABLE, UNABLE))
    with ZipFile(path) as daily:
        for member in daily.namelist():
            if not member.endswith(".zip"):
                continue
            with ZipFile(io.BytesIO(daily.read(member))) as interval:
                filename, = interval.namelist()
                with interval.open(filename) as source:
                    info = next(csv.reader([source.readline().decode("cp1252")]))
                    generated = pd.Timestamp(" ".join(info[5:7]))
                    header = None
                    for line in source:
                        if line.startswith(b"I,DISPATCH,CONSTRAINT,"):
                            header, = csv.reader([line.decode("cp1252")])
                        elif line.startswith(b"D,DISPATCH,CONSTRAINT,") and any(key in line for key in keys):
                            vals, = csv.reader([line.decode("cp1252")])
                            record = dict(zip(header[4:], vals[4:]))
                            if record["RUNNO"] == "1" and record["INTERVENTION"] == "0":
                                rows.append(dict(
                                    time=pd.Timestamp(record["SETTLEMENTDATE"]), constraint=record["CONSTRAINTID"],
                                    generated=generated, original_rhs=float(record["RHS"]), interval_member=member,
                                    original_effective_date=record["GENCONID_EFFECTIVEDATE"],
                                    original_version=int(record["GENCONID_VERSIONNO"]),
                                ))
    return pd.DataFrame(rows)


def compare_day(day, path):
    orig = parse_original(path).set_index(["time", "constraint"], verify_integrity=True)
    monthly = pd.read_parquet(CACHE / f"dispatch_{day[:6]}.parquet").rename(columns={"CONSTRAINTID": "constraint"})
    monthly = monthly.set_index(["time", "constraint"], verify_integrity=True)
    pairs = orig.join(monthly[["RHS", "GENCONID_EFFECTIVEDATE", "GENCONID_VERSIONNO"]], validate="one_to_one")
    assert pairs["RHS"].notna().all()
    pairs["abs_rhs_error_mw"] = (pairs.original_rhs - pairs.RHS).abs()
    pairs["versions_match"] = pairs.original_version.eq(pairs.GENCONID_VERSIONNO) & (
        pairs.original_effective_date.eq(pairs.GENCONID_EFFECTIVEDATE)
    )
    lag = (pairs.generated - pairs.index.get_level_values(0) + pd.Timedelta(minutes=5)).dt.total_seconds()
    pairs["report_header_minus_interval_start_seconds"] = lag
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    intervals = pairs.groupby(level=0).size()
    summary = dict(
        day=day, local_archive=path.relative_to(ROOT).as_posix(),
        source_url=f"{DISPATCHIS}PUBLIC_DISPATCHIS_{day}.zip", archive_sha256=digest,
        archive_bytes=path.stat().st_size, original_pair_rows=len(pairs),
        both_equations_present_intervals=int(intervals.eq(2).sum()),
        max_rhs_difference_mw=float(pairs.abs_rhs_error_mw.max()),
        matching_versions=int(pairs.versions_match.sum()),
        min_report_header_lag_seconds=float(lag.min()), max_report_header_lag_seconds=float(lag.max()),
    )
    ordered = pairs.sort_index()
    sample = ordered.loc[ordered.index.get_level_values(0).isin(intervals.index[[0, len(intervals) // 2, -1]])]
    discrepancies = pairs.loc[pairs.abs_rhs_error_mw.gt(0) | ~pairs.versions_match]
    return summary, pd.concat([sample, discrepancies]).drop_duplicates()


def main():
    results = [compare_day(day, path) for day, path in SOURCES.items()]
    (OUT / "dispatchis_audit.json").write_text(json.dumps([r[0] for r in results], indent=2) + "\n")
    pd.concat([r[1] for r in results]).to_csv(OUT / "dispatchis_examples.csv", lineterminator="\n")


if __name__ == "__main__":
    main()
