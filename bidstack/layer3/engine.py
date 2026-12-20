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
from bidstack.contracts.assumptions import AssumptionPack, load_pack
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
HOUR_BLOCK = np.repeat(np.arange(5), [b - a for _, a, b, _ in DIURNAL_BLOCKS])
SCAN = slice(30, 42)
PRICES = np.array(RRN_PRICE_KNOTS)
REGIMES = ("s_deep", "s_sub_lgc", "s_lgc_pegged", "s_zero", "s_pos")


def as_pack(pack):
    if isinstance(pack, (str, Path)):
        return load_pack(pack)
    return AssumptionPack.model_validate(
        pack.model_dump() if isinstance(pack, AssumptionPack) else pack
    )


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


@njit(parallel=True)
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
        self.units = units.sort_values(["model_entity", "DUID"]).reset_index(drop=True)
        if self.units.DUID.duplicated().any():
            raise ValueError("ambiguous active DUID")
        self.first = np.flatnonzero(
            self.units.model_entity.ne(self.units.model_entity.shift())
        )
        self.entities = self.units.iloc[self.first][list(META)].reset_index(drop=True)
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
        self.loss = next(iter(bounds.values()))[2]
        self._evening_limits = {}

    def evening_limits(self, pack):
        key = encode(pack.network.model_dump())
        if key not in self._evening_limits:
            bounds = self.limits(pack)[:, 1]
            self._evening_limits[key] = tuple(
                np.broadcast_to(
                    bounds[None, :, None, k], (self.n, self.d, 12, len(self.loss))
                ).reshape(-1, len(self.loss))
                for k in range(2)
            )
        return self._evening_limits[key]

    def limits(self, pack):
        bounds = self.bounds.copy()
        for j, mapping in enumerate((pack.network.lower_mw, pack.network.upper_mw)):
            for name, value in mapping.items():
                if name not in network.LINKS[: len(self.loss)]:
                    raise ValueError(f"Unknown link {name}")
                bounds[:, :, j, network.LINKS.index(name)] = value
        network.validate_links(bounds[:, :, 0], bounds[:, :, 1], self.loss)
        return bounds

    def availability(self, pack):
        units = self.units
        cap = units.registered_mw.to_numpy(copy=True)
        for name, extra in pack.vre.commissioning_mw.items():
            mask = (units.model_entity == name) & units.is_vre_pool
            if not mask.any():
                raise ValueError(f"Unknown VRE pool {name}")
            cap[mask] *= 1 + extra / cap[mask].sum()
        for name, value in sorted(pack.outages.mt_pasa_mw.items()):
            mask = (
                (units.model_entity == name)
                | (units.station == name)
                | (units.DUID == name)
            )
            if not mask.any():
                raise ValueError(f"Unknown station or DUID {name}")
            if cap[mask].sum() > value:
                cap[mask] *= value / cap[mask].sum()
        # Use the same seed for every coalition, independent of weather tilts.
        raw = outages.simulate(
            np.broadcast_to(cap, (self.d, len(cap))),
            units.station,
            0.0,
            n=self.n,
            seed=self.seed + 1,
            forced_rate=pack.outages.forced_outage_rate,
        )
        return np.add.reduceat(raw, self.first, axis=2)


class ScenarioInputs:
    """Predictor interface. Daily MW [P,D,E], CF and net requirement [P,D,48,R]."""

    def __init__(self, draws, pack, available=None):
        self.draws = draws
        self.entities, self.dates = draws.entities, draws.dates
        self.seed = draws.seed
        w = pack.weather
        temperature = draws.temperature + w.temperature_delta_c
        heat = np.clip(1 - 0.01 * np.maximum(temperature.max(axis=2) - 38, 0), 0, 1)
        self.daily_mw = (
            draws.availability(pack) if available is None else available
        ) * heat[:, :, draws.reg]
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

        self.evening_requirement = self.requirement[:, :, SCAN].reshape(-1, 5)

    def block_mw(self):
        data = np.repeat(self.daily_mw[:, :, None, :], 5, axis=2)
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
                lgc = f.lgc_aud_mwh
                weights = vre_regimes(fuel, lgc)
                centres = [-150, -lgc - 12, -lgc, 0, 55]
                cdf = np.clip(0.5 + (p[:, None] - centres) / [30, 20, 6, 1, 30], 0, 1)
                cdf[:, 3] = p >= 0
                curve[:, j, :10] = cdf @ weights
            elif fuel == "battery":
                curve[:, j, :10] = p >= 150
            else:
                base, width, minimum = {
                    "gas": (10 * f.gas_aud_gj + 35, 55, 0.035),
                    "black_coal": (
                        68
                        + 0.4
                        * x.draws.beta[j]
                        * (f.coal_usd_t / f.aud_usd - 110 / 0.65),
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
        return {"fractions": curve}

    __call__ = predict


def _validate(values):
    if (
        not np.isfinite(values).all()
        or (values < 0).any()
        or (np.diff(values, axis=-1) < -1e-8).any()
    ):
        raise ValueError("expected monotone finite Q <= offered <= maxavail")


@njit(parallel=True)
def _evening(available, fractions, regions, kinds, solar, wind):
    """Collapse firm stations once per block and path-day, then add the two VRE pools."""
    n, d, e = available.shape
    out = np.empty((n, d, 12, 3, 5))
    for i in prange(n):
        for day in range(d):
            totals = np.zeros((2, 3, 3, 5))
            for j in range(e):
                for b in range(2):
                    for k in range(3):
                        totals[b, k, kinds[j], regions[j]] += (
                            available[i, day, j] * fractions[b, j, k]
                        )
            for t in range(12):
                b = int(t >= 2)
                for k in range(3):
                    for r in range(5):
                        out[i, day, t, k, r] = (
                            totals[b, k, 0, r]
                            + totals[b, k, 1, r] * solar[i, day, t + 30, r]
                            + totals[b, k, 2, r] * wind[i, day, t + 30, r]
                        )
    return out


class Fleet:
    """Compact factorized baseline or full external Layer 2 block forecast."""

    def __init__(self, x, pack, predictor=None):
        self.x = x
        self.draws = d = x.draws
        model = resolve_predictor(predictor)
        out = getattr(model, "predict", model)(x, pack)
        self.fractions = self.full = self.trained = None
        if hasattr(out, "regional") and hasattr(out, "path"):
            self.trained = out
            return
        if isinstance(out, dict) and "fractions" in out:
            self.fractions = np.asarray(out["fractions"], float)
            if (
                self.fractions.shape != (5, len(d.entities), len(MW))
                or self.fractions.max() > 1
            ):
                raise ValueError("bad availability fractions")
            _validate(self.fractions)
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
        _validate(self.full)

    def path(self, path_id, resolution):
        """Use the same exact binary MW grid for charts, exports and path summaries."""
        return np.rint(self._path(path_id, resolution) * 1024) / 1024

    def _path(self, path_id, resolution):
        d = self.draws
        if self.trained is not None:
            return self.trained.path(path_id, resolution)
        if self.full is not None:
            blocks = self.full[path_id]
            if resolution == "block":
                return blocks
            # Block-only forecasts have no supplied within-block shape.
            return (
                blocks[:, HOUR_BLOCK]
                if resolution == "hour"
                else blocks[:, np.repeat(HOUR_BLOCK, 2)[SCAN]]
            )
        hours = np.repeat(HOUR_BLOCK, 2)
        data = self.x.daily_mw[path_id, :, None, :, None] * self.fractions[hours]
        for e in np.flatnonzero(d.vre):
            data[:, :, e, :] *= self.x.cf[d.fuels[e]][path_id, :, :, d.reg[e], None]
        if resolution == "evening":
            return data[:, SCAN]
        hourly = (data[:, ::2] + data[:, 1::2]) * 0.5
        if resolution == "hour":
            return hourly
        if resolution == "block":
            return np.stack(
                [hourly[:, a:b].mean(axis=1) for _, a, b, _ in DIURNAL_BLOCKS], axis=1
            )
        raise ValueError(resolution)

    def regional(self, segments, columns, exclude_storage=False):
        """Sum entities within each path before any ensemble operation.

        Segments are [start,stop) half-hour indices within a single block.
        """
        d = self.draws
        if self.trained is not None:
            return self.trained.regional(segments, columns, exclude_storage)
        result = np.empty((d.n, d.d, len(segments), len(columns), 5))
        blocks = [HOUR_BLOCK[a // 2] for a, _ in segments]
        for r in range(5):
            take = (d.reg == r) & (~d.bess if exclude_storage else True)
            if self.full is not None:
                total = self.full[:, :, :, take, :].sum(axis=3)
                result[..., r] = total[:, :, blocks][:, :, :, columns]
                continue
            firm = take & ~d.vre
            mw = np.ascontiguousarray(self.x.daily_mw[:, :, firm])
            for b in set(blocks):
                base = mw @ self.fractions[b, firm][:, columns]
                for t, block in enumerate(blocks):
                    if block == b:
                        result[:, :, t, :, r] = base
            for e in np.flatnonzero(take & d.vre):
                cf = self.x.cf[d.fuels[e]][..., r]
                frac = self.fractions[:, e][:, columns]
                for t, (a, b) in enumerate(segments):
                    factor = cf[:, :, a] if b == a + 1 else cf[:, :, a:b].mean(axis=2)
                    result[:, :, t, :, r] += (self.x.daily_mw[:, :, e] * factor)[
                        ..., None
                    ] * frac[blocks[t]]
        return result

    def evening_supply(self):
        if self.fractions is None:
            return self.regional([(i, i + 1) for i in range(30, 42)], RISK)
        fuels = self.draws.fuels
        return _evening(
            np.ascontiguousarray(self.x.daily_mw),
            np.ascontiguousarray(self.fractions[2:4, :, 6:9]),
            self.draws.reg,
            np.where(fuels == "solar", 1, np.where(fuels == "wind", 2, 0)),
            self.x.cf["solar"],
            self.x.cf["wind"],
        )

    def screen(self, pack, supply=None, *, counts_only=False):
        d = self.draws
        if supply is None:
            supply = self.evening_supply()
        lo, hi = d.evening_limits(pack)
        margins = fast_margin(
            supply.reshape(-1, 3, 5),
            self.x.evening_requirement,
            lo,
            hi,
            d.loss,
        )
        coupled = margins.coupled.reshape(supply.shape)
        # The residual solver's absolute feasibility tolerance is 1e-7 MW.
        if counts_only:
            return (coupled.min(axis=2) <= -1e-7).sum(axis=1).mean(axis=0)
        coupled[abs(coupled) < 1e-7] = 0
        return supply, coupled, margins.isolated.reshape(supply.shape)

    def dispatch(self, pack):
        """Sustained 17-step day with SOC carry and one $150 battery tranche."""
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

        q = self.regional(segments, list(range(11)), exclude_storage=True)
        tranches = np.diff(times(q).swapaxes(-1, -2), axis=-1, prepend=0.0)
        del q
        demand = times(
            np.stack(
                [self.x.requirement[:, :, a:b].mean(axis=2) for a, b in segments],
                axis=2,
            )
        )
        offers = np.zeros_like(demand)
        for e in np.flatnonzero(d.bess):
            block = [HOUR_BLOCK[a // 2] for a, _ in segments]
            if self.trained is not None:
                unit = self.trained.shape[self.trained.groups, :, e, 10]
                fraction = np.stack(
                    [
                        (
                            unit[:, a - 6]
                            if b == a + 1
                            else unit[:, a // 2 : b // 2].mean(1)
                        )
                        for a, b in segments
                    ],
                    axis=1,
                )
                mw = self.x.daily_mw[:, :, e, None] * fraction
            elif self.full is None:
                mw = self.x.daily_mw[:, :, e, None] * self.fractions[block, e, 10]
            else:
                mw = self.full[:, :, :, e, 10][:, :, block]
            offers[:, :, d.reg[e]] += times(mw)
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


def _simulate(pack, seed, n_paths, predictor, run_coupled_lp):
    predictor = resolve_predictor(predictor)
    d = Draws(pack, n_paths, seed)
    fleet = Fleet(ScenarioInputs(d, pack), pack, predictor)
    supply, coupled, isolated = fleet.screen(pack)
    risk, chosen = summarize_risk(coupled, isolated)
    paths = {}
    for name, i in chosen.items():
        blocks = fleet.path(i, "block")
        regional = np.stack(
            [blocks[:, :, d.reg == r].sum(axis=2) for r in range(5)], axis=2
        )
        paths[name] = dict(
            path_id=i,
            daily_min_mw=coupled[i].min(axis=1).tolist(),
            tight_index=coupled[i].argmin(axis=1).tolist(),
            mean_blocks=regional.mean(axis=0).tolist(),
        )
    depth = supply.mean(axis=(1, 2))
    result = dict(
        schema="bidstack-forward-v1",
        quarter=pack.quarter,
        assumption_pack=pack.model_dump(),
        reference=load_pack().model_copy(update={"quarter": pack.quarter}).model_dump(),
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
        depth_quantiles_mw=np.quantile(depth, [0.1, 0.5, 0.9], axis=0).tolist(),
        coupled_lp=fleet.dispatch(pack) if run_coupled_lp else None,
    )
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
    return Fleet(ScenarioInputs(draws, pack), pack, predictor)


class QuarterlyForecastEngine:
    def __init__(self, output_dir=DATA_DIR / "runs", *, guard=None):
        self.output_dir = Path(output_dir)
        self.guard = guard or DiskGuard(
            root=(
                DATA_DIR
                if self.output_dir.resolve().is_relative_to(DATA_DIR)
                else self.output_dir
            )
        )

    def run(
        self, assumption_pack, *, seed, n_paths=200, predictor=None, run_coupled_lp=True
    ):
        payload = encode(
            _simulate(
                as_pack(assumption_pack), seed, n_paths, predictor, run_coupled_lp
            )
        )
        checksum = sha256(payload).hexdigest()
        path = self.output_dir / checksum / "manifest.json"
        self.guard.reserve(len(payload) + 64, label="quarterly bundle")
        guarded_write(path.with_suffix(".sha256"), checksum.encode(), self.guard)
        return guarded_write(path, payload, self.guard)

    def replay_run(self, manifest_path, *, predictor=None):
        return replay_run(
            manifest_path, predictor=predictor, output_dir=self.output_dir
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
            m["coupled_lp"] is not None,
        )
    )
    if payload != Path(manifest_path).read_bytes():
        raise ValueError("replay differs from signed manifest")
    if output_dir is None:
        return Path(manifest_path)
    dest = Path(output_dir) / sha256(payload).hexdigest() / "manifest.json"
    guarded_write(dest.with_suffix(".sha256"), sha256(payload).hexdigest().encode())
    return guarded_write(dest, payload)
