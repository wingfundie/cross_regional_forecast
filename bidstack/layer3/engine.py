"""Forward scenario orchestration. Use frozen research routes unless an explicit predictor is supplied.

Array order is path, day, time, entity (or region), then cumulative MW column.
All clock labels denote fixed UTC+10. Underlying hourly traces are hour-ending.
"""

from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd
from numba import njit, prange

from bidstack.config import (
    CONFIG_DIR,
    DATA_DIR,
    DIURNAL_BLOCKS,
    LOCAL_MOUNTS,
    NEM_REGIONS,
    RRN_PRICE_KNOTS,
)
from bidstack.contracts.assumptions import (
    AssumptionPackV2,
    as_v2,
    digest,
    load_pack,
    nem_time,
    parse_pack,
)
from bidstack.contracts.manifest import DiskGuard, sha256_file
from bidstack.layer1 import (
    calendar,
    load_split,
    network_envelopes as network,
    outages,
    weather_sim,
)
from bidstack.layer25.fast_margin import fast_margin, KNOTS
from .risk_metrics import summarize_risk

ROSTER = CONFIG_DIR / "station_roster.csv"
COAL = CONFIG_DIR / "coal_priors.csv"
BLOCKS = tuple(b[0] for b in DIURNAL_BLOCKS)
MW = tuple("q_" + str(k).replace("-", "neg") for k in RRN_PRICE_KNOTS) + (
    "offered_mw",
    "maxavail_mw",
)
META = (
    "model_entity",
    "region_id",
    "reporting_bucket",
    "cohort_tier",
    "fuel",
    "station",
    "portfolio_resolved",
)
RISK = [RRN_PRICE_KNOTS.index(k) for k in KNOTS]
SOLAR_KNOTS = (-50, -15, 0)
SOLAR = [RRN_PRICE_KNOTS.index(k) for k in SOLAR_KNOTS]
HOUR_BLOCK = np.repeat(np.arange(5), [b - a for _, a, b, _ in DIURNAL_BLOCKS])
SCAN = slice(30, 42)
PRICES = np.array(RRN_PRICE_KNOTS)
REGIMES = ("s_deep", "s_sub_lgc", "s_lgc_pegged", "s_zero", "s_pos")


def as_pack(pack):
    if isinstance(pack, (str, Path)):
        return load_pack(pack)
    return parse_pack(pack)


def algebraic_margin(supply_mw, requirement_mw):
    """Subtract [...,region] demand from [...,price,region] screened supply.

    Works on any matching interval grid. No clipping, transfers, dead band,
    or energy constraints are applied here. A negative result is a deficit.
    """
    q = np.asarray(supply_mw, float)
    demand = np.asarray(requirement_mw, float)
    if q.ndim < 2 or demand.shape != q.shape[:-2] + q.shape[-1:]:
        raise ValueError("supply and demand must have matching slots and regions")
    local = q - demand[..., None, :]
    if not np.isfinite(local).all():
        raise ValueError("nonfinite regional margin")
    return local


def export_grid(values):
    """Quantize each entity once to exactly representable 1/1024 MW."""
    from .trained import check_curves

    return check_curves(np.rint(values * 1024) / 1024)


def _dispatch_setting(pack, include_lp_dispatch, run_coupled_lp=None):
    """Only legacy 1.0 runs default to the sustained storage diagnostic."""
    for flag in (include_lp_dispatch, run_coupled_lp):
        if flag is not None and not isinstance(flag, bool):
            raise TypeError("dispatch flags must be boolean")
    if run_coupled_lp is not None:
        if include_lp_dispatch is not None and run_coupled_lp != include_lp_dispatch:
            raise ValueError("conflicting dispatch flags")
        include_lp_dispatch = run_coupled_lp
    if include_lp_dispatch is None:
        include_lp_dispatch = pack.schema_version == "1.0"
    if include_lp_dispatch and isinstance(pack, AssumptionPackV2):
        if any(w.link == "EnergyConnect" for w in pack.network.windows):
            raise ValueError(
                "seventh-edge LP dispatch is unsupported for EnergyConnect"
            )
        if pack.network.windows or pack.fleet.events:
            raise ValueError(
                "legacy LP dispatch cannot represent dated network or fleet changes"
            )
    return include_lp_dispatch


def fuel_inputs(pack, dates):
    """Step quotes at delivery. No interpolation from future observations."""
    dates = pd.DatetimeIndex(dates)
    if dates.tz is not None:
        dates = dates.tz_convert("Etc/GMT-10").tz_localize(None)
    f = pack.fuel

    def curve(name, scalar):
        result = np.full(len(dates), scalar, float)
        points = sorted(getattr(f, name, []), key=lambda p: nem_time(p.start_nem))
        for i, point in enumerate(points):
            active = dates >= nem_time(point.start_nem).replace(tzinfo=None)
            end = point.end_exclusive_nem
            if end is None and i + 1 < len(points):
                end = points[i + 1].start_nem
            if end is not None:
                active &= dates < nem_time(end).replace(tzinfo=None)
            result[active] = point.value
        return result

    gas = np.full((len(dates), len(NEM_REGIONS)), f.gas_aud_gj, float)
    for region, value in getattr(f, "gas_by_region_aud_gj", {}).items():
        gas[:, NEM_REGIONS.index(region)] = value
    fx = curve("fx_curve", f.aud_usd)
    coal = curve("coal_curve", f.coal_usd_t)
    return dict(
        gas_aud_gj=gas,
        aud_usd=fx,
        coal_usd_t=coal,
        coal_aud_t=coal / fx,
        lgc_aud_mwh=curve("lgc_curve", f.lgc_aud_mwh),
    )


def _event_units(units, pack):
    """Extend the dated scenario registry. A new unit starts at zero MW."""
    if not isinstance(pack, AssumptionPackV2):
        return units
    added = []
    for ev in pack.fleet.events:
        existing = units[units.DUID == ev.unit_id]
        if not existing.empty:
            row = existing.iloc[0]
            if (
                row.region_id != ev.region
                or ev.entity not in (row.model_entity, row.DUID)
                or ev.fuel
                and ev.fuel != row.fuel
                or ev.duration_h
                and row.fuel != "battery"
            ):
                raise ValueError(f"fleet identity mismatch for {ev.unit_id}")
            continue
        if not ev.commission_date:
            raise ValueError(f"unknown retirement {ev.unit_id}")
        parent = units[units.model_entity == ev.entity]
        if len(parent):
            row = parent.iloc[0]
            if row.region_id != ev.region or ev.fuel and ev.fuel != row.fuel:
                raise ValueError(f"fleet identity mismatch for {ev.entity}")
            fuel, bucket = row.fuel, row.reporting_bucket
        else:
            fuel = ev.fuel or ("battery" if ev.duration_h else None)
            bucket = ev.reporting_bucket or f"{ev.region}_{fuel}"
        if fuel is None or (ev.duration_h and fuel != "battery"):
            raise ValueError("new entity requires a fuel or battery duration")
        added.append(
            dict(
                DUID=ev.unit_id,
                station=ev.station or ev.unit_id,
                region_id=ev.region,
                fuel=fuel,
                registered_mw=0.0,
                portfolio_resolved=ev.entity,
                model_entity=ev.entity,
                cohort_tier="residual",
                reporting_bucket=bucket,
                is_vre_pool=fuel in ("solar", "wind"),
            )
        )
    if added:
        units = pd.concat([units, pd.DataFrame(added)], ignore_index=True)
    if (
        (
            units.groupby("model_entity")[
                ["fuel", "region_id", "reporting_bucket"]
            ].nunique()
            > 1
        )
        .any()
        .any()
    ):
        raise ValueError("inconsistent fleet event membership")
    return units


def encode(obj):
    return json.dumps(
        obj, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def guarded_write(path, payload, guard=None):
    path = Path(path)
    (guard or DiskGuard()).reserve(len(payload), label=path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(payload)
    Path(tmp.name).replace(path)
    return path


@lru_cache(1)
def _network_model(source_hashes):
    return network.calibrate()


def _sources():
    base = Path(__file__).parents[1]
    files = [
        ROSTER,
        COAL,
        CONFIG_DIR / "v2_4_locked.json",
        weather_sim.OUTPUT,
        network.CAPACITY,
        network.LEADING,
        LOCAL_MOUNTS.interconnectors_5min_parquet,
        base / "config.py",
        base / "promotion.py",
        base / "contracts/assumptions.py",
        base / "ingest/weather_spine.py",
    ]
    for module in ("layer1", "layer2", "layer25", "layer3", "analytics"):
        files.extend(sorted((base / module).glob("*.py")))
    return {str(p.relative_to(base.parent).as_posix()): sha256_file(p) for p in files}


@njit(parallel=True, cache=True)
def _half_hours(hourly):
    # Symmetric, slope-limited split preserving the hour's energy and extrema.
    n, days, hours, regions = hourly.shape
    out = np.empty((n, days, hours * 2, regions))
    for i in prange(n):
        for j in range(days):
            for h in range(hours):
                for r in range(regions):
                    v = hourly[i, j, h, r]
                    slope = 0.0
                    if 0 < h < hours - 1:
                        a = v - hourly[i, j, h - 1, r]
                        b = hourly[i, j, h + 1, r] - v
                        if a * b > 0:
                            slope = np.sign(a) * min(abs(a), abs(b)) * 0.25
                    out[i, j, 2 * h, r] = v - slope
                    out[i, j, 2 * h + 1, r] = v + slope
    return out


class Draws:
    """Shared donor dates and random numbers for the entire paired experiment."""

    def __init__(self, pack, n_paths, seed):
        if n_paths < 1:
            raise ValueError("positive n_paths required")
        self.n, self.seed = n_paths, seed
        year, quarter = map(int, pack.quarter.split("Q"))
        self.sources = _sources()
        cal = calendar.quarter_calendar(year, quarter)
        self.days = pd.DatetimeIndex(cal["NSW1"].nem_day.unique())
        self.dates = self.days.strftime("%Y-%m-%d").tolist()
        self.d = len(self.days)
        frame, idx, _, mismatch = weather_sim.scenarios(year, quarter, n_paths, seed)
        self.sampled = frame.index[::24].strftime("%Y-%m-%d").to_numpy()[idx].tolist()
        self.mismatches = mismatch.tolist()

        def trace(names):
            return frame[names].to_numpy().reshape(-1, 24, 5)[idx].astype(float)

        self.demand, self.wind, self.solar = [
            trace([r + "__" + v for r in NEM_REGIONS])
            for v in ("demand", "wind_cf", "solar_cf")
        ]
        self.temperature = trace(
            [r[:-1] + "_" + calendar.ZONES[r] + "__temperature_2m" for r in NEM_REGIONS]
        )
        roster = pd.read_csv(ROSTER)
        # Freeze the last complete dated cross section, excluding superseded generator/BDU IDs.
        units = roster[
            roster.active_in_stage_a & (roster.valid_to == roster.valid_to.max())
        ]
        self._base_units = units
        self._set_units(pack)
        model = _network_model(
            tuple(
                self.sources[p]
                for p in self.sources
                if p.endswith(".parquet") and "weather" not in p
            )
        )
        bounds = {
            (m, e): network.envelope(model, m, e)
            for m in self.days.month.unique()
            for e in (False, True)
        }
        self.bounds = np.array(
            [[bounds[m, e][:2] for e in (False, True)] for m in self.days.month]
        )
        self.base_loss = np.asarray(next(iter(bounds.values()))[2], float)
        self.loss = self.base_loss
        self._evening_limits = {}
        self._network_schedules = {}
        self.slot_starts = self.days.repeat(48) + pd.to_timedelta(
            np.tile(np.arange(48) * 30, self.d), unit="min"
        )

    def with_fleet(self, pack):
        """Retain sampled paths and the network cache when switching fleet coalitions."""
        from copy import copy

        other = copy(self)
        other._set_units(pack)
        return other

    def _set_units(self, pack):
        units = self._base_units
        self.base_ids = frozenset(units.DUID)
        self.units = (
            _event_units(units, pack)
            .sort_values(["model_entity", "DUID"])
            .reset_index(drop=True)
        )
        if self.units.DUID.duplicated().any():
            raise ValueError("ambiguous active DUID")
        self.first = np.flatnonzero(
            self.units.model_entity.ne(self.units.model_entity.shift())
        )
        self.entities = self.units.iloc[self.first][list(META)].reset_index(drop=True)
        if isinstance(pack, AssumptionPackV2):
            # A mixed residual pool cannot inherit its first member's controller.
            for field in ("station", "portfolio_resolved"):
                distinct = self.units.groupby("model_entity")[field].nunique()
                mixed = self.entities.model_entity.map(distinct) > 1
                self.entities.loc[mixed, field] = self.entities.loc[
                    mixed, "model_entity"
                ]
        self.reg = np.array([NEM_REGIONS.index(r) for r in self.entities.region_id])
        self.fuels = self.entities.fuel.to_numpy()
        self.vre = np.isin(self.fuels, ["wind", "solar"])
        self.bess = self.fuels == "battery"
        beta = pd.read_csv(COAL)
        beta = beta.drop_duplicates(
            "station", keep="first" if pack.quarter <= "2027Q2" else "last"
        )
        self.beta = (
            self.entities.station.map(
                beta.set_index("station").export_beta_prior_center
            )
            .fillna(0)
            .to_numpy()
        )

    def window(self, row, *, slots=False):
        dates = self.slot_starts if slots else self.days
        mask = (dates >= nem_time(row.start_nem)) & (
            dates < nem_time(row.end_exclusive_nem)
        )
        return mask.reshape(self.d, 48) if slots else mask

    def slot_limits(self, pack):
        """Return [day,48,side,edge] signed bounds and [day,48,edge] loss."""
        key = pack.network.model_dump_json()
        if key in self._network_schedules:
            return self._network_schedules[key]
        changes = getattr(pack.network, "windows", ())
        # Width depends on the coalition's own schedule, not the constructor
        # pack. A reference may have a seventh edge that the scenario removes.
        n = len(self.base_loss) + int(any(w.link == "EnergyConnect" for w in changes))
        bounds = np.zeros((self.d, 48, 2, n))
        losses = np.zeros((self.d, 48, n))
        evening = np.zeros(48, int)
        evening[SCAN] = 1
        bounds[..., : len(self.base_loss)] = self.bounds[:, evening]
        losses[..., : len(self.base_loss)] = self.base_loss
        for j, mapping in enumerate((pack.network.lower_mw, pack.network.upper_mw)):
            for name, value in mapping.items():
                if name not in network.LINKS[: len(self.base_loss)]:
                    raise ValueError(f"Unknown link {name}")
                bounds[:, :, j, network.LINKS.index(name)] = value
        for w in changes:
            j = network.LINKS.index(w.link)
            mask = self.window(w, slots=True)
            if not w.enabled:
                bounds[..., j][mask] = 0
                continue
            for side, value in enumerate((w.lower_mw, w.upper_mw)):
                if value is not None:
                    bounds[:, :, side, j][mask] = value
            if w.loss is not None:
                losses[..., j][mask] = w.loss
        if not np.all(np.isfinite(losses) & (losses >= 0) & (losses < 1)):
            raise ValueError("invalid scheduled loss")
        network.validate_links(bounds[:, :, 0], bounds[:, :, 1], losses[0, 0])
        bounds.setflags(write=False)
        losses.setflags(write=False)
        self._network_schedules[key] = bounds, losses
        return bounds, losses

    def evening_limits(self, pack):
        key = pack.network.model_dump_json()
        if key not in self._evening_limits:
            bounds = self.slot_limits(pack)[0][:, SCAN]
            width = bounds.shape[-1]
            self._evening_limits[key] = tuple(
                np.broadcast_to(
                    bounds[None, :, :, k], (self.n, self.d, 12, width)
                ).reshape(-1, width)
                for k in range(2)
            )
        return self._evening_limits[key]

    def limits(self, pack):
        """Legacy off-peak/evening view when both periods have uniform bounds."""
        bounds, _ = self.slot_limits(pack)
        for idx in (np.r_[0:30, 42:48], np.arange(30, 42)):
            if not np.all(bounds[:, idx] == bounds[:, idx[:1]]):
                raise ValueError("intraday bounds require slot_limits")
        return bounds[:, [0, 30]]

    def planned_mw(self, pack, *, outages_enabled=True, diagnostics=None):
        """Resolve [day,unit] registered MW, ramps and downward caps in order."""
        units = self.units
        cap = np.broadcast_to(
            units.registered_mw.to_numpy(float), (self.d, len(units))
        ).copy()
        for ev in getattr(getattr(pack, "fleet", None), "events", []):
            idx = np.flatnonzero(units.DUID.eq(ev.unit_id))
            if len(idx) != 1:
                raise ValueError(f"unregistered scenario unit {ev.unit_id}")
            j = idx[0]
            if ev.commission_date:
                age = (self.days - nem_time(ev.commission_date)).days
                ramp = np.clip((age + 1) / max(1, ev.ramp_days), 0, 1)
                cap[:, j] = ev.registered_mw * ramp
            if ev.retirement_exclusive:
                cap[self.days >= nem_time(ev.retirement_exclusive), j] = 0
        for name, extra in pack.vre.commissioning_mw.items():
            mask = ((units.model_entity == name) & units.is_vre_pool).to_numpy()
            if not mask.any():
                raise ValueError(f"Unknown VRE pool {name}")
            total = cap[:, mask].sum(1, keepdims=True)
            cap[:, mask] *= 1 + np.divide(
                extra, total, out=np.zeros_like(total), where=total > 0
            )
        if not outages_enabled:
            return cap
        keys = {"duid": "DUID", "station": "station", "entity": "model_entity"}
        pending = []
        for name, value in sorted(pack.outages.mt_pasa_mw.items()):
            scope = next(
                (k for k, col in keys.items() if units[col].eq(name).any()), None
            )
            if scope is None:
                raise ValueError(f"Unknown station or DUID {name}")
            pending.append((scope, name, value, np.ones(self.d, bool), None))
        for w in getattr(pack.outages, "windows", ()):
            pending.append((w.scope, w.id, w.remaining_mw, self.window(w), w))
        for scope, field in keys.items():
            for kind, name, value, days, window in pending:
                if kind != scope:
                    continue
                mask = units[field].eq(name).to_numpy()
                if not mask.any():
                    raise ValueError(f"Unknown {scope} {name}")
                selected = np.ix_(days, mask)
                before = cap[selected]
                total = before.sum(1, keepdims=True)
                ratio = np.divide(
                    value, total, out=np.ones_like(total), where=total > value
                )
                cap[selected] = before * ratio
                if diagnostics is not None:
                    reduction = float(
                        (total - cap[selected].sum(1, keepdims=True)).mean()
                    )
                    diagnostics.append(
                        dict(
                            lever="outages.windows" if window else "outages.mt_pasa_mw",
                            target=name,
                            scope=scope,
                            days=int(days.sum()),
                            affected_mw=reduction,
                            status="applied" if reduction > 0 else "ineffective",
                            reason="Mean reduction in planned MW on covered days",
                            start_nem=self.dates[np.flatnonzero(days)[0]],
                            end_exclusive_nem=(
                                self.days[np.flatnonzero(days)[-1]]
                                + pd.Timedelta(days=1)
                            )
                            .date()
                            .isoformat(),
                        )
                    )
        return cap

    def availability(self, pack, *, by_unit=False):
        """Apply common random outages to [day,unit] planned MW before heat.

        Return [path,day,entity], or [path,day,unit] for a DUID-level audit.
        """
        planned = self.planned_mw(pack)
        base = self.units.DUID.isin(self.base_ids).to_numpy()

        # A new DUID must not perturb any pre-existing station's RNG stream.
        def sample(mask, seed):
            return outages.simulate(
                planned[:, mask],
                self.units.station[mask],
                0.0,
                n=self.n,
                seed=seed,
                forced_rate=pack.outages.forced_outage_rate,
            )

        raw = sample(base, self.seed + 1)
        if not base.all():
            full = np.empty((self.n, self.d, len(base)))
            full[..., base] = raw
            for j in np.flatnonzero(~base):
                key = f"{self.seed}:{self.units.DUID.iloc[j]}".encode()
                full[..., j : j + 1] = sample(
                    [j], int.from_bytes(sha256(key).digest()[:8], "big")
                )
            raw = full
        return raw if by_unit else np.add.reduceat(raw, self.first, axis=2)


class ScenarioInputs:
    """Predictor interface. Daily MW [P,D,E], CF and net requirement [P,D,48,R]."""

    def __init__(self, draws, pack, available=None):
        self.draws = draws
        self.entities, self.dates = draws.entities, draws.dates
        self.seed = draws.seed
        self.fuel = fuel_inputs(pack, draws.days)
        w = pack.weather
        temperature = draws.temperature + w.temperature_delta_c
        # Illustrative local heating/cooling sensitivity around 20 C.
        delta = abs(temperature - 20) - abs(draws.temperature - 20)
        demand = draws.demand * w.demand_factor * np.maximum(0, 1 + 0.018 * delta)
        self.cf = {
            f: _half_hours(
                np.clip(getattr(draws, f) * getattr(pack.vre, f + "_cf_factor"), 0, 1)
            )
            for f in ("wind", "solar")
        }
        solar = np.maximum(0, np.sin(np.pi * ((np.arange(24) + 0.5) - 6) / 12))
        self.requirement = _half_hours(
            load_split.requirement(
                demand,
                0,
                pv_delta=solar[:, None] * w.btm_pv_delta_mw,
                btm_net_discharge_delta=w.btm_battery_net_discharge_delta_mw,
            )
        )
        maximum = temperature.max(axis=2)
        if getattr(w, "windows", None):
            # Split once. A shift at a half-hour boundary must not leak into
            # adjacent intervals via a changed interpolation slope.
            local_temp = np.repeat(temperature, 2, axis=2)
            for window in w.windows:
                r = NEM_REGIONS.index(window.region)
                active = draws.window(window, slots=True)
                t = local_temp[..., r][:, active]
                shifted = t + window.temperature_delta_c
                local_temp[..., r][:, active] = shifted
                base_demand = _half_hours(demand[..., r : r + 1])[..., 0][:, active]
                new_demand = (
                    base_demand
                    * window.demand_factor
                    * np.maximum(0, 1 + 0.018 * (abs(shifted - 20) - abs(t - 20)))
                )
                daylight = np.broadcast_to(solar.repeat(2), active.shape)[active]
                self.requirement[..., r][:, active] += (
                    new_demand
                    - base_demand
                    - daylight * window.btm_pv_delta_mw
                    - window.btm_battery_net_discharge_delta_mw
                )
            maximum = local_temp.max(2)
        heat = np.clip(1 - 0.01 * np.maximum(maximum - 38, 0), 0, 1)
        self.daily_mw = (
            draws.availability(pack) if available is None else available
        ) * heat[:, :, draws.reg]
        if (
            not np.isfinite(self.requirement).all()
            or not np.isfinite(self.daily_mw).all()
            or (self.daily_mw < 0).any()
            or any(not np.isfinite(cf).all() for cf in self.cf.values())
        ):
            raise ValueError("invalid demand, capacity or weather input")
        self.evening_requirement = self.requirement[:, :, SCAN].reshape(-1, 5)

    def block_mw(self, *, resource_limited=False):
        data = np.repeat(self.daily_mw[:, :, None, :], 5, axis=2)
        if not resource_limited:
            return data
        for e in np.flatnonzero(self.draws.vre):
            cf = self.cf[self.draws.fuels[e]][..., self.draws.reg[e]]
            for b, (_, start, end, _) in enumerate(DIURNAL_BLOCKS):
                data[:, :, b, e] *= cf[:, :, 2 * start : 2 * end].mean(axis=2)
        return data

    def block_frame(self):
        """Materialize Layer 2 scenario rows only for predictors that need them."""
        n, d = self.draws.n, self.draws.d
        size = len(self.entities)
        frame = self.entities.iloc[np.tile(np.arange(size), n * d * 5)].reset_index(
            drop=True
        )
        frame["path_id"] = np.repeat(np.arange(n), d * 5 * size)
        frame["calendar_date"] = np.tile(np.repeat(self.dates, 5 * size), n)
        frame["block_id"] = np.tile(np.repeat(BLOCKS, size), n * d)
        frame["maxavail_mw"] = self.block_mw().ravel()
        for name, curve in self.fuel.items():
            values = curve[:, self.draws.reg] if curve.ndim == 2 else curve[:, None]
            frame[name] = np.broadcast_to(values[:, None], (n, d, 5, size)).ravel()
        return frame


def vre_regimes(fuel, lgc):
    """Illustrative continuous merger of LGC-anchored offers with zero."""
    deep = 0.11 if fuel == "wind" else 0.07
    scale = lgc / (lgc + 3)
    return np.array(
        [deep, 0.17 * scale, 0.55 * scale, 0.95 - deep - 0.72 * scale, 0.05]
    )


class BaselineFleetPredictor:
    """Availability-scaled illustrative shares, with simple fuel and portfolio shifts."""

    model_id = "illustrative-fleet-v1"

    def predict(self, scenario_inputs, assumption_pack):
        x, pack = scenario_inputs, assumption_pack
        curves = fuel_inputs(pack, x.dates)
        quotes, groups = np.unique(
            np.column_stack(
                (curves["gas_aud_gj"], curves["coal_aud_t"], curves["lgc_aud_mwh"])
            ),
            axis=0,
            return_inverse=True,
        )
        shares = [self._fractions(x, pack, quote) for quote in quotes]
        return {
            "fractions": shares[0] if len(shares) == 1 else np.stack(shares)[groups]
        }

    def _fractions(self, x, pack, quote):
        f = pack.fuel
        curve = np.ones((5, len(x.entities), len(MW)))
        shifts = pack.priors.corporate_repricing_aud_mwh
        valid = (
            set(x.entities.station)
            | set(x.entities.model_entity)
            | set(x.entities.portfolio_resolved)
        )
        if shifts.keys() - valid:
            raise ValueError("Unknown corporate repricing key")
        for row in x.entities.itertuples():
            j = row.Index
            fuel = row.fuel
            shift = shifts.get(
                row.model_entity,
                shifts.get(row.station, shifts.get(row.portfolio_resolved, 0)),
            )
            p = PRICES * f.mlf_factor - shift
            if x.draws.vre[j]:
                lgc = quote[-1]
                weights = vre_regimes(fuel, lgc)
                centres = [-150, -lgc - 12, -lgc, 0, 55]
                cdf = np.clip(0.5 + (p[:, None] - centres) / [30, 20, 6, 1, 30], 0, 1)
                cdf[:, 3] = p >= 0
                curve[:, j, :10] = cdf @ weights
            elif fuel == "battery":
                curve[:, j, :10] = p >= 150
            else:
                base, width, minimum = {
                    "gas": (10 * quote[x.draws.reg[j]] + 35, 55, 0.035),
                    "black_coal": (
                        68 + 0.4 * x.draws.beta[j] * (quote[-2] - 110 / 0.65),
                        32,
                        0.47,
                    ),
                    "brown_coal": (42, 26, 0.65),
                    "liquid": (300, 75, 0),
                    "hydro": (
                        130
                        + (
                            120 * (0.5 - pack.priors.hydro_storage_fraction)
                            if row.region_id == "TAS1"
                            else 0
                        ),
                        60,
                        0.08,
                    ),
                }[fuel]
                centre = base + np.array([0, 5, -10, 18, 4])[:, None]
                economic = 1 / (1 + np.exp(np.clip((centre - p) / width, -60, 60)))
                curve[:, j, :10] = (
                    minimum * np.clip((p + 160) / 150, 0, 1) + (1 - minimum) * economic
                )
            curve[:, j, :11] *= 0.985
        return curve

    __call__ = predict


@njit(parallel=True, cache=True)
def _evening(available, fractions, regions, kinds, solar, wind, mode):
    """Factorized version of the entity-first calculation for flat block shapes."""
    n, d, e = available.shape
    out = np.zeros((n, d, 12, 3, 5))
    for i in prange(n):
        for day in range(d):
            # Match reconcile_entity_to_regional's exact addition order.
            # Even a one-ULP change at demand can flip a tight-day count.
            for j in range(e):
                r = regions[j]
                cap = available[i, day, j]
                for b in range(2):
                    start, stop = (0, 2) if b == 0 else (2, 12)
                    max_mw = cap * fractions[day, b, j, 11]
                    for k in range(3):
                        mw = cap * fractions[day, b, j, 6 + k]
                        if kinds[j] == 0 or mode == 1:
                            for t in range(start, stop):
                                out[i, day, t, k, r] += mw
                            continue
                        for t in range(start, stop):
                            cf = (
                                solar[i, day, t + 30, r]
                                if kinds[j] == 1
                                else wind[i, day, t + 30, r]
                            )
                            out[i, day, t, k, r] += (
                                min(mw, max_mw * cf) if mode == 0 else mw * cf
                            )
    return out


class Fleet:
    """Compact factorized baseline or full external Layer 2 block forecast."""

    def __init__(self, x, pack, predictor=None, *, include_lp_dispatch: bool = False):
        from .trained import check_curves

        self.include_lp_dispatch = _dispatch_setting(pack, include_lp_dispatch)
        self.x = x
        self.draws = d = x.draws
        model = resolve_predictor(predictor)
        self.illustrative = type(model) is BaselineFleetPredictor
        out = getattr(model, "predict", model)(x, pack)
        self.fractions = self.full = self.trained = None
        if hasattr(out, "regional") and hasattr(out, "path"):
            self.trained = out
            return
        if isinstance(out, dict) and "fractions" in out:
            self.fractions = np.asarray(out["fractions"], float)
            if (
                self.fractions.shape
                not in (
                    (5, len(d.entities), len(MW)),
                    (d.d, 5, len(d.entities), len(MW)),
                )
                or self.fractions.max() > 1
            ):
                raise ValueError("bad availability fractions")
            check_curves(self.fractions)
            return
        df = out.get("df", out) if isinstance(out, dict) else getattr(out, "df", out)
        df = pd.DataFrame(df).copy(deep=False)
        df["calendar_date"] = pd.to_datetime(df.calendar_date).dt.strftime("%Y-%m-%d")
        keys = ["path_id", "calendar_date", "block_id", "model_entity"]
        index = pd.MultiIndex.from_product(
            [range(d.n), d.dates, BLOCKS, d.entities.model_entity], names=keys
        )
        if len(df) != len(index):
            raise ValueError("incomplete predictor coverage")
        for key in META[1:5]:
            if not (
                df[key]
                == df.model_entity.map(d.entities.set_index("model_entity")[key])
            ).all():
                raise ValueError(f"predictor hierarchy mismatch: {key}")
        self.full = (
            df.set_index(keys, verify_integrity=True)
            .reindex(index)[list(MW)]
            .to_numpy(float)
            .reshape(d.n, d.d, 5, len(d.entities), len(MW))
        )
        check_curves(self.full)

    def path(self, path_id, resolution, *, vre_supply_mode="clip"):
        """Unrounded entity curves. Only the export boundary uses a binary MW grid."""
        return self._path(path_id, resolution, vre_supply_mode=vre_supply_mode)

    def export_path(self, path_id, resolution, *, vre_supply_mode="clip"):
        values = self.path(path_id, resolution, vre_supply_mode=vre_supply_mode)
        return export_grid(values)

    def _vre_cf(self, path_id):
        d = self.draws
        cf = np.empty((d.d, 48, d.vre.sum()))
        for j, e in enumerate(np.flatnonzero(d.vre)):
            cf[..., j] = self.x.cf[d.fuels[e]][path_id, :, :, d.reg[e]]
        return cf

    def vre_regime_totals(self):
        """Return submitted regime MWh and offered MWh by entity and block.

        Totals span the complete ensemble. Missing regime evidence stays
        missing. A ten-knot curve alone cannot identify the LGC peg.
        """
        if not self.illustrative:
            return getattr(self.trained, "regime_totals", {})
        d = self.draws
        lengths = np.array([b - a for _, a, b, _ in DIURNAL_BLOCKS])
        totals = {}
        for j in np.flatnonzero(d.vre):
            fractions = np.stack(
                [vre_regimes(d.fuels[j], lgc) for lgc in self.x.fuel["lgc_aud_mwh"]]
            )
            offered = (
                self.x.daily_mw[..., j].sum(0)[:, None] * self.fractions[..., j, 10]
            )
            totals[d.entities.model_entity.iloc[j]] = (
                lengths[:, None] * (offered.T @ fractions),
                lengths * offered.sum(0),
            )
        return totals

    def _path(self, path_id, resolution, *, vre_supply_mode="clip"):
        from .trained import evaluate_slots_from_blocks

        d = self.draws
        if self.trained is not None:
            if vre_supply_mode == "clip":
                return self.trained.path(path_id, resolution)
            return self.trained.path(
                path_id, resolution, vre_supply_mode=vre_supply_mode
            )
        if self.full is not None:
            blocks, cap = self.full[path_id], None
        else:
            blocks = np.broadcast_to(self.fractions, (d.d, 5, len(d.entities), 12))
            cap = self.x.daily_mw[path_id]
        return evaluate_slots_from_blocks(
            blocks,
            capacity_mw=cap,
            vre_mask=d.vre,
            cf=self._vre_cf(path_id),
            vre_supply_mode=vre_supply_mode,
            segments=resolution,
        )

    def regional(
        self, segments, columns, exclude_storage=False, *, vre_supply_mode="clip"
    ):
        """Average the same half-hour entity curves used by every path export."""
        from .trained import reconcile_entity_to_regional

        d = self.draws
        if self.trained is not None:
            if vre_supply_mode == "clip":
                return self.trained.regional(segments, columns, exclude_storage)
            return self.trained.regional(
                segments, columns, exclude_storage, vre_supply_mode=vre_supply_mode
            )
        return np.stack(
            [
                reconcile_entity_to_regional(
                    self.path(i, segments, vre_supply_mode=vre_supply_mode),
                    d.reg,
                    columns=columns,
                    exclude=d.bess if exclude_storage else None,
                )
                for i in range(d.n)
            ]
        )

    def evening_supply(self, *, vre_supply_mode="clip"):
        modes = ("clip", "submitted", "scale")
        if vre_supply_mode not in modes:
            raise ValueError("unknown vre_supply_mode")
        if self.fractions is None:
            return self.regional(
                [(i, i + 1) for i in range(30, 42)],
                RISK,
                vre_supply_mode=vre_supply_mode,
            )
        d = self.draws
        fractions = np.broadcast_to(self.fractions, (d.d, 5, len(d.entities), 12))
        return _evening(
            np.ascontiguousarray(self.x.daily_mw),
            np.ascontiguousarray(fractions[:, 2:4, :, :]),
            d.reg,
            np.where(d.fuels == "solar", 1, np.where(d.fuels == "wind", 2, 0)),
            self.x.cf["solar"],
            self.x.cf["wind"],
            modes.index(vre_supply_mode),
        )

    def screen(self, pack, supply=None, *, counts_only=False, use_network=None):
        """Return supply, selected margin and local margin for 15:00–21:00 NEM.

        Lean runs use Q_screen minus net requirement. Set use_network=True to
        request the separate algebraic fast_margin screen. Neither solves an LP.
        counts_only returns path-mean tight-day counts [price, region].
        """
        d = self.draws
        bounds, losses = d.slot_limits(pack)  # Validate inherited sides even locally.
        if supply is None:
            supply = self.evening_supply()
        if use_network is None:
            use_network = self.include_lp_dispatch
        if not use_network:
            local = algebraic_margin(supply, self.x.requirement[:, :, SCAN])
            if counts_only:
                return (local.min(axis=2) < 0).sum(axis=1).mean(axis=0)
            return supply, local, local
        lo, hi = d.evening_limits(pack)
        loss = losses[:, SCAN].reshape(-1, bounds.shape[-1])
        q = supply.reshape(-1, 3, 5)
        demand = self.x.evening_requirement
        if (loss == loss[0]).all():
            margins = fast_margin(q, demand, lo, hi, loss[0])
            coupled, isolated = margins.coupled, margins.isolated
        else:
            coupled, isolated = np.empty_like(q), np.empty_like(q)
            regimes, codes = np.unique(loss, axis=0, return_inverse=True)
            codes = np.tile(codes.ravel(), d.n)
            for k, factors in enumerate(regimes):
                rows = codes == k
                margins = fast_margin(
                    q[rows], demand[rows], lo[rows], hi[rows], factors
                )
                coupled[rows], isolated[rows] = margins.coupled, margins.isolated
        coupled = coupled.reshape(supply.shape)
        if counts_only:
            return (coupled.min(axis=2) <= -1e-7).sum(axis=1).mean(axis=0)
        coupled[abs(coupled) < 1e-7] = 0
        return supply, coupled, isolated.reshape(supply.shape)

    def dispatch(self, pack):
        """Sustained 17-step day with SOC carry and one $150 battery tranche."""
        if not self.include_lp_dispatch:
            raise ValueError("LP dispatch is disabled for this fleet")
        _dispatch_setting(pack, True)
        from .trained import reconcile_entity_to_regional
        from bidstack.layer25.bess_soc import clear_storage, Battery
        from bidstack.layer25.coupled_lp import CoupledLP

        d = self.draws
        segments = (
            [(0, 12), (12, 18), (18, 30)]
            + [(i, i + 1) for i in range(30, 42)]
            + [(42, 44), (44, 48)]
        )
        steps = np.tile([(b - a) / 2 for a, b in segments], d.d)
        bounds = d.limits(pack)[:, [int(30 <= a < 42) for a, _ in segments]]
        lower, upper = [bounds[:, :, i].reshape(-1, 1, len(d.loss)) for i in range(2)]

        def times(a):
            return a.reshape(d.n, len(steps), *a.shape[3:]).swapaxes(0, 1)

        q = np.empty((d.n, d.d, len(segments), 11, len(NEM_REGIONS)))
        storage = np.empty(q.shape[:3] + (len(NEM_REGIONS),))
        for i in range(d.n):
            # Use the same entity reduction as the screen. The legacy policy
            # accepts one offered-MW vector at A$150 for each regional pool.
            entities = self.path(i, segments)
            q[i] = reconcile_entity_to_regional(
                entities, d.reg, columns=range(11), exclude=d.bess
            )
            storage[i] = reconcile_entity_to_regional(
                entities, d.reg, columns=[10], exclude=~d.bess
            )[..., 0, :]
        offers = times(storage)
        tranches = np.diff(times(q).swapaxes(-1, -2), axis=-1, prepend=0.0)
        del q
        demand = times(
            np.stack(
                [self.x.requirement[:, :, a:b].mean(axis=2) for a, b in segments],
                axis=2,
            )
        )
        power = np.broadcast_to(offers.max(axis=(0, 1)), (d.n, 5))
        battery = Battery(power, 2 * power, power)
        # This sustained diagnostic groups nonpositive offers at zero. Negative
        # costs otherwise reward circulating energy just to dissipate losses.
        # The offer stack and price-specific feasibility screen remain intact.
        tranches[..., 3] += tranches[..., :3].sum(axis=-1)
        tranches[..., :3] = 0.0
        solver = CoupledLP(d.loss)
        dispatch, energy = clear_storage(
            solver,
            battery,
            np.maximum(0, tranches),
            demand,
            lower,
            upper,
            offers,
            offers,
            dt=steps,
        )
        return dict(
            steps_per_day=len(segments),
            duration_hours=2,
            initial_soc_fraction=0.5,
            nonpositive_price_floor=0,
            tranche_aud_mwh=150,
            mean_final_mwh=energy[-1].mean(axis=0).round(6).tolist(),
            mean_unserved_mwh=(dispatch.unserved * steps[:, None, None])
            .sum(axis=0)
            .mean(axis=0)
            .round(6)
            .tolist(),
            mean_flow_mw=np.average(dispatch.flow.mean(axis=1), axis=0, weights=steps)
            .round(6)
            .tolist(),
        )


def resolve_predictor(predictor=None, manifest=None):
    if predictor is not None:
        return predictor
    name = manifest["predictor"] if manifest else None
    if name == BaselineFleetPredictor.model_id:
        return BaselineFleetPredictor()
    from .trained import StageAPredictor

    if name is None:
        return StageAPredictor()
    if name.startswith("stage-a:"):
        _, key, lead = name.split(":")
        return StageAPredictor(int(lead), key)
    raise ValueError("provide the original predictor for replay")


def _model_id(predictor):
    if predictor is None or type(predictor) is BaselineFleetPredictor:
        return BaselineFleetPredictor.model_id
    return str(
        getattr(
            predictor,
            "model_id",
            getattr(predictor, "__qualname__", type(predictor).__qualname__),
        )
    )


def scenario_audit(fleet, pack, reference):
    """Resolved v2 coverage and exposure. MW denotes support, never attributed gain."""
    d, x = fleet.draws, fleet.x
    days = d.d
    rows = []
    planned = d.planned_mw(pack, diagnostics=rows)
    route = getattr(fleet.trained, "routes", {})
    prior = fuel_inputs(reference, d.days)
    daily = x.daily_mw.mean(0)

    def add(lever, target, status, mw, reason, **extra):
        rows.append(
            dict(
                lever=lever,
                target=target,
                status=status,
                affected_mw=float(mw),
                reason=reason,
                **extra,
            )
        )

    def fuel_exposure(lever, region, eligible, changed, explicit=False):
        if not changed.any() and not explicit:
            return
        target = NEM_REGIONS[region]
        mask = (d.reg == region) & eligible
        active = changed if changed.any() else np.ones(days, bool)
        mw = daily[active].mean(0)
        model = route.get(target, "illustrative" if fleet.illustrative else "external")
        exposure = float(mw[mask].sum())
        if not exposure or model == "external":
            add(
                lever,
                target,
                "unsupported",
                exposure,
                "No eligible MW or no declared predictor response",
                route=model,
            )
            return
        responsive = mask.copy()
        thermal = lever != "fuel.lgc_curve"
        # The lean B1 variants project LGC regimes but never reprice thermal bids.
        if thermal and (model == "B1" or model.startswith("B1_")):
            responsive[:] = False
        if model == "C1" and thermal:
            responsive &= d.entities.cohort_tier.eq("flagship").to_numpy()
        if model == "illustrative" and lever in ("fuel.fx_curve", "fuel.coal_curve"):
            responsive &= (d.fuels == "black_coal") & (d.beta != 0)
        if not changed.any():
            responsive[:] = False
        for selected, state, reason in (
            (responsive, "applied", "Quote consumed by the eligible model route"),
            (
                mask & ~responsive,
                "ineffective",
                "Unchanged quote or insensitive route (including B1 thermal)",
            ),
        ):
            if selected.any() and mw[selected].sum() > 0:
                add(
                    lever,
                    target,
                    state,
                    mw[selected].sum(),
                    reason,
                    route=model,
                    days=int(active.sum()),
                )

    for r, name in enumerate(NEM_REGIONS):
        fuel_exposure(
            "fuel.gas_by_region_aud_gj",
            r,
            d.fuels == "gas",
            x.fuel["gas_aud_gj"][:, r] != prior["gas_aud_gj"][:, r],
            name in pack.fuel.gas_by_region_aud_gj,
        )
        for lever, field, mask in (
            ("fx_curve", "aud_usd", np.isin(d.fuels, ["black_coal", "brown_coal"])),
            (
                "coal_curve",
                "coal_usd_t",
                np.isin(d.fuels, ["black_coal", "brown_coal"]),
            ),
            ("lgc_curve", "lgc_aud_mwh", d.vre),
        ):
            fuel_exposure(
                "fuel." + lever,
                r,
                mask,
                x.fuel[field] != prior[field],
                bool(getattr(pack.fuel, lever)),
            )
        if (
            name == "TAS1"
            and pack.fuel.gas_by_region_aud_gj
            and name not in pack.fuel.gas_by_region_aud_gj
        ):
            gas = (d.reg == r) & (d.fuels == "gas")
            add(
                "fuel.gas_by_region_aud_gj",
                name,
                "unsupported",
                daily[:, gas].sum(1).mean(),
                "No TAS1 quote supplied. Scalar gas is a scenario proxy.",
            )
    exposure = daily.mean(axis=0)
    for lever, selector in (
        ("fuel.mlf_factor", np.ones(len(d.reg), bool)),
        ("vre.wind_cf_factor", d.fuels == "wind"),
        ("vre.solar_cf_factor", d.fuels == "solar"),
        ("outages.forced_outage_rate", np.ones(len(d.reg), bool)),
        ("priors.hydro_storage_fraction", (d.fuels == "hydro") & (d.reg == 4)),
    ):
        pillar, field = lever.split(".")
        if getattr(getattr(pack, pillar), field) == getattr(
            getattr(reference, pillar), field
        ):
            continue
        mw = exposure[selector].sum()
        state = "applied" if mw > 0 else "unsupported"
        if lever == "priors.hydro_storage_fraction" and route.get("TAS1") == "B1":
            state = "ineffective"
        add(
            lever,
            "TAS1" if pillar == "priors" else "NEM",
            state,
            mw,
            (
                "Mean available MW in the eligible fleet"
                if state == "applied"
                else "No eligible capacity or insensitive route"
            ),
        )
    for field in (
        "temperature_delta_c",
        "demand_factor",
        "btm_pv_delta_mw",
        "btm_battery_net_discharge_delta_mw",
    ):
        if getattr(pack.weather, field) != getattr(reference.weather, field):
            add(
                "weather." + field,
                "NEM",
                "applied",
                x.requirement.sum(-1).mean(),
                "Mean regional requirement summed across the NEM",
            )
    for name, amount in pack.vre.commissioning_mw.items():
        add(
            "vre.commissioning_mw",
            name,
            "applied" if amount else "ineffective",
            amount,
            "Additional registered MW",
        )
    # Mirror the predictor's entity > station > portfolio precedence.
    shifts = pack.priors.corporate_repricing_aud_mwh
    for key, shift in shifts.items():
        consumed = np.array(
            [
                next(
                    (
                        name
                        for name in (
                            row.model_entity,
                            row.station,
                            row.portfolio_resolved,
                        )
                        if name in shifts
                    ),
                    None,
                )
                == key
                for row in d.entities.itertuples()
            ]
        )
        mw = exposure[consumed].sum()
        add(
            "priors.corporate_repricing_aud_mwh",
            key,
            "applied" if shift and mw else "ineffective",
            mw,
            "Mean available MW after entity, station and portfolio precedence",
        )
    for ev in pack.fleet.events:
        j = d.units.DUID.eq(ev.unit_id)
        mw = d.planned_mw(pack, outages_enabled=False)[:, j].ravel()
        old = d.units.registered_mw[j].iloc[0]
        change = np.abs(mw - old)
        add(
            "fleet.events",
            ev.unit_id,
            "applied" if change.any() else "ineffective",
            float(change.max() if change.any() else mw.max()),
            "Peak dated nameplate exposure",
            days=int(np.count_nonzero(change)),
            scheduled_mw=mw.tolist(),
        )
        if ev.duration_h is not None:
            add(
                "fleet.duration_h",
                ev.unit_id,
                "unsupported",
                mw.max(),
                "Duration is recorded only. Offer depth has no energy or SOC constraint.",
            )
    for w in pack.weather.windows:
        region = NEM_REGIONS.index(w.region)
        active = d.window(w, slots=True)
        mw = x.requirement[..., region][:, active].mean()
        changed = (
            w.temperature_delta_c != 0
            or w.demand_factor != 1
            or w.btm_pv_delta_mw != 0
            or w.btm_battery_net_discharge_delta_mw != 0
        )
        add(
            "weather.windows",
            w.region,
            "applied" if changed else "ineffective",
            abs(mw),
            "Mean requirement exposed before coupling",
            slots=int(active.sum()),
            start_nem=w.start_nem,
            end_exclusive_nem=w.end_exclusive_nem,
        )
    bounds, loss = d.slot_limits(pack)
    base_bounds, base_loss = d.slot_limits(reference)
    for side, field in enumerate(("lower_mw", "upper_mw")):
        for name in getattr(pack.network, field):
            j = network.LINKS.index(name)
            change = abs(bounds[:, :, side, j] - base_bounds[:, :, side, j]).max()
            add(
                "network." + field,
                name,
                "applied" if change else "ineffective",
                change,
                "Peak change in resolved directional bound",
            )
    for w in pack.network.windows:
        j = network.LINKS.index(w.link)
        active = d.window(w, slots=True)
        envelope = bounds[..., j][active]
        previous = (
            base_bounds[..., j][active]
            if j < base_bounds.shape[-1]
            else np.zeros_like(envelope)
        )
        old_loss = base_loss[..., j][active] if j < base_loss.shape[-1] else 0
        delta = abs(envelope - previous).max()
        loss_changed = np.any(
            (loss[..., j][active] != old_loss) & (abs(envelope).max(-1) > 0)
        )
        add(
            "network.windows",
            w.link,
            "applied" if delta or loss_changed else "ineffective",
            delta if delta else abs(envelope).max(),
            "Peak signed bound change or loss-exposed MW. Local margins exclude transfers.",
            slots=int(active.sum()),
            start_nem=w.start_nem,
            end_exclusive_nem=w.end_exclusive_nem,
        )
    # Store repeated daily network templates once. Each slot contains
    # [signed lower MW, signed upper MW, loss] in manifest link order.
    templates, codes = np.unique(
        np.concatenate([bounds, loss[:, :, None, :]], axis=2),
        axis=0,
        return_inverse=True,
    )
    capacities, capacity_codes = np.unique(planned, axis=0, return_inverse=True)
    schedule = dict(
        fuel={k: v.tolist() for k, v in x.fuel.items()},
        planned_mw=dict(
            duid=d.units.DUID.tolist(),
            day_template=capacity_codes.ravel().tolist(),
            templates=capacities.tolist(),
            basis="Daily registered MW after ramps, retirements and downward caps, before forced outages and heat.",
        ),
        network=dict(
            day_template=codes.ravel().tolist(),
            templates=templates.tolist(),
            axes=["template", "half_hour", "lower_upper_loss", "link"],
        ),
        windows={
            k: getattr(pack, k).model_dump()["windows"]
            for k in ("outages", "weather", "network")
        },
        fleet=pack.fleet.model_dump(),
    )
    return dict(
        resolved_schedule=schedule,
        schedule_sha256=digest(schedule),
        lever_diagnostics=rows,
    )


def _offer_summary(fleet):
    """Compute both bases from the same submitted slots, one path at a time.

    Blocks are in DIURNAL_BLOCKS order. The evening scan includes the last
    hour of B3, so it is measured directly on slots 30..41, separately from B4.
    """
    from .trained import (
        _reduce_slots,
        evaluate_slots_from_blocks,
        incremental_tranches,
        reconcile_entity_to_regional,
    )

    d = fleet.draws
    evening = np.empty((d.n, d.d, 12, len(RISK), len(NEM_REGIONS)))
    submitted = np.empty((d.n, len(RISK), len(NEM_REGIONS)))
    means = {
        mode: np.zeros((len(BLOCKS), len(MW), len(NEM_REGIONS)))
        for mode in ("submitted", "clip")
    }
    for i in range(d.n):
        slots = fleet.path(i, "hh", vre_supply_mode="submitted")
        for mode, total in means.items():
            if mode == "clip":
                slots = evaluate_slots_from_blocks(
                    slots, vre_mask=d.vre, cf=fleet._vre_cf(i)
                )
            blocks = _reduce_slots(slots, "block")
            total += reconcile_entity_to_regional(blocks, d.reg).mean(0)
            scan = reconcile_entity_to_regional(slots[:, SCAN], d.reg, columns=RISK)
            if mode == "submitted":
                submitted[i] = scan.mean((0, 1))
            else:
                evening[i] = scan
    curves = {}
    for mode, values in means.items():
        values /= d.n
        tranches = incremental_tranches(values.swapaxes(-2, -1))
        curves[mode] = dict(mw=values.tolist(), open_tail_mw=tranches[..., -1].tolist())

    # B3 peg depth is submitted VRE MW, not an interpolation between two knots.
    regimes = fleet.vre_regime_totals()
    _, start, end, _ = DIURNAL_BLOCKS[2]
    hours = d.n * d.d * (end - start)
    peg, support = [], []
    for r in range(len(NEM_REGIONS)):
        ids = np.flatnonzero(d.vre & (d.reg == r))
        keys = [
            d.entities.model_entity.iloc[j]
            for j in ids
            if fleet.x.daily_mw[..., j].any()
        ]
        supported = all(
            k in regimes and np.isfinite(regimes[k][0][2]).all() for k in keys
        )
        peg.append(
            float(sum(regimes[k][0][2, 2] for k in keys) / hours) if supported else None
        )
        support.append(
            float(sum(regimes[k][1][2] for k in keys) / hours) if supported else None
        )
    return evening, dict(
        blocks=BLOCKS,
        block_curve_axes=["block", "column", "region"],
        mean_block_curves=curves,
        mean_submitted_depth_mw=submitted.mean(0).tolist(),
        solar_trough_prices=SOLAR_KNOTS,
        mean_solar_trough_depth_mw=means["submitted"][2, SOLAR].tolist(),
        mean_resource_limited_solar_trough_depth_mw=means["clip"][2, SOLAR].tolist(),
        mean_lgc_pegged_mw=peg,
        mean_lgc_offered_mw=support,
        solar_trough_basis="09:00–16:00 NEM. Submitted MW at -50, -15 and 0 AUD/MWh. Peg MW use submitted regime support.",
    )


def _simulate(
    pack,
    seed,
    n_paths,
    predictor,
    include_lp_dispatch: bool = False,
    *,
    reference=None,
    reference_manifest_sha256=None,
):
    from .trained import reconcile_entity_to_regional

    include_lp_dispatch = _dispatch_setting(pack, include_lp_dispatch)
    predictor = resolve_predictor(predictor)
    d = Draws(pack, n_paths, seed)
    fleet = Fleet(
        ScenarioInputs(d, pack),
        pack,
        predictor,
        include_lp_dispatch=include_lp_dispatch,
    )
    supply, offers = _offer_summary(fleet)
    _, margin, isolated = fleet.screen(pack, supply)
    dated = isinstance(pack, AssumptionPackV2)
    if reference is None:
        reference = load_pack().model_copy(update={"quarter": pack.quarter})
        if dated:
            reference = as_v2(reference)
    risk, chosen = summarize_risk(margin, isolated)
    if not include_lp_dispatch:
        # summarize_risk selects paths from its first panel. Keep only that
        # panel and give the local calculation its own explicit public name.
        risk = [dict(row, mode="algebraic") for row in risk if row["mode"] == "coupled"]
    paths = {}
    for name, i in chosen.items():
        blocks = fleet.path(i, "block") if dated else fleet.export_path(i, "block")
        regional = reconcile_entity_to_regional(blocks, d.reg).swapaxes(-2, -1)
        paths[name] = dict(
            path_id=i,
            daily_min_mw=margin[i].min(axis=1).tolist(),
            tight_index=margin[i].argmin(axis=1).tolist(),
            mean_blocks=regional.mean(axis=0).tolist(),
        )
    depth = supply.mean(axis=(1, 2))
    result = dict(
        schema="bidstack-forward-v2" if dated else "bidstack-forward-v1",
        quarter=pack.quarter,
        assumption_pack=pack.model_dump(),
        reference=reference.model_dump(),
        reference_manifest_sha256=reference_manifest_sha256,
        reference_pack_sha256=digest(reference.model_dump()),
        scenario_pack_sha256=digest(pack.model_dump()),
        links=network.LINKS[: d.slot_limits(pack)[0].shape[-1]],
        lp_dispatch_enabled=include_lp_dispatch,
        solver="legacy-17-step" if include_lp_dispatch else None,
        qualification=(
            "AEMO limits are dispatch-solution outputs, not secure transfer ratings. "
            + (
                "The transport screen omits AC and loop-flow constraints."
                if include_lp_dispatch
                else "Signed network schedules are reported separately. Local margins exclude transfers and storage energy constraints."
            )
        ),
        seed=seed,
        n_paths=n_paths,
        predictor=_model_id(predictor),
        routes=getattr(predictor, "routes", {}),
        lift_audit=getattr(fleet.trained, "audit", None),
        sources=d.sources,
        dates=d.dates,
        sampled_dates=d.sampled,
        calendar_mismatches=d.mismatches,
        risk=risk,
        paths=paths,
        regions=NEM_REGIONS,
        prices=KNOTS,
        columns=MW,
        mean_depth_mw=depth.mean(axis=0).tolist(),
        vre_supply_mode="clip",
        **offers,
        mean_resource_limited_depth_mw=depth.mean(axis=0).tolist(),
        mean_algebraic_margin_mw=isolated.mean(axis=(0, 1, 2)).tolist(),
        margin_mode="coupled" if include_lp_dispatch else "algebraic",
        risk_basis=(
            "Instantaneous resource-limited evening supply with algebraic transfers"
            if include_lp_dispatch
            else "15:00–21:00 NEM. Regional resource-limited Q_screen minus demand, before transfers"
        ),
        depth_quantiles_mw=np.quantile(depth, [0.1, 0.5, 0.9], axis=0).tolist(),
        coupled_lp=fleet.dispatch(pack) if include_lp_dispatch else None,
    )
    if dated:
        result.update(scenario_audit(fleet, pack, reference))
    return result


def read_manifest(path):
    path = Path(path)
    data = path.read_bytes()
    if sha256(data).hexdigest() != path.with_suffix(".sha256").read_text().strip():
        raise ValueError("manifest SHA-256 mismatch")
    return json.loads(data)


def restore(manifest, predictor=None):
    predictor = resolve_predictor(predictor, manifest)
    if _model_id(predictor) != manifest["predictor"]:
        raise ValueError("provide the original predictor for replay")
    pack = as_pack(manifest["assumption_pack"])
    draws = Draws(pack, manifest["n_paths"], manifest["seed"])
    if (
        draws.sources != manifest["sources"]
        or draws.sampled != manifest["sampled_dates"]
    ):
        raise ValueError("replay inputs have changed")
    return Fleet(
        ScenarioInputs(draws, pack),
        pack,
        predictor,
        include_lp_dispatch=manifest.get(
            "lp_dispatch_enabled", manifest.get("coupled_lp") is not None
        ),
    )


class QuarterlyForecastEngine:
    def __init__(self, output_dir=None, *, guard=None):
        self._default_output = output_dir is None
        self.output_dir = DATA_DIR / "runs" if output_dir is None else Path(output_dir)
        self._custom_guard = guard
        self.guard = guard or DiskGuard(
            root=(
                DATA_DIR
                if self.output_dir.resolve().is_relative_to(DATA_DIR)
                else self.output_dir
            )
        )

    def run_v25(
        self,
        assumption_pack,
        *,
        seed,
        n_paths=200,
        predictor=None,
        include_lp_dispatch: bool = False,
        reference_manifest=None,
    ):
        """Run the dated contract, upgrading a 1.0 input without enabling LP."""
        return self.run(
            as_v2(as_pack(assumption_pack)),
            seed=seed,
            n_paths=n_paths,
            predictor=predictor,
            include_lp_dispatch=include_lp_dispatch,
            reference_manifest=reference_manifest,
        )

    def run(
        self,
        assumption_pack,
        *,
        seed,
        n_paths=200,
        predictor=None,
        include_lp_dispatch: bool | None = None,
        run_coupled_lp: bool | None = None,
        reference_manifest=None,
    ):
        """Default to algebraic v2. Only omitted v1 flags retain legacy dispatch.

        run_coupled_lp is the original keyword. Explicit False disables dispatch
        for either schema. Conflicting values are rejected before simulation.
        """
        pack = as_pack(assumption_pack)
        enabled = _dispatch_setting(pack, include_lp_dispatch, run_coupled_lp)
        predictor = resolve_predictor(predictor)
        reference = checksum = None
        if isinstance(pack, AssumptionPackV2) and reference_manifest is None:
            baseline = as_v2(load_pack().model_copy(update={"quarter": pack.quarter}))
            if pack != baseline:
                # The comparison gets its own immutable, content-addressed
                # manifest. A baseline identifies itself by its file hash.
                reference_manifest = self.run(
                    baseline,
                    seed=seed,
                    n_paths=n_paths,
                    predictor=predictor,
                    include_lp_dispatch=enabled,
                )
        if reference_manifest is not None:
            source = Path(reference_manifest)
            ref = read_manifest(source)
            checksum = sha256_file(source)
            if (
                ref["quarter"] != pack.quarter
                or ref["seed"] != seed
                or ref["n_paths"] != n_paths
                or ref["predictor"] != _model_id(predictor)
                or ref["sources"] != _sources()
            ):
                raise ValueError(
                    "reference manifest does not match run settings or sources"
                )
            reference = as_pack(ref["assumption_pack"])
        payload = encode(
            _simulate(
                pack,
                seed,
                n_paths,
                predictor,
                enabled,
                reference=reference,
                reference_manifest_sha256=checksum,
            )
        )
        checksum = sha256(payload).hexdigest()
        output, guard = self.output_dir, self.guard
        if self._default_output and isinstance(pack, AssumptionPackV2):
            root = DATA_DIR.with_name("bidstack_v25_lean")
            output, guard = root / "runs", self._custom_guard or DiskGuard(root=root)
        path = output / checksum / "manifest.json"
        guard.reserve(len(payload) + 64, label="quarterly bundle")
        guarded_write(path.with_suffix(".sha256"), checksum.encode(), guard)
        return guarded_write(path, payload, guard)

    def replay_run(self, manifest_path, *, predictor=None):
        return replay_run(
            manifest_path,
            predictor=predictor,
            output_dir=None if self._default_output else self.output_dir,
        )


def replay_run(manifest_path, *, predictor=None, output_dir=None):
    m = read_manifest(manifest_path)
    predictor = resolve_predictor(predictor, m)
    if _model_id(predictor) != m["predictor"]:
        raise ValueError("provide the original predictor for replay")
    payload = encode(
        _simulate(
            as_pack(m["assumption_pack"]),
            m["seed"],
            m["n_paths"],
            predictor,
            m.get("lp_dispatch_enabled", m.get("coupled_lp") is not None),
            reference=as_pack(m["reference"]),
            reference_manifest_sha256=m.get("reference_manifest_sha256"),
        )
    )
    if payload != Path(manifest_path).read_bytes():
        raise ValueError("replay differs from signed manifest")
    if output_dir is None:
        return Path(manifest_path)
    dest = Path(output_dir) / sha256(payload).hexdigest() / "manifest.json"
    guarded_write(dest.with_suffix(".sha256"), sha256(payload).hexdigest().encode())
    return guarded_write(dest, payload)
