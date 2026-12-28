"""Exact paired-seed attribution of evening MW and tight days at all risk prices."""

from math import comb
import numpy as np
from bidstack.contracts.assumptions import AssumptionPackV2, as_v2

from .engine import (
    Draws,
    Fleet,
    ScenarioInputs,
    _dispatch_setting,
    as_pack,
    encode,
    fuel_inputs,
    resolve_predictor,
    BaselineFleetPredictor,
)

PILLARS = {
    "fuel_lgc": ("fuel",),
    "outages_fleet": ("outages", "vre", "fleet"),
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
    if not np.isfinite(error) or error >= 1e-9:
        raise ArithmeticError("Shapley contributions failed efficiency check")
    return dict(
        reference=values[0].tolist(),
        scenario=values[-1].tolist(),
        delta=delta.tolist(),
        contributions={k: v.tolist() for k, v in contributions.items()},
        max_error=error,
        subsets=values.tolist(),
    )


def exact_shapley(
    reference,
    scenario,
    *,
    seed,
    n_paths=200,
    predictor=None,
    include_lp_dispatch: bool = False,
):
    """Rows index $100/$150/$300, columns follow canonical NEM region order.

    Commissioning and VRE capacity factors travel with fleet assumptions.
    Cache common inputs and identical coalitions, without subsampling days or paths.
    False attributes local Q_screen minus demand. True matches the legacy
    coupled instantaneous screen. Attribution never runs a storage policy.
    """
    ref, case = as_pack(reference), as_pack(scenario)
    if ref.quarter != case.quarter:
        raise ValueError("paired forecasts must cover the same quarter")
    if isinstance(ref, AssumptionPackV2) or isinstance(case, AssumptionPackV2):
        ref, case = as_v2(ref), as_v2(case)
    for pack in (ref, case):
        _dispatch_setting(pack, include_lp_dispatch)
    predictor = resolve_predictor(predictor)
    shared = Draws(ref, n_paths, seed)
    values = np.empty((32, 2, 3, 5))
    seen = {}
    for fleet in (0, 2):
        pack = case if fleet else ref
        draws = shared
        if fleet and getattr(ref, "fleet", None) != getattr(case, "fleet", None):
            draws = shared.with_fleet(case)
        available = None
        for weather in (0, 4):
            inputs = None
            for fuel in (0, 1):
                for priors in (0, 16):
                    model = None
                    local_counts = None
                    for network in (0, 8):
                        mask = fleet | weather | fuel | priors | network
                        hybrid = ref.model_copy(
                            update={
                                key: getattr(case, key)
                                for i, fields in enumerate(PILLARS.values())
                                if mask & (1 << i)
                                for key in fields
                                if hasattr(case, key)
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
                        inputs.fuel = fuel_inputs(hybrid, draws.days)
                        if model is None or (
                            type(predictor) is not BaselineFleetPredictor
                            and model.trained is None
                        ):
                            model = Fleet(
                                inputs,
                                hybrid,
                                predictor,
                                include_lp_dispatch=include_lp_dispatch,
                            )
                            supply = model.evening_supply()
                            depth = supply.mean(axis=(1, 2)).mean(axis=0)
                            local_counts = None
                        values[mask, 0] = depth
                        # Only reuse counts while the exact same model, supply and
                        # requirement are in scope. Custom predictors may refit
                        # for the second network, and coupled screens use limits.
                        if local_counts is None:
                            counts = model.screen(hybrid, supply, counts_only=True)
                            if not include_lp_dispatch:
                                local_counts = counts
                        else:
                            draws.slot_limits(hybrid)  # Still validate inherited bounds.
                            counts = local_counts
                        values[mask, 1] = counts
                        seen[key] = mask
    return dict(
        seed=seed,
        n_paths=n_paths,
        lp_dispatch_enabled=include_lp_dispatch,
        margin_mode="coupled" if include_lp_dispatch else "algebraic",
        subset_count=len(values),
        pillars=list(PILLARS),
        mean_depth_mw=_attribute(values[:, 0]),
        tight_days=_attribute(values[:, 1]),
    )
