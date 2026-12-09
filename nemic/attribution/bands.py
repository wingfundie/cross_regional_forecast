"""Residue bands per direction, day and block (step 1) and the check against published findings (step 6)."""
import json
import re

import numpy as np
import pandas as pd

from nemic.attribution.common import CAP_STRIKE, DIRECTIONS, NOTIONAL_BEFORE, ROOT, interval_start
from nemic.congestion.quarter import unit_terms

BANDS = ("energy", "cap")
SUBSTATES = ("dest_only", "both", "origin_only")
BASSLINK_NOTIONAL_UNITS = 500
SEPARATION_AUD = 1.0
V3 = ROOT / "reports/interregional_valuation_research_v3/evidence"
DRIVERS = ROOT / "reports/congestion_drivers/evidence"
FLAG_PP = 1.0
FLAG_REL = 0.02


def unit_proportion(direction, quarter):
    terms = unit_terms(quarter, quarter.end_time, direction)
    if terms is None:
        return 1 / BASSLINK_NOTIONAL_UNITS, True
    return terms[1], False


def notional_mask(index, direction):
    cutoff = NOTIONAL_BEFORE.get(direction)
    return np.zeros(len(index), bool) if cutoff is None else np.asarray(interval_start(index) < pd.Timestamp(cutoff))


def interval_terms(market, ledger, direction):
    """Five-minute spread, flow, cash and band masks for one direction."""
    border, sign, origin, dest = DIRECTIONS[direction]
    po, pd_ = market[origin].to_numpy(), market[dest].to_numpy()
    s = pd_ - po
    v = sign * ledger[f"{border}_netflow"].to_numpy()
    cash = ledger[f"{direction}_pos"].to_numpy()
    cap = (po > CAP_STRIKE) | (pd_ > CAP_STRIKE)
    sub = {"dest_only": (pd_ > CAP_STRIKE) & (po <= CAP_STRIKE),
           "both": (pd_ > CAP_STRIKE) & (po > CAP_STRIKE),
           "origin_only": (po > CAP_STRIKE) & (pd_ <= CAP_STRIKE)}
    return po, pd_, s, v, cash, {"energy": ~cap, "cap": cap}, sub


def residue_bands(market, ledger):
    """One row per direction, day and block. Means are over the day-block; band metrics over band intervals."""
    frames = []
    for d in DIRECTIONS:
        po, pdst, s, v, cash, bands, sub = interval_terms(market, ledger, d)
        sep = (s > SEPARATION_AUD) & (v > 0)
        cols = {"intervals": np.ones(len(s), int), "swap_spread": s,
                "clipped_spread": np.minimum(pdst, CAP_STRIKE) - np.minimum(po, CAP_STRIKE),
                "capcap_spread": np.maximum(pdst - CAP_STRIKE, 0) - np.maximum(po - CAP_STRIKE, 0),
                "dest_cap_payout": np.maximum(pdst - CAP_STRIKE, 0), "mean_flow": v,
                "origin_price": po, "dest_price": pdst, "notional": notional_mask(market.index, d)}
        for band, mask in bands.items():
            hit = mask & sep
            cols[f"{band}_intervals"] = mask
            cols[f"{band}_sep_intervals"] = hit
            cols[f"{band}_severity"] = np.where(hit, s, 0.0)
            cols[f"{band}_volume"] = np.where(hit, v, 0.0)
            cols[f"{band}_lossless_aud"] = np.where(hit, s * v / 12, 0.0)
            cols[f"{band}_cash_aud"] = np.where(mask, cash, 0.0)
        for name, mask in sub.items():
            cols[f"cap_{name}_intervals"] = mask
            cols[f"cap_{name}_cash_aud"] = np.where(mask, cash, 0.0)
        g = pd.DataFrame(cols).groupby([market.day.to_numpy(), market.block.to_numpy()]).sum()
        g.index.names = ["day", "block"]
        n = g.intervals
        for c in ("swap_spread", "clipped_spread", "capcap_spread", "dest_cap_payout", "mean_flow", "origin_price", "dest_price"):
            g[c] = g[c] / n
        for band in BANDS:
            sep_n = g[f"{band}_sep_intervals"]
            g[f"{band}_frequency"] = sep_n / n
            g[f"{band}_severity"] = g[f"{band}_severity"] / sep_n.where(sep_n > 0)
            g[f"{band}_volume"] = g[f"{band}_volume"] / sep_n.where(sep_n > 0)
            g[f"{band}_loss_and_other_aud"] = g[f"{band}_lossless_aud"] - g[f"{band}_cash_aud"]
        g["notional"] = g.notional > 0
        g = g.reset_index()
        g.insert(0, "direction", d)
        g["quarter"] = g.day.dt.to_period("Q")
        props = {q: unit_proportion(d, q)[0] for q in g.quarter.unique()}
        g["unit_proportion"] = g.quarter.map(props).astype(float)
        g["cash_aud"] = g.energy_cash_aud + g.cap_cash_aud
        g["cash_per_unit_aud"] = g.cash_aud * g.unit_proportion
        frames.append(g)
    out = pd.concat(frames, ignore_index=True)
    out["direction"] = out.direction.astype("category")
    out["block"] = out.block.astype("category")
    return out


def _band_aggregate(g, band):
    sep = g[f"{band}_sep_intervals"].sum()
    return {"intervals": g[f"{band}_intervals"].sum(), "sep_intervals": sep,
            "frequency": sep / g.intervals.sum(),
            "severity": (g[f"{band}_severity"].fillna(0) * g[f"{band}_sep_intervals"]).sum() / sep if sep else np.nan,
            "volume": (g[f"{band}_volume"].fillna(0) * g[f"{band}_sep_intervals"]).sum() / sep if sep else np.nan,
            "lossless_aud": g[f"{band}_lossless_aud"].sum(), "cash_aud": g[f"{band}_cash_aud"].sum(),
            "loss_and_other_aud": g[f"{band}_loss_and_other_aud"].sum()}


def quarterly_bands(blocks, market, ledger):
    """Quarterly band evidence with the two reconciliation identities on the `all` rows."""
    ledger_q = {d: ledger[f"{d}_pos"].groupby(market.quarter.to_numpy()).sum() for d in DIRECTIONS}
    rows = []
    for (d, q), g in blocks.groupby(["direction", "quarter"], observed=True):
        prop, notional = unit_proportion(d, q)
        n = g.intervals.sum()
        base = {"direction": d, "quarter": str(q), "notional": notional, "quarter_intervals": n, "unit_proportion": prop}
        total = g.cash_aud.sum()
        for band in BANDS:
            agg = _band_aggregate(g, band)
            rows.append({**base, "band": band, "substate": "all", **agg,
                         "cash_share": agg["cash_aud"] / total if total else np.nan,
                         "cash_per_unit_aud": agg["cash_aud"] * prop})
        for sub in SUBSTATES:
            cash = g[f"cap_{sub}_cash_aud"].sum()
            rows.append({**base, "band": "cap", "substate": sub, "intervals": g[f"cap_{sub}_intervals"].sum(),
                         "cash_aud": cash, "cash_share": cash / total if total else np.nan, "cash_per_unit_aud": cash * prop})
        w = g.intervals / n
        means = {c: (g[c] * w).sum() for c in ("swap_spread", "clipped_spread", "capcap_spread", "dest_cap_payout", "mean_flow")}
        identity = (g.clipped_spread + g.capcap_spread - g.swap_spread).abs().max()
        ledger_total = ledger_q[d][q]
        rows.append({**base, "band": "all", "substate": "all", "intervals": n, "cash_aud": total, "cash_share": 1.0,
                     "cash_per_unit_aud": total * prop, **means, "ledger_total_aud": ledger_total,
                     "band_sum_minus_ledger_aud": total - ledger_total, "spread_identity_max_abs_error": identity,
                     "reconciled": bool(abs(total - ledger_total) <= 1e-6 * max(1.0, abs(ledger_total)) and identity <= 1e-9)})
    return pd.DataFrame(rows)


def _money(text):
    return float(re.sub(r"[^0-9.\-]", "", text.replace("\u2212", "-")))


def _check(check, direction, published, recomputed, kind, source, note=""):
    if kind == "pp":
        diff = recomputed - published
        flag = abs(diff) > FLAG_PP
    else:
        diff = recomputed / published - 1 if published else np.nan
        flag = bool(np.isfinite(diff) and abs(diff) > FLAG_REL)
    return {"check": check, "direction": direction, "published": published, "recomputed": recomputed,
            "difference": diff, "difference_unit": "percentage points" if kind == "pp" else "relative",
            "flag": flag, "published_source": source, "note": note}


def v3_state_shares(market, ledger, mlf):
    """v3 ch03 state split: coupled intervals are loss, the rest split energy/scarcity at A$300."""
    from nemic.valuation.evidence import MAIN_ASSET
    out = {}
    for d in ("VICNSW", "QLDNSW", "VICSA"):
        border, _, origin, dest = DIRECTIONS[d]
        asset = MAIN_ASSET[border]
        fr, to = {"VIC1-NSW1": ("VIC", "NSW"), "NSW1-QLD1": ("NSW", "QLD"), "V-SA": ("VIC", "SA")}[asset]
        coupled = ((market[to] - market[fr] * mlf[asset]).abs() <= np.maximum(0.01, 1e-4 * market[fr].abs())).to_numpy()
        cash = ledger[f"{d}_pos"].to_numpy()
        cap = ((market[origin] > CAP_STRIKE) | (market[dest] > CAP_STRIKE)).to_numpy()
        total = cash.sum()
        out[d] = {"energy": cash[~coupled & ~cap].sum() / total * 100, "cap": cash[~coupled & cap].sum() / total * 100}
    return out


def prior_findings(quarterly, blocks, market, ledger, mlf):
    """Recompute published figures from this study's panel and flag differences over 1 pp or 2%."""
    head = json.loads((V3 / "headline_numbers.json").read_text())
    rows = []
    allq = quarterly[quarterly.band == "all"].set_index(["direction", "quarter"])
    band = quarterly[quarterly.substate == "all"]
    v3_def = v3_state_shares(market, ledger, mlf)
    published_bands = {"VICNSW": (80, 13), "QLDNSW": (40, 51), "VICSA": (35, 58)}
    for d, (energy, cap) in published_bands.items():
        tot = band[(band.direction == d) & (band.band == "all")].cash_aud.sum()
        mine = {b: band[(band.direction == d) & (band.band == b)].cash_aud.sum() / tot * 100 for b in BANDS}
        definition = ("This study's energy band keeps price-coupled intervals (residue that is only loss rent); "
                      "v3 moved them to a separate loss state. Compare with the v3-definition row.")
        rows.append(_check("v3 residue share, sub-A$300 band", d, energy, mine["energy"], "pp", "SPEC (v3 ch03)", definition))
        rows.append(_check("v3 residue share, scarcity band", d, cap, mine["cap"], "pp", "SPEC (v3 ch03)", definition))
        rows.append(_check("v3 residue share, sub-A$300 band, v3 definition", d, energy, v3_def[d]["energy"], "pp",
                           "SPEC (v3 ch03)", "Coupled intervals excluded as in v3; published figure is rounded to 1 pp."))
        rows.append(_check("v3 residue share, scarcity band, v3 definition", d, cap, v3_def[d]["cap"], "pp",
                           "SPEC (v3 ch03)", "Coupled intervals excluded as in v3; published figure is rounded to 1 pp."))
    sub = quarterly[quarterly.substate == "dest_only"]
    for d, published in (("QLDNSW", 41.2), ("VICNSW", 11.2)):
        tot = allq.loc[d].cash_aud.sum()
        rows.append(_check("congestion-drivers destination-only cap share", d, published,
                           sub[sub.direction == d].cash_aud.sum() / tot * 100, "pp", "reports/congestion_drivers/report.md [16]"))
    per_unit = allq.cash_per_unit_aud
    for d in ("VICNSW", "NSWVIC", "QLDNSW", "NSWQLD", "VICSA", "SAVIC"):
        rows.append(_check("mean quarterly unit cash (A$/unit)", d, _money(head[f"pu_mean_{d}"]), per_unit.loc[d].mean(), "rel",
                           "v3 headline_numbers.json pu_mean"))
    bass = pd.read_csv(V3 / "basslink_proforma_backcast.csv")
    bass = bass[bass.quarter <= str(market.quarter.iloc[-1])]
    for d in ("TASVIC", "VICTAS"):
        rows.append(_check("mean quarterly notional unit cash (A$/unit)", d,
                           bass[bass.direction == d].proforma_per_unit_metered.mean(), per_unit.loc[d].mean(), "rel",
                           "v3 basslink_proforma_backcast.csv metered", "Notional: metered flow, 500 units."))
    bench = pd.read_csv(DRIVERS / "quarter_benchmark.csv")
    bench = bench[(bench.quarter <= str(market.quarter.iloc[-1])) & bench.realised.notna() & (bench.auction_clearing_ex_post > 0)]
    for d, g in bench.groupby("direction"):
        mine = g.quarter.map(per_unit.loc[d])
        ok = mine.notna()
        rows.append(_check("realised / clearing ratio", d, g.realised.sum() / g.auction_clearing_ex_post.sum(),
                           mine[ok].sum() / g.auction_clearing_ex_post[ok].sum(), "rel",
                           "reports/congestion_drivers/evidence/quarter_benchmark.csv",
                           f"{int(ok.sum())} tranche rows; unit proportions from nemic.congestion.quarter.unit_terms."))
    hedge = pd.read_csv(V3 / "hedge_quarterly_and_components.csv").set_index(["direction", "target"])
    b = blocks.assign(clipped=blocks.clipped_spread * blocks.intervals / 12, capcap=blocks.capcap_spread * blocks.intervals / 12)
    qsum = b.groupby(["direction", "quarter"], observed=True)[["clipped", "capcap", "cash_per_unit_aud"]].sum()
    for d in ("VICNSW", "NSWVIC", "QLDNSW", "NSWQLD", "VICSA", "SAVIC"):
        q = qsum.loc[d]
        for col, target in (("clipped", "capped_energy_spread"), ("capcap", "scarcity_cap_spread")):
            r = np.corrcoef(q.cash_per_unit_aud, q[col])[0, 1]
            rows.append(_check(f"quarterly r-squared, unit cash vs {target.replace('_', ' ')}", d,
                               hedge.loc[(d, target), "quarterly_r2"] * 100, r * r * 100, "pp",
                               "v3 hedge_quarterly_and_components.csv",
                               f"Correlation r = {r:.3f}; r-squared shown x100."))
    return pd.DataFrame(rows)
