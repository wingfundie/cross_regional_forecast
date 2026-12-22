"""Compact _D offer parser (2024-08 onward) using the verified 4-key join.

Fixes the 56.1% silent miss bug documented in local_exports/bidstack_design/ideas/README.md:
BIDPEROFFER_D and BIDDAYOFFER_D carry different OFFERDATE values after intraday rebids.
Matching on (DUID, SETTLEMENTDATE, BIDTYPE, DIRECTION) with a uniqueness check on
BIDDAYOFFER_D recovers 100% of unit-intervals while keeping day_offerdate & per_offerdate
explicitly separated.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
import polars as pl

from bidstack.config import DIURNAL_BLOCKS, NEM_REGIONS, HALF_HOUR_MIN_INTERVALS, HOUR_MIN_INTERVALS
from bidstack.ingest.dudetail_mlf import CORRECTED, LEGACY, attach_loss_factors, check_loss_factor_basis
from bidstack.ingest.transform import (
    BAND_COLS,
    KNOT_COLS,
    PRICE_COLS,
    VRE_REGIME_COLS,
    ladder_curves,
    load_ladder_curves,
    evaluate_block_completeness,
    pack_uint16_mw,
    unpack_uint16_mw,
    verify_additive_rollups,
    verify_monotone_and_ceiling,
)

COMPACT_JOIN_KEYS: tuple[str, ...] = ("DUID", "SETTLEMENTDATE", "BIDTYPE", "DIRECTION")


@dataclass
class CompactMonthResult:
    entity_hourly_gen: pd.DataFrame
    entity_evening_hh_gen: pd.DataFrame
    vre_lgc_hourly: pd.DataFrame
    load_hourly: pd.DataFrame
    flagship_10band_daily: pd.DataFrame
    flagship_10band_changes: pd.DataFrame
    audit: dict[str, Any]
    bdu_ladders: pd.DataFrame | None = None
    bdu_changes: pd.DataFrame | None = None
    unit_daily_activity: pd.DataFrame | None = None



KEYS = list(COMPACT_JOIN_KEYS)
META = ["region_id", "reporting_bucket", "cohort_tier", "fuel", "is_vre_pool"]
MW = ["maxavail_mw", "offered_mw", *KNOT_COLS, "tail_gt_300_mw", "unoffered_mw"]
VOLS = ["MAXAVAIL", *BAND_COLS]


def _normalise(frame, bidtype):
    f = frame if isinstance(frame, pl.DataFrame) else pl.from_pandas(frame)
    def clean(c):
        return pl.col(c).cast(pl.String).str.strip_chars()

    keys = ["DUID", "BIDTYPE", "DIRECTION"]
    if not all(c in f and f.schema[c] == pl.Categorical for c in keys):
        direction = clean("DIRECTION").str.to_uppercase() if "DIRECTION" in f else pl.lit("GEN")
        f = f.with_columns(
            clean("DUID").alias("DUID"),
            clean("BIDTYPE").str.to_uppercase().alias("BIDTYPE"),
            direction.fill_null("GEN").replace("", "GEN").alias("DIRECTION"),
        ).with_columns(pl.col(keys).cast(pl.Categorical))
    f = f.filter(pl.col("BIDTYPE") == bidtype)
    dates = []
    for c in ("SETTLEMENTDATE", "INTERVAL_DATETIME", "OFFERDATE"):
        if c in f:
            x = pl.col(c)
            if f.schema[c] == pl.String:
                x = x.str.to_datetime(strict=True, cache=True)
            dates.append((x.cast(pl.Date) if c == "SETTLEMENTDATE" else x.cast(pl.Datetime("us"))).alias(c))
    f = f.with_columns(dates)
    if f["DIRECTION"].null_count() or not f["DIRECTION"].is_in(["GEN", "LOAD"]).all():
        raise ValueError("Invalid energy direction")
    return f


def _indexed_join(day, per, bidtype):
    d = _normalise(day, bidtype)
    p = _normalise(per, bidtype)
    dup = d.select(KEYS).is_duplicated()
    ndup = d.filter(dup).select(KEYS).unique().height
    clean = d.filter(~dup).with_row_index("_day")
    ids = p.select(KEYS).join(clean.select(*KEYS, "_day"), on=KEYS, how="left",
                              validate="m:1", maintain_order="left")["_day"]
    unmatched = ids.null_count()
    n = len(ids)
    if unmatched:
        p = p.filter(ids.is_not_null())
        ids = ids.drop_nulls()
    diffs = 0
    if "OFFERDATE" in p and "OFFERDATE" in clean:
        diffs = int((p["OFFERDATE"] != clean["OFFERDATE"].gather(ids)).sum())
    audit = dict(input_per_rows=n, input_day_rows=d.height, quarantined_multi_ladder_keys=ndup,
                 matched_rows=p.height, unmatched_rows=unmatched,
                 match_rate_pct=round(100 * p.height / max(n, 1), 6),
                 rows_with_different_day_vs_per_offerdate=diffs,
                 legacy_timestamp_join_miss_pct=round(100 * diffs / max(n, 1), 4))
    return clean, p, ids, audit


def join_compact_d_offers(day_df, per_df, *, bidtype="ENERGY"):
    """Materialize the validated join for callers needing the individual rows."""
    d, p, ids, audit = _indexed_join(day_df, per_df, bidtype)
    def rename(f, prefix):
        return f.rename({c: prefix + c.lower() for c in ("OFFERDATE", "VERSIONNO") if c in f})
    day = rename(d.drop(*KEYS, "_day"), "day_")
    return rename(p, "per_").hstack(day[ids]).to_pandas(), audit


def _dated_ladders(d, roster, dud, lgc, *, loss_factor_basis=LEGACY):
    # A trading day spans two calendar dates. Resolve dated metadata at
    # midnight on BOTH sides of the boundary, including the last 00:00-04:00.
    r = roster.copy()
    for key in ("valid_from", "valid_to"):
        r[key] = pd.to_datetime(r[key]).astype("datetime64[ns]")
    a = d.with_columns(pl.col("DUID", "BIDTYPE", "DIRECTION").cast(pl.String)).to_pandas()
    a["SETTLEMENTDATE"] = pd.to_datetime(a.SETTLEMENTDATE).astype("datetime64[ns]")
    a = pd.concat([a.assign(calendar_date=a.SETTLEMENTDATE + pd.Timedelta(days=k))
                   for k in (0, 1)], ignore_index=True)
    a["_id"] = np.arange(len(a))
    a["_asof"] = a.calendar_date
    boundaries = []
    for frame, col in ((r, "valid_from"), (r, "valid_to"), (dud, "start_ts"), (dud, "end_ts")):
        intraday = frame[col].notna() & frame[col].dt.normalize().ne(frame[col])
        if intraday.any():
            if loss_factor_basis == LEGACY:
                raise ValueError("Intraday registration boundary requires interval-level lookup")
            boundaries.append(frame.loc[intraday, ["DUID", col]].rename(columns={col: "_asof"}))
    if boundaries:
        # One additional ladder per DUID/side and intraday registration change.
        # Apply at the first native interval start >= the change, never to the
        # entire trading day. Retain the fast two-calendar-date case otherwise.
        edges = pd.concat(boundaries).drop_duplicates().sort_values("_asof")
        edges["calendar_date"] = edges._asof.dt.normalize()
        extra = a.drop(columns="_asof").merge(edges, on=["DUID", "calendar_date"])
        extra["_base_id"] = extra["_id"]
        extra["_id"] = np.arange(len(a), len(a) + len(extra))
        a = pd.concat([a, extra], ignore_index=True)
    a = pd.merge_asof(a.sort_values("_asof"),
                      r[["DUID", "model_entity", "valid_from", "valid_to"]].sort_values("valid_from"),
                      by="DUID", left_on="_asof", right_on="valid_from")
    expired = a._asof >= a.valid_to
    a["fallback"] = expired & a.valid_to.eq(pd.Timestamp("2026-07-01"))
    a.loc[expired & ~a.fallback, "model_entity"] = None
    a = attach_loss_factors(a, dud, time_col="_asof", loss_factor_basis=loss_factor_basis
                            ).sort_values("_id").reset_index(drop=True)
    a["lgc"] = a.calendar_date.map(lgc.set_index("calendar_date").lgc_spot_interp)
    return a


def extract_change_encoded_10band(joined_gen, flagship_duids):
    """Record both ends of each run so gaps never turn into forward-filled supply."""
    sub = joined_gen.loc[joined_gen.DUID.isin(flagship_duids)].sort_values(["DUID", "interval_start"])
    daily = sub[["DUID", "SETTLEMENTDATE", *PRICE_COLS, "effective_lf"]].drop_duplicates()
    v = sub[["DUID", "interval_start", "SETTLEMENTDATE", *VOLS, "effective_lf"]].reset_index(drop=True)
    changed = v.interval_start.diff().ne(pd.Timedelta(minutes=5))
    for c in ["DUID", "SETTLEMENTDATE", *VOLS, "effective_lf"]:
        changed |= v[c].ne(v[c].shift())
    ends = v.interval_start[changed.shift(-1, fill_value=True)]
    changes = v.loc[changed].assign(interval_count=(
        (ends.to_numpy() - v.interval_start[changed].to_numpy()) / np.timedelta64(5, "m") + 1
    ).astype(np.uint16))
    return daily.reset_index(drop=True), changes.reset_index(drop=True)


def _aggregate(frame, key, time, values, minimum, expected):
    grouped = frame.group_by(key, time).agg(pl.len().alias("intervals"), pl.col(values).mean())
    out = grouped.filter(pl.col("intervals") >= minimum).sort(key, time).to_pandas()
    out["partial_flag"] = out.intervals < expected
    out["calendar_date"] = out[time].dt.normalize()
    out["block_id"] = np.select([out[time].dt.hour < end for _, _, end, _ in DIURNAL_BLOCKS],
                                [name for name, *_ in DIURNAL_BLOCKS], default="")
    return out


def _pack(frame, time, meta):
    frame = frame.join(meta, on="model_entity", validate="m:1")
    verify_monotone_and_ceiling(frame, tol=1e-7)
    audit = verify_additive_rollups(frame, time_col=time, tol_mw=1e-7)
    values = frame[MW].to_numpy()
    raw = pack_uint16_mw(values)
    restored = unpack_uint16_mw(raw).astype(np.float64)
    error = float(np.max(np.abs(restored - values), initial=0))
    if error > 0.25000001:
        raise AssertionError("Packing drift above 0.25 MW")
    frame[MW] = restored
    packed = verify_additive_rollups(frame, time_col=time, tol_mw=0)
    packed["max_quantization_error_mw"] = error
    out = frame.drop(columns=MW)
    out[[c + "_u16" for c in MW]] = raw
    return out, audit, packed


def _transition_rows(a, dud, counts, p, idx, times):
    """Reconcile legacy battery G/L offers on the recorded BDU transition date only.

    The registration archive dates these switchovers at midnight. The compact
    files contain legacy bids until the actual intra-day switchover. Require
    a unique same-station successor and prove no simultaneous nonzero offers.
    """
    log = []
    if "STATIONID" not in dud:
        return log
    candidates = a[(counts > 0) & a.effective_lf.isna()]
    for (uid, date), part in candidates.groupby(["DUID", "calendar_date"]):
        old = dud[(dud.DUID == uid) & (dud.end_ts == date)]
        if len(old) != 1:
            continue
        row = old.iloc[0]
        successors = dud[(dud.STATIONID == row.STATIONID) & (dud.REGIONID == row.REGIONID)
                         & dud.DISPATCHTYPE.eq("BIDIRECTIONAL") & (dud.start_ts <= date)
                         & (dud.end_ts > date)]
        if len(successors) != 1:
            continue
        successor = successors.iloc[0].DUID
        for side, records in part.groupby("DIRECTION"):
            bdu = a[(a.DUID == successor) & (a.calendar_date == date) & (a.DIRECTION == side)
                    & (counts > 0) & a.model_entity.notna()]
            if bdu.empty or bdu.model_entity.nunique() != 1:
                continue
            legacy = np.flatnonzero(np.isin(idx, records.index.to_numpy()))
            new = np.flatnonzero(np.isin(idx, bdu.index.to_numpy()))
            common = np.intersect1d(times[legacy], times[new])
            if len(common):
                overlap = legacy[np.isin(times[legacy], common)]
                if (p["MAXAVAIL"].to_numpy()[overlap] != 0).any():
                    raise ValueError(f"Overlapping BDU capacity {uid}, {successor} on {date}")
            a.loc[records.index, ["REGIONID", "DISPATCHTYPE", "model_entity", "effective_lf"]] = [
                row.REGIONID, row.DISPATCHTYPE, bdu.model_entity.iloc[0],
                row.lf_load if side == "LOAD" else row.lf_gen]
            log.append(dict(legacy=uid, successor=successor, side=side, rows=len(legacy),
                            last=str(times[legacy].max()), first_successor=str(times[new].min()),
                            overlapping_zero_mw=len(common)))
    return log


def _bdu_evidence(a, selected, p, idx, times, counts):
    """Keep both native sides as bounded runs. Gaps and ladder changes end runs."""
    fields = ["DUID", "DIRECTION", "SETTLEMENTDATE", "_asof", "model_entity", "REGIONID",
              "tlf", "secondary_tlf", "dlf", "lf_source", "lf_fallback_reason",
              "effective_lf", *PRICE_COLS]
    ladders = a.loc[selected, fields].rename(columns={"_asof": "effective_from"}).copy()
    ladders["ladder_id"] = ladders.index.astype(np.int32)
    ladders["native_rows"] = counts[selected.to_numpy()]
    ladders.reset_index(drop=True, inplace=True)
    take = np.flatnonzero(selected.to_numpy()[idx])
    if not len(take):
        return ladders, pd.DataFrame(columns=["ladder_id", "interval_start", *VOLS, "interval_count"]), {}
    take = take[np.lexsort((times[take], idx[take]))]
    ids, t = idx[take], times[take]
    volumes = p.select(VOLS)[take].to_numpy(order="c")
    if not np.isfinite(volumes).all():
        raise ValueError("Missing or nonfinite native BDU capacity")
    change = (ids[1:] != ids[:-1]) | (np.diff(t) != np.timedelta64(5, "m"))
    change |= (volumes[1:] != volumes[:-1]).any(axis=1)
    starts = np.flatnonzero(np.r_[True, change])
    changes = pd.DataFrame(volumes[starts], columns=VOLS)
    changes["ladder_id"] = ids[starts]
    changes["interval_start"] = t[starts]
    changes["interval_count"] = np.diff(np.r_[starts, len(t)]).astype(np.uint16)
    if not changes.groupby("ladder_id").interval_count.sum().eq(
            ladders.set_index("ladder_id").native_rows).all():
        raise ValueError("BDU runs do not reconstruct the native grid")

    # With positive MaxAvail the first effective band is the highest LOAD
    # or lowest GEN band with nonzero MW. Inspect the two sides jointly.
    prices = a[list(PRICE_COLS)].to_numpy(float) / a.effective_lf.to_numpy()[:, None]
    side = a.DIRECTION.eq("LOAD").to_numpy()[ids]
    enabled = (volumes[:, 0] > 0) & (volumes[:, 1:] > 0).any(axis=1)
    marginal = np.where(volumes[:, 1:] > 0,
                        prices[ids] * np.where(side, -1, 1)[:, None], np.inf).min(axis=1)
    # Unique integer key for each physical DUID and native time (not rounded).
    uid = pd.factorize(a.DUID)[0][ids]
    slot = (t - t.min()) // np.timedelta64(5, "m")
    key = uid * (slot.max() + 1) + slot
    _, g, l = np.intersect1d(key[~side], key[side], assume_unique=True, return_indices=True)
    gen, load = np.flatnonzero(~side)[g], np.flatnonzero(side)[l]
    both = enabled[gen] & enabled[load]
    spread = marginal[gen[both]] + marginal[load[both]]
    info = dict(duids=sorted(ladders.DUID.unique().tolist()), gen_rows=int((~side).sum()),
                load_rows=int(side.sum()), paired_rows=len(g), unmatched_side_rows=len(t) - 2 * len(g),
                effective_on_both_sides=int(both.sum()), crossing_rows=int((spread < -1e-9).sum()),
                tied_rows=int((np.abs(spread) <= 1e-9).sum()),
                missing_secondary_gen_rows=int(counts[(selected & a.lf_fallback_reason.eq(
                    "missing_secondary_tlf")).to_numpy()].sum()))
    return ladders, changes, info


def process_compact_d_month(day_df, per_df, dudetail_df, roster_df, lgc_daily_df, *,
                            keep_10band_flagship=True, loss_factor_basis=LEGACY,
                            native_batch_days=None, audit_native_keys=False):
    check_loss_factor_basis(loss_factor_basis)
    corrected = loss_factor_basis == CORRECTED
    d, p, ids, join = _indexed_join(day_df, per_df, "ENERGY")
    if not p.height:
        raise ValueError("No matched energy offers")
    meta = roster_df[["model_entity", *META]].drop_duplicates().set_index("model_entity", verify_integrity=True)
    if meta.isna().any().any() or meta.index.hasnans:
        raise ValueError("Incomplete model_entity metadata")
    a = _dated_ladders(d, roster_df, dudetail_df, lgc_daily_df, loss_factor_basis=loss_factor_basis)
    t = p["INTERVAL_DATETIME"].to_numpy() - np.timedelta64(5, "m")
    offset = (t - p["SETTLEMENTDATE"].to_numpy()).astype("timedelta64[us]").astype(np.int64)
    if (offset % 300_000_000).any():
        raise ValueError("Off-grid 5-minute offers")
    slot = (offset // 300_000_000).astype(np.int32)
    if slot.min() < 48 or slot.max() >= 336:
        raise ValueError("Offer outside trading date")
    idx = ids.to_numpy().astype(np.int32)
    positions = np.bincount(idx * 288 + slot - 48, minlength=d.height * 288)
    if positions.max() > 1:
        raise ValueError("Duplicate native DUID/direction interval")
    if audit_native_keys:
        keys = d.select(KEYS).with_columns(pl.all().cast(pl.String)).write_csv()
        digest = hashlib.sha256(keys.encode("utf-8"))
        digest.update(np.packbits(positions.astype(bool)))
        join["native_key_sha256"] = digest.hexdigest()
    idx += (slot >= 288).astype(np.int32) * d.height
    del offset, slot, ids, positions
    if "_base_id" in a:
        # Descending time ensures a later slice wins over every earlier edge.
        for i, row in a[a._base_id.notna()].sort_values("_asof", ascending=False).iterrows():
            idx[(idx == row["_base_id"]) & (t >= row["_asof"].to_datetime64())] = i
    counts = np.bincount(idx, minlength=len(a))
    # Q3 is a read-only schema sandbox. ERBESS2 was registered after
    # the frozen Stage A roster. Require the exact dated BDU identity.
    post = (a.DUID.eq("ERB02") & a.REGIONID.eq("NSW1") & a.DISPATCHTYPE.eq("BIDIRECTIONAL")
            & a.calendar_date.ge("2026-08-11") & a.model_entity.isna())
    if post.any():
        if "NSW1__POOL_battery" not in meta.index:
            raise ValueError("No residual NSW battery pool for ERB02")
        a.loc[post, "model_entity"] = "NSW1__POOL_battery"
    transitions = _transition_rows(a, dudetail_df, counts, p, idx, t)
    active = counts > 0
    load = a.DIRECTION.eq("LOAD")
    # Demand response units are registered LOADs bidding in the GEN direction.
    # DG_ records are regional dummy generators. Neither is physical supply.
    dr = ~load & a.DISPATCHTYPE.eq("LOAD")
    dummy = ~load & a.DUID.isin(["DG_" + region for region in NEM_REGIONS])
    missing = ~load & ~dr & ~dummy & a.model_entity.isna()
    no_lf = ~dr & ~dummy & ~missing & a.effective_lf.isna()
    ok = active & ~dr & ~dummy & ~missing & ~no_lf
    gen = ok & ~load
    vre = a.model_entity.isin(meta.index[meta.is_vre_pool])
    if a.loc[gen & vre, "lgc"].isna().any():
        raise ValueError("Missing VRE daily LGC")
    def duids(mask):
        return sorted(a.loc[active & mask, "DUID"].unique().tolist())
    def rows(mask):
        return int(counts[np.asarray(mask)].sum())
    if corrected:
        peak_offered = np.zeros(len(a))
    def native(select, key, names):
        small = a.loc[select]
        prices, factors = small[list(PRICE_COLS)].to_numpy(float), small.effective_lf.to_numpy()
        lgc = small.lgc.fillna(0).to_numpy()
        labels, entities = pd.factorize(small[key])
        codes = np.cumsum(select.to_numpy(), dtype=np.int32) - 1
        def part(take):
            code = codes[idx[take]]
            vols = p.select(VOLS)[take].fill_null(0).to_numpy(order="c")
            if not np.isfinite(vols).all():
                raise ValueError("Nonfinite band volumes")
            if corrected and key == "REGIONID":
                curves = load_ladder_curves(prices, factors, code, vols)
            else:
                curves = ladder_curves(prices, factors, lgc, code, vols)
                if corrected:
                    np.maximum.at(peak_offered, idx[take], curves[1])
            values = {name: curves[i] for i, name in enumerate(names)}
            frame = pl.DataFrame({"entity": labels[code].astype(np.int32), "interval_start": t[take], **values})
            return frame.group_by("entity", "interval_start").agg(pl.col(names).sum())
        if native_batch_days:
            # All units in a native interval must stay in the same batch.
            batch = (small.calendar_date - small.calendar_date.min()).dt.days // native_batch_days
            groups = np.full(len(a), -1, dtype=np.int32)
            groups[select.to_numpy()] = batch.to_numpy()
            groups = groups[idx]
            grouped = pl.concat([part(np.flatnonzero(groups == b)) for b in sorted(batch.unique())])
        else:
            grouped = part(np.flatnonzero(select.to_numpy()[idx]))
        return grouped.with_columns(
            pl.Series(key, entities.to_numpy()).gather(grouped["entity"]),
            pl.col("interval_start").dt.truncate("1h").alias("hour_start"),
        ).drop("entity")

    daily, changes = pd.DataFrame(), pd.DataFrame()
    if keep_10band_flagship:
        flag = gen & a.model_entity.isin(meta.index[meta.cohort_tier == "flagship"])
        take = np.flatnonzero(flag.to_numpy()[idx])
        # Sort compact row indices first. Materialize only changed runs, never
        # a million copies of the ten identical daily prices.
        keys = a.loc[flag, ["DUID", "SETTLEMENTDATE", *PRICE_COLS, "effective_lf"]]
        daily = keys.drop_duplicates().sort_values(["DUID", "SETTLEMENTDATE"]).reset_index(drop=True)
        codes = pd.factorize(a.DUID, sort=True)[0]
        take = take[np.lexsort((t[take], codes[idx[take]]))]
        ladder = idx[take]
        fields = ["DUID", "SETTLEMENTDATE", "effective_lf"]
        runs = a[fields].groupby(fields).ngroup().to_numpy()[ladder]
        change = (runs[1:] != runs[:-1]) | (np.diff(t[take]) != np.timedelta64(5, "m"))
        for c in VOLS:
            x = p[c].to_numpy()[take]
            change |= x[1:] != x[:-1]
        starts = np.flatnonzero(np.r_[True, change]) if len(take) else np.array([], dtype=int)
        unit = a[fields].iloc[ladder[starts]].reset_index(drop=True)
        unit["interval_start"] = t[take[starts]]
        unit[VOLS] = p.select(VOLS)[take[starts]].to_pandas()
        unit["interval_count"] = np.diff(np.r_[starts, len(take)]).astype(np.uint16)
        changes = unit[["DUID", "interval_start", "SETTLEMENTDATE", *VOLS, "effective_lf", "interval_count"]]
        del unit, take

    frame = native(gen, "model_entity", [*MW, *VRE_REGIME_COLS])
    hourly = _aggregate(frame, "model_entity", "hour_start", MW, HOUR_MIN_INTERVALS, 12)
    hr, rh, ph = _pack(hourly, "hour_start", meta)
    evening = frame.filter(pl.col("interval_start").dt.hour().is_between(15, 20)).with_columns(
        pl.col("interval_start").dt.truncate("30m").alias("evening_hh_start"))
    hh, re, pe = _pack(_aggregate(evening, "model_entity", "evening_hh_start", MW,
                                   HALF_HOUR_MIN_INTERVALS, 6), "evening_hh_start", meta)
    v = frame.filter(pl.col("model_entity").is_in(meta.index[meta.is_vre_pool].tolist()))
    vhr = _aggregate(v, "model_entity", "hour_start", ["offered_mw", *VRE_REGIME_COLS],
                     HOUR_MIN_INTERVALS, 12).join(meta[["region_id", "fuel"]], on="model_entity")
    np.testing.assert_allclose(vhr[list(VRE_REGIME_COLS)].sum(axis=1), vhr.offered_mw, atol=1e-7)
    blocks = {}
    for name, start, end, expected in DIURNAL_BLOCKS:
        n = frame.filter(pl.col("interval_start").dt.hour().is_between(start, end-1)).group_by(
            "model_entity", pl.col("interval_start").dt.date()).len()["len"].to_pandas()
        valid = evaluate_block_completeness(n, expected)
        blocks[name] = dict(valid=int(valid.valid.sum()), partial=int(valid.partial_flag.sum()),
                            excluded=int((~valid.valid).sum()))
    ld = pd.DataFrame()
    if (ok & load).any():
        loads = native(ok & load, "REGIONID", MW[:12]).rename({"REGIONID": "region_id"})
        ld = _aggregate(loads, "region_id", "hour_start", MW[:12], HOUR_MIN_INTERVALS, 12)
    audit = dict(join=join, bdu_transitions=transitions, post_roster_bdu_duids=duids(post), gen_rows_total=rows(~load), load_rows_total=rows(load),
                 post_registry_fallback_rows=rows(a.fallback), unregistered_gen_rows=rows(missing),
                 unregistered_gen_duids=duids(missing), missing_lf_rows=rows(no_lf),
                 missing_lf_duids=duids(no_lf), demand_response_duids=duids(dr),
                 dummy_generator_duids=duids(dummy), load_only_duids=duids(load & a.model_entity.isna()),
                 regions=sorted(hr.region_id.unique().tolist()), block_completeness=blocks,
                 first_interval_start=str(t.min()), last_interval_start=str(t.max()),
                 native_intervals=int(frame["interval_start"].n_unique()),
                 entity_hourly_rows=len(hr), entity_evening_hh_rows=len(hh), vre_lgc_hourly_rows=len(vhr),
                 load_hourly_rows=len(ld), flagship_10band_daily_rows=len(daily),
                 flagship_10band_change_rows=len(changes), rollup_hourly=rh, rollup_evening_hh=re,
                 rollup_uint16_roundtrip=ph, rollup_evening_uint16=pe)
    result = CompactMonthResult(hr, hh, vhr, ld, daily, changes, audit)
    if corrected:
        audit["loss_factor_basis"] = CORRECTED
        audit["load_curve"] = "RRN price >= knot, descending consumption merit, capped at MaxAvail"
        bdu = ok & a.DISPATCHTYPE.eq("BIDIRECTIONAL")
        result.bdu_ladders, result.bdu_changes, audit["bdu"] = _bdu_evidence(a, bdu, p, idx, t, counts)
        # Observed support for the commissioning prior, never a dispatch label.
        activity = a.loc[gen, ["DUID", "calendar_date"]].copy()
        activity["peak_offered_mw"] = peak_offered[gen.to_numpy()]
        activity["native_rows"] = counts[gen.to_numpy()]
        result.unit_daily_activity = activity.groupby(["DUID", "calendar_date"], as_index=False).agg(
            peak_offered_mw=("peak_offered_mw", "max"), native_rows=("native_rows", "sum"))
    return result

