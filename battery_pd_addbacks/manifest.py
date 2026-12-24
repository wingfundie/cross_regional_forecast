"""The report's manifest, and the checks that a published report must pass.

``write_manifest`` is the last step of a build. ``verify_manifest`` needs only the finished folder, so it can be
run at any time, on any copy.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .config import ROOT, AnalysisBundle, Config, IntegrityError, MissingInputError, PipelineError, load_config
from .prose import LintResult, lint_report

NAME, PAGE, TEXT = "manifest.json", "index.html", "REPORT.md"
STATUS = "validated"
_CLUTTER = {"Thumbs.db", "desktop.ini", ".DS_Store"}  # left by file browsers
_PACKAGE_MODULES = ("config", "ingest", "replay", "classify", "analytics", "charts", "prose", "html_report",
                    "manifest", "cli")


def _json_sha256(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _code_sha256() -> str:
    folder = Path(__file__).resolve().parent
    return _json_sha256([_fingerprint(folder / f"{module}.py")["sha256"] for module in _PACKAGE_MODULES])

_DATA_URI = re.compile(r"data:[\w.+/-]+(?:;[\w=.-]+)*,[^\s\"'()<>]*")
_VIEWPORT = re.compile(r"(?<![\w.#])\d*\.?\d+[sld]?v(?:h|w|min|max|i|b)\b", re.I)
_CSS_LOAD = re.compile(r"@import\b|url\s*\((?!\s*[\"']?(?:data:|#))", re.I)
_EXTERNAL = re.compile(r"https?://|[\"']\s*//[\w.-]+/", re.I)
_IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")


# --- files --------------------------------------------------------------------------------------------------

def report_files(report_dir: Path) -> dict[str, Path]:
    """Every file under a report folder except its manifest, by its path relative to the folder."""
    found = (p for p in sorted(Path(report_dir).rglob("*")) if p.is_file() and p.name not in _CLUTTER)
    files = {p.relative_to(report_dir).as_posix(): p for p in found}
    files.pop(NAME, None)
    return files


def _fingerprint(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _config_snapshot(cfg: Config) -> dict[str, Any]:
    """Portable effective configuration (excluding host-specific paths) for manifest reproducibility."""
    return {
        "version": cfg.version,
        "horizon_days": cfg.horizon_days,
        "label_days": cfg.label_days,
        "rules": asdict(cfg.rules),
        "default_assumption": asdict(cfg.default_assumption),
        "assumptions": {duid: asdict(a) for duid, a in sorted(cfg.assumptions.items())},
    }


def write_manifest(bundle: AnalysisBundle, report_dir: Path, lint: LintResult) -> Path:
    """Record the build and the hash of every file in the folder. Call it once everything else is written."""
    if not lint.passed:
        raise PipelineError("a report that fails the style gate cannot be recorded as validated")
    window = bundle.window
    effective_config = _config_snapshot(bundle.config)
    record = {
        "version": bundle.config.version,
        "status": STATUS,
        "built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "offline_self_contained": True,
        "window": {"first": window.first, "as_of": window.as_of, "days": len(window.days),
                   "label_from": window.label_from, "label_to": window.label_to},
        "reproducibility": {
            "config_sha256": _json_sha256(effective_config),
            "code_sha256": _code_sha256(),
            "effective_config": effective_config,
            "history_window": {
                "warmup_first": bundle.audit.warmup_first,
                "statistics_first": bundle.audit.statistics_first,
                "label_from": window.label_from,
                "label_to": window.label_to,
                "horizon_first": window.first,
                "horizon_as_of": window.as_of,
            },
        },
        "audit": asdict(bundle.audit),
        "lint": asdict(lint),
        "files": {name: _fingerprint(path) for name, path in report_files(report_dir).items()},
    }
    path = Path(report_dir) / NAME
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    return path


def read_manifest(report_dir: Path) -> dict[str, Any]:
    """The folder's manifest, whichever version wrote it."""
    path = Path(report_dir) / NAME
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise MissingInputError(f"{NAME} is missing") from None
    except (OSError, ValueError) as error:
        raise IntegrityError(f"{NAME} cannot be read: {error}") from None
    if not isinstance(record, dict) or not isinstance(record.get("files"), dict):
        raise IntegrityError(f"{NAME} does not list the report's files")
    window = record.get("window")
    if not isinstance(window, dict) or not all(isinstance(window.get(k), str) for k in ("first", "as_of")):
        raise IntegrityError(f"{NAME} has no valid reporting window")
    if not isinstance(record.get("built_utc"), str):
        raise IntegrityError(f"{NAME} has no build timestamp")
    return record


# --- checks -------------------------------------------------------------------------------------------------

def verify_manifest(report_dir: Path, *, root: Path = ROOT, version: str | None = None) -> list[str]:
    """Check a report folder and describe every problem found. An empty list means it is valid.

    ``version`` defaults to the shipped configuration's. ``root`` is the repository that holds the style linter.
    """
    report_dir = Path(report_dir)
    try:
        record = read_manifest(report_dir)
    except PipelineError as error:
        return [str(error)]
    errors, expected = [], version or load_config(root=root).version
    if record.get("version") != expected:
        errors.append(f"{NAME}: version is {record.get('version')!r}, expected {expected!r}")
    if record.get("status") != STATUS or record.get("offline_self_contained") is not True:
        errors.append(f"{NAME}: the report is not recorded as validated and self-contained")
    if absent := [key for key in ("built_utc", "window", "reproducibility", "audit", "lint") if not record.get(key)]:
        errors.append(f"{NAME}: does not record {', '.join(absent)}")
    repro = record.get("reproducibility")
    if not isinstance(repro, dict) or not all(isinstance(repro.get(k), str) and len(repro[k]) == 64
                                              for k in ("config_sha256", "code_sha256")):
        errors.append(f"{NAME}: missing config or code reproducibility digest")
    lint = record.get("lint")
    if not isinstance(lint, dict) or lint.get("passed") is not True or lint.get("errors") != []:
        errors.append(f"{NAME}: missing or unsuccessful style check")
    errors += _file_errors(record["files"], report_files(report_dir))
    for name, check in ((PAGE, _page_errors), (TEXT, partial(_text_errors, root=root))):
        path = report_dir / name
        errors += check(path) if path.is_file() else [f"{name} is missing"]
    return errors


def _file_errors(recorded: dict[str, Any], present: dict[str, Path]) -> list[str]:
    errors = []
    for name in sorted(recorded.keys() | present.keys()):
        if name not in recorded:
            errors.append(f"{name}: not recorded in the manifest")
        elif name not in present:
            errors.append(f"{name}: recorded in the manifest but missing")
        else:
            actual, entry = _fingerprint(present[name]), recorded[name]
            if entry != actual:
                same_size = isinstance(entry, dict) and entry.get("bytes") == actual["bytes"]
                errors.append(f"{name}: {'SHA-256' if same_size else 'size'} differs from the manifest")
    return errors


class _Page(HTMLParser):
    """Collects element ids, internal links, loaded resources, and the text of styles and scripts."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.ids = {""}  # an empty fragment means the top of the page
        self.links: list[str] = []
        self.loads: list[tuple[str, str]] = []
        self.downloads: list[str] = []
        self.styles: list[str] = []
        self.scripts: list[str] = []
        self._sink: list[str] | None = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = {name: value or "" for name, value in attrs}
        if "id" in found:
            self.ids.add(found["id"])
        for name in ("href", "xlink:href", "src", "srcset", "poster", "action", "formaction", "data"):
            if name not in found:
                continue
            value = found[name]
            if name.endswith("href") and value.startswith("#"):
                self.links.append(value[1:])
            else:
                self.loads.append((tag, value))
        if tag == "a" and found.get("href", "").startswith("data:text/csv;base64,"):
            self.downloads.append(found.get("download", ""))
        if "style" in found:
            self.styles.append(found["style"])
        is_data = found.get("type") == "application/json"
        self._sink = self.styles if tag == "style" else self.scripts if tag == "script" and not is_data else None

    def handle_endtag(self, tag: str) -> None:
        self._sink = None

    def handle_data(self, data: str) -> None:
        if self._sink is not None:
            self._sink.append(data)


def _page_errors(path: Path) -> list[str]:
    """Anything that would make the page load a file, resize itself inside a frame, or link to nowhere."""
    # Keep MIME types to check the embedded inventory, but never scan base64 as CSS or script.
    html = _DATA_URI.sub(lambda m: m[0].split(",", 1)[0] + ",", path.read_text(encoding="utf-8", errors="replace"))
    page = _Page(html)
    styles = "\n".join(page.styles)
    errors = [f"{PAGE}: <{tag}> loads {value[:80] or 'an empty address'} instead of embedding it"
              for tag, value in page.loads if not value.startswith("data:")]
    if _EXTERNAL.search(html.replace("http://www.w3.org/2000/svg", "")):
        errors.append(f"{PAGE}: external URL found")
    images = sum(tag == "img" and value.startswith("data:image/png;base64,") for tag, value in page.loads)
    if images != 6 or images != len(list((path.parent / "charts").glob("*.png"))):
        errors.append(f"{PAGE}: expected six embedded charts and their PNG files")
    evidence = sorted(p.name for p in (path.parent / "evidence").glob("*.csv"))
    if not evidence or sorted(page.downloads) != evidence:
        errors.append(f"{PAGE}: embedded CSV downloads do not match the evidence files")
    if found := _CSS_LOAD.search(styles):
        errors.append(f"{PAGE}: a style loads an external file near {styles[found.start():found.start() + 60]!r}")
    if units := sorted({m[0] for m in _VIEWPORT.finditer("\n".join([styles, *page.scripts]))}):
        errors.append(f"{PAGE}: uses viewport units ({', '.join(units)})")
    errors += [f"{PAGE}: the link to #{target} has no target" for target in sorted(set(page.links) - page.ids)]
    return errors


def _text_errors(path: Path, root: Path) -> list[str]:
    try:
        images = _IMAGE.findall(path.read_text(encoding="utf-8"))
        lint = lint_report(path, root=root)
    except (UnicodeDecodeError, PipelineError) as error:
        return [f"{TEXT}: {error}"]
    return [*(f"{TEXT}: image {name} is missing" for name in images if not (path.parent / name).is_file()), *lint.errors]
