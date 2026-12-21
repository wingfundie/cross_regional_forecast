"""One-shot BTM v3 commands. All model artifacts and live captures stay local."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .storage import DEFAULT, REGIONS, read


def add_scenario(p):
    p.add_argument(
        "--scenario",
        type=Path,
        help="JSON object of overrides for the documented Scenario fields",
    )


def cli():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--root", type=Path, default=DEFAULT, help="Local research data root"
    )
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser(
        "status", help="Show the local stage ledger, including owner and last progress"
    )
    for name, description in (
        ("freeze", "Verify the frozen v2 baseline and source checksums"),
        (
            "acquire",
            "Acquire only the configured archive sources and preserve receipts",
        ),
        ("parse", "Verify, parse and select available annual forecast vintages"),
        (
            "walkforward",
            "Create the annual physical forecast paths on common historical origins",
        ),
        ("evaluate", "Estimate and score the demand corrections and risk gates"),
        (
            "diagnostics",
            "Check physical balance, study cohorts, price episodes and five-minute alignment",
        ),
        (
            "sensitivities",
            "Stress the price path, fleet, site assumptions and reserve policy",
        ),
        (
            "report",
            "Rebuild Markdown, offline HTML and compact evidence from validated results",
        ),
        ("verify", "Recheck source, output and research report integrity"),
        (
            "backtest",
            "Run the four research stages after parsing, reusing validated caches",
        ),
    ):
        sub.add_parser(name, help=description)
    for command in ("capture", "forecast", "issue"):
        q = sub.add_parser(
            command,
            help={
                "capture": "Capture one measured snapshot with state history",
                "forecast": "Forecast a captured snapshot without downloading new data",
                "issue": "Capture and issue a full six-hour forecast in one invocation",
            }[command],
        )
        if command != "forecast":
            q.add_argument("--refresh-stock", action="store_true")
        else:
            q.add_argument(
                "--snapshot",
                help="Snapshot ID or file. Default is the latest measured snapshot",
            )
        if command != "capture":
            add_scenario(q)
            q.add_argument(
                "--stock-completion",
                action="store_true",
                help="Apply one age-zero revision sensitivity",
            )
            q.add_argument(
                "--shadow",
                action="store_true",
                help="Also score frozen challenger coefficients, never replace demand",
            )
    q = sub.add_parser(
        "show", help="Read one regional slice of an existing fixed forecast"
    )
    q.add_argument("issue_id")
    q.add_argument("region", choices=REGIONS)
    q.add_argument("--first", type=int, default=1)
    q.add_argument("--last", type=int, default=12)
    q = sub.add_parser(
        "simulate", help="Run a fixed-anchor conditional replay of observed history"
    )
    q.add_argument("region", choices=REGIONS)
    q.add_argument("start")
    q.add_argument("end")
    q.add_argument(
        "--mode", choices=("single", "passive", "tariff", "vpp"), default="passive"
    )
    q.add_argument("--resolution", choices=("5min", "30min"), default="30min")
    q.add_argument("--lag-days", type=int, default=0)
    q.add_argument(
        "--output", type=Path, help="Write all diagnostic columns to this new CSV"
    )
    add_scenario(q)
    q = sub.add_parser(
        "score", help="Match immutable forward issues to available demand outcomes"
    )
    q.add_argument(
        "--fetch",
        action="store_true",
        help="Retrieve only due AEMO ACTUAL_HH bulletins",
    )
    q.add_argument(
        "--inputs",
        action="store_true",
        help="Also check price events and rooftop PV against subsequent AEMO releases",
    )
    q = sub.add_parser(
        "telemetry", help="Compare prior on-time issues to an independent aggregate CSV"
    )
    q.add_argument("csv", type=Path)
    return p.parse_args()


def main():
    a = cli()
    cmd = a.command
    root = a.root.resolve()
    if cmd == "status":
        from .jobs import last_event

        for path in sorted((root / "jobs").glob("*/events.jsonl")):
            print(json.dumps(last_event(path), ensure_ascii=True))
    elif cmd in ("freeze", "acquire"):
        from .acquire import acquire, freeze

        if cmd == "freeze":
            v = freeze(root)
            print(
                root / "frozen_v2.json", v["received"], len(v["inputs"]), "input hashes"
            )
        else:
            acquire(root)
    elif cmd == "parse":
        from .archive import prime, matrix

        prime(root)
        matrix(root)
        print((root / "coverage/input_coverage.csv").read_text())
    elif cmd in ("walkforward", "evaluate", "diagnostics", "sensitivities", "backtest"):
        if cmd in ("walkforward", "backtest"):
            from .walkforward import run

            print(run(root))
        if cmd in ("evaluate", "backtest"):
            from .evaluate import calculate

            print(calculate(root))
        if cmd in ("diagnostics", "backtest"):
            from .diagnostics import run

            print(run(root))
        if cmd in ("sensitivities", "backtest"):
            from .sensitivities import run

            print(run(root))
    elif cmd == "show":
        from .prospective import forecast_slice

        table = forecast_slice(
            root / "forecasts" / Path(a.issue_id).name, a.region, a.first, a.last
        )
        print(
            table[
                [
                    "origin",
                    "delivery_end",
                    "lead",
                    "demand_mw",
                    "passive_demand_reduction_mw",
                    "tariff_demand_reduction_mw",
                    "vpp_demand_reduction_mw",
                    "vpp_soc_frac",
                ]
            ].to_string(index=False)
        )
    elif cmd == "telemetry":
        from .telemetry import run

        print(run(root, a.csv))
    elif cmd == "score":
        from .prospective import compare

        folder = compare(root, online=a.fetch, inputs=a.inputs)
        print(folder)
        print((folder / "forward.csv").read_text())
        if a.inputs:
            print("Input coverage and errors", folder / "input_scores.csv")
    elif cmd in ("capture", "issue", "forecast", "simulate"):
        from .fleet import Scenario

        if cmd in ("capture", "issue"):
            from .capture import capture

            snapshot = capture(root, refresh_stock=a.refresh_stock)
            print(snapshot, flush=True)
            if cmd == "capture":
                return
        scenario = Scenario(**(read(a.scenario) if a.scenario else {}))
        if cmd == "simulate":
            from .engine import simulation

            out = simulation(
                a.region,
                a.start,
                a.end,
                mode=a.mode,
                resolution=a.resolution,
                scenario=scenario,
                lag_days=a.lag_days,
            )
            if a.output:
                a.output.parent.mkdir(exist_ok=True, parents=True)
                out.to_csv(a.output, mode="x")
                print(a.output)
            else:
                print(
                    out[
                        [
                            "net_mw",
                            "demand_reduction_mw",
                            "soc_frac",
                            "balance_residual_mwh",
                        ]
                    ].to_string()
                )
            return
        from .live import issue

        path = issue(
            root,
            a.snapshot if cmd == "forecast" else snapshot,
            scenario=scenario,
            completion=a.stock_completion,
        )
        print(path, flush=True)
        print(
            (
                "Prospective"
                if read(path / "manifest.json")["prospective"]
                else "Replay only"
            ),
            flush=True,
        )
        if a.shadow:
            from .prospective import attach

            shadow = attach(root, path)
            print(
                shadow,
                (
                    "Prospective"
                    if read(shadow / "manifest.json")["prospective"]
                    else "Replay only"
                ),
            )
    elif cmd == "report":
        from .report import build

        print(build(root))
    elif cmd == "verify":
        from .verify import verify_all

        print(verify_all(root))


if __name__ == "__main__":
    main()
