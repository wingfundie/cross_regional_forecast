"""Whole-day conditional analogues with shared regional prices and simultaneous link flows."""
from __future__ import annotations

from functools import lru_cache
import re
import json

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from .common import CLOCK, DATA, FEATURES, GRIDS, LINKS, METRICS, REGIONS, ROOT, grid, records, serial
from .data import PANELS


@lru_cache(maxsize=1)
def commissioning_cash():
    from .quarter import unit_terms
    path=DATA/"quarter_commissioning_5min.parquet"
    if not path.exists():
        return pd.DataFrame(index=pd.DatetimeIndex([],name="time"))
    frame=pd.read_parquet(path)
    amounts={}
    for link,(a,b) in LINKS.items():
        for direction,code in (("forward",a+b),("reverse",b+a)):
            periods=(frame.index-pd.Timedelta(nanoseconds=1)).to_period("Q")
            props={p:(unit_terms(p,p.end_time,code) or (None,np.nan))[1] for p in periods.unique()}
            for source,dest in (("settled","payout"),("proxy","calculated_payout")):
                if code+"_"+source in frame:
                    amounts[f"{link}.{dest}_{direction}"]=frame[code+"_"+source]*periods.map(props).to_numpy(float)
    return pd.DataFrame(amounts,index=frame.index)


def explicit_date(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
        raise ValueError("Enter the NEM calendar day as YYYY-MM-DD.")
    return pd.Timestamp(value)


def phase(day):
    """Month/day on a common leap calendar for seasonal distance around New Year."""
    return pd.Timestamp(2000,day.month,day.day).dayofyear


def day_arrays(frame):
    labels = (frame.index-pd.Timedelta(nanoseconds=1)).normalize()
    grouped = frame.groupby(labels)
    days = grouped.size()
    dates = days[days.eq(48)].index
    eligible = frame.loc[labels.isin(dates)].copy()
    if not (eligible.index.minute.isin([0,30]).all() and eligible.index.is_unique):
        raise ValueError("Half-hour panel has misaligned or duplicate timestamps.")
    values = eligible[FEATURES].to_numpy(dtype=float).reshape(len(dates),48,len(FEATURES))
    keep = np.isfinite(values).all(axis=(1,2))
    for r in REGIONS:
        keep &= np.isfinite(eligible[r+".price"].to_numpy().reshape(-1,48)).all(axis=1)
    for k in LINKS:
        present = np.isfinite(eligible[k+".flow"].to_numpy().reshape(-1,48)).all(axis=1)
        if k=="PEC":
            present |= dates < "2026-10-01"
        keep &= present
    dates = dates[keep]
    return dates, eligible.loc[(eligible.index-pd.Timedelta(nanoseconds=1)).normalize().isin(dates)], values[keep]


def tokens(values):
    return {token for value in values if isinstance(value,str) for token in value.split("|") if token}


def robust_scales(x):
    points = x.reshape(-1,x.shape[-1])
    q25,q75 = np.quantile(points,[.25,.75],axis=0)
    floors = [1.0 if k.endswith(".temperature") else 50.0 for k in FEATURES]
    return np.maximum(q75-q25,floors)


def distance_components(path, candidates, scale):
    return np.sqrt(np.mean(np.square((candidates-path[None,:,:])/scale),axis=1))


def representative_groups(spreads,flows):
    """Two medoids if a second recurrent shape is distinguishable on real matched days."""
    transformed = np.concatenate([np.arcsinh(spreads/50),flows/max(100,np.nanpercentile(np.abs(flows),75))],axis=1)
    return medoids(transformed)


def medoids(transformed):
    n = len(transformed)
    if not n:
        return []
    d = cdist(transformed,transformed,"cityblock")/transformed.shape[1]
    central = int(np.argmin(d.sum(axis=1)))
    if n < 6 or d[:,central].mean()<1e-8:
        return [(central,np.arange(n))]
    # Enumerating pairs is cheap for at most thirty neighbours. Both groups must recur.
    best_cost, best = np.inf,None
    for i in range(n):
        for j in range(i+1,n):
            left = d[:,i]<=d[:,j]
            count = int(left.sum())
            if min(count,n-count)<max(2,int(n*.12)):
                continue
            cost = np.minimum(d[:,i],d[:,j]).mean()
            if cost<best_cost:
                best_cost,best = cost,[(i,np.flatnonzero(left)),(j,np.flatnonzero(~left))]
    if best is None or best_cost > .80*d[:,central].mean():
        return [(central,np.arange(n))]
    return sorted(best,key=lambda row:-len(row[1]))


class DayLibrary:
    def __init__(self, half_hours, unit_paths=None,unit_catalog=None,episode_links=None,northern_states=None):
        self.days,self.panel,self.x = day_arrays(half_hours.sort_index())
        self.dates = self.days.strftime("%Y-%m-%d").tolist()
        self.by_date = {v:i for i,v in enumerate(self.dates)}
        self.grids = np.array([grid(k) for k in self.dates])
        self.northern = np.array([(northern_states or {}).get(d,"unknown") for d in self.dates])
        self.phase = np.array([phase(d) for d in self.days])
        self.scale = robust_scales(self.x)
        self.series = {c:self.panel[c].to_numpy().reshape(-1,48) for c in self.panel}
        self.sets = {}
        self.episodes = {}
        self.assets = {}
        self.episode_links = episode_links or {}
        for link in LINKS:
            self.sets[link] = self.daily_tokens(link+".active_sets")
            self.episodes[link] = self.daily_tokens(link+".episode_ids")
            self.assets[link] = self.daily_tokens(link+".active_assets")
        self.network_sets=[set.union(*(self.sets[l][i] for l in LINKS)) for i in range(len(self.days))]
        self.flow = {l:self.series[l+".flow"] for l in LINKS}
        self.spread = {l:self.series[b+".price"]-self.series[a+".price"] for l,(a,b) in LINKS.items()}
        self.iqr_radius = 1.5
        self.neighbours = 24
        self.unit_catalog=unit_catalog or []
        self.unit_series={}
        self.unit_scales={}
        if unit_paths is not None:
            for col,series in unit_paths.reindex(self.panel.index).items():
                values=series.to_numpy().reshape(-1,48)
                self.unit_series[col]=values
                valid=values[np.isfinite(values)]
                self.unit_scales[col]=max(10.,np.quantile(valid,.9)-np.quantile(valid,.1)) if len(valid) else 10.

    def outage_episodes(self,i,family):
        if family=="any":
            ids=set.union(*(self.episodes[l][i] for l in LINKS))
            return {self.episode_links.get(v,{}).get("canonical_id",v) for v in ids} - {None}
        linked=set()
        for link in LINKS:
            if family not in self.sets[link][i]:
                continue
            for names,ids in zip(self.series[link+".active_sets"][i],self.series[link+".episode_ids"][i]):
                if family not in tokens([names]):
                    continue
                for episode in tokens([ids]):
                    record=self.episode_links.get(episode,{})
                    if family in record.get("sets",[]) and record.get("canonical_id"):
                        linked.add(record["canonical_id"])
        return linked

    def network_groups(self,days):
        # Define modes by one joint network shape, independent of the plotted border.
        shape=[]
        pairs=set()
        for link,pair in LINKS.items():
            flow=self.flow[link][days]
            if not np.isfinite(flow).all():
                continue
            if pair not in pairs:
                shape.append(np.arcsinh(self.spread[link][days]/50))
                pairs.add(pair)
            shape.append(flow/max(100,np.quantile(np.abs(flow),.75)))
        return medoids(np.concatenate(shape,axis=1))

    def daily_tokens(self, column):
        if column not in self.series:
            return [set() for _ in self.days]
        return [tokens(row) for row in self.series[column]]

    def catalogue(self):
        return {"regions":REGIONS,"links":LINKS,"dates":self.dates,"clock":CLOCK,
                "grids":[{"id":k,"label":v} for k,v in GRIDS.items()],
                "drivers":[{"key":c,"region":c.split(".")[0],"metric":c.split(".")[1],
                    "label":c.split(".")[0]+" "+METRICS[c.split(".")[1]][0],"unit":METRICS[c.split(".")[1]][1]} for c in FEATURES],
                "outages":sorted(set.union(set(),*(s for rows in self.sets.values() for s in rows))),
                "grid_dates":dict(zip(self.dates,self.grids.tolist())),"unit_controls":self.unit_catalog,
                "qni_states":sorted(set(self.northern.tolist()))}

    def same_season(self,day):
        delta = np.abs(self.phase-phase(day))
        return np.minimum(delta,366-delta)<=45

    def inputs(self,day):
        explicit_date(day)
        if day not in self.by_date:
            raise ValueError("No complete observed network day for this date.")
        i = self.by_date[day]
        pool = self.same_season(self.days[i]) & (self.grids==self.grids[i])
        quantiles = np.quantile(self.x[pool],[.20,.50,.80],axis=0)
        return {"date":day,"grid":self.grids[i],"qni_state":self.northern[i],"paths":{k:serial(self.x[i,:,j]) for j,k in enumerate(FEATURES)},
            "profiles":{k:{name:serial(quantiles[n,:,j]) for n,name in enumerate(("low","base","high"))} for j,k in enumerate(FEATURES)},
            "profile_days":int(pool.sum()),"profile_definition":"Clock-specific P20 / P50 / P80 in the same grid era within 45 calendar days of the chosen date.",
            "outages":sorted(set.union(*(self.sets[l][i] for l in LINKS))),
            "unit_paths":{k:serial(v[i]) for k,v in self.unit_series.items() if np.isfinite(v[i]).all()}}

    def scenario(self,request):
        if not isinstance(request,dict):
            raise ValueError("Supply a JSON scenario object.")
        date = explicit_date(request.get("date"))
        grid_id,link,outage = (request.get(key) for key in ("grid","link","outage"))
        if grid_id not in GRIDS or link not in LINKS or not isinstance(outage,str) or not outage.strip():
            raise ValueError("Select a listed network configuration, a link and an explicit outage condition.")
        paths = request.get("paths")
        if not isinstance(paths,dict) or set(paths)!=set(FEATURES):
            raise ValueError("Specify all 25 region/driver paths using the template. Extra or missing paths cannot be matched.")
        x = np.array([paths[f] for f in FEATURES],dtype=float).T
        if x.shape!=(48,len(FEATURES)) or not np.isfinite(x).all():
            raise ValueError("Every driver needs 48 finite values, ending at 00:30 through 24:00 NEM time.")
        if any((x[:,j]<0).any() for j,c in enumerate(FEATURES) if c.split(".")[1] in {"wind","solar","generation"}):
            raise ValueError("Wind, grid solar and available generation must be nonnegative.")
        base = self.same_season(date) & (self.days!=date)
        mask = base & (self.grids==grid_id)
        qni_state=request.get("qni_state","any")
        if qni_state!="any":
            if qni_state not in self.northern:
                raise ValueError("Select a documented QNI control state.")
            mask &= (self.northern==qni_state) & (qni_state not in {"unknown","mixed"})
        if link=="PEC":
            mask &= self.days>="2026-10-01"
        if outage!="any":
            mask &= np.array([outage in sets for sets in self.network_sets])
        unit_request=request.get("unit_controls",[])
        if not isinstance(unit_request,list):
            raise ValueError("Supply unit_controls as a list of named daily paths.")
        controls={}
        for item in unit_request:
            if not isinstance(item,dict) or item.get("id") not in self.unit_series or item["id"] in controls:
                raise ValueError("Use each supported generator or group control at most once.")
            v=np.asarray(item.get("values"),dtype=float)
            if v.shape!=(48,) or not np.isfinite(v).all():
                raise ValueError("Each generator control needs 48 finite values.")
            if (item["id"].endswith(".availability") or item["id"].endswith(".initial_bdu_mwh")) and (v<0).any():
                raise ValueError("Offered availability and stored energy must be nonnegative.")
            controls[item["id"]]=v
            mask &= np.isfinite(self.unit_series[item["id"]]).all(axis=1)
        ids = np.flatnonzero(mask)
        result = {"grid":grid_id,"link":link,"date":request["date"],"outage":outage,
                  "eligible_days":len(ids),"matched_days":0,"episodes":0,"nearest":[],"differences":[],"paths":[],"unit_controls":list(controls),
                  "qni_state":qni_state}
        if not len(ids):
            reason = ("This future release has no observed whole-network days. Use the replay controls for modelled sensitivities."
                      if grid_id=="future_pec" else "No other compatible day meets the requested season, grid and outage. No observed path is available.")
            return dict(result,status="unavailable",message=reason)
        components = distance_components(x,self.x[ids],self.scale)
        names=list(FEATURES)
        distances=[np.mean(components**2,axis=1)]
        for key,v in controls.items():
            difference=np.sqrt(np.mean(((self.unit_series[key][ids]-v)/self.unit_scales[key])**2,axis=1))
            components=np.column_stack((components,difference))
            distances.append(difference**2)
            names.append(key)
        dist = np.sqrt(np.mean(distances,axis=0))
        order = np.argsort(dist,kind="stable")
        matching=components[:,:len(FEATURES)].max(axis=1)<=self.iqr_radius
        # A historically constant input has no empirical response to a change.
        # A scaling floor for noisy small MW readings cannot manufacture support.
        flat=self.x[ids].reshape(-1,len(FEATURES))
        invariant=np.ptp(flat,axis=0)<1e-8
        if invariant.any() and np.any(np.abs(x[:,invariant]-flat[0,invariant])>.01):
            matching[:]=False
        if controls:
            matching &= components[:,len(FEATURES):].max(axis=1)<=.25
        exact = order[matching[order]]
        selected = exact[:self.neighbours] if len(exact) else order[:min(3,len(order))]
        result["nearest"] = [{"date":self.dates[ids[k]],"distance":round(float(dist[k]),3)} for k in order[:self.neighbours]]
        result["matched_days"] = len(exact)
        episodes = set.union(set(),*(self.outage_episodes(ids[k],outage) for k in exact[:self.neighbours]))
        result["episodes"] = len(episodes)
        supported = len(exact)>=20 and (outage=="any" or len(episodes)>=5)
        differences = components[order[0]]
        for j in np.argsort(-differences)[:3]:
            result["differences"].append(f"{names[j]} differs by {differences[j]:.2f} scaled units RMS on the closest day.")
        observed = ids[selected]
        groups = self.network_groups(observed)
        result["mode_drivers"]=[]
        if len(groups)==2:
            # Compare independent 3-hour block means. Label associations between
            # observed modes without attributing the difference to one intervention.
            curves=[self.x[observed[group]].mean(axis=0).reshape(8,6,-1).mean(axis=1) for _,group in groups]
            delta=(curves[0]-curves[1])/self.scale
            strength=np.abs(delta).max(axis=0)
            for j in np.argsort(-strength)[:3]:
                k=int(np.abs(delta[:,j]).argmax())
                unit=METRICS[FEATURES[j].split(".")[1]][1]
                result["mode_drivers"].append(f"{FEATURES[j]} averaged {curves[0][k,j]:,.1f} vs {curves[1][k,j]:,.1f} {unit} across the two groups from {3*k:02d}:00 to {3*(k+1):02d}:00.")
        for n,(medoid,members) in enumerate(groups):
            i = observed[medoid]
            label = ("Typical matched day" if n==0 else "Alternative matched day") if supported else "Historical comparison"
            result["paths"].append(self.output_path(i,link,label,
                    len(members)/len(observed) if supported else None,
                    [self.dates[observed[k]] for k in members]))
        result.update(status="supported" if supported else "thin",
            message=(f"Shape frequencies use the {len(observed)} closest qualifying whole days."
                     if supported else "Few independent comparable days or linked outage episodes. The displayed dates are examples; frequency is unavailable."))
        return result

    def output_path(self,i,link,label,frequency,members):
        def value(k):
            return serial(self.series[k][i]) if k in self.series else [None]*48
        a,b = LINKS[link]
        f = self.series[link+".export_setter"][i]
        r = self.series[link+".import_setter"][i]
        compact = lambda v: "" if pd.isna(v) else str(v)
        return {"label":label,"date":self.dates[i],"frequency":frequency,"member_dates":members,
                "prices":{k:value(k+".price") for k in REGIONS},"flows":{k:value(k+".flow") for k in LINKS},
                "qni_state":self.northern[i],
                "spread":serial(self.spread[link][i]),"loss":value(link+".loss"),
                "headroom_forward":value(link+".fh"),"headroom_reverse":value(link+".rh"),
                "setters":[f"Export {compact(u) or '—'} / import {compact(v) or '—'}" for u,v in zip(f,r)],
                "payout_forward":value(link+".payout_forward"),"payout_reverse":value(link+".payout_reverse"),
                "calculated_payout_forward":value(link+".calculated_payout_forward"),
                "calculated_payout_reverse":value(link+".calculated_payout_reverse"),
                "scarcity":value(link+".scarcity"),"constraint_sets":sorted(self.sets[link][i]),
                "asset_ids":sorted(self.assets[link][i]),"episode_ids":sorted(self.episodes[link][i]),
                "pec_limit_episode_ids":sorted(set.union(*(tokens(self.series[c][i]) for c in
                    ("PEC.nsw_sa_episode_id","PEC.sa_nsw_episode_id") if c in self.series),set())),
                "electrical_positive_mw":value(link+".electrical_positive_mw"),
                "electrical_negative_mw":value(link+".electrical_negative_mw"),
                "pec_configuration":[compact(v) for v in self.series["PEC.configuration"][i]]}


@lru_cache(maxsize=1)
def library():
    hh=pd.read_parquet(DATA/"half_hour.parquet")
    cash=commissioning_cash()
    if len(cash):
        extra=cash.groupby(cash.index.ceil("30min")).sum(min_count=6)
        for c in extra:
            hh[c]=extra[c].reindex(hh.index).combine_first(hh[c]) if c in hh else extra[c].reindex(hh.index)
    episode_index=ROOT/"data/forecast_experiments/conditional_regimes_v1/bundle/manifest.json"
    from .northern import states
    return DayLibrary(hh,pd.read_parquet(DATA/"unit_paths.parquet"),
                      json.loads((DATA/"unit_inputs.json").read_text("utf-8"))["catalog"],
                      json.loads(episode_index.read_text("utf-8"))["episode_links"],states())


def native_rows(day,link):
    start = explicit_date(day)
    if link not in LINKS:
        raise ValueError("Unknown interconnector.")
    filename = day if day>="2026-10-01" else day[:7]
    path = PANELS/(filename+".parquet")
    if not path.exists():
        raise ValueError("No native intervals for this day.")
    frame = pd.read_parquet(path,filters=[("time",">",start),("time","<=",start+pd.Timedelta(days=1))])
    a,b = LINKS[link]
    if link+".flow" not in frame or frame.empty:
        return []
    out = frame[[a+".price",b+".price"]].copy()
    for col in ["flow","metered","upper","lower","export_setter","import_setter","mlf","payout_forward","payout_reverse"]:
        if link+"."+col in frame:
            out[col] = frame[link+"."+col]
    out["spread"] = out[b+".price"]-out[a+".price"]
    out["loss_component"] = out[a+".price"]*(out.mlf-1)
    out["headroom_forward"] = out.upper-out.flow
    out["headroom_reverse"] = out.flow-out.lower
    if day>="2026-07-01":
        for c,v in commissioning_cash().filter(like=link+".").items():
            name=c.split(".",1)[1]
            values=v.reindex(out.index)
            out[name]=values.combine_first(out[name]) if name in out else values
    # Join the equation version and the strongest observed unit term at the
    # same five-minute interval. A reconstructed leader may differ from AEMO's setter.
    slug={"QNI":"qni","Directlink":"directlink","VNI":"vni","Heywood":"vsa","Murraylink":"murraylink","Basslink":"basslink"}.get(link)
    if slug:
        parts=[]
        units=[]
        for month in sorted(set(out.index.strftime("%Y-%m"))):
            folder=ROOT/f"data/constraint_{slug}_2y/months"/month
            fact=folder/"constraint_features_5min.parquet"
            pressure=folder/"unit_pressure_5min.parquet"
            bounds=[("time",">",start),("time","<=",start+pd.Timedelta(days=1))]
            if fact.exists():
                columns=["time","upper_constraint","lower_constraint","upper_version_key","lower_version_key","upper_gen_tightening","lower_gen_tightening","upper_room","lower_room"]
                parts.append(pd.read_parquet(fact,columns=columns,filters=bounds).set_index("time"))
            if pressure.exists():
                units.append(pd.read_parquet(pressure,columns=["time","direction","constraint","DUID","tightening_mw"],filters=bounds))
        if parts:
            out=out.join(pd.concat(parts).loc[lambda x:~x.index.duplicated()].add_prefix("reconstructed_"))
        if units:
            u=pd.concat(units).dropna(subset=["tightening_mw"])
            u=u[u.tightening_mw>0].sort_values("tightening_mw",ascending=False).drop_duplicates(["time","direction"])
            if len(u):
                u=u.set_index(["time","direction"]).unstack()
                u.columns=[f"{direction}_largest_tightening_{name}" for name,direction in u.columns]
                out=out.join(u)
    return records(out.rename_axis("time").reset_index())
