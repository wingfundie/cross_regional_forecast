"""Report text computed from the bundle, the wording helpers shared with the charts and page, and the style gate.

Nothing here states a count, date, unit or megawatt value of its own. Sentences whose truth depends on the
data are chosen by a condition on the data, so a new window cannot leave a stale claim behind.
"""
from __future__ import annotations

import importlib.util
import math
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path
from types import ModuleType
from typing import Any

import pandas as pd

from .config import (EVENING, HORIZON_KEYS, HORIZONS, REGIONS, ROOT, STATUS_TITLES, STRATEGIES,
                     STRATEGY_TITLES, WINDOWS, AnalysisBundle, MissingInputError)

GATE, ANCHOR, LATE, LAST, APPLIED = "D1_1230", "D1_1300", "T30m", "T5m", "app"
PEAK = "peak_17_20"
ROUTINE, WASHOUT, SPIKE = "pd_le_300", "pd_gt_300_washout", "pd_gt_300_spike"
HORIZON = {h.key: h for h in HORIZONS}
TABLE_LEADS = (ANCHOR, "T24h", "T12h", "T6h", "T3h", LATE)
REGION_NAMES = {"NEM": "Mainland NEM", "NSW1": "New South Wales", "QLD1": "Queensland", "VIC1": "Victoria",
                "SA1": "South Australia"}
SCENARIO_TITLES = {"measured": "Measured", "low": "Low", "central": "Central", "high": "High"}
LINTER = Path(".agents/skills/virtual-barrels-analysis/scripts/lint_virtual_barrels.py")
MINUS = "\u2212"

# (heading, short label for the page navigation), in report order
SECTIONS = (
    ("How Predispatch Treats Battery Offers", "Mechanics"),
    ("Two Waves of Added Supply", "Two waves"),
    ("Regional Results and Unit Concentration", "Regions"),
    ("Price Tiers and High-Price Forecasts", "Price regimes"),
    ("Commissioning and Provisional Batteries", "New batteries"),
    ("Forward Predispatch MW Add-Back Reference Tables", "Tables"),
    ("Boundaries, Verification and Sources", "Sources"),
)
TABLES_SECTION, SOURCES_SECTION = 6, 7  # the page places its two tools in front of these


# --- style gate ---------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class LintResult:
    passed: bool
    words: int
    errors: tuple[str, ...]
    warnings: tuple[str, ...]


@lru_cache(maxsize=None)
def _linter(root: Path = ROOT) -> ModuleType:
    path = Path(root) / LINTER
    if not path.is_file():
        raise MissingInputError(f"style linter not found: {path}")
    spec = importlib.util.spec_from_file_location("lint_virtual_barrels", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lint_report(path: Path, *, root: Path = ROOT) -> LintResult:
    """Run the Virtual Barrels linter with the em-dash limit at zero."""
    found = _linter(root).lint_file(Path(path), strict_emdash=True)
    return LintResult(not found["errors"], int(found["words"]), tuple(found["errors"]), tuple(found["warnings"]))


# --- wording helpers ----------------------------------------------------------------------------------------

def number(value: Any) -> float | None:
    """A finite float, or None for anything missing."""
    if value is None or value is pd.NA:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def mw(value: Any, signed: bool = False) -> str:
    """'1,250', '0.4' below ten, 'n/a' when missing. Signed values use a true minus sign.

    Rounds halves away from zero from three decimals, exactly as the page's script does, so the text and the
    tools can never show different figures for one value.
    """
    v = number(value)
    if v is None:
        return "n/a"
    size = abs(round(v, 3))
    text = f"{Decimal(size).quantize(Decimal('0.1' if size < 9.95 else '1'), ROUND_HALF_UP):,}".removesuffix(".0")
    return text if text == "0" else (MINUS if v < 0 else "+" if signed else "") + text


def pct(value: Any) -> str:
    """Whole percent, except that a value just short of 0 or 100 never rounds onto it."""
    v = number(value)
    if v is None:
        return "n/a"
    if 0 < v < 0.5:
        return f"{v:.1g}%"
    if 99.5 <= v < 100:
        return f"{math.floor(v * 10) / 10:.1f}%"
    return f"{v:.0f}%".replace("-", MINUS)


def share(part: Any, total: Any) -> float | None:
    """Percent of a total, or None when signs make a share meaningless."""
    p, t = number(part), number(total)
    if p is None or t is None or t <= 0 or not 0 <= p <= t * 1.000001:
        return None
    return min(100.0, 100 * p / t)


def price(value: Any) -> str:
    v = number(value)
    return "n/a" if v is None else f"{MINUS if v < 0 else ''}A${abs(v):,.0f}/MWh"


def count(n: int, singular: str, plural: str | None = None) -> str:
    return f"{n:,} {singular if n == 1 else plural or singular + 's'}"


def join(items: Iterable[str]) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}" if items else ""


def versus(delta: Any, base: str) -> str:
    """How far above or below a reference a value sits, in whichever direction the data points."""
    v = number(delta)
    if v is None or abs(v) < 0.5:
        return f"level with {base}" if v is not None else f"not comparable with {base}"
    return f"{mw(abs(v))} MW {'above' if v > 0 else 'below'} {base}"


def day_text(iso: str, year: bool = True) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B}" + (f" {d.year}" if year else "")


def span_text(first: str, last: str) -> str:
    return day_text(last) if first == last else f"{day_text(first, first[:4] != last[:4])} to {day_text(last)}"


def clock(minutes_after_four: int) -> str:
    minutes = 240 + minutes_after_four
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def period_span(first: int, last: int) -> str:
    """Clock span covered by interval-ending periods, for example '17:00 to 20:00'."""
    return f"{clock(5 * (first - 1))} to {clock(5 * last)}"


PEAK_TEXT = period_span(*WINDOWS[PEAK])
LATE_MINUTES, LAST_MINUTES = HORIZON[LATE].seconds // 60, HORIZON[LAST].seconds // 60
RUN = f"{HORIZON[ANCHOR].short} run"
BID_GATE = f"{HORIZON[GATE].short} gate"
RUN_LABEL = clock(HORIZON[ANCHOR].seconds // 60 + 30)  # AEMO's name for the same run


def _seasons(days: Sequence[str]) -> tuple[list[str], list[str]]:
    names = ("Summer", "Autumn", "Winter", "Spring")
    seen = list(dict.fromkeys(names[int(d[5:7]) % 12 // 3] for d in days))
    return seen, [n for n in names if n not in seen]


def clean_text(text: Any) -> str:
    """Plain text that is safe inside a Markdown table or sentence."""
    text = re.sub(r"\s*\u2014\s*", ", ", "" if pd.isna(text) else str(text))
    return " ".join(re.sub(r"[|*<>\[\]\\`!_#]", " ", text).split())


def unit_name(duid: str, name: Any) -> str:
    """Registry name, shortened. Falls back to the DUID when the name is empty or would fail the style gate."""
    text = re.sub(r"Battery Energy Storage System(?:\s*\(BESS\))?", "BESS", clean_text(name), flags=re.I)
    text = re.sub(r"\b[A-Z]{5,}\b", lambda m: m.group(0).capitalize(), text)
    return text if text and not _linter().BANNED_WORDS.search(text) else duid


def unit_label(duid: str, name: Any) -> str:
    text = unit_name(duid, name)
    return text if text == duid else f"{text} ({duid})"


def group(code: str) -> str:
    return f"{STRATEGY_TITLES[code].lower().replace('fcas', 'FCAS')} ({code})"


def rule_text(rules: Any) -> dict[str, str]:
    """The classification tests in words, keyed by group, in the order they are applied."""
    late, cheap = f"T-{LATE_MINUTES}m", "at or below A$300/MWh"
    return {
        "S4": f"Largest enabled FCAS service averages at least {pct(100 * rules.fcas_share)} of rated MW",
        "S2": f"Large late releases in at least {pct(100 * rules.late_release)} of comparable evening slots",
        "S1": f"At least {pct(100 * rules.early_supply)} of its declared availability is {cheap} by {late}",
        "S3": f"At most {pct(100 * rules.higher_offers)} of its evening offer is {cheap} in dispatch",
        "S5": "None of the other tests is met",
    }


# --- facts --------------------------------------------------------------------------------------------------

class Facts:
    """Read-only access to one bundle. A missing row reads as NaN, so callers never index blindly.

    A region without a measured battery may arrive as rows of zeros. They are dropped here, so it reads as missing.
    """

    def __init__(self, bundle: AnalysisBundle) -> None:
        self.bundle, self.window, self.audit = bundle, bundle.window, bundle.audit
        self.span = span_text(self.window.first, self.window.as_of)
        self._fleet = {r["region"]: r for r in bundle.fleet.to_dict("records")}
        bare = [r for r in REGIONS if not self.fleet(r)["measured_units"]]
        self.lookup, half_hours = (t[~((t.scenario == "measured") & t.region.isin(bare))] for t in (bundle.lookup, bundle.half_hours))
        self.half_hours = half_hours[(half_hours.scenario == "measured") & half_hours.add_from_d1_mean.notna()]
        keys = ["scenario", "region", "window", "regime", "horizon"]
        self._lookup = {tuple(r[k] for k in keys): r for r in self.lookup.to_dict("records")}
        self._washouts = {r["region"]: r for r in bundle.washouts.to_dict("records")}
        curves = bundle.unit_curves.set_index(["duid", "basis", "horizon"])["q300"]
        self._q300 = curves.unstack("horizon").reindex(columns=HORIZON_KEYS)
        self.units = [self._unit(r) for r in bundle.units.to_dict("records")]

    def val(self, metric: str, region: str = "NEM", horizon: str = ANCHOR, scenario: str = "measured",
            regime: str = "all", window: str = PEAK) -> float:
        row = self._lookup.get((scenario, region, window, regime, horizon))
        return math.nan if row is None or pd.isna(row[metric]) else float(row[metric])

    def fleet(self, region: str = "NEM") -> dict[str, Any]:
        row = self._fleet.get(region, {})
        return {c: (int if c.endswith("units") else float)(row.get(c, 0)) for c in self.bundle.fleet.columns[1:]}

    def washout(self, region: str) -> dict[str, int]:
        row = self._washouts.get(region, {})
        return {c: int(row.get(c, 0)) for c in self.bundle.washouts.columns[1:]}

    def _change(self, duid: str, basis: str, start: str, end: str) -> float:
        if (duid, basis) not in self._q300.index:
            return math.nan
        row = self._q300.loc[(duid, basis)]
        return float(row[end] - row[start])

    def _unit(self, row: dict[str, Any]) -> dict[str, Any]:
        """Registry fields plus the supply each unit adds after the baseline run, by basis."""
        duid, basis = row["duid"], "measured" if row["status"] == "measured" else "central"
        changes = {f"add_{b}": self._change(duid, b, ANCHOR, APPLIED) for b in ("low", "central", "high")}
        return {**row, **changes, "text": unit_label(duid, row["name"]), "add": self._change(duid, basis, ANCHOR, APPLIED),
                "early": self._change(duid, basis, ANCHOR, LATE), "late": self._change(duid, basis, LATE, APPLIED)}

    def curve(self, duid: str, basis: str) -> pd.Series | None:
        return self._q300.loc[(duid, basis)] if (duid, basis) in self._q300.index else None

    def measured(self, region: str = "NEM") -> list[dict[str, Any]]:
        """Measured units with a known change, largest addition first."""
        rows = [u for u in self.units if u["status"] == "measured" and region in ("NEM", u["region"])]
        return sorted((u for u in rows if number(u["add"]) is not None), key=lambda u: -u["add"])

    def stations(self, region: str) -> list[dict[str, Any]]:
        """Measured units combined by registered name, because units at one site share its outages and operator."""
        sites: dict[str, list[dict[str, Any]]] = {}
        for u in self.measured(region):
            sites.setdefault(unit_name(u["duid"], u["name"]), []).append(u)
        rows = [{"text": name if [name] == [u["duid"] for u in us] else f"{name} ({join(u['duid'] for u in us)})",
                 **{k: sum(u[k] for u in us) for k in ("add", "early", "late")}} for name, us in sites.items()]
        return sorted(rows, key=lambda s: -s["add"])

    def scaled(self, region: str = "NEM") -> list[dict[str, Any]]:
        return [u for u in self.units if u["status"] != "measured" and region in ("NEM", u["region"])]

    def ranked(self, metric: str = "add_mean_mw", **where: str) -> list[tuple[str, float]]:
        pairs = [(r, self.val(metric, r, **where)) for r in REGIONS]
        return sorted((p for p in pairs if number(p[1]) is not None), key=lambda p: -p[1])


def headline(bundle: AnalysisBundle) -> list[tuple[str, str, str]]:
    """The four masthead figures as (label, value, note)."""
    f = Facts(bundle)
    late = f.val("rem_wave2_mean_mw")
    held = [f.washout(r) for r in REGIONS]
    high, washed = sum(w["pd_slots"] for w in held), sum(w["washout_slots"] for w in held)
    fleet = f.fleet()
    return [
        ("Measured addition", f"{mw(f.val('add_mean_mw'), True)} MW",
         f"Mean, {RUN} to dispatch, {fleet['measured_units']} batteries"),
        ("Central scenario", f"{mw(f.val('add_mean_mw', scenario='central'), True)} MW",
         f"Low {mw(f.val('add_mean_mw', scenario='low'))} to High {mw(f.val('add_mean_mw', scenario='high'))} MW"),
        ("Arrives in the final " + f"{LATE_MINUTES} minutes", f"{mw(late, True)} MW",
         f"{pct(share(late, f.val('add_mean_mw')))} of the measured addition"),
        ("High forecasts washed out", pct(share(washed, high)),
         f"{washed:,} of {high:,} intervals forecast above A$300/MWh"),
    ]


# --- exhibits -----------------------------------------------------------------------------------------------

class Exhibits:
    """Numbers figures and tables in the order they are placed."""

    def __init__(self, charts: Mapping[str, Path]) -> None:
        self.charts, self.figures, self.tables = charts, 0, 0

    def figure(self, key: str, alt: str, caption: str) -> str:
        if key not in self.charts:
            return ""
        self.figures += 1
        return f"![{alt}](charts/{Path(self.charts[key]).name})\n\n*Figure {self.figures}: {caption}*"

    def table(self, headers: Sequence[str], rows: Iterable[Sequence[str]], caption: str, text_columns: int = 1) -> str:
        """Markdown table with its first columns left-aligned and the rest right-aligned."""
        rows = list(rows)
        if not rows:
            return ""
        self.tables += 1
        rule = [":---" if i < text_columns else "---:" for i in range(len(headers))]
        lines = ["| " + " | ".join(r) + " |" for r in (headers, rule, *rows)]
        return "\n".join(lines) + f"\n\n*Table {self.tables}: {caption}*"


# --- sections -----------------------------------------------------------------------------------------------

def _front(f: Facts) -> list[str]:
    n = f.fleet()
    rest = (f"The remaining {count(n['scaled_units'], 'battery', 'batteries')} ({mw(n['scaled_mw'])} MW) "
            f"{'appears' if n['scaled_units'] == 1 else 'appear'} only "
            "in the Low, Central and High scenarios." if n["scaled_units"] else "No battery is commissioning or provisional.")
    return [
        "# Predispatch Battery Supply Add-Backs Across the National Electricity Market",
        "*How much battery supply reaches A$300/MWh or below after each Predispatch run, by region, lead time and "
        "price regime*",
        f"**Analytical Scope Note:** Measurements cover {count(len(f.window.days), 'trading day')} in the mainland "
        f"National Electricity Market (NEM), {f.span}, in fixed NEM time (UTC+10). The register holds "
        f"{count(n['fleet_units'], 'scheduled battery', 'scheduled batteries')} "
        f"rated at {mw(n['fleet_mw'])} MW of export capacity. Of these, {n['measured_units']} ({mw(n['measured_mw'])} MW) "
        f"{'has' if n['measured_units'] == 1 else 'have'} enough history to be measured directly. {rest} "
        f"Offers come from AEMO's accepted bid files, replayed at "
        f"{len(HORIZONS)} lead times from the {HORIZON[GATE].short} bid gate on the previous day to dispatch. All figures "
        "for added supply measure offered export capacity. Dispatch volumes and stored energy are separate quantities.",
    ]


def _takeaways(f: Facts) -> list[str]:
    n, add = f.fleet(), f.val("add_mean_mw")
    offered = (f"When that run was made, the {n['measured_units']} measured batteries offered {mw(f.val('q300_mean_mw'))} MW "
               f"at or below A$300/MWh for the {PEAK_TEXT} peak, out of {mw(f.val('cap_mean_mw'))} MW declared available. In "
               f"dispatch they offered {mw(f.val('q300_mean_mw', horizon=APPLIED))} MW. The median addition was "
               f"{mw(f.val('add_p50_mw'))} MW, with a 10th to 90th percentile range of {mw(f.val('add_p10_mw'))} to "
               f"{mw(f.val('add_p90_mw'))} MW.")
    lead = (f"The {HORIZON[ANCHOR].short} day-ahead run is missing an average of {mw(add)} MW of evening battery supply."
            if add > 0 else f"Evening battery supply does not grow after the {HORIZON[ANCHOR].short} day-ahead run.")
    gate_cap, gate_q = f.val("cap_mean_mw", horizon=GATE), f.val("q300_mean_mw", horizon=GATE)
    cap_change = f.val("cap_mean_mw", horizon=APPLIED) - gate_cap
    cheap_change = f.val("q300_mean_mw", horizon=APPLIED) - gate_q
    repriced = cheap_change > 0 and abs(cap_change) <= 0.25 * cheap_change
    claim = "Lower offers account for most of the net increase." if repriced else \
        "The bid gate provides an earlier comparison."
    second = (f"- **{claim}** "
              f"Between the {HORIZON[GATE].short} bid gate and dispatch, declared availability changed by "
              f"{mw(cap_change, True)} MW, while volume at or below A$300/MWh changed by {mw(cheap_change, True)} MW.")
    return ["## Executive Takeaways", "\n".join([
        f"- **{lead}** {offered}", second, _takeaway_timing(f), _takeaway_regimes(f), _takeaway_new(f)])]


def _takeaway_timing(f: Facts) -> str:
    split = [(r, share(f.val("rem_wave1_mean_mw", r), f.val("add_mean_mw", r))) for r in REGIONS]
    split = sorted(((r, s) for r, s in split if s is not None), key=lambda p: -p[1])
    late = f.val("rem_wave2_mean_mw")
    if len(split) < 2 or split[0][1] == split[-1][1]:
        return (f"- **The final {LATE_MINUTES} minutes change supply by {mw(late, True)} MW.** No run issued earlier than "
                "that can include it.")
    (early_region, early), (late_region, least) = split[0], split[-1]
    return (f"- **Timing differs by region.** {REGION_NAMES[early_region]} has the highest share of its addition in place "
            f"{LATE_MINUTES} minutes before dispatch, at {pct(early)}. {REGION_NAMES[late_region]} has the lowest, at "
            f"{pct(least)}. Across the mainland, {mw(late)} MW arrives inside the final {LATE_MINUTES} minutes, too late for "
            "any run issued before then.")


def _spike_comparison(f: Facts) -> tuple[list[str], list[str]]:
    """Regions with both washouts and spikes, and the subset where the spike addition is smaller."""
    both = [r for r in REGIONS if number(f.val("add_mean_mw", r, regime=SPIKE)) is not None
            and number(f.val("add_mean_mw", r, regime=WASHOUT)) is not None]
    return both, [r for r in both if f.val("add_mean_mw", r, regime=SPIKE) < f.val("add_mean_mw", r, regime=WASHOUT)]


def _takeaway_regimes(f: Facts) -> str:
    rows = [f.washout(r) for r in REGIONS]
    high, washed, held = (sum(w[k] for w in rows) for k in ("pd_slots", "washout_slots", "spike_slots"))
    if not high:
        return "- **No peak interval was forecast above A$300/MWh.** This window holds no evidence on high-price forecasts."
    both, smaller = _spike_comparison(f)
    if not held:
        tail = "None cleared above it, so the window holds no evidence on price spikes."
    elif both and len(smaller) == len(both):
        tail = (f"The other {held:,} cleared above it, and batteries added less in them than in the washed-out intervals of the "
                f"same region ({join(REGION_NAMES[r] for r in both)}).")
    else:
        tail = f"The other {held:,} cleared above it, with no consistent difference in the addition."
    return (f"- **Of the peak intervals forecast above A$300/MWh, {pct(share(washed, high))} cleared at or below it.** The "
            f"count is {washed:,} of {high:,}, summed over the four regions. {tail}")


def _takeaway_new(f: Facts) -> str:
    units = f.scaled()
    if not units:
        return "- **Every registered battery is measured.** The Low, Central and High scenarios therefore equal the measured result."
    low, central, high = (f.val("add_mean_mw", scenario=s) for s in ("low", "central", "high"))
    noun = "battery" if len(units) == 1 else f"{len(units)} batteries"
    return (f"- **The {noun} still outside the measured group would take the addition to {mw(central)} MW.** That is the "
            f"Central scenario, {versus(central - f.val('add_mean_mw'), 'the measured fleet')}. The Low and High scenarios give "
            f"{mw(low)} and {mw(high)} MW. {_status_split(units)}")


def _status_split(units: Sequence[Mapping[str, Any]]) -> str:
    new = sum(u["status"] == "commissioning" for u in units)
    early = len(units) - new
    if not early:
        return "All of them are commissioning, so their behaviour is assumed." if new > 1 else \
            "It is commissioning, so its behaviour is assumed."
    if not new:
        return "They are provisional and follow their own early group labels." if early > 1 else \
            "It is provisional and follows its own early group label."
    return (f"Of these, {new} {'is' if new == 1 else 'are'} commissioning with assumed behaviour, and {early} "
            f"{'is' if early == 1 else 'are'} provisional with {'its' if early == 1 else 'their'} own early group "
            f"label{'' if early == 1 else 's'}.")


def _mechanics(f: Facts, _: Exhibits) -> list[str]:
    def at(metric: str, horizon: str) -> float:
        return f.val(metric, horizon=horizon)

    cap, cheap = at("cap_mean_mw", GATE), at("q300_mean_mw", GATE)
    top = at("above300_mean_mw", GATE) + cheap - at("q1000_mean_mw", GATE)
    top_share = share(top, cap)
    cap_change, cheap_change = at("cap_mean_mw", APPLIED) - cap, at("q300_mean_mw", APPLIED) - cheap
    if cheap_change > 0 and abs(cap_change) <= 0.25 * cheap_change:
        verdict = "Repricing of capacity that was already declared explains nearly all of the net change."
    elif cheap_change > 0:
        verdict = "New or withdrawn availability explains part of the net change, so repricing is not the whole story."
    else:
        verdict = "On this comparison the measured fleet did not add supply at or below A$300/MWh."
    held = (f"the measured fleet declared {mw(cap)} MW for the {PEAK_TEXT} peak and priced {mw(top)} MW of it "
            f"({pct(top_share)}) above A$1,000/MWh")
    return [
        f"Scheduled participants submit energy offers for each trading day before {HORIZON[GATE].short} on the previous day [1], [2]. A "
        "trading day runs from 04:00 to 04:00 in NEM time. Each offer sets ten price bands for the whole day. After the "
        "gate, a participant can still rebid the volume in each band and the declared maximum availability, but not the "
        "band prices [1].",
        f"The replay follows each battery's export offer through {len(HORIZONS)} lead times. Band volumes are added from the "
        "lowest price upward and capped at declared maximum availability [1], [3]. AEMO publishes unit-level offers after "
        "the trading day ends, so anyone watching a live run sees the regional price but not which batteries are holding "
        "capacity in their highest bands [4].",
        "> [!MECHANISM]\n"
        "> **Why an early run can signal scarcity without an outage.**\n"
        f"> At the {BID_GATE}, {held}. A Predispatch run uses that capacity only if its forecast price reaches those bands. "
        "When the same megawatts are later moved to A$300/MWh or below, supply at moderate prices rises with no change in "
        "plant or demand.",
        f"Comparing the gate with dispatch separates repricing from new availability. Declared availability went from "
        f"{mw(cap)} to {mw(at('cap_mean_mw', APPLIED))} MW. Volume at or below A$300/MWh went from {mw(cheap)} to "
        f"{mw(at('q300_mean_mw', APPLIED))} MW, and volume above A$300/MWh went from {mw(at('above300_mean_mw', GATE))} to "
        f"{mw(at('above300_mean_mw', APPLIED))} MW. {verdict}",
        _availability(f),
        f"Results are measured from the {RUN} unless stated otherwise, because that run's forecast price also defines the "
        f"price regimes in section 4. AEMO labels a run by the end of the first half-hour it forecasts, so its files call "
        f"this one the {RUN_LABEL} run. Lead times from T-24h to T-{LAST_MINUTES}m count back from the start of each "
        f"five-minute dispatch interval. The {HORIZON[GATE].short} and {HORIZON[ANCHOR].short} snapshots are fixed times on "
        "the previous day, so their distance from delivery grows through the evening.",
    ]


def _availability(f: Facts) -> str:
    gate, run, mid, late = (f.val("cap_mean_mw", horizon=h) for h in (GATE, ANCHOR, "T6h", LATE))
    moves = [(r, f.val("q300_mean_mw", r) - f.val("q300_mean_mw", r, GATE)) for r in REGIONS]
    moves = [(r, m) for r, m in moves if number(m) is not None and abs(m) >= 1]
    up, down = ([f"{REGION_NAMES[r]} ({mw(m, True)} MW)" for r, m in moves if (m > 0) == rising] for rising in (True, False))
    if run < 0.97 * gate:
        text = (f"Availability is not steady in between. It fell from {mw(gate)} MW at {HORIZON[GATE].short} to {mw(run)} MW "
                f"at {HORIZON[ANCHOR].short}")
        text += (f", then stood at {mw(mid)} MW by T-6h and {mw(late)} MW by T-{LATE_MINUTES}m. Part of the addition measured "
                 f"from the {RUN} is therefore availability restored after a post-gate trim." if late > run else
                 f" and stood at {mw(f.val('cap_mean_mw', horizon=APPLIED))} MW in dispatch.")
    else:
        text = f"Declared availability was {mw(gate)} MW at {HORIZON[GATE].short} and {mw(run)} MW at {HORIZON[ANCHOR].short}."
    if up and down:
        text += (f" Volume at or below A$300/MWh rose between those two snapshots in {join(up)} and fell in {join(down)}, so "
                 "the starting point matters.")
    return text


def _waves(f: Facts, x: Exhibits) -> list[str]:
    w1, w2 = f.val("rem_wave1_mean_mw"), f.val("rem_wave2_mean_mw")
    last = f.val("q300_mean_mw", horizon=APPLIED) - f.val("q300_mean_mw", horizon=LAST)
    a, b = share(w1, w1 + w2), share(w2, w1 + w2)
    amounts = (f"Wave 1 supplies {mw(w1)} MW ({pct(a)}) and Wave 2 supplies {mw(w2)} MW ({pct(b)})" if a is not None else
               f"Wave 1 changes supply by {mw(w1, True)} MW and Wave 2 by {mw(w2, True)} MW")
    within = share(last, w2)
    tail = f" Of Wave 2, {mw(last)} MW arrives in the last {LAST_MINUTES} minutes." if within is not None else ""
    columns = (GATE, ANCHOR, "T12h", "T6h", LATE, APPLIED)
    rows = []
    for r in (*REGIONS, "NEM"):
        n = f.fleet(r)
        rows.append([REGION_NAMES[r], mw(n["measured_mw"]), *(mw(f.val("q300_mean_mw", r, h)) for h in columns),
                     mw(f.val("add_mean_mw", r), True), mw(f.val("rem_wave1_mean_mw", r), True),
                     mw(f.val("rem_wave2_mean_mw", r), True)])
    return [
        f"Added supply arrives in two parts. Wave 1 is the change between the chosen run and {LATE_MINUTES} minutes before "
        f"the interval (T-{LATE_MINUTES}m). Wave 2 is the change from that point to the offer applied in dispatch. The split "
        "matters because later Predispatch runs pick up Wave 1 as it arrives, whereas no run issued more than "
        f"{LATE_MINUTES} minutes ahead can include Wave 2.",
        f"Across the measured fleet, {amounts}.{tail}",
        x.figure("regional_horizon_grid", "Battery offers by price tier and lead time in the four mainland regions",
                 f"Battery offers by price tier at each lead time, with declared maximum availability. Measured fleet, mean "
                 f"MW, {PEAK_TEXT}, {f.span}."),
        x.table(["Region", "Rated MW", *(HORIZON[h].label for h in columns), f"Added after {HORIZON[ANCHOR].short}", "Wave 1",
                 "Wave 2"], rows,
                f"Mean MW offered at or below A$300/MWh, {PEAK_TEXT}, {f.span}. Measured fleet. The last three columns are "
                f"measured from the {RUN}."),
        *_groups(f, x),
    ]


def _groups(f: Facts, x: Exhibits) -> list[str]:
    rules = rule_text(f.bundle.config.rules)
    table = {r["strategy"]: r for r in f.bundle.archetypes.to_dict("records")}
    live = {s: r for s, r in table.items() if r["units"] and number(r["total_add_pct"]) is not None}
    leads = (GATE, "T12h", LATE, APPLIED)
    rows = []
    for s, text in rules.items():
        r = table.get(s)
        if r is None:
            continue
        rows.append([f"{STRATEGY_TITLES[s]} ({s})", text, f"{int(r['units'])}", mw(r["rated_mw"]),
                     *(pct(r[f"{h}_q300_pct"]) for h in leads)])
    out = [
        f"Batteries fall into {len(STRATEGIES)} behavioural groups taken from the companion rebidding study [5]. Each report reassigns "
        f"them from up to {f.bundle.config.label_days} days of history. The tests run in the order listed below, and the "
        "first one met decides the group.",
        x.table(["Group", "Test", "Units", "Rated MW", *(HORIZON[h].label for h in leads)], rows,
                f"Behavioural groups in the measured fleet, and the share of rated MW each offered at or below A$300/MWh, "
                f"{PEAK_TEXT}, {f.span}.", 2),
    ]
    supply = {r["strategy"]: r for r in f.bundle.regional_strategy.to_dict("records") if r["region"] == "NEM"}
    supply = {s: r for s, r in supply.items() if s in live}
    if supply:
        out.append(" ".join(_group_findings(live, supply)))
    empty = [group(s) for s in STRATEGIES if s not in live]
    if empty:
        out.append(f"No measured battery is currently in the {join(empty)} group{'s' if len(empty) > 1 else ''}.")
    return out


def _group_findings(live: Mapping[str, Any], supply: Mapping[str, Any]) -> list[str]:
    text = []
    late = max(supply, key=lambda s: supply[s]["wave2"])
    total_late = sum(r["wave2"] for r in supply.values())
    portion = share(supply[late]["wave2"], total_late)
    if supply[late]["wave2"] > 0:
        r = live[late]
        text.append(
            f"The {group(late)} batteries supply most of Wave 2, {mw(supply[late]['wave2'])} MW of {mw(total_late)} MW."
            if portion is not None and portion > 50 else
            f"The largest part of Wave 2 comes from the {group(late)} batteries, at {mw(supply[late]['wave2'])} MW.")
        text.append(f"They offered {pct(r[f'{GATE}_q300_pct'])} of rated capacity at or below A$300/MWh at the {BID_GATE}, "
                    f"{pct(r[f'{LATE}_q300_pct'])} at T-{LATE_MINUTES}m and {pct(r[f'{APPLIED}_q300_pct'])} in dispatch.")
    early = max(supply, key=lambda s: supply[s]["wave1"])
    if supply[early]["wave1"] > 0:
        lead = "They also contribute" if early == late and text else f"The {group(early)} batteries contribute"
        text.append(f"{lead} the most between the gate and T-{LATE_MINUTES}m, at {mw(supply[early]['wave1'])} MW.")
    first = max(live, key=lambda s: live[s][f"{GATE}_q300_pct"])
    if first not in (late, early):
        text.append(f"The {group(first)} batteries had {pct(live[first][f'{GATE}_q300_pct'])} in place at the gate, so they "
                    f"add only {live[first]['total_add_pct']:.0f} percentage points afterwards."
                    if 0 <= live[first]["total_add_pct"] < 15 else
                    f"The {group(first)} batteries had the most in place at the gate, at "
                    f"{pct(live[first][f'{GATE}_q300_pct'])} of rated capacity.")
    least = min(live, key=lambda s: live[s][f"{APPLIED}_q300_pct"])
    if least not in (late, early, first):
        text.append(f"The {group(least)} batteries offer the smallest share in dispatch, at "
                    f"{pct(live[least][f'{APPLIED}_q300_pct'])}.")
    return text


def _regions(f: Facts, x: Exhibits) -> list[str]:
    out = [
        "A single percentage adjustment would not fit every region, because each has a different mix of batteries and relies "
        f"on a few sites to a different degree. Site figures are means for the {PEAK_TEXT} peak measured from the {RUN}"
        + (", and they sum to the regional totals. " if not f.audit.unresolved_intervals else ". ") +
        "Gross additions count only the sites that add supply, before netting off those that withdraw it."
    ]
    order = [r for r, _ in f.ranked()]
    for r in REGIONS:
        out += [f"### {REGION_NAMES[r]}", _region(f, r, order)]
    out.append(x.figure("half_hour_evening_profiles", "Added battery supply by half-hour of the evening in four regions",
                        f"Supply added after the {BID_GATE} by half-hour, split into Wave 1 and Wave 2, with the 10th to 90th "
                        f"percentile range of the total. Measured fleet, mean MW, {f.span}."))
    out.append(_half_hours(f))
    return out


def _region(f: Facts, r: str, order: Sequence[str]) -> str:
    n, sites = f.fleet(r), f.stations(r)
    others = _others(f, r)
    if not sites or r not in order:
        return f"No battery in {REGION_NAMES[r]} is measured in this window. {others}".strip()
    add, w1, w2 = (f.val(m, r) for m in ("add_mean_mw", "rem_wave1_mean_mw", "rem_wave2_mean_mw"))
    ranks = ("the largest addition", "the second largest addition", "the third largest addition", "the smallest addition")
    distinct = len({f.val("add_mean_mw", region) for region in order}) == len(order)
    rank = ranks[order.index(r)] if distinct and len(order) == len(REGIONS) and add > 0 else "on average"
    verb = "adds" if n["measured_units"] == 1 else "add"
    if add < 0:
        verb = "changes supply by" if n["measured_units"] == 1 else "change supply by"
    text = [f"The {count(n['measured_units'], 'measured battery', 'measured batteries')} ({mw(n['measured_mw'])} MW) {verb} "
            f"{mw(add)} MW after the {RUN}, {rank}. The 10th to 90th percentile range is {mw(f.val('add_p10_mw', r))} to "
            f"{mw(f.val('add_p90_mw', r))} MW."]
    early = share(w1, w1 + w2)
    if early is None:
        text.append(f"Wave 1 changes supply by {mw(w1, True)} MW and Wave 2 by {mw(w2, True)} MW.")
    elif early >= 65:
        text.append(f"Wave 1 accounts for {pct(early)} of the addition, so later Predispatch runs pick up most of it.")
    elif early <= 45:
        text.append(f"Wave 2 accounts for {pct(100 - early)} of the addition, so afternoon runs still leave most of it out.")
    else:
        text.append(f"The addition is split fairly evenly, with {mw(w1)} MW in Wave 1 and {mw(w2)} MW in Wave 2.")
    text += _movers(sites, w2, early)
    above = share(f.val("above300_mean_mw", r, APPLIED),
                  f.val("above300_mean_mw", r, APPLIED) + f.val("q300_mean_mw", r, APPLIED))
    if above is not None and above >= 40:
        text.append(f"In dispatch, {pct(above)} of the region's offered volume is still priced above A$300/MWh.")
    return " ".join([*text, others]).strip()


def _movers(sites: Sequence[Mapping[str, Any]], w2: float, early: float | None) -> list[str]:
    gross = sum(max(s["add"], 0) for s in sites)
    lost = -sum(min(s["add"], 0) for s in sites)
    top = [s for s in sites if s["add"] > 0][:3]
    if not top:
        return ["No site adds supply on average."]
    names = [f"{s['text']} adds {mw(s['add'])} MW" if i == 0 else f"{s['text']} {mw(s['add'])} MW" for i, s in enumerate(top)]
    together, first = share(sum(s["add"] for s in top), gross), share(top[0]["add"], gross)
    text = [join(names) + (f", together {pct(together)} of gross additions." if len(top) > 1 else ".")]
    late = max(sites, key=lambda s: s["late"])
    if early is not None and early < 65 and late["late"] > 0:
        portion = share(late["late"], w2)
        name = "It" if len(top) == 1 and late is top[0] else "The first of these" if late is top[0] else late["text"]
        text.append(f"{name} is also the largest late mover, with {mw(late['late'])} MW arriving after T-{LATE_MINUTES}m"
                    + (f", {pct(portion)} of the region's Wave 2." if portion is not None else ".")
                    if late is top[0] else
                    f"{name} is the largest late mover, with {mw(late['late'])} MW arriving after T-{LATE_MINUTES}m"
                    + (f", {pct(portion)} of the region's Wave 2." if portion is not None else "."))
    if first is not None and first >= 30 and len(sites) > 1:
        text.append(f"With {pct(first)} of gross additions at one site, an outage or a change of bidding there would remove much "
                    "of the expected supply.")
    elif together is not None and together < 60:
        text.append("The addition is spread widely enough that no single site decides it.")
    if gross and lost >= 0.05 * gross:
        worst = min(sites, key=lambda s: s["add"])
        text.append(f"Other sites withdraw a combined {mw(lost)} MW by dispatch, led by {worst['text']} at "
                    f"{mw(worst['add'], True)} MW.")
    return text


def _others(f: Facts, r: str) -> str:
    n = f.fleet(r)
    if not n["scaled_units"]:
        return ""
    return (f"Another {count(n['scaled_units'], 'battery', 'batteries')} ({mw(n['scaled_mw'])} MW) "
            f"{'is' if n['scaled_units'] == 1 else 'are'} covered in section 5.")


def _half_hours(f: Facts) -> str:
    frame = f.half_hours
    total = frame[frame.region == "NEM"].to_dict("records")
    if not total:
        return ""
    high, low = (pick(total, key=lambda r: r["add_from_d1_mean"]) for pick in (max, min))
    late_high, late_low = (pick(total, key=lambda r: r["wave2_mean"]) for pick in (max, min))
    peaks = []
    for r in REGIONS:
        rows = frame[frame.region == r].to_dict("records")
        if rows:
            best = max(rows, key=lambda q: q["add_from_d1_mean"])
            peaks.append(f"{best['half_hour_start']} in {REGION_NAMES[r]} ({mw(best['add_from_d1_mean'])} MW)")
    text = (f"The addition also varies within the evening. Measured from the {BID_GATE}, the mainland total is highest in the "
            f"half-hour starting {high['half_hour_start']} ({mw(high['add_from_d1_mean'])} MW) and lowest at "
            f"{low['half_hour_start']} ({mw(low['add_from_d1_mean'])} MW). Wave 2 ranges from {mw(late_low['wave2_mean'])} MW "
            f"at {late_low['half_hour_start']} to {mw(late_high['wave2_mean'])} MW at {late_high['half_hour_start']}, so a "
            f"single {PEAK_TEXT} average hides part of the timing risk.")
    return text + (f" The regional peaks fall at {join(peaks)}." if peaks else "")


def _regimes(f: Facts, x: Exhibits) -> list[str]:
    add, mid, low = (f.val(m) for m in ("add_mean_mw", "rem_100_300_mean_mw", "rem_q100_mean_mw"))
    portion = share(mid, add)
    by_region = [(r, share(f.val("rem_100_300_mean_mw", r), f.val("add_mean_mw", r))) for r in REGIONS]
    by_region = sorted(((r, s) for r, s in by_region if s is not None), key=lambda p: -p[1])
    text = (f"{'Most of the added supply is priced between A$100 and A$300/MWh.' if portion > 50 else 'Much of the added supply is priced at or below A$100/MWh.'} "
            f"Of the {mw(add)} MW added after the {RUN}, {mw(mid)} MW ({pct(portion)}) lands in that middle tier and {mw(low)} "
            "MW at or below A$100/MWh." if portion is not None else
            f"After the {RUN}, volume between A$100 and A$300/MWh changes by {mw(mid, True)} MW and volume at or below A$100/MWh "
            f"by {mw(low, True)} MW.")
    if len(by_region) > 1:
        (top, a), (bottom, b) = by_region[0], by_region[-1]
        text += f" The middle-tier share runs from {pct(b)} in {REGION_NAMES[bottom]} to {pct(a)} in {REGION_NAMES[top]}."
    rows = []
    for r in REGIONS:
        w = f.washout(r)
        rows.append([REGION_NAMES[r], f"{w['pd_slots']:,}", f"{w['pd_evenings']}", f"{w['washout_slots']:,}",
                     pct(share(w["washout_slots"], w["pd_slots"])), f"{w['spike_slots']:,}", f"{w['spike_evenings']}"])
    return [
        text,
        x.figure("archetypes_and_price_tiers", "Offer share by behavioural group, and the price tier of added supply by region",
                 f"Left: share of rated MW offered at or below A$300/MWh by group. Right: price tier of the supply added after "
                 f"the {RUN}. Measured fleet, {PEAK_TEXT}, {f.span}."),
        "### Washouts and Spikes",
        f"Regimes compare two prices for every five-minute interval in the peak: the half-hourly forecast from the {RUN} and "
        "the price that cleared in dispatch. A washout is a forecast above A$300/MWh that cleared at or below it. A spike is "
        "a forecast above A$300/MWh that also cleared above it. All other intervals are routine.",
        x.table(["Region", "Forecast above A$300", "Evenings", "Washouts", "Washout rate", "Spikes", "Spike evenings"], rows,
                f"Five-minute intervals forecast above A$300/MWh, {PEAK_TEXT}, {f.span}."),
        _washout_context(f),
        "\n".join(filter(None, (_regime_bullet(f, r) for r in REGIONS))),
        x.figure("regime_washout_vs_spike", "Battery offers at or below A$300/MWh by price regime in four regions",
                 f"MW offered at or below A$300/MWh at each lead time, by price regime. Measured fleet, mean MW, {PEAK_TEXT}, "
                 f"{f.span}."),
        _regime_reading(f),
        _regime_takeaway(f),
    ]


def _washout_context(f: Facts) -> str:
    rows = {r: f.washout(r) for r in REGIONS}
    high, washed = sum(w["pd_slots"] for w in rows.values()), sum(w["washout_slots"] for w in rows.values())
    if not high:
        return ""
    evenings = join(f"{REGION_NAMES[r]} {w['pd_evenings']}" for r, w in rows.items() if w["pd_slots"])
    return ("> [!CONTEXT]\n> **How often high forecasts held.**\n"
            f"> Across the four regions, {washed:,} of {high:,} intervals forecast above A$300/MWh washed out "
            f"({pct(share(washed, high))}). Intervals on the same evening move together, so the number of evenings is the "
            f"better guide to sample size: {evenings}.")


def _regime_bullet(f: Facts, r: str) -> str:
    parts = [(name, f.val("add_mean_mw", r, regime=g)) for g, name in
             ((ROUTINE, "in routine intervals"), (WASHOUT, "in washouts"), (SPIKE, "in spikes"))]
    parts = [f"{mw(v, True)} MW {name}" for name, v in parts if number(v) is not None]
    if not parts:
        return ""
    forecast, cleared = (f.val(m, r, regime=WASHOUT) for m in ("median_pd_rrp", "median_actual_rrp"))
    tail = (f" The median washout was forecast at {price(forecast)} and cleared at {price(cleared)}."
            if number(forecast) is not None else " There were no washouts.")
    return f"- **{REGION_NAMES[r]}**: The average addition is {join(parts)}.{tail}"


def _regime_reading(f: Facts) -> str:
    pairs = [(f.val("rem_wave1_mean_mw", r, regime=ROUTINE), f.val("rem_wave1_mean_mw", r, regime=WASHOUT)) for r in REGIONS]
    pairs = [p for p in pairs if number(p[0]) is not None and number(p[1]) is not None]
    larger = sum(b > a for a, b in pairs)
    text = []
    if pairs and larger == len(pairs):
        text.append("Wave 1 is larger in washouts than in routine intervals in every region that has both. That is consistent "
                    "with batteries moving offers below A$300/MWh earlier when the forecast is high, although offers alone "
                    "cannot show intent.")
    elif pairs:
        text.append(f"Wave 1 is larger in washouts than in routine intervals in {larger} of {len(pairs)} regions, so the window "
                    "does not show one common response to a high forecast.")
    both, smaller = _spike_comparison(f)
    if both:
        compared = join(f"{REGION_NAMES[r]} ({mw(f.val('add_mean_mw', r, regime=SPIKE), True)} MW against "
                        f"{mw(f.val('add_mean_mw', r, regime=WASHOUT), True)} MW)" for r in both)
        nights = [f.washout(r)["spike_evenings"] for r in both]
        listed = join(f"{n} in {REGION_NAMES[r]}" for n, r in zip(nights, both))
        where = "every region that had any" if len(smaller) == len(both) else f"{len(smaller)} of {len(both)} regions"
        text.append(f"Spikes had a smaller addition than washouts in {where}: {compared}. The spike sample is "
                    f"{sum(nights)} regional evenings ({listed})"
                    + (", too few to support a separate adjustment." if max(nights) < 10 else "."))
    return " ".join(text)


def _regime_takeaway(f: Facts) -> str:
    both, smaller = _spike_comparison(f)
    caution = (" In this window, the intervals that did clear above A$300/MWh had smaller additions than the washouts."
               if both and len(smaller) == len(both) else "")
    return ("> [!TAKEAWAY]\n> **Reading a run that is still above A$300/MWh.**\n"
            "> Later runs can already include some of the earlier additions. Use the estimate for the time remaining. "
            "Only the cleared price identifies a washout or a spike, so those two samples describe past outcomes. "
            f"Neither can be selected in advance from a high forecast alone.{caution}")


def _new_batteries(f: Facts, x: Exhibits) -> list[str]:
    units = f.scaled()
    if not units:
        return ["Every registered battery has enough history to be measured, so the Low, Central and High scenarios equal the "
                "measured result.",
                x.figure("commissioning_scenario_impact", "Measured additions by region with identical scenario totals",
                         f"Mean MW added after the {RUN} by region and scenario, {PEAK_TEXT}, {f.span}.")]
    n, order = f.fleet(), {r: i for i, r in enumerate(REGIONS)}
    ordered = sorted(units, key=lambda u: (order.get(u["region"], len(order)), -u["mw"]))
    rows = [[u["text"], REGION_NAMES.get(u["region"], u["region"]), STATUS_TITLES[u["status"]],
             " / ".join(u[f"assumed_{s}"] for s in ("low", "central", "high")), _evidence(u), mw(u["mw"]), mw(u["mwh"]),
             mw(u["add_central"], True)] for u in ordered]
    known = [u["mwh"] for u in units if number(u["mwh"]) is not None]
    storage = (f"{mw(sum(known))} MWh of storage" if len(known) == len(units) else
               f"storage ratings recorded for {len(known)} of them")
    kinds = {u["status"] for u in units}
    meaning = []
    if "commissioning" in kinds:
        meaning.append("A commissioning battery has no usable group label yet, so its Low, Central and High groups are "
                       "analyst-supplied assumptions stored in the pipeline configuration rather than verified contractual "
                       "disclosures.")
    if "provisional" in kinds:
        meaning.append("A provisional battery has earned a group label but has not operated for long enough to be summed as "
                       "measured. It keeps its own group in all three scenarios.")
    return [
        f"The register lists {count(len(units), 'battery', 'batteries')} outside the measured group, with "
        f"{mw(n['scaled_mw'])} MW of rated capacity and {storage}. {' '.join(meaning)}",
        "Each of these units is scaled by its rated MW, using the offers per MW of the measured batteries in its assigned "
        "group, interval by interval. The scenario percentiles therefore keep the day-to-day variation of the measured fleet.",
        x.table(["Battery", "Region", "Status", "Low / Central / High", "Evidence", "Rated MW", "Storage MWh", "Central add"],
                rows, f"Batteries outside the measured group, with the group assigned in each scenario. The Central addition is "
                f"the mean MW added after the {RUN}, {PEAK_TEXT}, {f.span}.", 5),
        _partial_records(f, units),
        _defaults(f),
        x.figure("commissioning_scenario_impact", "Added supply by region and scenario, and the largest unit contributions",
                 f"Top: mean addition after the {RUN} by region and scenario. Bottom: Central contribution of each battery "
                 f"outside the measured group, with its Low to High range. MW, {PEAK_TEXT}, {f.span}."),
        _scenario_reading(f, units),
    ]


def _evidence(u: Mapping[str, Any]) -> str:
    if u["status"] == "provisional":
        when = f" since {day_text(u['first_valid_day'])}" if u["first_valid_day"] else ""
        return (f"Own label: {group(u['label'] if u['label'] in STRATEGIES else u['archetype'])}. Available in "
                f"{pct(100 * u['open_share'])} of peak intervals, with valid history{when}.")
    notes = [clean_text(u["owner_note"]), clean_text(u["basis"]).rstrip(".")]
    return f"{clean_text(u['tier'])}. {'. '.join(filter(None, notes))}."


def _partial_records(f: Facts, units: Sequence[Mapping[str, Any]]) -> str:
    seen = [(u, f.curve(u["duid"], "observed")) for u in units]
    seen = sorted(((u, c) for u, c in seen if c is not None and c.notna().all()), key=lambda p: -p[0]["open_slots"])
    if not seen:
        return ""
    text = [f"Partial records already exist for {len(seen)} of these units. They describe only the peak intervals in which the "
            "unit was available."]
    for u, c in seen[:3]:
        offers = [c[h] for h in (GATE, LATE, APPLIED)]
        text.append(f"{u['text']} was available in {u['open_slots']:,} intervals "
                    + ("but offered nothing at or below A$300/MWh." if max(offers) < 0.5 else
                       f"and offered {mw(offers[0])} MW at or below A$300/MWh at the {BID_GATE}, {mw(offers[1])} MW at "
                       f"T-{LATE_MINUTES}m and {mw(offers[2])} MW in dispatch."))
    return " ".join(text)


def _defaults(f: Facts) -> str:
    names = _named(f, f.audit.default_assumptions)
    if not names:
        return ""
    a = f.bundle.config.default_assumption
    return (f"No unit-specific evidence is recorded for {join(names)}. {'It uses' if len(names) == 1 else 'They use'} the "
            f"default bracket of {group(a.low)}, {group(a.central)} and {group(a.high)}.")


def _named(f: Facts, duids: Iterable[str]) -> list[str]:
    known = {u["duid"]: u["text"] for u in f.units}
    return [known.get(d, clean_text(d)) for d in duids]


def _scenario_reading(f: Facts, units: Sequence[Mapping[str, Any]]) -> str:
    measured, low, central, high = (f.val("add_mean_mw", scenario=s) for s in SCENARIO_TITLES)
    text = [f"With these units included, the Central addition across the mainland is {mw(central)} MW, "
            f"{versus(central - measured, 'the measured fleet')}. The Low scenario gives {mw(low)} MW and the High scenario "
            f"{mw(high)} MW."]
    lifts = sorted(((r, f.val("add_mean_mw", r, scenario="central") - f.val("add_mean_mw", r)) for r in REGIONS),
                   key=lambda p: -p[1] if number(p[1]) is not None else math.inf)
    lifts = [(r, v) for r, v in lifts if number(v) is not None and abs(v) >= 1]
    if lifts:
        text.append(f"By region, the Central change is {join(f'{mw(v, True)} MW in {REGION_NAMES[r]}' for r, v in lifts)}.")
    ranges = [(u, u["add_high"] - u["add_low"]) for u in units]
    ranges = [p for p in ranges if number(p[1]) is not None and p[1] > 0]
    if ranges:
        u, _ = max(ranges, key=lambda p: p[1])
        text.append(f"{u['text']} has the widest range of any single unit, from {mw(u['add_low'], True)} to "
                    f"{mw(u['add_high'], True)} MW.")
    text.append("Scenario labels reflect full-peak mainland additions and do not guarantee ordered Low, Central and High "
                "values at every individual region, shorter lead time or sparse price regime.")
    return " ".join(text)


def _reference(f: Facts, x: Exhibits) -> list[str]:
    n = f.fleet()

    def rows(scenario: str, extra: Callable[[str, str], list[str]]) -> list[list[str]]:
        found = []
        for r in (*REGIONS, "NEM"):
            for h in TABLE_LEADS:
                if number(f.val("add_mean_mw", r, h, scenario)) is not None:
                    found.append([REGION_NAMES[r], HORIZON[h].label, mw(f.val("q300_mean_mw", r, h, scenario)),
                                  *(mw(f.val(f"add_{m}_mw", r, h, scenario), True) for m in ("p10", "p50", "mean", "p90")),
                                  *extra(r, h)])
        return found

    def waves(r: str, h: str) -> list[str]:
        return [mw(f.val(f"rem_wave{i}_mean_mw", r, h), True) for i in (1, 2)]

    def bounds(r: str, h: str) -> list[str]:
        low, high = (mw(f.val("add_mean_mw", r, h, s), True) for s in ("low", "high"))
        return [f"{low} to {high}", mw(f.val("rem_wave2_mean_mw", r, h, "central"), True)]

    head = ["Region", "Lead time", "Offered now", "P10", "P50", "Mean", "P90"]
    out = [
        "Match the region and lead time of the run on screen to a row below. The row gives the supply still to arrive at or "
        "below A$300/MWh before dispatch. Later rows already exclude supply that has entered earlier runs, so rows must not be "
        "added together.",
        "The percentiles describe single five-minute intervals in this window. They are not forecast intervals, and an "
        "evening average will usually vary less. Downloadable unit-level registers anchor additions at the "
        f"{BID_GATE}, whereas the headline tables below lead with the {RUN}.",
        x.figure("remaining_addback_curves", "Battery supply still to arrive at each lead time in four regions",
                 f"Supply still to arrive at or below A$300/MWh before dispatch, by lead time. Shaded bands are the measured "
                 f"fleet's P10 to P90 and P25 to P75. MW, {PEAK_TEXT}, {f.span}."),
        "### Measured Fleet",
        x.table([*head, "Wave 1 left", "Wave 2 left"], rows("measured", waves),
                f"Measured fleet of {count(n['measured_units'], 'battery', 'batteries')} ({mw(n['measured_mw'])} MW). MW still "
                f"to arrive at or below A$300/MWh, {PEAK_TEXT}, {f.span}.", 2),
    ]
    if n["scaled_units"]:
        out += ["### Central Scenario",
                x.table([*head, "Low to High mean", "Wave 2 left"], rows("central", bounds),
                        f"Central scenario for all {count(n['fleet_units'], 'battery', 'batteries')} ({mw(n['fleet_mw'])} MW). MW "
                        f"still to arrive at or below A$300/MWh, {PEAK_TEXT}, {f.span}.", 2)]
    return out


def _boundaries(f: Facts, _: Exhibits) -> list[str]:
    w = f.window
    seen, unseen = _seasons(w.days)
    items = [
        ("Offered, not dispatched", "Every figure is export capacity offered at or below a price. It is not dispatched "
         "output, and it says nothing about stored energy. A battery can offer its full rating and still run short of charge."),
        ("Rolling labels are descriptive", f"The study applies the groups assigned on {day_text(w.as_of)} to the whole "
         "window. A battery can retain an earlier label when current evidence is thin. Group averages do not show what a "
         "forecaster would have known on each earlier day."),
        ("Network screening of label days", _screening(f)),
        ("No price impact", "The replay does not clear the market again. Turning megawatts into a price change also needs the "
         "regional supply curve, interconnector limits and demand revisions."),
        ("Averages can double count", "Live unit offers are not public. If a large battery has already repriced, an average "
         "add-back counts that supply twice."),
        ("Season coverage", f"The {len(w.days)} days fall in {join(seen)}."
         + (f" The window holds no evenings from {join(unseen)}." if unseen else "")),
    ]
    if f.scaled():
        items.append(("Scenarios are assumptions", "Low, Central and High show what the added batteries would offer if they "
                      "behaved like the measured batteries in their assigned groups. Commissioning brackets and commercial "
                      "notes are analyst-supplied configuration entries rather than audited counterparty filings. They are "
                      "sensitivities, not forecasts, and scenario names do not guarantee ordered values at every region, "
                      "lead time or sparse price regime."))
    coverage = _coverage(f)
    if coverage:
        items.append(("Register coverage", coverage))
    return [
        "These limits apply to every figure in the report.",
        "\n".join(f"{i}. **{title}**: {text}" for i, (title, text) in enumerate(items, 1)),
        "### Verification",
        _verification(f),
        "### Sources",
        _sources(f),
    ]


def _screening(f: Facts) -> str:
    masked, unmasked = f.audit.masked_label_days, f.audit.unmasked_label_days
    text = f"Labels use up to {masked + unmasked} trading days, {span_text(f.window.label_from, f.window.label_to)}."
    screen = "intervals affected by network constraints were removed before the behavioural tests"
    if masked and not unmasked:
        return f"{text} On all of them, {screen}."
    if not masked:
        return (f"{text} None of them has been through the network-constraint screen used in the companion study, so network "
                "limits may influence the labels.")
    return (f"{text} On {masked} of them, {screen}. The remaining {count(unmasked, 'day')} "
            f"{'was' if unmasked == 1 else 'were'} unscreened, so network limits may influence the labels.")


def _coverage(f: Facts) -> str:
    listed = {u["duid"] for u in f.units}
    text = []
    missing = [d for d in f.audit.unregistered_units if d not in listed]
    partial = [d for d in f.audit.unregistered_units if d in listed]
    if missing:
        text.append(f"The dispatch record shows stored energy for {count(len(missing), 'unit')} outside the register of "
                    f"scheduled mainland batteries: {join(clean_text(d) for d in missing)}. "
                    f"{'It is' if len(missing) == 1 else 'They are'} excluded from every total.")
    if partial:
        text.append(f"{join(_named(f, partial))} {'was' if len(partial) == 1 else 'were'} in the dispatch record on at least one "
                    f"day when the register did not list {'it' if len(partial) == 1 else 'them'}. The replay leaves those days out.")
    if f.audit.default_assumptions:
        text.append(f"{count(len(f.audit.default_assumptions), 'commissioning battery uses', 'commissioning batteries use')} the "
                    "default group bracket because no specific evidence is recorded.")
    if f.audit.unused_assumptions:
        names = _named(f, f.audit.unused_assumptions)
        text.append(f"The configuration also holds assumptions for {join(names)}. {'It is' if len(names) == 1 else 'They are'} not "
                    f"classed as commissioning in this window, so {'that entry has' if len(names) == 1 else 'those entries have'} "
                    "no effect.")
    return " ".join(text)


def _verification(f: Facts) -> str:
    a = f.audit
    scope = f"The replay covers {a.measured_unit_intervals:,} unit-intervals for the measured fleet, {period_span(*EVENING)}"
    issues = [f"{n:,} {one if n == 1 else many} {what}" for n, one, many, what in (
        (a.unresolved_intervals, "lacks", "lack", "a resolved offer at one or more lead times"),
        (a.missing_at_gate, "has", "have", f"no offer at the {BID_GATE}"),
        (a.carried_intervals, "was", "were", "dispatched on an offer made for an earlier trading day")) if n]
    if issues:
        text = [f"{scope}. Of these, {join(issues)}."]
        if len(issues) > 1:
            text.append("One unit-interval can appear in more than one count.")
        if a.unresolved_intervals:
            text.append("Intervals with an unresolved measured battery are excluded from that lead time's regional total "
                        "and eligible observation count.")
    else:
        text = [f"{scope}, and every one has a resolved offer at all {len(HORIZONS)} lead times."]
    if a.availability_checked:
        if a.availability_mismatches:
            avail = (f"Across {a.availability_checked:,} unit-intervals with both replayed and dispatch availability across "
                     f"all registered batteries, declared availability differs in {count(a.availability_mismatches, 'unit-interval')}.")
        else:
            avail = (f"Across {a.availability_checked:,} unit-intervals with both replayed and dispatch availability across "
                     "all registered batteries, declared availability matches the dispatch record with zero mismatches.")
        if a.availability_unresolved:
            avail += (f" A further {count(a.availability_unresolved, 'unit-interval')} had availability on only one side "
                      "and was excluded from the availability cross-check.")
        text.append(avail)
    else:
        text.append(f"Declared availability differs from the dispatch record in {count(a.availability_mismatches, 'unit-interval')} "
                    "across all registered batteries." if a.availability_mismatches else
                    "Declared availability matches the dispatch record on all checked unit-intervals.")
    if a.max_applied_diff_mw is None and a.max_t30_diff_mw is None:
        text.append("No offer table from the companion study covers this window, so the replay was not cross-checked against one.")
    else:
        parts = [f"{value:,.3f} MW {name}" for value, name in
                 ((a.max_applied_diff_mw, "for the offer applied in dispatch"),
                  (a.max_t30_diff_mw, f"for the offer at T-{LATE_MINUTES}m")) if value is not None]
        text.append("Where the companion study's offer tables overlap the window, the largest difference in volume at or below "
                    f"A$300/MWh is {join(parts)}.")
    if a.label_reference:
        text.append("The group labels match the companion study's published labels for "
                    f"{clean_text(a.label_reference).replace('/', ' of ')} units.")
    if len(f.bundle.sources):
        text.append(f"The source ledger lists {count(len(f.bundle.sources), 'input file')} with size and SHA-256 digest.")
    return " ".join(text)


def _sources(f: Facts) -> str:
    help_pages = "https://markets-portal-help.docs.public.aemo.com.au/Content/EMMSenergyFCAS"
    specs = "https://tech-specs.docs.public.aemo.com.au/Content/TSP_EMMSDM53_April2024"
    aemo = "Australian Energy Market Operator (AEMO)."
    return "\n".join(f"- **[{i}]** {text}" for i, text in enumerate((
        f"{aemo} *Energy and FCAS Bid Validation and Band Ordering*, Markets Portal Help. "
        f"<{help_pages}/Bid_convexity_and_monotonically_increasing_validation.htm>",
        f"{aemo} *Rebid Explanations and the 12:30 Cut-Off*, Markets Portal Help. <{help_pages}/RebidExplanation.htm>",
        f"{aemo} *EMMS Technical Specification: Data Model v5.3*. "
        f"<{specs}/EMMS_-_Technical_Specification_-_Data_Model_v5.3_-_April_2024.pdf>",
        f"{aemo} *NEMWEB offer, dispatch and Predispatch files*, {span_text(f.window.label_from, f.window.as_of)}. "
        "<https://nemweb.com.au/Reports/CURRENT/>",
        "IC Flow Forecasting. *Battery Rebidding in the NEM*, the companion study that defines the behavioural groups. Local "
        "repository.",
    ), 1))


_BUILDERS = (_mechanics, _waves, _regions, _regimes, _new_batteries, _reference, _boundaries)


def render_report(bundle: AnalysisBundle, charts: Mapping[str, Path]) -> str:
    """Return the Markdown report. `charts` maps chart keys to files that sit in the report's charts folder."""
    facts, exhibits = Facts(bundle), Exhibits(charts)
    blocks = [*_front(facts), *_takeaways(facts)]
    for i, ((title, _), build) in enumerate(zip(SECTIONS, _BUILDERS, strict=True), 1):
        blocks += [f"## {i}. {title}", *build(facts, exhibits)]
    return "\n\n".join(b for b in blocks if b) + "\n"
