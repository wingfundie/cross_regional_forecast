"""Price exposure and transfer exposure, kept separate down to the dispatch interval."""

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from nemic.attribution.common import CAP_STRIKE, DIRECTIONS
from nemic.attribution.report import MAIN, aud, interval_panel, pct

SOURCES = [
    (
        "bridge",
        "Quarterly bridge from a signed average to positive directional pool cash",
        "evidence/report_flow_price_bridge.csv",
    ),
    (
        "flowbins",
        "Transfer distribution by destination spread bucket",
        "evidence/report_flow_price_buckets.csv",
    ),
    (
        "geometry",
        "Illustrative lossless five-minute settlement payoffs",
        "evidence/report_payoff_geometry.csv",
    ),
]


def bridge(m):
    rows, bins = [], []
    for d in MAIN:
        _, _, origin, dest = DIRECTIONS[d]
        s = m[dest] - m[origin]
        f = m[d + "_flow"]
        t = pd.DataFrame(
            dict(
                quarter=m.quarter,
                flow=f,
                spread=s,
                product=f * s / 12,
                forward=f.clip(lower=0) * s.clip(lower=0) / 12,
                pool=m[d + "_pos"],
            )
        )
        g = t.groupby("quarter", observed=True)
        q = g.agg(
            intervals=("pool", "size"),
            mean_flow=("flow", "mean"),
            mean_spread=("spread", "mean"),
            joint_aud=("product", "sum"),
            forward_aud=("forward", "sum"),
            pool_aud=("pool", "sum"),
        )
        q["separate_means_aud"] = q.intervals / 12 * q.mean_flow * q.mean_spread
        rows.append(q.assign(direction=d).reset_index())
        cuts = [-np.inf, 0, 10, 50, 100, 300, np.inf]
        for bucket, x in t.groupby(pd.cut(s, cuts), observed=True):
            bins.append(
                dict(
                    direction=d,
                    bucket=str(bucket),
                    intervals=len(x),
                    p10=x.flow.quantile(0.1),
                    median=x.flow.median(),
                    p90=x.flow.quantile(0.9),
                    mean=x.flow.mean(),
                )
            )
    return pd.concat(rows, ignore_index=True), pd.DataFrame(bins)


def render(r, ev):
    r.section("ch01-mechanics", "What a unit buys: the settlement interval before the quarter")
    r.p(
        "A regional swap pays on a difference between prices. A settlements residue auction (SRA) unit buys a fraction of a directional pool. The price difference matters to both, but a swap specifies the megawatts in advance and the pool does not. The same NSW price spike can settle both import swaps identically on the NSW leg and leave the Victorian and Queensland units with quite different cash.",
        "sra",
        "v3",
    )
    r.callout(
        "MECHANISM",
        "Price each transfer before adding the quarter",
        "Ignoring losses, a forward transfer of F megawatts for five minutes at a destination premium of S dollars per megawatt-hour earns F × S / 12 dollars. Settlement values energy entering and leaving the link at different regional prices, with metering and loss allocation on each asset. The positive directional amount, not a flat block of nominal capacity, is the base for the unit entitlement.",
        "sra",
        "v3",
    )
    r.p(
        "For one asset, let F be signed metered flow towards the destination, L the MW losses and s the share of losses allocated to the origin. The receiving end values F − (1 − s)L at the destination price; the sending end values F + sL at the origin price. Subtract the sending-end value from the receiving-end value and divide by 12 for five-minute dollars. The ledger then allocates residue by direction. Even equal prices can therefore leave a loss term.",
        "sra",
        "v3",
    )
    r.p(
        "The Victoria–NSW border has one regulated corridor. Queensland–NSW pools QNI with Terranora; Victoria–SA pools Heywood with Murraylink. Asset flows need not have the same sign. A signed regional net transfer cannot reconstruct two asset-level meters, their loss factors or the directional allocation. The mainland results therefore use the positive settlement ledger and the quarter’s dated unit fraction. A counter-price transfer can produce negative residue without becoming an equal negative payment by the unit holder.",
        "v3",
        "sra",
        "bands",
    )
    q, b = bridge(interval_panel())
    r.derive(q, "flow_price_bridge")
    r.derive(b, "flow_price_buckets")
    r.subsection("ch01-averages", "Why the average spread times average flow is not even the lossless answer")
    r.p(
        "Consider two five-minute transfers: 600 MW at A$10/MWh, then 60 MW at A$100/MWh. Each earns A$500 before losses. Pricing the mean 330 MW at the mean A$55/MWh for ten minutes gives A$3,025, not A$1,000. This is not a transmission-loss error. It arises because the wider spread occurred when fewer megawatts crossed. If the widest spread instead accompanied the largest flow, the error would change sign."
    )
    sums = q.groupby("direction").sum(numeric_only=True).reindex(MAIN)
    r.table(
        "Four calculations on the same clock",
        "A$ million, summed across quarters. Signed all-flow diagnostics are identical in the two directions of a border because both signs reverse. The forward proxy and pool are directional.",
        [
            "Direction",
            "Product of quarterly means",
            "Interval signed products",
            "Forward, positive spread only",
            "Positive ledger",
        ],
        [
            [d, *(f"{v[c]/1e6:,.1f}" for c in ("separate_means_aud", "joint_aud", "forward_aud", "pool_aud"))]
            for d, v in sums.iterrows()
        ],
        "bridge",
    )
    v = sums.loc["QLDNSW"]
    r.p(
        f"On Queensland–NSW, pairing price and flow before summing changes the signed result by {aud((v.joint_aud-v.separate_means_aud)/1e6,1)} million. That is the within-quarter covariance term, not money owed to either direction. Taking only forward MW and positive price differences gives {aud(v.forward_aud/1e6,1)} million for Queensland to NSW. The difference from the ledger includes losses, the use of net rather than individual asset flow and the pool’s sign convention; it cannot be labelled pure congestion or pure loss rent.",
        "bridge",
    )
    fig = Figure(figsize=(8.5, 4), layout="constrained")
    ax = fig.subplots()
    for d in ("QLDNSW", "VICNSW"):
        h = q[q.direction == d].sort_values("quarter")
        i = np.arange(len(h))
        ax.plot(i, (h.joint_aud - h.separate_means_aud) / 1e6, label=d)
    ax.set_xticks(i[::3], h.quarter.astype(str).iloc[::3])
    ax.set(xlabel="Delivery quarter", ylabel="Pairing effect on signed cash (A$m)")
    ax.legend()
    r.figure(
        fig,
        "What changes when each price is paired with its own five-minute flow?",
        "Signed two-way transfer, before losses. Positive means the paired calculation exceeded the product of the quarterly averages. This is not a holder’s payout.",
        "bridge",
    )
    r.p(
        "The sign depends on the ordering of events. A wide destination premium as transfer rises contributes differently from the same premium while transfer collapses. During origin scarcity, both signed quantities can reverse. Their product can then be positive while the named forward pool receives nothing. A price correlation alone cannot identify the directional cash."
    )
    fig = Figure(figsize=(9, 4), layout="constrained")
    ax = fig.subplots()
    labels = ["≤0", "0–10", "10–50", "50–100", "100–300", ">300"]
    for d in ("QLDNSW", "VICNSW"):
        h = b[b.direction == d]
        ax.plot(range(len(h)), h["median"], label=d)
    ax.set_xticks(range(len(labels)), labels)
    ax.set(xlabel="Destination less origin price (A$/MWh)", ylabel="Median signed import (MW)")
    ax.legend()
    r.figure(
        fig,
        "NSW import volume changes with the price difference",
        "Median signed five-minute flow including reversals; bucket counts and P10/P90 in the download.",
        "flowbins",
    )
    for d, origin in [("VICNSW", "Victoria"), ("QLDNSW", "Queensland")]:
        h = b[b.direction == d].iloc[-1]
        r.p(
            f'When NSW exceeded {origin} by more than A$300/MWh, median flow into NSW was {h["median"]:,.0f} MW. The middle 80% of the {h.intervals:,} intervals ran from {h.p10:,.0f} to {h.p90:,.0f} MW. The spread bucket describes the price outcome, not which limit bound, but the range measures the volume risk a flat spread position cannot absorb.',
            "flowbins",
        )
    r.subsection("ch01-strip", "Two different ways of cutting at A$300")
    r.p(
        "For each region, the price is exactly its lesser of spot and A$300 plus its excess above A$300. Subtract origin from destination in each term. Selling one MW of the destination cap and buying one MW of the origin cap against one MW of long base spread leaves the clipped price difference. Negative spot prices stay negative; no floor is applied. This is an identity of settlement legs, before entry prices, not an empirical hedge ratio.",
        "bands",
        "v3",
    )
    prices = np.array([-50, 100, 300, 500, 1000])
    rows = []
    for po in prices:
        for pdst in prices:
            s = pdst - po
            tail = max(pdst - CAP_STRIKE, 0) - max(po - CAP_STRIKE, 0)
            for flow in (0, 60, 600):
                rows.append((po, pdst, flow, s, s - tail, tail, flow * max(s, 0) / 12))
    z = r.derive(
        pd.DataFrame(
            rows,
            columns=["origin", "dest", "forward_mw", "swap", "clipped", "capcap", "positive_pool_proxy_aud"],
        ),
        "payoff_geometry",
    )
    fig = Figure(figsize=(8, 4), layout="constrained")
    ax = fig.subplots()
    grid = z[z.forward_mw == 0].pivot(index="dest", columns="origin", values="capcap")
    im = ax.imshow(grid, origin="lower", aspect="auto", cmap="RdBu_r", vmin=-700, vmax=700)
    fig.colorbar(im, ax=ax, label="Long cap difference (A$/MWh)")
    ax.set_xticks(range(len(prices)), prices)
    ax.set_yticks(range(len(prices)), prices)
    ax.set(xlabel="Origin spot (A$/MWh)", ylabel="Destination spot (A$/MWh)")
    r.figure(
        fig,
        "The cap spread depends on two prices and no power flow",
        "Illustrative grid. Equal spacing indicates cases, not a continuous price scale.",
        "geometry",
    )
    r.p(
        "At origin A$100 and destination A$500, the A$400 swap difference contains A$200 of clipped spread and A$200 of cap difference. Yet every dollar of SRA cash earned in that interval is tagged as cap-band cash in this study. The tag answers “when was the pool paid?” It does not say that every dollar would vanish if the two prices were capped at A$300. Repricing on fixed flow is a different experiment again.",
        "geometry",
        "bands",
    )
    fig = Figure(figsize=(8, 3.7), layout="constrained")
    ax = fig.subplots()
    for flow, h in z[z.origin == 100].groupby("forward_mw"):
        ax.plot(h.swap, h.positive_pool_proxy_aud, label=f"{flow} MW")
    ax.set(xlabel="Destination less origin (A$/MWh)", ylabel="Positive proxy (A$/5 min)")
    ax.legend(ncol=3)
    r.figure(
        fig,
        "The same prices can leave the unit with no transfer behind it",
        "Illustrative fixed forward flows before losses and unit allocation; origin A$100/MWh.",
        "geometry",
    )
    r.callout(
        "TAKEAWAY",
        "Strip the price leg exactly; test the unit hedge empirically",
        "A cap-cap trade removes the upper price leg of a matched swap. It only offsets part of a directional unit’s exposure, because the unit pays on variable volume and only its share of the pool. First write down the gross unit and cap settlements on the same clock. Only then add premiums, funding and the auction purchase price.",
        "sra",
        "geometry",
    )
