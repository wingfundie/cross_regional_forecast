"""Observable reference studies and conditional physical diagnostics.

The QED checks, spike responses, registration sensitivities and resolution
comparisons never feed forecast selection, calibration or state estimation.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .acquire import freeze
from .accounting import validate
from .drivers import drivers
from .engine import (
    historical_inputs,
    asof_indices,
    histories,
    simulation,
    source_hashes,
)
from .fleet import Scenario, COUNT, PV, COMMERCIAL, ERA, cells, stocks_from_v2
from .jobs import stage, event, config
from .metrics import episodes
from .physics import IX, COLUMNS, PRICE, replay
from .storage import DEFAULT, REGIONS, save, read, key, hash_file
from .vintages import STEP, FIVE, check_grid, half_hours

START = pd.Timestamp("2025-12-01")
END = pd.Timestamp("2026-11-30 23:30")
WARM = pd.Timestamp("2025-12-15")
Q2_TARGETS = dict(NSW1=0.7, QLD1=0.9, VIC1=0.5, SA1=0.5)
DEFAULT_SCENARIO = Scenario()


def observed_grid(region):
    """Reconcile endpoints before mapping any half-hour field to five minutes."""
    hh = historical_inputs(region).loc[START + STEP : END]
    five = historical_inputs(region, True).loc[START + FIVE : END]
    check_grid(hh.index, START + STEP, END)
    check_grid(five.index, START + FIVE, END, FIVE)
    if not (hh.n_5min_obs == 6).all():
        raise ValueError("Incomplete market block")
    q = half_hours(five, ["rooftop", "rrp", "temp_c"])
    for field in ("rooftop", "temp_c"):
        if not np.allclose(q[field], hh[field], atol=1e-9, rtol=0):
            raise ValueError("Energy alignment failed")
    return hh, five, float((q.rrp - hh.rrp).abs().max())


def meter_comparison(region, hh, stocks, mode):
    """Close proxies only. Q2 uses the installation cohort and PV threshold.
    Q3 freezes the June stock and excludes all later installations.
    """
    out = []
    dc = np.array([s.pv_dc_mw for s in stocks])
    ix = asof_indices(hh.index - STEP, stocks, 0)
    for name, start, end, cut in [
        ("Q2", "2026-04-01", "2026-07-01", "2025-11-30"),
        ("Q3", "2026-07-01", "2026-10-01", "2026-06-30"),
    ]:
        fixed = next(s for s in stocks if s.month_end == pd.Timestamp(cut))
        left = pd.Timestamp(start)
        right = pd.Timestamp(end)
        sample = hh.loc[left - pd.Timedelta(days=28) + STEP : right]
        si = hh.index.get_indexer(sample.index)
        # The household capacity reference stays fixed for the cohort while
        # conversion from regional generation to a PV factor follows the market.
        c = cells(fixed, mode)
        select = (c[:, COMMERCIAL] == 0) & (c[:, PV] > 0)
        if name == "Q2":
            select &= (c[:, ERA] == 1) & (c[:, PV] < 20.0)
        c = c[select].copy()
        if not len(c) or c[:, COUNT].sum() == 0:
            raise ValueError("Empty comparison cohort")
        x = drivers(
            sample.index, region, sample.temp_c, sample.rooftop, dc[ix[si]], sample.rrp
        )
        y, _ = histories(c[None], np.zeros(len(x), dtype=int), x, DEFAULT_SCENARIO)
        validate(y, continuous=True)
        middle = sample.index - STEP / 2
        mask = (
            (middle >= left)
            & (middle < right)
            & (middle.hour >= 16)
            & (middle.hour < 21)
        )
        if mask.sum() != (right - left).days * 10:
            raise ValueError("Missing evening exposure")
        q = pd.DataFrame(y[mask], columns=COLUMNS)
        u = q.units.mean()
        without = q.base_import_mw - q.base_export_mw
        signed = without - q.net_grid_mw
        target = Q2_TARGETS.get(region, np.nan) if name == "Q2" else np.nan
        out.append(
            dict(
                region=region,
                study=name,
                model=mode,
                intervals=len(q),
                proxy_units=u,
                no_battery_signed_kw=without.mean() * 1000 / u,
                with_battery_signed_kw=q.net_grid_mw.mean() * 1000 / u,
                signed_gap_kw=signed.mean() * 1000 / u,
                imports_only_gap_kw=(q.base_import_mw - q.import_mw).mean() * 1000 / u,
                export_change_kw=(q.export_mw - q.base_export_mw).mean() * 1000 / u,
                reference_kw=target,
                denominator="modelled residential installation weights",
            )
        )
    return out


def pooled_studies(frame):
    rows = []
    for (name, mode), g in frame.groupby(["study", "model"]):
        if set(g.region) != set(REGIONS):
            raise ValueError("Missing region")
        avg = lambda field: np.average(g[field], weights=g.proxy_units)
        gap = avg("signed_gap_kw")
        observed = g.reference_kw.notna()
        rows.append(
            dict(
                study=name,
                model=mode,
                weighted_gap_kw=gap,
                reference_kw=0.7,
                reference_percent=73 if name == "Q2" else 74,
                weighted_percent=100 * gap / avg("no_battery_signed_kw"),
                imports_only_gap_kw=avg("imports_only_gap_kw"),
                nominal_sites=g.proxy_units.sum(),
                regional_mae_kw=(
                    (g.signed_gap_kw - g.reference_kw).abs().mean()
                    if observed.any()
                    else np.nan
                ),
                regional_figures=int(observed.sum()),
            )
        )
    return pd.DataFrame(rows)


def spike_rebound(region, hh, cat, idx, x, y, states):
    """Change only the forecast-independent causal trigger in one replay episode.

    Re-evaluate that episode and the next 24 h from identical incoming energy.
    Retain prices for settlement. Later independent events are unaltered.
    """
    times = hh.index
    result = []
    price = hh.rrp.to_numpy()
    for i, j in episodes(times, price >= 300.0):
        if times[i] < WARM or i == 0:
            continue
        stop = min(len(times), j + 1 + 48)
        z = x[i:stop].copy()
        z[: j - i + 1, PRICE] = 80.0
        ctrl, _ = replay(
            cat,
            idx[i:stop],
            z,
            0.95,
            np.sqrt(0.88),
            0.5,
            states[i - 1],
            cat[idx[i - 1]],
            False,
        )
        base = y[i:stop]
        diff = base[:, IX["demand_reduction_mw"]] - ctrl[:, IX["demand_reduction_mw"]]
        t = j - i + 1

        def rebound(h):
            return -0.5 * diff[t : t + h].sum() if len(diff) >= t + h else np.nan

        result.append(
            dict(
                region=region,
                start=times[i],
                last=times[j],
                duration_minutes=30 * t,
                price_max=price[i : j + 1].max(),
                starting_soc=y[i, IX["vpp_soc_start_frac"]],
                enrolled_mw=y[i, IX["vpp_mw"]],
                available_mw=y[i, IX["vpp_available_mw"]],
                usable_mwh=y[i, IX["vpp_headroom_mwh"]],
                active_steps=int(
                    (
                        base[:t, IX["vpp_discharge_mw"]] > 0.25 * base[:t, IX["vpp_mw"]]
                    ).sum()
                ),
                incremental_mwh=0.5 * diff[:t].sum(),
                rebound_6h_mwh=rebound(12),
                rebound_24h_mwh=rebound(48),
                later_event_within_24h=bool((price[j + 1 : stop] >= 300).any()),
            )
        )
    return result


def native_checks(region, hh, five, stocks, rrp_discrepancy):
    """Sequential attribution with a common start, site model and fleet.

    The increments sum algebraically for signed MW. The absolute increments
    need not add because timing and nonlinear control can offset one another.
    """
    sc = DEFAULT_SCENARIO
    ix = asof_indices(hh.index - STEP, stocks, 0)
    sub = np.repeat(ix, 6)
    dc = np.array([s.pv_dc_mw for s in stocks])[ix]
    x = drivers(hh.index, region, hh.temp_c, hh.rooftop, dc, hh.rrp)
    native = drivers(
        five.index, region, five.temp_c, five.rooftop, dc.repeat(6), five.rrp, step=FIVE
    )
    smooth = native.copy()
    smooth[:, PRICE] = np.repeat(x[:, PRICE], 6)
    comparisons = []
    balances = []
    events = []
    stress = []
    mask = np.asarray(hh.index > WARM)
    for mode in ("passive", "tariff", "vpp"):
        cat = np.stack([cells(s, mode, sc) for s in stocks])
        base, states = histories(cat, ix, x, sc, save_states=mode == "vpp")
        balances.append(
            dict(
                region=region,
                model=mode,
                stage="30min",
                observations=len(x),
                **validate(base, continuous=True),
            )
        )
        if mode == "vpp":
            events.extend(spike_rebound(region, hh, cat, ix, x, base, states))
            signal = base[mask, IX["vpp_discharge_mw"]]
            den = base[mask, IX["vpp_mw"]]
            high = hh.rrp.to_numpy()[mask] >= 300
            stress.append(
                dict(
                    region=region,
                    high_price_steps=int(high.sum()),
                    above_quarter=int((signal[high] > 0.25 * den[high]).sum()),
                    episodes=len(events),
                    below_20pct_soc=sum(v["starting_soc"] < 0.20 for v in events),
                    episode_mwh=sum(v["incremental_mwh"] for v in events),
                    full_24h_events=sum(
                        np.isfinite(v["rebound_24h_mwh"]) for v in events
                    ),
                    rebound_24h_mwh=np.nansum([v["rebound_24h_mwh"] for v in events]),
                )
            )
        del states
        series = {"30min": base[:, IX["net_mw"]]}
        for label, exog in (
            ("substeps", x.repeat(6, axis=0)),
            ("clock", smooth),
            ("native", native),
        ):
            y, _ = histories(cat, sub, exog, sc, FIVE)
            checks = validate(y, dt=1 / 12, continuous=True)
            balances.append(
                dict(
                    region=region,
                    model=mode,
                    stage=label,
                    observations=len(y),
                    **checks,
                )
            )
            q = half_hours(
                pd.DataFrame({"net": y[:, IX["net_mw"]]}, index=five.index), ["net"]
            )
            series[label] = q.net.to_numpy()
            del y
        changes = [
            ("substeps", "30min"),
            ("clock", "substeps"),
            ("native", "clock"),
            ("native", "30min"),
        ]
        for right, left in changes:
            v = (series[right] - series[left])[mask]
            comparisons.append(
                dict(
                    region=region,
                    model=mode,
                    after=right,
                    before=left,
                    blocks=len(v),
                    mae_mw=np.abs(v).mean(),
                    signed_mw=v.mean(),
                    max_mw=np.max(np.abs(v)),
                    signed_energy_mwh=0.5 * v.sum(),
                    native_price_mean_max_gap=rrp_discrepancy,
                )
            )
    return comparisons, balances, events, stress


def check_queries(region):
    start = pd.Timestamp("2026-06-20 00:30")
    end = pd.Timestamp("2026-06-20 23:30")
    a = simulation(region, start, end, mode="vpp")
    b = simulation(
        region, start - pd.Timedelta(days=7), end + pd.Timedelta(days=1), mode="vpp"
    )
    residual = (
        (a[list(COLUMNS)] - b.loc[start:end, list(COLUMNS)]).abs().to_numpy().max()
    )
    if residual > 1.0e-9:
        raise ValueError("Query-dependent trajectory")
    return dict(
        region=region, start=start, end=end, rows=len(a), max_difference=residual
    )


def run_region(region):
    hh, five, delta = observed_grid(region)
    stocks = stocks_from_v2(region)
    study = []
    for mode in ("passive", "tariff", "vpp"):
        study.extend(meter_comparison(region, hh, stocks, mode))
    comp, balance, events, stress = native_checks(region, hh, five, stocks, delta)
    return dict(
        qed=study,
        resolution=comp,
        accounting=balance,
        spike_details=events,
        spike_summary=stress,
        query_invariance=[check_queries(region)],
    )


def dependency(root):
    return dict(
        code=source_hashes(
            "diagnostics", "accounting", "metrics", "acquire", "protocol"
        ),
        reference=key(freeze(root)),
        config=config(),
        assumptions=DEFAULT_SCENARIO.signature,
    )


def verify_region(dest, r):
    path = dest / (r + ".json")
    m = read(path)
    if m["job"] != dest.name or m["region"] != r:
        raise ValueError("Wrong diagnostic job")
    for f, sha in m["files"].items():
        if hash_file(dest / f) != sha:
            raise ValueError("Corrupt diagnostic table")
    return m


def run(root=DEFAULT):
    root = Path(root)
    with stage(root, "diagnostics") as result:
        dep = dependency(root)
        dest = root / "diagnostics" / key(dep)
        dest.mkdir(parents=True, exist_ok=True)
        rows = {}
        for r in REGIONS:
            if not (dest / (r + ".json")).exists():
                event(root, "diagnostics", "active", job=dest.name, region=r)
                tabs = run_region(r)
                files = {}
                for name, table in tabs.items():
                    file = dest / (r + "_" + name + ".csv")
                    pd.DataFrame(table).to_csv(file, index=False)
                    files[file.name] = hash_file(file)
                save(dest / (r + ".json"), dict(job=dest.name, region=r, files=files))
                print(r, "physical diagnostics complete", flush=True)
            part = verify_region(dest, r)
            for f in part["files"]:
                if (dest / f).stat().st_size <= 3:
                    continue
                rows.setdefault(f[len(r) + 1 : -4], []).append(pd.read_csv(dest / f))
        if dep != dependency(root):
            raise ValueError("Diagnostic dependencies changed")
        files = {}
        for name, frames in rows.items():
            dest_file = dest / (name + ".csv")
            table = pd.concat(frames, ignore_index=True)
            if name == "qed":
                pooled_studies(table).to_csv(dest / "qed_nem.csv", index=False)
                files["qed_nem.csv"] = hash_file(dest / "qed_nem.csv")
            table.to_csv(dest_file, index=False)
            files[dest_file.name] = hash_file(dest_file)
        m = dict(job=dest.name, dependency=dep, files=files)
        save(dest / "manifest.json", m)
        save(root / "diagnostics/latest.json", m)
        result.update(job=dest.name)
        return dest


def checked(root=DEFAULT):
    root = Path(root)
    m = read(root / "diagnostics/latest.json")
    dest = root / "diagnostics" / m["job"]
    if m != read(dest / "manifest.json") or dest.name != key(dependency(root)):
        raise ValueError("Stale diagnostics")
    for f, sha in m["files"].items():
        if hash_file(dest / f) != sha:
            raise ValueError("Bad diagnostic hash")
    return dest


if __name__ == "__main__":
    print(run())
