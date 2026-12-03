"""Rebuild the entered-rating crosswalk, monitor controls and regional-only load experiment."""
from pathlib import Path
import csv
import hashlib
import io
import json
import re
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
OLD = ROOT / "local_exports/rhs_8_56"
INV = ROOT / "reports/rhs_replay/inventory"
sys.path.insert(0, str(ROOT / "local_exports/rhs_forward_feb26"))
import study as archive

MONITORS = {"DATASNAP_DFS_NSYD": "Sydney, Newcastle and Wollongong",
            "DATASNAP_TE_967_1": "Terranora"}
SOURCES = {}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def entered():
    url = archive.BASE + "Network/PUBLIC_NETWORK_20251219.zip"
    member = "PUBLIC_NETWORK_20251219100008_0000000494693095.zip"
    z, modified = archive.onefile(url, member)
    content = z.read(z.namelist()[0])
    reader = csv.reader(io.StringIO(content.decode("utf-8-sig")))
    header = next(reader)
    delivery = "2026/02/04 04:05:00"
    assert max(pd.Timestamp(modified), pd.Timestamp(" ".join(header[5:7]))) < pd.Timestamp(delivery) - pd.Timedelta(days=42)
    assert header[2] == "NETWORK_RATING"
    fields, tables = {}, {"RATING": [], "STATICRATING": []}
    for row in reader:
        if row[0] == "I":
            fields[row[2]] = row[4:]
        if row[0] == "D" and row[2] in tables:
            rec = dict(zip(fields[row[2]], row[4:]))
            if rec["VALIDFROM"] <= delivery < (rec["VALIDTO"] or "9999"):
                tables[row[2]].append(rec)
    SOURCE = dict(archive.log[-1], csv_sha256=hashlib.sha256(content).hexdigest(),
                  generated=" ".join(header[5:7]))
    SOURCES["standing_ratings"] = SOURCE
    keys = ["SUBSTATIONID", "EQUIPMENTTYPE", "EQUIPMENTID", "RATINGLEVEL"]
    table = pd.DataFrame(tables["RATING"])
    static = pd.DataFrame(tables["STATICRATING"])
    static["RATINGVALUE"] = pd.to_numeric(static.RATINGVALUE)
    rules = static.groupby(keys).RATINGVALUE.agg(["min", "max", "nunique"]).reset_index()
    inventory = pd.read_csv(INV / "inputs.csv").query("spd_type == 'E'")
    result = inventory[["spd_id", "snapshot_value"]].merge(table, how="left", left_on="spd_id",
                right_on="SPD_ID", validate="one_to_one").merge(rules, how="left", on=keys, validate="many_to_one")
    assert len(result) == len(inventory) == 397
    result["within_all_application_extrema"] = np.where(result["min"].notna(),
                result.snapshot_value.between(result["min"], result["max"]), np.nan)
    result.to_csv(OUT / "entered_ratings.csv", index=False)


def monitor_month(month):
    path = next((ROOT / "data/line_outage_risk_v1/raw/supplements").glob(f"*DISPATCHCONSTRAINT*{month}*"))
    url = f"https://www.nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/{month[:4]}/MMSDM_{month[:4]}_{month[4:]}/MMSDM_Historical_Data_SQLLoader/DATA/" + path.name.replace("#", "%23")
    rows = []
    with ZipFile(path) as z, z.open(z.namelist()[0]) as f:
        header = next(csv.reader([f.readline().decode()]))
        fields = next(csv.reader([f.readline().decode()]))
        pattern = re.compile(rb",1,(?:DATASNAP_DFS_NSYD|DATASNAP_TE_967_1),")
        tail = b""
        while chunk := f.read(4 * 1024**2):
            chunk = tail + chunk
            split = chunk.rfind(b"\n") + 1
            tail, chunk = chunk[split:], chunk[:split]
            for m in pattern.finditer(chunk):
                rows.append(chunk[chunk.rfind(b"\n", 0, m.start()) + 1:chunk.index(b"\n", m.end())].decode())
        assert not pattern.search(tail)
    SOURCES[month] = dict(path=str(path.relative_to(ROOT)), url=url, sha256=digest(path), generated=" ".join(header[5:7]))
    frame = pd.DataFrame(csv.reader(rows), columns=fields)
    frame = frame.loc[(frame.INTERVENTION == "0") & (frame.GENCONID_VERSIONNO == "1")
                      & (pd.to_datetime(frame.GENCONID_EFFECTIVEDATE) == pd.Timestamp("2024-07-11"))].copy()
    frame["end"] = pd.to_datetime(frame.SETTLEMENTDATE)
    frame["value"] = pd.to_numeric(frame.RHS) - 10000
    return frame.pivot(index="end", columns="CONSTRAINTID", values="value")


def halfhours(frame):
    groups = frame.groupby(frame.index.ceil("30min"))
    return groups.mean().where(groups.count() == 6).dropna()


def training_month(month):
    train = halfhours(monitor_month(month))
    path = next((ROOT / "data/raw").glob(f"*DISPATCHREGIONSUM*{month}*"))
    with ZipFile(path) as z, z.open(z.namelist()[0]) as f:
        header = next(csv.reader([f.readline().decode()]))
    SOURCES["region_" + month] = dict(path=str(path.relative_to(ROOT)), sha256=digest(path), generated=" ".join(header[5:7]))
    p = next((ROOT / "data/tables/DISPATCHREGIONSUM").glob(f"*{month}*"))
    demand = pd.read_parquet(p, columns=["SETTLEMENTDATE", "REGIONID", "INTERVENTION", "TOTALDEMAND"])
    demand = demand[demand.REGIONID.eq("NSW1") & pd.to_numeric(demand.INTERVENTION).eq(0)].copy()
    demand.index = pd.to_datetime(demand.SETTLEMENTDATE)
    train = train.join(halfhours(pd.to_numeric(demand.TOTALDEMAND).to_frame("nsw"))).dropna()
    train["clock"] = train.index.strftime("%H:%M")
    train["weekday"] = (train.index - pd.Timedelta(seconds=1)).weekday < 5
    return train


def load_study():
    truth = monitor_month("202602")
    # Compare the decoded monitor to an independent native analogue on every overlapping pilot row.
    cases = pd.concat(pd.read_csv(p, usecols=["end", "TERRANORA_LOAD", "sha256"], parse_dates=["end"])
                      for p in sorted((OLD / "points").glob("202602*.csv")))
    control = cases.merge(truth["DATASNAP_TE_967_1"].rename("decoded"), on="end", validate="one_to_one")
    control["error"] = control.decoded - control.TERRANORA_LOAD
    assert len(control) == len(cases) and control.error.abs().max() < .000011
    control.to_csv(OUT / "offset_control.csv", index=False)
    native = truth
    truth = halfhours(truth)
    train = training_month("202509")
    summer = training_month("202502")
    pop = json.loads((ROOT / "local_exports/rhs_forward_feb26/population.json").read_text())
    share = sum(pop[k] for k in ("Sydney","Wollongong","Newcastle - Maitland")) / (pop["New South Wales"] + pop["Australian Capital Territory"])
    feed = pd.read_csv(OLD / "feeds/regional_forecasts.csv", parse_dates=["end","origin"])
    feed = feed.query("region == 'NSW1' and partition == 'routine'")
    assert max(pd.Timestamp(SOURCES[k]["generated"]) for k in ("202509","region_202509","202502","region_202502")) < feed.origin.min()
    rows = []
    for f in feed.itertuples():
        fit = train[(train.clock == f.end.strftime("%H:%M")) & (train.weekday == ((f.end-pd.Timedelta(seconds=1)).weekday()<5))]
        seasonal = summer[(summer.clock == f.end.strftime("%H:%M")) & (summer.weekday == ((f.end-pd.Timedelta(seconds=1)).weekday()<5))]
        for key, label in MONITORS.items():
            local_share = (fit[key] / fit.nsw).median()
            preds = {"clock median":fit[key].median(), "electrical share":local_share*f.pasa_weekly,
                     "summer clock median":seasonal[key].median(), "summer electrical share":(seasonal[key]/seasonal.nsw).median()*f.pasa_weekly}
            if key == "DATASNAP_DFS_NSYD":
                preds["population share"] = share*f.pasa_weekly
            for method, pred in preds.items():
                rows.append(dict(end=f.end, origin=f.origin, lead=f.lead, area=label, method=method, prediction=pred,
                                 observed=truth.loc[f.end,key], history=(len(seasonal) if method.startswith("summer") else 0 if method=="population share" else len(fit)), run=f.run))
    result = pd.DataFrame(rows)
    assert result.groupby(["area","lead","method"]).size().eq(192).all() and result.notna().all().all()
    result["error"] = result.prediction-result.observed
    result.to_csv(OUT / "local_predictions.csv",index=False)
    scores = result.groupby(["area","lead","method"]).error.agg(n="count", bias="mean", mae=lambda e:e.abs().mean(), p95_absolute=lambda e:e.abs().quantile(.95))
    scores.to_csv(OUT / "local_scores.csv")
    transfers = pd.read_parquet(ROOT / "data/processed/ic_5min.parquet", columns=["time", "INTERCONNECTORID", "METEREDMWFLOW"])
    transfers = transfers.loc[transfers.INTERCONNECTORID.eq("N-Q-MNSP1")].set_index("time").METEREDMWFLOW
    actual = native[["DATASNAP_TE_967_1"]].join(transfers).dropna().reset_index()
    actual["slot"] = actual.end.dt.ceil("30min")
    paired = result[result.area.eq("Terranora")].merge(actual, left_on="end", right_on="slot", suffixes=("_slot","_native"))
    assert len(paired) == 6 * len(result[result.area.eq("Terranora")])
    def contribution(flow, local):
        return -.001*(flow+local)**2 - .6394*local
    delta = contribution(paired.METEREDMWFLOW, paired.prediction) - contribution(paired.METEREDMWFLOW, paired.DATASNAP_TE_967_1)
    paired.assign(delta=delta).groupby(["lead","method"]).delta.agg(n="count", bias="mean", mae=lambda v:v.abs().mean(), p95_absolute=lambda v:v.abs().quantile(.95)).to_csv(OUT / "qni_local_substitution.csv")


if __name__ == "__main__":
    entered()
    load_study()
    (OUT / "field_sources.json").write_text(json.dumps(SOURCES, indent=2))
