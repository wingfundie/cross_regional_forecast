"""Synthetic, deterministic tests for the Stage A research interface."""

import itertools
import numpy as np
import pandas as pd
import pytest
from bidstack.config import DIURNAL_BLOCKS, NEM_REGIONS, LOCAL_MOUNTS
from bidstack.analytics.signatures import stack_signatures
from bidstack.analytics.decomposition import (
    volume_repricing,
    case_a,
    case_b,
    case_c,
    case_d,
    case_e,
    hydro_storage,
)
from bidstack.analytics.fcas_headroom import audit_headroom, audit_coal_priors
from bidstack.analytics.residuals import residual_persistence
from bidstack.analytics.diurnal_library import DiurnalLibrary
from bidstack.layer2.contracts import (
    BidStackModel,
    BlockStackForecast,
    HourlyStackForecast,
    BLOCK_COLS,
    Q_COLS,
    block_panel,
    incremental_mw,
    weights_to_cumulative_curves,
    VRE_REGIME_COLS,
)
from bidstack.layer2.benchmarks import P0PersistenceModel, B1SeasonalModel
from bidstack.layer2.analogues import B2JointDonorAnalogueModel
from bidstack.layer2.structural import C1Stage1StructuralModel, gas_srmc
from bidstack.layer2.residual_gbdt import C1HierarchicalHybridModel
from bidstack.layer2.lift import ipf_lift, lift_blocks_to_hours_and_evening_hh
from bidstack.layer2.error_blocks import (
    conditional_errors,
    sample_error_blocks,
    apply_errors,
    ERROR_COLS,
)
from bidstack.validation.folds import rolling_folds
from bidstack.validation.variance_split import variance_split
from bidstack.validation.leakage_audit import audit_leakage, audit_corporate_ledger
from bidstack.validation.scorecard import scorecard, crps, paired_quarter_bootstrap


@pytest.fixture
def panels():
    x = pd.DataFrame(
        itertools.product(
            pd.date_range("2024-08-01", periods=60),
            NEM_REGIONS,
            [b[0] for b in DIURNAL_BLOCKS],
        ),
        columns=["calendar_date", "region_id", "block_id"],
    )
    x["model_entity"] = x.region_id + "__plant"
    x["reporting_bucket"] = x.region_id
    x["cohort_tier"] = np.where(x.region_id == "SA1", "residual", "flagship")
    x["portfolio_resolved"] = "AGL"
    x["fuel"] = x.region_id.map(
        dict(zip(NEM_REGIONS, ["black_coal", "gas", "gas", "solar", "hydro"]))
    )
    x["path_id"] = 0
    x["maxavail_mw"] = 100.0
    x["gas_aud_gj"] = 9.0
    x["lgc_aud_mwh"] = 50.0
    x["storage_minus_psl"] = 5.0
    x["net_load_mw"] = x.calendar_date.dt.day * 10
    x["offered_mw"] = 80.0
    weights = np.ones((len(x), 11))
    weights[:, 2] = 0
    weights[:, 5] = x.calendar_date.dt.day
    x[Q_COLS] = weights_to_cumulative_curves(100, 0.8, weights)[1]
    x[list(VRE_REGIME_COLS)] = np.where(
        x.fuel.eq("solar").to_numpy()[:, None], [8.0, 8.0, 48.0, 8.0, 8.0], np.nan
    )
    future = x.tail(25).drop(columns=[*Q_COLS, "offered_mw", *VRE_REGIME_COLS]).copy()
    future["calendar_date"] = pd.Timestamp("2025-08-01")
    future["gas_aud_gj"] = 14.0
    future["lgc_aud_mwh"] = 2.0
    future["net_load_mw"] = 110.0
    return x, future.reset_index(drop=True)


def test_contract():
    o, q = weights_to_cumulative_curves([0, 80], [0.5, 1.5], np.arange(-1, 10))
    assert (
        list(o) == [0, 80]
        and q.shape == (2, 10)
        and (np.diff(q) >= 0).all()
        and (q <= o[:, None]).all()
    )
    with pytest.raises(ValueError):
        weights_to_cumulative_curves(-1, 1, np.ones(11))


def test_signatures_and_cases(panels):
    x, _ = panels
    sig = stack_signatures(x)
    assert len(sig) == 5 and sig.q_0_share.between(0, 1).all()
    off = x.copy()
    off[["maxavail_mw", "offered_mw", *Q_COLS]] = 0.0
    assert stack_signatures(off).q_0_share.isna().all()
    new = x.copy()
    new.calendar_date += pd.DateOffset(months=3)
    new["q_0"] += 1
    both = pd.concat([x, new], ignore_index=True)
    a = case_a(both)
    assert len(a) > 0 and np.allclose(a.delta_mw, a.volume_mw + a.repricing_mw)
    assert len(case_b(both.assign(portfolio_resolved="Origin"))) > 0
    both["participant_id"] = np.where(
        both.calendar_date.dt.day % 2, "CALL_B_1", "KPP_1"
    )
    assert (
        case_c(both.assign(portfolio_resolved="CS Energy")).participant_id.nunique()
        == 2
    )
    storage = pd.DataFrame(
        dict(
            storage_date=[pd.Timestamp("2024-08-01")],
            storage_pct=[40],
            psl_pct=[32.8],
            storage_minus_psl=[7.2],
        )
    )
    assert case_d(x, storage).storage_minus_psl.iloc[0] == pytest.approx(7.2)
    v, r = volume_repricing(80, 0.25, 100, 0.5)
    assert v + r == pytest.approx(30) and v == 7.5
    assert case_e(x).s_LGC.iloc[0] == pytest.approx(0.6)


def test_lgc_spread_and_zero():
    bands = pd.DataFrame(
        dict(
            region_id="NSW1",
            fuel="wind",
            calendar_date="2024-05-02",
            price_rrn=[-150, -60, -52, -48, 0, 100],
            lgc_aud_mwh=50,
            band_mw=[1, 2, 3, 3, 1, 2],
        )
    )
    r = case_e(bands).iloc[0]
    assert (r.s_LGC, r.s_deep, r.s_zero, r.sigma_lgc) == pytest.approx(
        (0.5, 1 / 12, 1 / 12, 2)
    )


def test_audits():
    assert len(audit_corporate_ledger()) >= 7
    if LOCAL_MOUNTS.coal_exposure_csv.exists():
        assert audit_coal_priors().matched.all()
    if LOCAL_MOUNTS.hydro_tas_xls.exists():
        storage = hydro_storage()
        assert storage.loc[
            storage.storage_date.eq("2025-12-01"), "storage_pct"
        ].item() == pytest.approx(53, abs=0.1)
    x = pd.DataFrame(dict(fuel=["battery"], maxavail_mw=[60], duration_h=[2]))
    assert audit_headroom(x).fallback_share.item() == 1
    assert (
        audit_headroom(x.assign(RAISE6SEC=10, RAISE60SEC=20)).mean_headroom_mw.item()
        == 40
    )


def test_residual_decay():
    x = pd.DataFrame(
        dict(
            model_entity="plant",
            participant_id="a",
            calendar_date=pd.date_range("2025-01-01", periods=31),
            residual_mw=10,
        )
    )
    a, b = [residual_persistence(x, "2025-02-01", days).iloc[0] for days in (1, 90)]
    assert a["count"] == 28 and a.residual_mw > b.residual_mw > 0
    x.loc[30, "participant_id"] = "b"
    assert residual_persistence(x, "2025-02-01", 1).residual_mw.item() == 0


@pytest.mark.parametrize(
    "model",
    [
        P0PersistenceModel(),
        P0PersistenceModel(True),
        B1SeasonalModel(),
        C1Stage1StructuralModel(),
        C1HierarchicalHybridModel(complexity_cap=True),
    ],
)
def test_models(panels, model):
    x, future = panels
    assert isinstance(model, BidStackModel)
    context = {"origin": "2024-09-28"}
    result = model.fit(x, context).predict(future, context)
    assert isinstance(result, BlockStackForecast) and list(result.df) == BLOCK_COLS
    assert (incremental_mw(result.df) >= 0).all() and model.last < pd.Timestamp(
        context["origin"]
    )
    if isinstance(model, C1HierarchicalHybridModel):
        assert len(model.trees) == 11 and model.max_tree_depth == 2
        assert all(a < b < c for a, b, c, _ in model.oof_folds)
    assert gas_srmc(10, 1, 8, 3) == 91


def test_new_station_and_lgc(panels):
    x, future = panels
    model = B1SeasonalModel().fit(x, {})
    f = future[future.fuel == "solar"].assign(model_entity="new", maxavail_mw=200)
    a = model.predict(f, {}).df
    b = model.predict(f.assign(lgc_aud_mwh=55), {}).df
    assert (a.q_neg15 < b.q_neg15).all() and np.allclose(a.offered_mw, 160)


@pytest.mark.parametrize(
    "donor,mode",
    itertools.product(["shared", "independent"], ["none", "uniform", "tiered"]),
)
def test_joint_donors(panels, donor, mode):
    x, future = panels
    m = B2JointDonorAnalogueModel(donor, mode, k=2, max_distance=100).fit(x, {})
    r = m.predict(future, {})
    assert (incremental_mw(r.df) >= 0).all()
    logs = r.metadata["donors"]
    assert r.metadata["fallback_share"] == 0 and len(logs) == (
        1 if donor == "shared" else 5
    )
    assert all(1 <= d["N_eff"] <= 2.001 for d in logs)
    far = future.assign(net_load_mw=1e8)
    r = m.predict(far, {})
    assert r.metadata["fallback_share"] == 1
    pd.testing.assert_frame_equal(
        r.df, B1SeasonalModel().fit(x, {}).predict(far, {}).df
    )


def test_ipf():
    mw = np.array([0.0, 20, 10, 0, 2, 0, 2, 0, 0, 5, 1])
    cap = np.array([0, 20, 50, 90])
    r = ipf_lift(mw, cap, np.random.default_rng(5).random((4, 11)))
    np.testing.assert_allclose(r.mean(0), mw, atol=1e-8)
    assert (r[:, mw == 0] == 0).all() and (r.sum(1) <= cap + 1e-9).all()
    with pytest.raises(ValueError):
        ipf_lift(2 * mw, cap)


def test_retained_ladder(panels):
    x, future = panels
    band = x[x.fuel == "gas"][["calendar_date", "model_entity", "block_id"]].assign(
        price_rrn=36.0, band_mw=80.0
    )
    model = B2JointDonorAnalogueModel(repricing_mode="uniform", max_distance=100).fit(
        x, {"rrn_bands": band}
    )
    r = model.predict(future, {})
    assert r.metadata["exact_ladder_rows"] == 10
    gas = r.df[r.df.fuel == "gas"]
    assert (gas.q_75 == 0).all() and (gas.q_100 == 80).all()


def test_packed_block_adapter(panels):
    x, _ = panels
    h = lift_blocks_to_hours_and_evening_hh(
        BlockStackForecast(x.head(5), "fixture")
    ).hourly_df
    h["intervals"] = 12
    h.loc[0, "intervals"] = 11
    for col in [*Q_COLS, "offered_mw", "maxavail_mw"]:
        h[col + "_u16"] = (h.pop(col) * 2).round().astype("uint16")
    panel = block_panel(h)
    assert (
        len(panel) == 5
        and panel.partial_flag.sum() == 1
        and panel.maxavail_mw.eq(100).all()
    )
    assert len(block_panel(h.iloc[1:])) == 4


def test_water_value_ablation(panels):
    x, future = panels
    f = future[future.fuel == "hydro"].assign(
        cohort_tier="residual", storage_minus_psl=-25
    )
    base = C1Stage1StructuralModel().fit(x, {}).predict(f, {}).df
    challenger = (
        C1Stage1StructuralModel(tas_pool_challenger=True).fit(x, {}).predict(f, {}).df
    )
    assert (challenger.q_100 < base.q_100).all()


def test_nested_lift_and_profiles(panels):
    x, _ = panels
    b = BlockStackForecast(x.head(25), "historical")
    r = lift_blocks_to_hours_and_evening_hh(b)
    assert (
        isinstance(r, HourlyStackForecast)
        and len(r.hourly_df) == 120
        and len(r.evening_hh_df) == 60
    )
    h = r.hourly_df
    lib = DiurnalLibrary().fit(
        pd.concat(
            [h, h.assign(hour_start=h.hour_start + pd.Timedelta(days=5), q_0=-1)]
        ),
        r.evening_hh_df,
        "2024-08-02",
    )
    profile = lib.profiles(h.assign(model_entity="new"), "hour_start")
    np.testing.assert_allclose(profile, incremental_mw(h), rtol=1e-6)
    cap = h.copy()
    cap["maxavail_mw"] = np.where(cap.hour_start.dt.hour == 0, 40, 100)
    z = lift_blocks_to_hours_and_evening_hh(b, cap, diurnal_library=lib)
    assert z.reconciliation_audit["max_block_mean_error_mw"] < 1e-8
    assert (z.hourly_df.offered_mw <= z.hourly_df.maxavail_mw).all()
    pair = z.evening_hh_df.groupby(
        ["model_entity", z.evening_hh_df.evening_hh_start.dt.floor("h")]
    )[Q_COLS].mean()
    target = z.hourly_df[z.hourly_df.hour_start.dt.hour.between(15, 20)]
    np.testing.assert_allclose(pair.to_numpy(), target[Q_COLS].to_numpy(), atol=1e-8)
    limited = r.evening_hh_df.copy()
    limited.loc[limited.evening_hh_start.dt.hour.eq(16), "maxavail_mw"] = 20.0
    nested = lift_blocks_to_hours_and_evening_hh(b, h, limited)
    assert nested.reconciliation_audit["max_block_mean_error_mw"] < 1e-8
    assert (
        nested.hourly_df.loc[
            nested.hourly_df.hour_start.dt.hour.eq(16), "offered_mw"
        ].max()
        <= 20.0 + 1e-8
    )


def test_error_blocks(panels):
    x, _ = panels
    err = conditional_errors(
        x, x.assign(train_end=pd.Timestamp("2024-07-01"), mode="A")
    )
    result = sample_error_blocks(
        err, pd.date_range("2025-01-01", periods=6), "2024-10-01"
    )
    assert (
        len(result) == 150
        and result.groupby("calendar_date").donor_date.nunique().max() == 1
    )
    assert result.donor_date.iloc[50] - result.donor_date.iloc[0] == pd.Timedelta(
        days=2
    )
    np.testing.assert_allclose(apply_errors(np.ones((150, 11)), result), 1 / 11)
    with pytest.raises(ValueError):
        conditional_errors(x, x.assign(mode="B"))


def test_folds_and_variance():
    folds = list(rolling_folds())
    assert len(folds) == 16 and sum(f.diagnostic for f in folds) == 4
    assert len(list(rolling_folds(stage_b=True))) == 24
    assert all(
        (f.test_start - f.origin).days == f.lead_days and f.test_end.year <= 2026
        for f in folds
    )
    assert variance_split(1, 5)["complexity_cap"]
    assert not variance_split(1, 4)["complexity_cap"]
    assert not variance_split(1, 6, 1)["complexity_cap"]


@pytest.mark.parametrize("product", ["mt_pasa", "fuel", "lgc", "corporate", "mlf"])
def test_leakage(product):
    x = pd.DataFrame(
        {
            product + "_issued_at": ["2024-01-01"],
            product + "_received_at": ["2024-01-02"],
            "apc_flag": [True],
        }
    )
    assert audit_leakage(x, "2024-02-01")["apc_rows"] == 1
    with pytest.raises(ValueError):
        audit_leakage(x, "2024-01-02")
    with pytest.raises(ValueError):
        audit_leakage(x.assign(rrp=100), "2024-02-01")


def test_scores(panels):
    x, _ = panels
    r = lift_blocks_to_hours_and_evening_hh(BlockStackForecast(x.head(5), "test"))
    h = r.hourly_df.assign(coupled_margin_300=2000.0, vre_mw_lgc_pegged=0.0)
    h.loc[16, "coupled_margin_300"] = 0
    b = r.evening_hh_df.assign(coupled_margin_300=1000.0)
    b.loc[1, "coupled_margin_300"] = -1
    f = h.copy()
    f.loc[16, "q_0"] += 5
    paths = pd.concat([b, b.assign(path_id=1, coupled_margin_300=100)])
    score = scorecard(h, f, b, paths)
    assert len(score["point"]) == 10 and len(score["distribution"]) == 10
    e = score["point"].iloc[0]
    assert [e.mae_mw, e.normalized_mae, e.weighted_mae_mw] == pytest.approx(
        [1, 0.01, 10 / 6]
    )
    assert score["events"]["brier"] == 0.25 and score["events"]["count_bias"] == -0.5
    assert score["lgc_mae_mw"] == 0 and crps(1, [0, 2]) == 0.5
    ci = paired_quarter_bootstrap([1, 3, 4], [2, 4, 5], [1, 1, 2])
    assert ci["lower"] == ci["upper"] == -1
    with pytest.raises(ValueError):
        scorecard(h, f, b, paths.iloc[1:])
