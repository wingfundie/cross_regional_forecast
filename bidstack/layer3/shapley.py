"""Exact paired-seed attribution of evening MW and tight days at all risk prices."""

from math import comb
import numpy as np

from .engine import (
    Draws,
    Fleet,
    ScenarioInputs,
    as_pack,
    encode,
    resolve_predictor,
    BaselineFleetPredictor,
)

PILLARS = {
    "fuel_lgc": ("fuel",),
    "outages_fleet": ("outages", "vre"),
    "weather_demand": ("weather",),
    "nos_limits": ("network",),
    "hydro_portfolio_priors": ("priors",),
}


def _attribute(values):
    delta = values[-1] - values[0]
    contributions = {}
    for i, name in enumerate(PILLARS):
        bit = 1 << i
        contributions[name] = sum(
            (values[s | bit] - values[s]) / (5 * comb(4, s.bit_count()))
            for s in range(32)
            if not s & bit
        )
    error = float(np.max(abs(sum(contributions.values()) - delta)))
    if not np.isfinite(error) or error >= 1e-6:
        raise ArithmeticError("Shapley contributions failed efficiency check")
    return dict(
        reference=values[0].tolist(),
        scenario=values[-1].tolist(),
        delta=delta.tolist(),
        contributions={k: v.tolist() for k, v in contributions.items()},
        max_error=error,
        subsets=values.tolist(),
    )


def exact_shapley(reference, scenario, *, seed, n_paths=200, predictor=None):
    """Rows index $100/$150/$300, columns follow canonical NEM region order.

    Commissioning and VRE capacity factors travel with fleet assumptions.
    Cache common inputs and identical coalitions, without subsampling days or paths.
    """
    predictor = resolve_predictor(predictor)
    ref, case = as_pack(reference), as_pack(scenario)
    if ref.quarter != case.quarter:
        raise ValueError("paired forecasts must cover the same quarter")
    draws = Draws(ref, n_paths, seed)
    values = np.empty((32, 2, 3, 5))
    seen = {}
    for fleet in (0, 2):
        pack = (
            ref.model_copy(update={"vre": case.vre, "outages": case.outages})
            if fleet
            else ref
        )
        available = None
        for weather in (0, 4):
            inputs = None
            for fuel in (0, 1):
                for priors in (0, 16):
                    model = None
                    for network in (0, 8):
                        mask = fleet | weather | fuel | priors | network
                        hybrid = ref.model_copy(
                            update={
                                key: getattr(case, key)
                                for i, fields in enumerate(PILLARS.values())
                                if mask & (1 << i)
                                for key in fields
                            }
                        )
                        key = encode(hybrid.model_dump())
                        if key in seen:
                            values[mask] = values[seen[key]]
                            continue
                        if available is None:
                            available = draws.availability(pack)
                        if inputs is None:
                            inputs = ScenarioInputs(draws, hybrid, available)
                        if (
                            model is None
                            or type(predictor) is not BaselineFleetPredictor
                        ):
                            model = Fleet(inputs, hybrid, predictor)
                            supply = model.evening_supply()
                            depth = supply.mean(axis=(1, 2)).mean(axis=0)
                        values[mask, 0] = depth
                        values[mask, 1] = model.screen(hybrid, supply, counts_only=True)
                        seen[key] = mask
    return dict(
        seed=seed,
        n_paths=n_paths,
        subset_count=len(values),
        pillars=list(PILLARS),
        mean_depth_mw=_attribute(values[:, 0]),
        tight_days=_attribute(values[:, 1]),
    )
