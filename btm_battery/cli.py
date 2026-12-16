from __future__ import annotations

import argparse
import json
import pandas as pd

from btm_battery.api import estimate_btm, get_demand_response_curve
from btm_battery.types import NEM_REGIONS, PRESET_SCENARIOS


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m btm_battery",
        description="NEM Behind-the-Meter (BTM) Battery Fleet Charge/Discharge Estimator (v2)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_est = sub.add_parser("estimate", help="Estimate interval charge/discharge MW and fleet SoC")
    p_est.add_argument("--region", required=True, choices=NEM_REGIONS)
    p_est.add_argument("--start", required=True, help="Start timestamp (NEM UTC+10), e.g. '2026-10-12 00:00'")
    p_est.add_argument("--end", required=True, help="End timestamp (NEM UTC+10), e.g. '2026-10-12 23:55'")
    p_est.add_argument("--scenario", default="baseline", choices=sorted(PRESET_SCENARIOS.keys()))
    p_est.add_argument("--resolution", default="30min", choices=["30min", "5min"])
    p_est.add_argument("--model", default=None, choices=["m1_rule", "m2_issue_time_mpc", "m2_optim", "m3_stat", "m4_hybrid"])
    p_est.add_argument("--incremental-dr", action="store_true", help="Include matched $80/MWh counterfactual incremental DR & rebound")
    p_est.add_argument("--out", default=None, help="Optional CSV or Parquet output path")
    p_est.add_argument("--data-dir", default="data/btm_battery")

    p_dr = sub.add_parser("dr-curve", help="Print simulator-unified DR curve E[MW | price, hour, SoC, temp]")
    p_dr.add_argument("--region", required=True, choices=NEM_REGIONS)
    p_dr.add_argument("--hour", type=int, default=18)
    p_dr.add_argument("--temp", type=float, default=38.0)
    p_dr.add_argument("--soc", type=float, default=0.50)
    p_dr.add_argument("--month", default=None, help="YYYY-MM (defaults to latest month)")
    p_dr.add_argument("--data-dir", default="data/btm_battery")

    p_fl = sub.add_parser("fleet", help="Show reconciled month-end fleet capacity by region")
    p_fl.add_argument("--region", default="ALL")
    p_fl.add_argument("--month", default="2026-11")
    p_fl.add_argument("--data-dir", default="data/btm_battery")

    args = parser.parse_args(argv)

    if args.cmd == "estimate":
        res = estimate_btm(
            region=args.region,
            start=args.start,
            end=args.end,
            scenario=args.scenario,
            resolution=args.resolution,
            model=args.model,
            include_incremental_dr=args.incremental_dr,
            data_dir=args.data_dir,
        )
        print(f"Model: {res.model_name} | Region: {res.region} | Scenario: {res.scenario} | Resolution: {res.resolution}")
        print(json.dumps(res.summary, indent=2))
        iv = res.intervals
        cols = ["time", "rrp", "demand", "charge_mw", "discharge_mw", "net_mw_low", "net_mw_central", "net_mw_high", "passive_net_mw", "vpp_net_mw", "soc_frac_central"]
        if "incremental_dr_mw" in iv.columns:
            cols.insert(-1, "incremental_dr_mw")
        print("\nPeak 8 discharge intervals:")
        print(iv.sort_values("net_mw", ascending=False)[cols].head(8).to_string(index=False))
        if args.out:
            if args.out.endswith(".parquet"):
                iv.to_parquet(args.out, index=False)
            else:
                iv.to_csv(args.out, index=False)
            print(f"\nWrote {len(iv)} intervals to {args.out}")
        return 0

    if args.cmd == "dr-curve":
        df = get_demand_response_curve(args.region, month=args.month, data_dir=args.data_dir)
        sub_df = df[(df["hour"] == args.hour) & (df["temp_c"] == args.temp) & (df["soc_frac"] == args.soc)]
        print(sub_df.to_string(index=False))
        return 0

    if args.cmd == "fleet":
        fl = pd.read_parquet(f"{args.data_dir}/fleet/monthly_fleet_by_region.parquet")
        sub_fl = fl[fl["month"] == pd.Timestamp(args.month + "-01")]
        if args.region.upper() != "ALL":
            sub_fl = sub_fl[sub_fl["region"] == args.region.upper()]
        cols = ["region", "month_end", "era", "cum_units", "mwh_p10", "mwh_p50", "mwh_p90", "mw_p10", "mw_p50", "mw_p90", "pe_ratio", "vpp_share_p50"]
        print(sub_fl[cols].to_string(index=False))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
