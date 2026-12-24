"""What each battery had on offer at every lead time, for each evening interval.

The offer file for trading day D holds every version a battery submitted for D. At a given lead time the
standing offer is the newest version submitted by then, unless that is newer than the version dispatch
went on to use. The gap between the two is supply that a Predispatch run could not yet see.
"""
from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from functools import lru_cache, partial
from itertools import repeat
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl

from .config import EVENING, HORIZON_KEYS, HORIZONS, MEASURES, Config, Horizon, IntegrityError
from .ingest import (STAMP, DayInputs, Report, cached_facts, compact, day_start, digest, file_sha256, load_registry,
                     read_report, resolve_day, store_table)

PERIODS = np.arange(EVENING[0], EVENING[1] + 1)
PRICES = [f"PRICEBAND{i}" for i in range(1, 11)]
BANDS = [f"BANDAVAIL{i}" for i in range(1, 11)]
LIMITS = dict(zip(MEASURES[1:], (np.inf, 100.0, 300.0, 1000.0), strict=True))  # A$/MWh; "tot" takes every band
VALUES = [f"{horizon}_{measure}" for horizon in HORIZON_KEYS for measure in MEASURES]

_SPAN = 1 << 40  # keeps units apart on one clock: far longer in seconds than any offer's age
NEVER = -_SPAN // 4  # earlier than any offer


# --- offers -------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class OfferBook:
    """Every offer version for one trading day and direction, searched for the whole fleet at once.

    Versions run by unit, then by submission time. Each divides the day into period ranges, and ``ends``
    numbers the last period of every range as ``288 * version + period - 1``. Both ``clock`` and ``ends``
    ascend, so a sorted search finds the version for any unit and time, and the range for any version and
    period. A lookup that finds nothing gives -1.
    """

    units: pd.Index  # DUIDs with at least one version
    owner: np.ndarray  # version -> position in ``units``
    clock: np.ndarray  # version -> _SPAN * owner + seconds from 04:00 on D to submission
    prices: np.ndarray  # version x band, A$/MWh
    ends: np.ndarray  # range
    bands: np.ndarray  # range x band, MW
    cap: np.ndarray  # range, MAXAVAIL in MW

    def locate(self, duids: Sequence[str]) -> np.ndarray:
        return self.units.get_indexer(duids)

    def _newest(self, unit: np.ndarray, cutoff: np.ndarray) -> np.ndarray:
        version = np.searchsorted(self.clock, unit * _SPAN + cutoff, side="right") - 1
        return np.where((version >= 0) & (self.owner[version] == unit), version, -1)

    def applied(self, unit: np.ndarray, submitted: np.ndarray) -> np.ndarray:
        """The version submitted at exactly that second, which is how dispatch records the offer it used."""
        version = self._newest(unit, submitted)
        return np.where((version >= 0) & (self.clock[version] == unit * _SPAN + submitted), version, -1)

    def standing(self, unit: np.ndarray, cutoff: np.ndarray, applied: np.ndarray) -> np.ndarray:
        """The newest version submitted by ``cutoff``, if dispatch had a known offer at least as new."""
        version = self._newest(unit, cutoff)
        return np.where(version <= applied, version, -1)

    def measure(self, version: np.ndarray, period: np.ndarray) -> np.ndarray:
        """Offered MW in ``MEASURES`` order, one row per pair. An unknown version gives NaN.

        Bands fill from the cheapest up to MAXAVAIL and prices never fall from band to band, so volume at or
        below a price is the smaller of MAXAVAIL and the bands at or below that price.
        """
        out = np.full((len(version), len(MEASURES)), np.nan)
        known = version >= 0
        version, period = version[known], period[known]
        at = np.searchsorted(self.ends, 288 * version + period - 1)
        bands, cap, prices = self.bands[at], self.cap[at], self.prices[version]
        offered = [np.minimum(np.where(prices <= limit, bands, 0).sum(axis=1), cap) for limit in LIMITS.values()]
        out[known] = np.column_stack([cap, *offered])
        return out


def read_offers(report: Report, day: str, duids: Collection[str], sides: Sequence[str]) -> dict[str, OfferBook]:
    """The day's energy offers from ``duids`` for each side: GEN is export, LOAD is import."""
    versions = report.table("BIDDAYOFFER", ["DUID", "DIRECTION", "BIDTYPE", "SETTLEMENTDATE", "OFFERDATE"], PRICES,
                            duids=duids).filter(pl.col("BIDTYPE") == "ENERGY")
    if not (versions["SETTLEMENTDATE"].str.slice(0, 10) == day.replace("-", "/")).all():
        raise IntegrityError(f"{report.name}: holds offers for a trading day other than {day}")
    ranges = report.table("BIDOFFERPERIOD_SPARSE", ["DUID", "DIRECTION", "OFFERDATETIME"],
                          ["PERIODID", "PERIODIDTO", "MAXAVAIL", *BANDS], duids=duids)
    return {side: _offer_book(versions.filter(pl.col("DIRECTION") == side), ranges.filter(pl.col("DIRECTION") == side),
                              day, f"{report.name} {side}") for side in sides}


def _offer_book(versions: pl.DataFrame, ranges: pl.DataFrame, day: str, name: str) -> OfferBook:
    if versions.is_empty():
        raise IntegrityError(f"{name}: no offers from registered batteries")
    versions = versions.sort("DUID", "OFFERDATE")
    ranges = ranges.sort("DUID", "OFFERDATETIME", "PERIODID")
    first, last = (ranges[column].cast(pl.Int64).to_numpy() for column in ("PERIODID", "PERIODIDTO"))
    opens = first == 1
    parents = ranges.filter(opens).select("DUID", OFFERDATE="OFFERDATETIME")
    if not parents.equals(versions.select("DUID", "OFFERDATE")):
        raise IntegrityError(f"{name}: versions and period ranges do not pair up")
    joined = np.where(opens[1:], last[:-1] == 288, first[1:] == last[:-1] + 1)
    if not (joined.all() and last[-1] == 288 and (first <= last).all()):
        raise IntegrityError(f"{name}: period ranges leave a gap or overlap")
    prices, bands = versions.select(PRICES).to_numpy(), ranges.select(BANDS).to_numpy()
    cap = ranges["MAXAVAIL"].to_numpy()
    if not ((np.diff(prices, axis=1) >= 0).all() and (bands >= 0).all() and (cap >= 0).all()):
        raise IntegrityError(f"{name}: a price ladder descends, or a volume is missing or negative")
    owner, units = pd.factorize(versions["DUID"].to_numpy())
    submitted = versions["OFFERDATE"].str.to_datetime(STAMP) - day_start(day).to_pydatetime()
    return OfferBook(pd.Index(units), owner, owner * _SPAN + submitted.dt.total_seconds().to_numpy(), prices,
                     288 * (np.cumsum(opens) - 1) + last - 1, bands, cap)


def offer_times(dispatch: pd.DataFrame, day: str) -> np.ndarray:
    """Seconds from 04:00 on D to the submission of the offer each interval used.

    NEVER marks an interval with no record, or one that carried over an offer made for an earlier day.
    """
    seconds = (dispatch.applied - day_start(day)).dt.total_seconds()
    return seconds.where(dispatch.bid_day == compact(day)).fillna(NEVER).to_numpy("int64")


# --- replay -------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ReplayAudit:
    replayed_days: tuple[str, ...]  # computed by this call; the other days came from the cache
    max_applied_diff_mw: float | None  # against the earlier study's tables, None where it has none
    max_t30_diff_mw: float | None
    availability_checked: int
    availability_mismatches: int
    availability_unresolved: int
    unregistered_units: tuple[str, ...]


def _cutoff(horizon: Horizon, period: np.ndarray) -> np.ndarray:
    """Seconds from 04:00 on D to a lead time: a fixed day-ahead gate, or a lead before the interval starts."""
    if horizon.kind == "abs":
        return np.full(len(period), horizon.seconds)
    return 300 * (period - 1) - horizon.seconds


def _replay(inputs: DayInputs, duids: Sequence[str]) -> tuple[pd.DataFrame, dict[str, Any]]:
    """One row per registered battery and evening period, with NaN where an offer cannot be resolved."""
    grid = pd.MultiIndex.from_product([duids, PERIODS], names=["duid", "period"])
    period = grid.get_level_values("period").to_numpy()
    dispatch = pd.read_parquet(inputs.dispatch_table, columns=["duid", "period", "applied", "bid_day", "avail"])
    dispatch = dispatch.astype({"period": "int64"}).set_index(["duid", "period"]).reindex(grid)
    book = read_offers(read_report(inputs.offers), inputs.day, duids, ["GEN"])["GEN"]
    unit = book.locate(grid.get_level_values("duid"))
    applied = book.applied(unit, offer_times(dispatch, inputs.day))
    versions = [applied if h.kind == "applied" else book.standing(unit, _cutoff(h, period), applied) for h in HORIZONS]
    values = pd.DataFrame(np.hstack([book.measure(v, period) for v in versions]), columns=VALUES, dtype="float32")
    carried = dispatch.bid_day.notna() & (dispatch.bid_day != compact(inputs.day))
    keys = pd.DataFrame({"day": inputs.day, "duid": grid.get_level_values("duid"), "period": period.astype("int16"),
                         "carry": carried.to_numpy()})
    replayed_avail = values.app_cap.to_numpy(dtype=float)
    dispatch_avail = dispatch.avail.to_numpy(dtype=float)
    both_avail = np.isfinite(replayed_avail) & np.isfinite(dispatch_avail)
    one_side_avail = ~both_avail & (np.isfinite(replayed_avail) | np.isfinite(dispatch_avail))
    facts = {**_differences(inputs.legacy_offers, grid, values),
             "availability_checked": int(both_avail.sum()),
             "availability_mismatches": int((np.abs(replayed_avail[both_avail] - dispatch_avail[both_avail]) > 0.001).sum()),
             "availability_unresolved": int(one_side_avail.sum()),
             "unregistered_units": sorted(_storage_units(read_report(inputs.dispatch)) - set(duids))}
    return pd.concat([keys, values], axis=1), facts


def _differences(legacy_offers: Path | None, grid: pd.MultiIndex, values: pd.DataFrame) -> dict[str, float | None]:
    """Largest gap to the earlier study's own replay of the same intervals, in MW at or below A$300."""
    facts: dict[str, float | None] = {"max_applied_diff_mw": None, "max_t30_diff_mw": None}
    if legacy_offers:
        table = pd.read_parquet(legacy_offers, columns=["duid", "period", "g_q300", "g_t30_q300"])
        table = table.set_index(["duid", "period"]).reindex(grid)
        for fact, ours, theirs in (("max_applied_diff_mw", "app_q300", "g_q300"),
                                   ("max_t30_diff_mw", "T30m_q300", "g_t30_q300")):
            gap = np.abs(values[ours].to_numpy() - table[theirs].to_numpy())
            facts[fact] = float(np.nanmax(gap)) if np.isfinite(gap).any() else None
    return facts


def _storage_units(report: Report) -> set[str]:
    """DUIDs that report stored energy in dispatch, whether or not they are in the register."""
    levels = ["INITIAL_ENERGY_STORAGE", "ENERGY_STORAGE"]
    table = report.table("UNIT_SOLUTION", ["DUID"], levels)
    return set(table.filter(pl.any_horizontal(pl.col(levels).is_not_null()))["DUID"])


# --- cache --------------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def code_digest(*modules: str) -> str:
    """Hash of the package modules a cached table depends on."""
    return digest([file_sha256(Path(__file__).with_name(f"{module}.py")) for module in modules])


def _cache(cfg: Config, day: str) -> tuple[Path, dict[str, Any]]:
    """Where a day's replay is kept, and the digests a current copy must have been built from."""
    inputs = resolve_day(cfg, day)
    return cfg.paths.data / "daily_horizons" / f"{compact(day)}.parquet", {
        "code": code_digest("ingest", "replay"),
        "horizons": digest([[asdict(h) for h in HORIZONS], MEASURES, EVENING]),
        "offers": inputs.offers.sha256,
        "dispatch": inputs.dispatch.sha256,
        "dispatch_table": file_sha256(inputs.dispatch_table),
        "register": digest(load_registry(cfg, day).index.tolist()),
        "legacy_offers": file_sha256(inputs.legacy_offers) if inputs.legacy_offers else None,
    }


def replay_day(cfg: Config, day: str, *, force: bool = False) -> Path:
    """Replay one trading day into the cache, unless a current copy is there. Returns the table's path."""
    path, inputs = _cache(cfg, day)
    if force or cached_facts(path, inputs) is None:
        frame, facts = _replay(resolve_day(cfg, day), load_registry(cfg, day).index)
        store_table(path, frame, inputs, facts)
    return path


def run_days(job: Callable[[Config, str], Any], cfg: Config, days: Sequence[str], workers: int | None = None) -> None:
    """Call a module-level function once per day, in separate processes when there is enough to do."""
    workers = min(workers or cfg.workers, len(days))
    if workers < 2:
        for day in days:
            job(cfg, day)
        return
    with ProcessPoolExecutor(workers) as pool:
        for _ in pool.map(job, repeat(cfg), days):
            pass


def load_horizons(cfg: Config, days: Sequence[str], *, workers: int | None = None,
                  force: bool = False) -> tuple[pd.DataFrame, ReplayAudit]:
    """The replay of ``days`` in one table, computing any that are missing or out of date."""
    caches = {day: _cache(cfg, day) for day in days}
    facts = {day: None if force else cached_facts(*cache) for day, cache in caches.items()}
    stale = [day for day, known in facts.items() if known is None]
    run_days(partial(replay_day, force=force), cfg, stale, workers)
    facts |= {day: cached_facts(*caches[day]) for day in stale}
    if lost := [day for day, known in facts.items() if known is None]:
        raise IntegrityError(f"inputs changed while replaying {', '.join(lost)}")

    def largest(fact: str) -> float | None:
        return max((known[fact] for known in facts.values() if known[fact] is not None), default=None)

    audit = ReplayAudit(tuple(stale), largest("max_applied_diff_mw"), largest("max_t30_diff_mw"),
                        sum(known["availability_checked"] for known in facts.values()),
                        sum(known["availability_mismatches"] for known in facts.values()),
                        sum(known["availability_unresolved"] for known in facts.values()),
                        tuple(sorted({duid for known in facts.values() for duid in known["unregistered_units"]})))
    return pd.concat([pd.read_parquet(path) for path, _ in caches.values()], ignore_index=True), audit
