"""Retrospective weekly segmentation. A break is a review date, never an explanation."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .common import DATA,guard,STATE
from .native import store_frame
from .profiles import FIRST,LAST,write,ratio

def segments(z,penalty,minlen=3):
    """Exact L2 optimal partition on a short series, no pruning approximation."""
    v=np.atleast_2d(z)
    if len(v)<minlen*2:return []
    if not np.isfinite(v).all():raise ValueError("non-finite change matrix")
    d=len(v)
    pref=np.vstack([np.zeros((1,v.shape[1])),v.cumsum(axis=0)])
    norm=np.r_[0,np.sum(v*v,axis=1).cumsum()]
    cost=np.full(d+1,np.inf)
    prev=np.full(d+1,-1)
    cost[0]=-penalty
    for hi in range(minlen,d+1):
        lo=np.arange(hi-minlen+1)
        ss=norm[hi]-norm[lo]-((pref[hi]-pref[lo])**2).sum(axis=1)/(hi-lo)
        vals=cost[lo]+ss+penalty
        pos=np.argmin(vals)
        prev[hi]=pos;cost[hi]=vals[pos]
    out=[];j=d
    while prev[j]>0:
        j=prev[j];out.append(int(j))
    return out[::-1]

def weeks(data):
    f=data[data.valid_day&~data.event_day&(data.day>="2026-07-03")].copy()
    clk=pd.concat([pd.read_parquet(DATA/f"clock_daily_{end}.parquet") for end in [FIRST,LAST]])
    clk=clk.drop_duplicates(["day","duid"])
    # Use sine and cosine weighted by circular concentration. A clock moving
    # through second 299 to 0 therefore stays close to its previous value.
    clk["cos"]=np.cos(2*np.pi*clk.angle/300)*clk.amp
    clk["sin"]=np.sin(2*np.pi*clk.angle/300)*clk.amp
    f=f.merge(clk[["day","duid","sin","cos","h","top","grammar"]],how="left",on=["day","duid"],validate="1:1")
    f["week"]=((pd.to_datetime(f.day)-pd.Timestamp("2026-07-03")).dt.days//7)
    g=f.groupby(["duid","week"])
    z=g[["sin","cos","h","submissions","cycles","fcas_peak","power_std","peak_headroom","load_step","load_eligible"]].mean()
    z["days"]=g.size()
    z["messages"]=g.submissions.sum()
    z["log_rate"]=np.log1p(z.submissions)
    z["top"]=g.top.agg(lambda x:x.dropna().mode().iloc[0] if x.notna().any() else "")
    z["grammar"]=g.grammar.agg(lambda x:x.dropna().mode().iloc[0] if x.notna().any() else "")
    z["q300"]=ratio(g.peak_cheap.sum(),g.peak_base.sum())
    z["earlier"]=ratio(g.t30_cheap.sum(),g.t30_cap.sum())
    z["release"]=ratio(g.t30_down.sum(),g.t30_n.sum(),24)
    z["willing"]=ratio(g["load_50"].sum(),g.load_base.sum())
    z["clock_s"]=np.arctan2(z.sin,z["cos"])%(2*np.pi)*300/(2*np.pi)
    z["clock_amp"]=np.sqrt(z.sin**2+z["cos"]**2)
    z=z.reset_index()
    z["begin"]=(pd.Timestamp("2026-07-03")+pd.to_timedelta(z.week*7,unit="D")).dt.strftime("%Y-%m-%d")
    return z[z.days.ge(3)].copy()

def analyse(z,layer):
    if layer=="execution":
        keys=["sin","cos","log_rate","h"]
        units=[.30,.30,.55,.6]
        z=z[z.messages.ge(24)].copy()
    else:
        keys=["q300","earlier","release","willing","cycles","fcas_peak","peak_headroom"]
        units=[.15,.15,.12,.15,.23,.15,.2]
    z=z.dropna(subset=keys)
    rows=[];support=[]
    for uid,g in z.groupby("duid"):
        g=g.sort_values("week")
        for _,block in g.groupby(g.week.diff().gt(1).cumsum()):
            block=block.reset_index(drop=True)
            n=len(block)
            if n<6:continue
            raw=block[keys].to_numpy()
            # Fixed material scales prevent tiny deviations in nearly constant
            # columns from becoming artificial discontinuities.
            x=(raw-np.median(raw,axis=0))/np.asarray(units)
            x=np.clip(x,-4,4)
            if layer=="execution":
                for col in ["top","grammar"]:
                    categorical=pd.get_dummies(block[col],dtype=float).to_numpy()
                    x=np.column_stack([x,categorical*1.65])
            cost=1.25*len(keys)*np.log(n)
            cuts=segments(x,cost)
            more=segments(x,cost*1.5)
            fewer=segments(x,cost*.75)
            support.append(dict(duid=uid,layer=layer,first=block.begin.iloc[0],last=block.begin.iloc[-1],
                                consecutive_weeks=n,changes=len(cuts),higher_penalty=len(more),lower_penalty=len(fewer)))
            for ix,c in enumerate(cuts):
                lo=cuts[ix-1] if ix else 0;hi=cuts[ix+1] if ix+1<len(cuts) else n
                before=raw[lo:c].mean(axis=0);after=raw[c:hi].mean(axis=0)
                j=np.argmax(np.abs(after-before)/units)
                elem=dict(duid=uid,layer=layer,first_week_after=block.begin.iloc[c],weeks_before=c-lo,weeks_after=hi-c,
                          largest_signal=keys[j],before=before[j],after=after[j],size=abs(after[j]-before[j])/units[j],
                          strong=any(abs(c-a)<=1 for a in more) and any(abs(c-a)<=1 for a in fewer))
                for label in ["clock_s","clock_amp","q300","earlier","release","cycles","fcas_peak","submissions"]:
                    for name,sub in [("before",block.iloc[lo:c]),("after",block.iloc[c:hi])]:
                        val=sub[label].mean()
                        if label=="clock_s":val=np.arctan2(sub.sin.mean(),sub["cos"].mean())%(2*np.pi)*300/(2*np.pi)
                        elem[label+"_"+name]=val
                if layer=="execution":
                    elem["template_change"]=block.top.iloc[lo:c].mode().iloc[0]!=block.top.iloc[c:hi].mode().iloc[0]
                    elem["format_change"]=block.grammar.iloc[lo:c].mode().iloc[0]!=block.grammar.iloc[c:hi].mode().iloc[0]
                rows.append(elem)
    return pd.DataFrame(rows),pd.DataFrame(support)

def run():
    z=weeks(pd.read_parquet(DATA/"statistics.parquet"))
    a,b=analyse(z,"execution")
    c,d=analyse(z,"strategy")
    change=pd.concat([a,c],ignore_index=True)
    if len(change):
        change["both_layers_nearby"]=False
        for uid,g in change.groupby("duid"):
            v=pd.to_datetime(g.first_week_after).to_numpy("datetime64[D]").astype(np.int64)
            q=g.layer.to_numpy()
            change.loc[g.index,"both_layers_nearby"]=((abs(v[:,None]-v[None,:])<=14)&(q[:,None]!=q[None,:])).any(axis=1)
        change=change.sort_values(["strong","size"],ascending=False)
    write(change,"change_candidates")
    write(pd.concat([b,d],ignore_index=True),"change_support")
    write(z.drop(columns=["top","grammar"]),"weekly")
    store_frame(change,DATA/"changes.parquet")
    print(len(z),len(a),len(c),int(change.strong.sum()) if len(change) else 0,guard(stage="changes"))

if __name__=="__main__":run()
