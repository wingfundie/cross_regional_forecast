"""Lean Stage A research simulation. No dispatch, holdout or v1 cache access.

Mode A supplies observed drivers only for a labelled conditional experiment.
Mode B uses a dated, pre-origin fleet and joint historical weather-day blocks.
Neither reconstructs missing historical receipts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json

import numpy as np
import pandas as pd

from bidstack.config import LOCAL_MOUNTS, NEM_REGIONS, REPO_ROOT
from bidstack.contracts.manifest import sha256_file
from bidstack.contracts.roster import build_dated_registry, origin_active_fleet_capacity
from bidstack.layer1.calendar import local_features
from bidstack.layer2.contracts import ID_COLS, Q_COLS, VRE_REGIME_COLS, nem_series, nem_time
from bidstack.layer2.error_blocks import LOCK_COLS, STAGE_A_END, fit_error_library, validate_oof
from bidstack.layer2.v25_lean import FUELS, V25Model, eligible_history, evaluate_path
from bidstack.layer3.engine import BLOCKS, HOUR_BLOCK, MW, algebraic_margin
from bidstack.layer3.trained import check_curves, reconcile_entity_to_regional
from bidstack.validation.scorecard import crps

DATA = REPO_ROOT / "data" / "bidstack_v25_lean"
EXECUTION = REPO_ROOT / "execution" / "bidstack_v25_lean"
START = pd.Timestamp("2024-08-01")
WINDOWS = {"15:00-16:00": (30, 32), "16:00-21:00": (32, 42), "15:00-21:00": (30, 42)}
PEAK = [3, 6, 8]
SOLAR = [1, 2, 3]
DAY = pd.Timedelta(days=1)


@dataclass
class StageAData:
    blocks: pd.DataFrame
    hourly: pd.DataFrame
    evening_hh: pd.DataFrame
    vre_hourly: pd.DataFrame
    regional: pd.DataFrame
    source_sha256: str


def load_stage_a():
    """Read only the verified Stage 0B partitions and the regional driver panel."""
    manifest = EXECUTION / "stage_0b_manifest.json"
    digest = sha256_file(manifest)
    if digest != manifest.with_suffix(".sha256").read_text().split()[0]:
        raise ValueError("Stage 0B manifest drift")
    outputs = json.loads(manifest.read_text(encoding="utf-8"))["outputs"]

    def verified(path):
        rel = path.relative_to(REPO_ROOT).as_posix()
        if path.resolve() != path or outputs[rel]["sha256"] != sha256_file(path):
            raise ValueError(f"unverified v2_corrected targets: {rel}")
        return path

    def panel(table, field):
        months = pd.date_range(START, STAGE_A_END, freq="MS", inclusive="left")
        files = [verified(DATA / "stage_a" / table / f"{m:%Y_%m}.parquet") for m in months]
        x = pd.read_parquet(files)
        x[field] = nem_series(x[field])
        x["calendar_date"] = x[field].dt.normalize()
        if (
            not x.calendar_date.between(START, STAGE_A_END, inclusive="left").all()
            or x.duplicated([field, "model_entity"]).any()
        ):
            raise ValueError(f"invalid Stage A grid in {table}")
        if table.startswith("entity"):
            for c in MW:
                x[c] = x.pop(c + "_u16").astype("float32") * 0.5
            x = x[[field, "intervals", *ID_COLS[1:], *MW]]
        for c in x.select_dtypes(include="object"):
            x[c] = x[c].astype("category")
        return x

    blocks = pd.read_parquet(verified(DATA / "blocks.parquet"))
    if not blocks.calendar_date.between(START, STAGE_A_END, inclusive="left").all():
        raise ValueError("quarantined block labels")
    drivers = LOCAL_MOUNTS.regional_30min_parquet
    reg = pd.read_parquet(
        drivers,
        columns=["demand", "wind_available", "solar_available"],
        filters=[("time", ">", START), ("time", "<=", STAGE_A_END)],
    ).reset_index()
    reg["time"] = nem_series(reg.time) - pd.Timedelta(minutes=30)
    reg = reg.rename(columns={"region": "region_id"}).set_index(
        ["time", "region_id"], verify_integrity=True
    )
    return StageAData(
        blocks,
        panel("entity_hourly", "hour_start"),
        panel("entity_evening_hh", "evening_hh_start"),
        panel("vre_lgc_hourly", "hour_start"),
        reg.sort_index(),
        sha256((digest + sha256_file(drivers)).encode()).hexdigest(),
    )


def _days(values):
    result = pd.DatetimeIndex(values)
    if result.tz is not None:
        result = result.tz_convert("Etc/GMT-10").tz_localize(None)
    if (
        not len(result)
        or result.hasnans
        or not result.equals(result.normalize())
        or not result.is_unique
        or not result.is_monotonic_increasing
    ):
        raise ValueError("ordered unique NEM days required")
    return result


def _calendar_codes(dates):
    # Keep the five local public-holiday flags concurrent. Use local noon to
    # label a market day without shifting the NEM grid at a DST boundary.
    flags = np.zeros(len(dates), int)
    for r, region in enumerate(NEM_REGIONS):
        _, holiday = local_features(dates + pd.Timedelta(hours=12), region)
        flags += holiday.astype(int) << r
    return flags


def _complete_days(history):
    sizes = history.groupby(["calendar_date", "model_entity"], observed=True).block_id.nunique()
    complete = sizes.eq(5).groupby(level=0).all()
    return _days(complete[complete].index)


def _spell_lengths(count, rng):
    remaining = count
    while remaining:
        choices = [i for i in (3, 4, 5) if remaining == i or remaining - i >= 3]
        length = int(rng.choice(choices)) if choices else remaining
        yield length
        remaining -= length


def path_plan(history, days, origin, *, n_paths=50, seed=472, law="coherent"):
    """Create a replayable common plan. Enumerated control always has 35 paths.

    coherent uses consecutive 3–5 day donors, with an exact weekday-class
    mask. daily samples the legacy 35-day law. enumerated lists it exhaustively.
    Target holiday flags are retained and donor mismatches are explicit.
    """
    origin, days = nem_time(origin), _days(days)
    if (
        not isinstance(n_paths, (int, np.integer))
        or n_paths < 1
        or law not in ("coherent", "daily", "enumerated")
        or days.min() < origin.normalize()
        or ((days >= STAGE_A_END) & (days < pd.Timestamp("2026-10-01"))).any()
        or not days.equals(pd.date_range(days[0], periods=len(days)))
    ):
        raise ValueError("invalid or quarantined scenario plan")
    history = eligible_history(history, origin)
    dates = _complete_days(history)
    if len(dates) < 35:
        raise ValueError("at least 35 complete donor days required")
    flags, target_flags = _calendar_codes(dates), _calendar_codes(days)
    cls, target_cls = dates.weekday < 5, days.weekday < 5
    if law == "enumerated":
        n_paths = 35
    selected = np.empty((n_paths, len(days)), int)
    block = np.zeros_like(selected)
    if law != "coherent":
        first_five = np.random.default_rng(seed)
        for j, day in enumerate(days):
            distance = abs(dates.dayofyear.to_numpy() - day.dayofyear)
            rank = np.minimum(distance, 366 - distance) + 60 * (cls != target_cls[j])
            near = np.argsort(rank)[:35]
            if law == "enumerated":
                selected[:, j] = near
            else:
                # Keep the original seeded five draws then extend the same
                # 35-point law without changing earlier draws or later days.
                selected[:5, j] = first_five.choice(near, 5)[:n_paths]
                if n_paths > 5:
                    rng = np.random.default_rng([seed, 11, day.toordinal()])
                    selected[5:, j] = rng.choice(near, n_paths - 5)
            block[:, j] = j
    else:
        support = {}
        for path in range(n_paths):
            rng = np.random.default_rng([seed, 17, path, days[0].toordinal()])
            j = 0
            for k, size in enumerate(_spell_lengths(len(days), rng)):
                if (j, size) not in support:
                    idx = np.arange(len(dates) - size + 1)[:, None] + np.arange(size)
                    contiguous = (dates[idx[:, -1]] - dates[idx[:, 0]]) == (size - 1) * DAY
                    same = (cls[idx] == target_cls[j : j + size]).all(1)
                    idx = idx[contiguous & same]
                    if not len(idx):
                        raise ValueError("no coherent weekday-class donor block")
                    diff = abs(dates.dayofyear.to_numpy()[idx[:, 0]] - days[j].dayofyear)
                    distance = np.minimum(diff, 366 - diff)
                    mismatches = (flags[idx] != target_flags[j : j + size]).sum(1)
                    # Prefer the closest seasonal dates within the best available
                    # holiday match. Do not change delivery flags on fallback.
                    best = mismatches == mismatches.min()
                    support[j, size] = idx[best][np.argsort(distance[best], kind="stable")[:35]]
                choices = support[j, size]
                selected[path, j : j + size] = choices[rng.integers(len(choices))]
                block[path, j : j + size] = k
                j += size
    return pd.DataFrame(
        dict(
            path_id=np.repeat(np.arange(n_paths), len(days)),
            calendar_date=np.tile(days, n_paths),
            donor=dates.take(selected.ravel()),
            spell_id=block.ravel(),
            origin=origin,
            seed=seed,
            law=law,
            holiday_mask=np.tile(target_flags, n_paths),
            donor_holiday_mask=flags[selected.ravel()],
            weekday=np.tile(target_cls, n_paths),
        )
    )


def _physical_entity(series):
    return series.str.replace(r"^(QLD1__YABULU)__.*$", r"\1", regex=True)


class ModeBDrivers:
    """Precompute capacity denominators once. Materialize only requested paths."""

    def __init__(
        self, history, plan, origin, *, roster_df=None, activity=None, commissioning_priors=None
    ):
        self.origin = origin = nem_time(origin)
        train = eligible_history(history, origin)
        self.plan = plan.sort_values(["path_id", "calendar_date"]).reset_index(drop=True)
        days = _days(self.plan.calendar_date.unique())
        if (
            self.plan.duplicated(["path_id", "calendar_date"]).any()
            or len(self.plan) != len(days) * self.plan.path_id.nunique()
            or not self.plan.donor.isin(_complete_days(train)).all()
            or not self.plan.origin.eq(origin).all()
            or days.min() < origin.normalize()
            or ((days >= STAGE_A_END) & (days < pd.Timestamp("2026-10-01"))).any()
        ):
            raise ValueError("unmatched or future driver plan")
        # Historical and delivery denominators share the same information set.
        # The active ceiling is supported peak MW, capped at registration.
        # Unsupported registered MW stays visible as an abstention.
        activity = (
            activity[nem_series(activity.calendar_date) < STAGE_A_END]
            if activity is not None
            else None
        )
        self.carried_stage_a_snapshot = roster_df is None and origin >= STAGE_A_END
        if self.carried_stage_a_snapshot:
            # The locked Stage A registry truncates every surviving unit at
            # the archive boundary. This is not evidence of a retirement.
            # Carry only that default snapshot. A supplied notice ledger,
            # including a real exit on the same date, is always authoritative.
            roster_df = build_dated_registry()
            roster_df.loc[roster_df.valid_to.eq(STAGE_A_END), "end_known_at"] = pd.NaT
        fleet = origin_active_fleet_capacity(
            origin,
            train.calendar_date.unique().tolist() + days.tolist(),
            roster_df,
            history=activity,
            commissioning_priors=commissioning_priors,
        ).rename(columns={"delivery_date": "calendar_date"})
        fleet["_physical"] = _physical_entity(fleet.model_entity)
        train["_physical"] = _physical_entity(train.model_entity)
        main = ["calendar_date", "_physical"]
        cap = fleet.set_index(main, verify_integrity=True).active_mw
        hist = train[[*main, "block_id", "maxavail_mw"]].copy()
        hist["active_mw"] = cap.reindex(pd.MultiIndex.from_frame(hist[main])).to_numpy()
        hist["availability_share"] = (
            hist.maxavail_mw / hist.active_mw.where(hist.active_mw > 0)
        ).clip(0, 1)
        self.lookup = ["donor", "_physical", "block_id"]
        fields = ["maxavail_mw", "availability_share"]
        self.history = hist.rename(columns={"calendar_date": "donor"}).set_index(
            self.lookup, verify_integrity=True
        )[fields]
        self.fallback = self.history.groupby(level=self.lookup[1:])[fields].median()
        self.net = train.groupby(
            ["calendar_date", "block_id", "region_id"], observed=True
        ).net_load_mw.mean()
        self.quotes = {
            c: train[c].dropna().iloc[-1] for c in FUELS if c in train and train[c].notna().any()
        }
        self.fleet = fleet[fleet.calendar_date.isin(days)].copy()
        self.fleet["carried_stage_a_snapshot"] = self.carried_stage_a_snapshot
        meta = train.drop_duplicates("model_entity", keep="last").set_index("model_entity")
        for c in ("station", "portfolio_resolved"):
            mapping = meta[c] if c in meta else pd.Series(dtype=object)
            self.fleet[c] = self.fleet.model_entity.map(mapping).fillna(self.fleet.model_entity)
        self.fleet.loc[self.fleet._physical.eq("QLD1__YABULU"), "station"] = "YABULU"
        if not self.fleet.calendar_date.nunique() == len(days):
            raise ValueError("missing delivery fleet")

    def frame(self, path_ids=None, *, use_dated_fleet_scaling: bool = True):
        """Toggle just the ceiling calculation on identical path and fleet keys."""
        plan = self.plan if path_ids is None else self.plan[self.plan.path_id.isin(path_ids)]
        if plan.empty:
            raise ValueError("empty path set")
        x = plan.merge(self.fleet, on="calendar_date", validate="m:m").merge(
            pd.DataFrame({"block_id": BLOCKS}), how="cross"
        )
        x = x.sort_values(
            ["path_id", "calendar_date", "block_id", "model_entity"], ignore_index=True
        )
        idx = pd.MultiIndex.from_frame(x[self.lookup])
        estimates = self.history.reindex(idx).reset_index(drop=True)
        x["capacity_fallback"] = estimates.maxavail_mw.isna() | estimates.availability_share.isna()
        fallback = self.fallback.reindex(idx.droplevel("donor")).reset_index(drop=True)
        estimates = estimates.fillna(fallback)
        ramp = x.commissioning_prior_mw / x.active_mw.where(x.active_mw > 0)
        x["availability_share"] = estimates.availability_share.fillna(ramp).fillna(0)
        x["maxavail_mw"] = (
            x.availability_share * x.active_mw
            if use_dated_fleet_scaling
            else estimates.maxavail_mw.fillna(0).where(x.active_mw > 0, 0)
        )
        # Preserve the stale comparator's block mean if it predates a
        # retirement. It is deliberately not an operational available-MW cap.
        x["physical_mw"] = np.maximum(x.active_mw, x.maxavail_mw)
        x["net_load_mw"] = self.net.reindex(
            pd.MultiIndex.from_frame(x[["donor", "block_id", "region_id"]])
        ).to_numpy()
        for c, value in self.quotes.items():
            x[c] = value
        if not np.isfinite(x[["net_load_mw", "maxavail_mw"]]).all().all():
            raise ValueError("missing Mode B drivers")
        return x.drop(columns="_physical")


def scenario(
    history,
    days,
    origin,
    *,
    n_paths=50,
    seed=472,
    law="coherent",
    use_dated_fleet_scaling: bool = True,
    roster_df=None,
    activity=None,
    commissioning_priors=None,
):
    """Convenience materializer. Use ModeBDrivers.frame in batches on big folds."""
    plan = path_plan(history, days, origin, n_paths=n_paths, seed=seed, law=law)
    drivers = ModeBDrivers(
        history,
        plan,
        origin,
        roster_df=roster_df,
        activity=activity,
        commissioning_priors=commissioning_priors,
    )
    return drivers.frame(use_dated_fleet_scaling=use_dated_fleet_scaling)


@dataclass(frozen=True)
class InnerSplit:
    selection: pd.DatetimeIndex
    calibration: pd.DatetimeIndex
    alerts: pd.DatetimeIndex
    initial_training_days: int
    reason: str | None

    @property
    def qualified(self):
        return self.reason is None


def inner_split(panel, origin, lead_days):
    """Reserve 60/45/30 consecutive days after 180+ initial training dates.

    Day labels are emulated at next NEM midnight. Require the last label
    strictly before the next issue, and separately gate delayed VRE regimes.
    """
    if lead_days not in (1, 90):
        raise ValueError("unsupported lead")
    history = eligible_history(panel, origin)
    dates = _days(history.calendar_date.unique())
    cutoff = nem_time(origin)
    parts = []
    reason = None
    for size in (30, 45, 60):
        eligible = dates[dates + DAY < cutoff]
        days = eligible[-size:]
        if len(days) != size or not days.equals(pd.date_range(days[0], periods=size)):
            reason = "insufficient consecutive inner dates"
        parts.append(days)
        cutoff = days[0] - lead_days * DAY if len(days) else dates.min()
    n = int((dates < cutoff).sum())
    if n < 180:
        reason = "fewer than 180 initial training days after lead embargoes"
    return InnerSplit(*reversed(parts), n, reason)


def _conditional_frame(real):
    keep = [*ID_COLS, "maxavail_mw", "station", "portfolio_resolved", "net_load_mw", *FUELS]
    return real[[c for c in keep if c in real]].copy().assign(path_id=0)


def _lineage(days, origin, train_end, lead_days, model, mode, source_sha256):
    return dict(
        inner_origin=origin,
        train_end=train_end,
        lead_days=lead_days,
        model=model,
        mode=mode,
        label_available_at=days + DAY,
        source_sha256=source_sha256,
    )


def conditional_oof(
    panel,
    days,
    outer_origin,
    *,
    lead_days,
    route="B1_v25",
    seed=42,
    step_days=15,
    source_sha256=None,
    include_vre_regimes=True,
    repricing="tiered",
    b3_blend=1.0,
):
    """Refit A anchors in expanding issues. Return matched (actual, forecast).

    The OOF curve is conditional on realized availability only in this
    explicitly labelled Mode A library. Never include a Mode B driver error.
    """
    days = _days(days)
    outer_origin = nem_time(outer_origin)
    if (
        step_days < 1
        or days[-1] + DAY >= outer_origin
        or days[-1] >= STAGE_A_END
        or not days.equals(pd.date_range(days[0], periods=len(days)))
    ):
        raise ValueError("late or nonconsecutive OOF window")
    actual = eligible_history(panel, outer_origin)
    actual = actual[actual.calendar_date.isin(days)].reset_index(drop=True)
    if actual.calendar_date.nunique() != len(days):
        raise ValueError("missing OOF labels")
    has_regimes = include_vre_regimes and actual.fuel.isin(["solar", "wind"]).any()
    if has_regimes:
        # Interpolated VRE labels only become usable after the quarter close.
        # Drop entire unreleased fleet vectors, never single VRE components.
        days = days[(days.to_period("Q") + 1).start_time < outer_origin]
        if not len(days):
            raise ValueError("no released VRE error blocks")
        actual = actual[actual.calendar_date.isin(days)].reset_index(drop=True)
    if source_sha256 is None:
        source_sha256 = sha256(
            pd.util.hash_pandas_object(actual, index=False).values.tobytes()
        ).hexdigest()
    pieces = []
    for i in range(0, len(days), step_days):
        segment = days[i : i + step_days]
        issue = segment[0] - lead_days * DAY
        model = V25Model(panel, issue, lead_days=lead_days)
        if model.days < 180:
            raise ValueError("fewer than 180 initial training days")
        test = actual[actual.calendar_date.isin(segment)]
        forecast = model.predict(
            _conditional_frame(test),
            route,
            seed=seed,
            analogue_mean=route.startswith("B2_"),
            repricing=repricing,
            b3_blend=b3_blend,
        )
        z = forecast.df
        z = z.assign(
            **_lineage(z.calendar_date, issue, model.last, lead_days, route, "A", source_sha256),
            innovation_applied=False,
        )
        if has_regimes:
            z["label_available_at"] = (z.calendar_date.dt.to_period("Q") + 1).dt.start_time
        pieces.append(z)
    oof = pd.concat(pieces, ignore_index=True)
    if route.startswith("B2_"):
        protection = b3_blend if route == "B2_hybrid_B3" else 0.0
        oof.attrs["analogue_treatment"] = (repricing, protection)
        if protection:
            # Preserve the predeclared seasonal or blended B3 coal anchors
            # through $0. Estimate and apply the CLR on the remaining bins.
            coal = oof.fuel.str.endswith("coal") & oof.block_id.eq(BLOCKS[2])
            oof[LOCK_COLS] = False
            oof.loc[coal, LOCK_COLS[: Q_COLS.index("q_0") + 1]] = True
    validate_oof(oof, outer_origin)
    return actual, oof


def _family(knot):
    return "solar" if knot in Q_COLS[:4] else "thermal" if knot in Q_COLS[4:7] else "high"


def _calibration_grid(rows):
    keys = ["calendar_date", "region_id", "lead_days", "period"]
    if "slot" in rows:
        keys.append("slot")
    x = rows.reset_index(drop=True).copy()
    if (
        not len(x)
        or x.duplicated([*keys, "knot"]).any()
        or x[keys].isna().any().any()
        or not x.knot.isin(Q_COLS).all()
        or not np.isfinite(x[["p10", "p50", "p90"]]).all().all()
        or (x.p10 < 0).any()
        or (x.p10 > x.p50).any()
        or (x.p50 > x.p90).any()
    ):
        raise ValueError("invalid or duplicate marginal quantiles")
    x["_family"] = x.knot.map(_family)
    x["_order"] = x.knot.map(dict(zip(Q_COLS, range(10))))
    return x, keys


def _quantile(scores):
    rank = int(np.ceil(0.8 * (len(scores) + 1)))
    return float(np.partition(np.asarray(scores), rank - 1)[rank - 1])


@dataclass
class MarginalCalibrator:
    """Fixed marginal corrections only. These never replace scenario draws."""

    origin: pd.Timestamp
    model: str
    lead_days: int
    floor: float
    tables: list
    fit_days: int
    design: dict | None = None

    def apply(self, rows, *, physical_upper_mw=None, bound_known_at=None):
        x, keys = _calibration_grid(rows)
        if (
            not x.lead_days.eq(self.lead_days).all()
            or ("model" in x and not x.model.eq(self.model).all())
            or (nem_series(x.calendar_date) < self.origin + self.lead_days * DAY).any()
            or nem_series(x.calendar_date)
            .between(STAGE_A_END, "2026-10-01", inclusive="left")
            .any()
        ):
            raise ValueError("calibration overlap or wrong model/lead")
        q = np.full(len(x), np.nan)
        level = np.full(len(x), -1)
        for i, (group, table) in enumerate(self.tables):
            unknown = ~np.isfinite(q)
            values = table.reindex(pd.MultiIndex.from_frame(x.loc[unknown, group])).to_numpy()
            level[unknown] = np.where(np.isfinite(values), i, -1)
            q[unknown] = values
        if not np.isfinite(q).all():
            raise ValueError("fewer than 30 distinct calibration days in pooled cell")
        scale = np.maximum(x.p90 - x.p10, self.floor)
        x["lower"] = np.maximum(0.0, np.minimum(x.p50, x.p10 - q * scale))
        x["upper"] = np.maximum(x.p50, x.p90 + q * scale)
        if physical_upper_mw is not None:
            # A realized maxavail_mw column is deliberately never read here.
            if bound_known_at is None or not nem_time(bound_known_at) < self.origin:
                raise ValueError("physical bounds must be known before issue")
            limit = np.broadcast_to(np.asarray(physical_upper_mw, float), (len(x),))
            if not np.isfinite(limit).all() or (limit < x.p50).any():
                raise ValueError("physical bound conflicts with the forecast median")
            x["upper"] = np.minimum(x.upper, limit)
            x["_limit"] = limit
        ordered = x.sort_values([*keys, "_order"])
        by = ordered.groupby(keys, observed=True)
        if (by.p50.diff() < 0).any():
            raise ValueError("nonmonotone knot medians")
        x["lower"] = by.lower.cummax()
        x["upper"] = by.upper.cummax()
        if "_limit" in x and (x.upper > x._limit).any():
            raise ValueError("inconsistent knot bounds")
        return pd.DataFrame(
            dict(lower=x.lower, median=x.p50, upper=x.upper, q=q, pooling_level=level)
        ).set_axis(rows.index)


def fit_conformal(rows, outer_origin, *, floor=1.0):
    """Ascending rank ceil(.8*(n+1)) on a later untouched B ensemble split."""
    if not np.isfinite(floor) or floor <= 0:
        raise ValueError("positive predeclared scale floor required")
    validate_oof(rows, outer_origin, mode="B")
    if (
        "split" not in rows
        or not rows.split.eq("calibration").all()
        or "selection_available_at" not in rows
        or not (nem_series(rows.selection_available_at) < nem_series(rows.inner_origin)).all()
        or not np.isfinite(rows.y).all()
    ):
        raise ValueError("untouched chronological calibration split required")
    x, _ = _calibration_grid(rows)
    scale = np.maximum(x.p90 - x.p10, floor)
    x["u"] = np.maximum(x.p10 - x.y, x.y - x.p90) / scale
    tables = []
    for suffix in (["period", "knot"], ["period", "_family"], []):
        keys = ["region_id", "lead_days", *suffix]
        cells = x.groupby(keys, observed=True)
        n = cells.calendar_date.nunique()
        table = (
            cells.u.agg(_quantile)
            if (cells.size() >= 4).all()
            else cells.u.agg(lambda s: _quantile(s) if len(s) >= 4 else np.nan)
        )
        tables.append((keys, table[n >= 30]))
    if tables[-1][1].empty:
        raise ValueError("fewer than 30 distinct calibration days")
    return MarginalCalibrator(
        nem_time(outer_origin),
        x.model.iloc[0],
        int(x.lead_days.iloc[0]),
        float(floor),
        tables,
        int(x.calendar_date.nunique()),
    )


@dataclass
class _Panel:
    hours: np.ndarray  # [...,day,24,12,5]
    scan: np.ndarray  # [...,day,12,12,5], the observed HH window
    peg: np.ndarray  # [...,day,24,5]
    margin: np.ndarray  # [...,day,12,5], clipped Q300 less regional demand


def _environment(regional, days):
    stamps = pd.DatetimeIndex(days).repeat(12) + pd.to_timedelta(
        np.tile(np.arange(30, 42) * 30, len(days)), unit="min"
    )
    index = pd.MultiIndex.from_product([stamps, NEM_REGIONS])
    env = regional[["demand", "wind_available", "solar_available"]].reindex(index)
    if not np.isfinite(env).all().all() or (env.iloc[:, 1:] < 0).any().any():
        raise ValueError("incomplete demand or VRE ceiling grid")
    return env.to_numpy(float).reshape(len(days), 12, 5, 3)


def _observed(data, days):
    """Use actual hours and observed evening HH only. Never fabricate native slots."""
    from bidstack.layer2.error_blocks import reconcile_regimes

    def grid(frame, time, n, start, step, columns):
        times = days.repeat(n) + pd.to_timedelta(
            np.tile(start + np.arange(n) * step, len(days)), unit="min"
        )
        idx = pd.MultiIndex.from_product([times, NEM_REGIONS])
        totals = frame.groupby([time, "region_id"], observed=True)[columns].sum(min_count=1)
        if (
            len(totals) != len(idx)
            or not totals.index.isin(idx).all()
            or not np.isfinite(totals).all().all()
        ):
            raise ValueError("incomplete realized observations")
        return (
            totals.reindex(idx)
            .to_numpy(float)
            .reshape(len(days), n, 5, len(columns))
            .swapaxes(-1, -2)
        )

    def subset(source, time, count):
        rows = source[source.calendar_date.isin(days)].copy()
        if (
            rows.duplicated(["model_entity", time]).any()
            or not rows.groupby(["calendar_date", "model_entity"], observed=True)
            .size()
            .eq(count)
            .all()
        ):
            raise ValueError("missing or duplicate active entity slots")
        return rows

    hours = subset(data.hourly, "hour_start", 24)
    evening = subset(data.evening_hh, "evening_hh_start", 12)
    check_curves(hours[list(MW)])
    check_curves(evening[list(MW)])
    h = grid(hours, "hour_start", 24, 0, 60, list(MW))
    z = grid(evening, "evening_hh_start", 12, 900, 30, list(MW))
    vr = subset(data.vre_hourly, "hour_start", 24)
    keys = ["hour_start", "model_entity"]
    v = hours[hours.fuel.isin(["solar", "wind"])].set_index(keys, verify_integrity=True)
    if len(v) != len(vr):
        raise ValueError("unmatched VRE labels")
    packed = v.offered_mw.reindex(pd.MultiIndex.from_frame(vr[keys]))
    vr["peg"] = reconcile_regimes(
        vr[list(VRE_REGIME_COLS)], packed, native_offered_mw=vr.offered_mw
    )[:, 2]
    peg = grid(vr, "hour_start", 24, 0, 60, ["peg"])[:, :, 0]
    env = _environment(data.regional, days)
    supply = z[:, :, 8].copy()
    for k, fuel in enumerate(("wind", "solar"), 1):
        # One pool per region/fuel. Sum before clipping so additional entities
        # cannot multiply the same resource budget.
        evening["_fuel"] = evening.q_300.where(evening.fuel.eq(fuel), 0.0)
        generation = grid(evening, "evening_hh_start", 12, 900, 30, ["_fuel"])[:, :, 0]
        supply -= np.maximum(0, generation - env[..., k])
    margin = algebraic_margin(supply[..., None, :], env[..., 0])[..., 0, :]
    return _Panel(h, z, peg, margin)


def _predicted(path, regional, donors):
    from bidstack.layer3.trained import evaluate_slots_from_blocks

    env = _environment(regional, donors)
    h = reconcile_entity_to_regional(path.slots, path.regions, segments="hour")
    scan = reconcile_entity_to_regional(path.slots[:, 30:42], path.regions)
    vr = path.entities.fuel.isin(["solar", "wind"]).to_numpy()
    vre_ids = np.flatnonzero(vr)
    if path.entities.loc[vr].duplicated(["region_id", "fuel"]).any():
        raise ValueError("ambiguous VRE resource assignment")
    limits = np.full((len(donors), 48, len(vre_ids)), 0.0)
    peg = np.zeros((len(donors), 24, 5))
    for k, j in enumerate(vre_ids):
        r = path.regions[j]
        limits[:, 30:42, k] = env[..., r, 1 if path.entities.fuel.iloc[j] == "wind" else 2]
        peg[:, :, r] += (
            path.slots[:, :, j, 10].reshape(len(donors), 24, 2).mean(2)
            * path.regimes[:, HOUR_BLOCK, j, 2]
        )
    screened = evaluate_slots_from_blocks(
        path.slots, vre_mask=vr, resource_mw=limits, segments="evening"
    )
    q = reconcile_entity_to_regional(screened, path.regions, columns=[8])
    margin = algebraic_margin(q, env[..., 0])[..., 0, :]
    return _Panel(h, scan, peg, margin)


def _window_events(actual, predicted, actual_depth, predicted_depth, threshold):
    observed = actual.min(1) < 0
    probability = (predicted.min(2) < 0).mean(0)
    alarm = probability >= threshold
    false = alarm & ~observed
    hit = int((alarm & observed).sum())
    count = int(observed.sum())
    typical = np.median(predicted, axis=0)
    signed = np.median(predicted_depth, axis=0) - actual_depth

    def minima(margin):
        ties = np.isclose(margin, margin.min(1, keepdims=True), rtol=0, atol=1e-9)
        matched = (signed * ties).sum(1) / ties.sum(1)
        first = signed[np.arange(len(margin)), margin.argmin(1)]
        return dict(
            tied_days=int((ties.sum(1) > 1).sum()),
            false_alarm_signed_mw=float(matched[false].mean()) if false.any() else None,
            first_false_alarm_signed_mw=float(first[false].mean()) if false.any() else None,
        )

    return dict(
        days=len(observed),
        observed=count,
        expected=float(probability.sum()),
        count_bias=float(probability.sum() - count),
        threshold=threshold,
        probability=probability.tolist(),
        brier=float(((probability - observed) ** 2).mean()),
        hits=hit,
        misses=count - hit,
        false_alarms=int(false.sum()),
        recall=hit / count if count else None,
        precision=hit / int(alarm.sum()) if alarm.any() else None,
        false_positive_rate=(
            float(false.sum() / (len(observed) - count)) if count < len(observed) else None
        ),
        actual_minima=minima(actual),
        predicted_minima=minima(typical),
    )


def event_metrics(actual_margin, path_margin, *, actual_q300=None, path_q300=None, threshold=0.5):
    """Evaluate the boundary, main evening and union. Accept a 12- or 48-slot grid."""
    actual, forecast = np.asarray(actual_margin, float), np.asarray(path_margin, float)
    if (
        actual.ndim != 2
        or actual.shape[1] not in (12, 48)
        or forecast.ndim != 3
        or not forecast.size
        or forecast.shape[1:] != actual.shape
        or not 0 <= threshold <= 1
        or not np.isfinite(actual).all()
        or not np.isfinite(forecast).all()
    ):
        raise ValueError("matched finite evening grids required")
    depth = actual if actual_q300 is None else np.asarray(actual_q300, float)
    paths = forecast if path_q300 is None else np.asarray(path_q300, float)
    if (
        depth.shape != actual.shape
        or paths.shape != forecast.shape
        or not np.isfinite(depth).all()
        or not np.isfinite(paths).all()
    ):
        raise ValueError("unmatched Q300 grid")
    offset = 0 if actual.shape[1] == 48 else 30
    return {
        label: _window_events(
            actual[:, i - offset : j - offset],
            forecast[:, :, i - offset : j - offset],
            depth[:, i - offset : j - offset],
            paths[:, :, i - offset : j - offset],
            threshold,
        )
        for label, (i, j) in WINDOWS.items()
    }


def _bands(y, low, high):
    return dict(
        coverage80=float(((y >= low) & (y <= high)).mean()),
        width80=float((high - low).mean()),
        below_p10=float((y < low).mean()),
        above_p90=float((y > high).mean()),
        interval_score80=float(
            (high - low + 10 * np.maximum(low - y, 0) + 10 * np.maximum(y - high, 0)).mean()
        ),
    )


def _marginal_rows(days, region, model, lead, quantiles):
    index = pd.MultiIndex.from_product(
        [days, range(24), Q_COLS], names=["calendar_date", "slot", "knot"]
    )
    rows = index.to_frame(index=False)
    rows["period"] = np.asarray(BLOCKS)[HOUR_BLOCK[rows.slot]]
    rows["region_id"], rows["model"], rows["lead_days"] = region, model, lead
    rows[["p10", "p50", "p90"]] = np.asarray(quantiles).reshape(3, -1).T
    return rows


def _score_region(actual, ensemble, days, j, model, lead, calibrator=None):
    y = actual.hours[:, :, :10, j]
    z = ensemble.hours[:, :, :, :10, j]
    lo, mid, hi = np.quantile(z, [0.1, 0.5, 0.9], axis=0)
    err = abs(mid - y)
    yh = actual.scan[..., j]
    zh = ensemble.scan[..., j]
    scan = abs(np.median(zh, axis=0) - yh)[:, :, PEAK].mean(-1)
    margin = actual.margin[..., j]
    ties = np.isclose(margin, margin.min(1, keepdims=True), rtol=0, atol=1e-9)
    losses = err[:, 9:16, :][:, :, SOLAR].mean((0, 1))
    raw = _bands(y, lo, hi)
    point_crps = crps(y, z.transpose(1, 2, 3, 0))
    raw.update(
        crps=float(point_crps.mean()),
        crps_by_knot=point_crps.mean((0, 1)).tolist(),
        full_support_coverage=float(((y >= z.min(0)) & (y <= z.max(0))).mean()),
        per_knot_coverage=((y >= lo) & (y <= hi)).mean((0, 1)).tolist(),
        evening=_bands(y[:, 16:21], lo[:, 16:21], hi[:, 16:21]),
        solar=_bands(y[:, 9:16], lo[:, 9:16], hi[:, 9:16]),
    )
    calibrated = None
    if calibrator is not None:
        rows = _marginal_rows(days, NEM_REGIONS[j], model, lead, (lo, mid, hi))
        bands = calibrator.apply(rows)
        calibrated = _bands(y.ravel(), bands.lower.to_numpy(), bands.upper.to_numpy())
        calibrated["pooled_rows"] = int((bands.pooling_level > 0).sum())
        calibrated["fit_days"] = calibrator.fit_days
    events = event_metrics(
        margin, ensemble.margin[..., j], actual_q300=yh[..., 8], path_q300=zh[..., 8]
    )
    return dict(
        days=len(days),
        n=int(y.size),
        evening=float(err[:, 16:21, :][:, :, PEAK].mean()),
        boundary=float(scan[:, :2].mean()),
        tightest=float(((scan * ties).sum(1) / ties.sum(1)).mean()),
        tightest_first=float(scan[np.arange(len(days)), margin.argmin(1)].mean()),
        solar=float(losses.mean()),
        q_neg50=float(losses[0]),
        q_neg15=float(losses[1]),
        q_0=float(losses[2]),
        lgc=float(
            abs(actual.peg[:, 9:16, j] - np.median(ensemble.peg[:, :, 9:16, j], axis=0)).mean()
        ),
        availability_mae=float(
            abs(
                actual.hours[:, :, 11, j] - np.median(ensemble.hours[:, :, :, 11, j], axis=0)
            ).mean()
        ),
        raw=raw,
        calibrated=calibrated,
        events=events,
    )


def fit_fold(
    data,
    origin,
    lead_days,
    *,
    error_routes=(),
    include_legacy_residual=False,
    seed=42,
    repricing="tiered",
    b3_blend=1.0,
):
    """Fit a single origin. No call accepts outcomes or an outer complexity flag.

    The optional C1 residual compares matched structural vs corrected curves.
    It is an origin-safe refit, not the historical leaky v1 estimate.
    """
    origin = nem_time(origin)
    split = inner_split(data.blocks, origin, lead_days)
    model = V25Model(
        data.blocks, origin, lead_days=lead_days, hourly=data.hourly, evening_hh=data.evening_hh
    )
    model.audit.update(
        source_sha256=data.source_sha256,
        initial_training_days=split.initial_training_days,
        split_qualified=split.qualified,
        abstention=split.reason,
        error_support={},
        residual_enabled=False,
    )
    if not split.qualified:
        return model
    lock = split.calibration[0] - lead_days * DAY
    for name in dict.fromkeys(error_routes):
        if name == "C1_residual":
            raise ValueError("residual dispersion needs separate OOF anchors")
        completed = (split.selection.to_period("Q") + 1).start_time < lock
        if (
            completed.sum() < 22
            and data.blocks.loc[data.blocks.calendar_date.isin(split.selection), "fuel"]
            .isin(["solar", "wind"])
            .any()
        ):
            model.audit["error_support"][name] = dict(
                starts=max(0, int(completed.sum()) - 2),
                cutoff=str(lock),
                rows=0,
                abstention="fewer than 20 complete released VRE starts",
            )
            continue
        actual, oof = conditional_oof(
            data.blocks,
            split.selection,
            lock,
            lead_days=lead_days,
            route=name,
            seed=seed,
            source_sha256=data.source_sha256,
            repricing=repricing,
            b3_blend=b3_blend,
        )
        library = fit_error_library(actual, oof, outer_origin=lock)
        library_days = pd.DatetimeIndex(library.calendar_date.unique())
        starts = int(
            (
                (library_days + DAY).isin(library_days)
                & (library_days + 2 * DAY).isin(library_days)
            ).sum()
        )
        model.audit["error_support"][name] = dict(
            starts=starts, cutoff=str(lock), rows=len(library)
        )
        if starts >= 20:
            model.error_libraries[name] = library
    if include_legacy_residual:
        from bidstack.layer2.residual_gbdt import OOFResidual

        actual, oof = conditional_oof(
            data.blocks,
            split.selection,
            lock,
            lead_days=lead_days,
            route="C1_structural",
            seed=seed,
            source_sha256=data.source_sha256,
            include_vre_regimes=False,
        )
        model.residual = OOFResidual().fit(data.blocks, actual, oof, outer_origin=lock)
        model.audit["residual_enabled"] = True
    return model


def _ensemble(
    data,
    model,
    days,
    route,
    drivers,
    *,
    seed,
    use_dated_fleet_scaling,
    intensity,
    repricing="tiered",
    b3_blend=1.0,
):
    """Stream one full path at a time. Store only regional arrays for scoring."""
    from bidstack.layer2.analogues import donor_diagnostics

    if drivers is None:
        real = data.blocks[data.blocks.calendar_date.isin(days)]
        frame = _conditional_frame(real)
        paths = [0]
    else:
        paths = drivers.plan.path_id.unique()
    n, d = len(paths), len(days)
    panel = _Panel(
        np.empty((n, d, 24, 12, 5)),
        np.empty((n, d, 12, 12, 5)),
        np.empty((n, d, 24, 5)),
        np.empty((n, d, 12, 5)),
    )
    logs = []
    audit = dict(
        max_block_mean_error_mw=0.0,
        capacity_fallback_rows=0,
        seasonal_fallback_rows=0,
        active_rows=0,
        error_rows=0,
    )
    for i, path_id in enumerate(paths):
        if drivers is not None:
            frame = drivers.frame([path_id], use_dated_fleet_scaling=use_dated_fleet_scaling)
            donors = drivers.plan.loc[drivers.plan.path_id == path_id, "donor"]
            audit["capacity_fallback_rows"] += int(frame.capacity_fallback.sum())
        else:
            donors = days
        path = evaluate_path(
            model,
            frame,
            route,
            seed=seed,
            repricing=repricing,
            b3_blend=b3_blend,
            intensity=intensity,
        )
        if not path.days.equals(days):
            raise ValueError("incomplete prediction dates")
        audit["active_rows"] += len(frame)
        audit["max_block_mean_error_mw"] = max(
            audit["max_block_mean_error_mw"], path.audit["max_block_mean_error_mw"]
        )
        audit["seasonal_fallback_rows"] += path.audit.get("seasonal_fallback_rows", 0)
        for detail in path.audit.get("error_draws", {}).values():
            audit["error_rows"] += detail["applied_rows"]
        if "donors" in path.audit:
            logs.append(path.audit["donors"])
        predicted = _predicted(path, data.regional, donors)
        for field in ("hours", "scan", "peg", "margin"):
            getattr(panel, field)[i] = getattr(predicted, field)
        del path, predicted
    if logs:
        log = pd.concat(logs, ignore_index=True)
        audit["donors"] = asdict(donor_diagnostics(log))
        audit["donor_counts"] = {
            str(k.date()): int(v) for k, v in log.donor_date.value_counts().items()
        }
    return panel, audit


def _calibration_design(data, route, paths, seed, law, dated, intensity, repricing, b3_blend):
    """Identify the raw ensemble on which the marginal scores were fitted."""
    return dict(
        source_sha256=data.source_sha256,
        paths=paths,
        seed=seed,
        law=law,
        use_dated_fleet_scaling=dated,
        intensity=intensity,
        repricing=repricing if route.startswith("B2_") else None,
        b3_blend=b3_blend if route == "B2_hybrid_B3" else None,
    )


def calibrate_fold(
    data,
    model,
    route="B1_v25",
    *,
    n_paths=50,
    seed=472,
    use_dated_fleet_scaling=True,
    intensity=0.0,
    floor=1.0,
    repricing="tiered",
    b3_blend=1.0,
):
    """Fit marginal bands on a fresh B ensemble issued before the calibration split.

    An unqualified chronology returns None. Forecasters must show uncalibrated
    bands separately instead of borrowing a later quarter.
    """
    origin, lead = model.origin, model.lead_days
    if model.audit.get("source_sha256") != data.source_sha256:
        raise ValueError("wrong calibration source snapshot")
    split = inner_split(data.blocks, origin, lead)
    if not split.qualified:
        return None
    days = split.calibration
    issue = days[0] - lead * DAY
    local = V25Model(
        data.blocks, issue, lead_days=lead, hourly=data.hourly, evening_hh=data.evening_hh
    )
    if intensity:
        if route not in model.error_libraries:
            raise ValueError("unqualified calibration error library")
        library = model.error_libraries[route]
        if (
            not library.library_cutoff.eq(issue).all()
            or not library.source_sha256.eq(data.source_sha256).all()
        ):
            raise ValueError("calibration may only consume the earlier selection library")
        local.error_libraries[route] = library
    if route == "C1_residual":
        if model.residual is None or model.residual.train_end + DAY >= issue:
            raise ValueError("residual overlaps calibration")
        local.residual = model.residual
    plan = path_plan(data.blocks, days, issue, n_paths=n_paths, seed=seed)
    drivers = ModeBDrivers(data.blocks, plan, issue)
    ensemble, _ = _ensemble(
        data,
        local,
        days,
        route,
        drivers,
        seed=seed,
        use_dated_fleet_scaling=use_dated_fleet_scaling,
        intensity=intensity,
        repricing=repricing,
        b3_blend=b3_blend,
    )
    # Only these observed hourly knots enter the marginal calibration scores.
    # The auxiliary realized VRE split is not available at every inner issue.
    source = data.hourly[data.hourly.calendar_date.isin(days)]
    idx = pd.MultiIndex.from_product(
        [
            days.repeat(24) + pd.to_timedelta(np.tile(np.arange(24), len(days)), unit="h"),
            NEM_REGIONS,
        ]
    )
    y = source.groupby(["hour_start", "region_id"], observed=True)[Q_COLS].sum().reindex(idx)
    y = y.to_numpy().reshape(len(days), 24, 5, 10)
    records = []
    for j, region in enumerate(NEM_REGIONS):
        quantiles = np.quantile(ensemble.hours[..., :10, j], [0.1, 0.5, 0.9], axis=0)
        rows = _marginal_rows(days, region, route, lead, quantiles)
        rows["y"] = y[:, :, j].ravel()
        records.append(rows)
    held = pd.concat(records, ignore_index=True)
    held = held.assign(
        **_lineage(held.calendar_date, issue, local.last, lead, route, "B", data.source_sha256),
        split="calibration",
        selection_available_at=split.selection[-1] + DAY,
    )
    if held.label_available_at.max() >= split.alerts[0] - lead * DAY:
        raise ValueError("calibration labels reach alert tuning")
    result = fit_conformal(held, origin, floor=floor)
    result.design = _calibration_design(
        data,
        route,
        n_paths,
        seed,
        "coherent",
        use_dated_fleet_scaling,
        intensity,
        repricing,
        b3_blend,
    )
    return result


def _subset(ensemble, n):
    return _Panel(ensemble.hours[:n], ensemble.scan[:n], ensemble.peg[:n], ensemble.margin[:n])


def _convergence(ensemble, actual, counts):
    result = {}
    for n in counts:
        if not 1 <= n <= len(ensemble.hours):
            raise ValueError("invalid convergence prefix")
        sample = _subset(ensemble, n)
        scores = {}
        for j, region in enumerate(NEM_REGIONS):
            y = actual.hours[:, :, :10, j]
            z = sample.hours[:, :, :, :10, j]
            lo, hi = np.quantile(z, [0.1, 0.9], axis=0)
            scores[region] = dict(
                **_bands(y, lo, hi),
                crps=float(crps(y, z.transpose(1, 2, 3, 0)).mean()),
                expected_tight_days=float((sample.margin[..., j].min(2) < 0).sum(1).mean()),
            )
        result[str(n)] = scores
    return result


def _resample_enumeration(panel, plan, history, days, origin, seed, counts):
    """Draw from fixed B1 atoms; no second model fit or independent driver law."""
    draws = path_plan(history, days, origin, n_paths=max(counts), seed=seed, law="daily")
    support = plan.set_index(["calendar_date", "donor"], verify_integrity=True).path_id
    ids = support.reindex(pd.MultiIndex.from_frame(draws[["calendar_date", "donor"]]))
    if ids.isna().any():
        raise ValueError("daily draw outside the enumerated B1 support")
    path = ids.to_numpy(int).reshape(-1, len(days))
    sample = [
        x[path, np.arange(len(days))] for x in (panel.hours, panel.scan, panel.peg, panel.margin)
    ]
    return _Panel(*sample)


def evaluate_fold(
    data,
    fold,
    *,
    routes=("B1_v25", "C1_structural", "B2_hybrid", "B2_hybrid_B3"),
    model=None,
    n_paths=50,
    seed=472,
    law="coherent",
    use_dated_fleet_scaling: bool = True,
    intensity=0.0,
    calibrators=None,
    convergence_paths=(),
    repricing="tiered",
    b3_blend=1.0,
):
    """Return one JSON-safe fold. Reuse a fit across its A/B pair.

    Set n_paths=200 and convergence_paths=(50, 200) for the paired pilot.
    For the finite-law B1 control pass routes=("B1_legacy",), law="enumerated".
    In that cell convergence_paths resamples the 35 forecast atoms per day.
    No outer score or prior-fold decision is ever passed back into a model.
    """
    origin, lead = nem_time(fold.origin), fold.lead_days
    days = pd.date_range(nem_time(fold.test_start), nem_time(fold.test_end), inclusive="left")
    if (
        fold.mode not in ("A", "B")
        or days[-1] >= STAGE_A_END
        or days[0] < origin + lead * DAY
        or not routes
        or len(set(routes)) != len(routes)
    ):
        raise ValueError("invalid or quarantined fold")
    if law == "enumerated" and (
        fold.mode != "B" or intensity or not all(r.startswith("B1_") for r in routes)
    ):
        raise ValueError("enumeration requires deterministic B1 allocations")
    if model is None:
        model = fit_fold(
            data,
            origin,
            lead,
            error_routes=routes if intensity else (),
            include_legacy_residual="C1_residual" in routes,
            seed=seed,
            repricing=repricing,
            b3_blend=b3_blend,
        )
    if (
        model.origin != origin
        or model.lead_days != lead
        or model.last >= origin
        or model.audit.get("source_sha256") != data.source_sha256
    ):
        raise ValueError("wrong fold fit")
    if intensity and any(r not in model.error_libraries for r in routes):
        raise ValueError("unqualified error library, use an explicitly labelled raw control")
    for route in routes:
        cal = (calibrators or {}).get(route)
        if cal is None:
            continue
        if cal.origin != origin or cal.model != route or cal.lead_days != lead:
            raise ValueError("mismatched calibration cutoff, model or lead")
        if cal.design is not None and cal.design != _calibration_design(
            data, route, n_paths, seed, law, use_dated_fleet_scaling, intensity, repricing, b3_blend
        ):
            raise ValueError("mismatched calibration ensemble")
    drivers = None
    if fold.mode == "B":
        plan = path_plan(data.blocks, days, origin, n_paths=n_paths, seed=seed, law=law)
        drivers = ModeBDrivers(data.blocks, plan, origin)
    elif calibrators or intensity:
        raise ValueError("Mode A point diagnostics cannot use Mode B corrections")
    actual = _observed(data, days)
    scores, audit, convergence = {}, {}, {}
    for route in routes:
        panel, audit[route] = _ensemble(
            data,
            model,
            days,
            route,
            drivers,
            seed=seed,
            use_dated_fleet_scaling=use_dated_fleet_scaling,
            intensity=intensity,
            repricing=repricing,
            b3_blend=b3_blend,
        )
        cal = (calibrators or {}).get(route)
        scores[route] = {
            r: _score_region(actual, panel, days, j, route, lead, cal)
            for j, r in enumerate(NEM_REGIONS)
        }
        if convergence_paths:
            if law == "enumerated":
                sample = _resample_enumeration(
                    panel, plan, data.blocks, days, origin, seed, convergence_paths
                )
                convergence[route] = _convergence(sample, actual, convergence_paths)
                convergence[route]["full_35"] = _convergence(panel, actual, (35,))["35"]
                del sample
            else:
                convergence[route] = _convergence(panel, actual, convergence_paths)
        del panel
    plan_digest = (
        sha256(pd.util.hash_pandas_object(plan, index=False).values.tobytes()).hexdigest()
        if drivers is not None
        else None
    )
    return dict(
        quarter=fold.quarter,
        lead=lead,
        mode=fold.mode,
        origin=str(origin),
        diagnostic=fold.diagnostic,
        train_last=str(model.last),
        fit=model.audit,
        repricing=repricing,
        b3_blend=b3_blend,
        basis="v2_corrected",
        margin_mode="algebraic",
        strict_receipts=False,
        source_sha256=data.source_sha256,
        path_plan_sha256=plan_digest,
        seed=seed,
        paths=int(plan.path_id.nunique()) if drivers is not None else 1,
        law=law if drivers is not None else "conditional",
        intensity=intensity,
        use_dated_fleet_scaling=use_dated_fleet_scaling if drivers is not None else None,
        latest_driver=str(plan.donor.max()) if drivers is not None else None,
        holiday_mismatches=(
            int((plan.holiday_mask != plan.donor_holiday_mask).sum()) if drivers is not None else 0
        ),
        scores=scores,
        audit=audit,
        convergence=convergence,
    )


def fleet_scaling_ablation(
    data, fold, *, n_paths=50, seed=472, law="coherent", route="B1_legacy", model=None
):
    """Compare paired median regional B4 offers at 0/100/300 on identical days."""
    if fold.mode != "B":
        raise ValueError("the dated fleet ablation is a Mode B comparison")
    origin = nem_time(fold.origin)
    days = pd.date_range(nem_time(fold.test_start), nem_time(fold.test_end), inclusive="left")
    if days[-1] >= STAGE_A_END:
        raise ValueError("holdout excluded")
    if model is None:
        model = fit_fold(data, origin, fold.lead_days)
    if (
        model.origin != origin
        or model.lead_days != fold.lead_days
        or model.audit.get("source_sha256") != data.source_sha256
    ):
        raise ValueError("wrong ablation fit")
    plan = path_plan(data.blocks, days, origin, n_paths=n_paths, seed=seed, law=law)
    drivers = ModeBDrivers(data.blocks, plan, origin)
    labels = data.blocks[data.blocks.calendar_date.isin(days) & data.blocks.block_id.eq(BLOCKS[3])]
    measures = ["q_0", "q_100", "q_300"]
    keys = ["calendar_date", "region_id"]
    target = (
        labels.groupby(keys, observed=True)[measures]
        .sum()
        .reindex(pd.MultiIndex.from_product([days, NEM_REGIONS], names=keys))
    )
    if not np.isfinite(target).all().all():
        raise ValueError("unmatched Layer 1 outcomes")
    estimates = {False: [], True: []}
    for path in plan.path_id.unique():
        for scaled in estimates:
            frame = drivers.frame([path], use_dated_fleet_scaling=scaled)
            pred = model.predict(frame, route, seed=seed).df
            pred = pred[pred.block_id.eq(BLOCKS[3])].groupby(keys, observed=True)[measures].sum()
            aligned = pred.reindex(target.index)
            if not np.isfinite(aligned).all().all() or len(pred) != len(target):
                raise ValueError("unmatched Layer 1 forecast keys")
            estimates[scaled].append(aligned.to_numpy())
    stale, dated = [
        float(((np.median(estimates[k], axis=0) - target.to_numpy()) ** 2).mean())
        for k in (False, True)
    ]
    return dict(
        quarter=fold.quarter,
        lead=fold.lead_days,
        route=route,
        n=int(target.size),
        stale_mse=stale,
        dated_mse=dated,
        mse_reduction=stale - dated,
        reduction_fraction=(stale - dated) / stale if stale else None,
    )


def residual_comparison(folds, *, residual_route="C1_residual"):
    """Paired MW cost of adding the optional residual, by quarter and region.

    Positive deltas favour C1_structural. Only compare two predictions made
    in the same fold on the same keys. Frozen historical numbers are never
    substituted for a missing or unqualified refit.
    """
    rows = []
    for fold in folds:
        if fold["diagnostic"]:
            continue
        scores = fold["scores"]
        if not {"C1_structural", residual_route}.issubset(scores):
            raise ValueError("missing paired residual control")
        for region in NEM_REGIONS:
            a, b = scores["C1_structural"][region], scores[residual_route][region]
            if a["n"] != b["n"] or a["days"] != b["days"]:
                raise ValueError("unmatched residual comparison")
            structural = 0.5 * (a["evening"] + a["tightest"])
            residual = 0.5 * (b["evening"] + b["tightest"])
            if not np.isfinite([structural, residual]).all():
                raise ValueError("nonfinite residual losses")
            rows.append(
                dict(
                    mode=fold["mode"],
                    lead=fold["lead"],
                    quarter=fold["quarter"],
                    region=region,
                    structural_mw=structural,
                    with_residual_mw=residual,
                    delta_mw=residual - structural,
                )
            )
    result = pd.DataFrame(rows)
    if result.empty or result.duplicated(["mode", "lead", "quarter", "region"]).any():
        raise ValueError("empty or duplicate residual comparison")
    return result
