"""No synthetic observation is used as evidence in the actual campaign."""

import numpy as np
import pandas as pd
import pytest

from btm_battery_v3.telemetry import assess, observations
from btm_battery_v3.vintages import STEP
from btm_battery_v3.sensitivities import sample
from btm_battery_v3.diagnostics import pooled_studies
from btm_battery_v3.storage import REGIONS


def fixture():
    t = pd.date_range("2026-10-02 17:30", periods=6, freq=STEP)
    y = np.array([0.0, 10.0, 3.0, 1.0, 0.0, 0.0])
    pred = pd.DataFrame(
        dict(
            region="NSW1",
            origin=t - STEP,
            delivery_end=t,
            lead=1,
            detail_vpp_net_mw=y,
            detail_vpp_mw=20.0,
            detail_fleet_mw=150.0,
            detail_vpp_discharge_mw=y,
            detail_vpp_soc_start_frac=0.45,
            single_net_mw=y + 1,
            passive_net_mw=y + 2,
            tariff_net_mw=y + 3,
            vpp_net_mw=y + 4,
        )
    )
    raw = pd.DataFrame(
        dict(
            delivery_end=t,
            region="NSW1",
            source="aggregate fixture",
            scope="enrolled_vpp",
            received=t + STEP,
            net_mw=y,
            rated_mw=20.0,
            sites=3000,
            dispatch_confirmed=[0, 1, 1, 0, 0, 0],
            opening_soc_frac=0.5,
        )
    )
    return pred, raw


def test_independent_vpp_dispatch_label_and_ac_power():
    pred, raw = fixture()
    observed = observations(raw, raw.received.max())
    rows, events = assess(pred, observed)
    assert rows.mae_mw.item() == 0.0 and rows.soc_mae.item() == pytest.approx(0.05)
    assert events.recall.item() == 0.5 and events.precision.item() == 1.0
    assert events.duration_mae_min.item() == 30
    assert len(observations(raw, raw.received.iloc[1])) == 2


def test_sample_never_scaled_to_regional_mw():
    pred, raw = fixture()
    q = raw.assign(scope="fleet_sample", net_mw=raw.net_mw * 0.5, rated_mw=10.0)
    scores, event = assess(pred, observations(q, q.received.max()))
    assert "mae_mw" not in scores and len(scores) == 4 and "per_unit_mae" in scores
    assert event.empty and scores.sample_only.all()


@pytest.mark.parametrize(
    "bad",
    [
        dict(rated_mw=0),
        dict(sites=0.5),
        dict(scope="unclear"),
        dict(opening_soc_frac=1.2),
        dict(source=""),
        dict(net_mw=60.0),
    ],
)
def test_reject_unusable_telemetry(bad):
    _, raw = fixture()
    with pytest.raises(ValueError):
        observations(raw.assign(**bad), raw.received.max())


def test_outcome_blind_case_sampling():
    t = pd.date_range("2026-08-02", periods=200, freq=STEP)
    q = pd.DataFrame(
        dict(origin=t, partition="evaluation", price=80.0, truth=np.arange(len(t)))
    )
    q.loc[32, "price"] = 500.0
    before, uniform = sample(q)
    assert t[32] in before and t[32] not in uniform
    q.truth = 5000.0
    assert before.equals(sample(q)[0])


def test_household_weights_and_reference_populations_remain_distinct():
    g = pd.DataFrame(
        [
            dict(
                study=quarter,
                model="passive",
                region=r,
                proxy_units=n,
                signed_gap_kw=k,
                no_battery_signed_kw=1.0,
                imports_only_gap_kw=0.5,
                reference_kw=0.7 if quarter == "Q2" and r != "TAS1" else np.nan,
            )
            for quarter in ["Q2", "Q3"]
            for r, k, n in zip(REGIONS, [1.0, 0.0, 0.0, 0.0, 0.0], [6, 1, 1, 1, 1])
        ]
    )
    out = pooled_studies(g)
    assert out.regional_figures.tolist() == [4, 0]
    assert out.weighted_gap_kw.tolist() == [0.6, 0.6]
    assert out.reference_percent.tolist() == [73, 74]
