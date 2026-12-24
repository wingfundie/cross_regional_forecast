"""The report's six static charts, drawn from the bundle on a white canvas.

Figures are built without pyplot, so drawing leaves no global state behind. Colour marks one thing per chart:
price tier, wave, regime, behavioural group or scenario. Pairs that sit side by side were checked for
colour-blind separation, and line charts add marker shapes and direct labels.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator

from .config import HORIZON_KEYS, HORIZONS, REGIONS, SCENARIOS, STRATEGIES, STRATEGY_TITLES, AnalysisBundle
from .prose import (ANCHOR, APPLIED, BID_GATE, HORIZON, LATE, LATE_MINUTES, PEAK_TEXT, REGION_NAMES, ROUTINE, RUN,
                    SPIKE, WASHOUT, Facts, count, mw, number, pct)

WHITE, INK, SOFT, FAINT, GRID = "#ffffff", "#1E293B", "#475569", "#64748B", "#E6E9EF"
NAVY, TEAL, AMBER, CRIMSON, SLATE, PALE = "#1B365D", "#1F7A7A", "#C97B2B", "#B23A48", "#6B7F9E", "#C9D2DE"
GROUPS = {"S1": (TEAL, "o"), "S2": (NAVY, "s"), "S3": (CRIMSON, "^"), "S4": (AMBER, "D"), "S5": (SLATE, "v")}
REGIMES = ((ROUTINE, "Routine", SLATE, "o"), (WASHOUT, "Washout", NAVY, "s"), (SPIKE, "Spike", CRIMSON, "^"))
MAX_UNITS = 12  # rows in the unit panel before the remainder is combined
STYLE = {
    "text.parse_math": False,  # two "A$" in one label would otherwise be read as a formula
    "text.usetex": False, "savefig.transparent": False,
    "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"], "font.size": 9.5,
    "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.facecolor": WHITE, "figure.facecolor": WHITE, "savefig.facecolor": WHITE, "savefig.edgecolor": WHITE,
    "axes.edgecolor": "#C8D0DC", "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
    "legend.frameon": False, "legend.fontsize": 9, "lines.linewidth": 2, "lines.solid_capstyle": "round",
}


# --- drawing helpers ----------------------------------------------------------------------------------------

def _canvas(title: str, subtitle: str, legend: Sequence[Any], shape: tuple[int, int] = (2, 2),
            size: tuple[float, float] = (11, 7.6), **grid: Any) -> tuple[Figure, np.ndarray]:
    """Figure with a title, one-line subtitle and legend row at fixed distances from the top edge."""
    fig, height = Figure(figsize=size), size[1]
    FigureCanvasAgg(fig)
    fig.text(0.05, 1 - 0.36 / height, title, fontsize=14, fontweight="bold")
    fig.text(0.05, 1 - 0.62 / height, subtitle, fontsize=10, color=SOFT)
    if legend:
        fig.legend(handles=list(legend), loc="upper left", bbox_to_anchor=(0.043, 1 - 0.7 / height), ncol=len(legend),
                   handlelength=1.4, handletextpad=0.5, columnspacing=1.8)
    edges = {"left": 0.07, "right": 0.975, "top": 1 - 1.42 / height, "bottom": 0.42 / height, "hspace": 0.34, "wspace": 0.14}
    axes = fig.subplots(*shape, squeeze=False, gridspec_kw={**edges, **grid})
    return fig, axes


def _panel(ax: Axes, title: str, note: str = "") -> None:
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold", color=INK, pad=8)
    if note:
        ax.set_title(note, loc="right", fontsize=9, color=SOFT, pad=8)


def _megawatts(ax: Axes, axis: str = "y") -> None:
    target = ax.yaxis if axis == "y" else ax.xaxis
    target.set_major_locator(MaxNLocator(5, integer=True, steps=[1, 2, 2.5, 5, 10]))
    target.set_major_formatter(FuncFormatter(lambda v, _: mw(round(v))))
    ax.grid(True, axis=axis)


def _lead_axis(ax: Axes, keys: Sequence[str]) -> None:
    ax.set_xticks(range(len(keys)), [HORIZON[k].short for k in keys], fontsize=8)
    ax.set_xlim(-0.6, len(keys) - 0.4)
    for key, label in zip(keys, ax.get_xticklabels()):
        if key in (ANCHOR, APPLIED):
            label.set(fontweight="bold", color=INK)


def _stack(ax: Axes, positions: np.ndarray, layers: Sequence[tuple[np.ndarray, str]], width: float, flat: bool = False) -> None:
    """Stacked bars with a white gap between segments. Negative parts stack on their own side of zero."""
    above, below = np.zeros(len(positions)), np.zeros(len(positions))
    for values, color in layers:
        values = np.nan_to_num(np.asarray(values, dtype=float))
        start = np.where(values >= 0, above, below)
        if flat:
            ax.barh(positions, values, width, left=start, color=color, edgecolor=WHITE, linewidth=1.2)
        else:
            ax.bar(positions, values, width, bottom=start, color=color, edgecolor=WHITE, linewidth=1.2)
        above, below = above + np.maximum(values, 0), below + np.minimum(values, 0)


def _spread(values: Sequence[float], gap: float) -> list[float]:
    """Label positions at least `gap` apart, kept in the order of the values."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    placed = [0.0] * len(values)
    for rank, i in enumerate(order):
        placed[i] = values[i] if rank == 0 else max(values[i], placed[order[rank - 1]] + gap)
    if order:
        shift = (sum(placed) - sum(values)) / len(values)
        placed = [p - shift for p in placed]
    return placed


def _empty(ax: Axes, text: str) -> None:
    ax.text(0.5, 0.5, text, transform=ax.transAxes, ha="center", va="center", color=FAINT)
    ax.set(xticks=[], yticks=[])


def _range_marks(ax: Axes, x: np.ndarray, low: np.ndarray, high: np.ndarray) -> None:
    """Vertical range with end caps, on a white halo so it stays visible over dark bars."""
    for color, width in ((WHITE, 3.2), (INK, 1.4)):
        ax.vlines(x, low, high, color=color, lw=width)
        for edge in (low, high):
            ax.hlines(edge, x - 0.1, x + 0.1, color=color, lw=width)


def _marked(color: str, marker: str) -> dict[str, Any]:
    return {"color": color, "marker": marker, "markersize": 6.5, "markeredgecolor": WHITE, "markeredgewidth": 1.2}


def _series(f: Facts, metric: str, region: str, keys: Sequence[str] = HORIZON_KEYS, **where: str) -> np.ndarray:
    return np.array([f.val(metric, region, k, **where) for k in keys])


def _tier_keys() -> list[Patch]:
    names = ("At or below A$100/MWh", "A$100 to A$300", "A$300 to A$1,000", "Above A$1,000")
    return [Patch(color=c, label=n) for c, n in zip((TEAL, AMBER, SLATE, PALE), names)]


# --- charts -------------------------------------------------------------------------------------------------

def _regional_horizon_grid(f: Facts) -> Figure:
    keys = [*_tier_keys(), Line2D([], [], color=INK, lw=1.5, ls=(0, (2.4, 1.5)), label="Declared availability")]
    fig, axes = _canvas("Battery offers by price tier and lead time", f"Mean MW, {PEAK_TEXT} · {f.span}", keys)
    x = np.arange(len(HORIZONS))
    for ax, r in zip(axes.flat, REGIONS):
        q100, q300, q1000, rest, cap = (_series(f, m, r) for m in
                                        ("q100_mean_mw", "q300_mean_mw", "q1000_mean_mw", "above300_mean_mw", "cap_mean_mw"))
        if not np.isfinite(q300).any():
            _panel(ax, REGION_NAMES[r])
            _empty(ax, "No measured battery in this region")
            continue
        _stack(ax, x, [(q100, TEAL), (q300 - q100, AMBER), (q1000 - q300, SLATE), (q300 + rest - q1000, PALE)], 0.74)
        ax.plot(x, cap, color=INK, lw=1.5, ls=(0, (6, 4)))
        _panel(ax, REGION_NAMES[r], f"At or below A$300: {mw(f.val('q300_mean_mw', r))} MW at {HORIZON[ANCHOR].short}, "
                                    f"{mw(f.val('q300_mean_mw', r, APPLIED))} MW in dispatch")
        _lead_axis(ax, HORIZON_KEYS)
        _megawatts(ax)
    return fig


def _remaining_addback_curves(f: Facts) -> Figure:
    keys = [Patch(facecolor=TEAL, alpha=0.14, label="P10 to P90"), Patch(facecolor=TEAL, alpha=0.31, label="P25 to P75"),
            Line2D([], [], label="Measured mean", **_marked(TEAL, "o")),
            Line2D([], [], label="Central scenario mean", **_marked(NAVY, "s"))]
    fig, axes = _canvas("Battery supply still to arrive by lead time",
                        f"MW at or below A$300/MWh, {PEAK_TEXT} · {f.span}", keys)
    leads = HORIZON_KEYS[HORIZON_KEYS.index(ANCHOR):]
    x = np.arange(len(leads))
    for ax, r in zip(axes.flat, REGIONS):
        mean, central = _series(f, "add_mean_mw", r, leads), _series(f, "add_mean_mw", r, leads, scenario="central")
        _panel(ax, REGION_NAMES[r])
        if not np.isfinite(mean).any() and not np.isfinite(central).any():
            _empty(ax, "No battery in this region")
            continue
        for low, high, alpha in (("p10", "p90", 0.14), ("p25", "p75", 0.20)):
            ax.fill_between(x, _series(f, f"add_{low}_mw", r, leads), _series(f, f"add_{high}_mw", r, leads), color=TEAL,
                            alpha=alpha, lw=0)
        ax.axhline(0, color=FAINT, lw=0.9)
        ax.plot(x, central, **_marked(NAVY, "s"))
        ax.plot(x, mean, **_marked(TEAL, "o"))
        _lead_axis(ax, leads)
        _megawatts(ax)
        top = np.nanmax([*_series(f, "add_p90_mw", r, leads), *central, *mean, 0])
        bottom = np.nanmin([*_series(f, "add_p10_mw", r, leads), *central, *mean, 0])
        gap = 0.075 * (top - bottom or 1)
        ax.set_ylim(bottom - gap, top + 2 * gap)
        for i in (0, leads.index(LATE)):
            pair = sorted({v for v in (mean[i], central[i]) if np.isfinite(v)})
            if len(pair) == 2 and mw(pair[0]) == mw(pair[1]):
                pair = pair[:1]
            for v, higher in zip(pair, (False, True) if len(pair) == 2 else (True,)):
                ax.annotate(mw(v, True), (x[i], v), (9 if higher else 0, 8 if higher else -8), textcoords="offset points",
                            ha="left" if higher else "center", va="bottom" if higher else "top", fontsize=9, fontweight="bold")
    return fig


def _regime_washout_vs_spike(f: Facts) -> Figure:
    keys = [Line2D([], [], label=label, **_marked(color, marker)) for label, color, marker in (
        ("Routine: forecast at or below A$300", SLATE, "o"), ("Washout: forecast above, cleared at or below", NAVY, "s"),
        ("Spike: forecast and cleared above", CRIMSON, "^"))]
    fig, axes = _canvas("Battery offers in routine, washout and spike intervals",
                        f"Mean MW at or below A$300/MWh, {PEAK_TEXT} · {f.span}", keys)
    x = np.arange(len(HORIZONS))
    for ax, r in zip(axes.flat, REGIONS):
        w = f.washout(r)
        note = (f"Spikes: {count(w['spike_slots'], 'interval')} on {count(w['spike_evenings'], 'evening')}" if w["spike_slots"]
                else "No spikes in this window")
        _panel(ax, REGION_NAMES[r], note)
        lines = [(color, marker, _series(f, "q300_mean_mw", r, regime=regime)) for regime, _, color, marker in REGIMES]
        lines = [(c, m, y) for c, m, y in lines if np.isfinite(y).any()]
        if not lines:
            _empty(ax, "No measured battery in this region")
            continue
        for color, marker, y in lines:
            ax.plot(x, y, **_marked(color, marker))
        ax.set_ylim(0, 1.12 * max(np.nanmax(y) for *_, y in lines) or 1)
        _lead_axis(ax, HORIZON_KEYS)
        _megawatts(ax)
        ends = [y[-1] for *_, y in lines]
        for y, spot in zip(ends, _spread(ends, 0.065 * ax.get_ylim()[1])):
            ax.annotate(mw(y), (x[-1], y), (x[-1] + 0.45, spot), va="center", fontsize=9, fontweight="bold",
                        annotation_clip=False)
        ax.set_xlim(-0.6, len(x) + 0.5)
    return fig


def _half_hour_evening_profiles(f: Facts) -> Figure:
    keys = [Patch(color=NAVY, label=f"Wave 1: gate to T-{LATE_MINUTES}m"),
            Patch(color=AMBER, label=f"Wave 2: T-{LATE_MINUTES}m to dispatch"),
            Line2D([], [], color=INK, lw=1.4, marker="_", markersize=8, label="P10 to P90 of the total")]
    fig, axes = _canvas("Added battery supply through the evening",
                        f"Mean MW at or below A$300/MWh, from the {BID_GATE}, by half-hour start · {f.span}", keys)
    for ax, r in zip(axes.flat, REGIONS):
        rows = f.half_hours[f.half_hours.region == r]
        _panel(ax, REGION_NAMES[r])
        if rows.empty:
            _empty(ax, "No measured battery in this region")
            continue
        x = np.arange(len(rows))
        _stack(ax, x, [(rows.wave1_mean, NAVY), (rows.wave2_mean, AMBER)], 0.62)
        ax.axhline(0, color=FAINT, lw=0.9)
        _range_marks(ax, x, rows.add_from_d1_p10.to_numpy(), rows.add_from_d1_p90.to_numpy())
        ax.set_xticks(x, rows.half_hour_start)
        ax.set_xlim(-0.6, len(rows) - 0.4)
        _megawatts(ax)
    return fig


def _archetypes_and_price_tiers(f: Facts) -> Figure:
    fig, axes = _canvas("Which groups add supply, and at what price", f"{PEAK_TEXT} · {f.span}", [], (1, 2), (11, 5.3),
                        width_ratios=(1.35, 1), top=1 - 1.18 / 5.3, bottom=0.62 / 5.3, wspace=0.62, right=0.97)
    left, right = axes[0]
    x = np.arange(len(HORIZONS))
    _panel(left, "Share of rated MW at or below A$300/MWh, by group")
    table = {r["strategy"]: r for r in f.bundle.archetypes.to_dict("records") if r["units"]}
    lines = [(s, np.array([table[s][f"{k}_q300_pct"] for k in HORIZON_KEYS], dtype=float)) for s in STRATEGIES if s in table]
    lines = [(s, y) for s, y in lines if np.isfinite(y).any()]
    if lines:
        left.set_ylim(min(0, min(np.nanmin(y) for _, y in lines)), 102)
        for s, y in lines:
            left.plot(x, y, **_marked(*GROUPS[s]))
        _lead_axis(left, HORIZON_KEYS)
        left.yaxis.set_major_formatter(FuncFormatter(lambda v, _: pct(v)))
        left.grid(True, axis="y")
        ends = [y[-1] for _, y in lines]
        for (s, y), spot in zip(lines, _spread(ends, 6.5)):
            left.annotate(f"{STRATEGY_TITLES[s]} {pct(y[-1])}", (x[-1], y[-1]), (x[-1] + 0.55, spot), va="center", fontsize=9,
                          annotation_clip=False)
    else:
        _empty(left, "No behavioural group has a measured battery")
    rows = [(r, f.val("rem_q100_mean_mw", r), f.val("rem_100_300_mean_mw", r), f.val("add_mean_mw", r)) for r in REGIONS]
    rows = [row for row in rows if number(row[3]) is not None][::-1]
    _panel(right, f"MW added after the {RUN}, by price tier")
    if not rows:
        _empty(right, "No measured battery")
        return fig
    y = np.arange(len(rows))
    _stack(right, y, [(np.array([row[1] for row in rows]), TEAL), (np.array([row[2] for row in rows]), AMBER)], 0.5, flat=True)
    ends = [sum(max(v, 0) for v in row[1:3]) for row in rows]
    span = (max(ends) - min(0, *(min(v, 0) for row in rows for v in row[1:3]))) or 1
    for spot, end, row in zip(y, ends, rows):
        right.text(end + 0.02 * span, spot, mw(row[3], True), va="center", fontsize=9, fontweight="bold")
    right.set_yticks(y, [REGION_NAMES[row[0]] for row in rows], fontsize=9.5)
    right.set_ylim(-0.6, len(rows) - 0.4)
    right.axvline(0, color=FAINT, lw=0.9)
    _megawatts(right, "x")
    right.set_xlim(right.get_xlim()[0], max(ends) + 0.16 * span)
    right.legend(handles=_tier_keys()[:2], loc="upper right", bbox_to_anchor=(1.0, -0.07), ncol=2, handlelength=1.2,
                 columnspacing=1.4, handletextpad=0.5)
    return fig


def _commissioning_scenario_impact(f: Facts) -> Figure:
    scenarios = SCENARIOS
    regions = [(REGION_NAMES[r], *(f.val("add_mean_mw", r, scenario=s) for s in scenarios)) for r in REGIONS]
    regions = [row for row in regions if number(row[3]) is not None]
    units = sorted((u for u in f.scaled() if number(u["add_central"]) is not None), key=lambda u: -u["add_central"])
    shown, rest = (units, []) if len(units) <= MAX_UNITS else (units[:MAX_UNITS - 1], units[MAX_UNITS - 1:])
    bars = [(u["text"], None, *(u[f"add_{s}"] for s in scenarios[1:])) for u in shown]
    if rest:
        bars.append((f"Other {count(len(rest), 'battery', 'batteries')}", None,
                     *(sum(u[f"add_{s}"] for u in rest) for s in scenarios[1:])))
    heights = [max(len(rows), 2) for rows in (regions, bars)]
    gap, body, left = 0.95, 0.3 * sum(heights), 0.32
    height = 1.42 + body + gap + 0.42
    fig, axes = _canvas("What the batteries outside the measured group could add",
                        f"Mean MW added after the {RUN}, {PEAK_TEXT} · {f.span}", [
                            Line2D([], [], ls="", label="Measured fleet", **_marked(SLATE, "o")),
                            Line2D([], [], ls="", label="Central", **_marked(NAVY, "s")),
                            Patch(color=PALE, label="Low to High")],
                        (2, 1), (11, height), height_ratios=heights, left=left, hspace=gap / (body / 2))
    for ax, title, rows, missing in ((axes[0][0], "Total addition by region", regions, "No battery"),
                                     (axes[1][0], "Contribution of each battery outside the measured group", bars,
                                      "Every registered battery is measured")):
        ax.set_title(title, loc="left", x=(0.05 - left) / (0.975 - left), fontsize=11, fontweight="bold", color=INK, pad=8)
        _forest(ax, rows) if rows else _empty(ax, missing)
    return fig


def _forest(ax: Axes, rows: Sequence[Sequence[Any]]) -> None:
    """Low to High bars with a Central marker, and the values in columns. Rows are (name, measured, low, central, high)."""
    y = np.arange(len(rows))[::-1]
    low, central, high = (np.array([row[i] for row in rows], dtype=float) for i in (2, 3, 4))
    measured = np.array([np.nan if row[1] is None else row[1] for row in rows], dtype=float)
    ax.barh(y, high - low, 0.46, left=low, color=PALE)
    ax.plot(measured, y, ls="", zorder=4, **_marked(SLATE, "o"))
    ax.plot(central, y, ls="", zorder=5, **_marked(NAVY, "s"))
    values = [measured, low, central, high]
    start, end = min(0.0, np.nanmin(values)), max(1.0, np.nanmax(values))
    ax.set_xticks([t for t in MaxNLocator(5, steps=[1, 2, 2.5, 5, 10]).tick_values(start, end) if start <= t <= end * 1.02])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: mw(v)))
    ax.grid(True, axis="x")
    ax.axvline(0, color=FAINT, lw=0.9)
    ax.set_xlim(start - 0.02 * (end - start), start + (end - start) / 0.66)  # the right third holds the values
    ax.set_yticks(y, [row[0] for row in rows], fontsize=9)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    columns = [(0.84, "Central", [mw(v, True) for v in central]),
               (1.0, "Low to High", [f"{mw(a)} to {mw(b)}" for a, b in zip(low, high)])]
    if np.isfinite(measured).any():
        columns.insert(0, (0.745, "Measured", [mw(v, True) for v in measured]))
    for x, head, values in columns:
        ax.text(x, len(rows) - 0.32, head, transform=ax.get_yaxis_transform(), ha="right", va="bottom", fontsize=8.5, color=SOFT)
        for spot, text in zip(y, values):
            ax.text(x, spot, text, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9,
                    fontweight="bold" if head == "Central" else "normal")


CHARTS: dict[str, Callable[[Facts], Figure]] = {
    "regional_horizon_grid": _regional_horizon_grid,
    "remaining_addback_curves": _remaining_addback_curves,
    "regime_washout_vs_spike": _regime_washout_vs_spike,
    "half_hour_evening_profiles": _half_hour_evening_profiles,
    "archetypes_and_price_tiers": _archetypes_and_price_tiers,
    "commissioning_scenario_impact": _commissioning_scenario_impact,
}


def build_charts(bundle: AnalysisBundle, out_dir: Path) -> dict[str, Path]:
    """Draw every chart into `out_dir` and return the file for each chart key."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    facts, paths = Facts(bundle), {}
    with matplotlib.rc_context(STYLE):
        for key, draw in CHARTS.items():
            paths[key] = out_dir / f"{key}.png"
            draw(facts).savefig(paths[key], dpi=160, metadata={"Software": None})
    return paths
