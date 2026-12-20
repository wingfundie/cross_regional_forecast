"""Stage 3 tests use only generated observations and temporary Parquet tables."""

import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from overnight_q4_2026 import config as cfg
from overnight_q4_2026.analytics_config import (
    LINKS,
    OFFICIAL,
    PRICES,
    RECONSTRUCTED,
    TIME,
    VOLUMES,
)
from overnight_q4_2026.bidstack_decomp import (
    build_stack,
    curve_snapshot,
    decompose,
    shapley,
)
from overnight_q4_2026.ingest import as_table
from overnight_q4_2026.drivers import relative_drivers, unit_metrics
from overnight_q4_2026.attribution import (
    condition_table,
    select_deep_dives,
    separation,
    tag_drivers,
    DRIVERS,
)
from overnight_q4_2026.network import binding_equations, link_states, network_intervals
from overnight_q4_2026.offers import (
    dispatchable_ladders,
    join_offers,
    rrn_ladders,
    trading_date,
)
from overnight_q4_2026.pipeline import run_analysis
from overnight_q4_2026.regimes import cross_region_regimes, price_regimes, tag_intervals
from overnight_q4_2026.setters import hybrid_setters
from overnight_q4_2026.storage import StorageBudgetExceeded

D = pd.Timestamp("2026-10-01")
T = D + pd.Timedelta(hours=23)


def times(day=D):
    return pd.date_range(
        day + pd.Timedelta(hours=21, minutes=5), periods=108, freq="5min"
    )


def test_evening_labels_and_clock_edges():
    t = pd.date_range(D + pd.Timedelta(hours=21), periods=111, freq="5min")
    f = tag_intervals(pd.DataFrame({TIME: t.tz_localize(cfg.NEM).tz_convert("UTC")}))
    assert f.night_date.eq(D).all()
    assert list(f[TIME]) == list(times())
    assert (
        f.sub_block.tolist()
        == ["carryover_buffer"] * 12
        + ["late_evening"] * 18
        + ["deep_trough"] * 60
        + ["early_ramp"] * 18
    )


def test_regimes_and_spreads():
    cases = {
        "QLD1": [65] * 96,
        "NSW1": [101] * 72 + [100] * 24,
        "VIC1": [3000] + [65] * 95,
        "SA1": [80] * 96,
        "TAS1": [101] * 71 + [100] * 25,
    }
    prices = pd.concat(
        [
            pd.DataFrame({TIME: times(), "region": k, "RRP": [10000] * 12 + x})
            for k, x in cases.items()
        ]
    )
    n = price_regimes(tag_intervals(prices)).set_index("region")
    assert n.regime.to_dict() == dict(
        QLD1="Low", NSW1="High", VIC1="Neutral", SA1="Neutral", TAS1="Neutral"
    )
    assert n.loc["VIC1", "spike_masked_flag"]
    assert n.loc["QLD1", "rrp_mean"] == 65
    assert n.loc["NSW1", "pct_above_100"] == 0.75
    cross = cross_region_regimes(n.reset_index()).iloc[0]
    assert cross.n_low == cross.n_high == 1 and cross.decoupled
    assert cross.qld_nsw_spread == pytest.approx(65 - 100.75)


def test_soft_boundaries_and_downward_attribution():
    f = pd.concat(
        [
            pd.DataFrame({TIME: times(), "region": region, "RRP": price})
            for region, price in zip(cfg.REGIONS, [79.99, 80, 84.99, 85, 82])
        ]
    )
    f.loc[f.region.eq("TAS1") & f[TIME].eq(times()[-1]), "RRP"] = np.nan
    n = price_regimes(tag_intervals(f)).set_index("region")
    assert set(n.index[n.sub_85_flag]) == set(cfg.TARGET_REGIONS)
    assert set(n.index[n.near_low_flag]) == {"NSW1", "VIC1"}
    assert n.loc[n.near_low_flag, "regime"].eq("Neutral").all()
    cross = cross_region_regimes(n.reset_index()).iloc[0]
    assert cross.sub_85_regions == 3 and cross.all_three_sub_85 and cross.n_low == 1
    frame = pd.DataFrame(0.0, index=range(3), columns=DRIVERS).assign(
        region="QLD1",
        regime=["Low", "Neutral", "Neutral"],
        near_low_flag=[False, True, False],
        is_complete_price=True,
        is_complete_unit_bid=True,
        forced_inflow_share=0.2,
        pure_offer_shift_aud=-10,
    )
    tagged = tag_drivers(frame)
    assert tagged.primary_driver.tolist() == ["Forced IC inflow"] * 2 + ["Unclassified"]
    assert tagged.co_drivers.tolist() == ["Offer stack repricing"] * 2 + [""]


def bindings():
    dispatch = pd.DataFrame(
        {TIME: [T, T, T], "GENCONID": ["A", "B", "C"], "MARGINALVALUE": [-30, 1e-7, 2]}
    )
    e = pd.DataFrame(
        {
            "EFFECTIVEDATE": [D, D, T + pd.Timedelta(hours=1), D, D],
            "GENCONID": ["A", "A", "A", "B", "C"],
            "VERSIONNO": [1, 2, 3, 1, 1],
            "CONSTRAINTTYPE": ["LE", "GE", "LE", "GE", "LE"],
            "DESCRIPTION": ["old", "active", "future", "zero", "wrong way"],
        }
    )
    s = e[["GENCONID", "EFFECTIVEDATE", "VERSIONNO"]].assign(
        INTERCONNECTORID="NSW1-QLD1", FACTOR=1.0
    )
    return binding_equations(dispatch, s, e)


def test_signed_network_and_directional_binding():
    b = bindings()
    assert set(b.DESCRIPTION) == {"active", "wrong way"}
    p = pd.DataFrame({TIME: T, "region": cfg.REGIONS, "RRP": [20, 90, 100, 110, 120]})
    links = pd.DataFrame(
        {
            TIME: T,
            "INTERCONNECTORID": list(LINKS),
            "MWFLOW": [-100, 20, 30, 40, 50, 60, 70],
            "IMPORTLIMIT": [-100, 10, -100, -100, -100, -100, -100],
            "EXPORTLIMIT": 200,
            "MARGINALVALUE": 0.0,
        }
    )
    x = link_states(links, p, b)
    q = x[x.region.eq("QLD1")].set_index("link")
    assert q.loc["qni", "trapped_surplus"] and q.loc["qni", "outflow_headroom_mw"] == 0
    assert q.loc["qni", "binding_ids"] == "A"
    assert q.loc["qni", "trapped_export_shadow_price"] == 30
    assert (
        q.loc["directlink", "forced_inflow"]
        and q.loc["directlink", "outflow_limit_mw"] == -10
    )
    assert q.loc["directlink", "forced_inflow_mw"] == 20
    out = network_intervals(x, p).set_index("region")
    assert out.net_import_mw.to_dict() == dict(QLD1=-80, NSW1=40, VIC1=-60)
    assert out.loc["VIC1", "sa_to_vic_mw"] == -90
    assert out.loc["NSW1", "sa_to_nsw_mw"] == -70
    assert out.loc["VIC1", "tas_to_vic_mw"] == 60
    links.loc[0, ["MWFLOW", "MARGINALVALUE"]] = [25.0, 1.0]
    y = link_states(links, p, b)
    assert y.loc[(y.region == "QLD1") & (y.link == "qni"), "forced_inflow"].item()
    links.loc[0, "MARGINALVALUE"] = 0
    y = link_states(links, p, b)
    assert y.loc[(y.region == "QLD1") & (y.link == "qni"), "forced_inflow"].item()
    y = link_states(links, p, b.iloc[:0])
    assert not y.loc[(y.region == "QLD1") & (y.link == "qni"), "forced_inflow"].item()


@pytest.mark.parametrize(
    "local,other,flow,limit,mv,expected",
    [
        (145, 100, 50, -10, 0, False),
        (105, 100, 50, -10, 0, True),
        (79, 50, 50, -10, 0, True),
        (80, 50, 50, -10, 0, False),
        (90, 100, 50, -10, 0, True),
        (90, 100, 50, 100, 1, True),
        (95, 100, 50, 100, 1, False),
        (50, 100, 1, -10, 1, False),
    ],
)
def test_forced_import_incentives(local, other, flow, limit, mv, expected):
    p = pd.DataFrame({TIME: T, "region": ["VIC1", "TAS1"], "RRP": [local, other]})
    links = pd.DataFrame(
        [
            dict(
                SETTLEMENTDATE=T,
                INTERCONNECTORID="T-V-MNSP1",
                MWFLOW=flow,
                IMPORTLIMIT=-limit,
                EXPORTLIMIT=200,
                MARGINALVALUE=mv,
            )
        ]
    )
    states = link_states(links, p, bindings().iloc[:0])
    row = network_intervals(states, p).iloc[0]
    assert row.forced_inflow == expected
    assert row.forced_inflow_mw == (flow if expected else 0)
    assert row.neg_outflow_limit_share == int(limit < 0)


def test_constrained_off_ladder_preserves_headroom_and_offer_volumes():
    f = pd.DataFrame(
        dict(
            SETTLEMENTDATE=T,
            DUID=["A", "B"],
            RRP=70,
            TOTALCLEARED=[120, 50],
            MAXAVAIL=[340, 100],
            AVAILABILITY=[340, 100],
        )
    )
    prices = np.array([[-1000, -1000, 69, 90], [70, 80, 90, 100]])
    mw = np.array([[100, 200, 0, 40], [75, 25, 0, 0]])
    effective, stripped = dispatchable_ladders(f, prices, mw)
    assert stripped.tolist() == [180, 0]
    assert effective[0].tolist() == [100, 20, 0, 40]
    assert build_stack(f, prices, mw).curve(170) == -1000
    stack = build_stack(f, prices, effective)
    assert stack.curve(stack.q) == 70
    mw[0] = [100, 200, 10, 30]
    assert dispatchable_ladders(f, prices, mw)[0][0].tolist() == [100, 20, 10, 30]


def test_trading_day_and_loss_adjustment():
    day = pd.DataFrame(
        {
            TIME: [D, D + pd.Timedelta(days=1)],
            "BIDTYPE": "ENERGY",
            "DUID": "TEST",
            "DIRECTION": "GEN",
            "ENTRYTYPE": "DAILY",
            "REBID_EVENT_TIME": None,
            "REBIDEXPLANATION": None,
            "OFFERDATE": D,
        }
    )
    for i, col in enumerate(PRICES):
        day[col] = [72 + i, 90 + i]
    p = pd.concat([day.iloc[:1]] * 4, ignore_index=True).drop(columns=PRICES)
    p["INTERVAL_DATETIME"] = pd.to_datetime(
        ["2026-10-02 " + s for s in ("00:00", "00:05", "04:00", "04:05")]
    )
    p["OFFERDATE"] = T
    p["ENTRYTYPE"] = "REBID"
    p[VOLUMES] = 10.0
    joined = join_offers(day, p)
    assert joined.PRICEBAND1.tolist() == [72, 72, 72, 90]
    assert joined.ENTRYTYPE.eq("REBID").all()
    joined = joined.assign(
        TRANSMISSIONLOSSFACTOR=0.9,
        DISTRIBUTIONLOSSFACTOR=0.8,
        MAXAVAIL=34,
        AVAILABILITY=25,
    )
    pr, mw, _ = rrn_ladders(joined)
    assert pr[:, 0] == pytest.approx([100, 100, 100, 125])
    assert mw[0].tolist() == [10, 10, 5] + [0] * 7
    assert np.all(mw >= 0)


def test_exact_dispatch_version_and_changed_link():
    dispatch = pd.DataFrame(
        {
            TIME: [T, T],
            "GENCONID": ["old", "new"],
            "MARGINALVALUE": [2.0, 3.0],
            "GENCONID_EFFECTIVEDATE": [D, pd.NaT],
            "GENCONID_VERSIONNO": [1, np.nan],
        }
    )
    equations = pd.DataFrame(
        {
            "GENCONID": ["old", "old", "new", "new"],
            "EFFECTIVEDATE": [D] * 4,
            "VERSIONNO": [1, 2, 1, 2],
            "DESCRIPTION": ["explicit", "later", "removed link", "new link"],
            "CONSTRAINTTYPE": ["LE"] * 4,
        }
    )
    factors = equations.assign(
        INTERCONNECTORID=["V-SA", "V-SA", "V-SA", "VIC1-NSW1"], FACTOR=-1
    )
    matched = binding_equations(dispatch, factors, equations)
    assert set(matched.DESCRIPTION) == {"explicit", "new link"}
    assert matched.blocked_sign.eq(-1).all()


def test_storage_curtailment_and_coal_lock():
    f = pd.DataFrame(
        dict(
            region="NSW1",
            SETTLEMENTDATE=T,
            fuel=["wind", "utility_solar", "bess_bdu", "pumped_hydro", "black_coal"],
            DISPATCHTYPE=[
                "GENERATOR",
                "GENERATOR",
                "BIDIRECTIONAL",
                "LOAD",
                "GENERATOR",
            ],
            TOTALCLEARED=[20, 15, -30, 5, 50],
            INITIALMW=[20, 15, -25, 5, 50],
            MAXCAPACITY=100,
            REGISTEREDCAPACITY=100,
            AVAILABILITY=80,
            dispatch_maxavail=80,
            MIN_GEN=50,
            SEMIDISPATCHCAP=[1, 0, 0, 0, 0],
            RRP=30,
            UIGF=[45, 25, 0, 0, 0],
            nonpositive_offer=False,
            RAMPUPRATE=60,
            RAMPDOWNRATE=60,
        )
    )
    f[cfg.FCAS] = 0
    f["RAISE6SEC"] = 2
    row = unit_metrics(f).iloc[0]
    assert row.bdu_load_mw == 35 and row.bdu_net_mw == -35
    assert row.vre_curtailment_mw == 25 and row.ramp_limited
    assert row.coal_locked == 1 and row.coal_outage_proxy_mw == 20
    assert row.fcas_enabled_mw == 6
    assert unit_metrics(f.assign(RRP=0)).iloc[0].vre_curtailment_mw == 35


def test_mechanism_diversity_and_missing_weather():
    rows = []
    for region, second in zip(
        cfg.TARGET_REGIONS, ["Low demand", "Wind / VRE surplus", "Forced IC inflow"]
    ):
        for i, driver in enumerate(["Low demand", second, "Offer stack repricing"]):
            rows.append(
                dict(
                    region=region,
                    regime="Low",
                    night_date=D + pd.Timedelta(days=i),
                    rrp_mean=[30, 40, 20][i],
                    is_complete_unit_bid=i != 2,
                    is_complete_price=True,
                    primary_driver=driver,
                    primary_score=1,
                )
            )
    f = pd.DataFrame(rows)
    picks = select_deep_dives(f, {(r.region, r.night_date) for r in f.itertuples()})
    assert {p["primary_driver"] for p in picks} == {
        "Low demand",
        "Wind / VRE surplus",
        "Forced IC inflow",
    }
    conditions = condition_table(
        f.assign(
            temp_c_mean=np.nan,
            demand_mean_mw=100,
            wind_mean_mw=50,
            coal_avail_mw=80,
            stack_shift_effect_aud=0,
            forced_inflow_share=0,
            trapped_surplus_share=0,
        )
    )
    assert [r["base_rate"] for r in conditions if r["condition"] == "hot_night"] == [
        None,
        None,
    ]
    json.dumps(conditions, allow_nan=False)


def test_counterfactual_identity_and_capacity():
    effects = shapley(20.0, 50.0, 35.0, 90.0)
    assert effects["quantity_effect_aud"] == 42.5
    assert effects["stack_shift_effect_aud"] == 27.5
    dates = pd.date_range(D, periods=3)
    nights = pd.DataFrame(
        dict(
            region="QLD1",
            night_date=dates,
            regime=["Neutral", "High", "High"],
            is_complete_price=True,
            is_complete_unit_bid=True,
            rrp_mean=[30, 120, 140],
        )
    )
    stacks = {}
    for date, cap, price in zip(dates, [100, 40, 100], [20, 20, 50]):
        f = pd.DataFrame(
            dict(
                SETTLEMENTDATE=date,
                DUID=["A", "B"],
                TOTALCLEARED=[40, 30],
                MAXAVAIL=[cap, 100],
                AVAILABILITY=100,
            )
        )
        stacks["QLD1", date] = build_stack(
            f, np.array([[price], [100]]), np.array([[cap], [100]])
        )
    result, _ = decompose(nights, stacks)
    assert result.quantity_effect_aud.eq(0).all()
    assert result.availability_effect_aud.tolist() == [0, 80, 0]
    assert result.pure_offer_shift_aud.tolist() == [0, 0, 30]
    assert result.residual_vs_actual_rrp.tolist() == [10, 20, 90]


def test_bounded_counterfactual_preserves_raw_curves():
    dates = pd.date_range(D, periods=2)
    nights = pd.DataFrame(
        dict(
            region="VIC1",
            night_date=dates,
            regime=["Neutral", "Low"],
            is_complete_price=True,
            is_complete_unit_bid=True,
            rrp_mean=[90, 70],
        )
    )
    stacks = {}
    for date, q, prices in zip(dates, [80, 30], [[-1000, 90], [70, 17500]]):
        units = pd.DataFrame(
            [
                dict(
                    SETTLEMENTDATE=date,
                    DUID="A",
                    TOTALCLEARED=q,
                    MAXAVAIL=100,
                    AVAILABILITY=100,
                )
            ]
        )
        stacks["VIC1", date] = build_stack(
            units, np.array([prices]), np.array([[50, 50]])
        )
    result, refs = decompose(nights, stacks)
    r = result.iloc[1]
    assert (r.p_ref_q_t, r.p_t_q_ref) == (-100, 500)
    assert r.quantity_effect_aud + r.stack_shift_effect_aud == r.delta_P_total == -20
    assert r.availability_effect_aud == 0
    assert r.pure_offer_shift_aud == r.stack_shift_effect_aud
    raw = curve_snapshot(stacks["VIC1", dates[1]], refs["VIC1"])
    assert raw.reference_rrn.min() == -1000 and raw.actual_rrn.max() == 17500


def test_regional_thresholds_precede_pooling():
    parts = []
    for region, size, label in [("VIC1", 3000, "Low"), ("NSW1", 6000, "High")]:
        levels = size + np.array([-3, -1, 1, 3, 999])
        f = pd.DataFrame(0.0, index=range(5), columns=DRIVERS)
        parts.append(
            f.assign(
                region=region,
                night_date=pd.date_range(D, periods=5),
                is_complete_price=True,
                is_complete_unit_bid=[True] * 4 + [False],
                regime=[label, "Neutral", "Neutral", label, label],
                sub_85_flag=[label == "Low", True, False, label == "Low", True],
                near_low_flag=[False, True, False, False, False],
                demand_mean_mw=levels,
                wind_mean_mw=levels,
                coal_avail_mw=levels,
                net_import_mw=levels,
                temp_c_mean=levels / 200,
                mw_offered_lt_80=0,
                mw_offered_neg=0,
                daily_mw_lt_80=0,
                rebid_mw_lt_80=0,
            )
        )
    panel = relative_drivers(pd.concat(parts, ignore_index=True))
    rows, summary = separation(panel)
    pooled = summary["pooled"]
    soft = summary["sub_85_summary"]["pooled"]
    assert (soft["n_sub_85"], soft["n_near_low"], soft["n_neutral"]) == (4, 2, 2)
    rules = {r["condition"]: r for r in soft["conditions"]}
    assert rules["wind_top_quartile"]["n_condition"] == 1
    assert rules["wind_top_quartile"]["lift"] == 1.5
    s = rows[rows.regime.eq("Sub85") & rows.region.eq("pooled")].set_index("driver")
    assert s.loc["wind_vs_q4_median_mw", "cliffs_delta"] == -0.5
    assert s.loc["wind_vs_q4_median_mw", "n_neutral"] == 2
    low = {r["condition"]: r for r in pooled["conditions"] if r["regime"] == "Low"}
    for key in ("coal_below_median", "coal_above_median"):
        assert low[key]["necessity"] == 0.5 and low[key]["lift"] == 1
        assert low[key]["threshold"] is None
    for key in (
        "wind_top_quartile",
        "wind_bottom_quartile",
        "demand_top_quartile",
        "demand_bottom_quartile",
    ):
        assert low[key]["n_both"] == 1 and low[key]["n_condition"] == 2
    x = rows[rows.regime.eq("Low")].set_index(["region", "driver"])
    assert x.loc[("VIC1", "coal_avail_mw"), "median"] == 3000
    assert x.loc[("pooled", "coal_avail_vs_q4_median_mw"), "median"] == 0
    assert x.loc[("pooled", "coal_avail_vs_q4_median_mw"), "cliffs_delta"] == 0
    assert set(pooled["classifiers"]["Low"]["coefficients"]) == {
        "demand_vs_q4_median_mw",
        "wind_vs_q4_median_mw",
        "coal_avail_vs_q4_median_mw",
        "net_import_vs_q4_median_mw",
        "temp_vs_q4_median_c",
        "stack_shift_effect_aud",
        "pure_offer_shift_aud",
    }


def test_hybrid_validation():
    proxy = pd.DataFrame(
        dict(
            region="VIC1",
            SETTLEMENTDATE=[
                T,
                T + pd.Timedelta(minutes=5),
                pd.Timestamp("2026-12-02 02:00"),
            ],
            fuel=["hydro", "gas", "wind"],
            station="TEST",
            DUID="UNIT",
            rrn=[22.0, 38.0, 50.0],
            band=1,
            weight=1.0,
            price_setter_source=RECONSTRUCTED,
        )
    )
    official = proxy.iloc[:2].assign(
        rrn=[20.0, 40.0], fuel=["hydro", "wind"], price_setter_source=OFFICIAL
    )
    n, i, metrics = hybrid_setters(official, proxy)
    assert metrics["fuel_match_rate"] == 0.5
    assert metrics["band_price_mae"] == 2.0
    assert metrics["band_price_correlation"] == pytest.approx(1.0)
    assert n.price_setter_source.tolist() == [OFFICIAL, RECONSTRUCTED]
    assert i.price_setter_source.tolist() == [OFFICIAL, OFFICIAL, RECONSTRUCTED]


def synthetic_study(root, *, complete_cases=False):
    tables = {k: [] for k in cfg.COLUMNS}
    for region in cfg.REGIONS:
        tables["dudetail_summary"].append(
            dict(
                START_DATE=D,
                DUID=region,
                REGIONID=region,
                STATIONID="S" + region,
                FUEL_SOURCE="Black Coal",
                DISPATCHTYPE="GENERATOR",
                TRANSMISSIONLOSSFACTOR=1.0,
                MAXCAPACITY=200,
                MIN_GEN=50,
            )
        )
    days = [
        *pd.date_range(D, periods=6),
        pd.Timestamp("2026-11-30"),
        *([pd.Timestamp("2026-12-08")] if complete_cases else []),
        pd.Timestamp("2026-12-19"),
    ]
    for i, date in enumerate(days):
        rrp = [60, 70, 90, 95, 115, 130, 90, 75, 76][i]
        for t in times(date):
            td = trading_date(pd.Series([t])).iloc[0]
            for region in cfg.REGIONS:
                r = dict(SETTLEMENTDATE=t, REGIONID=region)
                tables["dispatch_price"].append(
                    dict(
                        **r,
                        RRP=(
                            82
                            if complete_cases and i >= 7 and region == "NSW1"
                            else rrp
                        ),
                        RAISE1SECRRP=1,
                        LOWER1SECRRP=2
                    )
                )
                tables["dispatch_regionsum"].append(dict(**r, TOTALDEMAND=rrp + 100))
                if t.minute % 30 == 0:
                    tables[cfg.WEATHER].append(
                        dict(
                            time=t,
                            region=region,
                            temp_c=22 + i,
                            humidity_pct=50,
                            wind_100m=10,
                            product="archive",
                        )
                    )
                if t <= pd.Timestamp("2026-12-01 04:00"):
                    tables[cfg.SETTERS].append(
                        dict(
                            PeriodID=t,
                            RegionID=region,
                            Market="Energy",
                            Unit=region,
                            Increase=1,
                            RRNBandPrice=rrp,
                            BandNo=1,
                        )
                    )
                if not complete_cases and t > pd.Timestamp("2026-12-20 04:00"):
                    continue
                tables["dispatch_load"].append(
                    dict(
                        SETTLEMENTDATE=t,
                        DUID=region,
                        TOTALCLEARED=60,
                        INITIALMW=55,
                        RAMPUPRATE=60,
                        AVAILABILITY=150,
                        RAISE6SEC=2,
                    )
                )
                bid = dict(
                    DUID=region,
                    BIDTYPE="ENERGY",
                    SETTLEMENTDATE=td,
                    DIRECTION="GEN",
                    ENTRYTYPE="DAILY",
                )
                tables["bid_per_offer"].append(
                    dict(**bid, INTERVAL_DATETIME=t, MAXAVAIL=150, BANDAVAIL1=150)
                )
            for link in LINKS:
                tables["dispatch_interconnector"].append(
                    dict(
                        SETTLEMENTDATE=t,
                        INTERCONNECTORID=link,
                        MWFLOW=5,
                        EXPORTLIMIT=100,
                        IMPORTLIMIT=-100,
                        MARGINALVALUE=0,
                    )
                )
    for td in sorted({b[TIME] for b in tables["bid_per_offer"]}):
        for region in cfg.REGIONS:
            tables["bid_day_offer"].append(
                dict(
                    DUID=region,
                    BIDTYPE="ENERGY",
                    SETTLEMENTDATE=td,
                    DIRECTION="GEN",
                    PRICEBAND1=50 + td.day,
                )
            )
    for name, rows in tables.items():
        pq.write_table(
            as_table(name, rows, "synthetic"), root / "tables" / (name + ".parquet")
        )


def test_synthetic_pipeline(tmp_path):
    (tmp_path / "tables").mkdir()
    synthetic_study(tmp_path)
    with pytest.raises(StorageBudgetExceeded):
        run_analysis(tmp_path, limit=10)
    result = run_analysis(tmp_path)
    assert result["missing_sub_85_spotlights"] == ["2026-12-08", "2026-12-19"]
    assert result["sub_85_spotlights"] == []
    assert len(result["deep_dives"]) == 6
    out = tmp_path / "analytics"
    ledger = pd.read_parquet(out / "night_ledger.parquet")
    assert len(ledger) == 24 and (out / "night_ledger.csv").exists()
    first = ledger[ledger.night_date.eq(D)]
    assert first.constrained_off_mw.eq(90).all()
    assert first.mw_offered_lt_80.eq(150).all()
    assert first.neg_outflow_limit_share.eq(0).all()
    assert any("[-100.0, 500.0]" in note for note in result["limitations"])
    assert ledger.ramp_limited_share.eq(1).all()
    assert ledger.fcas_enabled_mw.eq(2).all()
    assert (
        ledger.loc[ledger.is_partial_tail, "n_unit_bid_intervals"].tolist() == [72] * 3
    )
    assert (
        ledger.loc[ledger.is_partial_tail, "price_setter_source"]
        .eq(RECONSTRUCTED)
        .all()
    )
    assert (
        ledger.loc[ledger.night_date.eq("2026-11-30"), "price_setter_source"]
        .eq("mixed")
        .all()
    )
    np.testing.assert_allclose(
        ledger.stack_shift_effect_aud + ledger.quantity_effect_aud, ledger.delta_P_total
    )
    assert not pd.read_parquet(out / "regime_separation.parquet").empty
    summary = json.loads((out / "separation_summary.json").read_text())
    assert summary["QLD1"]["classifiers"]["Low"]["roc_auc"] is not None
    assert summary["pooled"]["conditions"]
    assert len(list((out / "deep_dives").iterdir())) == 6
    for pick in result["deep_dives"]:
        folder = out / pick["folder"]
        assert len(pd.read_parquet(folder / "timeline.parquet")) == 108
        assert len(pd.read_csv(folder / "timeline.csv")) == 108
        assert (folder / "offer_curve.csv").exists()
        assert not pd.read_parquet(folder / "offer_curve.parquet").empty
