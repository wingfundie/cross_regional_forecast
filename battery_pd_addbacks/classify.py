"""Behavioural groups for the battery fleet, from rolling statistics of its offers.

Each battery's daily statistics over the latest ``cfg.label_days`` days are tested in a fixed order:
FCAS-active (S4), late release (S2), early supply (S1), higher offers (S3), and mixed (S5) if none applies.
A battery without enough evidence is S0. It keeps the last group it earned, or takes an assumed one.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import COLUMNS, EVENING, MEASURES, WINDOWS, Config, MissingInputError, Rules, Window
from .ingest import (SERVICES, available_days, cached_facts, compact, digest, file_sha256, load_prices, load_registry,
                     read_report, resolve_day, shift, store_table, trading_days)
from .replay import code_digest, offer_times, read_offers, run_days

DAYTIME = (73, 132)  # interval ends 10:05 to 15:00, when batteries charge
LARGE_RELEASE = 0.20 - 1e-7  # share of MAXAVAIL repriced to A$300 or below inside the final 30 minutes
EVENT_PRICE = 300.0  # a region's day is an event day if any interval clears above this
OPEN_PERIODS = 12  # a day counts as active after an hour of open offers

COUNTS = ["peak_n", "peak_base", "peak_cheap", "mid_n", "t30_n", "t30_cap", "t30_cheap", "t30_down",
          "any_offer", "obs", "intervention_n", "gate_cycles"]
STATISTICS = ["duid", "day", "region", "mw", "mwh", *COUNTS, "fcas_peak", "event_day"]


# --- daily statistics ---------------------------------------------------------------------------------------

def daily_statistics(cfg: Config, day: str) -> pd.DataFrame:
    """One row per registered battery: the interval counts and MW sums behind its label for one trading day."""
    inputs, registry, prices = resolve_day(cfg, day), load_registry(cfg, day), load_prices(cfg, [day])
    table = pd.read_parquet(inputs.dispatch_table, columns=["duid", "period", "applied", "bid_day", "intervention",
                                                            "local_code", "initial", "target", *SERVICES])
    table = table[table.duid.isin(registry.index)].join(registry[["region", "mw", "mwh"]], on="duid").merge(
        prices[["region", "period", "suspended"]], on=["region", "period"], validate="m:1")

    books = read_offers(read_report(inputs.offers), day, registry.index, ["GEN", "LOAD"])
    gen, load = books["GEN"], books["LOAD"]
    period, submitted = table.period.to_numpy("int64"), offer_times(table, day)
    unit = gen.locate(table.duid)
    used = gen.applied(unit, submitted)
    earlier = gen.standing(unit, 300 * (period - 1) - 1800, used)
    now, before = (pd.DataFrame(gen.measure(version, period), columns=MEASURES) for version in (used, earlier))
    charge = pd.DataFrame(load.measure(load.applied(load.locate(table.duid), submitted), period), columns=MEASURES)

    ordinary = ~table.intervention & ~table.suspended
    clear = ordinary & (table.local_code <= 0)  # and not held by a local constraint
    evening = clear & table.period.between(*EVENING)
    supplied = evening & (now.tot > 0)
    same_prices = (gen.prices[used] == gen.prices[earlier]).all(axis=1) & (earlier >= 0)
    comparable = evening & same_prices & (now.cap > 0) & ((before.cap - now.cap).abs() <= 0.001)
    released = (now.q300 - before.q300) / now.cap
    intervals = pd.DataFrame({
        "peak_n": supplied,
        "peak_base": now.tot.where(supplied, 0.0),
        "peak_cheap": now.q300.where(supplied, 0.0),
        "mid_n": clear & table.period.between(*DAYTIME) & (charge.tot > 0),
        "t30_n": comparable,
        "t30_cap": before.cap.where(evening, 0.0),
        "t30_cheap": before.q300.where(evening, 0.0),
        "t30_down": comparable & (released >= LARGE_RELEASE),
        "any_offer": (now.cap > 0) | (charge.cap > 0),
        "obs": True,
        "intervention_n": ~ordinary,
        "gate_cycles": (table.initial + table.target).clip(lower=0) / 24 / table.mwh,  # mean MW over 5 minutes
    })
    stats = intervals.groupby(table.duid).sum().reindex(registry.index, fill_value=0)
    enabled = table[list(SERVICES)].fillna(0).max(axis=1) / table.mw
    stats["fcas_peak"] = enabled.where(ordinary).groupby(table.duid).mean()
    stats["event_day"] = registry.region.map(prices.groupby("region").rrp.max() > EVENT_PRICE)
    return registry[["region", "mw", "mwh"]].join(stats).assign(day=day).reset_index()[STATISTICS]


def _cache(cfg: Config, day: str) -> tuple[Path, dict[str, Any]]:
    inputs = resolve_day(cfg, day)
    register = load_registry(cfg, day)[["region", "mw", "mwh"]]
    return cfg.paths.data / "daily_statistics" / f"{compact(day)}.parquet", {
        "code": code_digest("ingest", "replay", "classify"),
        "offers": inputs.offers.sha256,
        "dispatch_table": file_sha256(inputs.dispatch_table),
        "prices": inputs.prices.sha256,
        "register": digest(register.reset_index().to_dict("list")),
    }


def _store_statistics(cfg: Config, day: str) -> None:
    path, inputs = _cache(cfg, day)
    store_table(path, daily_statistics(cfg, day), inputs)


def load_statistics(cfg: Config, through: str, *, workers: int | None = None) -> pd.DataFrame:
    """Daily statistics for every battery up to ``through``, with the activity screen applied.

    Days covered by the earlier study use its rows, marked ``masked``: it left out intervals in which a network
    constraint acted on the battery. Later days are computed here, without that mask, and cached.
    """
    frames, warmup, last = [], pd.DataFrame(columns=["day", "duid", "cycles"]), ""
    legacy = cfg.paths.legacy / "statistics.parquet"
    if legacy.is_file():
        rows = pd.read_parquet(legacy, columns=STATISTICS)
        last = rows.day.max()
        frames.append(rows[rows.day <= through].assign(masked=True))
        warmup = pd.read_parquet(cfg.paths.legacy / "warmup.parquet", columns=["day", "duid", "cycles"])
    caches = {day: _cache(cfg, day) for day in available_days(cfg) if last < day <= through}
    run_days(_store_statistics, cfg, [day for day, cache in caches.items() if cached_facts(*cache) is None], workers)
    frames += [pd.read_parquet(path).assign(masked=False) for path, _ in caches.values()]
    if not any(through in frame.day.values for frame in frames):
        raise MissingInputError(f"{through}: no statistics for this day; run ingest")
    stats = pd.concat(frames, ignore_index=True)
    required = trading_days(shift(through, 1 - cfg.label_days), through)
    if missing := sorted(set(required) - set(stats.day)):
        raise MissingInputError(f"missing label statistics for {', '.join(missing)}; run ingest")
    if cfg.rules.screen_warmup_days > 0:
        screen_start = shift(required[0], -cfg.rules.screen_warmup_days)
        covered = set(stats.day) | set(warmup.day)
        if missing_warmup := sorted(set(trading_days(screen_start, shift(required[0], -1))) - covered):
            more = f" and {len(missing_warmup) - 5} more" if len(missing_warmup) > 5 else ""
            raise MissingInputError(
                f"missing activity-screen warmup days {', '.join(missing_warmup[:5])}{more}; run ingest")
    stats = stats.join(_screen(stats, warmup), on=["day", "duid"])
    stats["active_day"] = (stats.any_offer >= OPEN_PERIODS) & (stats.obs == 288) & (stats.intervention_n == 0)
    stats["valid_day"] = stats.screened & stats.active_day
    stats = stats.sort_values(["day", "duid"], ignore_index=True)
    stats.attrs["warmup_first"] = str(warmup.day.min()) if not warmup.empty else ""
    return stats


def _screen(stats: pd.DataFrame, warmup: pd.DataFrame) -> pd.Series:
    """Whether each battery had proved itself before each day, with a full cycle in 7 days and four in 28."""
    cycles = stats[["day", "duid", "gate_cycles"]].rename(columns={"gate_cycles": "cycles"})
    if not warmup.empty:
        cycles = pd.concat([warmup, cycles])
    daily = cycles.pivot(index="day", columns="duid", values="cycles").astype(float)
    daily = daily.reindex(trading_days(daily.index[0], daily.index[-1]))
    passed = (daily.rolling(7, min_periods=1).sum() >= 1) & (daily.rolling(28, min_periods=1).sum() >= 4)
    screened = passed.cummax().shift(fill_value=False)
    return screened.stack(future_stack=True).rename("screened").rename_axis(["day", "duid"])


# --- labels -------------------------------------------------------------------------------------------------

def label_units(stats: pd.DataFrame, as_of: str, cfg: Config) -> pd.DataFrame:
    """The group each battery earns from the ``cfg.label_days`` days to ``as_of``, with its measures, by DUID.

    Only valid days without a price event count towards the measures.
    """
    rules = cfg.rules
    rows = stats[stats.day.between(shift(as_of, 1 - cfg.label_days), as_of)]
    days = rows.groupby("duid")[["active_day", "screened"]].sum()
    normal = rows[rows.valid_day & ~rows.event_day].groupby("duid")
    sums = normal[COUNTS].sum().reindex(days.index, fill_value=0)
    out = pd.DataFrame({
        "normal_days": normal.size().reindex(days.index, fill_value=0),
        "peak_intervals": sums.peak_n,
        "charge_intervals": sums.mid_n,
        "late_intervals": sums.t30_n,
        "peak_cheap": sums.peak_cheap / sums.peak_base.where(sums.peak_base > 0),
        "t30_cheap": sums.t30_cheap / sums.t30_cap.where(sums.t30_cap > 0),
        "t30_release": sums.t30_down / sums.t30_n.where(sums.t30_n > 0),
        "fcas_intensity": normal.fcas_peak.mean().reindex(days.index),
    })
    shortfalls = {
        "no open day": days.active_day == 0,
        "activity gate pending": days.screened == 0,
        "short history": out.normal_days < rules.min_days,
        "thin evening supply": out.peak_intervals < rules.min_intervals,
        "thin daytime load": out.charge_intervals < rules.min_intervals,
        "thin matched history": out.late_intervals < rules.min_intervals,
    }
    out["reason"] = np.select(list(shortfalls.values()), list(shortfalls), "eligible")
    scored = (out.reason == "eligible") & out[["peak_cheap", "t30_cheap", "t30_release"]].notna().all(axis=1)
    out["label"] = np.select(
        [~scored, out.fcas_intensity >= rules.fcas_share, out.t30_release >= rules.late_release,
         out.t30_cheap >= rules.early_supply, out.peak_cheap <= rules.higher_offers],
        ["S0", "S4", "S2", "S1", "S3"], "S5")
    return out


def _margins(labels: pd.DataFrame, rules: Rules) -> list[float]:
    """Distance from each battery's measures to the nearest threshold that would change its group.

    A test that comes after the deciding one cannot change the outcome, so it does not count.
    """
    gaps = pd.DataFrame({  # in test order, so the running minimum in a group's column covers the tests it met
        "S4": (labels.fcas_intensity - rules.fcas_share).abs(),
        "S2": (labels.t30_release - rules.late_release).abs(),
        "S1": (labels.t30_cheap - rules.early_supply).abs(),
        "S3": (labels.peak_cheap - rules.higher_offers).abs()}).cummin(axis=1)
    gaps = gaps.assign(S5=gaps.S3, S0=np.nan)
    return [gaps.at[duid, label] for duid, label in labels.label.items()]


def classify_fleet(cfg: Config, window: Window, stats: pd.DataFrame, horizons: pd.DataFrame,
                   registry: pd.DataFrame) -> pd.DataFrame:
    """Status, group and evidence for every battery in the register, using data up to ``window.as_of``.

    A measured battery has a group of its own and enough history to be counted directly. A provisional one has
    a group but too little history, so it is scaled from its group. A commissioning one has never earned a
    group and takes the configured assumption. The result has the ``units`` columns up to ``is_default``.
    """
    stats = stats[stats.day <= window.as_of]
    start = min(shift(stats.day.min(), cfg.label_days - 1), window.as_of)
    labelled = {day: label_units(stats, day, cfg) for day in trading_days(start, window.as_of)}
    current = labelled[window.as_of].reindex(registry.index)
    current = current.fillna({"label": "S0", "reason": "no open day", "normal_days": 0, "peak_intervals": 0,
                              "charge_intervals": 0, "late_intervals": 0})
    history = pd.DataFrame({day: labels.label for day, labels in labelled.items()}).reindex(registry.index)
    # Find each DUID's latest non-S0 label explicitly across dates; avoids pandas ffill(axis=1) single-column bug.
    earned = pd.Series(
        [next((lbl for lbl in reversed(row) if pd.notna(lbl) and lbl != "S0"), pd.NA)
         for row in history.to_numpy()],
        index=registry.index,
        dtype="string",
    )

    peak = horizons[horizons.day.isin(window.days) & horizons.period.between(*WINDOWS["peak_17_20"])]
    peak = peak[peak.app_cap.notna()]
    is_open = (peak.app_cap > 0).groupby(peak.duid)
    open_share = is_open.mean().reindex(registry.index, fill_value=0.0)
    first_valid = stats[stats.valid_day].groupby("duid").day.min().reindex(registry.index, fill_value="")
    settled = (first_valid != "") & ((first_valid <= window.label_from) | (
        (first_valid <= window.first) & (open_share >= cfg.rules.promote_open_share)))

    units = registry[["name", "participant", "region", "mw", "mwh"]].join(current)
    units["hours"] = units.mwh / units.mw
    units["status"] = np.select([earned.isna(), settled], ["commissioning", "measured"], "provisional")
    units["label_basis"] = np.select([current.label != "S0", earned.notna()], ["rule", "carried"], "assumption")
    units["first_valid_day"] = first_valid
    units["open_share"] = open_share
    units["open_slots"] = is_open.sum().reindex(registry.index, fill_value=0)
    units["margin"] = _margins(current, cfg.rules)
    units["persistence"] = history.iloc[:, -cfg.rules.persistence_days:].eq(current.label, axis=0).mean(axis=1)
    assumed = {duid: cfg.assumption(duid) for duid in units.index[earned.isna()]}
    for case in ("low", "central", "high"):
        units[f"assumed_{case}"] = [getattr(assumed[d], case) if d in assumed else earned[d] for d in units.index]
    for field in ("tier", "owner_note", "basis"):
        units[field] = [getattr(assumed[d], field) if d in assumed else "" for d in units.index]
    units["is_default"] = [d in assumed and assumed[d].is_default for d in units.index]
    units["archetype"] = units.assumed_central
    counts = ["open_slots", "normal_days", "peak_intervals", "charge_intervals", "late_intervals"]
    columns = COLUMNS["units"][:COLUMNS["units"].index("is_default") + 1]
    return units.astype(dict.fromkeys(counts, "int64")).rename_axis("duid").reset_index()[list(columns)]
