"""Scenario fuel anchors and portfolio shrinkage. Prices are AUD per MWh."""

from functools import lru_cache
import numpy as np
import pandas as pd
from bidstack.config import CONFIG_DIR, RRN_PRICE_KNOTS
from .benchmarks import B1SeasonalModel, lookup, summarize, W, forecast, vre_weights
from .contracts import normalize, BlockStackForecast


@lru_cache(None)
def coal_priors():
    # The first regime is the existing regime. Do not apply future Stanwell terms.
    p = pd.read_csv(CONFIG_DIR / "coal_priors.csv")
    return (
        p.drop_duplicates("station")
        .set_index("station")
        .export_beta_prior_center.to_dict()
    )


def gas_srmc(hub_gas, transport=0.0, heat_rate=11.5, vom=0.0):
    return (np.asarray(hub_gas) + transport) * heat_rate + vom


def fuel_shift(x, ref, hydro=False):
    """SRMC changes relative to the selected donor or seasonal fuel vintage."""
    delta = np.zeros(len(x))
    if "gas_aud_gj" in x:
        cc = x.station.isin(["DDPS1", "TVCCPS", "NPPPPS", "OSBORNE", "TALLAWAR"])
        if "technology" in x:
            cc = x.technology.eq("CCGT")
        default_hr = pd.Series(np.where(cc, 8.0, 11.5), index=x.index)
        hr = x.get("heat_rate", default_hr).fillna(default_hr)
        transit = x.get("transport", pd.Series(0.0, index=x.index)).fillna(0.0)
        vom = x.get("vom", pd.Series(0.0, index=x.index)).fillna(0.0)
        gas = gas_srmc(x.gas_aud_gj, transit, hr, vom) - gas_srmc(
            ref.gas_aud_gj,
            ref.transport.fillna(transit),
            ref.heat_rate.fillna(hr),
            ref.vom.fillna(vom),
        )
        delta += np.where(x.fuel == "gas", gas, 0)
    if "coal_aud_t" in x:
        beta = x.station.map(coal_priors()).fillna(0)
        if "export_beta" in x:
            beta = x.export_beta.fillna(beta)
        cost = (x.coal_aud_t - ref.coal_aud_t) * beta * x.get("coal_t_mwh", 0.4)
        delta += np.where(x.fuel.str.endswith("coal"), cost, 0)
    if hydro and "storage_minus_psl" in x:
        water = (ref.storage_minus_psl - x.storage_minus_psl) * x.get(
            "water_value_per_pct", 1.0
        )
        delta += np.where((x.fuel == "hydro") & (x.region_id == "TAS1"), water, 0)
    return np.nan_to_num(delta, nan=0.0)


def reprice(w, shift, mode):
    """Conservative linear interpolation across knot representatives including a tail proxy."""
    w = normalize(w)
    if mode == "none":
        return w
    prices = np.array([*RRN_PRICE_KNOTS, 1500.0])
    factors = (
        np.array([0, 0, 0.1, 0.2, 0.7, 1, 1, 1, 0.5, 0.1, 0])
        if mode == "tiered"
        else np.ones(11)
    )
    y = prices + np.asarray(shift)[:, None] * factors
    hi = np.searchsorted(prices, y).clip(1, 10)
    lo = hi - 1
    prop = ((y - prices[lo]) / (prices[hi] - prices[lo])).clip(0, 1)
    result = np.zeros_like(w)
    rows = np.arange(len(w))[:, None]
    np.add.at(result, (rows, lo), w * (1 - prop))
    np.add.at(result, (rows, hi), w * prop)
    return result


class C1Stage1StructuralModel(B1SeasonalModel):
    def __init__(self, prior_strength=15, feature_stage=2, tas_pool_challenger=False):
        if prior_strength < 0 or feature_stage not in range(1, 5):
            raise ValueError("invalid shrinkage or ablation")
        self.prior_strength = prior_strength
        self.feature_stage = feature_stage
        self.tas_pool_challenger = tas_pool_challenger

    def fit(self, train_panel, context):
        super().fit(train_panel, context)
        self.parent_keys = [
            "portfolio_resolved",
            "fuel",
            "region_id",
            "block_id",
            "day_type",
            "season",
        ]
        self.parent = summarize(self.history, self.parent_keys)
        return self

    def predict(self, scenario_block_inputs, context) -> BlockStackForecast:
        x = self._scenario(scenario_block_inputs, context)
        ref = self._reference(x)
        parent = lookup(self.parent, x, self.parent_keys)
        flag = x.cohort_tier.eq("flagship").to_numpy()
        blend = (
            (self.prior_strength / (ref.support + self.prior_strength))
            .where(flag & parent.frac.notna(), 0)
            .to_numpy()
        )
        w = normalize(ref[W].fillna(0))
        parent_w = normalize(parent[W].fillna(ref[W]).fillna(0))
        w = w + (parent_w - w) * blend[:, None]
        frac = ref.frac + blend * (parent.frac.fillna(ref.frac) - ref.frac)
        shift = fuel_shift(x, ref, self.feature_stage >= 2)
        if self.feature_stage >= 3 and "residual_mw" in x:
            frac += np.where(
                flag, (x.residual_mw / x.maxavail_mw.replace(0, np.nan)).fillna(0), 0
            )
        if self.feature_stage >= 4:
            shift += (
                x.portfolio_resolved.map(context.get("corporate_repricing_aud_mwh", {}))
                .fillna(0)
                .to_numpy()
            )
        w[flag] = reprice(w[flag], shift[flag], "tiered")
        # The locked roster pools Tasmania's hydro fleet. Keep B1 as the
        # default route and expose the water-value sensitivity separately.
        if self.tas_pool_challenger and self.feature_stage >= 2:
            tas = (~flag) & (x.region_id == "TAS1") & (x.fuel == "hydro")
            w[tas] = reprice(w[tas], fuel_shift(x, ref, True)[tas], "tiered")
        return forecast(
            x,
            frac,
            vre_weights(x, ref, w),
            "C1_stage1",
            {"feature_stage": self.feature_stage, "n_flagship": int(flag.sum())},
        )
