"""Headroom diagnostics. Concurrent Raise products can overlap."""

import numpy as np
import pandas as pd
from bidstack.config import CONFIG_DIR, LOCAL_MOUNTS


def audit_headroom(panel, defaults=None):
    x = panel[panel.fuel.isin(["battery", "bess", "hydro"])].copy()
    if "duration_h" not in x:
        x["duration_h"] = np.nan
    if "model_entity" not in x:
        x["model_entity"] = "unknown"
    if "coupled_margin_300" in x:
        x = x[x.coupled_margin_300 < 1000].copy()
    if "hour_start" in x:
        x = x[pd.to_datetime(x.hour_start).dt.hour.between(16, 20)].copy()
    cols = [
        c
        for c in ("RAISE1SEC", "RAISE6SEC", "RAISE60SEC", "RAISE5MIN", "RAISEREG")
        if c in x
    ]
    observed = (
        x.raise_fcas_enabled if "raise_fcas_enabled" in x else x[cols].max(axis=1)
    )
    x["fallback"] = observed.isna()
    x["raise_mw"] = observed.fillna(
        x.fuel.map(defaults or {}).fillna(0) * x.maxavail_mw
    )
    x["headroom_mw"] = x.maxavail_mw - x.raise_mw
    x["class"] = np.where(
        x.fuel == "hydro", x.model_entity, x.duration_h.astype(str) + "h"
    )
    return (
        x.groupby(["fuel", "class"], observed=True)
        .agg(
            n=("headroom_mw", "size"),
            mean_headroom_mw=("headroom_mw", "mean"),
            mean_raise_mw=("raise_mw", "mean"),
            fallback_share=("fallback", "mean"),
        )
        .reset_index()
    )


def audit_coal_priors():
    priors = pd.read_csv(CONFIG_DIR / "coal_priors.csv")
    source = pd.read_csv(LOCAL_MOUNTS.coal_exposure_csv)
    out = priors.merge(
        source,
        left_on=["plant_name", "regime_period", "source_ids"],
        right_on=["PLANT", "REGIME_PERIOD", "SOURCE_IDS"],
        how="left",
        validate="1:1",
    )
    out["matched"] = out.weight_meaning.eq(
        out.WEIGHT_MEANING
    ) & out.export_beta_prior_center.between(
        out.export_beta_prior_low, out.export_beta_prior_high
    )
    return out
