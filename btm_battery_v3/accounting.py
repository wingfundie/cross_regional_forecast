"""Independent checks on aggregated outputs. Residuals use double precision."""

from __future__ import annotations
import numpy as np
import pandas as pd
from .physics import COLUMNS, IX

TOL = 1.0e-6


def validate(a, dt=0.5, efficiency=0.88, *, continuous=False):
    if isinstance(a, pd.DataFrame):
        a = a[list(COLUMNS)].to_numpy(dtype=float)
    a = np.asarray(a)
    if (
        a.ndim not in (2, 3)
        or a.shape[-1] != len(COLUMNS)
        or a.size == 0
        or not np.isfinite(a).all()
    ):
        raise ValueError("Non-finite or malformed simulation")

    def v(k):
        return a[..., IX[k]]

    def peak(x):
        return float(np.abs(x).max(initial=0.0))

    eta = np.sqrt(efficiency)
    q = {}
    q["device_violation"] = peak(v("gate_error"))
    q["ac_power_mw"] = peak(v("net_mw") - v("discharge_mw") + v("charge_mw"))
    q["charge_split_mw"] = peak(
        v("charge_mw") - v("grid_charge_mw") - v("solar_charge_mw")
    )
    q["grid_exchange_mw"] = peak(v("net_grid_mw") - v("import_mw") + v("export_mw"))
    q["meter_mw"] = peak(
        v("net_grid_mw") - v("load_mw") + v("pv_mw") - v("curtail_mw") + v("net_mw")
    )
    q["counterfactual_mw"] = peak(
        v("demand_reduction_mw") - v("net_mw") - v("base_curtail_mw") + v("curtail_mw")
    )
    q["battery_mwh"] = peak(
        v("soc_mwh")
        - v("opening_mwh")
        - dt * (v("charge_mw") * eta - v("discharge_mw") / eta)
    )
    q["loss_mwh"] = peak(
        v("opening_mwh") - v("soc_mwh") - dt * v("net_mw") - v("loss_mwh")
    )
    q["roles_mw"] = peak(
        v("net_mw") - v("vpp_net_mw") - v("tariff_net_mw") - v("passive_net_mw")
    )
    if continuous or a.ndim == 3:
        q["stock_mwh"] = peak(
            v("opening_mwh")[..., 1:]
            - v("soc_mwh")[..., :-1]
            - v("fleet_energy_change_mwh")[..., 1:]
        )
    if max(q.values()) > TOL:
        raise ValueError(f"Regional accounting failed {q}")
    return q
