import numpy as np
import pandas as pd
import pytest

from nemic.congestion import quarter as q


def day_panel():
    dates = pd.date_range("2022-01-01", "2025-12-31", freq="D")
    sequence = np.arange(len(dates), dtype=float) + 1.
    cols = {}
    for code in q.PAIRS:
        if code not in q.PEC:
            cols[code] = sequence.copy()
            cols[code + "_spike"] = sequence * .1
            cols[code + "_evening"] = sequence * .2
            cols[code + "_midday"] = sequence * .3
            cols[code + "_spread"] = sequence * .01
            cols[code + "_flow"] = sequence
        if code in q.SOUTH:
            cols[code + "_loop_cf"] = np.full(len(dates), 100.)
    cols["NSW1__residual_demand"] = sequence
    return pd.DataFrame(cols, index=dates)


def test_shared_market_draw_and_source_cutoff():
    d = day_panel().drop(pd.Timestamp("2023-02-09"))
    target, issue = pd.Period("2025Q1"), pd.Timestamp("2024-05-12")
    support, starts = q._support(d, target, issue, q._view({}))
    w = q._weights(support, starts, q._view({}))
    draws = q._draw(support, starts, w, target, 20, 0)
    assert draws.shape == (20, 90)
    assert support.index.max() == pd.Timestamp("2024-03-31")
    assert all((support.index[k+6] - support.index[k]).days == 6 for k in starts)
    values = q._calculate(d, target, issue, q._view({}), 20, 0)
    rows = {r["direction"]: r for r in values["directions"]}
    assert rows["NSWQLD"]["expected_pool_aud"] == rows["QLDNSW"]["expected_pool_aud"]
    assert rows["VICNSW"]["spike_aud_per_unit"] == pytest.approx(.1 * rows["VICNSW"]["expected_aud_per_unit"])
    assert rows["NSWSA"]["expected_aud_per_unit"] is None
    assert rows["TASVIC"]["expected_aud_per_unit"] is None


def test_forward_era_uses_only_labelled_loop_sensitivities_and_correct_entitlements():
    days = day_panel()
    for target, n, num in [("2027Q1", 90, 550), ("2027Q2", 91, 750)]:
        val = q._calculate(days, pd.Period(target), pd.Timestamp("2026-12-08"), q._view({}), 40, 11)
        rows = {r["direction"]: r for r in val["directions"]}
        for code in q.SOUTH:
            assert rows[code]["expected_aud_per_unit"] is None
            assert rows[code]["fixed_dispatch_counterfactual"]["expected_pool_aud"] == pytest.approx(n * 100.)
        assert rows["NSWQLD"]["maximum_units"] == num
        assert rows["VICTAS"]["expected_aud_per_unit"] is None
    mixed = q._calculate(days, pd.Period("2026Q4"), pd.Timestamp("2026-09-15"), q._view({}), 25, 1)
    pec = next(r for r in mixed["directions"] if r["direction"] == "NSWSA")
    assert pec["fixed_dispatch_counterfactual"]["expected_pool_aud"] == pytest.approx(61 * 100)
    assert q.unit_terms(pd.Period("2027Q2"), pd.Timestamp("2024-04-30"), "QLDNSW") == (1200, .0008333)
    assert q.unit_terms(pd.Period("2027Q2"), pd.Timestamp("2024-05-04"), "QLDNSW") == (1300, .0007692)


def test_explicit_views_and_matched_support_effect():
    days = day_panel()
    target, issue = pd.Period("2025Q1"), pd.Timestamp("2024-12-01")
    view = q._view({"tilts": {"NSW1__residual_demand": 1.5},
                    "period_weights": [{"start": "2022-01-01", "end": "2022-12-31", "multiplier": 0}]})
    support, starts = q._support(days, target, issue, view)
    w = q._weights(support, starts, view)
    assert np.all(w[support.index[starts].year == 2022] == 0)
    result = q._calculate(days, target, issue, view, 100, 42)
    rn = next(r for r in result["directions"] if r["direction"] == "NSWQLD")
    assert rn["expected_aud_per_unit"] > rn["same_support_neutral_aud_per_unit"]
    with pytest.raises(ValueError):
        q._view({"rogue": 1})
    with pytest.raises(ValueError):
        q.quarter_scenario("2027Q1", "2027-01-02")
    with pytest.raises(ValueError):
        q._view({"period_weights": [{"start": "2024-12-31", "end": "2024-01-01", "multiplier": 1}]})


def test_unavailable_history_and_nem_day_end():
    target = pd.Period("2024Q1")
    val = q._calculate(day_panel(), target, pd.Timestamp("2023-04-15"), q._view({}), 20, 1)
    assert val["paths"] == 0
    assert all(r["expected_aud_per_unit"] is None for r in val["directions"])
    assert q._days(pd.DatetimeIndex(["2026-04-01 00:00", "2026-04-01 00:05"])).tolist() == [
        pd.Timestamp("2026-03-31"), pd.Timestamp("2026-04-01")]


def test_day_group_frequency_is_measured_in_calendar_days_and_keeps_whole_weeks():
    days = day_panel()
    when, issue = pd.Period("2025Q1"), pd.Timestamp("2024-12-01")
    members = ["2024-01-21", "2024-01-22", "2024-01-23"]
    group = {"name":"Joint physical shape", "member_dates":members, "target_frequency":.06}
    res = q._calculate(days, when, issue, q._view({"day_groups":[group]}), 100, 1)
    report = res["day_group_frequencies"][0]
    assert report["eligible_members"] == 3
    assert report["base_frequency"] < .06
    assert report["achieved_frequency"] == pytest.approx(.06, abs=1e-7)
    with pytest.raises(ValueError, match="attainable frequency"):
        q._calculate(days, when, issue, q._view({"day_groups":[{**group, "target_frequency":.95}]}), 100, 1)
    with pytest.raises(ValueError, match="disjoint"):
        q._view({"day_groups":[group, {**group, "name":"Overlap"}]})


def test_native_loop_date_and_missing_meter_do_not_create_zero_payoffs():
    times = pd.DatetimeIndex(["2026-11-01 00:00", "2026-11-01 00:05", "2026-11-01 00:10"])
    native = pd.DataFrame(index=times)
    config = []
    for r, p in zip(q.REGIONS, [400.,100.,200.,100.,70.]):
        native[r[:-1]+".price"] = p
    for link in q.LINKS:
        native[link+".metered"] = {"VNI":150., "Heywood":-100.}.get(link, 0.)
        native[link+".mwloss"] = 0.
        config.append({"INTERCONNECTORID":q.IDS[link], "EFFECTIVEDATE":"2026-10-01", "VERSIONNO":"1", "FROMREGIONLOSSSHARE":"0.5"})
    native.loc[times[-1], "PEC.metered"] = np.nan
    out = q._native_cash(native, pd.DataFrame(config))
    assert out.loc[times[0], "VICNSW"] == pytest.approx(150*200/12)
    assert out.loc[times[0], "SANSW"] == 0.
    assert out.loc[times[1], "SANSW"] > 0.
    assert out.loc[times[-1], list(q.SOUTH)].isna().all()
    assert out.loc[times[-1], "QLDNSW"] == 0.


def test_commissioning_quarter_is_separate_and_rejects_dates_after_issue(tmp_path):
    path = tmp_path / q.EVIDENCE
    path.mkdir(parents=True)
    days = pd.date_range("2026-11-05", periods=14, name="source_day")
    df = pd.DataFrame({c+"_proxy": np.full(14, 100.) for c in q.PAIRS}, index=days)
    df["grid"] = "pec_testing"
    df.to_csv(path / "quarter_commissioning_days.csv")
    val = q.quarter_scenario("2027Q1","2026-12-08", {"commissioning":{"start":"2026-11-05","end":"2026-11-18"}}, 20, 0, tmp_path)
    assert val["status"] == "commissioning_stress_only"
    assert val["blocks"] == 8
    assert all(r["expected_pool_aud"] == pytest.approx(9000.) for r in val["directions"])
    with pytest.raises(ValueError):
        q.commissioning_quarter("2027Q1","2026-11-10","2026-11-05","2026-11-18", root=tmp_path)
