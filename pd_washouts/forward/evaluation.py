"""Score discrete demand-offset scenarios on held-out, paired PD vintages."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations, product
from math import isfinite
from statistics import fmean, median, pstdev

from ..prices import REGIONS
from .market import IDS
from .cap import quarter

GRID = (-1000, -500, -200, -100, 0, 100, 200, 500)
MODELS = ("raw", "history", "A_lo", "A_hi", "B_lo", "B_hi")


def _finite(x):
    return isinstance(x, (int, float)) and isfinite(x)


@dataclass(frozen=True)
class Outcome:
    price: float
    cap: float
    below: bool

    @classmethod
    def pd(cls, price, contract, j):
        return cls(price, contract.pd(price, j), price < 300)

    @classmethod
    def block(cls, prices, contract, j):
        if prices and len(prices) == 6 and all(map(_finite, prices)):
            return cls(fmean(prices), contract.realised(prices, j), max(prices) < 300)
        return None


@dataclass
class Scores:
    n: int = 0
    brier: float = 0
    crps: float = 0
    cap_error: float = 0
    bins: dict = field(default_factory=lambda: defaultdict(lambda: [0, 0]))

    def add(self, ensemble, actual):
        share = fmean(x.below for x in ensemble)
        self.bins[share][0] += actual.below
        self.bins[share][1] += 1
        self.n += 1
        self.brier += (share - actual.below) ** 2
        self.cap_error += abs(fmean(x.cap for x in ensemble) - actual.cap)
        # E|X-y| - 0.5 E|X-X'| for equally weighted draws, including tied days.
        spread = sum(abs(a.price - b.price) for a, b in combinations(ensemble, 2))
        self.crps += (
            fmean(abs(x.price - actual.price) for x in ensemble)
            - spread / len(ensemble) ** 2
        )

    def result(self, name):
        # A tie leaves the all-six-below call unmade.
        calls = sum(n for p, (_, n) in self.bins.items() if p > 0.5)
        hits = sum(hit for p, (hit, _) in self.bins.items() if p > 0.5)
        below = sum(hit for hit, _ in self.bins.values())
        return dict(
            id=name,
            n=self.n,
            calls=calls,
            hits=hits,
            below=below,
            falseAlerts=calls - hits,
            recall=hits / below if below else None,
            precision=hits / calls if calls else None,
            brier=self.brier / self.n if self.n else None,
            crps=self.crps / self.n if self.n else None,
            capMAE=self.cap_error / self.n if self.n else None,
            reliability=[[p, hit / n, n] for p, (hit, n) in sorted(self.bins.items())],
        )


def _forecasts(line, profile, prior, contract, j):
    forecasts = dict(raw=Outcome.pd(line[4], contract, j), history=prior)
    for measure in ("A", "B"):
        mw = profile[measure]
        lo = max(0, bisect_right(GRID, mw) - 1)
        hi = min(len(GRID) - 1, bisect_left(GRID, mw))
        forecasts[measure + "_lo"] = Outcome.pd(line[lo], contract, j)
        forecasts[measure + "_hi"] = Outcome.pd(line[hi], contract, j)
    return forecasts


def _reference(data, region, index):
    matched, rows = {}, defaultdict(list)
    for day in data["refs"]:
        for run in data["days"][day]["runs"]:
            for p in run["points"]:
                key = f"{region}/{p['j']}/{run['k']}"
                profile = data["history"][day]["series"].get(key)
                if (
                    not profile
                    or not profile["units"]
                    or profile["seq"] != run["seq"]
                    or run["issue"] >= p["gate"]
                    or not all(_finite(profile[t]) for t in ("A", "B"))
                ):
                    continue
                pd = p["z"][0][index]
                matched[day, p["j"], run["k"]] = (pd, profile, run)
                if pd != 300:
                    rows[day, pd > 300].append(profile)
    states = [
        dict(
            day=day,
            spike=spike,
            n=len(profiles),
            A=median(p["A"] for p in profiles),
            B=median(p["B"] for p in profiles),
        )
        for (day, spike), profiles in sorted(rows.items())
    ]
    return matched, states


def _within(matched, days):
    """Exact unit × delivery × lead strata, with a separate intercept per stratum."""
    strata = defaultdict(list)
    for (day, j, k), (pd, profile, _) in matched.items():
        if pd != 300:
            for uid, _, _, a, b in profile["units"]:
                strata[uid, j, k].append((day, pd > 300, a, b))

    def fit(omit):
        num_a = num_b = den = 0
        n = count = 0
        units = set()
        for (uid, _, _), obs in strata.items():
            rows = [row for row in obs if row[0] != omit]
            spikes = sum(r[1] for r in rows)
            if not 0 < spikes < len(rows):
                continue
            count += 1
            units.add(uid)
            n += len(rows)
            share = spikes / len(rows)
            for _, spike, a, b in rows:
                residual = spike - share
                den += residual**2
                num_a += residual * a
                num_b += residual * b
        return dict(
            n=n,
            units=len(units),
            strata=count,
            A=num_a / den if den else None,
            B=num_b / den if den else None,
        )

    full = fit(None)
    omission = {day: fit(day) for day in days}
    # With three dates, a two-date resample doubles one date in every
    # identifying stratum. That scales every pair equally, preserving its fit.
    draws = []
    for sample in product(days, repeat=3):
        missing = set(days).difference(sample)
        if len(missing) > 1:
            continue
        estimate = omission[missing.pop()] if missing else full
        if estimate["strata"]:
            draws.append(estimate)
    bootstrap = dict(
        draws=27,
        identified=len(draws),
        seA=pstdev(r["A"] for r in draws) if draws else None,
        seB=pstdev(r["B"] for r in draws) if draws else None,
    )
    return dict(
        **full,
        omit=[dict(day=day, **estimate) for day, estimate in omission.items()],
        bootstrap=bootstrap,
    )


def _prices(data, day):
    prefix = "PUBLIC_PRICES_" + day.replace("-", "")
    files = [
        f
        for f in data["sources"]
        if f["kind"] == "prices" and f["file"].startswith(prefix)
    ]
    return files[0] if len(files) == 1 else {}


def _region(data, held, region, i, p5):
    refs = data["refs"]
    files = {day: _prices(data, day) for day in refs}
    matched, states = _reference(data, region, i)
    samples = {
        key: {name: Scores() for name in MODELS}
        for key in ("scores", "edgeScores", "stateScores", "p5Scores", "spikeScores")
    }
    samples["p5Scores"]["p5"] = Scores()
    count = dict(
        n=0,
        early=0,
        late=0,
        rawSpikes=0,
        missedSpikes=0,
        overflow=0,
        received=0,
        scoredSpikes=0,
        stateSpikes=0,
    )
    deliveries, spikes = set(), set()

    def record(key, cases, actual, near=None):
        for name, scores in samples[key].items():
            ensemble = [near] if name == "p5" else [case[name] for case in cases]
            scores.add(ensemble, actual)

    contract = quarter(data["hold"])
    for run in held["runs"]:
        issue, k = run["issue"], run["k"]
        eligible = [d for d in refs if data["history"][d]["published"] <= issue]
        for p in run["points"]:
            j = p["j"]
            prices = held["actual"][str(j)][i]
            actual = Outcome.block(prices, contract, j)
            if not actual or issue >= p["gate"]:
                continue
            deliveries.add(j)
            if max(prices) > 300:
                spikes.add(j)
            base = p["z"][0][i]
            count["n"] += 1
            count["rawSpikes"] += base > 300
            count["missedSpikes"] += base < 300 < max(prices)
            if eligible not in (refs[:2], refs):
                continue
            count["early" if len(eligible) == 2 else "late"] += 1
            shocks = p["z"][1 + 7 * i : 8 + 7 * i]
            line = [row[i] for row in [*shocks[:4], p["z"][0], *shocks[4:]]]
            cases, same = [], []
            receipts = [run["receipt"]]
            outside = False
            for day in eligible:
                entry = matched.get((day, j, k))
                prior = Outcome.block(
                    data["days"][day]["actual"][str(j)][i], contract, j
                )
                file = files[day]
                if (
                    not entry
                    or not prior
                    or not file.get("issue")
                    or file["issue"] > issue
                ):
                    break
                pd, profile, old = entry
                if old["issue"] > issue:
                    break
                receipts.extend(
                    (
                        data["history"][day]["receipt"],
                        file.get("receipt"),
                        old["receipt"],
                    )
                )
                outside |= any(
                    not GRID[0] <= profile[t] <= GRID[-1] for t in ("A", "B")
                )
                case = _forecasts(line, profile, prior, contract, j)
                cases.append(case)
                if (base < 300 and pd < 300) or (base > 300 and pd > 300):
                    same.append(case)
            if len(cases) != len(eligible):
                continue
            count["received"] += all(t and t <= issue for t in receipts)
            record("edgeScores", cases, actual)
            if base > 300:
                record("spikeScores", cases, actual)
            if k == j - 2:
                near = p5.get(f"{region}/{j}", {})
                forecast = Outcome.block(near.get("prices"), contract, j)
                if forecast and near.get("issue") and near["issue"] <= issue:
                    record("p5Scores", cases, actual, forecast)
            if outside:
                count["overflow"] += 1
                continue
            record("scores", cases, actual)
            count["scoredSpikes"] += base > 300
            if same:
                record("stateScores", same, actual)
                count["stateSpikes"] += base > 300

    result = {
        key: [s.result(name) for name, s in models.items()]
        for key, models in samples.items()
    }
    return dict(
        **count,
        **result,
        deliveryCount=len(deliveries),
        actualSpikes=len(spikes),
        excluded=count["n"] - samples["scores"]["raw"].n,
        states=states,
        within=_within(matched, refs),
    )


def evaluate(data, p5=None):
    """Rebuild the held-out publication proxy from the dated source snapshot."""
    day = data.get("hold")
    if not day or day not in data["days"]:
        return dict(day=day, switch=None, status="No held-out day", regions={})
    if data["ids"] != IDS:
        raise ValueError("Unexpected demand-offset scenario order")
    refs = data["refs"]
    if len(refs) != 3 or sorted(set(refs)) != refs or refs[-1] >= day:
        raise ValueError("Holdout needs three separate earlier dates")
    return dict(
        day=day,
        switch=data["history"][refs[-1]]["published"],
        status="Historical publication proxy",
        regions={
            region: _region(data, data["days"][day], region, i, p5 or {})
            for i, region in enumerate(REGIONS)
        },
    )
