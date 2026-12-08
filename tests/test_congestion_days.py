import numpy as np
import pandas as pd
import pytest

from nemic.congestion.common import FEATURES, LINKS, REGIONS, grid
from nemic.congestion.data import summarize
from nemic.congestion.day import DayLibrary, representative_groups
from nemic.congestion.assessment import pool_without_shared_episodes, select_targets


@pytest.fixture(scope="module")
def lab():
    t=pd.date_range("2025-01-01 00:30", periods=60*48, freq="30min")
    day=np.repeat(np.arange(60),48)
    half=np.tile(np.arange(48),60)
    data={k:100+half+day%4 for k in FEATURES}
    data["TAS.solar"]=np.zeros(len(t))
    for n,r in enumerate(REGIONS):
        data[r+".price"]=day*(n+1)+half
    for n,link in enumerate(LINKS):
        data[link+".flow"]=np.full(len(t),np.nan) if link=="PEC" else (day+n)*5-half
        for c in ("fh","rh","loss","scarcity"):
            data[link+"."+c]=np.ones(len(t))
        data[link+".export_setter"]="upper"
        data[link+".import_setter"]="lower"
    data["VNI.active_sets"]=np.where(day%2==0,"planned_family","")
    data["VNI.episode_ids"]=np.where(day%2==0,"episode_3","")
    data["PEC.configuration"]=""
    return DayLibrary(pd.DataFrame(data,index=t),pd.DataFrame({"unit.output":np.where(day%2==0,500,0)},index=t),
        episode_links={"episode_3":{"sets":["planned_family"],"canonical_id":"episode_3"}},
        northern_states={str(d.date()):"documented" for d in pd.date_range("2025-01-02",periods=59)})


def test_day_paths_keep_one_historical_network_and_exclude_query(lab):
    day="2025-02-03"
    res=lab.scenario({**lab.inputs(day),"link":"VNI","outage":"any"})
    assert res["matched_days"]>=20
    assert res["status"]=="supported"
    assert day not in [n["date"] for n in res["nearest"]]
    assert sum(p["frequency"] for p in res["paths"])==pytest.approx(1)
    other=lab.scenario({**lab.inputs(day),"link":"QNI","outage":"any"})
    assert [p["date"] for p in other["paths"]]==[p["date"] for p in res["paths"]]
    for p in res["paths"]:
        np.testing.assert_allclose(np.array(p["prices"]["NSW"])-p["prices"]["VIC"],p["spread"])
        i=lab.by_date[p["date"]]
        np.testing.assert_allclose(p["flows"]["QNI"],lab.flow["QNI"][i])
        assert p["flows"]["PEC"]==[None]*48


def test_no_silent_input_or_configuration_substitution(lab):
    a={**lab.inputs("2025-02-03"),"link":"VNI","outage":"any"}
    assert lab.scenario({**a,"grid":"future_pec"})["paths"]==[]
    assert lab.scenario({**a,"qni_state":"unknown"})["paths"]==[]
    with pytest.raises(ValueError,match="all 25"):
        lab.scenario({**a,"paths":{"NSW.demand":[100]*48}})
    with pytest.raises(ValueError,match="48 finite"):
        lab.scenario({**a,"paths":{**a["paths"],"NSW.demand":[np.nan]*48}})
    nov=lab.scenario({**a,"outage":"planned_family"})
    assert nov["episodes"]==1 and nov["status"]=="thin"
    no_support=lab.scenario({**a,"paths":{**a["paths"],"TAS.solar":[10]*48}})
    assert no_support["matched_days"]==0 and no_support["paths"][0]["frequency"] is None
    result=lab.scenario({**a,"unit_controls":[{"id":"unit.output","values":[500]*48}]})
    assert all(lab.by_date[day]%2==0 for p in result["paths"] for day in p["member_dates"])
    assert not set(pool_without_shared_episodes(lab,"VNI",np.arange(10),[20])).intersection({0,2,4,6,8})


def test_signed_headroom_cash_and_missing_data():
    t=pd.date_range("2026-10-01 00:05",periods=6,freq="5min")
    f=pd.DataFrame({"NSW.price":[20,20,20,-20,20,20],"SA.price":40.,"PEC.flow":-12.,
        "PEC.mlf":1.1,"PEC.upper":[-10,-12,-11,-11,-10,-9],"PEC.lower":-50.,"PEC.payout_forward":1.,
        "PEC.export_setter":list("ABCDEF"),"PEC.import_setter":"Z"},index=t)
    hh=summarize(f)
    assert hh.iloc[0]["PEC.fh"]==0 and hh.iloc[0]["PEC.rh"]==38
    assert hh.iloc[0]["PEC.export_setter"]=="B" and hh.iloc[0]["PEC.payout_forward"]==6
    assert hh.iloc[0]["PEC.loss"]==pytest.approx(4/3)
    assert np.isnan(summarize(f.iloc[:-1]).iloc[0]["PEC.flow"])
    with pytest.raises(ValueError,match="Duplicate"):
        summarize(pd.concat([f,f.iloc[[0]]]))
    assert grid("2026-10-31")!=grid("2026-11-01")!=grid("2026-11-04")


def test_distinct_historical_modes():
    curve=np.r_[np.zeros((10,48)),np.full((10,48),200.)]
    groups=representative_groups(curve,curve)
    assert sorted(len(ix) for _,ix in groups)==[10,10]


def test_method_choice_uses_paired_days_and_is_specific_to_target():
    first, second="2025-01-03","2025-01-10"
    candidates={"clock":{first:(6,10),second:(6,10)},
                "border":{first:(4,12),second:(4,12),"2025-01-11":(0,0)},
                "network":{first:(4,8),second:(4,8)}}
    score=select_targets(candidates,"VNI","2025-03-01")
    assert [(s["target"],s["method"],s["selection_days"]) for s in score]==[
        ("spread_mae","border",2),("flow_mae","network",2)]
