"""Frozen Stage A model adapter. Keep unit-capacity B1 shapes factorized across paths."""

import numpy as np
import pandas as pd
from bidstack.config import DIURNAL_BLOCKS, NEM_REGIONS
from bidstack.layer2.contracts import Q_COLS, incremental_mw
from bidstack.layer2.benchmarks import prepare, R
from bidstack.layer2.dense import dense_lift
from bidstack.layer2.structural import reprice
from .engine import BLOCKS, MW, HOUR_BLOCK, REGIMES, fuel_inputs


# The legacy shape library has 24 hourly profiles and 12 nested evening
# half-hours. Outside that scan, both half-hours inherit their hour's shape.
SLOT_INDEX = np.repeat(np.arange(24), 2)
SLOT_INDEX[30:42] = np.arange(24, 36)
LIBRARY_BLOCKS = np.r_[HOUR_BLOCK, np.repeat(HOUR_BLOCK[15:21], 2)]
HH = tuple((i, i + 1) for i in range(48))
SEGMENTS = {
    "hh": HH,
    "half_hour": HH,
    "evening": HH[30:42],
    "hour": tuple((i, i + 2) for i in range(0, 48, 2)),
    "block": tuple((2 * a, 2 * b) for _, a, b, _ in DIURNAL_BLOCKS),
}


def _segments(segments):
    if isinstance(segments, str):
        if segments not in SEGMENTS:
            raise ValueError(f"unknown resolution {segments}")
        return SEGMENTS[segments]
    pairs = tuple((a, b) for a, b in segments)
    if not pairs or any(
        not isinstance(a, (int, np.integer))
        or not isinstance(b, (int, np.integer))
        or not 0 <= a < b <= 48
        for a, b in pairs
    ):
        raise ValueError("expected nonempty [start, stop) half-hour segments in 0..48")
    return pairs


def check_curves(values):
    """Validate and return float curves in MW order. Never repair invalid bids."""
    values = np.asarray(values, float)
    if (
        not values.ndim
        or values.shape[-1] != 12
        or not np.isfinite(values).all()
        or (values[..., 0] < 0).any()
        or (values[..., 1:] < values[..., :-1]).any()
    ):
        raise ValueError("expected finite 0 <= Q1 <= ... <= Q10 <= offered <= maxavail")
    tail = values[..., 10] - values[..., 9]
    if not np.allclose(values[..., 9] + tail, values[..., 10], rtol=0, atol=1e-9):
        raise ArithmeticError("open-tail MW did not reconcile")
    return values


def incremental_tranches(values):
    """Return ten knot increments and the exact residual above the last knot."""
    q = check_curves(values)
    bids = np.diff(q[..., :11], prepend=0.0, axis=-1)
    if not np.allclose(bids.sum(-1), q[..., 10], atol=1e-9, rtol=0):
        raise ArithmeticError("open-tail MW did not reconcile")
    return bids


def _reduce_slots(slots, segments):
    """Average complete entity curves before summing any reporting level."""
    pairs = _segments(segments)
    if pairs == HH:
        return slots
    if pairs == SEGMENTS["evening"]:
        return slots[..., 30:42, :, :]
    if pairs == SEGMENTS["hour"]:
        return (slots[..., ::2, :, :] + slots[..., 1::2, :, :]) * 0.5
    return np.stack(
        [
            slots[..., a, :, :] if b == a + 1 else slots[..., a:b, :, :].mean(-3)
            for a, b in pairs
        ],
        axis=-3,
    )


def _conserve_children(children, parent):
    """Restore each parent tranche mean in place after the nested projection."""
    # The library skips the final redistribution when <1e-9 per unit is
    # free. At station scale even that can leave a measurable MW deficit.
    bad = (np.abs(children.mean(1) - parent) > 8 * np.finfo(float).eps).any(-1)
    if not bad.any():
        return
    view = children.swapaxes(1, 2)
    target = parent[bad]
    # Include unoffered headroom as the last increment. The row total is
    # then fixed at MaxAvail, even when offered MW varies between children.
    inc = np.diff(view[bad], prepend=0.0, axis=-1)
    required = np.diff(target, prepend=0.0, axis=-1) * children.shape[1]
    actual = inc.sum(1)
    inc *= np.divide(
        required, actual, out=np.ones_like(actual), where=actual > required
    )[:, None, :]
    need = np.maximum(required - inc.sum(1), 0.0)
    free = np.maximum(target[:, None, 11] - inc.sum(2), 0.0)
    total = need.sum(-1, keepdims=True)
    weights = np.divide(need, total, out=np.zeros_like(need), where=total > 0)
    inc += free[..., None] * weights[:, None, :]
    fixed = np.minimum(inc.cumsum(-1), target[:, None, 11:])
    fixed[..., 11] = target[:, None, 11]
    if not np.allclose(fixed.mean(1), target, atol=1e-14, rtol=0):
        raise ArithmeticError("nested lift lost parent MW")
    view[bad] = check_curves(fixed)


def _lift(blocks, profiles, groups):
    """One dense nested projection for rolling blocks and cached forward shapes."""
    if profiles is None:
        if groups is not None:
            raise ValueError("day groups require profiles")
        return blocks[:, np.repeat(HOUR_BLOCK, 2)]
    profiles = np.asarray(profiles, float)
    groups = np.asarray(groups)
    if (
        profiles.ndim != 4
        or profiles.shape[1:] != (blocks.shape[2], 36, 11)
        or groups.shape != (len(blocks),)
        or groups.dtype.kind not in "iu"
        or (groups < 0).any()
        or (groups >= len(profiles)).any()
        or not np.isfinite(profiles).all()
        or (profiles < 0).any()
    ):
        raise ValueError("invalid [type,entity,36,11] profiles or day groups")
    # Perform the projection in per-unit space in both paths. In particular,
    # the projection's stopping tolerance must not depend on station size.
    capacity = blocks[..., 11:]
    unit = np.divide(blocks, capacity, out=np.zeros_like(blocks), where=capacity > 0)
    lifted = check_curves(dense_lift(unit, profiles, groups))
    # Restore the hourly parents before their nested evening half-hours.
    for b, (_, start, end, _) in enumerate(DIURNAL_BLOCKS):
        _conserve_children(lifted[:, start:end], unit[:, b])
    for hour in range(15, 21):
        i = 24 + 2 * (hour - 15)
        _conserve_children(lifted[:, i : i + 2], lifted[:, hour])
    lifted *= capacity[:, LIBRARY_BLOCKS]
    return check_curves(lifted)


def evaluate_slots_from_blocks(
    blocks,
    profiles=None,
    groups=None,
    *,
    capacity_mw=None,
    vre_mask=None,
    cf=None,
    resource_mw=None,
    vre_supply_mode="clip",
    segments="hh",
):
    """Return unrounded [day,slot,entity,12] curves, with optional leading paths.

    The last axis is ten cumulative RRN knots, offered MW, MaxAvail. The open
    tail is offered minus Q1000. Use incremental_tranches to recover all 11
    tranches. Supply five MW blocks with optional [type,entity,36,11]
    profiles and one integer profile type per day in groups.
    Cached 36-slot shapes or explicit 48-slot offers are accepted as well.
    For per-unit shapes pass daily [...,day,entity] capacity_mw. A CF is
    applied to MaxAvail exactly once. Absolute resource_mw instead supplies
    a precomputed ceiling. Either array can cover all entities or VRE only.
    "submitted" preserves offers, "clip" limits supply, "scale" is an
    explicit legacy sensitivity. The inputs are never modified. Segments are
    "hh", "hour", "block", "evening" or nonempty [a,b) slot pairs in 0..48.
    Slot zero ends at 00:30 NEM. All transforms precede segment averaging.
    """
    if vre_supply_mode not in ("clip", "submitted", "scale"):
        raise ValueError("unknown vre_supply_mode")
    if cf is not None and resource_mw is not None:
        raise ValueError("choose CF or an absolute resource ceiling, never both")
    if resource_mw is not None and vre_supply_mode == "scale":
        raise ValueError("legacy scaling requires CF")
    blocks = check_curves(blocks)
    if (
        blocks.ndim not in (4, 5)
        or blocks.shape[-3] not in (5, 36, 48)
        or not blocks.size
    ):
        raise ValueError("expected [(path,)day,5|36|48,entity,12]")
    if blocks.shape[-3] == 5:
        if blocks.ndim == 4:
            shape = _lift(blocks, profiles, groups)
        else:
            shape = np.stack([_lift(b, profiles, groups) for b in blocks])
    else:
        if profiles is not None or groups is not None:
            raise ValueError("already lifted curves cannot be lifted again")
        shape = blocks
    if shape.shape[-3] == 36:
        slots = shape[..., SLOT_INDEX, :, :]
    else:
        slots = shape.copy() if shape is blocks else shape
    if capacity_mw is not None:
        cap = np.asarray(capacity_mw, float)
        if (
            not np.isfinite(cap).all()
            or (cap < 0).any()
            or (blocks[..., 11] > 1 + 1e-9).any()
        ):
            raise ValueError("expected nonnegative MW and per-unit shapes")
        cap = np.broadcast_to(cap, (*slots.shape[:-3], slots.shape[-2]))
        slots *= cap[..., None, :, None]
        check_curves(slots)
    mask = (
        np.asarray(vre_mask)
        if vre_mask is not None
        else np.full(slots.shape[-2], cf is not None or resource_mw is not None)
    )
    if mask.shape != (slots.shape[-2],) or mask.dtype.kind != "b":
        raise ValueError("expected one VRE flag per entity")
    if mask.any() and vre_supply_mode != "submitted":
        if cf is None and resource_mw is None:
            raise ValueError("missing VRE resource input")
        resource = np.asarray(resource_mw if cf is None else cf, float)
        if resource.ndim and resource.shape[-1] == len(mask):
            resource = resource[..., mask]
        resource = np.broadcast_to(resource, (*slots.shape[:-2], mask.sum()))
        if (
            not np.isfinite(resource).all()
            or (resource < 0).any()
            or (cf is not None and (resource > 1).any())
        ):
            raise ValueError("invalid VRE resource input")
        vre = slots[..., mask, :]
        if vre_supply_mode == "scale":
            vre *= resource[..., None]
        else:
            ceiling = resource if cf is None else vre[..., 11] * resource
            np.minimum(vre, ceiling[..., None], out=vre)
        slots[..., mask, :] = vre
    check_curves(slots)
    reduced = _reduce_slots(slots, segments)
    return reduced if reduced is slots else check_curves(reduced)


def reconcile_entity_to_regional(
    values, regions, segments=None, columns=None, *, exclude=None, n_regions=5
):
    """Sum [...,slot,entity,12] to [...,slot,column,region] in entity order.

    Pass zero-based canonical NEM region IDs, or other contiguous group IDs
    with n_regions set to the number of groups. If segments is given, reduce
    48 HH at entity level before summing. Columns index the 12 MW fields.
    """
    values = check_curves(values)
    regions = np.asarray(regions)
    if (
        values.ndim < 3
        or regions.shape != (values.shape[-2],)
        or regions.dtype.kind not in "iu"
        or (regions < 0).any()
        or (regions >= n_regions).any()
    ):
        raise ValueError("invalid entity region IDs")
    if segments is not None:
        if values.shape[-3] != 48:
            raise ValueError("segment reduction requires 48 half-hours")
        values = check_curves(_reduce_slots(values, segments))
    keep = np.ones(len(regions), bool)
    if exclude is not None:
        exclude = np.asarray(exclude)
        if exclude.shape != regions.shape or exclude.dtype.kind != "b":
            raise ValueError("expected one boolean exclusion flag per entity")
        keep = ~exclude
    total = np.stack(
        [values[..., (regions == r) & keep, :].sum(-2) for r in range(n_regions)],
        axis=-2,
    )
    check_curves(total)
    if columns is not None:
        cols = np.asarray(list(columns))
        if cols.dtype.kind not in "iu" or (cols < 0).any() or (cols >= 12).any():
            raise ValueError("expected MW column indices in 0..11")
        total = total[..., cols]
    return total.swapaxes(-2, -1)


def weighted_regime_shares(regime_mw, offered_mw, axis=0):
    """Ratio of period MW sums, with undefined shares for zero support."""
    mw = np.asarray(regime_mw, float).sum(axis=axis)
    offered = np.asarray(offered_mw, float).sum(axis=axis)[..., None]
    return np.divide(mw, offered, out=np.full_like(mw, np.nan), where=offered > 0)


class StageAPredictor:
    def __init__(self, lead=90, digest=None):
        from bidstack.promotion import load_bundle

        self.bundle, key = load_bundle(digest)
        self.routes = self.bundle["routes"][str(lead)]
        self.model_id = f"stage-a:{key}:{lead}"
        self.lead = lead
        self.cache = {}
        self.predictions = {}

    def predict(self, x, pack):
        return TrainedFleet(self, x, pack)


def inputs(meta, dates, pack):
    y = (
        pd.DataFrame({"calendar_date": dates})
        .merge(pd.DataFrame({"block_id": BLOCKS}), how="cross")
        .merge(meta, how="cross")
    )
    y["path_id"] = 0
    y["maxavail_mw"] = 1.0
    prices = fuel_inputs(pack, dates)
    region = [NEM_REGIONS.index(r) for r in meta.region_id]
    for name, curve in prices.items():
        values = curve[:, region] if curve.ndim == 2 else curve[:, None]
        y[name] = np.broadcast_to(values[:, None], (len(dates), 5, len(meta))).ravel()
    y["storage_minus_psl"] = 100 * pack.priors.hydro_storage_fraction - 35
    return y


def overlays(z, x, pack, validate=True):
    check_curves(z[list(MW)].to_numpy())
    shifts = pack.priors.corporate_repricing_aud_mwh
    if validate and shifts.keys() - (
        set(x.station) | set(x.model_entity) | set(x.portfolio_resolved)
    ):
        raise ValueError("Unknown corporate repricing key")
    delta = (
        x.model_entity.map(shifts)
        .fillna(x.station.map(shifts))
        .fillna(x.portfolio_resolved.map(shifts))
        .fillna(0)
    )
    if shifts:
        y = reprice(incremental_mw(z), delta.to_numpy(), "uniform")
        z[Q_COLS] = (
            np.minimum(1, y.cumsum(1)[:, :10]) * z.offered_mw.to_numpy()[:, None]
        )
        check_curves(z[list(MW)].to_numpy())
    if pack.fuel.mlf_factor != 1:
        from bidstack.config import RRN_PRICE_KNOTS

        knots = np.array(RRN_PRICE_KNOTS)
        z[Q_COLS] = np.stack(
            [
                np.interp(knots * pack.fuel.mlf_factor, knots, row, left=0)
                for row in z[Q_COLS].to_numpy()
            ]
        )
        check_curves(z[list(MW)].to_numpy())


def seasonal(predictor, draws, pack):
    # Shares are homogeneous in available MW. Solve once per distinct day type and local clock.
    key = (
        pack.quarter,
        pack.fuel.model_dump_json(),
        pack.priors.model_dump_json(),
        tuple(map(tuple, draws.entities.to_numpy())),
    )
    if key in predictor.cache:
        return predictor.cache[key]
    dates = draws.days.tz_localize(None)
    types = np.column_stack(
        [
            dates.month,
            dates.weekday < 5,
            fuel_inputs(pack, dates)["lgc_aud_mwh"],
            *[
                dates.tz_localize("Etc/GMT-10").tz_convert("Australia/" + zone).hour
                for zone in ("Sydney", "Adelaide", "Hobart")
            ],
        ]
    )
    _, unique, group = np.unique(types, axis=0, return_index=True, return_inverse=True)
    frame = inputs(draws.entities, dates[unique], pack)
    b = predictor.bundle["models"]["B1"]
    base = b.predict(frame, {})
    overlays(base.df, frame, pack)
    blocks = (
        base.df[list(MW)].to_numpy().reshape(len(unique), 5, len(draws.entities), 12)
    )
    library = predictor.bundle["library"]
    profiles = _profiles(library, draws, unique, np.ones(len(draws.entities), bool))
    shape = _lift(check_curves(blocks), profiles, np.arange(len(unique)))
    hours = shape[:, :24]
    means = np.stack([hours[:, a:b].mean(1) for _, a, b, _ in DIURNAL_BLOCKS], 1)
    pairs = shape[:, 24:].reshape(len(unique), 6, 2, len(draws.entities), 12)
    audit = dict(
        max_block_mean_error_mw=float(abs(means - blocks).max()),
        max_hour_mean_error_mw=float(abs(pairs.mean(2) - hours[:, 15:21]).max()),
        max_ceiling_violation_mw=float(max(0, (shape[..., 10] - shape[..., 11]).max())),
    )
    ref = b._reference(prepare(frame))
    regime = ref[R].fillna(0).to_numpy().reshape(*blocks.shape[:-1], len(R))
    total = regime.sum(-1, keepdims=True)
    regime = np.divide(regime, total, out=np.full_like(regime, np.nan), where=total > 0)
    # Cache per-unit, per-block quantities only. Outages, commissioning,
    # repeated dates and posterior routes affect the eventual MW weights.
    result = (shape, group.ravel(), (regime, blocks[..., 10]), audit)
    if len(predictor.cache) >= 6:
        predictor.cache.clear()
    predictor.cache[key] = result
    return result


class TrainedFleet:
    def __init__(self, p, x, pack):
        self.x = x
        self.d = d = x.draws
        self.shape, self.groups, regime_data, self.audit = seasonal(p, d, pack)
        self.routes = p.routes
        self.library = p.bundle["library"]
        self.dynamic = {}
        # For nonseasonal winners, predict using the full fleet for joint donor matching.
        for name in set(p.routes.values()) - {"B1"}:
            model = p.bundle["models"][
                "C1_short" if p.lead == 1 and name == "C1" else name
            ]
            mask = d.entities.region_id.map(p.routes).eq(name).to_numpy()
            self.dynamic[name] = (mask, model, pack)
        self.cf = np.empty((d.n, d.d, 48, d.vre.sum()))
        for i, e in enumerate(np.flatnonzero(d.vre)):
            self.cf[..., i] = x.cf[d.fuels[e]][..., d.reg[e]]
        self.overrides = []
        for name, (mask, model, pack) in self.dynamic.items():
            if name == "C1":
                mask = mask & (
                    d.entities.cohort_tier.eq("flagship").to_numpy()
                    | ((d.fuels == "hydro") & (d.reg == 4))
                )
            if mask.any():
                self.overrides.append(
                    (
                        mask,
                        self.fitted_blocks(name, model, pack, mask, p.predictions),
                        dynamic_profiles(self, d, mask),
                    )
                )

        self._regime_summary(*regime_data)

    def _regime_summary(self, regime, offered):
        d = self.d
        self.shares, self.regime_totals = {}, {}
        lengths = np.array([b - a for _, a, b, _ in DIURNAL_BLOCKS])
        for j in np.flatnonzero(d.vre):
            name = d.entities.model_entity.iloc[j]
            # A donor's unreported regime split cannot be inferred from its
            # ten rounded knots. Do not substitute the B1 split for an override.
            if any(mask[j] for mask, _, _ in self.overrides):
                continue
            weights = (
                offered[self.groups, :, j] * self.x.daily_mw[..., j].sum(0)[:, None]
            )
            frac = regime[self.groups, :, j]
            mw = np.where(weights[..., None] > 0, frac * weights[..., None], 0)
            numerator = mw.sum(0) * lengths[:, None]
            denominator = weights.sum(0) * lengths
            self.regime_totals[name] = (numerator, denominator)
            ratios = weighted_regime_shares(numerator, denominator)
            self.shares[name] = dict(zip(REGIMES, ratios))

    def fitted_blocks(self, name, model, pack, mask, cache):
        d = self.d
        full = name == "B2"
        take = np.ones(len(mask), bool) if full else mask
        ids = d.entities.loc[take]
        base = inputs(ids, d.days.tz_localize(None), pack)
        load = self.x.requirement.copy()
        for e in np.flatnonzero(d.vre):
            load[:, :, :, d.reg[e]] -= (
                self.x.daily_mw[:, :, None, e]
                * self.x.cf[d.fuels[e]][:, :, :, d.reg[e]]
            )
        demand = np.stack(
            [load[:, :, 2 * a : 2 * b].mean(2) for _, a, b, _ in DIURNAL_BLOCKS], axis=2
        )
        # C1 is row-local after fitting. A NSW outage, for example, has no
        # effect on a QLD-only feature matrix. Match all consumed drivers.
        if name == "C1":
            from hashlib import sha256

            fingerprint = sha256(demand[:, :, :, np.unique(d.reg[mask])].tobytes())
            fingerprint.update(self.x.daily_mw[:, :, mask].tobytes())
            fingerprint.update(ids.to_csv(index=False).encode())
            key = (
                pack.quarter,
                d.seed,
                d.n,
                pack.fuel.model_dump_json(),
                pack.priors.model_dump_json(),
                fingerprint.digest(),
            )
            if key in cache:
                return cache[key]
        result = np.empty((d.n, d.d, 5, mask.sum(), 12))
        # Donor sampling consumes a variable number of variates as support
        # changes. Keep the stream for each path independent of roster size,
        # earlier paths' matches and the memory budget for row-local models.
        batch = 1 if full else max(1, 70000 // len(base))
        for start in range(0, d.n, batch):
            stop = min(start + batch, d.n)
            count = stop - start
            frame = pd.concat([base] * count, ignore_index=True)
            frame["path_id"] = np.repeat(np.arange(start, stop), len(base))
            frame["net_load_mw"] = demand[start:stop][:, :, :, d.reg[take]].ravel()
            frame["maxavail_mw"] = np.repeat(
                self.x.daily_mw[start:stop][:, :, None, take], 5, axis=2
            ).ravel()
            pred = model.predict(frame, {"seed": d.seed + start}).df
            overlays(pred, frame, pack, validate=False)
            sub = pred.loc[np.tile(mask[take], count * d.d * 5)]
            result[start:stop] = (
                sub[list(MW)]
                .div(sub.maxavail_mw.replace(0, np.nan), axis=0)
                .fillna(0)
                .to_numpy()
                .reshape(count, d.d, 5, mask.sum(), 12)
            )
        if name == "C1" and result.nbytes <= 160_000_000:
            while (
                cache
                and sum(a.nbytes for a in cache.values()) + result.nbytes > 520_000_000
            ):
                del cache[next(iter(cache))]
            cache[key] = result
        return result

    def units(self, i):
        profile = self.shape[self.groups]
        for mask, block, lib in self.overrides:
            profile[:, :, mask] = _lift(check_curves(block[i]), lib, self.groups)
        return profile

    def path(self, i, resolution, *, vre_supply_mode="clip"):
        return evaluate_slots_from_blocks(
            self.units(i),
            capacity_mw=self.x.daily_mw[i],
            vre_mask=self.d.vre,
            cf=self.cf[i],
            vre_supply_mode=vre_supply_mode,
            segments=resolution,
        )

    def regional(
        self, segments, columns, exclude_storage=False, *, vre_supply_mode="clip"
    ):
        return np.stack(
            [
                reconcile_entity_to_regional(
                    self.path(i, segments, vre_supply_mode=vre_supply_mode),
                    self.d.reg,
                    columns=columns,
                    exclude=self.d.bess if exclude_storage else None,
                )
                for i in range(self.d.n)
            ]
        )


def dynamic_profiles(fleet, d, mask):
    _, idx = np.unique(fleet.groups, return_index=True)
    return _profiles(fleet.library, d, idx, mask)


def _profiles(library, d, idx, mask):
    parts = []
    for time, offsets in [
        ("hour_start", np.arange(24) * 60),
        ("evening_hh_start", 900 + np.arange(12) * 30),
    ]:
        stamps = pd.DataFrame(
            {
                time: d.days.tz_localize(None)[idx].repeat(len(offsets))
                + pd.to_timedelta(np.tile(offsets, len(idx)), unit="min")
            }
        )
        rows = stamps.merge(d.entities[mask], how="cross")
        parts.append(
            library.profiles(rows, time)
            .reshape(len(idx), len(offsets), mask.sum(), 11)
            .swapaxes(1, 2)
        )
    return np.ascontiguousarray(np.concatenate(parts, axis=2))
