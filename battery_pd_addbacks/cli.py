"""Command line: ``python -m battery_pd_addbacks run | ingest | verify | status``.

Exit codes are 0 for success, 1 for an expected failure (a ``PipelineError``) and 2 for bad usage.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from .config import CONFIG_PATH, AnalysisBundle, Config, PipelineError, load_config
from .manifest import NAME, PAGE, TEXT, read_manifest, report_files, verify_manifest, write_manifest
from .prose import LintResult, count, lint_report, render_report, span_text

# Each command imports the data and drawing functions it needs when it runs. That keeps ``verify`` and ``--help``
# quick, and lets the tests put stand-ins in place of the data pipeline.


# --- arguments ----------------------------------------------------------------------------------------------

def _day(text: str) -> str:
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date such as 2026-01-31") from None


def _positive(text: str) -> int:
    if not text.isdecimal() or not int(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number above zero")
    return int(text)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m battery_pd_addbacks",
                                     description="Measure battery supply that arrives after each Predispatch run.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    def command(name: str, handler: Callable[[argparse.Namespace], int], text: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, help=text, description=text)
        sub.set_defaults(handler=handler)
        return sub

    run = command("run", _run, "Fetch new days, rebuild the analysis and publish the report.")
    ingest = command("ingest", _ingest, "Fetch and prepare new trading days without building a report.")
    verify = command("verify", _verify, "Check a published report against its manifest.")
    status = command("status", _status, "Show the prepared days and the published report.")
    for sub in (run, ingest, status):
        sub.add_argument("--config", type=Path, metavar="FILE", help="configuration to use instead of the shipped one")
    for sub in (run, ingest):
        sub.add_argument("--workers", type=_positive, metavar="N", help="parallel jobs, by default from the configuration")
    for sub in (run, verify):
        sub.add_argument("--output", type=Path, metavar="DIR", help="report folder, by default from the configuration")
    run.add_argument("--no-ingest", action="store_true", help="use only the days already prepared")
    run.add_argument("--as-of", type=_day, metavar="YYYY-MM-DD", help="last trading day of the window, by default the newest")
    run.add_argument("--window-days", type=_positive, metavar="N", help="trading days in the window")
    run.add_argument("--force-replay", action="store_true", help="replay every day again instead of using the cache")
    run.add_argument("--overwrite-unversioned", action="store_true",
                     help="replace a report folder that this version of the package did not write")
    ingest.add_argument("--through", type=_day, metavar="YYYY-MM-DD", help="last trading day to fetch, by default the newest")
    return parser


def _configure(args: argparse.Namespace) -> Config:
    """The configuration file with the command's overrides applied."""
    try:
        config = load_config(args.config)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise PipelineError(f"cannot read {args.config or CONFIG_PATH}: {type(error).__name__}: {error}") from None
    given = {field: value for field, name in (("workers", "workers"), ("horizon_days", "window_days"))
             if (value := getattr(args, name, None))}
    paths = config.paths
    # Resolve aliases and .. before the contract checks for overlap with the read-only study.
    output = getattr(args, "output", None) or paths.report
    given["paths"] = replace(paths, data=paths.data.resolve(), report=output.resolve(),
                             legacy=paths.legacy.resolve(), labels=paths.labels.resolve())
    return replace(config, **given)


# --- commands -----------------------------------------------------------------------------------------------

def _run(args: argparse.Namespace) -> int:
    config = _configure(args)
    output = config.paths.report
    _check_output(config, args.overwrite_unversioned)
    with _owner(config):
        if not args.no_ingest:
            _fetch(config, args.as_of)
        from .analytics import build_bundle
        bundle = build_bundle(config, as_of=args.as_of, force_replay=args.force_replay)
        window, measured = bundle.window, int((bundle.units.status == "measured").sum())
        print(f"Analysed {count(len(window.days), 'trading day')}, {span_text(window.first, window.as_of)}, with {measured} of "
              f"{count(len(bundle.units), 'battery', 'batteries')} measured.")
        lint = publish(bundle, output, overwrite_unversioned=args.overwrite_unversioned)
    for warning in lint.warnings:
        print(f"Style warning: {warning}")
    print(f"Published {output / PAGE}")
    return 0


def _ingest(args: argparse.Namespace) -> int:
    config = _configure(args)
    with _owner(config):
        _fetch(config, args.through)
    return 0


def _fetch(config: Config, through: str | None) -> None:
    from .ingest import ingest
    result = ingest(config, through=through)
    newest = f"The newest is {result.latest_day}" if result.latest_day else "None is prepared"
    print(f"Added {count(len(result.added_days), 'trading day')} from {result.downloaded_bytes / 1e6:,.1f} MB of downloads. {newest}.")
    for item in result.unavailable:
        print(f"Unavailable: {item}")


def _verify(args: argparse.Namespace) -> int:
    folder = args.output.resolve() if args.output else load_config().paths.report
    if errors := verify_manifest(folder):
        raise PipelineError("\n- ".join([f"{folder} has {count(len(errors), 'problem')}:", *errors]))
    record = read_manifest(folder)
    print(f"Valid: {folder}, {count(len(record['files']), 'file')}, {_built(record)}.")
    return 0


def _status(args: argparse.Namespace) -> int:
    config = _configure(args)
    from .ingest import available_days
    days = available_days(config)
    print(f"Version: {config.version}")
    if days:
        first, last = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
        gaps = sorted({(first + timedelta(n)).isoformat() for n in range((last - first).days)} - set(days))
        print(f"Prepared: {count(len(days), 'trading day')}, {first} to {last}")
        if gaps:
            print(f"Missing: {', '.join(gaps[:5])}" + (f" and {len(gaps) - 5} more" if len(gaps) > 5 else ""))
    else:
        print("Prepared: no trading days, so run ingest")
    folder = config.paths.report
    try:
        record = read_manifest(folder)
    except PipelineError as error:
        print(f"Report: none in {folder} ({error})")
        return 0
    if record.get("version") != config.version:
        print(f"Report: {folder} was not written by this version")
        return 0
    print(f"Report: {folder}, {_built(record)}")
    if newer := sum(day > record["window"]["as_of"] for day in days):
        print(f"The report is {count(newer, 'prepared day')} behind.")
    return 0


def _built(record: dict) -> str:
    window = record["window"]
    return f"{window['first']} to {window['as_of']}, built {record['built_utc']}"


# --- publishing ---------------------------------------------------------------------------------------------

def _check_output(config: Config, overwrite: bool) -> None:
    """Refuse a report folder whose replacement would destroy something this version did not write."""
    folder = config.paths.report
    if any(path.is_relative_to(folder) for path in (config.paths.root, config.paths.data, CONFIG_PATH, Path(__file__))):
        raise PipelineError(f"{folder} holds project files, so it cannot be a report folder")
    if not folder.exists():
        return
    if not folder.is_dir():
        raise PipelineError(f"{folder} is a file")
    names = {path.name for path in folder.iterdir()}
    if not names:
        return
    if not names & {NAME, PAGE, TEXT}:
        raise PipelineError(f"{folder} is not empty and does not look like a report, so it will not be replaced")
    try:
        record = read_manifest(folder)
        extra = sorted(report_files(folder).keys() - record["files"].keys())
        problem = "" if record.get("version") == config.version else f"its manifest does not name version {config.version}"
        if not problem and extra:
            problem = f"it holds files that are not in its manifest: {', '.join(extra[:3])}" + (" and more" if extra[3:] else "")
    except PipelineError as error:
        problem = str(error)
    if problem and not overwrite:
        raise PipelineError(f"{folder} was not replaced because {problem}. Use --overwrite-unversioned to replace it anyway.")


@contextmanager
def _owner(config: Config) -> Iterator[None]:
    """Hold the data folder's lock, so only one process writes its caches. The system frees it if that process dies."""
    folder = config.paths.data
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "owner.lock").open("a+b") as stream:
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise PipelineError(f"another run is using {folder}") from None
        try:
            yield
        finally:
            if os.name == "nt":  # closing the file frees the lock too, but Windows may take its time
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def publish(bundle: AnalysisBundle, output: Path, *, overwrite_unversioned: bool = False) -> LintResult:
    """Build the report next to ``output``, check it, and only then put it in place."""
    from .analytics import write_evidence
    from .charts import build_charts
    from .html_report import render_html
    output = output.resolve()
    config = replace(bundle.config, paths=replace(bundle.config.paths, report=output))
    _check_output(config, overwrite_unversioned)
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.staging-", dir=output.parent))
    try:
        charts = build_charts(bundle, staging / "charts")
        evidence = write_evidence(bundle, staging / "evidence")
        text = render_report(bundle, charts)
        (staging / TEXT).write_text(text, encoding="utf-8", newline="\n")
        lint = lint_report(staging / TEXT)
        if not lint.passed:
            raise PipelineError("\n- ".join(["the report text fails the style gate, so nothing was published:", *lint.errors]))
        (staging / PAGE).write_text(render_html(bundle, text, charts, evidence), encoding="utf-8", newline="\n")
        write_manifest(bundle, staging, lint)
        if errors := verify_manifest(staging, version=bundle.config.version):
            raise PipelineError("\n- ".join(["the report fails verification, so nothing was published:", *errors]))
        _check_output(config, overwrite_unversioned)
        _swap(staging, output)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return lint


def _swap(staging: Path, output: Path) -> None:
    """Move the old report aside and the new one in. If the second move fails, the old report goes back.

    If a forced process kill interrupts between the two renames, the previous report remains intact in the
    sibling ``.<name>.previous-*`` directory for recovery.
    """
    previous = output.with_name(f".{output.name}.previous-{uuid.uuid4().hex}")
    replaced = output.exists()
    if replaced:
        _move(output, previous)
    try:
        _move(staging, output)
    except BaseException:
        if replaced:
            _move(previous, output)
        raise
    if replaced:
        shutil.rmtree(previous, ignore_errors=True)
        if previous.exists():
            print(f"The old report could not be deleted from {previous}", file=sys.stderr)


def _move(source: Path, target: Path) -> None:
    """Rename a folder. Windows refuses while a scanner or viewer holds a file in it, so try for a few seconds."""
    for delay in (0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 0):
        try:
            source.rename(target)
            return
        except PermissionError:
            time.sleep(delay)
    raise PipelineError(f"cannot move {source} to {target}. Close any program that has the report open and try again")


# --- entry point --------------------------------------------------------------------------------------------

def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a Windows console may default to a code page without these characters
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args(argv)
    try:
        return args.handler(args)
    except (OSError, PipelineError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
