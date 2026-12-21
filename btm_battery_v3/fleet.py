"""As-known stock, registration revisions and weighted site types.

The history is a delayed *proxy* using one reconstructed stock table. Only
the separately received CER release is eligible for measured live decisions.
No future stock interpolation, arbitrary per-request warm-up or random draws.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
import io

import numpy as np
import pandas as pd

from .storage import ROOT, REGIONS, key, read
from .sources import checked_bytes
from .vintages import nem_time

V2 = ROOT / "data/btm_battery/fleet"
ERAS = ("Before July 2025", "Jul–Nov 2025", "Dec 2025–Apr 2026", "From May 2026")
MODES = ("single", "passive", "tariff", "vpp")
# cell columns. Thousands of sites × kW per site = MW.
COUNT, ENERGY, POWER, LOAD, PV, RESERVE, EXPORT, POLICY, ERA, COMMERCIAL, ENROLLED = (
    range(11)
)
SELF, TOU, MIDDAY, VPP = range(4)
TOU_RATIOS = dict(zip(REGIONS, [0.24, 0.18, 0.32, 0.26, 0.15]))
# Fraction of the region's TOU segment assumed to have geographical access
# to a free-midday plan. Adoption is a separate scenario parameter.
FREE_ELIGIBILITY = dict(zip(REGIONS, [0.94, 0.68, 1.0, 1.0, 0.0]))


@dataclass(frozen=True)
class Scenario:
    capacity_multiplier: float = 1.0
    load_multiplier: float = 1.0
    pv_multiplier: float = 1.0
    vpp_share: float | None = None
    tou_share: float | None = None
    midday_adoption: float = 0.15
    vpp_availability: float = 0.72
    commercial_energy_share: float = 1 / 21
    round_trip_efficiency: float = 0.88
    max_soc: float = 0.95
    cycle_cost: float = 42.0
    terminal_value: float = 125.0
    forecast_price_multiplier: float = 1.0
    settlement_price_multiplier: float = 1.0
    export_cap_kw: float = 5.0
    reserve_addition: float = 0.0

    def __post_init__(self):
        for name, value in asdict(self).items():
            if value is None and name in ("vpp_share", "tou_share"):
                continue
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not np.isfinite(value)
                or value < 0
            ):
                raise ValueError("Invalid " + name)
        if (
            min(
                self.capacity_multiplier,
                self.load_multiplier,
                self.round_trip_efficiency,
            )
            <= 0
        ):
            raise ValueError("Fleet, load and efficiency must be positive")
        if any(
            x > 1
            for x in (
                self.round_trip_efficiency,
                self.max_soc,
                self.vpp_availability,
                self.midday_adoption,
                self.vpp_share or 0,
                self.tou_share or 0,
            )
        ):
            raise ValueError("Fractions must be in [0,1]")
        if (
            self.commercial_energy_share > 0.25
            or self.reserve_addition > 0.3
            or self.max_soc <= 0.25 + self.reserve_addition
        ):
            raise ValueError("Invalid commercial share or usable SOC range")
        if (self.vpp_share or 0) + (self.tou_share or 0) > 1 + 1e-12:
            raise ValueError("VPP and tariff shares exceed total fleet")

    @property
    def signature(self):
        return key(asdict(self))


def postcode_region(postcode):
    """State approximation retained from the project. NSW includes ACT."""
    try:
        n = int(str(postcode).strip().removesuffix(".0"))
    except ValueError:
        return None
    if 1000 <= n <= 2999 or 200 <= n <= 299:
        return "NSW1"
    if 3000 <= n <= 3999 or 8000 <= n <= 8999:
        return "VIC1"
    if 4000 <= n <= 4999 or 9000 <= n <= 9999:
        return "QLD1"
    if 5000 <= n <= 5999:
        return "SA1"
    if 7000 <= n <= 7999:
        return "TAS1"
    return None


def regional_months(df):
    cols = [c for c in df if " - " in c and c[4:8].isdigit()]
    if not cols:
        raise ValueError("No CER monthly series")
    nums = df[cols].apply(
        lambda col: pd.to_numeric(
            col.astype(str).str.replace(",", "", regex=False), errors="coerce"
        )
    )
    if nums.isna().any().any() or (nums < 0).any().any():
        raise ValueError("Missing or negative site data")
    m = nums.groupby(df.iloc[:, 0].map(postcode_region)).sum().T
    m.index = pd.to_datetime(
        [c.split(" - ")[0] for c in m.index], format="%b %Y"
    ) + pd.offsets.MonthEnd(0)
    if not m.index.equals(pd.date_range(m.index.min(), m.index.max(), freq="ME")):
        raise ValueError("Incomplete registration history")
    return m[list(REGIONS)]


def release_frames(root, snapshot):
    result = {}
    for name, meta in snapshot["sources"].items():
        d = pd.read_csv(
            io.BytesIO(checked_bytes(root, meta)),
            encoding="utf-8-sig",
            low_memory=False,
        )
        if name == "solar-capacity":
            if not d.columns[-1].startswith("Total Rated Power"):
                raise ValueError("Unknown solar capacity field")
            power = pd.to_numeric(
                d.iloc[:, -1].astype(str).str.replace(",", "", regex=False),
                errors="raise",
            )
            result["pv"] = (
                power.groupby(d.iloc[:, 0].map(postcode_region))
                .sum()
                .loc[list(REGIONS)]
                / 1000
            )
            result["pv_month"] = pd.to_datetime(
                d.columns[-2].split(" - ")[0], format="%b %Y"
            ) + pd.offsets.MonthEnd(0)
        else:
            result[name] = regional_months(d)
    a, b = result["battery-capacity"], result["battery-installations"]
    if not a.index.equals(b.index) or a.index[-1] != result["pv_month"]:
        raise ValueError("CER releases describe different installation months")
    if not (result["pv"] > 0).all():
        raise ValueError("Invalid PV capacity")
    return result


def revision_table(frames, previous=None):
    parts = []
    for col, file, scale in (
        ("battery-capacity", "cer_sgu_battery_capacity", 0.001),
        ("battery-installations", "cer_sgu_battery_installations", 1.0),
    ):
        old = (
            regional_months(pd.read_parquet(V2 / (file + ".parquet")))
            if previous is None
            else previous[col]
        ) * scale
        new = frames[col] * scale
        for month in old.index.intersection(new.index):
            for r in REGIONS:
                initial = old.loc[month, r]
                latest = new.loc[month, r]
                parts.append(
                    dict(
                        product=col,
                        region=r,
                        installation_month=month,
                        earlier_release_end=old.index.max(),
                        latest_release_end=new.index.max(),
                        age_months=(
                            old.index.max().to_period("M") - month.to_period("M")
                        ).n,
                        earlier=initial,
                        latest=latest,
                        revision=latest - initial,
                        ratio=latest / initial if initial > 0 else np.nan,
                    )
                )
    return pd.DataFrame(parts)


def registered_additions(frames, ratios):
    """One-step empirical completion sensitivity, distinct from registered stock.

    Only the newest month may use the earlier month's observed revision.
    Avoid extrapolating that one revision into an unobserved final tail.
    """
    cap = frames["battery-capacity"].copy() / 1000
    # Estimated counts can be fractional even when the published counts are
    # integers. Never truncate the completion adjustment or mutate the source.
    units = frames["battery-installations"].astype(float, copy=True)
    if ratios is not None:
        for kind, table in (
            ("battery-capacity", cap),
            ("battery-installations", units),
        ):
            r = ratios[(ratios["product"] == kind) & (ratios.age_months == 0)]
            if len(r) != len(REGIONS) or set(r.region) != set(REGIONS):
                raise ValueError("Missing age-zero revisions")
            if {"earlier_release_end", "latest_release_end"}.issubset(r.columns):
                if (
                    not (r.latest_release_end == table.index[-1]).all()
                    or not (
                        r.earlier_release_end + pd.offsets.MonthEnd() == table.index[-1]
                    ).all()
                ):
                    raise ValueError(
                        "Completion requires consecutive monthly CER releases"
                    )
            pair = r[["earlier", "latest"]].to_numpy(dtype=float)
            if (
                not np.isfinite(pair).all()
                or (pair < 0).any()
                or (pair.sum(axis=0) <= 0).any()
            ):
                raise ValueError("Invalid registration comparison")
            table.iloc[-1] *= r.latest.sum() / r.earlier.sum()
    # Common mapping of average per-install usable energy to assumed AC kW.
    kwh = cap * 1000 / units.where(units > 0)
    kw = np.where(
        kwh <= 11.5,
        np.maximum(3.0, 0.42 * kwh),
        np.minimum(10.5, 4.8 + 0.165 * (kwh - 11.5)),
    )
    mw = units * kw / 1000
    if not np.isfinite(mw.to_numpy()).all():
        raise ValueError("Invalid sizes in registration table")
    return units * 1.05, cap * 1.05, mw * 1.05


def era_for(t):
    return sum(
        pd.Timestamp(t) >= pd.Timestamp(x)
        for x in ("2025-07-01", "2025-12-01", "2026-05-01")
    )


@dataclass(frozen=True)
class Stock:
    region: str
    month_end: pd.Timestamp
    segments: np.ndarray  # rows by vintage, columns counts, MWh, MW
    pv_dc_mw: float
    vpp_share: float

    def __post_init__(self):
        if (
            self.region not in REGIONS
            or self.segments.shape != (4, 3)
            or not np.isfinite(self.segments).all()
            or np.any(self.segments < 0)
            or not (self.segments.sum(axis=0) > 0).all()
            or not np.isfinite(self.pv_dc_mw)
            or self.pv_dc_mw <= 0
            or not 0 <= self.vpp_share <= 1
        ):
            raise ValueError("Invalid fleet stock")
        active = self.segments[:, 0] > 0
        if (self.segments[active, 1:] <= 0).any() or (
            self.segments[~active, 1:] != 0
        ).any():
            raise ValueError("Inconsistent cohort power / energy")

    @property
    def totals(self):
        return self.segments.sum(axis=0)


def stocks_from_v2(region):
    hist = pd.read_parquet(V2 / "monthly_fleet_by_region.parquet")
    solar = pd.read_parquet(V2 / "monthly_rooftop_pv_by_region.parquet")
    d = (
        hist[hist.region == region]
        .merge(solar, on=["month_end", "month", "region"], validate="one_to_one")
        .sort_values("month_end")
    )
    if d.month_end.duplicated().any():
        raise ValueError("Duplicate stock month")
    stocks = []
    previous = np.zeros(3)
    matrix = np.zeros((4, 3))
    for row in d.itertuples():
        totals = np.array([row.cum_units, row.mwh_p50, row.mw_p50])
        matrix[era_for(row.month_end)] += totals - previous
        previous = totals
        if row.month_end >= pd.Timestamp("2023-01-01"):
            stocks.append(
                Stock(
                    region,
                    row.month_end,
                    matrix.copy(),
                    row.rooftop_pv_dc_mw,
                    row.vpp_share_p50,
                )
            )
    return stocks


def stock_receipt(snapshot):
    return max(
        [nem_time(snapshot["received"])]
        + [nem_time(m["receipt_time"]) for m in snapshot["sources"].values()]
    )


def prior_release(root, snapshot, frames):
    """Follow only the predecessor pinned when these counts were captured."""
    previous_id = snapshot.get("previous_release")
    if not previous_id:
        return None
    if len(previous_id) != 64 or any(c not in "0123456789abcdef" for c in previous_id):
        raise ValueError("Invalid CER predecessor identity")
    prior = read(Path(root) / "stock" / (previous_id + ".json"))
    if key(prior) != previous_id or stock_receipt(prior) > stock_receipt(snapshot):
        raise ValueError("Unverified CER predecessor")
    older = release_frames(root, prior)
    if older["pv_month"] >= frames["pv_month"]:
        raise ValueError("CER predecessor must cover an earlier month")
    return older


def live_stocks(root, snapshot, asof, *, completion=False):
    ready = stock_receipt(snapshot)
    if ready > nem_time(asof):
        raise ValueError("Future CER release")
    f = release_frames(root, snapshot)
    revisions = revision_table(f, prior_release(root, snapshot, f))
    u, e, p = registered_additions(f, revisions if completion else None)
    if e.index.max() + pd.Timedelta(days=1) > nem_time(asof):
        raise ValueError("Future delivery in stock")
    if e.index.min() != pd.Timestamp("2025-07-31"):
        raise ValueError("CER additions must start after the June 2025 reference stock")
    result = {}
    for r in REGIONS:
        history = stocks_from_v2(r)
        old = next(s for s in history if s.month_end == pd.Timestamp("2025-06-30"))
        m = old.segments.copy()
        for t in u.index:
            m[era_for(t)] += [u.loc[t, r], e.loc[t, r], p.loc[t, r]]
        eligible = [s for s in history if s.month_end <= e.index.max()]
        result[r] = Stock(
            r, e.index.max(), m, float(f["pv"][r]), eligible[-1].vpp_share
        )
    return result, revisions


def weights():
    # Deterministic three-point Gaussian quadrature for load and two-point
    # quadrature for independent size effects. Match weighted means exactly.
    w = []
    load = []
    energy = []
    solar = []
    for (z, prob), a, b in product(
        ((-np.sqrt(3), 1 / 6), (0, 2 / 3), (np.sqrt(3), 1 / 6)), (-1, 1), (-1, 1)
    ):
        w.append(prob / 4)
        load.append(np.exp(0.45 * z))
        energy.append(np.exp(0.40 * (0.4 * z + np.sqrt(0.84) * a)))
        solar.append(np.exp(0.30 * (0.4 * z + np.sqrt(0.84) * b)))
    w = np.asarray(w)

    def normalise(x):
        return np.asarray(x) / np.dot(x, w)

    return (
        w,
        normalise(load),
        normalise(energy),
        normalise(np.sqrt(energy)),
        normalise(solar),
    )


def cells(stock: Stock, mode, scenario=Scenario()):
    """Preserve regional installed count, energy, power and mean load/solar.

    Each row represents identical devices. VPP availability splits the enrolled
    population into actively dispatched and inactive self-consumption cohorts.
    """
    if mode not in MODES:
        raise ValueError("Unknown household model")
    w, loads, energies, powers, solars = weights()
    v = stock.vpp_share if scenario.vpp_share is None else scenario.vpp_share
    tou = (
        (1 - v) * TOU_RATIOS[stock.region]
        if scenario.tou_share is None
        else scenario.tou_share
    )
    if v + tou > 1 + 1e-12:
        raise ValueError("Effective VPP and tariff shares exceed one")
    free = tou * scenario.midday_adoption * FREE_ELIGIBILITY[stock.region]
    roles = [
        (SELF, 1.0 - v - tou, 0),
        (TOU, tou - free, 0),
        (MIDDAY, free, 0),
        (SELF, v * (1 - scenario.vpp_availability), 1),
        (VPP, v * scenario.vpp_availability, 1),
    ]
    n, mwh, mw = stock.totals
    pv_mean = np.clip(5.8 + 0.11 * 1000 * mwh / n, 6.2, 9.2) * scenario.pv_multiplier
    if mode == "single":
        return np.array(
            [
                [
                    n * 0.001 * scenario.capacity_multiplier,
                    mwh * 1000 / n,
                    mw * 1000 / n,
                    scenario.load_multiplier,
                    pv_mean,
                    0.10 + scenario.reserve_addition,
                    scenario.export_cap_kw,
                    SELF,
                    -1,
                    0,
                    0,
                ]
            ],
            float,
        )
    rows = []
    for vintage, (units, cap, power) in enumerate(stock.segments):
        e = 1000 * cap / units if units else 15.0
        p = 1000 * power / units if units else 5.0
        cs = scenario.commercial_energy_share
        # A small business has four times the average installed energy.
        cu = cs / 4
        res = (1 - cs) / (1 - cu)
        for j in range(len(w)):
            for role, frac, enrolled in roles:
                pol = (
                    role
                    if mode == "vpp" or (mode == "tariff" and role != VPP)
                    else SELF
                )
                reserve = (
                    (0.15 if enrolled and mode == "vpp" else 0.10)
                    + (0.10 if j % 4 == 0 else 0.0)
                    + scenario.reserve_addition
                )
                rows.append(
                    [
                        units * (1 - cu) * w[j] * max(0.0, frac) / 1000,
                        e * energies[j] * res,
                        p * powers[j] * res,
                        loads[j] * res,
                        pv_mean * solars[j] * res,
                        reserve,
                        scenario.export_cap_kw,
                        pol,
                        vintage,
                        0,
                        enrolled if mode == "vpp" else 0,
                    ]
                )
        rows.append(
            [
                units * cu / 1000,
                e * 4,
                p * 4,
                4.0,
                pv_mean * 4,
                0.15 + scenario.reserve_addition,
                4 * scenario.export_cap_kw,
                SELF,
                vintage,
                1,
                0,
            ]
        )
    a = np.array(rows, float)
    a[:, COUNT] *= scenario.capacity_multiplier
    a[:, LOAD] *= scenario.load_multiplier
    expected = (
        np.array(
            [n / 1000, mwh, mw, n / 1000 * scenario.load_multiplier, n / 1000 * pv_mean]
        )
        * scenario.capacity_multiplier
    )
    actual = np.r_[a[:, COUNT].sum(), a[:, COUNT] @ a[:, 1:5]]
    if not np.allclose(actual, expected, rtol=1e-9, atol=1e-8):
        raise RuntimeError("Fleet quadrature lost stock")
    return a
