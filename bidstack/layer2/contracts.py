"""Shared interfaces. Dataframes use decoded MW, fixed NEM time and interval starts."""

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable
import numpy as np
import pandas as pd
from bidstack.ingest.transform import KNOT_COLS, VRE_REGIME_COLS
from bidstack.config import CONFIG_DIR, DIURNAL_BLOCKS, BLOCK_COMPLETENESS_MIN_FRAC

Q_COLS = list(KNOT_COLS)
CURVE_COLS = ["maxavail_mw", "offered_mw", *Q_COLS]
ID_COLS = [
    "path_id",
    "calendar_date",
    "block_id",
    "region_id",
    "reporting_bucket",
    "cohort_tier",
    "fuel",
    "model_entity",
]
BLOCK_COLS = ID_COLS + CURVE_COLS
NEM = "Etc/GMT-10"


def nem_time(value):
    """Represent a timestamp as naive fixed NEM clock time."""
    t = pd.Timestamp(value)
    return t if t.tz is None else t.tz_convert(NEM).tz_localize(None)


def nem_series(values):
    ts = pd.to_datetime(values)
    local = ts if ts.dt.tz is None else ts.dt.tz_convert(NEM).dt.tz_localize(None)
    return local.astype("datetime64[ns]")


def decode_panel(df):
    out = df.copy()
    for c in (*CURVE_COLS, *VRE_REGIME_COLS):
        if c not in out and c + "_u16" in out:
            out[c] = out[c + "_u16"].astype(float) * 0.5
    return out


def block_panel(hourly_df, vre_lgc_hourly=None):
    """Decode adjacent partitions together. Weight surviving hours by native counts.

    Compact tables have already discarded hours with <11 intervals. Never
    reconstruct a missing hour, even if that loses an otherwise valid block.
    """
    h = decode_panel(hourly_df)
    join = ["model_entity", "hour_start"]
    if h.duplicated(join).any() or not h.intervals.between(11, 12).all():
        raise ValueError("duplicate or incomplete hourly rows")
    h["calendar_date"] = nem_series(h.hour_start).dt.normalize()
    h["path_id"] = 0
    cols = CURVE_COLS.copy()
    if vre_lgc_hourly is not None:
        h = h.merge(
            vre_lgc_hourly[join + list(VRE_REGIME_COLS)],
            on=join,
            how="left",
            validate="1:1",
        )
        if (
            h.loc[h.fuel.isin(["wind", "solar"]), list(VRE_REGIME_COLS)]
            .isna()
            .any()
            .any()
        ):
            raise ValueError("missing VRE regime observations")
        cols.extend(VRE_REGIME_COLS)
    incremental_mw(h)
    h[cols] = h[cols].mul(h.intervals, axis=0)
    grouped = h.groupby(ID_COLS, observed=True)
    total = grouped[cols + ["intervals"]].sum(min_count=1).reset_index()
    total[cols] = total[cols].div(total.intervals, axis=0)
    expected = total.block_id.map({b: n for b, _, _, n in DIURNAL_BLOCKS})
    if expected.isna().any() or (total.intervals > expected).any():
        raise ValueError("invalid block coverage")
    total["partial_flag"] = total.intervals < expected
    out = total[total.intervals >= expected * BLOCK_COMPLETENESS_MIN_FRAC].copy()
    roster = pd.read_csv(CONFIG_DIR / "station_roster.csv")
    # A station may have several DUIDs. Do not assign an owner to residual pools.
    for key in ["portfolio_resolved", "station", "participant_id"]:
        meta = roster[["model_entity", key]].drop_duplicates()
        unique = meta[~meta.model_entity.duplicated(keep=False)].set_index(
            "model_entity"
        )[key]
        out[key] = out.model_entity.map(unique)
    out["portfolio_resolved"] = out.portfolio_resolved.fillna(out.model_entity)
    return out.reset_index(drop=True)


def incremental_mw(df):
    v = df[[*Q_COLS, "offered_mw", "maxavail_mw"]].to_numpy(float)
    diff = np.diff(v, axis=1, prepend=0.0)
    if not np.isfinite(diff).all() or (diff < -1e-7).any():
        raise ValueError("invalid RRN stack or availability")
    return np.maximum(diff[:, :11], 0)


def normalize(weights):
    w = np.maximum(np.asarray(weights, float), 0)
    if w.shape[-1] != 11 or not np.isfinite(w).all():
        raise ValueError("expected 11 finite tranche weights")
    total = w.sum(axis=-1, keepdims=True)
    # A degenerate median gets the unobserved high-price tail, never free energy.
    return np.where(total > 0, w / np.where(total > 0, total, 1), np.eye(11)[-1])


def weights_to_cumulative_curves(avail_mw, offered_frac, tranche_weights_11):
    """Return (offered_mw, cumulative_mw[...,10]), broadcasting over rows."""
    a = np.asarray(avail_mw, float)
    f = np.asarray(offered_frac, float)
    if not np.isfinite(a).all() or (a < 0).any() or not np.isfinite(f).all():
        raise ValueError("invalid availability or offer fraction")
    w = normalize(tranche_weights_11)
    offered, _ = np.broadcast_arrays(a * f.clip(0, 1), w[..., 0])
    return offered, np.minimum(1, w.cumsum(axis=-1)[..., :10]) * offered[..., None]


@dataclass
class BlockStackForecast:
    df: pd.DataFrame
    model_name: str
    metadata: dict = field(default_factory=dict)


@dataclass
class HourlyStackForecast:
    hourly_df: pd.DataFrame
    evening_hh_df: pd.DataFrame
    reconciliation_audit: dict = field(default_factory=dict)


@runtime_checkable
class BidStackModel(Protocol):
    def fit(self, train_panel, context): ...
    def predict(self, scenario_block_inputs, context) -> BlockStackForecast: ...
