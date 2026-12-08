import numpy as np
import pandas as pd

from nemic.congestion import northern as n


def test_intraday_configuration_preserves_inclusive_end_and_unknown_coverage():
    index=pd.date_range("2026-09-30 00:05", periods=3*288, freq="5min")
    entries=pd.DataFrame([
        {"GENCONSETID":"I-QN_1400_TEST","start":index[0],"end":index[-1]},
        {"GENCONSETID":"I-QN_1350","start":index[10],"end":index[10]},
    ])
    observations=pd.DataFrame({"time":index[288:576],"family":"I-NQ_950_TEST"})
    out=n._assemble(index,entries,{"2026-09"},index[288:576],observations)
    assert out.state.tolist()==["mixed","I-NQ_950_TEST","unknown"]
    assert out.covered_intervals.tolist()==[288,288,0]
    assert out.iloc[0].distinct_interval_states==2
    assert out.iloc[1].south_sets==""


def test_active_run_and_version_match_are_distinct_from_binding_or_setter():
    t=pd.Timestamp("2026-10-01 10:00"); eff=pd.Timestamp("2025-10-02")
    records=pd.DataFrame([
        (t,1,0,"DATASNAP_DFS_LS",eff,1),(t,1,1,"DATASNAP_DFS_LS",eff,1),
        (t,1,0,"QN_1400_TEST",eff,1),(t,1,1,"NQ_950_TEST",eff,1),
        (t,1,1,"QN_750",eff,3),
    ], columns=n.FIELDS)
    standing=({"I-NQ_950_TEST":(pd.DatetimeIndex([eff]),[{"NQ_950_TEST"}])},
              {"NQ_950_TEST":{"I-NQ_950_TEST"}},
              {("NQ_950_TEST",eff,1):{"NSW1-QLD1":1}}, {})
    covered, observed, proof=n._native_states(records,standing)
    assert set(covered)=={t}
    assert set(observed.family)=={"I-NQ_950_TEST","eq_QN_750"}
    assert proof.loc[proof.equation.eq("NQ_950_TEST"),"qni_factor"].item()==1
    assert set(proof.evidence)=={"exact_equation_and_set","observed_equation_only"}


def test_complete_native_heartbeat_can_show_no_monitored_family():
    index=pd.date_range("2026-11-01 00:05",periods=288,freq="5min")
    empty=pd.DataFrame(columns=["GENCONSETID","start","end"])
    observed=pd.DataFrame(columns=["time","family"])
    complete=n._assemble(index,empty,set(),index,observed)
    partial=n._assemble(index,empty,set(),index[:-1],observed)
    assert complete.state.item()=="none_documented"
    assert partial.state.item()=="unknown"
