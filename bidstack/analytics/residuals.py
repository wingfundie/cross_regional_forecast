"""Residual persistence from archived, pre-origin offer errors."""

import numpy as np
import pandas as pd
from bidstack.layer2.contracts import nem_series, nem_time


def residual_persistence(
    panel, origin, lead_days, *, half_life_days=14, controller=None
):
    """controller maps entity to current participant. A switch suspends carryover."""
    if half_life_days <= 0 or lead_days < 0:
        raise ValueError("invalid decay")
    x = panel.copy()
    x["calendar_date"] = nem_series(x.calendar_date)
    end = nem_time(origin)
    x = x[(x.calendar_date < end) & (x.calendar_date >= end - pd.Timedelta(days=28))]
    keys = ["model_entity"] + (["block_id"] if "block_id" in x else [])
    g = x.groupby(keys, observed=True)
    out = g.residual_mw.agg(["median", "count"])
    out["suspended"] = False
    if "participant_id" in x:
        out["suspended"] = g.participant_id.nunique(dropna=False) != 1
        if controller is not None:
            out["suspended"] |= (
                g.participant_id.first()
                != out.reset_index().model_entity.map(controller).to_numpy()
            )
    elif controller is not None:
        out["suspended"] = True
    out["residual_mw"] = out["median"].where(~out.suspended, 0) * np.exp2(
        -lead_days / half_life_days
    )
    return out.reset_index()
