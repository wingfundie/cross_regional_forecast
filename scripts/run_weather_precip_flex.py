"""Run isolated weather precipitation flexibility study stages."""

import argparse
from datetime import date
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nemic.experiments import weather_precip_flex as study

STAGES = {
    "ingest": ("ingest", "run"),
    "events": ("events", "run"),
    "flex": ("flex_model", "run"),
    "fragility": ("fragility_model", "run"),
    "nem": ("nem_bridge", "main"),
    "report": ("report", "run"),
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage",
        required=True,
        choices=[*STAGES, "all", "refresh", "train_bundle", "forecast", "refresh_and_forecast",
                 "performance_report"],
    )
    parser.add_argument("--end-date", type=date.fromisoformat)
    panels = parser.add_mutually_exclusive_group()
    panels.add_argument("--skip-panels", action="store_true")
    panels.add_argument("--force-panels", action="store_true")
    parser.add_argument("--bundle-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--horizon-days", type=int, choices=range(1, 8), default=7)
    parser.add_argument("--no-ensemble", action="store_true")
    parser.add_argument("--report-dir", type=Path, help="Override the report destination")
    args = parser.parse_args(argv)
    # The performance edition also needs a frozen forward run, outside the historical pipeline.
    if args.stage == "performance_report":
        return study.performance_report.run(**({"output": args.report_dir} if args.report_dir else {}))
    combined = args.stage == "refresh_and_forecast"
    if combined or args.stage == "refresh":
        study.refresh.run(args.end_date, not args.skip_panels, force_panels=args.force_panels)
    if combined or args.stage == "train_bundle":
        study.bundle.run(args.bundle_dir or study.bundle.DEFAULT)
    if combined or args.stage == "forecast":
        study.forward.run(
            args.horizon_days,
            args.bundle_dir or study.bundle.DEFAULT,
            args.output_dir or study.forward.DEFAULT,
            ensemble=not args.no_ensemble,
        )
    if args.stage not in STAGES and args.stage != "all":
        return
    for name in STAGES if args.stage == "all" else [args.stage]:
        module, entry = STAGES[name]
        run = getattr(getattr(study, module), entry)
        if name == "report" and args.report_dir is not None:
            run(output=args.report_dir)
        else:
            run()


if __name__ == "__main__":
    main()
