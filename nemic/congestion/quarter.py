"""Conditional quarterly gross SRA distributions from shared five-minute market analogues."""
from __future__ import annotations

import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
from scipy.optimize import linprog, minimize
from scipy.special import logsumexp

from nemic.valuation.loop import net_trade
from nemic.valuation.market import PAIR_OF
from nemic.congestion.common import IDS, LINKS, grid


ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path("reports/congestion_drivers/evidence")
CACHE = Path("data/forecast_experiments/congestion_drivers")
VALUATION = Path("data/valuation_v2")
PRIOR = Path("reports/interregional_valuation_research_v3/evidence")
REGIMES = Path("data/forecast_experiments/conditional_regimes_v1/panel.parquet")
REGIONAL = Path("data/processed/regional_30min.parquet")
SOUTH = ("VICNSW", "NSWVIC", "VICSA", "SAVIC", "NSWSA", "SANSW")
PEC = ("NSWSA", "SANSW")
BASS = ("VICTAS", "TASVIC")
PAIRS = {**PAIR_OF, "NSWSA": ("NSW1", "SA1"), "SANSW": ("SA1", "NSW1")}
MAIN_CODES = ("NSWQLD", "QLDNSW", "VICNSW", "NSWVIC", "VICSA", "SAVIC")
REGIONS = ("NSW1", "QLD1", "VIC1", "SA1", "TAS1")
CONNECTORS = ("QNI", "Directlink", "VNI", "Heywood", "Murraylink", "Basslink")
FUNDAMENTALS = ("residual_demand", "available_generation", "demand", "wind", "solar")
DRIVERS = {f"{region}__{key}": f"{region} mean {key.replace('_', ' ')} (MW)" for region in REGIONS for key in FUNDAMENTALS}
for _connector in CONNECTORS:
    DRIVERS[f"{_connector}__temperature"] = f"{_connector} corridor temperature (°C)"
    DRIVERS[f"{_connector}__outage"] = f"{_connector} share of half-hours with a fully invoked outage set"
    DRIVERS[f"{_connector}__outage_sets"] = f"{_connector} average number of fully invoked outage sets per half-hour"
EXAMPLES = {
    "Seasonal history": {},
    "High NSW residual demand": {"NSW1__residual_demand": 0.8},
    "Low QLD availability": {"QLD1__available_generation": -0.8},
    "Hot VNI corridor": {"VNI__temperature": 0.8},
    "More concurrent VNI outage sets": {"VNI__outage_sets": 0.8},
}
UNITS_URL = "https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/number-of-units-and-proportions/number-of-units-and-proportions-1-may-2026.pdf"
OLD_UNITS_URL = "https://www.aemo.com.au/-/media/files/electricity/nem/settlements_and_payments/settlements/number_of_units_and_proportions-09112014.pdf"
BLOCK = 7
BASS_START = pd.Timestamp("2026-07-01")
PEC_DISPATCH = pd.Timestamp("2026-10-01")
LOOP_SETTLE = pd.Timestamp("2026-11-01")
ADJUSTMENT_NOTICE = pd.Timestamp("2024-05-03")
NEW_CATEGORIES_NOTICE = pd.Timestamp("2026-05-01")
REPLAY = ("Latest published revisions of historical labels. Complete source quarters must end at least "
          "28 days before the issue date. Measured historical publication/receipt times are unavailable. "
          "This retrospective test does not establish auction-time forecast performance.")
COLUMNS = {"ledger": VALUATION / "settlement/directional_5min.parquet",
           "arms": VALUATION / "settlement/settled_arms_5min.parquet",
           "settled": VALUATION / "settlement/settled_compact.parquet",
           "prices": VALUATION / "panel/prices.parquet", "regions": REGIONAL, "regimes": REGIMES}


def quarter_catalog():
    return {"directions": list(PAIRS), "drivers": dict(DRIVERS), "example_views": EXAMPLES, "block_days": BLOCK,
            "tilt_range": [-2, 2], "currency": "AUD per unit, before fees and carry",
            "period_weights_format": [{"start": "2024-12-01", "end": "2025-02-28", "multiplier": 2}],
            "day_groups_format": [{"name": "Selected day shape", "member_dates": ["2024-01-15"], "target_frequency": 0.02}],
            "commissioning_view": {"commissioning": {"start": "2026-11-05", "end": "2026-11-22"}},
            "description": "Tilt historical block frequency per standard deviation. All regions and directions share each draw.",
            "availability": REPLAY}


def _timestamp(value):
    dt = pd.Timestamp(value)
    if pd.isna(dt):
        raise ValueError("Supply a valid issue or delivery date.")
    return dt.tz_convert("Australia/Brisbane").tz_localize(None) if dt.tzinfo else dt


def _quarter(value):
    if not re.fullmatch(r"\d{4}Q[1-4]", str(value)):
        raise ValueError("Delivery quarter must use YYYYQ1 through YYYYQ4.")
    return pd.Period(str(value), freq="Q")


def _view(view):
    if view is None:
        view = {}
    if not isinstance(view, dict):
        raise ValueError("View must be a mapping of drivers or a tilts/period_weights object.")
    if set(view) & {"tilts", "period_weights", "day_groups"}:
        if set(view) - {"tilts", "period_weights", "day_groups"}:
            raise ValueError("Unexpected scenario view fields.")
        tilts, periods = view.get("tilts", {}), view.get("period_weights", [])
    else:
        tilts, periods = view, []
    if not isinstance(tilts, dict) or not isinstance(periods, list):
        raise ValueError("tilts must be a mapping and period_weights a list.")
    parsed = {}
    for key, value in tilts.items():
        if key not in DRIVERS or isinstance(value, bool) or not isinstance(value, (float, int)) or not -2 <= value <= 2:
            raise ValueError(f"Unknown driver or tilt outside [-2,2]: {key}.")
        if value:
            parsed[key] = float(value)
    dated = []
    for row in periods:
        if not isinstance(row, dict) or set(row) != {"start", "end", "multiplier"}:
            raise ValueError("Each period weight needs start, end and multiplier.")
        start, end = _timestamp(row["start"]).normalize(), _timestamp(row["end"]).normalize()
        mult = row["multiplier"]
        if isinstance(mult, bool) or not isinstance(mult, (float, int)) or not np.isfinite(mult) or mult < 0 or end < start:
            raise ValueError("Period dates must be ordered and multipliers finite and nonnegative.")
        dated.append({"start": str(start.date()), "end": str(end.date()), "multiplier": float(mult)})
    groups, names, used = [], set(), set()
    raw_groups = view.get("day_groups", [])
    if not isinstance(raw_groups, list):
        raise ValueError("day_groups must be a list of dated analogue groups.")
    for row in raw_groups:
        if not isinstance(row, dict) or set(row) != {"name", "member_dates", "target_frequency"}:
            raise ValueError("Each day group needs a name, member_dates and target_frequency.")
        name, members, freq = row["name"], row["member_dates"], row["target_frequency"]
        if not isinstance(name, str) or not name.strip() or name in names or not isinstance(members, list) or not members:
            raise ValueError("Each day group requires a distinct name and a nonempty list of analogue dates.")
        if isinstance(freq, bool) or not isinstance(freq, (int, float)) or not 0 <= freq <= 1:
            raise ValueError("Day-group target_frequency must lie between 0 and 1.")
        dates = set()
        for day in members:
            if not isinstance(day, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                raise ValueError("Use YYYY-MM-DD for day-shape members.")
            dates.add(str(_timestamp(day).date()))
        if dates & used:
            raise ValueError("Supply disjoint day groups to distinguish their requested frequencies.")
        used.update(dates)
        names.add(name)
        groups.append({"name": name, "member_dates": sorted(dates), "target_frequency": float(freq)})
    if sum(g["target_frequency"] for g in groups) > 1 + 1e-10:
        raise ValueError("Requested frequencies of disjoint groups sum to more than one.")
    return {"tilts": parsed, "period_weights": dated, "day_groups": groups}


def _days(index):
    return (pd.DatetimeIndex(index) - pd.Timedelta(nanoseconds=1)).normalize()


def _add_drivers(root, daily):
    reg = pd.read_parquet(root / REGIONAL, columns=list(FUNDAMENTALS)).reset_index()
    reg["day"] = _days(reg.time)
    g = reg.groupby(["day", "region"])[list(FUNDAMENTALS)]
    features = g.mean().where(g.count().eq(48)).unstack("region")
    features.columns = [f"{region}__{key}" for key, region in features.columns]
    states = pd.read_parquet(root / REGIMES, columns=["time", "connector", "direction", "outage_state", "active_sets", "temperature_max"])
    states = states[states.direction.eq("forward")].copy()
    states["day"] = _days(states.time)
    states["outage"] = states.outage_state.map({"invoked": 1., "clear": 0., "partial": 0.})
    names = states.active_sets.fillna("")
    states["outage_sets"] = (names.str.count(r"\|") + names.ne("").astype(int)).where(states.outage.notna())
    states = states.rename(columns={"temperature_max": "temperature"})
    g = states.groupby(["day", "connector"])[["temperature", "outage", "outage_sets"]]
    other = g.mean().where(g.count().eq(48)).unstack("connector")
    other.columns = [f"{connector}__{key}" for key, connector in other.columns]
    return daily.join(features).join(other)


def _build_days(root):
    prices = pd.read_parquet(root / COLUMNS["prices"], columns=["time", "REGIONID", "RRP", "PRICE_STATUS"])
    prices.loc[prices.PRICE_STATUS.ne("FIRM"), "RRP"] = np.nan
    p = prices.pivot(index="time", columns="REGIONID", values="RRP").sort_index()
    settled = pd.read_parquet(root / COLUMNS["ledger"]).reindex(p.index)
    arms = pd.read_parquet(root / COLUMNS["arms"]).reindex(p.index)
    compact = pd.read_parquet(root / COLUMNS["settled"], columns=["time", "INTERCONNECTORID", "REGIONID", "SURPLUSVALUE"])
    complete = compact.dropna(subset=["SURPLUSVALUE"]).drop_duplicates(["time", "INTERCONNECTORID", "REGIONID"])
    good = complete.groupby("time").size().reindex(p.index).eq(12) & p[list(REGIONS)].notna().all(axis=1)
    f = arms[["VIC-NSW_flow", "VIC-SA_flow"]].set_axis(["VN", "VS"], axis=1).assign(NS=0.)
    a = arms[["VIC-NSW_alloc", "VIC-SA_alloc"]].set_axis(["VN", "VS"], axis=1).assign(NS=0.)
    legacy_loop = net_trade(p, f, a)
    hours = (p.index - pd.Timedelta(nanoseconds=1)).hour
    values = {}
    for d, (source, sink) in PAIRS.items():
        values[f"{d}_spread"] = (p[sink] - p[source]) / 288.
        if d not in PEC:
            arm, sign = {
                "VICNSW": ("VIC-NSW", 1), "NSWVIC": ("VIC-NSW", -1),
                "VICSA": ("VIC-SA", 1), "SAVIC": ("VIC-SA", -1),
                "NSWQLD": ("NSW-QLD", 1), "QLDNSW": ("NSW-QLD", -1),
                "TASVIC": ("TAS-VIC", 1), "VICTAS": ("TAS-VIC", -1),
            }[d]
            values[f"{d}_flow"] = settled[f"{arm}_netflow"] * sign / 288.
            cash = settled[f"{d}_pos"]
            if d in BASS:
                cash = cash.where(_days(p.index) >= BASS_START)
            values[d] = cash
            values[f"{d}_spike"] = cash.where((p[source] > 300) | (p[sink] > 300), 0.)
            values[f"{d}_midday"] = cash.where((hours >= 9) & (hours < 16), 0.)
            values[f"{d}_evening"] = cash.where((hours >= 16) & (hours < 22), 0.)
        if d in SOUTH:
            values[f"{d}_loop_cf"] = legacy_loop[f"loop_{d}"]
    day = _days(p.index)
    daily = pd.DataFrame(values, index=p.index).where(good, axis=0).groupby(day).sum(min_count=288)
    good_days = good.groupby(day).sum().eq(288)
    daily = daily.loc[good_days[good_days].index]
    return _add_drivers(root, daily).rename_axis("day")


def _input_key(root):
    sources = [Path(__file__), root / "nemic/valuation/loop.py", *(root / path for path in COLUMNS.values())]
    return tuple((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in sources)


@lru_cache(maxsize=2)
def _load_days(root, key):
    location = root / CACHE / "quarter_days.parquet"
    if location.exists():
        read = pd.read_parquet(location)
        if read.attrs.get("input_stat_signature") == [list(t) for t in key]:
            return read
    return _build_days(root)


def unit_terms(quarter, issue, code):
    """Published directional proportions, expressed as a fraction of the eligible pool."""
    if quarter < pd.Period("2017Q4") or issue < pd.Timestamp("2017-10-01"):
        return None
    counts = {"VICNSW": 1500, "NSWVIC": 1300, "VICSA": 880, "SAVIC": 770, "NSWQLD": 550, "QLDNSW": 1200}
    if code in BASS:
        if quarter < pd.Period("2026Q3") or issue < NEW_CATEGORIES_NOTICE:
            return None
        counts[code] = 500
    if code in PEC:
        if quarter < pd.Period("2026Q4") or issue < NEW_CATEGORIES_NOTICE:
            return None
        counts[code] = 800
    if quarter >= pd.Period("2027Q2") and issue >= ADJUSTMENT_NOTICE:
        counts.update(NSWQLD=750, QLDNSW=1300)
    count = counts[code]
    return count, (10_000_000 // count) / 10_000_000


def _support(days, target, issue, view):
    # Each observation is one full historical NEM day. Eligibility is frozen before block selection.
    day_quarters = days.index.to_period("Q")
    lagged = (day_quarters + 1).start_time + pd.Timedelta(days=28)
    support = days[(day_quarters.quarter == target.quarter) & (lagged <= issue)]
    if view["tilts"]:
        support = support.dropna(subset=list(view["tilts"]))
    # No crossing a hole or a quarter boundary, including the final short block.
    indices = np.arange(len(support))
    starts = indices[:max(0, len(support) - BLOCK + 1)]
    contiguous = ((support.index[starts + BLOCK - 1] - support.index[starts]).days == BLOCK - 1)
    starts = starts[contiguous]
    return support, starts


def _weights(support, starts, view):
    logw = np.zeros(len(starts))
    for key, tilt in view["tilts"].items():
        values = support[key].to_numpy()[starts[:, None] + np.arange(BLOCK)].mean(axis=1)
        std = values.std()
        if std <= 1e-12:
            raise ValueError(f"{key} has no variation in the eligible historical blocks.")
        logw += tilt * (values - values.mean()) / std
    first = support.index[starts]
    for period in view["period_weights"]:
        lo, hi = pd.Timestamp(period["start"]), pd.Timestamp(period["end"])
        # A partial overlap shifts weight in proportion to days of the source block in the specified period.
        share = sum(((first + pd.Timedelta(days=k) >= lo) & (first + pd.Timedelta(days=k) <= hi)).astype(float) for k in range(BLOCK)) / BLOCK
        multiplier = period["multiplier"]
        if multiplier == 0:
            logw[share > 0] = -np.inf
        else:
            logw += share * np.log(multiplier)
    if not np.isfinite(logw).any():
        raise ValueError("View removes every eligible source block.")
    w = np.exp(logw - np.max(logw))
    return w / w.sum()


def _draw(support, starts, weights, target, paths, seed):
    rng = np.random.default_rng(seed)
    n = ((target + 1).start_time - target.start_time).days
    # One shared uniform draw per block and path for the entire national market.
    uniforms = rng.random((paths, (n + BLOCK - 1) // BLOCK))
    selected = starts[np.minimum(np.searchsorted(weights.cumsum(), uniforms), len(starts) - 1)]
    return (selected[:, :, None] + np.arange(BLOCK)).reshape(paths, -1)[:, :n]


def _match_groups(support, starts, base, groups, delivery_days):
    """Minimise relative entropy subject to requested shares of sampled calendar days."""
    if not groups:
        return base, []
    blocks = starts[:, None] + np.arange(BLOCK)
    full, remainder = divmod(delivery_days, BLOCK)
    shifts = np.full(BLOCK, full / delivery_days) + (np.arange(BLOCK) < remainder) / delivery_days
    members = [support.index.isin(pd.to_datetime(g["member_dates"])) for g in groups]
    exposure = np.column_stack([flag[blocks] @ shifts for flag in members])
    target = np.asarray([g["target_frequency"] for g in groups])
    keep = base > 0
    info = []
    for i, group in enumerate(groups):
        exp = exposure[keep, i]
        lo, hi = float(exp.min()), float(exp.max())
        info.append({"name": group["name"], "eligible_members": int(members[i].sum()),
                     "base_frequency": float(base @ exposure[:, i]), "target_frequency": float(target[i]),
                     "min_frequency": lo, "max_frequency": hi})
        if target[i] < lo - 1e-10 or target[i] > hi + 1e-10:
            raise ValueError(f"{group['name']}: attainable frequency is {lo:.1%} to {hi:.1%} for complete shared blocks.")
        if np.isclose(target[i], lo, atol=1e-10, rtol=0) or np.isclose(target[i], hi, atol=1e-10, rtol=0):
            keep &= np.isclose(exposure[:, i], target[i], atol=1e-10, rtol=0)
        if not keep.any():
            raise ValueError("The requested day-group frequencies have no common block support.")
    x, prior = exposure[keep], base[keep]
    feasible = linprog(np.zeros(len(x)), A_eq=np.vstack([np.ones(len(x)), x.T]), b_eq=np.r_[1., target],
                       bounds=(0, None), method="highs")
    if not feasible.success:
        raise ValueError("These day-group frequencies are individually possible but cannot occur together on shared blocks.")
    def dual(b):
        logits = np.log(prior) + x @ b
        normalizer = logsumexp(logits)
        probabilities = np.exp(logits - normalizer)
        return float(normalizer - target @ b), probabilities @ x - target
    sol = minimize(dual, np.zeros(len(groups)), method="BFGS", jac=True, options={"gtol": 1e-10})
    logits = np.log(prior) + x @ sol.x
    w = np.zeros(len(base))
    w[keep] = np.exp(logits - logsumexp(logits))
    achieved = w @ exposure
    if np.max(np.abs(achieved - target)) > 1e-6:
        raise ValueError("Requested day-group frequencies could not be resolved reliably on the available shared blocks.")
    for record, freq in zip(info, achieved):
        record["achieved_frequency"] = float(freq)
    return w, info


def _distribution(pool, proportion):
    values = pool * proportion
    lo, mid, hi = np.quantile(values, [.1, .5, .9])
    return {"expected_aud_per_unit": float(values.mean()), "p10": float(lo), "p50": float(mid), "p90": float(hi),
            "expected_pool_aud": float(pool.mean()), "mean_bottom_decile_aud_per_unit": float(values[values <= lo].mean())}


def _calculate(days, target, issue, view, paths, seed):
    support, starts = _support(days, target, issue, view)
    years = len(set(support.index[starts].year))
    can_draw = bool(len(starts)) and years >= 2
    columns = ("expected_aud_per_unit", "p10", "p50", "p90", "expected_pool_aud")
    result = {"quarter": str(target), "as_of": issue.isoformat(), "scenario": "analyst_view" if any(view.values()) else "seasonal_history",
              "view": view, "paths": paths if can_draw else 0, "seed": seed, "block_days": BLOCK, "eligible_days": len(support),
              "source_seasons": years, "candidate_blocks": len(starts), "directions": [], "availability": REPLAY,
              "last_eligible_source_day": str(support.index.max().date()) if len(support) else None}
    if can_draw:
        w = _weights(support, starts, view)
        n = ((target + 1).start_time - target.start_time).days
        w, diagnostics = _match_groups(support, starts, w, view.get("day_groups", []), n)
        result["day_group_frequencies"] = diagnostics
        picked = _draw(support, starts, w, target, paths, seed)
        result["effective_blocks"] = float(1 / (w @ w))
        if any(view.values()):
            neutral = _draw(support, starts, np.full(len(w), 1/len(w)), target, paths, seed)
        else:
            neutral = picked
    delivery = pd.date_range(target.start_time, (target + 1).start_time, inclusive="left")
    for code in PAIRS:
        row = {"direction": code, "status": "unavailable", "reason": "", **dict.fromkeys(columns),
               "fixed_dispatch_counterfactual": None}
        result["directions"].append(row)
        terms = unit_terms(target, issue, code)
        if terms is None:
            row["reason"] = "No dated SRA entitlement for this category and issue/delivery combination."
            continue
        count, proportion = terms
        row.update(maximum_units=count, unit_proportion=proportion)
        if not can_draw:
            row["reason"] = "Fewer than two prior same-quarter seasons with eligible complete seven-day blocks."
            continue
        if code in SOUTH and delivery[-1] >= PEC_DISPATCH:
            row["reason"] = "No validated settled analogues of the new physical southern loop in the retained settlement panel."
            cf = support[f"{code}_loop_cf"].to_numpy()[picked].copy()
            legacy = delivery < LOOP_SETTLE
            if legacy.any():
                cf[:, legacy] = 0. if code in PEC else support[code].to_numpy()[picked[:, legacy]]
            row["fixed_dispatch_counterfactual"] = {
                **_distribution(cf.sum(axis=1), proportion), "status": "fixed_dispatch_rule_sensitivity",
                "assumption": "Replay legacy dispatch with zero direct NSW–SA flow; switch to loop allocation from 1 Nov 2026. No PEC dispatch response."}
            continue
        if code in BASS:
            regulated_years = set(support.index[starts][support.index[starts] >= BASS_START].year)
            if len(regulated_years) < 2 or (support.index[starts] < BASS_START).any():
                row["reason"] = "Insufficient same-regime regulated Basslink settlement history for shared seasonal paths."
                continue
        v = support[code].to_numpy()
        payouts = v[picked].sum(axis=1)
        row.update(_distribution(payouts, proportion))
        row.update(status="conditional_history", reason="Shared seasonal market blocks and delivery-quarter unit entitlement.",
                   same_support_neutral_aud_per_unit=float(v[neutral].sum(axis=1).mean() * proportion))
        row["mean_signed_settled_flow_mw"] = float(support[f"{code}_flow"].to_numpy()[picked].mean())
        row["mean_destination_minus_source_aud_mwh"] = float(support[f"{code}_spread"].to_numpy()[picked].mean())
        for part in ("spike", "midday", "evening"):
            row[f"{part}_aud_per_unit"] = float(support[f"{code}_{part}"].to_numpy()[picked].sum(axis=1).mean() * proportion)
    return result


def quarter_scenario(quarter, as_of, view=None, paths=500, seed=941, root=None):
    """Research scenario issued before delivery. Output contains all directional SRA categories."""
    target, issue = _quarter(quarter), _timestamp(as_of)
    if issue > target.start_time:
        raise ValueError("Select a valuation issue date at or before the delivery quarter starts.")
    if isinstance(paths, bool) or not isinstance(paths, int) or not 20 <= paths <= 10000:
        raise ValueError("paths must be an integer between 20 and 10000.")
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**32:
        raise ValueError("seed must be a nonnegative 32-bit integer.")
    if isinstance(view, dict) and "commissioning" in view:
        if set(view) != {"commissioning"} or not isinstance(view["commissioning"], dict) or set(view["commissioning"]) != {"start", "end"}:
            raise ValueError("Commissioning is a separate stress view and requires start and end source dates.")
        return commissioning_quarter(quarter, as_of, view["commissioning"]["start"], view["commissioning"]["end"],
                                     paths=paths, seed=seed, root=root)
    view = _view(view)
    root = Path(root or ROOT).resolve()
    days = _load_days(root, _input_key(root))
    return _calculate(days, target, issue, view, paths, seed)


def _benchmark(root, days, paths, seed, extra_actual=None):
    actual = pd.read_csv(root / PRIOR / "sra_ledger_quarterly.csv")
    actual = actual[actual.complete & actual.variant.eq("settled") & actual.direction.isin(MAIN_CODES)].copy()
    if extra_actual is not None:
        added = extra_actual[extra_actual.complete].rename(columns={"settled_pool_aud": "residue_pos", "gross_settled_aud_per_unit": "per_unit"})
        actual = pd.concat([actual, added.assign(units_source="dated_published_proportion")], ignore_index=True)
    actual["quarter_end"] = (pd.PeriodIndex(actual.quarter, freq="Q") + 1).start_time
    auctions = pd.read_csv(root / PRIOR / "auction_panel.csv", parse_dates=["auction_date"])
    auctions = auctions[(auctions.UNITSSOLD > 0) & auctions.CLEARINGPRICE.notna()].sort_values("auction_date")
    outcomes = actual.set_index(["quarter", "direction"])
    known_prior = auctions.groupby(["delivery_quarter", "direction"]).CLEARINGPRICE.shift(1)
    sample = auctions.assign(prior_clearing=known_prior)
    wanted = extra_actual.quarter if extra_actual is not None else actual.quarter
    sample = sample[sample.delivery_quarter.isin(wanted) & sample.direction.isin(actual.direction.unique())]
    rows = []
    for (when, quarter), frame in sample.groupby(["auction_date", "delivery_quarter"]):
        target, issue = _quarter(quarter), _timestamp(when)
        history = actual[(actual.quarter_end + pd.Timedelta(days=28)) <= issue]
        fit = _calculate(days, target, issue, _view({}), paths, seed)
        per_direction = {r["direction"]: r for r in fit["directions"]}
        for obs in frame.itertuples():
            d = obs.direction
            if (quarter, d) not in outcomes.index:
                continue
            val = per_direction[d]
            older = history[history.direction.eq(d)].sort_values("quarter")
            four = older.tail(4)
            same = older[older.quarter.str.endswith(quarter[-2:])]
            prop = val.get("unit_proportion")
            realised = float(outcomes.loc[(quarter, d), "per_unit"])
            rows.append({
                "auction_date": str(when.date()), "contract": obs.CONTRACTID, "direction": d, "quarter": quarter,
                "horizon": obs.horizon, "quarters_ahead": obs.quarters_ahead, "tranche": obs.tranche, "days_ahead": obs.days_ahead,
                "training_last_day": fit["last_eligible_source_day"], "source_quarters": fit["source_seasons"],
                "source_days": fit["eligible_days"], "eligible_blocks": fit["candidate_blocks"],
                "status": val["status"], "reason": val["reason"], "seasonal_block": val["expected_aud_per_unit"],
                "p10": val["p10"], "p50": val["p50"], "p90": val["p90"], "realised": realised,
                "trailing_four": float(four.residue_pos.mean() * prop) if prop and len(four) == 4 else None,
                "same_calendar_quarter": float(same.residue_pos.mean() * prop) if prop and len(same) else None,
                "prior_tranche_clearing": obs.prior_clearing,
                "auction_clearing_ex_post": obs.CLEARINGPRICE, "label_units_source": outcomes.loc[(quarter, d), "units_source"],
            })
    return pd.DataFrame(rows)


def _scores(bench):
    rows = []
    supported = bench[bench.status.eq("conditional_history")].copy()
    splits = [("all", "all", supported)]
    splits += [(d, "all", g) for d, g in supported.groupby("direction")]
    splits += [("all", h, g) for h, g in supported.groupby("horizon")]
    for d, horizon, g in splits:
        if g.empty:
            continue
        for baseline in ["trailing_four", "same_calendar_quarter", "prior_tranche_clearing", "auction_clearing_ex_post"]:
            paired = g.dropna(subset=[baseline, "seasonal_block"]).copy()
            if paired.empty:
                continue
            miss = paired.seasonal_block - paired.realised
            loss = miss.abs()
            base_loss = (paired[baseline] - paired.realised).abs()
            delta = paired.assign(delta=loss - base_loss).groupby("quarter").delta.mean()
            rng = np.random.default_rng(42)
            sampled = rng.choice(delta.to_numpy(), size=(2000, len(delta))).mean(axis=1)
            lo, hi = np.quantile(sampled, [.025, .975])
            rows.append({"direction": d, "horizon": horizon, "baseline": baseline, "auctions": len(paired),
                         "delivery_quarters": len(delta), "model_mae": loss.mean(), "baseline_mae": base_loss.mean(),
                         "mae_skill": 1 - loss.mean() / base_loss.mean() if base_loss.mean() else None,
                         "mean_error": miss.mean(), "p10_p90_coverage": paired.realised.between(paired.p10, paired.p90).mean(),
                         "mean_p10_p90_width": (paired.p90 - paired.p10).mean(),
                         "quarter_equal_mae_diff": delta.mean(), "quarter_bootstrap_diff_low": lo,
                         "quarter_bootstrap_diff_high": hi})
    return pd.DataFrame(rows)


def _hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def commissioning_sources(root=ROOT):
    """Load only the two identified October AEMO tables and preserve retrieval records."""
    from datetime import datetime, timezone
    from nemic.common import session
    from nemic.valuation.acquire import extract_all

    raw = Path(root) / CACHE / "quarter_sources"
    raw.mkdir(parents=True, exist_ok=True)
    index = raw / "sources.json"
    previous = {r["name"]: r for r in json.loads(index.read_text())} if index.exists() else {}
    base = ("https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/"
            "MMSDM_2026_10/MMSDM_Historical_Data_SQLLoader/DATA/PUBLIC_ARCHIVE%23")
    records = []
    for table in ("INTERCONNECTORCONSTRAINT", "SETIRSURPLUS"):
        url, archive = base + table + "%23FILE01%23202610010000.zip", raw / (table + ".zip")
        if archive.exists() and table in previous:
            if _hash(archive) != previous[table]["sha256"]:
                raise ValueError(f"Source hash differs from recorded copy: {archive.name}")
            entry = previous[table]
        else:
            reply = session().get(url, timeout=60)
            reply.raise_for_status()
            archive.write_bytes(reply.content)
            entry = {"name": table, "url": url, "sha256": _hash(archive),
                     "retrieved_at": datetime.now(timezone.utc).isoformat(), "archive_month": "2026-10"}
        extracted = raw / (table + ".parquet")
        if not extracted.exists():
            next(iter(extract_all(archive).values())).to_parquet(extracted, index=False)
        records.append(entry)
    index.write_text(json.dumps(records, indent=2), encoding="utf-8")
    return records


def _commissioning_settled(raw, since="2026/07/01"):
    x = pd.read_parquet(raw / "SETIRSURPLUS.parquet")
    x = x[x.SETTLEMENTDATE >= since].copy()
    x["run"] = pd.to_numeric(x.SETTLEMENTRUNNO)
    x = x[x.run == x.groupby("SETTLEMENTDATE").run.transform("max")].copy()
    x["time"] = pd.to_datetime(x.SETTLEMENTDATE) + pd.to_timedelta(pd.to_numeric(x.PERIODID) * 5, unit="min")
    x["residue"] = pd.to_numeric(x.SURPLUSVALUE, errors="coerce")
    x = x.sort_values("LASTCHANGED").drop_duplicates(["time", "INTERCONNECTORID", "REGIONID"], keep="last")
    wide = x.pivot(index="time", columns=["INTERCONNECTORID", "REGIONID"], values="residue")
    out = {}
    for d, (origin, dest) in PAIRS.items():
        ids = [IDS[k] for k, (a, b) in LINKS.items() if {a+"1", b+"1"} == {origin, dest}]
        parts = wide.reindex(columns=pd.MultiIndex.from_tuples([(ident, origin) for ident in ids]))
        out[d] = parts.sum(axis=1, min_count=len(ids)).clip(lower=0.)
    return pd.DataFrame(out)


def _native_cash(native, standing):
    stamps = _days(native.index)
    prices = pd.DataFrame({r: native[r[:-1] + ".price"] for r in REGIONS}, index=native.index)
    parts, meters = {}, {}
    dates = pd.to_datetime(standing.EFFECTIVEDATE)
    for link, (a, b) in LINKS.items():
        settings = standing[(standing.INTERCONNECTORID == IDS[link]) & standing.FROMREGIONLOSSSHARE.ne("")].copy()
        settings["date"] = dates.reindex(settings.index)
        settings["version"] = pd.to_numeric(settings.VERSIONNO)
        by_date = settings.sort_values(["date", "version"]).drop_duplicates("date", keep="last").set_index("date")
        weights = pd.to_numeric(by_date.FROMREGIONLOSSSHARE).reindex(stamps, method="ffill").to_numpy()
        meter, loss = native[f"{link}.metered"], native[f"{link}.mwloss"]
        parts[link] = ((meter - (1-weights) * loss) * prices[b+"1"] - (meter + weights * loss) * prices[a+"1"]) / 12.
        meters[link] = meter
    arm_links = {"VN": ["VNI"], "VS": ["Heywood", "Murraylink"], "NS": ["PEC"], "NQ": ["QNI", "Directlink"], "TV": ["Basslink"]}
    flows = pd.DataFrame({arm: sum(meters[k] for k in links) for arm, links in arm_links.items()})
    signed = pd.DataFrame({arm: sum(parts[k] for k in links) for arm, links in arm_links.items()})
    loop_ok = signed[["VN", "VS", "NS"]].notna().all(axis=1) & flows[["VN", "VS", "NS"]].notna().all(axis=1) & prices[["NSW1", "VIC1", "SA1"]].notna().all(axis=1)
    loop = net_trade(prices, flows, signed)
    values = {}
    for arm, (forward, reverse) in {
        "VN": ("VICNSW", "NSWVIC"), "VS": ("VICSA", "SAVIC"), "NS": ("NSWSA", "SANSW"),
        "NQ": ("NSWQLD", "QLDNSW"), "TV": ("TASVIC", "VICTAS")}.items():
        for sign, code in ((1, forward), (-1, reverse)):
            ok = signed[arm].notna() & flows[arm].notna()
            simple = signed[arm].clip(lower=0).where(sign * flows[arm] > 0, 0.).where(ok)
            values[code] = simple
            if code in SOUTH:
                values[code] = simple.where(stamps < LOOP_SETTLE, loop["loop_"+code].where(loop_ok))
    return pd.DataFrame(values)


def _commissioning_outputs(root):
    cache = root / CACHE
    raw = cache / "quarter_sources"
    paths = sorted((cache / "native").glob("2026-??-??.parquet"))
    paths = [p for p in paths if p.stem >= "2026-10-01"]
    if not paths or not (raw / "SETIRSURPLUS.parquet").exists():
        return {"status": "unavailable", "reason": "Native commissioning days or October official input tables unavailable."}
    native = pd.concat([pd.read_parquet(p) for p in paths]).sort_index()
    if not native.index.is_unique:
        raise ValueError("Commissioning network partitions overlap.")
    actuals = _commissioning_settled(raw)
    # The new archive contains all of September, including the two missing August month-end days.
    # Prefer its newer settlement runs for dates also supplied by the older local ledger.
    old = pd.read_parquet(root / COLUMNS["ledger"], columns=[f"{c}_pos" for c in PAIRS if c not in PEC])
    old.columns = [c.removesuffix("_pos") for c in old]
    old = old[(old.index > BASS_START) & (old.index <= pd.Timestamp("2026-08-31"))]
    full_history = actuals.combine_first(old).sort_index()
    q3_index = pd.date_range("2026-07-01 00:05", "2026-10-01 00:00", freq="5min")
    q3 = full_history.reindex(q3_index)
    q3_evidence = []
    for code in PAIRS:
        if code in PEC:
            continue
        matched = q3[code].count()
        prop = unit_terms(pd.Period("2026Q3"), pd.Timestamp("2026-07-01"), code)[1]
        pool = q3[code].sum(min_count=len(q3))
        q3_evidence.append({"quarter": "2026Q3", "direction": code, "expected_intervals": len(q3), "observed_intervals": matched,
                            "complete": matched == len(q3), "settled_pool_aud": pool, "gross_settled_aud_per_unit": pool * prop,
                            "unit_proportion": prop, "regime": "regulated_Basslink_pre_PEC"})
    pd.DataFrame(q3_evidence).to_csv(root / EVIDENCE / "quarter_regulated_q3_settlement.csv", index=False)
    computed = _native_cash(native, pd.read_parquet(raw / "INTERCONNECTORCONSTRAINT.parquet"))
    extended = pd.concat([computed.add_suffix("_proxy"), full_history.add_suffix("_settled")], axis=1).sort_index()
    extended.to_parquet(cache / "quarter_commissioning_5min.parquet")
    both = extended.reindex(computed.index)
    daily = both.groupby(_days(both.index)).sum(min_count=288)
    daily.index.name = "source_day"
    daily["grid"] = [grid(str(dt.date())) for dt in daily.index]
    daily.to_csv(root / EVIDENCE / "quarter_commissioning_days.csv")
    matched = []
    for code in PAIRS:
        s = daily[[code+"_proxy", code+"_settled"]].dropna()
        matched.append({"direction": code, "matched_days": len(s), "computed_pool_aud": s.iloc[:,0].sum(min_count=1),
                        "settled_pool_aud": s.iloc[:,1].sum(min_count=1),
                        "daily_pool_mae": (s.iloc[:,0] - s.iloc[:,1]).abs().mean(),
                        "settled_first": str(s.index[0].date()) if len(s) else None,
                        "settled_last": str(s.index[-1].date()) if len(s) else None})
    pd.DataFrame(matched).to_csv(root / EVIDENCE / "quarter_commissioning_reconciliation.csv", index=False)
    return {"status": "computed_research", "first_native_day": str(daily.index.min().date()),
            "last_native_day": str(daily.index.max().date()), "native_days": len(daily),
            "complete_computed_days": int(daily[[c+"_proxy" for c in PAIRS]].notna().all(axis=1).sum()),
            "october_irsr_archive": json.loads((raw / "sources.json").read_text()),
            "native_sha256": {p.name: _hash(p) for p in paths},
            "regime_days": daily.groupby("grid").size().to_dict(),
            "regulated_basslink_first_complete_quarter": json.loads(pd.DataFrame(q3_evidence).query("direction in @BASS").to_json(orient="records")),
            "post_loop_observed_settlement": False, "five_minute_local_file": str(CACHE / "quarter_commissioning_5min.parquet")}


def commissioning_quarter(quarter, as_of, source_start, source_end, paths=500, seed=941, root=None):
    """Stress a future quarter by repeating observed commissioning weeks with reconstructed cash."""
    target, issue = _quarter(quarter), _timestamp(as_of)
    first, last = _timestamp(source_start).normalize(), _timestamp(source_end).normalize()
    if issue > target.start_time or last + pd.Timedelta(days=1) > issue or first > last:
        raise ValueError("Source days must be ordered and end before the pre-delivery issue.")
    if target.start_time < LOOP_SETTLE or first < LOOP_SETTLE:
        raise ValueError("Commissioning extension requires loop settlement in both source days and delivery quarter.")
    if not isinstance(paths, int) or not 20 <= paths <= 10000 or not isinstance(seed, int) or not 0 <= seed < 2**32:
        raise ValueError("Choose 20–10000 paths and a nonnegative 32-bit seed.")
    path = Path(root or ROOT) / EVIDENCE / "quarter_commissioning_days.csv"
    if not path.exists():
        raise ValueError("Build the commissioning day evidence before requesting a commissioning sensitivity.")
    all_days = pd.read_csv(path, index_col="source_day", parse_dates=["source_day"])
    sample = all_days.loc[first:last].dropna(subset=[c+"_proxy" for c in PAIRS])
    starts = np.arange(max(0, len(sample)-BLOCK+1))
    starts = starts[((sample.index[starts+BLOCK-1]-sample.index[starts]).days == BLOCK-1)
                    & (sample.grid.iloc[starts].to_numpy() == sample.grid.iloc[starts+BLOCK-1].to_numpy())]
    if not len(starts):
        raise ValueError("No complete common seven-day block in one commissioning phase within the selected dates.")
    picked = _draw(sample, starts, np.full(len(starts), 1/len(starts)), target, paths, seed)
    values = []
    for d in PAIRS:
        n, prop = unit_terms(target, issue, d)
        pool = sample[d+"_proxy"].to_numpy()[picked].sum(axis=1)
        values.append({"direction": d, "maximum_units": n, "unit_proportion": prop, "status": "commissioning_stress_only",
                       "fixed_dispatch_counterfactual": None,
                       "reason": "Metered dispatch proxy using observed commissioning-week prices and dated loss shares.", **_distribution(pool, prop)})
    used = np.unique(starts[:, None] + np.arange(BLOCK))
    return {"quarter": str(target), "as_of": issue.isoformat(), "status": "commissioning_stress_only",
            "scenario": "commissioning_stress_only", "view":{"commissioning":{"start":str(first.date()),"end":str(last.date())}},
            "first_source_day": str(sample.index[used].min().date()), "last_source_day": str(sample.index[used].max().date()),
            "eligible_days": int(len(used)), "blocks": len(starts),
            "block_days": BLOCK, "paths": paths, "seed": seed,
            "method": "Repeat complete commissioning weeks from the specified dates, jointly across all assets and regional prices. Five-minute computed metered, loss-adjusted cash with signed pooling and southern loop net-trade allocation; before fees.",
            "coverage": "This extrapolates commissioning conditions across a full quarter without seasonal frequency or a full observed post-loop settlement quarter. Dispatch-run metered flow and losses are proxies for settled volumes. Archive receipt at issue is unverified.",
            "directions": values}


def _day_example(root, days, paths, seed):
    """Reprice a documented group discovered by the joint 25-driver day model."""
    panel = root / CACHE / "half_hour.parquet"
    if not panel.exists():
        return {"status": "unavailable", "reason": "Build the whole-network half-hour panel to reproduce the day-model group."}
    from nemic.congestion.day import DayLibrary
    target, issue = pd.Period("2027Q1"), pd.Timestamp("2026-12-08")
    hh = pd.read_parquet(panel)
    group = _days(hh.index).to_period("Q")
    lib = DayLibrary(hh[(group+1).start_time + pd.Timedelta(days=28) <= issue])
    exemplar = "2025-02-12"
    inputs = lib.inputs(exemplar)
    result = lib.scenario({"date": exemplar, "grid": inputs["grid"], "paths": inputs["paths"], "outage":"any", "link":"QNI"})
    if result["status"] != "supported":
        return {"status": "unavailable", "reason":"The selected historical driver-day shape is unsupported.", "model_status":result["status"]}
    group = result["paths"][0]
    draft = {"name": "QNI " + group["label"], "member_dates": group["member_dates"], "target_frequency": 0.}
    support, starts = _support(days, target, issue, _view({}))
    w = np.full(len(starts), 1/len(starts))
    _, diag = _match_groups(support, starts, w, [draft], 90)
    base = diag[0]["base_frequency"]
    if base <= 0 or diag[0]["max_frequency"] <= base + 1e-8:
        return {"status":"unavailable","reason":"Selected analogue members have insufficient matching settlement history."}
    draft["target_frequency"] = min(2*base, (base+diag[0]["max_frequency"])/2)
    response = _calculate(days, target, issue, _view({"day_groups":[draft]}), paths, seed)
    response.update(template_date=exemplar, model_link="QNI", model_grid=inputs["grid"], model_shape=group["label"],
                    model_candidate_days=result["matched_days"], shape_frequency_among_neighbours=group["frequency"],
                    note="The observed shape frequency is conditional on the selected day; its seasonal quarter prevalence is separately measured. The illustrated analyst view increases the latter.")
    return response


def build(root=ROOT, paths=500, seed=941):
    root = Path(root).resolve()
    cache, evidence = root / CACHE, root / EVIDENCE
    cache.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    signature = _input_key(root)
    days = _load_days(root, signature)
    days.attrs["input_stat_signature"] = [list(t) for t in signature]
    days.to_parquet(cache / "quarter_days.parquet")
    bench = _benchmark(root, days, paths, seed)
    scores = _scores(bench)
    bench.to_csv(evidence / "quarter_benchmark.csv", index=False)
    scores.to_csv(evidence / "quarter_benchmark_scores.csv", index=False)
    runs, rows = [], []
    for target, issue in [("2026Q2", "2026-03-15"), ("2026Q4", "2026-09-15"), ("2027Q1", "2026-12-08"), ("2027Q2", "2026-12-08")]:
        for name, view in EXAMPLES.items():
            try:
                result = _calculate(days, _quarter(target), _timestamp(issue), _view(view), paths, seed)
            except ValueError as exc:
                runs.append({"quarter": target, "issue": issue, "name": name, "error": str(exc)})
                continue
            runs.append({"name": name, **{k: v for k, v in result.items() if k != "directions"}})
            for direction in result["directions"]:
                row = {k: v for k, v in direction.items() if k != "fixed_dispatch_counterfactual"}
                cf = direction["fixed_dispatch_counterfactual"] or {}
                row.update(quarter=target, issue=issue, view=name, source_days=result["eligible_days"],
                           source_seasons=result["source_seasons"], effective_blocks=result.get("effective_blocks"),
                           counterfactual_aud_per_unit=cf.get("expected_aud_per_unit"))
                rows.append(row)
    pd.DataFrame(rows).to_csv(evidence / "quarter_scenarios.csv", index=False)
    bridge = _day_example(root, days, paths, seed)
    (evidence / "quarter_day_shape.json").write_text(json.dumps(bridge, indent=2, allow_nan=False), encoding="utf-8")
    commissioning = _commissioning_outputs(root)
    if commissioning["status"] == "computed_research":
        extension = pd.read_csv(evidence / "quarter_regulated_q3_settlement.csv")
        q3_bench = _benchmark(root, days, paths, seed, extension)
        q3_bench.to_csv(evidence / "quarter_q3_auction_replay.csv", index=False)
        q3_scores = _scores(q3_bench)
        # A single realised delivery quarter cannot identify between-quarter sampling uncertainty.
        q3_scores[["quarter_bootstrap_diff_low", "quarter_bootstrap_diff_high"]] = np.nan
        q3_scores.to_csv(evidence / "quarter_q3_auction_scores.csv", index=False)
        commissioning["q3_extra_auction_comparison"] = {
            "auction_rows": len(q3_bench), "supported": int(q3_bench.status.eq("conditional_history").sum()),
            "scores": json.loads(q3_scores[q3_scores.direction.eq("all") & q3_scores.horizon.eq("all")].to_json(orient="records"))}
        end = commissioning["last_native_day"]
        if end >= "2026-11-11":
            commissioned = commissioning_quarter("2027Q1", "2026-12-08", "2026-11-05", min(end, "2026-12-07"), paths, seed, root)
            (evidence / "quarter_commissioning_stress.json").write_text(json.dumps(commissioned, indent=2, allow_nan=False), encoding="utf-8")
            commissioning["stress"] = {k:v for k,v in commissioned.items() if k != "directions"}
    sources = {str(path): _hash(root / path) for path in [*COLUMNS.values(), PRIOR / "auction_panel.csv",
                                                              PRIOR / "sra_ledger_quarterly.csv"]}
    for path in [CACHE / "half_hour.parquet", Path("nemic/congestion/day.py"), Path("nemic/congestion/quarter.py"), Path("nemic/valuation/loop.py")]:
        if (root / path).exists():
            sources[str(path)] = _hash(root / path)
    summary = {
        "source_panel": {"first_complete_day": str(days.index.min().date()), "last_complete_day": str(days.index.max().date()),
                         "complete_days": len(days), "market_intervals": 288 * len(days)},
        "paths": paths, "seed": seed, "block_days": BLOCK, "scenario_examples": runs,
        "benchmark_auction_rows": len(bench), "supported_auction_rows": int(bench.status.eq("conditional_history").sum()),
        "supported_quarters": int(bench.loc[bench.status.eq("conditional_history"), "quarter"].nunique()),
        "paired_scores": json.loads(scores[scores.direction.eq("all") & scores.horizon.eq("all")].to_json(orient="records")),
        "catalog": quarter_catalog(), "receipt_caveat": REPLAY,
        "day_shape_example": {k:v for k,v in bridge.items() if k not in {"directions", "view", "availability"}},
        "commissioning": commissioning,
        "scope": "Physical historical cash distributions, conditional on the stated block-frequency view, gross of fees and carry. No base/cap calibration or bid recommendation.",
        "counterfactual": "Historical flow and prices fixed; assumed physical NSW-SA flow zero. This sensitivity reassigns historical eligible pool dollars under the loop rule. It cannot identify forward loop outcomes.",
        "asset_groups": {"NSW–QLD": ["QNI", "Directlink / Terranora"], "VIC–SA": ["Heywood", "Murraylink"], "VIC–NSW": ["VNI"], "TAS–VIC": ["Basslink"], "NSW–SA": ["EnergyConnect"]},
        "units_sources": [OLD_UNITS_URL, UNITS_URL], "source_sha256": sources,
    }
    (evidence / "quarter_summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("catalog", help="List driver tilt keys and settlement categories")
    subs.add_parser("commissioning-inputs", help="Acquire the two public October metering and loss-share input tables")
    run = subs.add_parser("build", help="Build retained-data evidence and run auction-origin benchmark")
    query = subs.add_parser("scenario", help="Evaluate one issue date, delivery quarter and analyst view")
    for sub in (run, query):
        sub.add_argument("--paths", type=int, default=500)
        sub.add_argument("--seed", type=int, default=941)
    query.add_argument("--quarter", required=True)
    query.add_argument("--as-of", required=True)
    query.add_argument("--view", help="Inline JSON driver tilt mapping, or tilts and period_weights")
    query.add_argument("--view-file", type=Path, help="JSON file for a scenario view")
    args = parser.parse_args(argv)
    if args.command == "catalog":
        result = quarter_catalog()
    elif args.command == "commissioning-inputs":
        result = commissioning_sources()
    elif args.command == "build":
        if not 20 <= args.paths <= 10000 or not 0 <= args.seed < 2**32:
            parser.error("Choose 20–10000 paths and a 32-bit unsigned seed.")
        result = build(paths=args.paths, seed=args.seed)
        result = {k: result[k] for k in ("source_panel", "supported_auction_rows", "supported_quarters", "paired_scores")}
    else:
        if args.view and args.view_file:
            parser.error("Supply either --view or --view-file.")
        try:
            payload = args.view_file.read_text(encoding="utf-8") if args.view_file else args.view
            result = quarter_scenario(args.quarter, args.as_of, json.loads(payload) if payload else {}, args.paths, args.seed)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
