"""Run the isolated Q4 overnight study from the repository checkout."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from overnight_q4_2026.ingest import run_ingest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", required=True, choices=("ingest", "analyze", "report", "all")
    )
    stage = parser.parse_args(argv).stage
    if stage in ("ingest", "all"):
        summary = run_ingest()
        print(
            f"Wrote {len(summary['tables'])} tables. Partial last morning = {summary['tail']['partial']}"
        )
    if stage in ("analyze", "all"):
        from overnight_q4_2026.pipeline import run_analysis

        summary = run_analysis()
        print(
            f"Wrote {summary['night_rows']} region-nights and "
            f"{len(summary['deep_dives'])} deep dives."
        )
    if stage in ("report", "all"):
        from overnight_q4_2026.report import build_report

        manifest = build_report()
        print(
            f"Wrote {len(manifest['files'])} report and evidence files. "
            f"Combined storage = {manifest['total_mb']:.2f} MB."
        )


if __name__ == "__main__":
    main()
