"""Frozen Stage A model adapter. Keep unit-capacity B1 shapes factorized across paths."""

import numpy as np
import pandas as pd
from bidstack.config import DIURNAL_BLOCKS
from bidstack.layer2.contracts import Q_COLS, incremental_mw
from bidstack.layer2.benchmarks import prepare, R
from bidstack.layer2.lift import lift_blocks_to_hours_and_evening_hh
from bidstack.layer2.structural import reprice
from bidstack.promotion import load_bundle
from .engine import BLOCKS, MW, HOUR_BLOCK


class StageAPredictor:
    def __init__(self, lead=90, digest=None):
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
    f = pack.fuel
    y["lgc_aud_mwh"] = f.lgc_aud_mwh
    y["gas_aud_gj"] = f.gas_aud_gj
    y["coal_aud_t"] = f.coal_usd_t / f.aud_usd
    y["storage_minus_psl"] = 100 * pack.priors.hydro_storage_fraction - 35
    return y


def overlays(z, x, pack, validate=True):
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
    if pack.fuel.mlf_factor != 1:
        from bidstack.config import RRN_PRICE_KNOTS

        knots = np.array(RRN_PRICE_KNOTS)
        z[Q_COLS] = np.stack(
            [
                np.interp(knots * pack.fuel.mlf_factor, knots, row, left=0)
                for row in z[Q_COLS].to_numpy()
            ]
        )


def seasonal(predictor, draws, pack):
    # Shares are homogeneous in available MW. Solve once per distinct day type and local clock.
    key = (pack.quarter, pack.fuel.model_dump_json(), pack.priors.model_dump_json())
    if key in predictor.cache:
        return predictor.cache[key]
    dates = draws.days.tz_localize(None)
    types = np.column_stack(
        [
            dates.month,
            dates.weekday < 5,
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
    lifted = lift_blocks_to_hours_and_evening_hh(
        base, diurnal_library=predictor.bundle["library"]
    )

    def tensor(data, time, slots):
        idx = pd.MultiIndex.from_product(
            [dates[unique], range(slots), draws.entities.model_entity]
        )
        t = data[time]
        slot = t.dt.hour if slots == 24 else (t.dt.hour - 15) * 2 + t.dt.minute // 30
        array = (
            data.assign(slot=slot)
            .set_index(["calendar_date", "slot", "model_entity"])[list(MW)]
            .reindex(idx)
            .to_numpy()
        )
        if not np.isfinite(array).all():
            raise ValueError("missing lifted path")
        return array.reshape(len(unique), slots, len(draws.entities), 12)

    shape = np.concatenate(
        [
            tensor(lifted.hourly_df, "hour_start", 24),
            tensor(lifted.evening_hh_df, "evening_hh_start", 12),
        ],
        axis=1,
    )
    ref = b._reference(prepare(frame))
    shares = ref[R].groupby(frame.model_entity).mean()
    shares = shares.div(shares.sum(1), axis=0).dropna()
    result = (
        shape,
        group.ravel(),
        shares.to_dict("index"),
        lifted.reconciliation_audit,
    )
    if len(predictor.cache) >= 6:
        predictor.cache.clear()
    predictor.cache[key] = result
    return result


class TrainedFleet:
    def __init__(self, p, x, pack):
        self.x = x
        self.d = d = x.draws
        self.shape, self.groups, self.shares, self.audit = seasonal(p, d, pack)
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
        self.cf = np.ones((d.n, d.d, 36, d.vre.sum()))
        for i, e in enumerate(np.flatnonzero(d.vre)):
            v = x.cf[d.fuels[e]][..., d.reg[e]]
            self.cf[..., :24, i] = v.reshape(d.n, d.d, 24, 2).mean(-1)
            self.cf[..., 24:, i] = v[..., 30:42]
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
        batch = max(1, 70000 // len(base))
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
        from bidstack.layer2.dense import dense_lift

        profile = self.shape[self.groups]
        for mask, block, lib in self.overrides:
            profile[:, :, mask] = dense_lift(block[i], lib, self.groups)
        return profile

    def path(self, i, resolution):
        unit = self.units(i)
        values = unit * self.x.daily_mw[i, :, None, :, None]
        values[:, :, self.d.vre] *= self.cf[i, ..., None]
        # Capacity factors and tranche shares can covary inside each hour.
        # Recombine their product, not the product of their separate means.
        values[:, 15:21] = (
            values[:, 24:].reshape(self.d.d, 6, 2, len(self.d.entities), 12).mean(2)
        )
        if resolution == "hour":
            return values[:, :24]
        if resolution == "evening":
            return values[:, 24:]
        if resolution == "block":
            return np.stack(
                [values[:, a:b].mean(1) for _, a, b, _ in DIURNAL_BLOCKS], axis=1
            )
        raise ValueError(resolution)

    def regional(self, segments, columns, exclude_storage=False):
        d = self.d
        out = np.empty((d.n, d.d, len(segments), len(columns), 5))

        def select(arr):
            parts = []
            for a, b in segments:
                if b == a + 1 and 30 <= a < 42:
                    parts.append(arr[:, a - 6])
                else:
                    parts.append(arr[:, a // 2 : b // 2].mean(1))
            return np.stack(parts, axis=1)

        for r in range(5):
            flag = (d.reg == r) & (~d.bess if exclude_storage else True)
            changed = np.zeros(len(flag), bool)
            for mask, block, lib in self.overrides:
                subset = flag[mask]
                if not subset.any():
                    continue
                changed |= mask & flag
            firm = flag & ~d.vre & ~changed
            for g in np.unique(self.groups):
                days = self.groups == g
                unit = select(self.shape[g : g + 1, :, :, columns])[0][:, firm]
                cap = self.x.daily_mw[:, days][:, :, firm]
                total = cap @ unit.transpose(1, 0, 2).reshape(
                    firm.sum(), len(segments) * len(columns)
                )
                out[..., r][:, days] = total.reshape(
                    d.n, days.sum(), len(segments), len(columns)
                )
            if changed.any():
                from bidstack.layer2.dense import dense_lift

                for mask, block, lib in self.overrides:
                    subset = flag[mask]
                    if not subset.any():
                        continue
                    for i in range(d.n):
                        arr = dense_lift(block[i], lib, self.groups)[:, :, subset][
                            :, :, :, columns
                        ]
                        for local, e in enumerate(np.flatnonzero(mask & flag)):
                            if d.vre[e]:
                                arr[:, :, local] *= self.cf[
                                    i, :, :, d.vre[:e].sum(), None
                                ]
                        out[i, ..., r] += select(
                            np.einsum(
                                "de,dtec->dtc", self.x.daily_mw[i][:, mask & flag], arr
                            )
                        )
            for j, e in enumerate(np.flatnonzero(d.vre)):
                if not flag[e] or changed[e]:
                    continue
                for k, (a, b) in enumerate(segments):
                    slots = slice(a - 6, a - 5) if b == a + 1 else slice(a // 2, b // 2)
                    weights = self.shape[self.groups, slots, e][:, :, columns]
                    scaled = (
                        np.einsum("ndt,dtc->ndc", self.cf[:, :, slots, j], weights)
                        / weights.shape[1]
                    )
                    out[:, :, k, :, r] += self.x.daily_mw[:, :, e, None] * scaled
        return out


def dynamic_profiles(fleet, d, mask):
    _, idx = np.unique(fleet.groups, return_index=True)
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
            fleet.library.profiles(rows, time)
            .reshape(len(idx), len(offsets), mask.sum(), 11)
            .swapaxes(1, 2)
        )
    return np.ascontiguousarray(np.concatenate(parts, axis=2))
