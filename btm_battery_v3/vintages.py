"""Versioned, coherent NEM interval-ending input books.

A run has one value matrix [delivery, region] and one provenance record. A
missing cell invalidates the entire requested path for that run. Historical
release assumptions are deliberately inaccessible to the measured mode.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .storage import NEM, REGIONS, hash_file, read, save

CONTRACT = "btm-inputs/3.0"
HOUR = pd.Timedelta(hours=1)
STEP = HOUR / 2
FIVE = pd.Timedelta(minutes=5)
# Stored times are all fixed UTC+10 without a timezone. Preserve the original
# bulletin / raw HTTP fields in the immutable source inventory and run index.
MAX_AGE_HOURS = {"pd": 2.0, "pv": 2.0, "demand": 2.0, "weather": 60.0}
PRODUCTS = tuple(MAX_AGE_HOURS)
UNITS = {"pd": "AUD/MWh", "pv": "MW", "demand": "MW", "weather": "degC"}
MEASURED = "measured_receipt"
ARCHIVE = "archive_proxy"


def nem_time(value):
    timestamp = pd.Timestamp(value)
    if pd.isna(timestamp):
        raise ValueError("A timestamp is required")
    if timestamp.tzinfo is not None:
        timestamp = timestamp.tz_convert(NEM).tz_localize(None)
    return timestamp


def check_grid(index, start, end, step=STEP, *, description="requested interval grid"):
    a, b = nem_time(start), nem_time(end)
    if a.floor(step) != a or b.floor(step) != b or a > b:
        raise ValueError(f"Off-grid or inverted endpoints in {description}")
    expected = pd.date_range(a, b, freq=step)
    actual = pd.DatetimeIndex(index)
    if not actual.equals(expected):
        missing = expected.difference(actual)
        raise ValueError(
            f"Incomplete, duplicated or unordered {description}. Expected {len(expected)}, "
            f"got {len(actual)}. First missing {list(missing[:2])}"
        )
    return expected


def half_hours(frame, columns):
    """Only aggregate complete native five-minute observations for one region."""
    if not len(frame):
        raise ValueError("No five-minute observations")
    t = pd.DatetimeIndex(frame.index)
    if t[0].minute % 30 != 5 or t[-1].minute % 30 != 0:
        raise ValueError("A half-hour must contain all six interval ends")
    check_grid(t, t[0], t[-1], FIVE)
    q = frame[columns]
    if not np.isfinite(q.to_numpy(dtype=float)).all():
        raise ValueError("Non-finite five-minute value")
    g = q.groupby(t.ceil(STEP))
    if not (g.size() == 6).all():
        raise ValueError("Missing native observations")
    return g.mean()


@dataclass
class Selection:
    """A common set of decisions across all regions. Missing paths are explicit."""

    origins: pd.DatetimeIndex
    values: np.ndarray
    index: pd.DataFrame
    regime: str

    @property
    def ok(self):
        return self.index["run_id"].notna().to_numpy()


@dataclass
class Book:
    product: str
    index: pd.DataFrame
    paths: np.ndarray

    def __post_init__(self):
        if self.product not in PRODUCTS:
            raise ValueError(f"Unknown product {self.product}")
        self.index = self.index.reset_index(drop=True).copy()
        self.paths = np.asarray(self.paths, dtype=np.float64)
        if (
            self.paths.ndim != 3
            or self.paths.shape[::2] != (len(self.index), len(REGIONS))
            or not self.paths.shape[1]
        ):
            raise ValueError("Run, delivery or region axis mismatch")
        needed = [
            "product",
            "source",
            "run_id",
            "issued",
            "receipt",
            "proxy_ready",
            "first_end",
            "sha256",
            "member_hash",
            "version",
            "raw_issue",
        ]
        if not set(needed) <= set(self.index) or self.index[needed].isna().any().any():
            raise ValueError("Incomplete run provenance")
        if not self.index["product"].eq(self.product).all():
            raise ValueError("Mixed products")
        for col in ["sha256", "member_hash"]:
            if not self.index[col].str.fullmatch(r"[0-9a-f]{64}").all():
                raise ValueError(f"Missing content hash in {col}")
        for col in ["source", "run_id", "version", "raw_issue"]:
            if self.index[col].astype(str).str.strip().eq("").any():
                raise ValueError(f"Blank {col}")
        for col in ["issued", "receipt", "proxy_ready", "first_end"]:
            values = pd.to_datetime(self.index[col], format="mixed")
            if values.dt.tz is not None:
                values = values.dt.tz_convert(NEM).dt.tz_localize(None)
            if values.isna().any():
                raise ValueError("Missing run time")
            self.index[col] = values.astype("datetime64[ns]")
        if not self.index.first_end.dt.floor(STEP).equals(self.index.first_end):
            raise ValueError("Off-grid delivery")
        if np.isinf(self.paths).any() or (
            self.product == "pv" and (self.paths < 0).any()
        ):
            raise ValueError("Invalid source value")
        if self.product == "weather" and ((self.paths < -60) | (self.paths > 65)).any():
            raise ValueError("Temperature is outside the supported Celsius range")
        self.index["units"] = UNITS[self.product]

    def select(self, origins, steps=12, *, mode=MEASURED, strict=True, first_offset=1):
        """Select one newest eligible complete run per product, never a mosaic.

        'first_offset=1' means the first target ends 30 minutes after origin.
        'first_offset=0' is only used to reconstruct the state just before
        delivery if an observation has not been published yet.
        """
        if mode not in (MEASURED, ARCHIVE):
            raise ValueError("Explicit availability regime required")
        if not isinstance(steps, int) or steps < 1 or first_offset not in (0, 1):
            raise ValueError("Invalid forecast horizon")
        t = pd.DatetimeIndex([nem_time(a) for a in origins])
        if not len(t) or t.has_duplicates or not t.equals(t.floor(STEP)):
            raise ValueError("Distinct half-hour decisions are required")
        q = self.index
        picked = np.full(len(t), -1, dtype=int)
        offsets = np.zeros(len(t), dtype=int)
        # Most recent issue first. Revisions with equal issue prefer later receipts.
        ready = "receipt" if mode == MEASURED else "proxy_ready"
        order = q.sort_values(
            ["issued", ready, "run_id", "member_hash"], kind="stable"
        ).index.to_numpy()
        times = q.issued.to_numpy("datetime64[ns]").view("i8")[order]
        starts = q.first_end.to_numpy("datetime64[ns]").view("i8")[order]
        released = q[ready].to_numpy("datetime64[ns]").view("i8")[order]
        dec = t.to_numpy("datetime64[ns]").view("i8")
        right = np.searchsorted(times, dec, side="right")
        left = np.searchsorted(
            times, dec - int(MAX_AGE_HOURS[self.product] * HOUR.value), side="left"
        )
        complete = np.isfinite(self.paths).all(axis=2)
        for i, origin in enumerate(dec):
            for j in range(right[i] - 1, left[i] - 1, -1):
                if released[j] > origin:
                    continue
                a = int((origin - starts[j]) // STEP.value) + first_offset
                if a < 0 or a + steps > self.paths.shape[1]:
                    continue
                k = order[j]
                if complete[k, a : a + steps].all():
                    picked[i], offsets[i] = k, a
                    break
        valid = picked >= 0
        if strict and not valid.all():
            raise ValueError(
                f"{self.product}: no coherent {mode} run for {sum(~valid)} origins beginning {t[~valid][0]}"
            )
        vals = np.full((len(t), steps, len(REGIONS)), np.nan)
        vals[valid] = self.paths[
            picked[valid, None], offsets[valid, None] + np.arange(steps)
        ]
        idx = q.reindex(picked).reset_index(drop=True)
        idx["origin"] = t
        idx["eligible_at"] = idx[["issued", ready]].max(axis=1)
        idx["age_minutes"] = (idx.origin - idx.issued).dt.total_seconds() / 60
        idx["decision_mode"] = mode
        idx["first_delivery"] = t + first_offset * STEP
        idx["last_delivery"] = t + (first_offset + steps - 1) * STEP
        return Selection(t, vals, idx, mode)

    def write(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        m = folder / "runs.parquet"
        p = folder / "paths.npy"
        self.index.to_parquet(m, compression="zstd", index=False)
        np.save(p, self.paths, allow_pickle=False)
        save(
            folder / "book.json",
            dict(
                contract=CONTRACT,
                product=self.product,
                regions=REGIONS,
                runs=hash_file(m),
                paths=hash_file(p),
                count=len(self.index),
            ),
        )

    @classmethod
    def load(cls, folder):
        folder = Path(folder)
        meta = read(folder / "book.json")
        m = folder / "runs.parquet"
        p = folder / "paths.npy"
        if (
            meta["contract"] != CONTRACT
            or tuple(meta["regions"]) != REGIONS
            or hash_file(m) != meta["runs"]
            or hash_file(p) != meta["paths"]
        ):
            raise ValueError(f"Damaged or incompatible input cache {folder}")
        return cls(meta["product"], pd.read_parquet(m), np.load(p, allow_pickle=False))


def decisions(books, origins, steps=12, *, mode=MEASURED, strict=True):
    if set(books) != set(PRODUCTS) or any(books[k].product != k for k in books):
        raise ValueError("All four matching product books are required")
    result = {
        k: books[k].select(origins, steps, mode=mode, strict=strict) for k in PRODUCTS
    }
    return result
