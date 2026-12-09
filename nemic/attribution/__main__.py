"""Run one stage of the congestion attribution study: python -m nemic.attribution <stage> [args]."""
import importlib
import sys

STAGES = {
    "registry": "nemic.attribution.registry",
    "dispatch": "nemic.attribution.dispatch",
    "setters": "nemic.attribution.price_setter",
    "context": "nemic.attribution.context",
    "analysis": "nemic.attribution.analysis",
    "corridors": "nemic.attribution.corridors",
    "report": "nemic.attribution.report",
    "verify": "nemic.attribution.verify",
    "package": "nemic.attribution.package",
}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in STAGES:
        raise SystemExit(f"usage: python -m nemic.attribution {{{'|'.join(STAGES)}}} [args]")
    return importlib.import_module(STAGES[argv[0]]).main(argv[1:])


if __name__ == "__main__":
    main()
