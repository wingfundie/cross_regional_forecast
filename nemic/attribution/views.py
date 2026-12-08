"""Comparable quarter view (step 4): class values by season and block, and class-frequency quarter values."""
import numpy as np
import pandas as pd

SEASONS = {1: "Q1 summer", 2: "Q2 autumn", 3: "Q3 winter", 4: "Q4 spring"}
METRICS = ("energy_per_unit_aud", "cap_per_unit_aud", "cash_per_unit_aud", "energy_cash_aud", "cap_cash_aud",
           "swap_spread", "clipped_spread", "capcap_spread")
DISTANCE = ("origin_margin_300_mw", "dest_margin_300_mw", "origin_cost_gas", "dest_cost_gas",
            "origin_demand_mw", "dest_demand_mw")
EXAMPLE_DIRECTIONS = ("QLDNSW", "VICNSW")
SHIFT = {"name": "NSW evening gas or cap frequency +50%", "block": "evening", "dest_techs": ("gas", "cap"), "factor": 1.5}


def with_season(pb):
    return pb.assign(season=pb.day.dt.quarter.map(SEASONS),
                     energy_per_unit_aud=pb.energy_cash_aud * pb.unit_proportion,
                     cap_per_unit_aud=pb.cap_cash_aud * pb.unit_proportion)


def representative_days(x):
    """Per class, the day nearest the class centroid by standardised distance on margins, gas cost and demand."""
    z = x[list(DISTANCE)]
    z = (z - z.mean()) / z.std(ddof=0).replace(0, 1)
    z = z.fillna(0.0)
    out = {}
    for cls, idx in x.groupby("joint_class").groups.items():
        zc = z.loc[idx]
        dist = ((zc - zc.mean()) ** 2).sum(axis=1)
        out[cls] = x.loc[dist.idxmin(), "day"].strftime("%Y-%m-%d")
    return out


def state_values(pb):
    """Mean and P10/P50/P90 of day-block values per direction, season, block and joint class."""
    pb = with_season(pb)
    rows = []
    for period, x in (("all", pb), ("ex_2022", pb[~pb.year_2022])):
        for (d, season, block), g in x.groupby(["direction", "season", "block"], observed=True):
            reps = representative_days(g)
            n = g.day.nunique()
            for cls, c in g.groupby("joint_class"):
                row = {"period": period, "direction": d, "season": season, "block": block, "joint_class": cls,
                       "days": len(c), "frequency": len(c) / n, "representative_day": reps[cls]}
                for m in METRICS:
                    q = c[m].quantile([0.1, 0.5, 0.9]).to_numpy()
                    row.update({f"{m}_mean": c[m].mean(), f"{m}_p10": q[0], f"{m}_p50": q[1], f"{m}_p90": q[2]})
                rows.append(row)
    return pd.DataFrame(rows)


def shifted(freq, dest_tech, block):
    """Scale the shifted classes by the view factor and the rest proportionally so frequencies sum to one."""
    if block != SHIFT["block"]:
        return freq
    hit = dest_tech.isin(SHIFT["dest_techs"])
    up = (freq[hit] * SHIFT["factor"]).clip(upper=1.0)
    if up.sum() >= 1.0:
        return pd.concat([up / up.sum(), freq[~hit] * 0.0]).reindex(freq.index)
    rest = freq[~hit]
    rest = rest * (1.0 - up.sum()) / rest.sum() if rest.sum() else rest
    return pd.concat([up, rest]).reindex(freq.index)


def quarter_view_examples(pb):
    """Quarter value per unit = sum over blocks and classes of frequency x mean class value x days in quarter."""
    pb = with_season(pb)
    rows = []
    for d in EXAMPLE_DIRECTIONS:
        x = pb[pb.direction == d]
        for season, s in x.groupby("season"):
            quarters = pd.PeriodIndex(s.quarter.astype(str), freq="Q").unique()
            days = float(np.mean([(q.end_time.normalize() - q.start_time).days + 1 for q in quarters]))
            realised = s.groupby("quarter").cash_per_unit_aud.sum().mean()
            totals = {"historical": 0.0, "shifted": 0.0}
            for block, b in s.groupby("block", observed=True):
                g = b.groupby("joint_class")
                stats = pd.DataFrame({"days": g.size(), "dest_tech": g.dest_marginal_tech.first(),
                                      "mean_energy_per_unit_aud": g.energy_per_unit_aud.mean(),
                                      "mean_cap_per_unit_aud": g.cap_per_unit_aud.mean(),
                                      "mean_cash_per_unit_aud": g.cash_per_unit_aud.mean(),
                                      "mean_swap_spread": g.swap_spread.mean(), "mean_clipped_spread": g.clipped_spread.mean(),
                                      "mean_capcap_spread": g.capcap_spread.mean()})
                stats["historical_frequency"] = stats.days / stats.days.sum()
                stats["shifted_frequency"] = shifted(stats.historical_frequency, stats.dest_tech, block)
                for view in totals:
                    stats[f"{view}_quarter_value_per_unit_aud"] = stats[f"{view}_frequency"] * stats.mean_cash_per_unit_aud * days
                    totals[view] += stats[f"{view}_quarter_value_per_unit_aud"].sum()
                rows.append(stats.reset_index().assign(direction=d, season=season, block=block))
            rows.append(pd.DataFrame([{"direction": d, "season": season, "block": "all", "joint_class": "total",
                                       "historical_quarter_value_per_unit_aud": totals["historical"],
                                       "shifted_quarter_value_per_unit_aud": totals["shifted"],
                                       "realised_mean_quarter_per_unit_aud": realised,
                                       "quarters": len(quarters), "days_in_quarter": days}]))
    out = pd.concat(rows, ignore_index=True)
    out["view"] = SHIFT["name"]
    lead = ["direction", "season", "block", "joint_class", "view"]
    return out[lead + [c for c in out.columns if c not in lead]]
