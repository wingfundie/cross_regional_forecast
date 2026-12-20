"""Directional evidence at dispatch limits. These are solution outputs, not physical ratings."""

import numpy as np
import pandas as pd

from .analytics_config import KEY, LINKS, TIME
from .config import TARGET_REGIONS

IC = "INTERCONNECTORID"
VERSION = ["GENCONID", "EFFECTIVEDATE", "VERSIONNO"]


def binding_equations(dispatch, factors, equations):
    """Resolve the dispatched equation before looking up its links.

    As-of by link would resurrect coefficients removed by a newer revision.
    A supplied dispatch version takes precedence, even when absent from the catalogue.
    """
    d = dispatch.loc[dispatch.MARGINALVALUE.abs() > 1e-6].copy()
    e = equations[VERSION + ["CONSTRAINTTYPE", "DESCRIPTION"]].drop_duplicates(
        VERSION, keep="last"
    )
    s = factors[VERSION + [IC, "FACTOR"]].drop_duplicates(VERSION + [IC], keep="last")
    for f in (d, e, s):
        f["GENCONID"] = f.GENCONID.astype(str)
    d = d.rename(columns={"MARGINALVALUE": "equation_mv"})
    e = e.sort_values(["EFFECTIVEDATE", "VERSIONNO"])
    d = pd.merge_asof(
        d.sort_values(TIME),
        e[VERSION],
        by="GENCONID",
        left_on=TIME,
        right_on="EFFECTIVEDATE",
    )
    if "GENCONID_EFFECTIVEDATE" in d:
        explicit = d.GENCONID_EFFECTIVEDATE.notna()
        d["EFFECTIVEDATE"] = d.GENCONID_EFFECTIVEDATE.fillna(d.EFFECTIVEDATE)
        latest = e.groupby(["GENCONID", "EFFECTIVEDATE"]).VERSIONNO.max()
        d.loc[explicit, "VERSIONNO"] = latest.reindex(
            pd.MultiIndex.from_frame(d.loc[explicit, ["GENCONID", "EFFECTIVEDATE"]])
        ).to_numpy()
    if "GENCONID_VERSIONNO" in d:
        d["VERSIONNO"] = d.GENCONID_VERSIONNO.fillna(d.VERSIONNO)
    d = d[d.EFFECTIVEDATE <= d[TIME]].merge(e, on=VERSION).merge(s, on=VERSION)
    d = d[d.FACTOR.abs() > 0].copy()
    # Increasing positive flow tightens LHS <= RHS for a positive coefficient.
    kind = d.CONSTRAINTTYPE.astype(str).str.upper()
    d["orientation"] = kind.map(
        {
            "LE": 1,
            "<=": 1,
            "<": 1,
            "L": 1,
            "GE": -1,
            ">=": -1,
            ">": -1,
            "G": -1,
            "EQ": 0,
            "=": 0,
            "E": 0,
        }
    )
    d["blocked_sign"] = np.sign(d.FACTOR) * d.orientation
    return d.dropna(subset=["blocked_sign"]).drop_duplicates([TIME, IC, "GENCONID"])


def link_states(links, prices, bindings):
    """One row per incident link and endpoint. Positive flow_mw is inflow."""
    p = prices.pivot(index=TIME, columns="region", values="RRP")
    frames = []
    for link, (name, source, sink) in LINKS.items():
        a = links.loc[links[IC].eq(link)].copy()
        if a.empty:
            continue
        for region, other, sign in [(source, sink, -1), (sink, source, 1)]:
            if region not in TARGET_REGIONS:
                continue
            f = a.assign(
                region=region,
                neighbour=other,
                link=name,
                sign=sign,
                flow_mw=sign * a.MWFLOW,
            )
            f["inflow_limit_mw"] = a.EXPORTLIMIT if sign == 1 else -a.IMPORTLIMIT
            f["outflow_limit_mw"] = -a.IMPORTLIMIT if sign == 1 else a.EXPORTLIMIT
            f["region_rrp"] = a[TIME].map(p[region])
            f["spread"] = f.region_rrp - a[TIME].map(p[other])
            frames.append(f)
    x = pd.concat(frames, ignore_index=True)
    if x.duplicated(KEY + [IC]).any():
        raise ValueError("Duplicate dispatch interconnector interval")
    x["inflow_headroom_mw"] = x.inflow_limit_mw - x.flow_mw
    x["outflow_headroom_mw"] = x.outflow_limit_mw + x.flow_mw
    b = bindings.merge(x[KEY + [IC, "sign"]], on=[TIME, IC])
    b = b[(b.blocked_sign == 0) | (b.blocked_sign == -b.sign)].copy()
    b["shadow"] = (b.equation_mv * b.FACTOR).abs()
    group = b.groupby(KEY + [IC], observed=True)
    evidence = group.agg(binding_ids=("GENCONID", ",".join), shadow=("shadow", "max"))
    x = x.join(evidence, on=KEY + [IC])
    cheap = x.spread.lt(-5)
    economic = x.MARGINALVALUE.abs().gt(1e-6)
    published = x.binding_ids.notna()
    x["neg_outflow_limit"] = x.outflow_limit_mw.lt(0)
    x["forced_inflow"] = x.flow_mw.gt(1) & (
        (x.neg_outflow_limit & (x.spread.le(5) | x.region_rrp.lt(80)))
        | (cheap & (published | economic))
    )
    x["forced_inflow_mw"] = x.flow_mw.clip(lower=0).where(x.forced_inflow, 0)
    x["trapped_surplus"] = cheap & x.outflow_headroom_mw.le(5) & (published | economic)
    x["trapped_export_shadow_price"] = x.shadow.fillna(x.MARGINALVALUE.abs()).where(
        x.trapped_surplus
    )
    for flag in ("forced_inflow", "trapped_surplus"):
        x[flag + "_ids"] = x.binding_ids.where(x[flag])
    return x


def network_intervals(states, prices):
    def join_ids(values):
        return ",".join(values.dropna())

    by = states.groupby(KEY, observed=True)
    f = by.agg(
        net_import_mw=("flow_mw", "sum"),
        inflow_headroom_mw=("inflow_headroom_mw", "min"),
        outflow_headroom_mw=("outflow_headroom_mw", "min"),
        forced_inflow=("forced_inflow", "any"),
        neg_outflow_limit_share=("neg_outflow_limit", "any"),
        forced_inflow_mw=("forced_inflow_mw", "sum"),
        trapped_surplus=("trapped_surplus", "any"),
        trapped_export_shadow_price=("trapped_export_shadow_price", "max"),
    )
    # Average this any-link indicator over intervals for the nightly share.
    f["neg_outflow_limit_share"] = f.neg_outflow_limit_share.astype(float)
    for flag in ("forced_inflow", "trapped_surplus"):
        ids = (
            states.dropna(subset=[flag + "_ids"])
            .groupby(KEY, observed=True)[flag + "_ids"]
            .agg(join_ids)
        )
        f[flag + "_ids"] = ids
    flows = states.pivot(index=KEY, columns="link", values="flow_mw").reindex(
        columns=[n for n, _, _ in LINKS.values()]
    )
    flows["qni_directlink"] = flows[["qni", "directlink"]].sum(axis=1, min_count=1)
    flows["heywood_murraylink"] = flows[["heywood", "murraylink"]].sum(
        axis=1, min_count=1
    )
    f = f.join(flows.add_suffix("_mw")).reset_index()
    for neighbour, region, col in [
        ("sa", "VIC1", "heywood_murraylink"),
        ("tas", "VIC1", "basslink"),
        ("sa", "NSW1", "energyconnect"),
    ]:
        raw = (
            flows[col]
            .where(flows.index.get_level_values(0) == region)
            .groupby(level=1)
            .first()
        )
        f[f"{neighbour}_to_{region[:3].lower()}_mw"] = f[TIME].map(raw)
    p = prices.pivot(index=TIME, columns="region", values="RRP")
    for region in ("SA1", "TAS1"):
        f[region.lower() + "_rrp"] = f[TIME].map(p[region]) if region in p else np.nan
    f["sa1_neg"] = (f.sa1_rrp <= 0).astype(float).where(f.sa1_rrp.notna())
    return f
