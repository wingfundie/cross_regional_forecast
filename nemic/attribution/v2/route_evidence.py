"""Comparable solar exposures and five-minute route-quarter observations."""
import pandas as pd

from nemic.attribution.v2 import COVERAGE_MONTHS, DATA_V1_CORRIDORS, EVIDENCE_DIR
from nemic.attribution.v2.binding_repair import repair_month_directional
from nemic.attribution.v2.cross_regional import (
    INLAND_SOLAR_DUIDS, _calipered_block_contrast, build_unified_hourly_panel,
)


def write_route_evidence(panel):
    solar = panel.query("asset == 'Murraylink' and direction == 'VICSA'").copy()
    vic_availability = []
    quarters = []
    for month in COVERAGE_MONTHS:
        units = pd.read_parquet(DATA_V1_CORRIDORS / month / "units.parquet",
                                columns=["region", "DUID", "available_mw", "hour_start"])
        vic = units[units.region.eq("VIC") & units.DUID.isin(INLAND_SOLAR_DUIDS)]
        vic_availability.append(vic.groupby("hour_start").available_mw.sum(min_count=1))
        df = repair_month_directional(month)
        quarter = (df.time - pd.Timedelta(minutes=5)).dt.to_period("Q")
        quarters.append(df.groupby([quarter.rename("quarter"), "asset", "direction"]).agg(
            intervals=("time", "size"), known=("v2_binding", "count"), binding=("v2_binding", "sum"),
            spread_sum=("spread", "sum"), spread_count=("spread", "count"),
            flow_sum=("flow", "sum"), flow_count=("flow", "count"),
            limit_sum=("limit", "sum"), limit_count=("limit", "count")))
    q = pd.concat(quarters).groupby(level=[0, 1, 2]).sum()
    for k in ["spread", "flow", "limit"]:
        q["mean_" + k] = q.pop(k + "_sum") / q.pop(k + "_count")
    q["known_binding_pct"] = 100 * q.binding / q.known
    q.to_csv(EVIDENCE_DIR / "v2_route_quarters.csv")
    solar["victorian_units"] = solar.hour.map(pd.concat(vic_availability))
    rows = []
    for label, col in [("Seven observed units", "nwvic_inland_solar_cluster"),
                       ("Three core units", "nwvic_inland_solar_core3"),
                       ("Five Victorian units", "victorian_units")]:
        solar["drv_origin_solar"] = solar[col]
        for split in ["all", "discovery", "replication"]:
            sample = solar if split == "all" else solar[solar.split.eq(split)]
            result = _calipered_block_contrast(sample, "drv_origin_solar", False)
            rows.append({"exposure": label, "sample": split, **result})
    pd.DataFrame(rows).to_csv(EVIDENCE_DIR / "v2_solar_sensitivity.csv", index=False)


if __name__ == "__main__":
    panel, _ = build_unified_hourly_panel()
    write_route_evidence(panel)
