"""Offline workbook and local workbench renderer. No external assets."""

from base64 import b64encode
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from bidstack.config import NEM_REGIONS, RRN_PRICE_KNOTS
from bidstack.layer1.network_envelopes import LINKS
from bidstack.layer3.engine import (
    BLOCKS,
    REGIMES,
    BaselineFleetPredictor,
    encode,
    guarded_write,
    read_manifest,
    resolve_predictor,
    restore,
    vre_regimes,
)
from bidstack.layer3.shapley import exact_shapley

TEMPLATE = Path(__file__).parent / "templates" / "workbook.html"


def workbook_data(manifest_path, *, predictor=None):
    m = read_manifest(manifest_path)
    predictor = resolve_predictor(predictor, m)
    fleet = restore(m, predictor)
    d = fleet.draws
    attribution = exact_shapley(
        m["reference"],
        m["assumption_pack"],
        seed=m["seed"],
        n_paths=m["n_paths"],
        predictor=predictor,
    )
    if not np.allclose(
        attribution["mean_depth_mw"]["scenario"], m["mean_depth_mw"], rtol=0, atol=1e-6
    ):
        raise ValueError("attribution differs from run depth")
    if not np.allclose(
        np.array(attribution["tight_days"]["scenario"]).ravel(),
        [row["mean"] for row in m["risk"] if row["mode"] == "coupled"],
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("attribution differs from run risk")
    curves = {}
    for key, info in m["paths"].items():
        i = info["path_id"]
        blocks = fleet.path(i, "block")
        evening = fleet.path(i, "evening")
        hourly = fleet.path(i, "hour")
        tight = np.array(info["tight_index"])
        # The same regional interval applies to all its entities, preserving additivity.
        samples = [
            evening[np.arange(d.d)[:, None], tight[:, k, d.reg], np.arange(len(d.reg))]
            for k in range(3)
        ]
        curves[key] = np.concatenate(
            [
                blocks.mean(axis=0),
                *[s.mean(axis=0)[None] for s in samples],
                hourly.mean(axis=0),
            ],
            axis=0,
        ).tolist()
    pools = []
    lgc = m["assumption_pack"]["fuel"]["lgc_aud_mwh"]
    for r in NEM_REGIONS:
        for fuel in ("wind", "solar"):
            active = bool(
                ((d.entities.region_id == r) & (d.entities.fuel == fuel)).any()
            )
            weights = None
            if active and m["predictor"] == BaselineFleetPredictor.model_id:
                weights = vre_regimes(fuel, lgc).tolist()
            if active and fleet.trained is not None:
                key = d.entities.loc[
                    (d.entities.region_id == r) & (d.entities.fuel == fuel),
                    "model_entity",
                ].iloc[0]
                if key in fleet.trained.shares:
                    weights = list(fleet.trained.shares[key].values())
            pools.append(dict(region=r, fuel=fuel, active=active, shares=weights))
    return dict(
        curves=curves,
        entities=d.entities.to_dict("records"),
        pools=pools,
        regimes=REGIMES,
        knots=RRN_PRICE_KNOTS,
        blocks=BLOCKS,
        links=LINKS[: len(d.loss)],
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
