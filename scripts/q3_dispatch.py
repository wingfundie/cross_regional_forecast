"""Two-node offer dispatch with signed parallel bounds and a prescribed Victorian exchange."""

import json
import numpy as np
import pandas as pd
from q3_dispatch_inputs import DATA, CACHE, OUT, sha
from q3_dispatch_stack import GRID, DETAIL_URL
from scipy.optimize import linprog

FACTORS = ["QNI", "Terranora", "VNI"]
PROFILES = OUT.parent / "QNI_limits" / "forecast_profiles.csv"
NATIVE = DATA / "forecast_experiments/congestion_drivers/native"
PARTS = [NATIVE / f"2026-{key}.parquet" for key in ["07", "08", "09", "10-01"]]
MARKET_DAY = (GRID - pd.Timedelta("4h5min")).normalize()
M = np.arange(len(GRID))
ORDER = ["P", "Q", "T", "QT", "V", "QV", "TV", "ALL"]


def observed():
    d = pd.concat([pd.read_parquet(p) for p in PARTS]).loc[GRID]
    fields = ["NSW.price", "QLD.price", "VNI.flow"] + [
        link + "." + field for link in ["QNI", "Directlink"] for field in ["flow", "lower", "upper"]
    ]
    d = d[fields].astype(float)
    assert d.index.equals(GRID) and np.isfinite(d).all().all()
    d.columns = ["nsw", "qld", "vni", "qni", "ql", "qu", "ter", "tl", "tu"]
    d["flow"] = d.qni + d.ter
    return d.reset_index(drop=True)


def scenarios(d):
    p = pd.read_csv(PROFILES)
    k = ["month", "day_type", "slot"]
    clock = pd.MultiIndex.from_arrays(
        [
            MARKET_DAY.strftime("%Y-%m"),
            np.where(MARKET_DAY.weekday < 5, "weekday", "weekend"),
            GRID.ceil("30min").strftime("%H:%M"),
        ],
        names=k,
    )

    def profile(link, target, method):
        rows = p[(p.link == link) & (p.target == target)].set_index(k)
        out = rows[method].reindex(clock).to_numpy()
        assert np.isfinite(out).all()
        return out

    def bounds(link, u, lower_bound=None, mag=False):
        return (
            -profile(link, "import_magnitude" if mag else "import_signed", lower_bound or u),
            profile(link, "export", u),
        )

    def oracle(lower_bound, u, f):
        bad = lower_bound > u
        return np.where(bad, f, lower_bound), np.where(bad, f, u)

    def vni(method):
        return profile("VIC1-NSW1", "flow", method)

    q, t = "NSW1-QLD1", "N-Q-MNSP1"
    qp, tp, vp = bounds(q, "persistence"), bounds(t, "persistence"), vni("persistence")
    qr, tr, vr = (
        bounds(q, "two_years_p50"),
        bounds(t, "latest_120d_p50", "latest_90d_mean"),
        vni("two_years_mean"),
    )
    qa, ta, va = oracle(d.ql, d.qu, d.qni), oracle(d.tl, d.tu, d.ter), d.vni.to_numpy()
    cases = {
        label: (qr if mask & 1 else qp, tr if mask & 2 else tp, vr if mask & 4 else vp)
        for mask, label in enumerate(ORDER)
    }
    cases.update(
        observed_inputs=(qa, ta, va),
        actual_QNI=(qa, tr, vr),
        actual_Terranora=(qr, ta, vr),
        actual_VNI=(qr, tr, va),
        QNI_90d=(bounds(q, "latest_90d_mean"), tr, vr),
        Terranora_two_year=(qr, bounds(t, "two_years_p50"), vr),
        Terranora_90d=(qr, bounds(t, "latest_90d_mean"), vr),
        VNI_90d=(qr, tr, vni("latest_90d_mean")),
        import_magnitudes=(
            bounds(q, "two_years_p50", mag=True),
            bounds(t, "latest_120d_p50", "latest_90d_mean", True),
            vr,
        ),
        rated_zero=(bounds(q, "rated"), bounds(t, "rated"), np.zeros(len(GRID))),
    )
    for key, (qb, tb, v) in cases.items():
        assert (qb[0] <= qb[1]).all() and (tb[0] <= tb[1]).all(), key
    return cases


class Stack:
    """Integrated merit order, with equal-price blocks shared by available quantity."""

    def __init__(self, b):
        blocks = b[["i", "price", "amount"]].copy()
        blocks["north"] = b.amount * b.nsw
        blocks["battery"] = b.amount * b.bdu
        g = blocks.groupby(["i", "price"], as_index=False, sort=True)[
            ["amount", "north", "battery"]
        ].sum()
        assert g.i.nunique() == len(GRID)
        g["cost"] = g.price * g.amount
        cols = ["amount", "north", "battery", "cost"]
        c = g.groupby("i")[cols].cumsum()
        self.cum = c.to_numpy()
        self.end = self.cum[:, 0]
        self.price = g.price.to_numpy()
        self.rates = g[cols].to_numpy() / g.amount.to_numpy()[:, None]
        self.idx = g.i.to_numpy()
        self.total = c.amount.groupby(g.i).max().to_numpy()
        assert self.total.max() < 100000
        self.lookup = self.idx * 100000.0 + self.end

    def at(self, mw):
        request = np.clip(mw, 0, self.total)
        idx = np.searchsorted(self.lookup, M * 100000.0 + request)
        assert np.array_equal(self.idx[idx], M)
        values = self.cum[idx] - (self.end[idx] - request)[:, None] * self.rates[idx]
        return self.price[idx], values


def clear(stacks, b, d, cases):
    all_stack, n, q = stacks
    # Residual demand includes the historical losses and all unchanged injections.
    rn = (b.n_target - b.n_floor - d.flow + d.vni).to_numpy()
    rq = (b.q_target - b.q_floor + d.flow).to_numpy()
    results = {}
    for label, ((ql, qu), (tl, tu), v) in cases.items():
        low, high = ql + tl, qu + tu
        need = rn - v
        total = need + rq
        marginal, pooled = all_stack.at(total)
        f0 = pooled[:, 1] - need
        f = np.clip(f0, low, high)
        nn, qq = need + f, rq - f
        pn, nval = n.at(nn)
        pq, qval = q.at(qq)
        slack = np.abs(nn - nval[:, 0]) + np.abs(qq - qval[:, 0])
        feasible = slack <= 1e-5
        bound = np.abs(f - f0) > 1e-6
        pn = np.where(feasible, np.where(bound, pn, marginal), np.nan)
        pq = np.where(feasible, np.where(bound, pq, marginal), np.nan)
        result = pd.DataFrame(
            dict(
                flow=f,
                nsw=pn,
                qld=pq,
                vni=v,
                lower=low,
                upper=high,
                slack=slack,
                bound=bound.astype(int),
                nsw_output=nval[:, 0] + b.n_floor,
                qld_output=qval[:, 0] + b.q_floor,
                nsw_battery=nval[:, 2] + b.n_battery_floor,
                qld_battery=qval[:, 2] + b.q_battery_floor,
                variable_bid_cost=nval[:, 3] + qval[:, 3],
            )
        )
        assert np.allclose(
            result.nsw_output[feasible], (b.n_target - d.flow + d.vni - v + f)[feasible], atol=1e-5
        )
        assert np.allclose(result.qld_output[feasible], (b.q_target + d.flow - f)[feasible], atol=1e-5)
        results[label] = result
    return results, rn, rq


def audit(blocks, results, rn, rq, tag):
    # Independent LP with one variable per offered band and one for the border exchange.
    rng = np.random.default_rng(20260930)
    checks = []
    for label, x in results.items():
        ixs = []
        for flag in [0, 1]:
            subset = x.index[(x.slack <= 1e-5) & x.bound.eq(flag)]
            ixs.extend(rng.choice(subset, min(12, len(subset)), replace=False))
        for i in ixs:
            z = blocks.loc[i]
            row = x.loc[i]
            A = np.array([np.r_[z.nsw.astype(float), -1], np.r_[(~z.nsw).astype(float), 1]])
            price = np.r_[z.price, 0]
            cap = np.column_stack([np.r_[np.zeros(len(z)), row.lower], np.r_[z.amount, row.upper]])
            lp = linprog(price, A_eq=A, b_eq=[rn[i] - row.vni, rq[i]], bounds=cap, method="highs")
            assert lp.success and abs(lp.fun - row.variable_bid_cost) < 0.01, (label, i, lp.message)
            checks.append(
                dict(
                    case=label,
                    time=GRID[i],
                    cost_error=abs(lp.fun - row.variable_bid_cost),
                    price_error=max(abs(lp.eqlin.marginals - [row.nsw, row.qld])),
                )
            )
    pd.DataFrame(checks).to_csv(OUT / f"{tag}_lp_checks.csv", index=False)
    print("LP validation", len(checks), pd.DataFrame(checks).max(numeric_only=True).to_dict())


def run(tag):
    d = observed()
    b = pd.concat([pd.read_parquet(CACHE / f"{tag}_balance{m}.parquet") for m in [7, 8, 9]])
    assert np.array_equal(b.index, M)
    blocks = pd.concat(
        [pd.read_parquet(CACHE / f"{tag}_blocks{m}.parquet") for m in [7, 8, 9]], ignore_index=True
    )
    stacks = [Stack(g) for g in [blocks, blocks[blocks.nsw], blocks[~blocks.nsw]]]
    cases = scenarios(d)
    results, rn, rq = clear(stacks, b, d, cases)
    audit(blocks.set_index("i").sort_index(), results, rn, rq, tag)
    for name, x in results.items():
        ok = x.slack <= 1e-5
        print(
            name,
            "infeasible",
            (~ok).sum(),
            "10/35",
            (
                (x.nsw.sub(d.nsw).abs() <= 10)
                & (x.qld.sub(d.qld).abs() <= 10)
                & (x.flow.sub(d.flow).abs() <= 35)
            ).sum(),
            "MAE",
            x[["nsw", "qld", "flow"]][ok]
            .sub(d[["nsw", "qld", "flow"]][ok])
            .abs()
            .mean()
            .round(2)
            .to_dict(),
        )
    pd.concat(results, axis=1).set_axis(GRID).to_parquet(CACHE / f"{tag}_dispatch.parquet")
    pd.concat([d, b], axis=1).set_axis(GRID).to_parquet(CACHE / f"{tag}_physical.parquet")
    receipts = [dict(file=f.stem, **json.loads(f.read_text())) for f in sorted(CACHE.glob("*.json"))]
    for rec in receipts:
        assert rec["output_sha256"] == sha((CACHE / (rec["file"] + ".parquet")).read_bytes())
    for f in PARTS + [PROFILES, CACHE / "DUDETAIL.zip"]:
        receipts.append(
            dict(
                file=f.name,
                source=DETAIL_URL
                if f.name == "DUDETAIL.zip"
                else (f.relative_to(DATA.parent) if f.is_absolute() else f).as_posix(),
                bytes=f.stat().st_size,
                sha256=sha(f.read_bytes()),
            )
        )
    pd.DataFrame(receipts).to_csv(OUT / "sources.csv", index=False)


if __name__ == "__main__":
    import sys

    for tag in sys.argv[1:] or ["fixed", "flex"]:
        run(tag)
