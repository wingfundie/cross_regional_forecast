"""Availability-scaled seasonal and persistence references on identical scenarios."""

import numpy as np
import pandas as pd
from bidstack.ingest.transform import project_vre_regimes_to_knots
from .contracts import (
    BlockStackForecast,
    ID_COLS,
    Q_COLS,
    decode_panel,
    incremental_mw,
    nem_time,
    nem_series,
    normalize,
    weights_to_cumulative_curves,
    VRE_REGIME_COLS,
)

W = [f"w{i}" for i in range(11)]
R = ["s_deep", "s_sub_lgc", "s_LGC", "s_zero", "s_pos"]
DRIVERS = [
    "gas_aud_gj",
    "coal_aud_t",
    "storage_minus_psl",
    "lgc_aud_mwh",
    "transport",
    "vom",
    "heat_rate",
]
VALUES = ["frac", "reference_mw", *W, *R, *DRIVERS, "sigma_lgc", "support"]


def prepare(df):
    x = decode_panel(df).reset_index(drop=True)
    x["calendar_date"] = nem_series(x.calendar_date).dt.normalize()
    if x.calendar_date.isna().any():
        raise ValueError("missing calendar date")
    if "path_id" not in x:
        x["path_id"] = 0
    if "day_type" not in x:
        x["day_type"] = np.where(x.calendar_date.dt.weekday < 5, "weekday", "weekend")
    if "portfolio_resolved" not in x:
        x["portfolio_resolved"] = x.get("portfolio", x.model_entity)
    if "station" not in x:
        x["station"] = x.model_entity.str.split("__").str[1]
    if "lgc_aud_mwh" not in x:
        x["lgc_aud_mwh"] = x.get("lgc_fwd", x.get("lgc_spot_causal", np.nan))
    if "gas_aud_gj" not in x:
        x["gas_aud_gj"] = x.get("hub_gas", np.nan)
    if "coal_aud_t" not in x and {"coal_usd_t", "aud_usd"} <= set(x):
        x["coal_aud_t"] = x.coal_usd_t / x.aud_usd
    if "storage_minus_psl" not in x and {"storage_pct", "psl_pct"} <= set(x):
        x["storage_minus_psl"] = x.storage_pct - x.psl_pct
    x["season"] = x.calendar_date.dt.quarter
    x["year"] = x.calendar_date.dt.year
    return x


def training_rows(train_panel, context):
    x = prepare(train_panel)
    if context.get("origin") is not None:
        x = x[
            x.calendar_date + pd.Timedelta(days=1) <= nem_time(context["origin"])
        ].copy()
    if x.empty:
        raise ValueError("no eligible history")
    mw = incremental_mw(x)
    x["frac"] = x.offered_mw / x.maxavail_mw.replace(0, np.nan)
    x["reference_mw"] = x.offered_mw
    x[W] = np.where((x.offered_mw > 0).to_numpy()[:, None], normalize(mw), np.nan)
    if set(VRE_REGIME_COLS) <= set(x):
        x[R] = (
            x[list(VRE_REGIME_COLS)]
            .div(x.offered_mw.replace(0, np.nan), axis=0)
            .to_numpy()
        )
    if "s_lgc_pegged" in x:
        x["s_LGC"] = x.s_lgc_pegged
    for c in [*R, *DRIVERS, "sigma_lgc"]:
        if c not in x:
            x[c] = np.nan
    x["support"] = 1
    return x.sort_values("calendar_date").reset_index(drop=True)


def lookup(table, x, keys):
    idx = pd.MultiIndex.from_frame(x[keys]) if len(keys) > 1 else pd.Index(x[keys[0]])
    out = table.reindex(idx)
    out.index = x.index
    return out


def summarize(history, keys):
    g = history.groupby(keys, observed=True)
    out = g[VALUES].median()
    out["support"] = g.frac.count()
    empty = out[W].sum(axis=1) == 0
    if empty.any():
        out.loc[empty, W] = g[W].mean().loc[empty]
    return out


def vre_weights(x, ref, w):
    """Forward LGC moves only VRE pools with measured regime shares."""
    total = ref[R].sum(axis=1)
    mask = x.fuel.isin(["wind", "solar"]) & (total > 0) & x.lgc_aud_mwh.notna()
    if (x.loc[mask, "lgc_aud_mwh"] < 0).any():
        raise ValueError("negative LGC")
    groups = (
        x.loc[mask, ["lgc_aud_mwh"]]
        .assign(sigma=ref.loc[mask, "sigma_lgc"].fillna(3))
        .groupby(["lgc_aud_mwh", "sigma"])
        .groups
    )
    for (lgc, sigma), idx in groups.items():
        regime = ref.loc[idx, R].fillna(0).div(total.loc[idx], axis=0)
        regime.columns = VRE_REGIME_COLS
        curve = project_vre_regimes_to_knots(regime, lgc, sigma_lgc=sigma)
        w[idx] = np.diff(curve[[*Q_COLS, "offered_mw"]].to_numpy(), axis=1, prepend=0.0)
    return w


def forecast(x, frac, w, name, metadata):
    out = x[ID_COLS + ["maxavail_mw"]].copy()
    out["offered_mw"], q = weights_to_cumulative_curves(x.maxavail_mw, frac, w)
    out[Q_COLS] = q
    return BlockStackForecast(out, name, metadata)


class B1SeasonalModel:
    model_name = "B1"

    def fit(self, train_panel, context):
        self.history = training_rows(train_panel, context)
        self.last = self.history.calendar_date.max()
        self.tables = []
        for base in (["model_entity"], ["region_id", "fuel"]):
            for season in (["year", "season"], ["season"], []):
                keys = base + ["block_id", "day_type"] + season
                self.tables.append((keys, summarize(self.history, keys)))
        for keys in (
            ["region_id", "fuel", "block_id"],
            ["fuel", "block_id"],
            ["block_id"],
        ):
            self.tables.append((keys, summarize(self.history, keys)))
        return self

    def _reference(self, x):
        out = pd.DataFrame(np.nan, index=x.index, columns=VALUES)
        prior = x.assign(year=x.year - 1)
        for keys, table in self.tables:
            mask = out.frac.isna()
            if not mask.any():
                break
            found = lookup(table, prior.loc[mask], keys)
            out.loc[mask] = found.to_numpy()
        if out.frac.isna().any():
            raise ValueError("no availability history for block")
        return out

    def _scenario(self, inputs, context):
        x = prepare(inputs)
        if (x.calendar_date <= self.last).any():
            raise ValueError("scenario overlaps fitted history")
        if context.get("origin") is not None and self.last >= nem_time(
            context["origin"]
        ):
            raise ValueError("fitted history beyond prediction origin")
        for c in DRIVERS:
            if c in context:
                if c not in x:
                    x[c] = context[c]
                else:
                    x[c] = x[c].fillna(context[c])
        return x

    def predict(self, scenario_block_inputs, context) -> BlockStackForecast:
        x = self._scenario(scenario_block_inputs, context)
        ref = self._reference(x)
        w = vre_weights(x, ref, ref[W].fillna(0).to_numpy())
        return forecast(
            x, ref.frac, w, self.model_name, {"train_through": str(self.last)}
        )


class P0PersistenceModel(B1SeasonalModel):
    def __init__(self, capacity_scaled=False):
        self.capacity_scaled = capacity_scaled

    def fit(self, train_panel, context):
        super().fit(train_panel, context)
        self.keys = ["model_entity", "block_id", "day_type"]
        self.latest = self.history.drop_duplicates(self.keys, keep="last").set_index(
            self.keys
        )[VALUES]
        return self

    def predict(self, scenario_block_inputs, context) -> BlockStackForecast:
        x = self._scenario(scenario_block_inputs, context)
        ref = lookup(self.latest, x, self.keys)
        miss = ref.support.isna() | (ref.frac.isna() & self.capacity_scaled)
        if miss.any():
            ref.loc[miss] = self._reference(x.loc[miss])
        if self.capacity_scaled:
            frac = ref.frac
        else:
            frac = (ref.reference_mw / x.maxavail_mw.replace(0, np.nan)).fillna(0)
        return forecast(
            x,
            frac,
            ref[W].fillna(0),
            "P0_scaled" if self.capacity_scaled else "P0",
            {"fallback_share": float(miss.mean())},
        )
