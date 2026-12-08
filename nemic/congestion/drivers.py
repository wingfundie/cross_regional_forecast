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
        for kind,region,window in [("sink_evening_residual",b,slice(32,42)),("source_midday_vre",a,slice(20,30)),
                                   ("third_region_evening_wind",THIRD[link],slice(32,42))]:
            skip={"wind","solar","demand"} if kind=="sink_evening_residual" else ({"wind","solar"} if kind=="source_midday_vre" else {"wind"})
            metrics=[lib.x[:,:,FEATURES.index(region+"."+v)] for v in ("demand","wind","solar")]
            treatment={"sink_evening_residual":metrics[0]-metrics[1]-metrics[2],"source_midday_vre":metrics[1]+metrics[2],
                       "third_region_evening_wind":metrics[1]}[kind][:,window].mean(axis=1)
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
                if hi-lo<25:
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
            for k in range(48):
                curves.append(dict(link=link,driver=kind,period=k+1,pairs=len(h),spread_high=s[h,k].mean(),
                    spread_low=s[l,k].mean(),flow_high=f[h,k].mean(),flow_low=f[l,k].mean()))
    pd.DataFrame(rows).to_csv(EVIDENCE/"day_driver_comparisons.csv",index=False)
    pd.DataFrame(curves).to_csv(EVIDENCE/"day_driver_shapes.csv",index=False)
