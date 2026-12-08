import pytest

from nemic.congestion.replay import _audit, _outage_preset, _scenario, _solve


def _unit(uid, region, initial, offer):
    return dict(duid=uid, region=region, observed_mw=initial, min_mw=0, max_mw=100,
                availability_mw=100, storage_mwh=None, max_storage_mwh=None,
                import_efficiency=1, export_efficiency=1, bands=[[1, 100, offer]])


@pytest.fixture
def case():
    return dict(observed_prices={"NSW1": 40, "SA1": 100}, units=[
        _unit("A", "NSW1", 60, 40), _unit("B", "SA1", 40, 100)],
        links=[dict(ic="test", source="NSW1", sink="SA1", observed_mw=60, lower=-100,
                    upper=100, fixed=False, loss_share=.5, loss_lower=-100, segments=[[100, 0]])],
        constraints=[dict(id="test_cap", sense="LE", factors={"test": 1}, slack=0, allowed_violation=0)])


def test_prices_are_recleared_and_availability_is_optional(case):
    base = _solve(case, [])
    assert base["flows"]["test"] == pytest.approx(60, abs=.01)
    assert base["prices"] == {"NSW1": 40, "SA1": 100}
    assert _audit(case, base)["gate_pass"]
    unused = _solve(case, [dict(duid="B", mode="availability", mw=80)])
    assert unused["dispatch"]["B"] == pytest.approx(40, abs=.01)
    fixed = _solve(case, [dict(duid="B", mode="fixed_output", mw=50)])
    assert fixed["flows"]["test"] == pytest.approx(50)
    reduced = _solve(case, [dict(duid="A", mode="availability", mw=40)])
    assert reduced["flows"]["test"] == pytest.approx(40)
    assert reduced["prices"]["NSW1"] == pytest.approx(100)


def test_optional_pec_link_couples_both_balances(case):
    base = _solve(case, [])
    result = _solve(case, [], 30)
    assert result["flows"]["NSW1-SA1"] == pytest.approx(30)
    assert result["dispatch"]["B"] == pytest.approx(10, abs=.01)
    assert _scenario(case, base, result, [], 30, False)["status"] == "exploratory_baseline_failed"


def test_signed_storage_and_energy_controls(case):
    battery = _unit("battery", "SA1", 0, 25)
    battery.update(min_mw=-100, storage_mwh=4, max_storage_mwh=10,
                   export_efficiency=.9, import_efficiency=.8)
    battery["bands"].append([-1, 100, 1])
    case["units"].append(battery)
    assert _solve(case, [])["dispatch"]["battery"] == 0
    result = _solve(case, [dict(duid="battery", mode="fixed_output", mw=-10, storage_mwh=2)])
    assert result["dispatch"]["battery"] == pytest.approx(-10)
    for control in [dict(duid="battery", mode="fixed_output", mw=12, storage_mwh=1),
                    dict(duid="battery", mode="fixed_output", mw=-10, storage_mwh=10),
                    dict(duid="B", mode="availability", mw=100, storage_mwh=2)]:
        with pytest.raises(ValueError):
            _solve(case, [control])


def test_negative_offers_cannot_create_extra_interconnector_losses(case):
    case["units"][0]["bands"] = [[1, 100, -100]]
    case["units"][1]["bands"] = [[1, 100, -80]]
    case["links"][0]["segments"] = [[-50, -.3], [0, -.1], [50, .1], [100, .3]]
    base = _solve(case, [])
    assert base["max_loss_curve_error_mw"] < 1e-5
    flow = base["flows"]["test"]
    losses = .1 * min(abs(flow), 50) + .3 * max(abs(flow) - 50, 0)
    initial_losses = .1 * 50 + .3 * 10
    assert sum(base["dispatch"].values()) - losses == pytest.approx(100 - initial_losses)


def test_outage_release_changes_only_the_identified_bound(case):
    case["constraints"].append(dict(id="other_limit", sense="LE", factors={"test": 1}, slack=15, allowed_violation=0))
    case["outage_bound"] = {"family": "example", "equation": "test_cap", "affected_duids": ["A", "B"]}
    base = _solve(case, [])
    row = _outage_preset(case, base)
    assert row["flows"]["test"] == pytest.approx(75, abs=.01)
    assert row["released"] == ["test_cap"]
    assert row["newly_binding"] == ["other_limit"]
    assert row["affected_dispatch_mw"]["B"]["released"] == pytest.approx(25, abs=.01)
    assert len(case["constraints"]) == 2
