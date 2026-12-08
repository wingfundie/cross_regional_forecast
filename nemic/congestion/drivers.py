"""Matched high/low fundamental contrasts with explicit directions and full daily response curves."""
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from .common import EVIDENCE, FEATURES, LINKS

THIRD={"QNI":"VIC","Directlink":"VIC","VNI":"SA","Heywood":"NSW","Murraylink":"NSW","Basslink":"SA","PEC":"VIC"}


def contrasts(lib):
    rows,curves=[],[]
    daytypes=lib.days.dayofweek>=5
    for link,(a,b) in LINKS.items():
        evening,midday=slice(32,42),slice(20,30)
        specs=[("sink_evening_residual",b,evening,{"demand","wind","solar"}),
               ("source_midday_vre",a,midday,{"wind","solar"}),
               ("third_region_evening_wind",THIRD[link],evening,{"wind"}),
               ("temperature",b,evening,{"temperature"}),("demand",b,evening,{"demand"}),
               ("generation",a,evening,{"generation"}),("wind",a,midday,{"wind"}),("solar",a,midday,{"solar"})]
        for kind,region,window,skip in specs:
            component={m:lib.x[:,:,FEATURES.index(region+"."+m)] for m in skip}
            if kind=="sink_evening_residual":
                path=component["demand"]-component["wind"]-component["solar"]
            elif kind=="source_midday_vre":
                path=component["wind"]+component["solar"]
            else:
                path=component[next(iter(skip))]
            treatment=path[:,window].mean(axis=1)
            selected=[j for j,k in enumerate(FEATURES) if k not in {region+"."+m for m in skip}]
            controls=(lib.x/lib.scale)[:,:,selected].reshape(len(lib.days),8,6,len(selected)).mean(axis=2).reshape(len(lib.days),-1)
            high,low=[],[]
            stratum=pd.DataFrame({"grid":lib.grids,"quarter":lib.days.quarter,"weekend":daytypes})
            for _,group in stratum.groupby(["grid","quarter","weekend"]):
                idx=group.index.to_numpy()
                idx=idx[np.isfinite(lib.flow[link][idx]).all(axis=1)]
                if len(idx)<40:
                    continue
                lo,hi=np.quantile(treatment[idx],[.25,.75])
                if hi-lo<(1.0 if kind=="temperature" else 25.0):
                    continue
                h,l=idx[treatment[idx]>=hi], idx[treatment[idx]<=lo]
                dist=cdist(controls[h],controls[l])/np.sqrt(controls.shape[1])
                pairs=np.argwhere(dist<=1.)
                order=np.argsort(dist[pairs[:,0],pairs[:,1]],kind="stable") if len(pairs) else []
                used=set()
                for u,v in pairs[order]:
                    i,j=h[u],l[v]
                    if i in used or j in used or abs((lib.days[i]-lib.days[j]).days)<2:
                        continue
                    high.append(i);low.append(j);used.update([i,j])
            h=np.array(high,dtype=int);l=np.array(low,dtype=int)
            row={"link":link,"driver":kind,"treatment_region":region,"pairs":len(h),
                 "clock_window":"16:00–21:00" if window.start==32 else "10:00–15:00"}
            if not len(h):
                rows.append(row)
                continue
            s,f=lib.spread[link],lib.flow[link]
            diff=(s[h]-s[l])[:,window].mean(axis=1)
            # Weekly clusters by the high-side day retain dependence among neighbouring events.
            weeks=lib.days[h].to_period("W")
            grouped=pd.DataFrame({"week":weeks,"v":diff}).groupby("week").v.agg(["sum","count"])
            rng=np.random.default_rng(196)
            draws=rng.integers(0,len(grouped),(500,len(grouped)))
            sums=grouped["sum"].to_numpy()[draws].sum(axis=1)
            sizes=grouped["count"].to_numpy()[draws].sum(axis=1)
            lo,hi=np.quantile(sums/sizes,[.025,.975])
            row.update(difference_mw=np.mean(treatment[h]-treatment[l]),flow_delta_mw=(f[h]-f[l])[:,window].mean(),
                       spread_delta_aud_mwh=diff.mean(),spread_ci_lo=lo,spread_ci_hi=hi)
            col=link+".payout_forward"
            if col in lib.series:
                daily=lib.series[col].sum(axis=1)
                cash=daily[h]-daily[l];valid=np.isfinite(cash)
                row.update(settled_pairs=int(valid.sum()),payout_delta_aud_per_unit=cash[valid].mean() if valid.any() else np.nan)
            rows.append(row)
            if kind in {"temperature","demand","generation","wind","solar"}:
                continue
            for k in range(48):
                curves.append(dict(link=link,driver=kind,period=k+1,pairs=len(h),spread_high=s[h,k].mean(),
                    spread_low=s[l,k].mean(),flow_high=f[h,k].mean(),flow_low=f[l,k].mean()))
    rows=pd.DataFrame(rows)
    separate=rows.driver.isin(["temperature","demand","generation","wind","solar"])
    rows.loc[separate].rename(columns={"difference_mw":"driver_difference"}).assign(driver_unit=lambda f:np.where(f.driver.eq("temperature"),"deg C","MW")).to_csv(EVIDENCE/"day_individual_drivers.csv",index=False)
    rows.loc[~separate].to_csv(EVIDENCE/"day_driver_comparisons.csv",index=False)
    pd.DataFrame(curves).to_csv(EVIDENCE/"day_driver_shapes.csv",index=False)
    recent=[]
    for era in np.unique(lib.grids):
        ix=(lib.grids==era)&np.isfinite(lib.flow["PEC"]).all(axis=1)
        if ix.any():
            for label,win in [("Midday",slice(20,30)),("Evening",slice(32,42))]:
                f=lib.flow["PEC"][ix,win]
                recent.append(dict(era=era,window=label,days=int(ix.sum()),first=str(lib.days[ix].min().date()),last=str(lib.days[ix].max().date()),median_flow=float(np.median(f)),median_spread=float(np.median(lib.spread["PEC"][ix,win])),reverse_share=float((f<0).mean())))
    pd.DataFrame(recent).to_csv(EVIDENCE/"pec_commissioning_windows.csv",index=False)

    # Clock percentiles compare like half-hours across complete observed days.
    profiles=[]
    for link in LINKS:
        valid=np.isfinite(lib.flow[link]).all(axis=1)&np.isfinite(lib.spread[link]).all(axis=1)
        groups={"all":valid}
        if link=="PEC":
            groups.update({era:valid&(lib.grids==era) for era in ("pec_oct","pec_testing")})
        for group,mask in groups.items():
            if not mask.any():
                continue
            clock=pd.DataFrame({"period":np.arange(1,49),"link":link,"group":group,"days":int(mask.sum()),
                                "first":str(lib.days[mask].min().date()),"last":str(lib.days[mask].max().date())})
            for name,values in (("flow",lib.flow[link]),("spread",lib.spread[link])):
                for label,q in (("p10",.1),("median",.5),("p90",.9)):
                    clock[name+"_"+label]=np.quantile(values[mask],q,axis=0)
            profiles.append(clock)
    pd.concat(profiles,ignore_index=True).to_csv(EVIDENCE/"link_clock_profiles.csv",index=False)
