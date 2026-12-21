"""Offline figures built exclusively from the published tabular exhibits."""
from __future__ import annotations
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter,PercentFormatter
from matplotlib.colors import LinearSegmentedColormap
from .common import REPORT,EVIDENCE
from .outputs import csv
from .profiles import FIRST,LAST
from .theme.report_theme import matplotlib_style
from .storage import measure

FIGS=REPORT/"charts"
INK="#162d42";MUTED="#516a78";LINE="#dce5e9";BLUE="#2a679e";TEAL="#087f7b";GOLD="#b66629";ROSE="#a54253";VIOLET="#6d5aa1"
COLORS=[BLUE,TEAL,GOLD,VIOLET,"#657b89"]
S=["S1","S2","S3","S4","S5"]
LAB=["Early supply","Late release","Higher offers","FCAS-active","Mixed offers"]
NAMES=[k+"   "+s for k,s in zip(S,LAB)]
plt.rcParams.update({**matplotlib_style(),"axes.facecolor":"#ffffff","figure.facecolor":"#ffffff","savefig.facecolor":"#ffffff",
 "axes.spines.top":False,"axes.spines.right":False,"axes.spines.left":False,"axes.spines.bottom":False,
 "axes.grid":False,"axes.axisbelow":True,"axes.labelcolor":MUTED,"text.color":INK,"font.size":10,
 "xtick.color":MUTED,"ytick.color":INK,"xtick.major.size":0,"ytick.major.size":0,"axes.titleweight":600,
 "legend.fontsize":9.4,"lines.solid_capstyle":"round"})

def guides(a,side="x"):
    a.grid(True,axis=side,color=LINE,lw=.7)
    a.tick_params(axis="both",pad=6)
def canvas(title,sub,h=5.15,top=.76,bottom=.13,left=.19,right=.966):
    fig=plt.figure(figsize=(11.45,h))
    fig.text(.026,1-.19/h,title,size=16,weight="bold",va="top",color=INK)
    fig.text(.026,1-.57/h,sub,fontsize=10.2,va="top",color=MUTED)
    fig.subplots_adjust(left=left,right=right,top=top,bottom=bottom)
    return fig
def finish(fig,key):
    FIGS.mkdir(exist_ok=True,parents=True)
    fig.savefig(FIGS/(key+".png"),dpi=136,pad_inches=.14,bbox_inches="tight",metadata={"Software":"NEM battery research"})
    plt.close(fig)
def legend(a,**kwargs):
    a.legend(loc="lower left",bbox_to_anchor=(0,1.005),borderaxespad=0,frameon=False,handlelength=1.9,columnspacing=1.6,**kwargs)
def paxis(a,lo=0,hi=1):
    a.set_xlim(lo,hi)
    a.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    guides(a)
def group_frame():
    g=csv("group_guide")
    return g[g.as_at.eq(LAST)].set_index("strategy").loc[S]

def routine():
    f=group_frame();y=np.arange(5)[::-1]
    fig=canvas("Two groups offer most of their evening volume below the same price",
        "Median share at or below A$300/MWh  ·  16:00–21:00 NEM time  ·  22 September to 20 December 2026",h=4.95,top=.715)
    ax=fig.add_subplot()
    ax.hlines(y,f.t30_cheap,f.peak_cheap,color="#9eb0bf",lw=3)
    ax.scatter(f.t30_cheap,y,facecolor="white",edgecolor=BLUE,s=89,lw=2,zorder=3,label="30 minutes before delivery")
    ax.scatter(f.peak_cheap,y,color=TEAL,s=70,zorder=5,marker="D",edgecolors="white",linewidth=.65,label="Applied offer")
    for j,(k,row) in enumerate(f.iterrows()):
        ax.text(row.t30_cheap-.016,y[j]-.22,f"{100*row.t30_cheap:.0f}%",ha="right",va="center",weight="bold",color=BLUE,size=9.5)
        ax.text(row.peak_cheap+.014,y[j]+.19,f"{100*row.peak_cheap:.0f}%",ha="left",va="center",weight="bold",color=TEAL,size=9.5)
    ax.set_yticks(y,NAMES)
    ax.set_ylim(-.57,4.57);paxis(ax,0,1.02)
    ax.set_xticks(np.arange(0,1.01,.20))
    legend(ax,ncol=2)
    finish(fig,"offer_timing")
    fig=canvas("Higher applied offers are spread across several price bands",
        "Mean share of clipped evening MW by price band  ·  Equal weight per DUID  ·  22 September to 20 December 2026",h=4.8,top=.72)
    a=fig.add_subplot()
    cols=["peak_low","peak_100_300","peak_300_1000","peak_tail","peak_top"]
    colors=["#235782","#21948e","#afa0cd","#d79748","#8f3e59"]
    labels=["≤ $100","$100–300","$300–1,000","Above $1,000","Ceiling tier"]
    low=np.zeros(len(f))
    for j,k in enumerate(cols):
        v=f["mean_"+k].to_numpy()
        a.barh(y,v,height=.6,left=low,color=colors[j],edgecolor="white",lw=.7,label=labels[j])
        for i,x in enumerate(v):
            if x>=.088:a.text(low[i]+x/2,y[i],f"{100*x:.0f}%",ha="center",va="center",color=INK if j in (2,3) else "white",size=9.7,weight="bold")
        low+=v
    a.set_yticks(y,NAMES);a.set_ylim(-.53,4.53)
    paxis(a);legend(a,ncol=5)
    finish(fig,"price_bands")

def day_shapes():
    f=csv("group_half_hours")
    fig=canvas("Late-release batteries also revise supply outside the evening peak",
        "Offer or charging bid as a share of rated MW  ·  Half-hour averages on routine days  ·  22 September to 20 December 2026",
        h=5.05,top=.69,bottom=.105,left=.075,right=.976)
    axes=fig.subplots(1,2,sharey=True)
    lines=[("t30",BLUE,"Supply at T−30"),("applied",TEAL,"Applied supply"),("bid_50",GOLD,"Buy at ≥ $50/MWh"),("available","#91a0ac","Available export")]
    for ax,key in zip(axes,["S1","S2"]):
        q=f[(f["sample"]=="latest")&f.strategy.eq(key)].sort_values("slot")
        for col,color,label in lines:
            ax.plot(q.slot,q[col],lw=1.9 if col!="available" else 1.4,color=color,linestyle="--" if col=="available" else "-",label=label)
        ax.set_title(NAMES[S.index(key)],loc="left",pad=7,size=11)
        ax.axvspan(24,34,color="#f1f5f8",zorder=-4)
        ax.set_xlim(0,47);ax.set_ylim(0,1.04)
        ax.set_xticks([0,8,16,24,32,40],["04:00","08:00","12:00","16:00","20:00","00:00"])
        ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
        guides(ax,"y")
    fig.legend(*axes[0].get_legend_handles_labels(),ncol=4,loc="upper left",bbox_to_anchor=(.025,.833),columnspacing=2.1)
    fig.subplots_adjust(wspace=.085)
    finish(fig,"day_clock")

def high_price():
    data=csv("matched_event_tests")
    fig=canvas("Higher offers did not translate into higher discharge at surprise starts",
       "Difference from S1 in percentage points of rated output  ·  First unwarned interval above A$300/MWh  ·  1 October to 20 December 2026",
       h=4.9,left=.19,right=.926,top=.715,bottom=.13)
    ax=fig.add_subplot()
    for j,(name,lbl,color) in enumerate([("unwarned","Same region and time",BLUE),("unwarned_duration","Also match duration",GOLD)]):
        f=data[(data.source==name)&(data.metric=="utilisation")].set_index("group").loc[S[1:]]
        y=np.arange(4)[::-1]+.12-j*.24
        x=f.delta.to_numpy()*100
        ax.errorbar(x,y,xerr=np.vstack([x-f.lo.to_numpy()*100,f.hi.to_numpy()*100-x]),fmt="o" if not j else "D",
                   color=color,capsize=3.3,lw=1.7,ms=6,markeredgecolor="white",markeredgewidth=.7,label=lbl)
        for i,v in enumerate(x):
            xpos=f.hi.iloc[i]*100+1.2
            if -2.8<xpos<.6:xpos=.8
            ax.text(xpos,y[i],f"{v:+.1f}",color=color,ha="left",va="center",fontsize=9.1,weight="bold")
    ax.axvline(0,color=INK,lw=1)
    ax.set_ylim(-.48,3.48);ax.set_yticks(np.arange(4)[::-1],NAMES[1:])
    ax.set_xlim(-32,21);ax.set_xticks([-30,-20,-10,0,10,20]);guides(ax);legend(ax,ncol=2)
    finish(fig,"matched_output")

def afternoon():
    f=csv("case_fleet")
    w=f[f.day.eq("2026-10-12")].copy()
    w["end"]=pd.to_datetime(w.end)
    w=w[w.end.between("2026-10-12 13:15:00","2026-10-12 15:40:00")].sort_values("end")
    fig=canvas("NSW discharge targets stayed below declared availability",
          "Five-minute intervals ending in NEM time  ·  All scheduled NSW bidirectional units  ·  12 October 2026",
          h=6.5,top=.78,bottom=.085,left=.098,right=.965)
    a,b=fig.subplots(2,1,sharex=True)
    for ax in [a,b]:
        guides(ax,"y")
        ax.set_xlim(w.end.min(),w.end.max())
        ax.axvspan(pd.Timestamp("2026-10-12 14:17:30"),pd.Timestamp("2026-10-12 14:32:30"),color="#fcf0e4",zorder=-4)
    a.plot(w.end,w.RRP,color=GOLD,lw=2.1,marker="o",ms=3.7,label="Regional price")
    a.plot(w.end,w.p5_30,color=BLUE,lw=1.8,linestyle="--",label="30-minute forecast")
    a.set_ylim(-900,25100);a.set_yticks([0,10000,20000],["$0","$10,000","$20,000"])
    a.text(-.072,1.09,"A$/MWh",fontsize=9,color=MUTED,transform=a.transAxes,ha="left")
    a.legend(loc="lower left",bbox_to_anchor=(.09,1.01),ncol=2)
    b.plot(w.end,w.g_cap,color="#8796a5",lw=2.2,label="Available export")
    b.plot(w.end,w.export_target,color=TEAL,lw=2.4,marker="o",ms=3.4,label="Positive targets")
    b.plot(w.end,w.g_q300,color=VIOLET,lw=1.6,linestyle="--",label="Applied at ≤ $300/MWh")
    b.set_ylim(-100,3100);b.set_yticks([0,1000,2000,3000],["0","1,000","2,000","3,000"])
    b.text(-.072,1.09,"MW",fontsize=9,color=MUTED,transform=b.transAxes,ha="left")
    b.legend(loc="lower left",bbox_to_anchor=(.09,1.01),ncol=3)
    b.xaxis.set_major_locator(mdates.MinuteLocator(byminute=[0,15,30,45]));b.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    fig.subplots_adjust(hspace=.36)
    finish(fig,"october_day")

def strategy_change():
    w=csv("weekly");w["begin"]=pd.to_datetime(w.begin)
    fig=canvas("A change in timing can leave the final offer almost unchanged",
        "Share at or below A$300/MWh  ·  Weekly routine observations  ·  3 July to 20 December 2026",
        h=5.15,top=.675,bottom=.12,left=.079,right=.976)
    axes=fig.subplots(1,2,sharey=True)
    changes=csv("change_candidates")
    for a,uid in zip(axes,["MRNBESS1","BBATTERY1"]):
        x=w[w.duid.eq(uid)].copy().set_index("begin").sort_index()
        x=x.reindex(pd.date_range(w.begin.min(),w.begin.max(),freq="7D"))
        for k,l,c in [("earlier","T−30",BLUE),("q300","Applied",TEAL),("release","Large releases",GOLD)]:
            a.plot(x.index,x[k],lw=1.8,color=c,marker="o",ms=3,label=l)
        p=changes[changes.layer.eq("strategy")&changes.duid.eq(uid)&changes.strong].iloc[0]
        a.axvline(pd.Timestamp(p.first_week_after),ls=":",color=INK,lw=1.1)
        a.set_ylim(-.04,1.05)
        a.set_xlim(w.begin.min()-pd.Timedelta(days=3),w.begin.max()+pd.Timedelta(days=4))
        a.set_title(uid,loc="left",fontsize=11,pad=8)
        a.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=7))
        a.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
        a.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
        guides(a,"y")
    fig.legend(*axes[0].get_legend_handles_labels(),ncol=3,loc="upper left",bbox_to_anchor=(.023,.842),columnspacing=2.3)
    fig.subplots_adjust(wspace=.09)
    finish(fig,"week_changes")

def families():
    x=csv("timing_guide")
    t=x[(x.as_at==LAST)&(~x.family.isin(["EU","E0"]))].sort_values(["units","family"],ascending=[False,True])
    d=csv("execution_density")
    d=d[d.as_at==LAST].copy()
    d["bin"]=(d.second//5).astype(int)
    a=d.groupby(["family","bin"]).density.sum().unstack().reindex(t.family).fillna(0).to_numpy()
    fig=canvas("Similar submission times can accompany different offers",
        "Each row is one timing family  ·  Arrival concentration and DUID counts by strategy  ·  22 September to 20 December 2026",
        h=6.6,top=.773,bottom=.142,left=.105,right=.972)
    left,right=fig.subplots(1,2,gridspec_kw={"width_ratios":[2.3,1]})
    cm=LinearSegmentedColormap.from_list("ink",["#f7f9fc","#aad6d5","#2b888a","#064f62"])
    vmax=.37
    im=left.imshow(a,aspect="auto",interpolation="nearest",cmap=cm,vmin=0,vmax=vmax,extent=[0,300,len(t)-.5,-.5])
    left.set_yticks(np.arange(len(t)),[f"{f}   ({n})" for f,n in zip(t.family,t.units)])
    left.set_xticks([0,60,120,180,240,300])
    left.tick_params(labelsize=9,pad=6)
    left.set_xlabel("Second within the five-minute cycle",labelpad=8)
    left.set_title("Message share per five seconds, from 0% (white) to ≥37% (teal)",loc="left",pad=13,size=10.5)
    z=t[[*S,"S0"]].to_numpy()
    other=LinearSegmentedColormap.from_list("strategy",["#f7f9fc","#bdd2e5","#477baf","#244e76"])
    right.imshow(z,aspect="auto",cmap=other,vmin=0,vmax=6,interpolation="nearest")
    right.set_xticks(range(6),[*S,"S0"]);right.set_yticks([])
    right.set_title("Members in each strategy",loc="left",pad=13,size=10.5)
    for j in range(z.shape[1]):
        for i in range(z.shape[0]):
            if z[i,j]:right.text(j,i,str(z[i,j]),ha="center",va="center",size=9.2,color="white" if z[i,j]>3 else INK,weight="bold")
    fig.subplots_adjust(wspace=.105)
    finish(fig,"execution_clocks")

def policy_chart():
    z=csv("policy_full")
    cuts=["all","NSW1","QLD1","SA1","VIC1"]
    fig=canvas("The cost of waiting depends on when the reserve can be released",
        "Change from the day-ahead schedule, A$ per rated MW per day  ·  20% limit and a 30-minute warning  ·  1 October to 20 December 2026",
        h=5.25,top=.722,bottom=.115,left=.155,right=.95)
    a=fig.add_subplot()
    ymin=ymax=0
    for i,key in enumerate(["evening","day"]):
        g=z[(z["plan"]=="T30")&z.window.eq(key)].set_index("sample").loc[cuts]
        y=np.arange(5)[::-1]+.12-.24*i
        x=g.gain.to_numpy()
        lo=g.lo.to_numpy();hi=g.hi.to_numpy()
        ymin=min(ymin,lo.min());ymax=max(ymax,hi.max())
        a.errorbar(x,y,xerr=np.vstack([x-lo,hi-x]),fmt="o" if i==0 else "D",ms=6.5,capsize=3,lw=1.6,
          color=[GOLD,TEAL][i],label=["Evening window","Full trading day"][i])
    span=max(ymax-ymin,1)
    a.set_xlim(ymin-.07*span,ymax+.06*span)
    a.set_yticks(np.arange(5)[::-1],["All units","NSW","Queensland","South Australia","Victoria"])
    a.set_ylim(-.48,4.52);guides(a);legend(a,ncol=2)
    a.axvline(0,color=INK,lw=.9)
    finish(fig,"timing_test")

def earlier_sales():
    changes=csv("response_limits")
    u=changes[changes.duid.eq("LIMBESS1") & changes.day.eq("2026-10-12") & changes.increase].sort_values("end")
    assert len(u)==8 and u.grid_down.all() and u.planned_mwh.eq(0).all()
    fig=canvas("One battery accounted for most of the simulated gain",
        "LIMBESS1 in New South Wales  ·  12 October 2026  ·  Eight extra sales in the model, all during a network flag",
        h=5.8,top=.702,bottom=.21,left=.09,right=.955)
    a=fig.add_subplot()
    x=np.arange(len(u))
    a.bar(x,u.scheduled_mw,color="#d6e8f1",edgecolor="#aacadd",width=.69,label="Simulated export")
    a.scatter(x-.115,u.target,color=GOLD,s=60,marker="D",label="Dispatch target",zorder=4)
    a.scatter(x+.115,u.mean_power,color=TEAL,s=72,edgecolor="#ffffff",lw=.8,label="Measured mean power",zorder=5)
    for i,r in enumerate(u.itertuples()):
        if pd.isna(r.mean_power):
            a.text(i,26,"No complete\nreading",color=MUTED,ha="center",va="center",fontsize=9)
        a.text(i,-.175,f"${r.RRP:,.0f}",transform=a.get_xaxis_transform(),ha="center",color=MUTED,fontsize=9)
    a.text(-.025,-.175,"RRP",transform=a.transAxes,ha="right",color=MUTED,size=9)
    a.set_ylabel("MW",color=INK)
    a.set_xticks(x,pd.to_datetime(u.end).dt.strftime("%H:%M"))
    a.set_xlim(-.6,len(u)-.4)
    a.axhline(0,lw=.85,color=MUTED)
    a.set_ylim(-4.6,56)
    guides(a,"y")
    legend(a,ncol=3)
    fig.text(.52,.042,"Interval end in NEM time and regional price in A$/MWh",ha="center",color=MUTED,size=9.4)
    finish(fig,"warning_sale")


def predict():
    y=csv("adaptive_results")
    order=["median21","median7","T30_with_group","T30_history","d2","d7"]
    names=["21-day median","7-day median","Price, history and group","Price and history","Two days earlier","One week earlier"]
    p=y[y.cut.eq("all")].set_index("model").loc[order]
    fig=canvas("The same unit’s recent offers set a demanding benchmark",
        "Mean absolute error in percentage points of rated export MW  ·  99,000 evening observations  ·  November 2026",
        h=4.9,top=.785,left=.24,bottom=.13)
    a=fig.add_subplot()
    y=np.arange(len(p))[::-1]
    v=100*p.mae.to_numpy()
    a.barh(y,v,color=[TEAL,"#89b6b9",BLUE,BLUE,"#a4afbd","#a4afbd"],height=.57)
    for j,t in enumerate(v):a.text(t+.28,y[j],f"{t:.2f}",ha="left",va="center",color=INK,size=9.5,weight="bold")
    guides(a)
    a.set_yticks(y,names);a.set_xlim(0,28)
    finish(fig,"forecast_comparison")

def supply():
    z=csv("supply_reference")
    unit=z[z.level.eq("regional total")]
    fig=canvas("Late additions are largest in New South Wales and Victoria",
        "Change in export MW at or below A$300/MWh from T−30 to applied  ·  59 units  ·  30 November to 20 December 2026",
        h=6.25,top=.745,bottom=.09,left=.082,right=.97)
    axes=fig.subplots(2,2,sharey=True,sharex=True)
    for a,(name,label) in zip(axes.ravel(),[("NSW1","New South Wales"),("VIC1","Victoria"),("QLD1","Queensland"),("SA1","South Australia")]):
        f=unit[unit.region.eq(name)].sort_values("period")
        u=f.period.to_numpy()
        a.fill_between(u,f.net_p10.to_numpy(),f.net_p90.to_numpy(),color="#cfebe8",lw=0,label="10th to 90th percentile")
        a.plot(u,f.net_p50,color=TEAL,lw=2.1,label="Median net addition")
        a.axhline(0,color="#718a96",lw=.7)
        a.set_title(label+"   ·   "+str(int(f.units.iloc[0]))+" units",size=10.6,loc="left",pad=6)
        a.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f"{v:,.0f}"))
        a.set_xticks([145,156,168,180,192,204],["16:05","17:00","18:00","19:00","20:00","21:00"])
        a.set_xlim(145,204);guides(a,"y")
        a.tick_params(labelsize=9,pad=4)
    fig.subplots_adjust(hspace=.35,wspace=.10)
    handles,labels=axes[0,0].get_legend_handles_labels()
    fig.legend(handles,labels,ncol=2,loc="upper left",bbox_to_anchor=(.072,.864),frameon=False)
    finish(fig,"late_supply")

def concentration():
    data=csv("s2_changes")
    q=data[data.interval_end.eq("18:00")].sort_values("day")
    total=q.group_net_mw.to_numpy()
    others=total-q.WTAHB1.to_numpy()-q.ORABESS1.to_numpy()
    x=np.arange(len(q))
    fig=canvas("Late additions varied less without Waratah and Orana",
        "Change in MW at or below A$300/MWh  ·  Interval ending 18:00, NEM time  ·  30 November to 20 December 2026",
        h=5.2,top=.726,bottom=.122,left=.09,right=.97)
    ax=fig.add_subplot()
    guides(ax,"y")
    ax.vlines(x,others,total,color="#95b8c2",lw=2.4,zorder=1)
    ax.scatter(x,others,marker="o",s=86,facecolor="white",edgecolor=BLUE,lw=1.9,zorder=2,
               label="Nine units excluding Waratah and Orana")
    ax.scatter(x,total,marker="D",s=39,facecolor=TEAL,edgecolor="white",lw=.65,zorder=3,
               label="All 11 late-release units")
    ax.set_ylim(0,2240)
    ax.set_yticks([0,500,1000,1500,2000])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f"{v:,.0f}"))
    ax.set_xlim(-.6,len(x)-.4)
    ax.set_xticks(x[::2],[pd.Timestamp(d).strftime("%d %b").lstrip("0") for d in q.day.iloc[::2]])
    ax.tick_params(labelsize=9.5)
    legend(ax,ncol=2)
    finish(fig,"supply_concentration")

def release_clock():
    df=csv("release_distribution")
    df=df[df["sample"].eq("latest")]
    fig=canvas("Late releases cluster one to two minutes before delivery",
        "Share of each group’s sustained increases inside a given window  ·  Routine evenings  ·  22 September to 20 December 2026",
        h=5.34,top=.69,bottom=.14,left=.074,right=.966)
    axes=fig.subplots(1,2)
    for ax,seconds,caption in zip(axes,[300,1800],["Final five minutes","Full half-hour"]):
        ax.set_title(caption,loc="left",size=11,pad=10)
        for idx in (0,3,1):
            g=df[df.strategy.eq(S[idx])].sort_values("sec_to")
            if g.releases.sum()!=g.total.iloc[0]:raise ValueError(S[idx])
            y=np.r_[0,g.releases.cumsum().to_numpy()/g.total.iloc[0]]
            x=np.r_[0,g.sec_to.to_numpy()]/60
            ax.step(x,y,where="post",c=COLORS[idx],lw=2.15,label=S[idx]+"   "+LAB[idx])
        ax.set_xlim(0,seconds/60);ax.set_ylim(0,1.02)
        ax.set_xticks(np.linspace(0,seconds/60,6 if seconds==300 else 7))
        ax.set_yticks(np.linspace(0,1,6))
        ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
        ax.tick_params(labelsize=9);guides(ax,"y")
        ax.set_xlabel("Minutes before interval start",size=9.5,labelpad=9)
    fig.subplots_adjust(wspace=.20)
    handles,labels=axes[0].get_legend_handles_labels()
    order=[0,2,1]
    fig.legend([handles[i] for i in order],[labels[i] for i in order],ncol=3,loc="upper left",
               bbox_to_anchor=(.061,.848),frameon=False)
    finish(fig,"release_clock")

def power_path():
    f=csv("telemetry_october")
    f["scan"]=pd.to_datetime(f.scan);f["end"]=pd.to_datetime(f.end)
    start=pd.Timestamp("2026-10-12 14:05")
    f["minute"]=(f.scan-start).dt.total_seconds()/60
    fig=canvas("The target and the power trace tell different parts of the story",
        "12 October 2026 in New South Wales  ·  Positive MW means export  ·  Shading marks the two intervals at A$23,107/MWh",
        h=6.65,top=.745,bottom=.112,left=.083,right=.969)
    axes=fig.subplots(2,1,sharex=True)
    for ax,uid,site in zip(axes,["WTAHB1","ORABESS1"],["Waratah","Orana"]):
        q=f.loc[f.duid.eq(uid)].sort_values("scan")
        if len(q)!=450 or not q.observed.all():raise ValueError(("incomplete case trace",uid))
        ax.set_title(site+"   ·   "+uid+"   ·   MW",pad=6,loc="left",size=10.8)
        for x in (10,20):
            ax.axvspan(x,x+5,facecolor="#fcf0d9",zorder=-1)
        ax.plot(q.minute,q.power,color=TEAL,lw=1.75,label="Measured power every four seconds")
        for j,(d,g) in enumerate(q.groupby("end")):
            t=(d-start).total_seconds()/60
            a=g.iloc[0]
            ax.plot([t-5,t],[a.initial,a.target],color=BLUE,lw=1.75,ls=(0,(4,3)),
                    label="Initial MW to target" if j==0 else None)
            ax.scatter(t,a.target,s=36,c=ROSE,edgecolors="white",lw=.8,zorder=5,clip_on=False,
                       label="Dispatch target at interval end" if j==0 else None)
        ax.axhline(0,c="#95aab8",lw=.8)
        ax.set_xlim(0,30);ax.set_ylim(*((-42,170) if uid=="WTAHB1" else (-10,94)))
        ax.set_xticks(np.arange(0,31,5),[f"14:{k:02d}" for k in range(5,36,5)])
        guides(ax,"y")
        ax.tick_params(labelsize=9.25,pad=6)
    axes[-1].set_xlabel("NEM time",size=10,labelpad=6)
    fig.subplots_adjust(hspace=.35)
    h,l=axes[0].get_legend_handles_labels()
    fig.legend(h,l,ncol=3,loc="upper left",bbox_to_anchor=(.072,.875),frameon=False)
    finish(fig,"measured_power")

def draw(partial=False):
    measure(13_000_000,"report figures")
    for task in [routine,day_shapes,high_price,afternoon,strategy_change,families,predict]:
        task()
    if not partial:
        policy_chart()
        supply()
        concentration()
        release_clock()
        power_path()
        earlier_sales()
    print("Exhibits",len(list(FIGS.glob('*.png'))),measure(stage="charts done")["bytes"])
if __name__=="__main__":
    import sys
    draw("partial" in sys.argv)

