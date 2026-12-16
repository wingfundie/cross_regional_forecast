"""End-to-end reproducible runner for the NEM BTM Battery Fleet Model (v2).

Runs all data downloads, fleet reconciliation, market panel assembly, LOR notice extraction,
AEMO predispatch vintage retrieval, chronological validation & MPC replay, fresh CLI proof,
offline HTML report build, and regression tests in deterministic order.
"""
from __future__ import annotations

import argparse
import subprocess
import sys


STAGES = [
    ("1_fetch_cer_fleet", [sys.executable, "btm_battery/scripts/fetch_fleet_data.py"]),
    ("2_reconcile_fleet", [sys.executable, "-m", "btm_battery.fleet"]),
    ("3_build_market", [sys.executable, "-m", "btm_battery.scripts.build_market_data"]),
    ("4_fetch_lor", [sys.executable, "-m", "btm_battery.scripts.fetch_lor_notices"]),
    ("5_fetch_predispatch", [sys.executable, "-m", "btm_battery.scripts.fetch_predispatch_vintages"]),
    ("6_validate_and_mpc", [sys.executable, "-m", "btm_battery.validation"]),
    ("7_cli_proof", [
        sys.executable, "-m", "btm_battery", "estimate",
        "--region", "NSW1", "--start", "2026-10-12 00:00", "--end", "2026-10-12 23:55",
        "--resolution", "5min", "--scenario", "baseline", "--incremental-dr",
        "--out", "data/btm_battery/models/cli_proof_nsw1_20261012_5min.csv",
    ]),
    ("8_build_report", [sys.executable, "-m", "btm_battery.report"]),
    ("9_pytest", [sys.executable, "-m", "pytest", "-q", "tests/test_btm_battery.py"]),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run all NEM BTM battery pipeline stages end to end.")
    parser.add_argument("--from-stage", type=int, default=1, help="Stage number (1..9) to resume from.")
    args = parser.parse_args()

    for idx, (name, cmd) in enumerate(STAGES, start=1):
        if idx < args.from_stage:
            continue
        print(f"\n=== STAGE {idx}/{len(STAGES)}: {name} ===")
        if name == "7_cli_proof":
            res = subprocess.run(cmd, capture_output=True, text=True, check=True)
            print(res.stdout)
            with open("data/btm_battery/models/fresh_cli_proof.txt", "w", encoding="utf-8") as f:
                f.write(res.stdout)
        else:
            subprocess.run(cmd, check=True)
    print("\nAll requested stages completed cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
