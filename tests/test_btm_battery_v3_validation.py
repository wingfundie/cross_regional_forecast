"""Separation of simulation, demand inference, selection and calibration."""

from __future__ import annotations
import numpy as np
import pandas as pd
import pytest
from btm_battery_v3.jobs import config
from btm_battery_v3.storage import REGIONS, key
from btm_battery_v3.vintages import STEP, ARCHIVE, Selection
from btm_battery_v3.protocol import assign_partitions, SPLITS, bands, METHODS, BATTERY
from btm_battery_v3.correction import (
    fit_region,
    apply_region,
    with_initial,
    features,
    radius,
    tune_alert,
)
from btm_battery_v3.metrics import (
    paired_gain,
    episodes,
    score_episodes,
    event_scores,
    statistics,
    decide,
    peak_and_ramp,
)
from btm_battery_v3.walkforward import (
    timeline,
    eligible,
    observation_paths,
    simulate_paths,
)
from btm_battery_v3.fleet import Stock


def sample():
    cfg = config()
    rng = np.random.default_rng(47)
    t = pd.DatetimeIndex(
        np.concatenate(
            [
                pd.date_range(x, periods=20, freq="12h").to_numpy()
                for x in (
                    "2026-02-01",
                    "2026-04-01",
                    "2026-06-01",
                    "2026-07-01",
                    "2026-08-01",
                )
            ]
        )
    )
    when = timeline(t, 12)
    n = len(when)
    y = rng.normal(1000, 125, n)
    d = pd.DataFrame(
        dict(
            origin=t.repeat(12),
            delivery_end=when,
            lead=np.tile(np.arange(1, 13), len(t)),
            partition=assign_partitions(t, cfg).repeat(12),
            aemo=y + 10.0 + rng.normal(0, 10, n),
            temperature=rng.uniform(0, 35, n),
            price=rng.uniform(-100, 310, n),
            rooftop=rng.uniform(0, 120, n),
            truth=y,
            persistence=np.repeat(rng.normal(1000, 130, len(t)), 12),
            yesterday=y + rng.normal(0, 100, n),
            week=y + rng.normal(0, 140, n),
            price_actual=rng.uniform(-100, 310, n),
        )
    )
    for m in BATTERY:
        d[m + "_demand_reduction_mw"] = rng.uniform(-75, 75, n)
    return d, cfg


def test_split_uses_last_delivery_and_excludes_boundary_crossers():
    cfg = config()
    for day in ["2026-04-01", "2026-06-01", "2026-07-01", "2026-08-01"]:
        a = pd.Timestamp(day)
        labels = assign_partitions([a - 13 * STEP, a - 12 * STEP, a - STEP, a], cfg)
        assert list(labels[1:3]) == ["buffer", "buffer"]
        assert labels[0] in SPLITS and labels[3] in SPLITS and labels[0] != labels[3]
    assert bands(np.array([1, 2, 3, 6, 7, 12])).tolist() == [
        "01-02",
        "01-02",
        "03-06",
        "03-06",
        "07-12",
        "07-12",
    ]
    with pytest.raises(ValueError):
        bands(np.array([0]))
    cfg["lead_bands"] = [[1, 3], [5, 12]]
    with pytest.raises(ValueError):
        bands(np.array([2]), cfg)


def test_holdout_and_outcome_mutations_do_not_change_bundle_or_forecast():
    d, cfg = sample()
    before = fit_region(d, cfg)
    changed = d.copy()
    changed.loc[d.partition == "evaluation", "truth"] += 1e5
    changed["price_actual"] = -1e5
    after = fit_region(changed, cfg)
    assert key(before) == key(after)
    test = d.loc[d.partition == "evaluation"]
    same = apply_region(test.drop(columns=["truth", "price_actual"]), before, cfg)
    altered = apply_region(changed[d.partition == "evaluation"], after, cfg)
    np.testing.assert_allclose(same[list(METHODS)], altered[list(METHODS)])
    for name in BATTERY:
        assert not np.allclose(
            same[name], same.aemo - same[name + "_demand_reduction_mw"]
        )
    for band, entry in before.items():
        assert entry["models"]["control"]["spec"]["n"] == entry["sizes"]["train"]
        assert entry["candidate"] in BATTERY
    with pytest.raises(ValueError):
        with_initial(test.iloc[:-1], cfg)


def test_calibration_and_alert_cannot_change_selection_coefficients():
    d, cfg = sample()
    b = fit_region(d, cfg)
    d.loc[d.partition.isin(["calibration", "alert"]), "truth"] *= 4
    e = fit_region(d, cfg)
    for group in b:
        assert e[group]["candidate"] == b[group]["candidate"]
        for method in METHODS:
            left = b[group]["models"][method]
            right = e[group]["models"][method]
            assert (
                left["spec"] == right["spec"]
                and left["selection_mae"] == right["selection_mae"]
            )
            assert left["radius"] != right["radius"]


def test_controls_no_battery_or_realised_price():
    d, cfg = sample()
    q = with_initial(d, cfg)
    x = features(q, "control")
    for m in BATTERY:
        assert features(q, m).iloc[:, : x.shape[1]].equals(x)
    q["truth"] = 0.0
    q["price_actual"] = np.inf
    q["vpp_demand_reduction_mw"] = 0
    pd.testing.assert_frame_equal(x, features(q, "control"))


def test_conformal_rank_and_untunable_alert():
    assert radius(np.arange(1, 10), 0.8) == 8
    with pytest.raises(ValueError):
        radius([1, 2], 0.9)
    with pytest.raises(ValueError):
        radius([np.nan, 1, 1, 1, 1], 0.8)
    assert not tune_alert(np.ones(5), np.zeros(5), 10.0, 1.0, 0.1)["tuned"]


def test_day_bootstrap_is_paired_deterministic_and_negative_gate_blocks():
    d, cfg = sample()
    b = fit_region(d, cfg)
    p = apply_region(d[d.partition == "evaluation"], b, cfg)
    q = p.loc[p.band == "01-02"].copy()
    selected = b["01-02"]
    ref = selected["baseline"]
    cand = selected["candidate"]
    q[cand] = q.truth + 200.0
    scores = [statistics(q, m) for m in METHODS]
    gains = paired_gain(q, ref, cand, cfg)
    assert gains == paired_gain(q, ref, cand, cfg)
    gates = decide(scores, selected, gains, 0.999, cfg)
    assert "gain" in gates["failed_checks"] and not gates["promoted"]
    assert gates["retained"] == "aemo"
    perfect = peak_and_ramp(p, "truth")
    assert (
        perfect["peak_timing_mae_minutes"] == 0
        and perfect["half_hour_ramp_mae_mw"] == 0
    )


def test_even_statistical_success_does_not_qualify_archive_for_live_use():
    _, cfg = sample()
    scores = [
        dict(
            method=m,
            mae_mw=60.0 if m == "passive" else 100.0,
            peak_mae_mw=120.0,
            coverage=0.8,
            width_mw=200.0,
            days=90,
            rows=9000,
            recall=0.75,
            false_positive_rate=0.10,
        )
        for m in METHODS
    ]
    g = decide(
        scores,
        dict(baseline="aemo", candidate="passive"),
        dict(
            reference="aemo",
            challenger="passive",
            gain=0.4,
            gain_low=0.25,
            gain_high=0.55,
        ),
        1.0,
        cfg,
    )
    assert g["proxy_statistical_pass"] and not g["promoted"]


def test_distinct_episodes_cannot_earn_more_than_one_hit_for_one_alarm():
    t = pd.date_range("2026-08-01", periods=8, freq=STEP)
    actual = [0, 1, 1, 0, 1, 1, 0, 0]
    alarm = [0, 0, 1, 1, 1, 1, 0, 1]
    s = score_episodes(t, actual, alarm)
    assert (
        s["matched_episodes"] == 1
        and s["false_episodes"] == 1
        and s["onset_mae_min"] == 30
    )
    assert len(episodes(t.delete(3), np.ones(7))) == 2
    assert event_scores(actual, alarm)["false_alerts"] == 2
    assert np.isnan(event_scores([0, 0], [0, 0])["recall"])


def fake_sources():
    # Compress each of the five phases into the small synthetic dataset.
    cfg = config()
    h = cfg["historical"]
    h.update(
        history_start="2025-12-04",
        first_origin="2025-12-15",
        train_end_exclusive="2025-12-15 08:00",
        selection_end_exclusive="2025-12-15 16:00",
        calibration_end_exclusive="2025-12-16 00:00",
        alert_tuning_end_exclusive="2025-12-16 08:00",
        last_target="2025-12-16 23:30",
    )
    t = pd.date_range(
        h["history_start"], pd.Timestamp(h["last_target"]) - 12 * STEP, freq=STEP
    )
    obs_t = pd.date_range("2025-11-24", h["last_target"], freq=STEP)
    obs = pd.DataFrame(900.0, index=obs_t, columns=REGIONS)
    obs["issued"] = obs_t + pd.Timedelta(minutes=2)
    books = {}
    for k, level in dict(pd=80.0, weather=20.0, pv=150.0, demand=903.0).items():
        books[k] = Selection(
            t,
            np.full((len(t), 12, 5), level),
            pd.DataFrame({"run_id": ["R"] * len(t)}),
            ARCHIVE,
        )
    return cfg, books, obs


def test_missing_measurement_and_late_persistence_removed_as_paths():
    cfg, b, obs = fake_sources()
    t = b["pd"].origins
    obs.loc[t[-1] - STEP, "issued"] = t[-1] + STEP
    obs.loc[t[-4] + STEP, "SA1"] = np.nan
    _, ok = observation_paths(obs, t, 12, 5)
    assert not ok["persistence"][-1] and not ok["truth"][-4]
    b["pd"].index.loc[len(t) - 7, "run_id"] = None
    _, _, f = eligible(b, obs, cfg)
    assert not f.pd_state.iloc[-5] and not f.matched.iloc[-7]


def test_bulk_simulation_keeps_one_path_per_origin_and_ignores_future_actuals(
    monkeypatch,
):
    from btm_battery_v3 import walkforward as w

    cfg, b, obs = fake_sources()
    pos, refs, flags = eligible(b, obs, cfg)
    t = pd.date_range(
        cfg["historical"]["history_start"], cfg["historical"]["last_target"], freq=STEP
    )
    actual = pd.DataFrame(
        dict(rrp=40.0, rooftop=110.0, temp_c=24.0, n_5min_obs=6), index=t
    )
    monkeypatch.setattr(w, "historical_inputs", lambda region: actual)
    stock = Stock(
        "NSW1",
        pd.Timestamp("2025-06-30"),
        np.array(
            [[1000.0, 19.0, 6.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
        ),
        2000.0,
        0.20,
    )
    monkeypatch.setattr(w, "stocks_from_v2", lambda region: [stock])
    baseline, audit = simulate_paths("NSW1", b, obs, pos[:3], refs, flags, cfg, chunk=2)
    actual.loc[baseline.origin.min() - STEP :, ["temp_c", "rrp", "rooftop"]] = [
        51.0,
        5000.0,
        1800.0,
    ]
    obs.loc[baseline.origin.min() :, "NSW1"] = 3000.0
    changed, _ = simulate_paths("NSW1", b, obs, pos[:1], refs, flags, cfg, chunk=1)
    assert (
        len(baseline) == 36
        and len(audit) == 8
        and (baseline.lead.iloc[:12] == np.arange(1, 13)).all()
    )
    for m in BATTERY:
        np.testing.assert_array_equal(
            baseline[m + "_demand_reduction_mw"][:12],
            changed[m + "_demand_reduction_mw"],
        )
    assert not np.array_equal(baseline.truth[:12], changed.truth)
