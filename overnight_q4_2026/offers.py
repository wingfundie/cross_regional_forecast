"""Effective DUID identities, physical generation offers and clipped RRN ladders."""

import logging

import numpy as np
import pandas as pd

from .analytics_config import PRICES, TIME, VOLUMES
from .config import ROOT

UNIT = ["DUID", TIME]
DAY = ["DUID", "trading_date", "BIDTYPE", "DIRECTION"]


def trading_date(stamps):
    return (stamps - pd.Timedelta(hours=4, minutes=5)).dt.normalize()


def prepare_details(details):
    f = details.drop_duplicates(["DUID", "START_DATE"], keep="last").copy()
    roster = pd.read_csv(
        ROOT / "configs/bidstack/station_roster.csv",
        usecols=["DUID", "fuel", "station"],
    )
    roster = roster.drop_duplicates("DUID", keep="last").set_index("DUID")
    f["DUID"] = f.DUID.astype(str)
    f["station"] = (
        f.STATIONID.astype(object).fillna(f.DUID.map(roster.station)).fillna(f.DUID)
    )
    f["region"] = f.REGIONID.astype(object)
    raw = f.FUEL_SOURCE.astype(object).fillna("").str.lower()
    code = f.station.str.upper() + " " + f.DUID.str.upper()
    hint = f.DUID.map(roster.fuel).fillna("")

    def has(pattern):
        return raw.str.contains(pattern, regex=True)

    def matches(pattern):
        return code.str.contains(pattern, regex=True)

    gas = has("gas|ccgt|ocgt") | hint.eq("gas")
    f["fuel"] = np.select(
        [
            has("pump")
            | matches("WIVENHOE|SHOALHAV|TUMUT3|KIDSPHES|W/HOE|SHPUMP|SHGEN|SNOWYP"),
            has("battery|storage|bess")
            | hint.eq("battery")
            | f.DISPATCHTYPE.eq("BIDIRECTIONAL")
            | matches("BESS"),
            has("brown|lignite") | hint.eq("brown_coal"),
            has("coal") | hint.eq("black_coal"),
            has("wind") | hint.eq("wind") | matches("WF[0-9]"),
            has("solar|photovoltaic") | hint.eq("solar") | matches("SF[0-9]"),
            has("hydro|water") | hint.eq("hydro"),
            gas
            & (
                has("ccgt|combined")
                | matches("CCGT|TALWA1|SWAN_E|DDPS1|SITHE|YABULU|OSBORNE")
            ),
            gas & (has("steam") | matches("NEWPORT|TORRIS|TORRB")),
            gas
            & (
                has("ocgt|open cycle")
                | matches(
                    "BRAEMAR|COLONGRA|OAKEY|URANQ|MORTLK|TALWB|AGLSOM|JEER|VPGS|HUNTER"
                )
            ),
            gas,
        ],
        [
            "pumped_hydro",
            "bess_bdu",
            "brown_coal",
            "black_coal",
            "wind",
            "utility_solar",
            "hydro",
            "gas_ccgt",
            "gas_steam",
            "gas_ocgt",
            "gas",
        ],
        default="other",
    )
    return f.drop(columns=["SOURCE_ID"], errors="ignore").sort_values("START_DATE")


def dated_units(rows, details):
    rows = rows.copy()
    rows["DUID"] = rows.DUID.astype(str)
    rows["interval_start"] = rows[TIME] - pd.Timedelta(minutes=5)
    f = pd.merge_asof(
        rows.sort_values("interval_start"),
        details,
        by="DUID",
        left_on="interval_start",
        right_on="START_DATE",
    )
    expired = f.END_DATE.notna() & f.interval_start.ge(f.END_DATE)
    f.loc[expired, details.columns.difference(["DUID"])] = np.nan
    return f


def energy_gen(frame):
    f = frame.loc[frame.BIDTYPE.eq("ENERGY")].copy()
    f["DIRECTION"] = f.DIRECTION.astype(object).fillna("GEN").replace("", "GEN")
    return f[f.DIRECTION.eq("GEN")]


def join_offers(day, period):
    """The effective _D tables can have different OFFERDATE after intraday rebids."""
    d = energy_gen(day)
    d["trading_date"] = d[TIME].dt.normalize()
    d = d.drop_duplicates(DAY + PRICES).drop_duplicates(DAY, keep=False)
    p = (
        energy_gen(period)
        .drop(columns=[TIME])
        .rename(columns={"INTERVAL_DATETIME": TIME})
    )
    p["trading_date"] = trading_date(p[TIME])
    if p.duplicated(UNIT).any():
        raise ValueError("Duplicate native generation offer")
    extra = ["ENTRYTYPE", "REBID_EVENT_TIME", "REBIDEXPLANATION"]
    f = p.merge(
        d[DAY + PRICES + extra],
        on=DAY,
        how="left",
        suffixes=("", "_day"),
        validate="m:1",
    )
    for col in extra:
        if col + "_day" in f:
            f[col] = f[col].astype(object).fillna(f.pop(col + "_day").astype(object))
    return f


def rrn_ladders(f):
    tlf = f.TRANSMISSIONLOSSFACTOR
    missing = ~tlf.gt(0)
    if missing.any():
        logging.warning("Using TLF 1.0 for %d generation records", missing.sum())
    lf = tlf.mask(missing, 1) * f.DISTRIBUTIONLOSSFACTOR.where(
        f.DISTRIBUTIONLOSSFACTOR.gt(0), 1
    )
    prices = f[PRICES].to_numpy(float) / lf.to_numpy()[:, None]
    raw = f[VOLUMES].fillna(0).to_numpy(float).clip(min=0)
    order = np.argsort(prices, kind="stable", axis=1)
    prices = np.take_along_axis(prices, order, axis=1)
    raw = np.take_along_axis(raw, order, axis=1)
    raw[~np.isfinite(prices)] = 0
    capacity = f[["MAXAVAIL", "AVAILABILITY"]].min(axis=1).clip(lower=0).to_numpy(float)
    capacity = np.where(np.isnan(capacity), raw.sum(axis=1), capacity)
    cumulative = np.minimum(raw.cumsum(axis=1), capacity[:, None])
    mw = np.diff(cumulative, axis=1, prepend=0.0)
    return prices, mw, order + 1


def dispatchable_ladders(units, prices, mw):
    """Remove uncleared in-merit MW from the non-VRE stack only.

    The input ladder already respects unit availability and is in RRN price
    order. The adjustment is a dispatch proxy, not a constraint diagnosis.
    """
    cheap = prices < units.RRP.to_numpy(float)[:, None] - 1.0
    cleared = units.TOTALCLEARED.to_numpy(float).clip(min=0)
    cumulative = np.where(cheap, mw, 0).cumsum(axis=1)
    capped = np.fmin(cumulative, cleared[:, None])
    effective = np.where(cheap, np.diff(capped, axis=1, prepend=0.0), mw)
    return effective, cumulative[:, -1] - capped[:, -1]
