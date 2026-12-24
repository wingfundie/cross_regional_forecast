"""Regional add-backs: how much battery supply at or below A$300/MWh arrives after each lead time.

Measured batteries are summed directly. The rest of the fleet is added in three scenarios, with each battery
scaled from the measured curve of the group it is assumed to follow. This module never uses the network.

Tables called ``offers``, ``shares`` and ``total`` below have (horizon, measure) columns.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import TypeVar

import numpy as np
import pandas as pd

from .classify import classify_fleet, load_statistics
from .config import (COLUMNS, HORIZON_KEYS, HORIZONS, MEASURES, REGIMES, REGIONS, SCENARIOS, SCOPES, STRATEGIES, WINDOWS,
                     AnalysisBundle, Audit, Config, IntegrityError, MissingInputError, Window)
from .ingest import (atomic, available_days, file_sha256, load_prices, load_registry, parse_day, recorded_path,
                     registration_sources, resolve_day, shift, trading_days)
from .replay import PERIODS, VALUES, ReplayAudit, load_horizons

GATE, LATE, APPLIED = "D1_1230", "T30m", "app"  # wave 1 runs from GATE to LATE, wave 2 from LATE to APPLIED
PEAK = "peak_17_20"
CASES = ("low", "central", "high")
HIGH_PRICE = 300.0  # A$/MWh
MAX_REPLAY_GAP = 0.001  # MW allowed between this replay and the earlier study's
LEGACY_TABLES = ("registry", "opportunities", "statistics", "warmup")

Totals = Mapping[tuple[str, str], pd.DataFrame]  # (scenario, scope) -> fleet MW by (day, period)
_Table = TypeVar("_Table", pd.DataFrame, pd.Series)


def build_bundle(cfg: Config, *, as_of: str | None = None, workers: int | None = None,
                 force_replay: bool = False) -> AnalysisBundle:
    """Every table for the window ending on ``as_of``, by default the newest prepared day.

    Reads prepared days only, so run ``ingest`` first to add new ones. Replays are cached between calls.
    """
    window = _window(cfg, as_of)
    prices = load_prices(cfg, window.days)
    horizons, replay = load_horizons(cfg, window.days, workers=workers, force=force_replay)
    horizons = horizons.astype(dict.fromkeys(VALUES, float))
    stats = load_statistics(cfg, window.as_of, workers=workers)
    units = classify_fleet(cfg, window, stats, horizons, load_registry(cfg, window.as_of))

    offers = _measured_offers(window, units, horizons)
    masked = stats[stats.day >= window.label_from].groupby("day").masked.all()
    audit = _audit(cfg, window, replay, units, offers, horizons, masked, stats)
    shares = _group_shares(units, offers)
    totals = _scenario_totals(window, units, offers, shares)
    curves = _unit_curves(cfg, units, offers, shares, horizons)
    return AnalysisBundle(
        config=cfg, window=window, audit=audit,
        fleet=_fleet(units),
        lookup=_lookup(units, totals, prices),
        half_hours=_half_hours(totals),
        archetypes=_archetypes(units, shares),
        regional_strategy=_regional_strategy(units, offers),
        washouts=_washouts(prices),
        units=_with_additions(units, offers, curves),
        unit_curves=curves,
        sources=_sources(cfg, sorted({*window.days, *stats.loc[~stats.masked, "day"].unique()})),
    )


def _window(cfg: Config, as_of: str | None) -> Window:
    held = available_days(cfg)
    if not held:
        raise MissingInputError("no trading day is prepared; run ingest")
    last = parse_day(as_of) if as_of else held[-1]
    warmup_days = 0 if (cfg.paths.legacy / "warmup.parquet").is_file() else cfg.rules.screen_warmup_days
    needed = trading_days(shift(last, 1 - max(cfg.label_days + warmup_days, cfg.horizon_days)), last)
    if missing := sorted(set(needed) - set(held)):
        more = f" and {len(missing) - 5} more" if len(missing) > 5 else ""
        raise MissingInputError(f"the window to {last} lacks {', '.join(missing[:5])}{more}; run ingest")
    return Window(tuple(needed[-cfg.horizon_days:]), shift(last, 1 - cfg.label_days), last)


def _audit(cfg: Config, window: Window, replay: ReplayAudit, units: pd.DataFrame, offers: pd.DataFrame,
           horizons: pd.DataFrame, masked: pd.Series, stats: pd.DataFrame) -> Audit:
    """Collect the checks, stopping if the replay or its coverage cannot be trusted."""
    for gap in (replay.max_applied_diff_mw, replay.max_t30_diff_mw):
        if gap is not None and gap > MAX_REPLAY_GAP:
            raise IntegrityError(f"the replay differs from the earlier study by up to {gap:.3f} MW")
    gaps = offers.isna().any(axis=1).groupby(level="duid").sum()
    unresolved = int(gaps.sum())
    if offers.empty or unresolved > cfg.rules.max_unresolved_share * len(offers):
        worst = ", ".join(f"{duid} {count:,}" for duid, count in gaps.nlargest(3).items() if count)
        raise IntegrityError(f"{unresolved:,} of {len(offers):,} measured battery intervals lack a resolved offer ({worst})")
    commissioning = set(units.duid[units.status == "commissioning"])
    return Audit(
        measured_unit_intervals=len(offers),
        max_applied_diff_mw=replay.max_applied_diff_mw,
        max_t30_diff_mw=replay.max_t30_diff_mw,
        availability_mismatches=replay.availability_mismatches,
        missing_at_gate=int(offers[GATE, "cap"].isna().sum()),
        carried_intervals=int(horizons.carry[horizons.duid.isin(units.duid[units.status == "measured"])].sum()),
        unresolved_intervals=unresolved,
        masked_label_days=int(masked.sum()),
        unmasked_label_days=int((~masked).sum()),
        label_reference=_label_reference(cfg, window, units),
        # A battery registered from midnight shows up in dispatch before the next trading day's register has it.
        unregistered_units=tuple(sorted(set(replay.unregistered_units) - set(units.duid))),
        default_assumptions=tuple(units.duid[units.is_default]),
        unused_assumptions=tuple(duid for duid in cfg.assumptions if duid not in commissioning),
        availability_checked=replay.availability_checked,
        availability_unresolved=replay.availability_unresolved,
        statistics_first=str(stats.day.min()) if not stats.empty else "",
        warmup_first=str(stats.attrs.get("warmup_first", "")),
    )


def _label_reference(cfg: Config, window: Window, units: pd.DataFrame) -> str | None:
    """Agreement with the labels the earlier study published, when they are for the same day."""
    if not cfg.paths.labels.is_file():
        return None
    published = pd.read_csv(cfg.paths.labels, encoding="utf-8-sig", usecols=["duid", "strategy", "as_at"])
    if set(published.as_at) != {window.as_of}:
        return None
    ours = units.set_index("duid").label.reindex(published.duid).to_numpy()
    return f"{int((ours == published.strategy.to_numpy()).sum())}/{len(published)}"


# --- offers by battery, group and scenario ------------------------------------------------------------------

def _in_window(period: pd.Index | pd.Series, name: str) -> np.ndarray:
    first, last = WINDOWS[name]
    return np.asarray((period >= first) & (period <= last))


def _peak(table: _Table) -> _Table:
    return table[_in_window(table.index.get_level_values("period"), PEAK)]


def _measured_offers(window: Window, units: pd.DataFrame, horizons: pd.DataFrame) -> pd.DataFrame:
    """MW on offer from every measured battery, by (duid, day, period, region, archetype).

    Every battery has a row for every evening interval, so one missing from the replay counts as unresolved.
    """
    measured = units[units.status == "measured"].set_index("duid")
    every = pd.MultiIndex.from_product([measured.index, window.days, PERIODS], names=["duid", "day", "period"])
    offers = horizons.set_index(every.names)[VALUES].reindex(every)
    offers.columns = pd.MultiIndex.from_product([HORIZON_KEYS, MEASURES], names=["horizon", "measure"])
    duid = every.get_level_values("duid")
    return offers.set_index([duid.map(measured[c]).rename(c) for c in ("region", "archetype")], append=True)


def _group_shares(units: pd.DataFrame, offers: pd.DataFrame) -> pd.DataFrame:
    """MW on offer per MW of resolved export rating for each measured group, by (archetype, day, period)."""
    unit_mw = units[units.status == "measured"].set_index("duid").mw
    present_mw = offers.notna().mul(offers.index.get_level_values("duid").map(unit_mw), axis=0)
    denom = present_mw.groupby(level=["archetype", "day", "period"]).sum(min_count=1)
    total = offers.groupby(level=["archetype", "day", "period"]).sum(min_count=1)
    return total.div(denom.where(denom > 0))


def _scenario_totals(window: Window, units: pd.DataFrame, offers: pd.DataFrame, shares: pd.DataFrame) -> Totals:
    """The measured fleet's offers by region, then the same with every other battery scaled from its group."""
    others = units[units.status != "measured"]
    assumed = {group for case in CASES for group in others[f"assumed_{case}"]}
    if absent := sorted(assumed - set(shares.index.unique("archetype"))):
        raise IntegrityError(f"no measured battery in {', '.join(absent)} to scale other batteries from")
    every = pd.MultiIndex.from_product([window.days, PERIODS], names=["day", "period"])
    measured = {region: pd.DataFrame(0.0, every, offers.columns) for region in REGIONS}  # stays if none is measured
    complete = offers.notna().groupby(level=["region", "day", "period"]).all()
    regional = offers.groupby(level=["region", "day", "period"]).sum(min_count=1).where(complete)
    measured.update({region: regional.loc[region] for region in regional.index.unique("region")})
    totals = {}
    for scenario in SCENARIOS:
        for region in REGIONS:
            total = measured[region]
            if scenario != "measured":
                added = others[others.region == region].groupby(f"assumed_{scenario}").mw.sum()
                total = sum((mw * shares.loc[group] for group, mw in added.items()), total)
            totals[scenario, region] = total
        totals[scenario, "NEM"] = sum(totals[scenario, region] for region in REGIONS)
    return totals


# --- regional tables ----------------------------------------------------------------------------------------

def _in_scope(units: pd.DataFrame, scope: str) -> pd.DataFrame:
    return units if scope == "NEM" else units[units.region == scope]


def _fleet(units: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for scope in SCOPES:
        chosen = _in_scope(units, scope)
        measured = chosen.status == "measured"
        rows.append((scope, *(f(part.mw) for part in (chosen[measured], chosen[~measured], chosen) for f in (len, sum))))
    return pd.DataFrame(rows, columns=COLUMNS["fleet"])


def _to_come(offered: pd.DataFrame) -> pd.DataFrame:
    """Dispatch minus each lead time, by interval."""
    return offered.rsub(offered[APPLIED], axis=0)


def _forward_curve(total: pd.DataFrame) -> pd.DataFrame:
    """For each lead time, the mean MW already on offer and the MW still to come before dispatch."""
    cap, tot, q100, q300, q1000 = (total.xs(measure, axis=1, level="measure") for measure in MEASURES)
    add, cheap = _to_come(q300), _to_come(q100)
    early = q300.rsub(q300[LATE], axis=0)
    early[list(HORIZON_KEYS[HORIZON_KEYS.index(LATE):])] = 0.0  # wave 1 is over by then
    spread = add.quantile([0.10, 0.25, 0.50, 0.75, 0.90])
    return pd.DataFrame({
        "cap_mean_mw": cap.mean(), "q100_mean_mw": q100.mean(), "q300_mean_mw": q300.mean(), "q1000_mean_mw": q1000.mean(),
        "above300_mean_mw": (tot - q300).mean(), "add_mean_mw": add.mean(),
        **{f"add_p{100 * level:.0f}_mw": spread.loc[level] for level in spread.index},
        "rem_wave1_mean_mw": early.mean(), "rem_wave2_mean_mw": (add - early).mean(),
        "rem_q100_mean_mw": cheap.mean(), "rem_100_300_mean_mw": (add - cheap).mean()})


def _subsets(market: pd.DataFrame) -> Iterator[tuple[str, str, np.ndarray]]:
    """Every window and price regime that occurs, as (window, regime, mask over the evening intervals).

    Regimes go by the D-1 13:30 forecast, then by how a high forecast turned out. The NEM as a whole has no
    price, so it has a single regime.
    """
    everything = pd.Series(True, market.index)
    if market.pd_rrp.isna().all():
        regimes = {"all": everything}
    else:
        high, spike = market.pd_rrp > HIGH_PRICE, market.rrp > HIGH_PRICE
        regimes = dict(zip(REGIMES, (everything, ~high, high & ~spike, high & spike), strict=True))
    for window in WINDOWS:
        inside = _in_window(market.index.get_level_values("period"), window)
        for regime, mask in regimes.items():
            chosen = inside & mask.to_numpy()
            if chosen.any():
                yield window, regime, chosen


def _lookup(units: pd.DataFrame, totals: Totals, prices: pd.DataFrame) -> pd.DataFrame:
    """Forward curves for every scenario, scope, window and price regime."""
    labels = {horizon.key: horizon.label for horizon in HORIZONS}
    by_region = prices.set_index(["region", "day", "period"])[["pd_rrp", "rrp"]]
    tables = []
    for scenario in SCENARIOS:
        counted = units[units.status == "measured"] if scenario == "measured" else units
        for scope in SCOPES:
            total = totals[scenario, scope]
            market = by_region.loc[scope] if scope != "NEM" else pd.DataFrame(index=total.index, columns=by_region.columns)
            market = market.reindex(total.index).astype(float)
            for window, regime, chosen in _subsets(market):
                selected = total[chosen]
                curve = _forward_curve(selected)
                eligible = _to_come(selected.xs("q300", axis=1, level="measure")).notna().sum().astype("int64")
                tables.append(curve.assign(
                    scenario=scenario, region=scope, window=window, regime=regime, horizon=curve.index,
                    horizon_label=curve.index.map(labels), rated_mw=_in_scope(counted, scope).mw.sum(),
                    days=selected.index.get_level_values("day").nunique(), slots=eligible.reindex(curve.index),
                    median_pd_rrp=market.pd_rrp[chosen].median(), median_actual_rrp=market.rrp[chosen].median()))
    return pd.concat(tables, ignore_index=True)[list(COLUMNS["lookup"])]


def _half_hours(totals: Totals) -> pd.DataFrame:
    """Supply at or below A$300 through the evening, by half hour."""
    tables = []
    for scenario in ("measured", "central"):
        for scope in SCOPES:
            q300 = totals[scenario, scope].xs("q300", axis=1, level="measure")
            half_hour = (q300.index.get_level_values("period") - 1) // 6  # from 04:00
            offered, add = q300.groupby(half_hour).mean(), _to_come(q300).groupby(half_hour)
            mean, spread = add.mean(), add[GATE].quantile([0.1, 0.5, 0.9]).unstack()
            tables.append(pd.DataFrame({
                "scenario": scenario, "region": scope,
                "half_hour_start": [f"{4 + n // 2:02d}:{30 * (n % 2):02d}" for n in offered.index],
                "d1_1230_mw": offered[GATE], "t12h_mw": offered.T12h, "t6h_mw": offered.T6h, "t30m_mw": offered[LATE],
                "applied_mw": offered[APPLIED], "add_from_d1_mean": mean[GATE], "add_from_d1_p10": spread[0.1],
                "add_from_d1_p50": spread[0.5], "add_from_d1_p90": spread[0.9], "add_from_t12h_mean": mean.T12h,
                "add_from_t6h_mean": mean.T6h, "add_from_t30m_mean": mean[LATE],
                "wave1_mean": mean[GATE] - mean[LATE], "wave2_mean": mean[LATE]}))
    return pd.concat(tables, ignore_index=True)[list(COLUMNS["half_hours"])]


def _washouts(prices: pd.DataFrame) -> pd.DataFrame:
    """Peak intervals forecast above A$300/MWh, split by whether the price cleared at or below it."""
    rows = []
    for region in REGIONS:
        high = prices[(prices.region == region) & _in_window(prices.period, PEAK) & (prices.pd_rrp > HIGH_PRICE)]
        washed, held = high[high.rrp <= HIGH_PRICE], high[high.rrp > HIGH_PRICE]
        counts = [n for part in (high, washed, held) for n in (len(part), part.day.nunique())]
        rows.append((region, *counts, len(set(washed.day) - set(held.day))))
    return pd.DataFrame(rows, columns=COLUMNS["washouts"])


# --- group and battery tables -------------------------------------------------------------------------------

def _archetypes(units: pd.DataFrame, shares: pd.DataFrame) -> pd.DataFrame:
    """Mean peak offer of each measured group at every lead time, as a percentage of its export rating."""
    percent = 100 * _peak(shares).groupby(level="archetype").mean().reindex(STRATEGIES)
    rated = units[units.status == "measured"].groupby("archetype").mw
    q300 = percent.xs("q300", axis=1, level="measure")
    percent.columns = [f"{horizon}_{measure}_pct" for horizon, measure in percent.columns]
    return percent.assign(
        strategy=STRATEGIES, units=rated.size().reindex(STRATEGIES, fill_value=0),
        rated_mw=rated.sum().reindex(STRATEGIES, fill_value=0.0), w1_pct=q300[LATE] - q300[GATE],
        w2_pct=q300[APPLIED] - q300[LATE], total_add_pct=q300[APPLIED] - q300[GATE],
    ).reset_index(drop=True)[list(COLUMNS["archetypes"])]


def _regional_strategy(units: pd.DataFrame, offers: pd.DataFrame) -> pd.DataFrame:
    """Mean peak supply at or below A$300 from the measured batteries, by region and group."""
    q300 = _peak(offers).xs("q300", axis=1, level="measure")
    complete = q300.notna().groupby(level=["region", "archetype", "day", "period"]).all()
    total = q300.groupby(level=["region", "archetype", "day", "period"]).sum(min_count=1).where(complete)
    table = total.groupby(level=["region", "archetype"]).mean().add_suffix("_q300")
    table["rated_mw"] = units[units.status == "measured"].groupby(["region", "archetype"]).mw.sum()
    scopes = {"NEM": table.groupby(level="archetype").sum(min_count=1),
              **{region: table.loc[region] for region in REGIONS if region in table.index.unique("region")}}
    table = pd.concat(scopes, names=["region", "strategy"]).reset_index()
    gate, late, applied = (table[f"{horizon}_q300"] for horizon in (GATE, LATE, APPLIED))
    return table.assign(wave1=late - gate, wave2=applied - late, total_add=applied - gate)[
        list(COLUMNS["regional_strategy"])]


def _unit_curves(cfg: Config, units: pd.DataFrame, offers: pd.DataFrame, shares: pd.DataFrame,
                 horizons: pd.DataFrame) -> pd.DataFrame:
    """Mean peak offer of each battery at every lead time, in MW.

    A measured battery has its own curve. Any other has one for each scenario, scaled from its assumed group, and
    an observed one over the intervals it was open, if there are enough of them.
    """
    own = _peak(offers).groupby(level="duid").mean()
    share = _peak(shares).groupby(level="archetype").mean()
    is_open = _in_window(horizons.period, PEAK) & (horizons.app_cap > 0)
    observed = horizons[is_open].groupby("duid")[VALUES].mean().set_axis(own.columns, axis=1)
    curves = {}
    for unit in units.itertuples():
        if unit.status == "measured":
            curves[unit.duid, "measured"] = own.loc[unit.duid]
            continue
        for case in CASES:
            curves[unit.duid, case] = unit.mw * share.loc[getattr(unit, f"assumed_{case}")]
        if unit.open_slots >= cfg.rules.min_observed_slots:
            curves[unit.duid, "observed"] = observed.loc[unit.duid]
    table = pd.DataFrame(curves).T.rename_axis(["duid", "basis"]).stack("horizon", future_stack=True)
    return table.reset_index().rename_axis(columns=None)[list(COLUMNS["unit_curves"])]


def _with_additions(units: pd.DataFrame, offers: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    """Add each battery's waves from the D-1 12:30 bid gate (D1_1230): own curve if measured, else Central/Low/High."""
    q300 = curves.pivot(index=["duid", "basis"], columns="horizon", values="q300")

    def change(basis: Sequence[str], start: str, end: str) -> np.ndarray:
        rows = q300.reindex(pd.MultiIndex.from_arrays([units.duid, basis]))
        return (rows[end] - rows[start]).to_numpy()

    basis = np.where(units.status == "measured", "measured", "central")
    low, high = (np.full(len(units), case) for case in ("low", "high"))
    peak = _peak(offers)
    spread = (peak[APPLIED, "q300"] - peak[GATE, "q300"]).groupby(level="duid").quantile([0.1, 0.5, 0.9])
    spread = spread.unstack().reindex(units.duid)
    return units.assign(
        wave1_mw=change(basis, GATE, LATE), wave2_mw=change(basis, LATE, APPLIED), add_mw=change(basis, GATE, APPLIED),
        add_p10_mw=spread[0.1].to_numpy(), add_p50_mw=spread[0.5].to_numpy(), add_p90_mw=spread[0.9].to_numpy(),
        add_low_mw=change(low, GATE, APPLIED), add_high_mw=change(high, GATE, APPLIED))[list(COLUMNS["units"])]


def _sources(cfg: Config, days: Sequence[str]) -> pd.DataFrame:
    """One row per input file: the public archives behind ``days``, then the earlier study's tables."""
    files = {source.path: source for day in days
             for source in (*resolve_day(cfg, day).sources, *registration_sources(cfg, day))}
    rows = [(s.key, s.kind, s.day, s.url, recorded_path(cfg, s.path), s.bytes, s.sha256, s.origin)
            for s in sorted(files.values(), key=lambda s: (s.kind, s.day, s.key))]
    for name in LEGACY_TABLES:
        path = cfg.paths.legacy / f"{name}.parquet"
        if path.is_file():
            rows.append((name, "table", "", "", recorded_path(cfg, path), path.stat().st_size, file_sha256(path), "legacy"))
    return pd.DataFrame(rows, columns=COLUMNS["sources"])


# --- evidence files -----------------------------------------------------------------------------------------

_RATIOS = ("open_share", "peak_cheap", "t30_cheap", "t30_release", "fcas_intensity", "margin", "persistence")


def write_evidence(bundle: AnalysisBundle, out_dir: Path) -> dict[str, Path]:
    """Write the ten evidence files and return their paths, keyed by file name without the suffix.

    Values are rounded in the files only: regional MW and prices to 1 decimal, single batteries and percentages
    to 2, ratios to 4.
    """
    out_dir = Path(out_dir).resolve()
    replace(bundle.config.paths, report=out_dir)  # raises if this would write into the earlier study
    q300 = bundle.unit_curves.pivot(index=["duid", "basis"], columns="horizon", values="q300")
    q300 = q300[list(HORIZON_KEYS)].add_suffix("_q300_mw")
    basis = np.where(bundle.units.status == "measured", "measured", "central")
    register = bundle.units.join(q300.reindex(pd.MultiIndex.from_arrays([bundle.units.duid, basis])).reset_index(drop=True))
    assumptions = bundle.units[bundle.units.status != "measured"][[
        "duid", "name", "participant", "region", "mw", "mwh", "hours", "status", "label", "label_basis", "reason",
        "first_valid_day", "open_share", "open_slots", "assumed_low", "assumed_central", "assumed_high", "tier",
        "owner_note", "basis", "is_default", "wave1_mw", "wave2_mw", "add_low_mw", "add_mw", "add_high_mw"]]
    tables = {
        "forward_pd_addbacks": (bundle.lookup, 1),
        "battery_horizon_register": (register, 2),
        "battery_unit_curves": (bundle.unit_curves, 2),
        "commissioning_s0_assumptions": (assumptions, 2),
        "regional_half_hour_addbacks": (bundle.half_hours, 1),
        "regional_strategy_horizons": (bundle.regional_strategy, 1),
        "archetype_horizon_curves": (bundle.archetypes, 2),
        "regional_washouts": (bundle.washouts, 0),
        "fleet_summary": (bundle.fleet, 1),
        "input_sources": (bundle.sources, 0),
    }
    written = {}
    for name, (table, decimals) in tables.items():
        numbers = table.select_dtypes("floating")
        rounded = numbers.round({c: 4 if c in _RATIOS else decimals for c in numbers}) + 0.0  # no negative zeros
        written[name] = out_dir / f"{name}.csv"
        with atomic(written[name]) as temporary:
            table.assign(**rounded).to_csv(temporary, index=False, encoding="utf-8", lineterminator="\n")
    return written
