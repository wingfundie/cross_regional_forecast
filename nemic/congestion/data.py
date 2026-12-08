"""Build a common five-region panel from retained NEMWEB dispatch and settlement records."""
from __future__ import annotations

import csv
import io
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from nemic.common import session
from nemic.ingest import members
from nemic.weather import SITES
from nemic.valuation.config import quarter_of
from nemic.valuation.acquire import extract_all
from .common import DATA, EVIDENCE, FEATURES, IDS, LINKS, REGIONS, ROOT, sha, write_json

BASE = ROOT / "data"
VAL = BASE / "valuation_v2"
REGIME = BASE / "forecast_experiments/conditional_regimes_v1"
PEC = BASE / "pec_limits_v1"
PANELS = DATA / "native"
REGCOL = {"TOTALDEMAND":"demand", "SS_WIND_UIGF":"wind", "SS_SOLAR_UIGF":"solar",
          "AVAILABLEGENERATION":"generation", "BDU_INITIAL_ENERGY_STORAGE":"initial_bdu_mwh"}
ICCOL = {"MWFLOW":"flow", "METEREDMWFLOW":"metered", "MWLOSSES":"mwloss", "MARGINALLOSS":"mlf",
         "EXPORTLIMIT":"upper", "IMPORTLIMIT":"lower", "EXPORTGENCONID":"export_setter",
         "IMPORTGENCONID":"import_setter"}
TABLES = {"PRICE": ("REGIONID", {"RRP":"price"}), "REGIONSUM": ("REGIONID",REGCOL),
          "INTERCONNECTORRES": ("INTERCONNECTORID", ICCOL)}
CAPITAL = {region: next(k for k,v in SITES.items() if v[2]==region+"1" and v[3]=="demand") for region in REGIONS}
BUILT = DATA / "day_inputs.json"


def download(url, path, params=None):
    """Complete the source receipt before replacing the cached object."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        started = datetime.now(timezone.utc).isoformat()
        response = session().get(url, params=params, timeout=90)
        response.raise_for_status()
        if path.suffix == ".json" and "hourly" not in response.json():
            raise ValueError(f"missing hourly weather at {url}")
        if path.suffix == ".zip" and not response.content.startswith(b"PK"):
            raise ValueError(f"invalid archive at {url}")
        tmp = path.with_suffix(path.suffix + ".part")
        tmp.write_bytes(response.content)
        os.replace(tmp, path)
        write_json(path.with_suffix(path.suffix+".receipt.json"), {
            "url":response.url, "started":started, "received":datetime.now(timezone.utc).isoformat(),
            "sha256":sha(path), "availability":"retrospective acquisition"})
    return path


def weather(sources):
    historical = BASE / "processed/drivers.parquet"
    sources.add(historical)
    hist = pd.read_parquet(historical, columns=[v+"__temperature_2m" for v in CAPITAL.values()])
    hist.columns = [r+".temperature" for r in REGIONS]
    values = []
    for region, site in CAPITAL.items():
        previous = REGIME/"weather"/(site+".json")
        new = DATA/"weather"/(site+".json")
        lat, lon = SITES[site][:2]
        download("https://archive-api.open-meteo.com/v1/archive",new,dict(latitude=lat,longitude=lon,
                 start_date="2026-10-24",end_date="2026-11-23",hourly="temperature_2m",models="era5",timezone="GMT"))
        pieces = []
        for path in (previous,new):
            sources.add(path)
            frame = pd.DataFrame(json.loads(path.read_text())["hourly"])
            t = pd.to_datetime(frame.time,utc=True).dt.tz_convert("Australia/Brisbane").dt.tz_localize(None)
            pieces.append(pd.Series(frame.temperature_2m.to_numpy(), index=t))
        s = pd.concat(pieces)
        values.append(s[~s.index.duplicated(keep="last")].sort_index().resample("30min").interpolate("time",limit=1).rename(region+".temperature"))
    full = pd.concat([hist,pd.concat(values,axis=1)])
    return full[~full.index.duplicated(keep="first")].sort_index()


def wide(frame, table):
    key, columns = TABLES[table]
    f = frame.copy()
    if "time" not in f:
        f["time"] = pd.to_datetime(f.SETTLEMENTDATE)
        f["INTERVENTION"] = pd.to_numeric(f.INTERVENTION)
        if table == "PRICE":
            f = f.loc[f.INTERVENTION.eq(0)]
        f = f.sort_values(["time",key,"INTERVENTION","RUNNO","LASTCHANGED"]).drop_duplicates(["time",key],keep="last")
    prefix = {v:k for k,v in IDS.items()} if table=="INTERCONNECTORRES" else {v+"1":v for v in REGIONS}
    f = f[f[key].isin(prefix)].set_index(["time",key])
    numeric = [c for c in columns if c in f and not c.endswith("GENCONID")]
    f[numeric] = f[numeric].apply(pd.to_numeric, errors="coerce")
    w = f[[c for c in columns if c in f]].unstack()
    w.columns = [prefix[name]+"."+columns[c] for c,name in w.columns]
    return w.sort_index()


def from_dispatch(files):
    buckets = defaultdict(list)
    prefixes = tuple(f"{r},DISPATCH,{table},".encode() for table in TABLES for r in ("I","D"))
    for path in files:
        for content in members(path):
            schema = {}
            for line in content.splitlines():
                if not line.startswith(prefixes):
                    continue
                row = next(csv.reader([line.decode("utf-8-sig")]))
                table = row[2]
                if row[0]=="I":
                    columns = ["SETTLEMENTDATE","RUNNO","LASTCHANGED","INTERVENTION",TABLES[table][0],*TABLES[table][1]]
                    schema[table] = [(c,row.index(c)) for c in columns if c in row]
                else:
                    buckets[table].append({c:row[i] for c,i in schema[table]})
    return pd.concat([wide(pd.DataFrame(rows),t) for t,rows in buckets.items()],axis=1)


def parquet(path, frame):
    temp = path.with_suffix(".partial.parquet")
    frame.to_parquet(temp, compression="zstd")
    os.replace(temp,path)


def summarize(five):
    """Six distinct aligned observations are required for every published half-hour statistic."""
    if not five.index.is_unique or not five.index.floor("5min").equals(five.index):
        raise ValueError("Duplicate or misaligned five-minute observations")
    numeric = five.select_dtypes(include="number").copy()
    for link,(a,b) in LINKS.items():
        if link+".flow" not in five:
            continue
        flow = five[link+".flow"]
        numeric[link+".fh"] = five[link+".upper"]-flow
        numeric[link+".rh"] = flow-five[link+".lower"]
        numeric[link+".loss"] = five[a+".price"] * (five[link+".mlf"]-1)
        numeric[link+".scarcity"] = (five[[a+".price",b+".price"]].max(axis=1,skipna=False)>300).astype(float).where(five[a+".price"].notna() & five[b+".price"].notna())
    grouped = numeric.groupby(numeric.index.ceil("30min"))
    result = grouped.mean().where(grouped.count().eq(6))
    for name in numeric:
        if name.endswith((".fh",".rh")):
            result[name] = grouped[name].min().where(grouped[name].count().eq(6))
        if ".payout_" in name:
            result[name] = grouped[name].sum(min_count=6)
    for name in five.filter(regex="setter$"):
        # Publish the setter at the observed tightest directional headroom.
        direction = ".fh" if name.endswith("export_setter") else ".rh"
        col = name.split(".")[0]+direction
        finite = numeric[col].dropna()
        idx = finite.groupby(finite.index.ceil("30min")).idxmin()
        result[name] = pd.Series(five.loc[idx.to_numpy(),name].to_numpy(),index=idx.index).where(result[col].notna())
    return result


def add_payout(frame, settled, registry):
    qt = quarter_of(frame.index).astype(str)
    for link,(a,b) in LINKS.items():
        for suffix,code in [("forward",a+b),("reverse",b+a)]:
            col = code+"_pos"
            if col not in settled:
                continue
            props = registry[registry.direction.eq(code)].set_index("quarter").PROPORTION
            frame[link+".payout_"+suffix] = settled[col].reindex(frame.index) * qt.map(props).to_numpy(float)/100
            if link=="Basslink":
                frame.loc[frame.index<=pd.Timestamp("2026-07-01"),link+".payout_"+suffix] = np.nan
    return frame


def prepare():
    PANELS.mkdir(parents=True,exist_ok=True)
    sources = set()
    weather_frame = weather(sources)
    driver_file = BASE/"processed/drivers.parquet"
    sources.add(driver_file)
    driver = pd.read_parquet(driver_file,columns=[r+"1__"+m for r in REGIONS for m in
                             ["demand","wind_available","solar_available","available_generation"]])
    ren = {"wind_available":"wind","solar_available":"solar","available_generation":"generation","demand":"demand"}
    driver.columns = [name.split("__")[0][:-1]+"."+ren[name.split("__")[1]] for name in driver]
    prices_file = VAL/"panel/prices.parquet"
    links_file = VAL/"panel/interconnectors.parquet"
    settle_file = VAL/"settlement/directional_5min.parquet"
    registry_file = ROOT/"reports/interregional_valuation_research_v2/evidence/sra_unit_registry.csv"
    sources.update([prices_file,links_file,settle_file,registry_file])
    registry = pd.read_csv(registry_file)
    halves = []
    def partition(label, frame):
        parquet(PANELS/(label+".parquet"),frame)
        halves.append(summarize(frame))
    for period in pd.period_range("2023-09","2026-08",freq="M"):
        filters = [("time",">",period.start_time),("time","<=",(period+1).start_time)]
        p = pd.read_parquet(prices_file,filters=filters,columns=["time","REGIONID","RRP"])
        f = pd.read_parquet(links_file,filters=filters,columns=["time","INTERCONNECTORID",*ICCOL])
        s = pd.read_parquet(settle_file,filters=filters)
        native = wide(p,"PRICE").join(wide(f,"INTERCONNECTORRES"),how="outer")
        partition(str(period),add_payout(native,s,registry))
    # September prices complete the bridge between the valuation and PEC archives.
    url = json.loads(next((REGIME/"raw").glob("*DISPATCHREGIONSUM*202609*.zip.json")).read_text())["url"].replace("DISPATCHREGIONSUM","DISPATCHPRICE")
    sep_price = download(url,DATA/"sources/2026-09-dispatchprice.zip")
    sep = [wide(next(iter(extract_all(sep_price).values())),"PRICE")]
    sources.add(sep_price)
    for short,name in [("REGIONSUM","DISPATCHREGIONSUM"),("INTERCONNECTORRES","DISPATCHINTERCONNECTORRES")]:
        src = next((REGIME/"extension"/name).glob("*202609010000.parquet"))
        sources.add(src)
        sep.append(wide(pd.read_parquet(src),short))
    native = pd.concat(sep,axis=1).sort_index()
    partition("2026-09",native.loc[(native.index>"2026-09-01") & (native.index<="2026-10-01")])
    days = defaultdict(list)
    archive_index = PEC/"dispatch_sources.csv"
    sources.add(archive_index)
    inventory = pd.read_csv(archive_index)
    declared = inventory[inventory["archive"].str.startswith("PUBLIC_DISPATCHIS_",na=False) & inventory.status.eq("available")]
    for record in declared.to_dict("records"):
        f=ROOT/record["file"]
        if sha(f)!=record["sha256"]:
            raise ValueError(f"Dispatch archive differs from its retained source manifest: {f}")
        stamp = re.search(r"DISPATCHIS_(\d+)",f.name).group(1)
        label = pd.to_datetime(stamp[:8]).date() if len(stamp)==8 else (pd.to_datetime(stamp,format="%Y%m%d%H%M") - pd.Timedelta(seconds=1)).date()
        days[str(label)].append(f)
    for day,files in sorted(days.items()):
        daily = [f for f in files if re.fullmatch(r"PUBLIC_DISPATCHIS_\d{8}.zip",f.name)]
        files = daily or files
        sources.update(files)
        cache = DATA/"dispatch_cache"/(day+".parquet")
        cache.parent.mkdir(parents=True,exist_ok=True)
        fingerprint = sha(Path(__file__)) + "".join(sha(f) for f in files)
        stampfile = cache.with_suffix(".hash")
        if not (cache.exists() and stampfile.exists() and stampfile.read_text()==fingerprint):
            parquet(cache,from_dispatch(files))
            stampfile.write_text(fingerprint)
        native = pd.read_parquet(cache)
        start = pd.Timestamp(day)
        partition(day,native[(native.index>start)&(native.index<=start+pd.Timedelta(days=1))])
    hh = pd.concat(halves).sort_index()
    if not hh.index.is_unique:
        raise ValueError("Source partitions overlap")
    for c in driver:
        hh[c] = driver[c].reindex(hh.index).combine_first(hh[c])
    hh = hh.join(weather_frame)
    # Store exact dated invocation/asset evidence and episode IDs separate from numeric targets.
    rp = REGIME/"panel.parquet"
    sources.add(rp)
    ev = pd.read_parquet(rp,columns=["time","connector","direction","outage_state","active_sets","active_assets","episode_ids","electrical_positive_mw","electrical_negative_mw"])
    ev = ev[ev.direction.eq("forward")].drop(columns="direction")
    ev = ev.set_index(["time","connector"]).unstack()
    ev.columns = [k+"."+v for v,k in ev.columns]
    hh = hh.join(ev)
    pec_states = PEC/"half_hour.parquet"
    sources.add(pec_states)
    config = pd.read_parquet(pec_states,columns=["time","configuration","nsw_sa_episode_id","sa_nsw_episode_id"]).set_index("time")
    hh = hh.join(config.add_prefix("PEC."))
    parquet(DATA/"half_hour.parquet",hh)
    write_json(BUILT,{"sources":[{"path":p.relative_to(ROOT).as_posix(),"sha256":sha(p),"bytes":p.stat().st_size} for p in sorted(sources)],
        "native_partitions":[p.name for p in sorted(PANELS.glob("*.parquet"))],
        "five_minute_start":"2023-09-01 00:05","half_hour_end":str(hh.index.max()),
        "features":FEATURES, "calendar":"Fixed UTC+10, 00:30 to next 00:00, interval ending",
        "settlement":"Directional pool, gross settled positive amount times published unit share; blanks outside retained settlement coverage."})
    return hh


if __name__=="__main__":
    prepare()
