"""Extract Basslink branch truth and direct switch diagnostics from local MMS archives."""

import hashlib
import io
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data/line_outage_risk_v1/raw/supplements"
CACHE = ROOT / "data/rhs_branch_addon/pair"
OUT = Path(__file__).resolve().parent
ABLE = "F_MAIN++NIL_MG_R60"
UNABLE = "F_MAIN+NIL_MG_R60"
DIAGNOSTICS = ("DSNAP_BL_FUNC1O", "DSNAP_BL_FUNC2O")
EQUATIONS = (ABLE, UNABLE, *DIAGNOSTICS)
MMS_ROOT = "https://www.nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/"


def dispatch_month(archive: Path):
    month = archive.stem.rsplit("#", 1)[-1][:6]
    cache = CACHE / f"dispatch_{month}.parquet"
    with archive.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    cached_provenance = cache.with_suffix(".json")
    if cache.exists() and cached_provenance.exists():
        provenance = json.loads(cached_provenance.read_text())
        if provenance["archive_sha256"] == sha:
            return provenance
    with ZipFile(archive) as zipped:
        name, = zipped.namelist()
        with zipped.open(name) as source:
            source.readline()
            header = source.readline().decode("cp1252")
            identifiers = tuple(f",{key},".encode() for key in EQUATIONS)
            retained = (line.decode("cp1252") for line in source if any(key in line for key in identifiers))
            frame = pd.read_csv(io.StringIO(header + "".join(retained)), index_col=False)
    frame = frame.loc[frame.RUNNO.eq(1) & frame.INTERVENTION.eq(0)].copy()
    frame["time"] = pd.to_datetime(frame.SETTLEMENTDATE, format="%Y/%m/%d %H:%M:%S")
    assert not frame.duplicated(["time", "CONSTRAINTID"]).any()
    frame.to_parquet(cache, index=False)
    year, m = month[:4], month[4:]
    provenance = {
        "month": month,
        "file": archive.relative_to(ROOT).as_posix(),
        "source_url": f"{MMS_ROOT}{year}/MMSDM_{year}_{m}/MMSDM_Historical_Data_SQLLoader/DATA/{quote(archive.name)}",
        "member": name,
        "archive_sha256": sha,
        "archive_bytes": archive.stat().st_size,
        "retained_run_1_nonintervention_rows": frame.CONSTRAINTID.value_counts().to_dict(),
    }
    cached_provenance.write_text(json.dumps(provenance, indent=2) + "\n")
    return provenance


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    archives = sorted(RAW.glob("*DISPATCHCONSTRAINT*.zip"))
    assert len(archives) == 24
    with ProcessPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(dispatch_month, archives))
    (OUT / "dispatch_sources.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
