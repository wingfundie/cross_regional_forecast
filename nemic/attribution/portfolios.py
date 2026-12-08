"""Portfolio positions, revealed cover, constraint co-ownership and position-flow relation (step 5)."""
import numpy as np
import pandas as pd

from nemic.attribution.common import DIRECTIONS, GENTAILERS, HEDGE_CASES, ROOT

MASS_MARKET_FRACTION = 0.45
CANDIDATES = 5
LOW_PRICE = 50.0
COAL = ("brown_coal", "black_coal")
PEAKERS = ("gas", "hydro")
ATLAS = ROOT / "reports/constraint_pressure_atlas_v2/evidence"
# Atlas link -> (constraint data folder, direction limited by the upper bound, by the lower bound).
LINKS = {"VNI": ("constraint_vni_2y", "VICNSW", "NSWVIC"), "QNI": ("constraint_qni_2y", "NSWQLD", "QLDNSW"),
         "Heywood": ("constraint_vsa_2y", "VICSA", "SAVIC"), "Basslink": ("constraint_basslink_2y", "TASVIC", "VICTAS")}


def financial_year(ts):
    start = ts.dt.year - (ts.dt.month < 7)
    return start.astype(str) + "-" + ((start + 1) % 100).astype(str).str.zfill(2)


def nearest_shares(retail, wanted):
    """Small-customer share from the nearest published financial year. A portfolio absent from a covered region
    has no retail book there (share 0); a region with no published shares stays missing."""
    r = retail.assign(fy=retail.period.str[:4].astype(int))
    w = wanted.assign(fy=wanted.period.str[:4].astype(int))
    x = w.merge(r[["portfolio", "region", "fy", "small_customer_share", "period"]].rename(
        columns={"fy": "share_fy", "period": "retail_share_period"}), on=["portfolio", "region"], how="left")
    x = x.assign(gap=(x.share_fy - x.fy).abs()).sort_values(["gap", "share_fy"])
    x = x.drop_duplicates(["portfolio", "region", "period"]).drop(columns=["fy", "share_fy", "gap"])
    covered = x.region.isin(set(retail.region))
    x.loc[covered & x.small_customer_share.isna(), "small_customer_share"] = 0.0
    return x


def hourly_positions(units, hours, retail, prices_hourly):
    """Portfolio-region-hour MW by fuel, retail load and net position under each hedge case.

    Rows cover every region-hour of each portfolio with a retail book there, plus every hour with units, so a retailer
    without local generation still carries its load."""
    avail = units.pivot_table(index=["portfolio", "region", "hour_start"], columns="fuel", values="available_mw",
                              aggfunc="sum", fill_value=0.0, observed=True)
    cleared = units.pivot_table(index=["portfolio", "region", "hour_start"], columns="fuel", values="net_mw",
                                aggfunc="sum", fill_value=0.0, observed=True)
    fuels = sorted(set(avail.columns) | set(cleared.columns))
    gen = avail.reindex(columns=fuels, fill_value=0.0).add_prefix("available_").join(
        cleared.reindex(columns=fuels, fill_value=0.0).add_prefix("cleared_"), how="outer").reset_index()
    gen[["portfolio", "region"]] = gen[["portfolio", "region"]].astype(str)
    h = hours[["region", "hour_start", "day", "block", "demand_mw"]].assign(
        region=lambda x: x.region.astype(str), period=lambda x: financial_year(x.hour_start))
    books = nearest_shares(retail, retail[["portfolio", "region"]].drop_duplicates().merge(
        h[["region", "period"]].drop_duplicates(), on="region"))
    books = books[books.small_customer_share > 0].merge(h[["region", "period", "hour_start"]], on=["region", "period"])
    keys = ["portfolio", "region", "hour_start"]
    p = gen.merge(books[keys], on=keys, how="outer")
    fuel_cols = [c for c in p.columns if c.startswith(("available_", "cleared_"))]
    p[fuel_cols] = p[fuel_cols].fillna(0.0)
    p = p.merge(h.drop(columns="period"), on=["region", "hour_start"], how="left")
    p["period"] = financial_year(p.hour_start)
    p = p.merge(nearest_shares(retail, p[["portfolio", "region", "period"]].drop_duplicates()),
                on=["portfolio", "region", "period"], how="left")
    p["retail_load_mw"] = p.small_customer_share * p.demand_mw * MASS_MARKET_FRACTION
    p["available_mw"] = p[[c for c in p.columns if c.startswith("available_") and c != "available_mw"]].sum(axis=1)
    p["cleared_mw"] = p[[c for c in p.columns if c.startswith("cleared_") and c != "cleared_mw"]].sum(axis=1)
    coal = sum(p.get(f"available_{f}", 0.0) for f in COAL)
    peak = sum(p.get(f"available_{f}", 0.0) for f in PEAKERS)
    for case, (swap, cap) in HEDGE_CASES.items():
        p[f"swaps_{case}_mw"] = swap * coal
        p[f"caps_{case}_mw"] = cap * peak
        p[f"net_{case}_mw"] = p.available_mw - p.retail_load_mw - p[f"swaps_{case}_mw"] - p[f"caps_{case}_mw"]
    p = p.merge(prices_hourly, on=["region", "hour_start"], how="left")
    p["quarter"] = p.hour_start.dt.to_period("Q").astype(str)
    return p


def portfolio_positions(p):
    keys = ["portfolio", "region", "quarter", "block"]
    cols = [c for c in p.columns if c.startswith(("available_", "cleared_", "swaps_", "caps_", "net_"))] + [
        "retail_load_mw", "small_customer_share"]
    g = p.groupby(keys)
    out = g[cols].mean()
    out["hours"] = g.size()
    return out.reset_index()


def revealed_cover(p):
    """Cleared MW in hours with regional price below A$50, divided by retail load in those hours."""
    low = p[p.price < LOW_PRICE]
    g = low.groupby(["portfolio", "region", "quarter"])
    out = pd.DataFrame({"low_price_hours": g.size(), "cleared_mw": g.cleared_mw.mean(),
                        "retail_load_mw": g.retail_load_mw.mean()})
    out["revealed_cover"] = out.cleared_mw / out.retail_load_mw.replace(0, np.nan)
    out["all_hours"] = p.groupby(["portfolio", "region", "quarter"]).size()
    return out.reset_index()


def _features(folder):
    files = sorted((ROOT / "data" / folder / "months").glob("*/constraint_features_5min.parquet"))
    cols = ["time", "upper_constraint", "lower_constraint"]
    return pd.concat([pd.read_parquet(f, columns=cols) for f in files], ignore_index=True).drop_duplicates("time")


def _sensitivities(folder, genconids):
    files = sorted((ROOT / "data" / folder / "months").glob("*/unit_sensitivities.parquet"))
    x = pd.concat([pd.read_parquet(f, columns=["GENCONID", "DUID", "sensitivity"]) for f in files], ignore_index=True)
    return x[x.GENCONID.isin(genconids)].groupby(["GENCONID", "DUID"]).sensitivity.mean().reset_index()


def constraint_coownership(interval_cash, registry):
    """Top energy-band and cap-band leading constraint per direction by residue, with portfolio shares.

    When the top constraint has no generator terms (FCAS or interconnector-only), the next constraints by
    residue are added until one with generator terms is found, so every direction-band has an owned family.
    interval_cash: five-minute frame indexed by interval end with `<DIR>_cash` and `<DIR>_cap` (bool) columns.
    """
    atlas = pd.read_csv(ATLAS / "constraint_economic_influence.csv").drop_duplicates(["CONSTRAINTID", "direction", "link"])
    duids = pd.read_csv(ATLAS / "duid_economic_influence.csv")
    reg = registry.sort_values("valid_from").drop_duplicates("DUID", keep="last").set_index("DUID")
    rows = []
    for link, (folder, up, down) in LINKS.items():
        f = _features(folder).set_index("time")
        f = f[f.index.isin(interval_cash.index)]
        candidates = []
        for side, d in (("upper", up), ("lower", down)):
            x = pd.DataFrame({"constraint": f[f"{side}_constraint"], "cash": interval_cash.loc[f.index, f"{d}_cash"],
                              "band": np.where(interval_cash.loc[f.index, f"{d}_cap"], "cap", "energy")})
            rent = x.groupby(["band", "constraint"]).cash.sum()
            total = x.groupby("band").cash.sum()
            for band in ("energy", "cap"):
                if band not in rent.index.get_level_values(0):
                    continue
                top = rent[band].sort_values(ascending=False).head(CANDIDATES)
                candidates.append([{"link": link, "direction": d, "band": band, "rank": i + 1, "constraint": cid,
                                    "residue_aud": value, "band_residue_aud": total[band],
                                    "residue_share": value / total[band] if total[band] else np.nan,
                                    "window": f"{f.index.min():%Y-%m-%d} to {f.index.max():%Y-%m-%d}"}
                                   for i, (cid, value) in enumerate(top.items())])
        sens = _sensitivities(folder, [c["constraint"] for group in candidates for c in group])
        sens = sens.join(reg[["portfolio", "registered_mw"]], on="DUID")
        sens["portfolio"] = sens.portfolio.fillna("Other")
        sens["weight"] = sens.sensitivity.abs() * sens.registered_mw.fillna(0.0)
        for group in candidates:
            for c in group:
                fam = atlas[(atlas.CONSTRAINTID == c["constraint"]) & (atlas.link == link)].family
                c["atlas_family"] = fam.iloc[0] if len(fam) else "not in atlas top list"
                s = sens[sens.GENCONID == c["constraint"]].groupby("portfolio").weight.sum()
                if s.sum() <= 0:
                    rows.append({**c, "level": "constraint", "weighting": "no generator terms on the left-hand side",
                                 "portfolio": "none", "weight": 0.0, "share": np.nan})
                    continue
                for portfolio, w in s[s > 0].items():
                    rows.append({**c, "level": "constraint", "weighting": "|coefficient| x registered MW",
                                 "portfolio": portfolio, "weight": w, "share": w / s.sum()})
                break
        lk = duids[duids.link == link].join(reg.portfolio, on="DUID")
        lk["portfolio"] = lk.portfolio.fillna("Other")
        s = lk.groupby("portfolio").rent_weighted_aud.sum()
        for d in (up, down):
            for portfolio, w in s.items():
                rows.append({"link": link, "direction": d, "level": "link", "weighting": "atlas rent-weighted MW",
                             "portfolio": portfolio, "weight": w, "share": w / s.sum()})
    lead = ["level", "link", "direction", "band", "rank", "constraint", "atlas_family", "weighting", "portfolio", "share"]
    out = pd.DataFrame(rows)
    return out[lead + [c for c in out.columns if c not in lead]]


def position_flow_relation(p, pb):
    """Destination gentailer net position (base case) in terciles within season-block, against flow outcomes."""
    gent = p[p.portfolio.isin(GENTAILERS)].groupby(["region", "hour_start", "day", "block"]).net_base_mw.sum()
    dayblock = gent.groupby(["region", "day", "block"]).mean().rename("dest_gentailer_net_mw").reset_index()
    x = pb.assign(dest_region=pb.direction.map(lambda d: DIRECTIONS[d][3]), season=pb.day.dt.quarter)
    x = x.merge(dayblock, left_on=["dest_region", "day", "block"], right_on=["region", "day", "block"], how="inner")
    x["position_tercile"] = x.groupby(["direction", "season", "block"]).dest_gentailer_net_mw.transform(
        lambda s: pd.qcut(s.rank(method="first"), 3, labels=["short", "middle", "long"]) if len(s) >= 3 else "middle")
    g = x.groupby(["direction", "block", "position_tercile"], observed=True)
    out = pd.DataFrame({"day_blocks": g.size(), "mean_dest_gentailer_net_mw": g.dest_gentailer_net_mw.mean(),
                        "counter_natural_share": g.relation.apply(lambda r: (r == "counter-natural").mean()),
                        "consistent_share": g.relation.apply(lambda r: (r == "consistent").mean()),
                        "mean_cap_cash_aud": g.cap_cash_aud.mean(), "mean_energy_cash_aud": g.energy_cash_aud.mean(),
                        "mean_capcap_spread": g.capcap_spread.mean(), "mean_cap_separation_frequency": g.cap_frequency.mean(),
                        "share_2022": g.day.apply(lambda d: (d.dt.year == 2022).mean()),
                        "share_2024_on": g.day.apply(lambda d: (d.dt.year >= 2024).mean())})
    return out.reset_index()
