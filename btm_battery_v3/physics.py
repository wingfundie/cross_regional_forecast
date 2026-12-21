"""Device accounting and finite-horizon meter-cost control, in kW and kWh.

Signed battery power is positive on discharge. Each cohort has a single
signed control. Aggregation happens *after* solving the meter and battery
balance for every device type. Double precision throughout the transition.
"""

from __future__ import annotations

import numpy as np
from numba import njit

from .fleet import (
    COUNT,
    ENERGY,
    POWER,
    LOAD,
    PV,
    RESERVE,
    EXPORT,
    POLICY,
    ERA,
    COMMERCIAL,
    ENROLLED,
    TOU,
    MIDDAY,
    VPP,
)

COLUMNS = (
    "net_mw",
    "charge_mw",
    "discharge_mw",
    "solar_charge_mw",
    "grid_charge_mw",
    "load_mw",
    "pv_mw",
    "import_mw",
    "export_mw",
    "curtail_mw",
    "base_import_mw",
    "base_export_mw",
    "base_curtail_mw",
    "demand_reduction_mw",
    "soc_mwh",
    "fleet_mwh",
    "fleet_mw",
    "units",
    "fleet_energy_change_mwh",
    "vpp_mw",
    "vpp_net_mw",
    "vpp_discharge_mw",
    "vpp_charge_mw",
    "vpp_soc_mwh",
    "vpp_mwh",
    "tariff_net_mw",
    "passive_net_mw",
    "loss_mwh",
    "net_grid_mw",
    "opening_mwh",
    "residential_units",
    "residential_import_mw",
    "residential_export_mw",
    "residential_base_import_mw",
    "residential_base_export_mw",
    "q2_units",
    "q2_import_mw",
    "q2_export_mw",
    "q2_base_import_mw",
    "q2_base_export_mw",
    "vpp_opening_mwh",
    "vpp_available_mw",
    "vpp_headroom_mwh",
    "vpp_meter_saving_aud",
    "incremental_dr_mw",
    "soc_frac",
    "vpp_soc_start_frac",
    "balance_residual_mwh",
    "gate_error",
    "vpp_avoided_import_mw",
    "vpp_incremental_export_mw",
)
N_COL = len(COLUMNS)
IX = {k: i for i, k in enumerate(COLUMNS)}
N_GRID = 20

# Time-varying inputs. Demand (baseline or actual) is deliberately excluded.
HOUSE, SME, SUN, PRICE, PEAK, FREE, NIGHT, EVENING, SETTLE = range(9)


@njit(cache=True)
def rule(row, x, e, hi, eff, dt, net):
    """Causal estimate for past actions. Tariff actions also drive the future
    path of non-VPP households. No reserve-notice or realised-future triggers.
    """
    lo = row[RESERVE] * row[ENERGY]
    p = row[POWER]
    max_d = min(p, max(0.0, (e - lo) * eff / dt), max(0.0, net + row[EXPORT]))
    max_c = min(p, max(0.0, (hi - e) / (eff * dt)), max(-net, 0.0) + 7.0)
    k = row[POLICY]
    if k == VPP:
        if x[PRICE] >= 300.0:
            return min(
                max_d,
                max(0.0, net) + p * min(0.95, 0.45 + 0.5 * (x[PRICE] - 300.0) / 700.0),
            )
        if x[PRICE] < -50.0:
            return -max_c
        if x[EVENING] < 0.5 and x[PRICE] >= 140.0:
            max_d = min(max_d, max(0.0, (e - 0.45 * row[ENERGY]) * eff / dt))
    if k == MIDDAY and x[FREE] > 0.0:
        # Conservative 24 kWh allowance over three hours. Native imports
        # consume the allowance before additional grid charging.
        return -min(max_c, max(0.0, 8.0 - net))
    if k in (TOU, MIDDAY):
        if x[NIGHT] > 0.0 and e < row[ENERGY] * 0.32:
            return -min(max_c, (row[ENERGY] * 0.32 - e) / (eff * dt))
        if x[PEAK] < 0.5 and x[EVENING] < 0.5:
            max_d = min(max_d, max(0.0, (e - 0.40 * row[ENERGY]) * eff / dt))
    if net < 0.0:
        return -min(-net, max_c)
    return min(net, max_d)


@njit(cache=True)
def meter_cost(grid, price):
    # Illustrative wholesale-linked VPP. Imports also pay a network / retail
    # adder. Only net energy crossing the connection receives the spot price.
    return grid * price + max(grid, 0.0) * 180.0


@njit(cache=True)
def choose(e, cap, p, limit, lo, hi, eta, dt, net, price, cost, next_values):
    """Minimise next-value interpolation plus current meter and degradation cost.

    Evaluate all breakpoints of the piecewise linear stage cost and every
    reachable knot of the future value function. Continuous signed action,
    even at a negative price or between grid knots.
    """
    max_charge = min(p, max(0.0, (hi - e) / (eta * dt)), max(0.0, -net) + 7.0)
    max_dis = min(p, max(0.0, (e - lo) * eta / dt), max(0.0, net + limit))
    delta = (hi - lo) / N_GRID
    lower = max(0, int(np.ceil((e - max_dis * dt / eta - lo) / delta)))
    upper = min(N_GRID, int(np.floor((e + max_charge * eta * dt - lo) / delta)))
    best = np.inf
    decision = 0.0
    for j in range(-5, upper - lower + 1):
        if j < 0:
            if j == -5:
                a = 0.0
            elif j == -4:
                a = net
            elif j == -3:
                a = net + limit
            elif j == -2:
                a = max_dis
            else:
                a = -max_charge
            a = min(max_dis, max(-max_charge, a))
            e_new = e - max(a, 0.0) * dt / eta + max(-a, 0.0) * dt * eta
            position = min(float(N_GRID), max(0.0, (e_new - lo) / delta))
            slot = min(N_GRID - 1, int(position))
            continuation = next_values[slot] + (position - slot) * (
                next_values[slot + 1] - next_values[slot]
            )
        else:
            slot = lower + j
            diff = e - (lo + delta * slot)
            a = min(
                max_dis,
                max(-max_charge, (diff * eta if diff >= 0.0 else diff / eta) / dt),
            )
            continuation = next_values[slot]
        stage = (meter_cost(max(-limit, net - a), price) + cost * max(0.0, a)) * dt
        loss = stage + continuation
        if loss < best - 1e-9:
            best = loss
            decision = a
    return decision, best


@njit(cache=True)
def schedule(row, path, initial, top, eta, dt, cost, terminal, no_spike):
    """Continuous actions, approximate future value on a fixed 21-knot grid."""
    cap = row[ENERGY]
    p = row[POWER]
    limit = row[EXPORT]
    lo = row[RESERVE] * cap
    hi = top * cap
    n = path.shape[0]
    table = np.empty((n + 1, N_GRID + 1))
    for k in range(N_GRID + 1):
        table[n, k] = -terminal * (lo + (hi - lo) * k / N_GRID)
    for t in range(n - 1, 0, -1):
        d = path[t, HOUSE] * row[LOAD] - path[t, SUN] * row[PV]
        price = path[t, PRICE]
        if no_spike and price >= 300.0:
            price = 80.0
        for k in range(N_GRID + 1):
            e = lo + (hi - lo) * k / N_GRID
            _, table[t, k] = choose(
                e, cap, p, limit, lo, hi, eta, dt, d, price, cost, table[t + 1]
            )
    e = initial
    actions = np.empty(n)
    for t in range(n):
        d = path[t, HOUSE] * row[LOAD] - path[t, SUN] * row[PV]
        price = path[t, PRICE]
        if no_spike and price >= 300.0:
            price = 80.0
        a, _ = choose(e, cap, p, limit, lo, hi, eta, dt, d, price, cost, table[t + 1])
        actions[t] = a
        e += max(-a, 0.0) * dt * eta - max(a, 0.0) * dt / eta
    return actions


@njit(cache=True)
def account(out, row, x, energy, action, top, eff, dt, added, net, load, pv):
    """One physical device step. Only roundoff at energy limits is tolerated."""
    u = row[COUNT]
    d = max(0.0, action)
    c = max(0.0, -action)
    lo = row[ENERGY] * row[RESERVE]
    soc = energy + (c * eff - d / eff) * dt
    surplus = max(0.0, -net)
    solar = min(c, surplus)
    raw = net - action
    curtail = max(0.0, -row[EXPORT] - raw)
    before = max(0.0, -row[EXPORT] - net)
    grid = raw + curtail
    base = net + before
    imp = max(grid, 0.0)
    exp = max(-grid, 0.0)
    imp0 = max(base, 0.0)
    exp0 = max(-base, 0.0)
    violation = max(
        0.0,
        lo - soc,
        soc - top * row[ENERGY],
        abs(action) - row[POWER],
        curtail - pv,
        exp - row[EXPORT],
        c - solar - 7.0,
        min(c, d),
        abs((imp - exp) - (load - pv + curtail - action)),
    )
    if violation > 1.0e-7 or not np.isfinite(soc):
        raise ValueError("Infeasible device transition")
    out[0] += u * action
    out[1] += u * c
    out[2] += u * d
    out[3] += u * solar
    out[4] += u * (c - solar)
    out[5] += u * load
    out[6] += u * pv
    out[7] += u * imp
    out[8] += u * exp
    out[9] += u * curtail
    out[10] += u * imp0
    out[11] += u * exp0
    out[12] += u * before
    out[13] += u * (base - grid)
    out[14] += u * soc
    out[15] += u * row[ENERGY]
    out[16] += u * row[POWER]
    out[17] += u * 1000.0
    out[18] += added
    if row[ENROLLED] > 0.0:
        out[19] += u * row[POWER]
        out[20] += u * action
        out[21] += u * d
        out[22] += u * c
        out[23] += u * soc
        out[24] += u * row[ENERGY]
        out[40] += u * energy
        if row[POLICY] == VPP:
            out[41] += u * row[POWER]
            out[42] += u * max(0.0, energy - lo) * eff
        out[43] += u * dt * (meter_cost(base, x[SETTLE]) - meter_cost(grid, x[SETTLE]))
        out[49] += u * (imp0 - imp)
        out[50] += u * (exp - exp0)
    elif row[POLICY] == TOU or row[POLICY] == MIDDAY:
        out[25] += u * action
    else:
        out[26] += u * action
    out[27] += u * dt * (c * (1.0 - eff) + d * (1.0 / eff - 1.0))
    out[28] += u * grid
    out[29] += u * energy
    if row[COMMERCIAL] < 0.5:
        out[30] += u * 1000
        out[31] += u * imp
        out[32] += u * exp
        out[33] += u * imp0
        out[34] += u * exp0
        if row[ERA] == 1:
            out[35] += u * 1000
            out[36] += u * imp
            out[37] += u * exp
            out[38] += u * imp0
            out[39] += u * exp0
    out[48] = max(out[48], violation)
    return soc


@njit(cache=True)
def summary(out, dt, eta):
    out[45] = out[14] / out[15]
    out[46] = out[40] / out[24] if out[24] > 0.0 else 0.0
    out[47] = out[14] - out[29] - dt * (out[1] * eta - out[2] / eta)
    if (
        abs(out[47]) > 1e-6
        or abs(out[0] - out[2] + out[1]) > 1e-6
        or abs(out[13] - out[10] + out[11] + out[28]) > 1e-6
    ):
        raise ValueError("Regional energy or connection balance failed")


@njit(cache=True)
def transfer(previous, row, fraction, upper):
    """Carry existing MWh. New capacity enters at stated commissioning charge.
    Retirements or policy exits remove their proportional energy. Never clip.
    """
    old = previous[ENERGY] * previous[COUNT]
    new = row[ENERGY] * row[COUNT]
    entry = min(upper, max(row[RESERVE], 0.35))
    if new == 0.0:
        return entry, -old * fraction
    after = fraction * min(old, new) + entry * max(new - old, 0.0)
    return after / new, after - old * fraction


@njit(cache=True)
def replay(catalog, indices, drivers, top, eta, dt, initial, old, save_states):
    n = len(indices)
    k = catalog.shape[1]
    fractions = initial.copy()
    states = np.empty((n if save_states else 1, k))
    out = np.zeros((n, N_COL))
    for t in range(n):
        active = catalog[indices[t]]
        x = drivers[t]
        for j in range(k):
            row = active[j]
            added = 0.0
            if t == 0 or indices[t] != indices[t - 1]:
                fractions[j], added = transfer(old[j], row, fractions[j], top)
            if row[COUNT] <= 0.0:
                out[t, 18] += added
                continue
            e = fractions[j] * row[ENERGY]
            load = x[SME if row[COMMERCIAL] > 0.5 else HOUSE] * row[LOAD]
            pv = x[SUN] * row[PV]
            a = rule(row, x, e, top * row[ENERGY], eta, dt, load - pv)
            fractions[j] = (
                account(out[t], row, x, e, a, top, eta, dt, added, load - pv, load, pv)
                / row[ENERGY]
            )
        old = active
        summary(out[t], dt, eta)
        if t and abs(out[t, 29] - out[t - 1, 14] - out[t, 18]) > 1e-6:
            raise ValueError("Unaccounted fleet energy")
        if save_states:
            states[t] = fractions
    if not save_states:
        states[0] = fractions
    return out, states


@njit(cache=True)
def predict(catalog, indices, drivers, states, top, eta, cost, terminal, incremental):
    """Simulate fixed-origin paths. A short API read slices a full plan."""
    n, h = drivers.shape[:2]
    dt = 0.5
    out = np.zeros((n, h, N_COL))
    for i in range(n):
        cells = catalog[indices[i]]
        block = drivers[i]
        for j in range(len(cells)):
            row = cells[j]
            if row[COUNT] <= 0.0:
                continue
            energy = states[i, j] * row[ENERGY]
            active = row[POLICY] == VPP
            aplan = np.empty(0)
            cf = np.empty(0)
            if active:
                aplan = schedule(
                    row, block, energy, top, eta, dt, cost, terminal, False
                )
                if incremental:
                    cf = (
                        schedule(row, block, energy, top, eta, dt, cost, terminal, True)
                        if np.any(block[:, PRICE] >= 300.0)
                        else aplan
                    )
            for t in range(h):
                x = block[t]
                load = x[SME if row[COMMERCIAL] > 0.5 else HOUSE] * row[LOAD]
                pv = x[SUN] * row[PV]
                net = load - pv
                if active:
                    a = aplan[t]
                    if incremental:
                        out[i, t, 44] += row[COUNT] * (
                            max(-row[EXPORT], net - cf[t]) - max(-row[EXPORT], net - a)
                        )
                else:
                    a = rule(row, x, energy, top * row[ENERGY], eta, dt, net)
                energy = account(
                    out[i, t], row, x, energy, a, top, eta, dt, 0.0, net, load, pv
                )
        for t in range(h):
            summary(out[i, t], dt, eta)
    return out
