"""Paired loss diagnostic, deliberately retaining negative differences."""

import numpy as np


def variance_split(mode_a_loss, mode_b_loss, lead_days=90):
    a, b = map(lambda x: np.asarray(x, float), (mode_a_loss, mode_b_loss))
    if (
        a.shape != b.shape
        or not a.size
        or not all(np.isfinite(x).all() and (x >= 0).all() for x in (a, b))
    ):
        raise ValueError("aligned nonnegative losses required")
    share = float((b.mean() - a.mean()) / b.mean()) if b.mean() > 0 else None
    cap = lead_days == 90 and share is not None and share > 0.75
    return dict(
        layer1_share=share,
        complexity_cap=cap,
        max_tree_depth=2 if cap else 4,
        recommendation=(
            "cap C1 and prioritise Layer 1 calibration"
            if cap
            else "retain standard regularisation"
        ),
    )
