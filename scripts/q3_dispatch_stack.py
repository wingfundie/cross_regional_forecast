"""Build incremental signed energy stacks around each physical dispatch state."""

from q3_dispatch_inputs import CACHE, PER, DAY, LOAD, DU, BANDS, PRICES, KEY, download, pl
import pandas as pd
import numpy as np

DETAIL_URL = "https://nemweb.com.au/Data_Archive/Wholesale_Electricity/MMSDM/2026/MMSDM_2026_09/MMSDM_Historical_Data_SQLLoader/DATA/PUBLIC_ARCHIVE%23DUDETAIL%23FILE01%23202609010000.zip"
STOR = ["MAXSTORAGECAPACITY", "STORAGEIMPORTEFFICIENCYFACTOR", "STORAGEEXPORTEFFICIENCYFACTOR"]
T0 = pd.Timestamp("2026-07-01 04:00")
GRID = pd.date_range(T0 + pd.Timedelta(minutes=5), periods=26496, freq="5min")


def storage():
    f = CACHE / "DUDETAIL.zip"
    if not f.exists():
        f.write_bytes(download(DETAIL_URL, False))
    d = pd.read_csv(f, skiprows=1, encoding="cp1252", low_memory=False)
    d = (
        d[d.DISPATCHTYPE == "BIDIRECTIONAL"]
        .sort_values(["EFFECTIVEDATE", "VERSIONNO"])
        .drop_duplicates(["DUID", "EFFECTIVEDATE"], keep="last")
    )
    return pl.from_pandas(d[["DUID", "EFFECTIVEDATE"] + STOR]).sort("EFFECTIVEDATE")


def scan(table, m):
    return pl.scan_parquet(CACHE / f"{table}_2026{m:02}.parquet")


def units(m, flex):
    start, end = f"2026/{m:02}/01 04:00:00", f"2026/{m+1:02}/01 04:00:00"
    details = (
        scan(DU, m)
        .filter(
            (pl.col("START_DATE") < end)
            & (pl.col("END_DATE") > start)
            & pl.col("SCHEDULE_TYPE").is_in(["SCHEDULED", "SEMI-SCHEDULED"] if flex else ["SCHEDULED"])
            & pl.col("DISPATCHTYPE").is_in(["GENERATOR", "BIDIRECTIONAL"])
        )
        .collect()
    )
    ids = details["DUID"].unique().to_list()
    state = pl.concat(
        [
            scan(LOAD, k).filter(
                pl.col("DUID").is_in(ids)
                & (pl.col("SETTLEMENTDATE") > start)
                & (pl.col("SETTLEMENTDATE") <= end)
            )
            for k in [m, m + 1]
        ]
    ).collect()
    state = (
        state.rename({"SETTLEMENTDATE": "time"})
        .sort(["time", "DUID", "INTERVENTION", "RUNNO", "LASTCHANGED"])
        .unique(["time", "DUID"], keep="last", maintain_order=True)
    )
    state = state.join_asof(
        details.sort("START_DATE"),
        left_on="time",
        right_on="START_DATE",
        by="DUID",
        allow_exact_matches=False,
        check_sortedness=False,
    )
    state = state.filter(pl.col("time") <= pl.col("END_DATE"))
    state = state.join_asof(
        storage(),
        left_on="time",
        right_on="EFFECTIVEDATE",
        by="DUID",
        allow_exact_matches=False,
        check_sortedness=False,
    )
    price = (
        scan(DAY, m)
        .filter(pl.col("DUID").is_in(ids))
        .select(KEY[:4] + PRICES + ["MINIMUMLOAD"])
        .collect()
    )
    bid = scan(PER, m).filter(pl.col("DUID").is_in(ids)).collect()
    bid = bid.join(price, on=KEY[:4], how="left", validate="m:1").rename({"INTERVAL_DATETIME": "time"})
    assert not bid["PRICEBAND1"].null_count()
    fields = BANDS + PRICES + ["MAXAVAIL", "FIXEDLOAD", "MINIMUMLOAD"]
    for side in ["GEN", "LOAD"]:
        part = bid.filter(pl.col("DIRECTION") == side).select(["time", "DUID"] + fields)
        if side == "LOAD":
            part = part.rename({f: "L" + f for f in fields})
        state = state.join(part, on=["time", "DUID"], how="left", validate="1:1", maintain_order="left")
    print(m, len(state), "no gen bid", state["MAXAVAIL"].null_count(), flush=True)
    return state


def stacks(m, flex):
    tag = "flex" if flex else "fixed"
    state = units(m, flex)
    times = pd.DatetimeIndex(pd.to_datetime(state["time"].to_numpy(), format="%Y/%m/%d %H:%M:%S"))
    ix = GRID.get_indexer(times)
    assert ix.min() >= 0 and np.all(np.diff(ix) >= 0)

    def col(name, fill=0):
        return state[name].cast(pl.Float64, strict=False).fill_null(float(fill)).to_numpy()

    def ids(name):
        return state[name].to_numpy()

    nsw = ids("REGIONID") == "NSW1"
    bdu = ids("DISPATCHTYPE") == "BIDIRECTIONAL"
    fast = ids("STARTTYPE") == "FAST"
    t = col("TOTALCLEARED")
    init = col("INITIALMW")

    def reserve(side):
        return col(side + "REG") + np.maximum.reduce(
            [col(side + k) for k in ("1SEC", "6SEC", "60SEC", "5MIN")]
        )

    minload = np.where(fast, col("MINIMUMLOAD"), 0.0)
    top = np.minimum(col("AVAILABILITY"), col("MAXAVAIL"))
    bottom = np.where(bdu, -np.minimum(col("MIN_AVAILABILITY"), col("LMAXAVAIL")), minload)
    e = col("INITIAL_ENERGY_STORAGE", np.nan)
    cap = col(STOR[0], np.nan)
    top = np.where(bdu, np.minimum(top, e * 12 * col(STOR[2], np.nan)), top)
    bottom = np.where(bdu, np.maximum(bottom, -(cap - e) * 12 / col(STOR[1], np.nan)), bottom)
    semi = ids("SCHEDULE_TYPE") == "SEMI-SCHEDULED"
    lower = np.maximum(bottom + reserve("LOWER"), init - col("RAMPDOWNRATE") / 12)
    upper = np.minimum(top - reserve("RAISE"), init + col("RAMPUPRATE") / 12)
    upper = np.where(semi, np.minimum(t, upper), upper)
    lo = np.minimum(lower, t)
    hi = np.maximum(upper, t)
    admissible = (
        (lower <= t + 0.01) & (upper >= t - 0.01) & (col("FIXEDLOAD") == 0) & (col("LFIXEDLOAD") == 0)
    )
    online = bdu | ((t > 0.01) & ((~fast) | (np.isin(col("DISPATCHMODE"), [0, 3]))))
    live = admissible & online & (hi - lo > 1e-5)
    tl = col("TRANSMISSIONLOSSFACTOR", np.nan)
    dl = col("DISTRIBUTIONLOSSFACTOR", np.nan)
    tl2 = col("SECONDARY_TLF", np.nan)
    gf = np.where(bdu & np.isfinite(tl2), tl2, tl) * dl
    lf = tl * dl
    quantities = {}
    prices = {}
    for side, prefix, factor in [("G", "", gf), ("L", "L", lf)]:
        q = np.column_stack([col(prefix + c) for c in BANDS])
        p = np.column_stack([col(prefix + c) for c in PRICES]) / factor[:, None]
        assert (q >= 0).all()
        # A charging bid consumes its highest-valued MW first.
        ii = np.argsort(p if side == "G" else -p, axis=1, kind="stable")
        quantities[side] = np.take_along_axis(q, ii, axis=1)
        prices[side] = np.take_along_axis(p, ii, axis=1)
    hi = np.minimum(hi, quantities["G"].sum(axis=1))
    lo = np.maximum(lo, -quantities["L"].sum(axis=1))
    live &= (lo <= t + 1e-5) & (hi >= t - 1e-5) & np.isfinite(gf) & np.isfinite(lf)
    low_gen = np.min(np.where(quantities["G"] > 0, prices["G"], np.inf), axis=1)
    high_load = np.max(np.where(quantities["L"] > 0, prices["L"], -np.inf), axis=1)
    crossed = (low_gen < high_load) & (lo < 0) & (hi > 0) & live
    # A nonconvex bid retains its observed mode. An idle crossed unit stays idle.
    lo = np.where(crossed & (t >= 0), 0, lo)
    hi = np.where(crossed & (t <= 0), 0, hi)
    hi = np.where(live, hi, t)
    lo = np.where(live, lo, t)
    dur = hi - lo
    pieces = []
    delivered = np.zeros(len(t))
    for side in ("G", "L"):
        q = quantities[side]
        p = prices[side]
        lower_bound, u = (lo, hi) if side == "G" else (-hi, -lo)
        stops = q.cumsum(axis=1)
        q = np.maximum(0, np.minimum(stops, u[:, None]) - np.maximum(stops - q, lower_bound[:, None]))
        delivered += q.sum(axis=1)
        i, j = np.nonzero(q > 1e-9)
        pieces.append(pd.DataFrame(dict(i=ix[i], nsw=nsw[i], bdu=bdu[i], price=p[i, j], amount=q[i, j])))
    assert np.max(np.abs(delivered - dur)) < 1e-4
    blocks = pd.concat(pieces, ignore_index=True)
    assert np.isfinite(blocks.price).all()
    blocks.to_parquet(CACHE / f"{tag}_blocks{m}.parquet", index=False)
    info = pd.DataFrame(
        dict(
            i=ix,
            nsw=nsw,
            target=t,
            floor=lo,
            max_mw=hi,
            battery_floor=np.where(bdu, lo, 0),
            variable=dur > 1e-5,
            variable_bdu=bdu & (dur > 1e-5),
            crossed=crossed,
            exception=online & ~admissible,
            missing_bid=state["MAXAVAIL"].is_null().to_numpy(),
        )
    )
    info = info.groupby(["i", "nsw"]).sum().unstack()
    info.columns = [("n_" if k else "q_") + field for field, k in info.columns]
    info.to_parquet(CACHE / f"{tag}_balance{m}.parquet")
    print(m, len(blocks), info.mean().round(2).to_dict(), flush=True)


if __name__ == "__main__":
    import sys

    for tag in sys.argv[1:] or ["fixed", "flex"]:
        assert tag in ("fixed", "flex")
        for m in (7, 8, 9):
            stacks(m, tag == "flex")
