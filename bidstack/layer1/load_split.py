"""All inputs MW. BTM deltas are changes relative to the embedded historic base."""

import numpy as np


def split_load(scheduled, storage):
    scheduled, storage = np.broadcast_arrays(
        np.asarray(scheduled, float), np.asarray(storage, float)
    )
    if not np.all(
        np.isfinite(scheduled + storage) & (storage >= 0) & (scheduled >= storage)
    ):
        raise ValueError("storage must be a subset of scheduled load")
    return scheduled - storage, storage


def flexible_load(storage, price):
    return np.asarray(storage) * np.clip((100 - np.asarray(price)) / 50, 0, 1)


def requirement(
    operational, base, nonscheduled=0, vre=0, *, pv_delta=0, btm_net_discharge_delta=0
):
    return (
        np.asarray(operational)
        + base
        - nonscheduled
        - vre
        - pv_delta
        - btm_net_discharge_delta
    )
