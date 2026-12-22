"""Offline workbook and local workbench renderer. No external assets."""

from base64 import b64encode
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from bidstack.config import NEM_REGIONS, RRN_PRICE_KNOTS
from bidstack.contracts.assumptions import as_v2
from bidstack.layer1.network_envelopes import LINKS
from bidstack.layer3.engine import (
    BLOCKS,
    REGIMES,
    encode,
    guarded_write,
    read_manifest,
    resolve_predictor,
    restore,
)
from bidstack.layer3.shapley import exact_shapley

TEMPLATE = Path(__file__).parent / "templates" / "workbook.html"


def workbook_data(manifest_path, *, predictor=None):
    m = read_manifest(manifest_path)
    predictor = resolve_predictor(predictor, m)
    fleet = restore(m, predictor)
    d = fleet.draws
    enabled = fleet.include_lp_dispatch
    mode = m.get("margin_mode", "coupled" if enabled else "algebraic")
    attribution = exact_shapley(
        m["reference"],
        m["assumption_pack"],
        seed=m["seed"],
        n_paths=m["n_paths"],
        predictor=predictor,
        include_lp_dispatch=enabled,
    )
    if not np.allclose(
        attribution["mean_depth_mw"]["scenario"], m["mean_depth_mw"], rtol=0, atol=1e-9
    ):
        raise ValueError("attribution differs from run depth")
    if not np.allclose(
        np.array(attribution["tight_days"]["scenario"]).ravel(),
        [row["mean"] for row in m["risk"] if row["mode"] == mode],
        rtol=0,
        atol=1e-9,
    ):
        raise ValueError("attribution differs from run risk")

    def path_curves(mode):
        from bidstack.layer3.trained import _reduce_slots

        curves = {}
        for key, info in m["paths"].items():
            i = info["path_id"]
            slots = fleet.path(i, "hh", vre_supply_mode=mode)
            blocks, evening, hourly = [
                _reduce_slots(slots, grid) for grid in ("block", "evening", "hour")
            ]
            if m["schema"] == "bidstack-forward-v1":
                blocks, evening, hourly = [
                    np.rint(grid * 1024) / 1024 for grid in (blocks, evening, hourly)
                ]
            tight = np.array(info["tight_index"])
            # Both bases use the very same simultaneous regional interval.
            samples = [
                evening[
                    np.arange(d.d)[:, None], tight[:, k, d.reg], np.arange(len(d.reg))
                ]
                for k in range(3)
            ]
            curves[key] = np.concatenate(
                [
                    blocks.mean(axis=0),
                    *[s.mean(axis=0)[None] for s in samples],
                    hourly.mean(axis=0),
                ]
            ).tolist()
        return curves

    curves = path_curves("clip")
    submitted = path_curves("submitted")
    from bidstack.layer3.trained import weighted_regime_shares

    def ratios(numerator, denominator):
        shares = weighted_regime_shares(numerator, denominator)
        return shares.tolist() if np.isfinite(shares).all() else None

    totals = fleet.vre_regime_totals()
    pools = []
    for r in NEM_REGIONS:
        for fuel in ("wind", "solar"):
            ids = np.flatnonzero(
                (d.entities.region_id == r) & (d.entities.fuel == fuel)
            )
            active = bool(len(ids) and fleet.x.daily_mw[..., ids].sum() > 0)
            weights = None
            by_block = [None] * 5
            if active:
                keys = [
                    d.entities.model_entity.iloc[j]
                    for j in ids
                    if fleet.x.daily_mw[..., j].any()
                ]
                if all(key in totals for key in keys):
                    numerator = sum(totals[key][0] for key in keys)
                    denominator = sum(totals[key][1] for key in keys)
                    weights = ratios(numerator, denominator)
                    by_block = [
                        ratios(numerator[i : i + 1], denominator[i : i + 1])
                        for i in range(5)
                    ]
            pools.append(
                dict(
                    region=r,
                    fuel=fuel,
                    active=active,
                    shares=weights,
                    shares_by_block=by_block,
                )
            )
    return dict(
        curves=curves,
        submitted_curves=submitted,
        lp_dispatch_enabled=enabled,
        margin_mode=mode,
        reference_id=m.get("reference_manifest_sha256")
        or sha256(Path(manifest_path).read_bytes()).hexdigest(),
        dated_pack=as_v2(m["assumption_pack"]).model_dump(),
        entities=d.entities.to_dict("records"),
        pools=pools,
        regimes=REGIMES,
        knots=RRN_PRICE_KNOTS,
        blocks=BLOCKS,
        links=m.get("links", LINKS[: len(d.loss)]),
        shapley=attribution,
    )


def render_html(manifest_path, *, predictor=None, live=False):
    data = workbook_data(manifest_path, predictor=predictor)
    raw = Path(manifest_path).read_bytes()
    m = read_manifest(manifest_path)
    csv = pd.DataFrame(m["risk"]).to_csv(index=False, lineterminator="\n").encode()
    html = TEMPLATE.read_text(encoding="utf-8")
    # Base64 prevents user-authored assumption text closing a script or attribute.
    for tag, value in {
        "DATA": b64encode(encode(data)).decode(),
        "MANIFEST": b64encode(raw).decode(),
        "HASH": sha256(raw).hexdigest(),
        "CSV": b64encode(csv).decode(),
        "LIVE": "true" if live else "false",
    }.items():
        html = html.replace("@@" + tag + "@@", value)
    return html


def export_html(manifest_path, output_path, *, predictor=None, guard=None):
    return guarded_write(
        output_path, render_html(manifest_path, predictor=predictor).encode(), guard
    )
