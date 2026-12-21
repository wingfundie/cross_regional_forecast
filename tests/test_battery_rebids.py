"""Reproducible, synthetic tests. No live HTTP, archives or promoted models."""
from __future__ import annotations
import numpy as np
import pandas as pd
import pytest
from nemic.experiments.battery_rebids.offers import curve,revised,validate_ranges,limit_bands,skeleton,grammar
from nemic.experiments.battery_rebids.features import storage_screen,clean_shift,screen,event_sums
from nemic.experiments.battery_rebids.energy import power_integral,solve
from nemic.experiments.battery_rebids.inventory import inventory_solve
from nemic.experiments.battery_rebids.bounds import time_share,reference
from nemic.experiments.battery_rebids.joint import available,services,route
from nemic.experiments.battery_rebids.geometry import simplex,fit_aa,membership,weights,tilt_values
from nemic.experiments.battery_rebids.cadence import circular_dist,concentration,coincidence
from nemic.experiments.battery_rebids.changes import segments
from nemic.experiments.battery_rebids.context import directions
from nemic.experiments.battery_rebids.opportunity import episodes
from nemic.experiments.battery_rebids.strategy import classify
from nemic.experiments.battery_rebids.profiles import dates_before,FIRST,LAST
from nemic.experiments.battery_rebids.replay import label_days,bootstrap_dates,compare_groups
from nemic.experiments.battery_rebids.transfer import lookups
from nemic.experiments.battery_rebids.isdispatch import day_range
from nemic.experiments.battery_rebids.common import START,END
from nemic.experiments.battery_rebids.deferral import defer,feasible_carry,A,B,FORCE,RTE

def test_price_order_and_complete_coverage():
    vol=np.array([[3.,4.,5.,6.]])
    cap=np.array([9.])
    np.testing.assert_allclose(limit_bands(vol,cap),[[3,4,2,0]])
    np.testing.assert_allclose(limit_bands(vol,cap,True),[[0,0,3,6]])
    np.testing.assert_equal(validate_ranges(np.array([1,81,1]),np.array([80,288,288]),2),[0,2])
    for lo,hi in [([1,5],[6,288]),([1,9],[6,288]),([1,7],[6,287]),([2],[288])]:
        with pytest.raises(ValueError):validate_ranges(np.asarray(lo),np.asarray(hi),1)
    with pytest.raises(ValueError):limit_bands(-vol,cap)

def test_nonoverlap_negative_and_dual_loss():
    p=np.array([[-1000.,0.,80.,100.,150.,300.,450.,1000.,2000.,23000.]])
    m=np.zeros((1,17));m[0,:10]=1;m[0,10]=10
    v=curve(m,p,False,.9)
    assert v["q100"]==4 and v["q300"]==6 and v["r300"]==5
    assert v["q1000"]==8 and v["ceiling"]==1
    assert v["entropy"]==pytest.approx(np.log(6))
    load=curve(m,p,True,.98)
    assert load["q0"]==9 and load["q100"]==7

def test_compare_versions_only_on_future_delivery():
    x=np.zeros((4,17));x[:,10]=10.
    x[0,9]=10;x[1,9]=10;x[2,0]=10;x[3,9]=10
    p=np.tile(np.arange(10)*200,(2,1))
    args=[x,np.array([0,0,1,1]),np.array([7,287,5+288,287+288])]
    v=revised(*args,np.array([-86400,0]),p,False)
    assert v["material"][1] and v["latecut"][1]
    old=revised(*args,np.array([-86400,1800]),p,False)
    assert not old["bands"].any() and not old["material"].any()
    x[2,10]=9
    cap=revised(*args,np.array([-1,0]),p,False)
    assert cap["cap"][1] and not cap["material"].any()

def test_revisions_count_a_paired_message_once():
    rows=[]
    for k,sec in enumerate([-2,0,1,2,3,4,86400]):
        r=dict(duid="U",entry="REBID",sec=sec,used=0,skeleton="SOC")
        for leg in "gl":
            for attr in ["cap","ladder","bands","other","shift","material","late","latecut"]:r[f"{leg}_{attr}"]=False
        r["g_cap"]=k in [1,2];r["l_cap"]=k==1;r["g_bands"]=k in [2,3];r["g_other"]=k==4
        rows.append(r)
    val=event_sums(pd.DataFrame(rows)).loc["U"]
    assert val.submissions==5 and val.pre_day==1
    assert val.avail_only==val.vol_only==val.vol_mixed==val.other_only==val.no_future_change==1
    assert skeleton("SA1 10:06 price $22") ==skeleton("NSW1 21:53 price $98")
    assert grammar("12223334-1234-abcd-1234-124412391212")=="uuid"

def test_matched_cap_and_price_required():
    old=np.array([1.,1.,1.,1.,np.nan]);new=np.ones(5)*6
    valid,f=clean_shift(old,new,np.array([10.,9.,10.,0.,10.]),np.array([10.,10.,10.,0.,10.]),np.array([1,1,0,1,1]))
    assert valid.tolist()==[True,False,False,False,False]
    assert f[0]==.5 and np.isnan(f[1:]).all()

def test_split_power_preserves_signed_area():
    a=np.array([-12.,0.,12.,6.,-6.,0.]);b=np.array([12.,-12.,12.,-6.,-6.,0.])
    g,l=power_integral(a,b)
    np.testing.assert_allclose(g-l,(a+b)/24,atol=1e-12)
    assert g[0]==.25 and l[0]==.25 and g[2]==1

def test_soc_no_arbitrary_gap_fill():
    a=np.ones((2,30))*55.
    a[1,0]=np.nan;a[1,1]=-1;a[1,2]=106
    movement=np.zeros_like(a);movement[0,0:6]=10
    clean,bad,flat=storage_screen(a,movement,movement,100.,100.)
    assert flat[0].all() and not flat[1].any() and bad.sum()==3
    assert np.isnan(clean[0]).all() and clean[1,3]==.55

def test_warmup_is_prior_only():
    f=pd.DataFrame(dict(duid=["U"]*6,day=pd.date_range("2026-07-01",periods=6).strftime("%Y-%m-%d"),
                        gate_cycles=[1.,1.,1.,1.,0.,0.],obs=288,any_offer=[12,12,12,12,12,0],intervention_n=0,valid_soc=280))
    warm=pd.DataFrame(dict(duid=["U"],day=["2026-06-30"],cycles=[0.]))
    v=screen(f,warm)
    assert v.screened.tolist()==[False]*4+[True,True]
    assert v.valid_day.tolist()==[False]*4+[True,False]

def test_signed_constraint_sides():
    down,up=directions(pd.Series(["<=","<=",">=",">=","=","=","="]),pd.Series([1.,-1.,1.,-1.,-1.,0.,1.]))
    assert down.tolist()==[True,False,False,True,True,False,True]
    assert up.tolist()==[False,True,True,False,True,False,True]

def test_episode_gap_and_disjoint_regions():
    t=pd.Timestamp("2026-10-09 04:05:00")
    f=pd.DataFrame({"end":[t+pd.Timedelta(minutes=i) for i in [0,60,61,125,0]],"region":["A"]*4+["B"],"RRP":[301.,1100.,300.,410.,500.]})
    a=episodes(f)
    assert len(a)==4 and a.onset.sum()==3
    assert len(episodes(f,1000))==1
    assert a.episode.nunique()==3

def test_dispatch_calendar():
    from datetime import timedelta
    assert day_range(START)[0]==pd.Timestamp("2026-07-01 04:05")
    assert day_range(END+timedelta(days=1))[-1]==pd.Timestamp("2026-12-21 04:00")
    assert len(day_range(START))+len(day_range(END+timedelta(days=1)))==288
    assert dates_before(FIRST)==("2026-07-03","2026-09-30")
    assert dates_before(LAST)==("2026-09-22","2026-12-20")

@pytest.fixture(scope="module")
def reference_worker():
    # HiGHS keeps one thread pool per process. Mirror the study's separate
    # CLI stages without changing a scheduler already in use by another test.
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    with ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn")) as worker:
        yield worker

@pytest.mark.parametrize("cycle",[.4,1.5])
def test_energy_programme_and_relaxation(cycle,reference_worker):
    rng=np.random.default_rng(82)
    p=rng.choice([-200.,-40.,0.,23.,120.,300.],48)
    args=p,40.,32.,56.,.949,.958
    a,b,s=inventory_solve(*args,cycles=cycle)
    g,l,sp=reference_worker.submit(solve,*args,cycles=cycle).result()
    def cash(out,inp):return p@(.949*out-.958*inp)
    assert cash(a,b)==pytest.approx(cash(g,l),abs=.0001)
    assert sp[-1]==pytest.approx(28) and np.minimum(g,l).max()<1.e-6
    assert s[-1]==pytest.approx(28) and np.minimum(a,b).max()<1.e-6
    h,k,state=time_share(*args,cycles=cycle)
    relaxed_value=reference_worker.submit(reference,*args,cycles=cycle).result()
    assert cash(h,k)==pytest.approx(relaxed_value,abs=.0001)
    assert cash(h,k)>=cash(a,b)-.0001 and (h/20+k/16<=1.000001).all()
    assert state[-1]==pytest.approx(28)
    with pytest.raises(ValueError):inventory_solve(p[:7],*args[1:])

def test_joint_services_use_shared_regulation_and_individual_contingencies():
    trap=np.array([10.,-10.,0.,0.,10.,10.])
    assert available(trap,-3.,5.)==pytest.approx(5)
    assert available(trap,11.,11.)==0
    shape=np.zeros((12,6))
    shape[[0,2,3]]=trap
    price=np.ones(11);price[1]=1.5
    # Two different contingency products can each use 10. Giving 1 to
    # regulation costs 1 in each contingency block under these slopes.
    a,b=services(shape,0.,10.,10.,price,price)
    assert a==pytest.approx(20/12) and a==b
    price[1]=4
    assert services(shape,0.,10.,10.,price,price)[0]==pytest.approx(40/12)

def test_joint_finite_inventory():
    x=np.full((48,5,5),-1.e60)
    for j in range(5):x[:,j,j]=0.
    x[0,2,4]=5.;x[1,4,2]=7.
    val,trace=route(x,4,2)
    assert val==12 and trace.tolist()[:3]==[2,4,2] and trace[-1]==2
    assert route(x,4,1)[0]==0.

def test_simplex_and_soft_assignments():
    x=np.array([[-1.,2.,4.],[0,0,0],[.1,.2,.3]])
    y=simplex(x)
    assert np.allclose(y.sum(1),1) and np.all(y>=0)
    z=np.array([[0.,0.],[1.,0.],[0.,1.],[.6,.2],[.1,.2],[.3,.4]])
    value,a,b,c=fit_aa(z,3,restarts=2,steps=40)
    assert value<.01 and np.allclose(a.sum(1),1) and np.allclose(b.sum(1),1)
    assert np.allclose(c,b@z) and np.allclose(membership(z,c).sum(1),1)
    assert weights(np.array([0.,10.,35.]),[0,30]).sum()==pytest.approx(1)

def test_circular_time_and_no_double_pairing():
    h=np.zeros((3,300));h[0,299]=1;h[1,0]=1;h[2,150]=1
    dist=circular_dist(h)
    assert dist[0,1]==1 and dist[1,2]==150
    assert np.allclose(concentration(h)[1],1)
    ptr=np.array([[0,1],[1,3]])
    n,m,days=coincidence(np.array([10,9,11]),ptr,np.ones((2,1),bool),np.array([0]))
    assert n[0,0,1]==2 and m[0,0,1]==3 and days[0,0,1]==1

def test_regime_dates_and_minimum_duration():
    assert segments(np.array([[0.]]*6+[[3.]]*5),4)==[6]
    assert segments(np.zeros((12,3)),3)==[]
    assert segments(np.array([[0.]]*3+[[5.]]*2),1)==[]

def test_classification_priority_and_independence_from_later_rewards():
    f=pd.DataFrame(dict(classifiable=[0,1,1,1,1,1],fcas_intensity=[.8,.4,0.,0.,0.,0.],
        t30_release=[.8,.7,.3,.05,.02,.02],t30_cheap=[.8,.9,.8,.9,.35,.5],peak_cheap=[.9,.4,.9,.8,.3,.6]))
    f.classifiable=f.classifiable.astype(bool)
    assert classify(f).tolist()==["S0","S4","S2","S1","S3","S5"]
    assert classify(f).equals(classify(f.assign(severe_cash=5000000)))
    a=f.assign(prior_cheap=f.t30_cheap,cycles=f.peak_cheap,high_cheap=f.peak_cheap,peak_full=.5)
    assert np.isnan(tilt_values(a,a.assign(prior_cheap=np.nan))).all()

def test_weekly_labels_never_use_today():
    y=pd.DataFrame(dict(as_at=[FIRST,"2026-10-07"],duid=["U","U"],strategy=["S1","S3"],
                        retention_rank=[.1,.9],soc_usable=[True,True]))
    q=pd.DataFrame({"duid":["U","U","U","V"],"day":["2026-10-01","2026-10-07","2026-10-08","2026-10-08"]})
    z=label_days(q,y)
    assert z.frozen.tolist()==["S1","S1","S1","S0"]
    assert z["rolling"].tolist()==["S1","S1","S3","S0"]

def test_matched_days_are_not_unit_bar_bootstraps():
    f=pd.DataFrame({"day":["d1","d1","d1","d1","d2","d2"],"duid":["U","V","U","V","U","V"],"strategy":["S1","S2"]*3,
                    "region":"A","period":[1,1,2,2,1,1],"value":[1.,2.,1.,2.,1.,0.]})
    s,r=compare_groups(f,["region","day","period"],["value"],"demo")
    assert s.delta.iloc[0]==pytest.approx(0.) and len(r)==2
    assert np.isnan(s.lo.iloc[0])

def test_peer_lookup_excludes_own_history():
    x=pd.DataFrame({"duid":["A","B","A","B"],"region":["NSW"]*4,"period":[1,1,2,2],"y":[1.,0.,0.,1.]})
    y=lookups(x,x,["region","period"],omit_self=True)
    np.testing.assert_allclose(y,[0.,1.,1.,0.])

def test_deferral_reacts_only_to_this_or_earlier_signals():
    g=np.zeros(288)
    l=np.zeros(288)
    l[80]=1/RTE
    g[A]=1.
    px=np.full(288,100.)
    s=5+np.cumsum(l*np.sqrt(RTE)-g/np.sqrt(RTE))
    alert=np.zeros(288)
    delay=defer(g,l,s,px,24,10,alert)
    assert delay[FORCE]==1 and delay[A]==0
    alert[A+5]=500
    earlier=defer(g,l,s,px,24,10,alert)
    np.testing.assert_allclose(earlier[:A+5],delay[:A+5])
    assert earlier[A+5]==1 and earlier.sum()==g.sum()
    np.testing.assert_allclose(defer(g,l,s,px,24,10,alert,reserve=0),g)
    alert[A]=301
    np.testing.assert_allclose(defer(g,l,s,px,24,10,alert),g)

def test_deferral_protects_recharge_and_fixed_terminal_inventory():
    g=np.zeros(288)
    l=np.zeros(288)
    px=np.full(288,-5.)
    px[[A,B-1]]=50.
    g[A]=1.
    eta=np.sqrt(RTE)
    l[A+1]=(5+1/eta)/eta
    g[B-1]=5*eta
    s=5+np.cumsum(l*eta-g/eta)
    room,spare=feasible_carry(g,l,s,px,96,10)
    assert room[A]==pytest.approx(0,abs=1.e-9) and spare[A+1]==0
    np.testing.assert_allclose(defer(g,l,s,px,96,10,np.zeros(288)),g,atol=1.e-9)

def test_deferral_timing_boundaries():
    rng=np.random.default_rng(806)
    px=rng.normal(80,75,48)
    g,l,_=inventory_solve(px,55,55,80,1.,1.)
    g,l=[np.repeat(k/6,6) for k in [g,l]]
    s=40+np.cumsum(l*np.sqrt(RTE)-g/np.sqrt(RTE))
    for t in [0.,.1,.2,.3]:
        signals=rng.uniform(-20,500,288)
        m=defer(g,l,s,np.repeat(px,6),55,80,signals,reserve=t)
        np.testing.assert_allclose(m[:A],g[:A])
        np.testing.assert_allclose(m[B:],g[B:])
        assert m.sum()==pytest.approx(g.sum())
        assert np.cumsum(g-m).max()<=80*np.sqrt(RTE)*t+1.e-6

def test_lagged_prices_and_releases_use_only_d_minus_two_or_older():
    from nemic.experiments.battery_rebids.forward import features, RULES
    from nemic.experiments.battery_rebids.adaptive import lagged, LAGS
    days=pd.date_range("2026-09-01","2026-10-05").strftime("%Y-%m-%d")
    q=pd.DataFrame([dict(day=d,duid=u,period=p,region="A",strategy="S1",y=i/100+j/10)
        for i,d in enumerate(days) for j,u in enumerate(["X","Y","Z"]) for p in [145,146]])
    t="2026-10-04"
    q2=q.copy()
    q2.loc[q2.day.ge("2026-10-03"),"y"]=900
    for gen,cols in [(lagged,LAGS),(lambda x:features(x,"y"),RULES)]:
        a,b=gen(q),gen(q2)
        np.testing.assert_allclose(a.loc[a.day.eq(t),cols],b.loc[b.day.eq(t),cols])
        assert np.isfinite(a.loc[a.day.eq(t),cols]).all().all()
        assert not np.allclose(a.loc[a.day.gt(t),cols],b.loc[b.day.gt(t),cols])
        first=a[(a.day==t)&(a.duid=="X")&(a.period==145)].iloc[0]
        assert first.median21==pytest.approx(.21)
        if "strategy_peer" in cols:
            assert first.strategy_peer==pytest.approx(.36)
            assert first.region_peer==pytest.approx(.36)
            assert first.strategy_blend==pytest.approx((.21*21+.36*3)/24)
        with pytest.raises(ValueError):gen(q[q.day.ne("2026-09-21")])

def test_prior_generation_and_complete_p5_panel():
    import io,zipfile
    from nemic.experiments.battery_rebids.p5_complete import parse_run,COLS,REGIONS
    stamp="2026/12/09 03:10:00"
    def issue(count=11,changed="03:10:03"):
        title="C,AEMO,P5MIN,X,X,2026/12/09,03:11:13"
        rows=[title,"I,P5MIN,REGIONSOLUTION,1,"+",".join(COLS)]
        for j in range(1,count+1):
            end=(pd.Timestamp(stamp)+pd.Timedelta(minutes=j*5)).strftime("%Y/%m/%d %H:%M:%S")
            for r in sorted(REGIONS):
                rows.append(f"D,P5MIN,REGIONSOLUTION,1,{stamp},{end},{r},100,2026/12/09 {changed},0,1500,200,400")
        rows.append("I,P5MIN,CONSTRAINT,1,ID")
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:z.writestr("test.csv","\n".join(rows))
        return buf.getvalue()
    q=parse_run("202612090310",issue())
    assert len(q)==55 and all(x[-2]=="2026/12/09 03:11:13" for x in q)
    with pytest.raises(ValueError,match="incomplete"):parse_run("202612090310",issue(count=10))
    with pytest.raises(ValueError,match="late price"):parse_run("202612090310",issue(changed="03:12:01"))

def test_full_window_deferral_checks_strict_cutoff_and_terminal():
    from nemic.experiments.battery_rebids.extensions import WINDOWS
    px=np.ones(288)*120
    g=np.zeros(288);l=np.zeros(288)
    g[0]=1;l[100]=1/RTE
    s=5+np.cumsum(l*np.sqrt(RTE)-g/np.sqrt(RTE))
    warning=np.zeros(288);warning[1]=300
    a=defer(g,l,s,px,24,10,warning,window=WINDOWS["day"])
    assert a[276]==1 and a[:276].sum()==0
    warning[1]+=1
    b=defer(g,l,s,px,24,10,warning,window=WINDOWS["day"])
    assert b[1]==1 and b.sum()==1 and a.sum()==1
    with pytest.raises(ValueError):feasible_carry(g,l,s,px,24,10,window=(0,278,276,288))

def test_date_bootstrap_refuses_too_few_dates():
    f=pd.DataFrame(dict(day=["a","a","b","c","d","e","f","g"],delta=[5.,5.,1.,1.,1.,1.,1.,1.]))
    out=bootstrap_dates(f,np.random.default_rng(311))
    assert out["dates"]==7 and np.isnan(out["lo"]) and out["leave_min"]==1.
    b=bootstrap_dates(pd.concat([f,pd.DataFrame(dict(day=["h"],delta=[1.]))]),np.random.default_rng(311))
    assert b["dates"]==8 and 1.<=b["lo"]<=b["hi"]<=5.


def test_sustained_release_is_not_the_last_update_or_first_attempt():
    from nemic.experiments.battery_rebids.crossing import trace
    prices=np.tile(np.arange(10)*500.,(5,1))
    x=np.zeros((5,11))
    x[:,10]=50
    x[:,0]=[5,15,8,20,20]
    x[:,1]=50-x[:,0]
    sec=np.array([0,400,901,1511,1713])
    ends=288*np.arange(1,6)-1
    def at(end=4):
        return trace(sec,prices,x,ends,np.array([6]),np.array([0]),np.array([end])).iloc[0]
    a=at()
    assert a.release and a.reopened and a.through and a.ever and not a.withdrawn
    assert a.first_lead==1400 and a.lead==289 and a.applied_lead==87
    early=at(2)
    assert early.withdrawn and np.isnan(early.lead) and not early.release
    x[2,10]=49
    assert not at().through and at().release
    sec[4]=1900
    with pytest.raises(ValueError,match="future bid"):at()

def test_crossing_uses_same_delivery_inside_sparse_ranges():
    from nemic.experiments.battery_rebids.crossing import trace
    times=np.array([0,1700])
    price=np.tile(np.arange(10)*500.,(2,1))
    ends=np.array([5,287,294,575])
    x=np.zeros((4,11));x[:,10]=100;x[:,0]=[9,1,90,5]
    a=trace(times,price,x,ends,np.array([6,7]),np.zeros(2,dtype=int),np.ones(2,dtype=int))
    assert a.release.tolist()==[True,False] and a.lead.iloc[0]==100
    np.testing.assert_allclose(a.delta,[89,4])



def _power_scans():
    return pd.DataFrame({"duid":"A","participant":"PART_A","version":1,
        "end":pd.Timestamp("2026-10-12 14:20:00"),
        "scan":pd.date_range("2026-10-12 14:15:04",freq="4s",periods=75),
        "power":np.r_[np.full(45,20.),np.full(30,-30.)],"quality":1,"scheduled":0.})


def test_measured_power_keeps_gross_import_and_export():
    from nemic.experiments.battery_rebids.measured import aggregate
    r=aggregate(_power_scans()).iloc[0]
    assert r.full and r.scans==r.good==r.grid==75
    assert r.mean_power==0 and r.last_power==-30 and r.gross_export==r.gross_import==1
    assert r.power_max==20 and r.power_min==-30


def test_telemetry_never_fills_from_an_earlier_version():
    from nemic.experiments.battery_rebids.measured import aggregate
    scans=_power_scans()
    latest=scans.iloc[1:].assign(version=2,power=13)
    r=aggregate(pd.concat([scans,latest])).iloc[0]
    assert not r.full and r.version==2 and r.scans==74
    with pytest.raises(ValueError,match="duplicate telemetry"):
        aggregate(pd.concat([scans,scans.iloc[:1]]))


def test_measured_power_quality_flags_and_identity_gate():
    from nemic.experiments.battery_rebids.measured import aggregate,combine
    scans=_power_scans()
    panel=pd.DataFrame([dict(duid="A",end=scans.end.iloc[0],participant="PART_A",rated_mwh=5.,gen_lf=.95,load_lf=1.,mw=60.,
         load_mw=60.,hours=2.,tilt=.71,gen=1.2,load=1.,cash=130.,utilisation=.24,RRP=1000.)])
    q=combine(panel,aggregate(scans)).iloc[0]
    assert q.observed and np.isclose(q.observed_cash,-50.) and np.isclose(q.error,-.04)
    assert q.observed_gen==q.stress_low==q.stress_high==.2
    for field,bad_value,status in [("scan",scans.end.iloc[0]-pd.Timedelta("1s"),"incomplete clock"),
        ("quality",-1,"quality exclusion"),("quality",2,"quality exclusion"),("quality",0,"quality exclusion"),
        ("power",np.nan,"quality exclusion"),("participant","PART_B","participant mismatch"),
        ("participant",None,"participant mismatch")]:
        modified=scans.copy()
        modified.at[2,field]=bad_value
        z=combine(panel,aggregate(modified)).iloc[0]
        assert z.status==status and not z.observed and pd.isna(z.gross_export) and pd.isna(z.mean_power)
        assert z.stress_low==0 and z.stress_high==1
    absent=combine(panel,aggregate(scans.assign(duid="B"))).iloc[0]
    assert not absent.observed and absent.status=="no direct match" and absent.good==0


def test_telemetry_native_file_split_timestamp_and_footer():
    from nemic.experiments.battery_rebids.telemetry import extract,HEADER,split_key
    import io,zipfile
    assert split_key("2026-10-12",144)=="20261012_1"
    assert split_key("2026-10-12",145)=="20261012_2"
    with pytest.raises(ValueError):split_key("2026-10-12",0)
    end="2026/10/12 14:20:00"
    line=f'D,FPP,UNIT_MW,1,"{end}","2026/10/12 14:15:04",A,1,-4.08,1,0,-4.08,PART,"2026/10/13 05:06:07"'
    def file(footer):
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("PUBLIC_FPP_MW.CSV","\r\n".join(["C,SAMPLE",",".join(HEADER),line,
                         line.replace(",A,",",AA,"),f"C,END OF REPORT,{footer}","\n".strip()]))
        raw.seek(0)
        return raw
    sel={end.encode():{b"A"}}
    a,data=extract(file(5),sel)
    assert data["input_rows"]==2 and data["retained_scans"]==1
    assert a.duid.iloc[0]=="A" and a.power.iloc[0]==-4.08
    assert a.scan.iloc[0]==pd.Timestamp("2026-10-12 14:15:04")
    with pytest.raises(ValueError,match="trailer"):extract(file(6),sel)


def test_clean_release_weights_by_unchanged_maximum():
    from nemic.experiments.battery_rebids.release import metrics
    d=pd.DataFrame({"day":"2026-11-30","duid":"A","through":[True,False,True],"release":[True,True,False],
                    "first_lead":[15.,8.,np.nan],"lead":[12.,8.,np.nan],"applied_lead":[10.,8.,15.],
                    "withdrawn":False,"reopened":False,"ever":[True,True,False],"prior":[30.,0.,50.],
                    "final":[60.,90.,45.],"cap":[100.,100.,50.],"delta":[30.,90.,-5.]})
    q=metrics(d)
    assert q["prior_share"]==80/150 and q["final_share"]==105/150
    assert q["share_change"]==25/150 and q["clean_rate"]==.5 and q["lead_p50"]==12
    assert q["raised"]==30 and q["removed"]==5



def test_fpp_gap_scan_counts_every_record_across_chunks(monkeypatch):
    import io,zipfile
    from nemic.experiments.battery_rebids import scan_sources as outage
    monkeypatch.setattr(outage.native,"BLOCK",16)
    def log(records):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("test.csv",b"\r\n".join([b"C,AEMO",b"I,head"]+records+[b"C,END OF REPORT,6"]))
        buf.seek(0)
        return buf
    a=b"2026/11/25 13:00:00"
    b=b"2026/11/25 19:55:00"
    raw=log([outage.native.PREFIX+t+b'",X' for t in [a,a,b]])
    assert outage.labels(raw)==({a,b},3) and raw.tell()==0
    with pytest.raises(ValueError,match="empty"):outage.labels(log([]))
    with pytest.raises(ValueError,match="unexpected"):outage.labels(log([b"D,FPP,UNKNOWN,2"]))


def test_fixed_and_weekly_profiles_require_the_last_prior_cut():
    from nemic.experiments.battery_rebids.trailing import check_vintages
    profiles=pd.DataFrame(dict(duid=["A","A"],as_at=["2026-09-30","2026-10-07"],
                                from_day=["2026-07-03","2026-07-10"],strategy=["S1","S2"]))
    f=pd.DataFrame(dict(duid=["A","A","B"],day=["2026-10-07","2026-10-08","2026-10-08"],
                        vintage=["2026-09-30","2026-10-07","2026-10-07"],
                        frozen=["S1","S1","S0"],rolling=["S1","S2","S0"]))
    check_vintages(f,profiles)
    with pytest.raises(ValueError,match="profile cut"):
        check_vintages(f.assign(vintage="2026-10-07"),profiles)
    with pytest.raises(ValueError,match="stale assignment"):
        check_vintages(f.assign(rolling=f.frozen),profiles)


def test_relabelling_comparison_has_identical_delivery_support():
    from nemic.experiments.battery_rebids.trailing import paired
    d=pd.DataFrame({"region":"SA1","day":"2026-10-12","period":[1]*4+[2]*2,
        "duid":list("ABCDAB"),"frozen":["S1","S3","S3","S0","S1","S3"],
        "rolling":["S1","S1","S3","S3","S1","S1"],"value":[1.,.6,.1,15.,0.,0.],
        "duration":["s","s","m","m","s","s"]})
    f=paired(d,"value","S3")
    assert len(f)==1 and f.period.item()==1
    assert np.isclose(f.frozen.item(),-.65) and np.isclose(f["rolling"].item(),-.7)
    assert f.frozen_group.item()==2 and f.rolling_group.item()==1
    assert paired(d,"value","S3",exact=True).empty
    assert paired(d.assign(value=[1.,.6,np.nan,15.,0.,0.]),"value","S3").empty
    with pytest.raises(ValueError,match="duplicate"):
        paired(pd.concat([d,d.iloc[[0]]]),"value","S3")



def test_weekly_retainers_do_not_borrow_a_missing_rank():
    from nemic.experiments.battery_rebids.trailing import rank_bands
    p=pd.DataFrame(dict(duid=["A","A","B","B","C","C"],as_at=["2026-09-30","2026-10-07"]*3,
        retention_rank=[1/3,2/3,.5,np.nan,np.nan,.83]))
    x=pd.DataFrame(dict(duid=["A","B","C","D"],vintage="2026-10-07"))
    out=rank_bands(x,p)
    assert out.frozen.tolist()==["lower","middle","S0","S0"]
    assert out["rolling"].tolist()==["upper","S0","upper","S0"]


def _sale_example():
    g=np.zeros(288)
    l=np.zeros(288)
    g[40]=1.
    g[60]=2.
    l[100]=3./RTE
    prices=np.ones(288)*100.
    prices[60]=50.
    return g,l,prices,np.zeros(288)


def test_warning_sale_uses_cheapest_future_period_and_reconciles_soc():
    from nemic.experiments.battery_rebids.respond import advance
    g,l,p,w=_sale_example()
    w[20]=300.
    np.testing.assert_array_equal(g,advance(g,l,p,w,24,12))
    w[20]=300.01
    y=advance(g,l,p,w,24,12)
    assert y[20]==2 and y[40]==1 and y[60]==0 and y.sum()==g.sum()
    assert np.max(np.abs(np.cumsum(y-g)))/np.sqrt(RTE)<=.2*12+1e-6
    p[60]=500.
    y=advance(g,l,p,w,24,12)
    assert y[20]==1 and y[40]==0 and y[60]==2
    p[40]=300.01
    np.testing.assert_allclose(advance(g,l,p,w,24,12),g)


def test_warning_sale_preserves_current_decisions_and_protects_charging():
    from nemic.experiments.battery_rebids.respond import advance
    g,l,p,w=_sale_example()
    w[20]=900.
    y=advance(g,l,p,w,24,12,limit=.05)
    assert np.isclose(y[20],.05*12*np.sqrt(RTE))
    w[21:]=2000.
    later=advance(g,l,p,w,24,12,limit=.05)
    np.testing.assert_array_equal(y[:21],later[:21])
    assert later[100]==0 and np.isclose(later.sum(),g.sum())
    w[21]=np.nan
    with pytest.raises(ValueError,match="incomplete"):advance(g,l,p,w,24,12)


def test_warning_sale_cannot_use_energy_before_it_is_charged():
    from nemic.experiments.battery_rebids.respond import advance
    g,l,p,w=_sale_example()
    g[:]=0; l[:]=0
    e=np.sqrt(RTE)
    g[3]=e
    l[50]=2/e
    g[70]=e
    w[10]=w[50]=400.
    np.testing.assert_allclose(advance(g,l,p,w,48,2),g)
    w[51]=500.
    y=advance(g,l,p,w,48,2)
    assert np.isclose(y[51],.4*e) and abs(y[10])<1e-6 and y[50]==0
    np.testing.assert_allclose(advance(g,l,p,w,48,2,first=144,last=204),g)
    p[51]=-1.
    np.testing.assert_allclose(advance(g,l,p,w,48,2),g)



def test_earlier_sale_screen_drops_an_entire_day_without_inventing_cash():
    from nemic.experiments.battery_rebids.limits import daily_edits,screen
    edits=pd.DataFrame(dict(duid="A",day="2026-11-10",period=[40,50],delta_mwh=[1.,-1.],
        planned_mwh=[0.,1.],edited_mwh=[1.,0.],gain=[25.,-5.],g_cap=[12.,12.],avail=[12.,12.],
        eligible=[True,False],withdrawal_ok=[False,True],network_complete=True,
        no_mapped_limit=[True,False],grid_down=[False,True]))
    panel=pd.DataFrame(dict(duid="A",day=["2026-11-10","2026-11-11"],gain=[20.,0.],increases=[1,0],changed=[True,False]))
    checked=screen(edits)
    assert checked.direction_ok.all() and checked.changed_ok.all()
    edits.loc[1,"avail"]=11
    checked=screen(edits)
    m=daily_edits(checked,panel)
    assert m.changed_ok.tolist()==[False,True] and m.increase_ok.all()
    assert m.gain.where(m.changed_ok,0).mean()==0
    edits.loc[0,"eligible"]=False
    assert not daily_edits(screen(edits),panel).increase_ok.iloc[0]
    with pytest.raises(ValueError,match="balance"):daily_edits(screen(edits.iloc[:1]),panel)


def test_unresolved_equation_is_distinct_from_no_known_pressure():
    from nemic.experiments.battery_rebids.limits import screen
    e=pd.DataFrame([dict(duid="B",day="2026-12-10",period=2,delta_mwh=1.,planned_mwh=0.,
        edited_mwh=1.,g_cap=20.,avail=20.,eligible=False,withdrawal_ok=False,
        network_complete=False,no_mapped_limit=True,grid_down=False)])
    a=screen(e).iloc[0]
    assert a.known_clear and a.unmapped and a.cap_ok and not a.changed_ok and not a.export_flag
    with pytest.raises(ValueError,match="unexpected"):screen(pd.concat([e,e]))

