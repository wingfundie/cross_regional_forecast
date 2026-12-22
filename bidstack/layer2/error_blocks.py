"""Resample conditional bid innovations, with a single date vector for the fleet."""

import numpy as np
import pandas as pd
from .contracts import incremental_mw, nem_series, nem_time, normalize
from .residual_gbdt import log_ratio

ERROR_COLS = [f"clr_error_{i}" for i in range(11)]
KEY = ["calendar_date", "region_id", "model_entity", "block_id"]


def conditional_errors(actual, oof):
    """Both curves must be evaluated on realised availability in Mode A."""
    if (
        not oof["mode"].eq("A").all()
        or not (nem_series(oof.train_end) < nem_series(oof.calendar_date)).all()
    ):
        raise ValueError("conditional OOF predictions required")
    a = actual.set_index(KEY, verify_integrity=True)
    b = oof.set_index(KEY, verify_integrity=True).reindex(a.index)
    if not np.allclose(a.maxavail_mw, b.maxavail_mw):
        raise ValueError("unmatched conditional availability")
    active = (a.offered_mw > 0) & (b.offered_mw > 0)
    errors = log_ratio(incremental_mw(a)) - log_ratio(incremental_mw(b))
    errors[~active.to_numpy()] = 0
    result = pd.DataFrame(errors, index=a.index, columns=ERROR_COLS)
    if "regime" in a:
        result["regime"] = a.regime
    return result.reset_index()


def sample_error_blocks(errors, dates, origin, block_days=3, seed=0, regime=None):
    """Draw complete consecutive blocks from one optional historical regime."""
    if block_days < 1:
        raise ValueError("positive block length required")
    x = errors.copy()
    x["calendar_date"] = nem_series(x.calendar_date)
    x = x[x.calendar_date < nem_time(origin)]
    if regime is not None:
        x = x[x.regime == regime]
    if x.empty or x.duplicated(KEY).any() or not np.isfinite(x[ERROR_COLS]).all().all():
        raise ValueError("invalid conditional errors")
    all_keys = len(x[KEY[1:]].drop_duplicates())
    n = x.groupby("calendar_date").size()
    days = n[n == all_keys].index
    starts = [d for d in days if pd.date_range(d, periods=block_days).isin(days).all()]
    if not starts:
        raise ValueError("no complete donor block")
    target = pd.DatetimeIndex(dates)
    rng = np.random.default_rng(seed)
    chosen = rng.choice(len(starts), size=(len(target) + block_days - 1) // block_days)
    source = [s for i in chosen for s in pd.date_range(starts[i], periods=block_days)][
        : len(target)
    ]
    mapping = pd.DataFrame({"calendar_date": target, "donor_date": source})
    return mapping.merge(
        x.rename(columns={"calendar_date": "donor_date"}), on="donor_date"
    )


def apply_errors(weights, errors):
    return normalize(
        np.asarray(weights) * np.exp(errors[ERROR_COLS].to_numpy().clip(-5, 5))
    )


# v25 uses a different error contract. Keep the v1 helpers above for replay.
EPS = 1e-4
STAGE_A_END = pd.Timestamp("2026-07-01")
MEAN_COLS = [f"clr_mean_{i}" for i in range(11)]
LOCK_COLS = [f"locked_{i}" for i in range(11)]


def project_simplex(values):
    """Euclidean projection onto the unit simplex along the last axis."""
    y = np.asarray(values, float)
    if not y.ndim or not y.shape[-1] or not np.isfinite(y).all():
        raise ValueError("expected finite simplex coordinates")
    ordered = np.sort(y, axis=-1)[..., ::-1]
    offsets = (np.cumsum(ordered, axis=-1) - 1) / np.arange(1, y.shape[-1] + 1)
    rho = np.sum(ordered > offsets, axis=-1, keepdims=True) - 1
    return np.maximum(y - np.take_along_axis(offsets, rho, axis=-1), 0.0)


def _free_rows(weights, locked):
    """Group equal masks. Each group has a rectangular common free support."""
    w = np.asarray(weights, float)
    if (
        not w.ndim
        or w.shape[-1] not in (5, 11)
        or not np.isfinite(w).all()
        or (w < 0).any()
        or not np.allclose(w.sum(-1), 1, rtol=0, atol=1e-10)
    ):
        raise ValueError("expected normalized, nonnegative tranche or regime weights")
    mask = np.broadcast_to(np.asarray(locked, bool), w.shape).reshape(-1, w.shape[-1])
    flat = w.reshape(mask.shape)
    codes = mask @ (1 << np.arange(mask.shape[1]))
    for code in np.unique(codes):
        rows = np.flatnonzero(codes == code)
        free = ~mask[rows[0]]
        mass = 1.0 - flat[np.ix_(rows, ~free)].sum(1)
        if (mass < -1e-12).any() or (not free.any() and (mass > 1e-12).any()):
            raise ValueError("infeasible locked mass")
        positive = (mass > 0) & (flat[np.ix_(rows, free)].sum(1) > 0)
        if not positive.any():
            continue
        idx = np.ix_(rows[positive], free)
        m = mass[positive, None]
        yield idx, m, flat[idx] / m


def free_clr_errors(actual, forecast, *, locked=False, eps=EPS):
    """A conditional innovation, with each vector normalized on the same bins."""
    a, b = np.broadcast_arrays(np.asarray(actual, float), np.asarray(forecast, float))
    if not np.isfinite(eps) or eps <= 0:
        raise ValueError("positive smoothing required")
    z = np.zeros_like(b)
    # Validate the actual simplex independently. Locked anchors may have
    # changed MW, but they must contribute neither signal nor free mass.
    for _ in _free_rows(a, locked):
        pass
    actual_flat = a.reshape(-1, a.shape[-1])
    for idx, _, v in _free_rows(b, locked):
        obs = actual_flat[idx]
        total = obs.sum(1, keepdims=True)
        u = np.divide(obs, total, out=v.copy(), where=total > 0)
        delta = np.log(u + eps) - np.log(v + eps)
        z.reshape(actual_flat.shape)[idx] = delta - delta.mean(1, keepdims=True)
    return z


def innovate_weights(weights, errors, *, mu=0.0, locked=False, intensity=1.0, eps=EPS):
    """Tilt only the free simplex. Pass a union of anchor and exclusion masks."""
    if intensity == 0:
        return np.array(weights, copy=True)
    if not np.isfinite(intensity) or intensity < 0 or not np.isfinite(eps) or eps <= 0:
        raise ValueError("invalid bid innovation intensity or smoothing")
    w = np.asarray(weights, float)
    delta = np.broadcast_to(np.asarray(errors, float) - np.asarray(mu, float), w.shape)
    out = w.copy()
    for idx, mass, v in _free_rows(w, locked):
        shift = delta.reshape(-1, w.shape[-1])[idx]
        if not np.isfinite(shift).all():
            raise ValueError("nonfinite bid innovation")
        log_s = np.log(v + eps) + intensity * np.clip(shift, -5, 5)
        s = np.exp(log_s - log_s.max(1, keepdims=True))
        s /= s.sum(1, keepdims=True)
        out.reshape(-1, w.shape[-1])[idx] = mass * project_simplex((1 + v.shape[1] * eps) * s - eps)
    if (out < 0).any() or not np.allclose(out.sum(-1), 1, rtol=0, atol=1e-10):
        raise ArithmeticError("free-simplex projection lost mass")
    return out


def innovate_curves(values, errors, *, mu=0.0, locked=False, intensity=1.0, fraction_error=0.0):
    """Innovate submitted MW [..., Q1..Q10, O, A]. An idle bid stays idle."""
    from bidstack.layer3.trained import check_curves, incremental_tranches

    if intensity == 0:
        return np.array(values, copy=True)
    q = check_curves(values)
    offered, cap = q[..., 10], q[..., 11]
    frac = np.divide(offered, cap, out=np.zeros_like(offered), where=cap > 0)
    w = normalize(incremental_tranches(q))
    new = innovate_weights(w, errors, mu=mu, locked=locked, intensity=intensity)
    amount = np.where(offered > 0, cap * np.clip(frac + intensity * fraction_error, 0, 1), 0)
    out = q.copy()
    out[..., :10] = amount[..., None] * np.minimum(new.cumsum(-1)[..., :10], 1)
    out[..., 10] = amount
    incremental_tranches(out)  # Includes the exact, unrounded residual O - Q10.
    return out


def reconcile_regimes(regime_mw, offered_mw, *, native_offered_mw=None):
    """Reconcile the demonstrated half-MW packing error, never fabricate support."""
    mw = np.asarray(regime_mw, float)
    offered = np.asarray(offered_mw, float)
    if (
        mw.shape != (*offered.shape, 5)
        or not np.isfinite(mw).all()
        or not np.isfinite(offered).all()
        or (mw < 0).any()
        or (offered < 0).any()
    ):
        raise ValueError("missing or invalid VRE regimes")
    total = mw.sum(-1)
    native = total if native_offered_mw is None else np.asarray(native_offered_mw, float)
    if native.shape != offered.shape or not np.allclose(native, total, rtol=0, atol=1e-9):
        raise ValueError("unexplained native VRE mismatch")
    if np.any((total > 0) != (offered > 0)) or (abs(native - offered) > 0.25).any():
        raise ValueError("unsupported VRE split or packing gap above 0.25 MW")
    scale = np.divide(offered, total, out=np.zeros_like(total), where=total > 0)
    return mw * scale[..., None]


def validate_oof(rows, outer_origin, *, mode="A"):
    """Reject same-day fits, wrong leads, late releases and holdout spillovers."""
    required = {
        "calendar_date",
        "mode",
        "model",
        "train_end",
        "inner_origin",
        "lead_days",
        "label_available_at",
        "source_sha256",
    }
    if required - set(rows) or not len(rows):
        raise ValueError("missing OOF lineage")
    origin = nem_time(outer_origin)
    day = nem_series(rows.calendar_date)
    issue = nem_series(rows.inner_origin)
    end = nem_series(rows.train_end)
    release = nem_series(rows.label_available_at)
    lead = rows.lead_days
    if (
        rows.model.isna().any()
        or rows.model.nunique() != 1
        or not rows["mode"].eq(mode).all()
        or lead.nunique() != 1
        or not lead.isin([1, 90]).all()
        or not rows.source_sha256.astype(str).str.fullmatch("[0-9a-fA-F]{64}").all()
        or not (
            (end < issue)
            & (issue <= day - pd.to_timedelta(lead, unit="D"))
            & (day < STAGE_A_END)
            & (day == day.dt.normalize())
            & (day + pd.Timedelta(days=1) <= release)
            & (release < origin)
        ).all()
    ):
        raise ValueError("invalid or late OOF history")
    if "block_end" in rows and not (nem_series(rows.block_end) < origin).all():
        raise ValueError("OOF block end beyond origin")
    if issue.groupby(day).nunique().gt(1).any() or end.groupby(day).nunique().gt(1).any():
        raise ValueError("mixed OOF issues or fits within a fleet day")
    if rows.source_sha256.groupby(day).nunique().gt(1).any():
        raise ValueError("mixed OOF sources within a fleet day")
    for col in ("published_at", "received_at"):
        if col in rows and not (nem_series(rows[col]) < origin).all():
            raise ValueError("late OOF evidence")
    if "innovation_applied" in rows and rows.innovation_applied.any() and mode == "A":
        raise ValueError("bid innovation already applied")


def fit_error_library(actual, oof, *, outer_origin, locked=False):
    """Fit centred A errors for a single model, lead and eligible history.

    Caller supplies the dated mask via actual. The inner forecast must cover
    exactly this population. VRE is encoded on five bins with six locked pads.
    """
    from .benchmarks import R
    from .contracts import VRE_REGIME_COLS
    from bidstack.config import DIURNAL_BLOCKS

    validate_oof(oof, outer_origin)
    for col in ("published_at", "received_at", "label_available_at"):
        if col in actual and not (nem_series(actual[col]) < nem_time(outer_origin)).all():
            raise ValueError("late actual labels")
    a = actual.set_index(KEY, verify_integrity=True)
    b = oof.set_index(KEY, verify_integrity=True)
    if len(a) != len(b) or not a.index.isin(b.index).all():
        raise ValueError("incomplete OOF population")
    if (
        not actual.block_id.isin([row[0] for row in DIURNAL_BLOCKS]).all()
        or not actual.groupby(KEY[:-1], observed=True).size().eq(len(DIURNAL_BLOCKS)).all()
    ):
        raise ValueError("incomplete entity-day error blocks")
    b = b.reindex(a.index)
    if not np.allclose(a.maxavail_mw, b.maxavail_mw, rtol=0, atol=1e-9):
        raise ValueError("unmatched conditional availability")
    if not a.fuel.eq(b.fuel).all():
        raise ValueError("OOF fuel mismatch")
    if "source_sha256" in a and not a.source_sha256.eq(b.source_sha256).all():
        raise ValueError("OOF target provenance mismatch")
    active = ((a.offered_mw > 0) & (b.offered_mw > 0)).to_numpy()
    aw, bw = normalize(incremental_mw(a)), normalize(incremental_mw(b))
    vre = a.fuel.isin(["solar", "wind"]).to_numpy()
    locks = np.broadcast_to(np.asarray(locked, bool), aw.shape).copy()
    if set(LOCK_COLS).intersection(b.columns):
        if not set(LOCK_COLS).issubset(b.columns) or b[LOCK_COLS].isna().any().any():
            raise ValueError("incomplete OOF lock masks")
        locks |= b[LOCK_COLS].to_numpy(bool)
    if vre.any():
        release = (
            pd.DatetimeIndex(a.index.get_level_values("calendar_date")[vre]).to_period("Q") + 1
        ).start_time
        if (release >= nem_time(outer_origin)).any():
            raise ValueError("unreleased quarterly VRE labels")
        raw = reconcile_regimes(a.loc[vre, list(VRE_REGIME_COLS)], a.offered_mw[vre])
        if not set(R).issubset(b):
            raise ValueError("missing OOF VRE regime shares")
        for weights, data in [(aw, raw), (bw, b.loc[vre, R].to_numpy(float))]:
            if not np.isfinite(data).all() or (data < 0).any():
                raise ValueError("invalid OOF VRE regime weights")
            weights[vre] = 0
            weights[vre, :5] = np.divide(
                data,
                data.sum(1, keepdims=True),
                out=np.zeros_like(data),
                where=data.sum(1, keepdims=True) > 0,
            )
            weights[vre & ~active, 0] = 1
            weights[vre & ~active, 1:] = 0
        locks[vre, 5:] = True
    errors = free_clr_errors(aw, bw, locked=locks)
    errors[~active] = 0.0
    data = b[
        [
            "mode",
            "model",
            "lead_days",
            "train_end",
            "inner_origin",
            "label_available_at",
            "source_sha256",
            "fuel",
        ]
    ].copy()
    if vre.any():
        data["label_available_at"] = nem_series(data.label_available_at)
        data.loc[vre, "label_available_at"] = np.maximum(
            data.loc[vre, "label_available_at"].to_numpy(), release.to_numpy()
        )
    data[ERROR_COLS] = errors
    data[LOCK_COLS] = locks
    data["active"] = active
    data["fraction_error"] = np.where(
        active, (a.offered_mw - b.offered_mw) / a.maxavail_mw.replace(0, np.nan), 0.0
    )
    data["mask"] = locks @ (1 << np.arange(11))
    data = data.reset_index()
    data["expected_rows"] = data.groupby("calendar_date").block_id.transform("size")
    for c in ("maxavail_mw", "net_load_mw"):
        if c in a:
            data["match_" + c] = a[c].groupby(level="calendar_date").transform("mean").to_numpy()
    groups = ["region_id", "model_entity", "block_id", "mask"]
    centered = [*MEAN_COLS, "fraction_mean"]
    data[centered] = 0.0
    data.loc[active, centered] = (
        data[active]
        .groupby(groups, observed=True)[[*ERROR_COLS, "fraction_error"]]
        .transform("mean")
        .to_numpy()
    )
    data["library_cutoff"] = nem_time(outer_origin)
    if "analogue_treatment" in oof.attrs:
        data.attrs["analogue_treatment"] = oof.attrs["analogue_treatment"]
    return data


def _physical_keys(x):
    return x.model_entity.str.replace(r"^(QLD1__YABULU)__.*$", r"\1", regex=True)


def _draw_starts(library, frame, seed, *, min_starts=20):
    """One complete, non-wrapping three-day vector per fleet and path.

    Back off joint load/availability regime, season and then weekday class
    only when the more specific stratum lacks 20 distinct starts. A final
    one- or two-day remainder uses the prefix of the same three-day law.
    """
    days = pd.DatetimeIndex(library.calendar_date.unique()).sort_values()
    starts = days[
        (days + pd.Timedelta(days=1)).isin(days) & (days + pd.Timedelta(days=2)).isin(days)
    ]
    if len(starts) < min_starts:
        raise ValueError("insufficient complete OOF starts")
    daily = library.drop_duplicates("calendar_date").set_index("calendar_date").loc[starts]
    regimes = {}
    for c in ("net_load_mw", "maxavail_mw"):
        label = "match_" + c
        if label in daily and c in frame:
            quantiles = daily[label].quantile([1 / 3, 2 / 3]).to_numpy()
            regimes[c] = np.searchsorted(quantiles, daily[label]), quantiles
    selected = []
    for path, group in frame.groupby("path_id", observed=True):
        target = pd.DatetimeIndex(group.calendar_date.unique()).sort_values()
        if not target.equals(pd.date_range(target[0], periods=len(target))):
            raise ValueError("nonconsecutive error block target")
        by_day = group.groupby("calendar_date", observed=True)[list(regimes)].mean()
        for j in range(0, len(target), 3):
            t = target[j]
            klass = (starts.weekday < 5) == (t.weekday() < 5)
            season = (starts.month % 12 // 3) == (t.month % 12 // 3)
            match = klass & season
            for c, (codes, q) in regimes.items():
                match &= codes == np.searchsorted(q, by_day.loc[t, c])
            for level, mask in enumerate(
                [match, klass & season, klass, np.ones(len(starts), bool)]
            ):
                if mask.sum() >= min_starts:
                    break
            rng = np.random.default_rng([seed, 89, int(path), t.toordinal()])
            pool = starts[mask]
            start = pool[rng.integers(len(pool))]
            for offset, day in enumerate(target[j : j + 3]):
                selected.append((path, day, start + pd.Timedelta(days=offset), len(pool), level))
    return pd.DataFrame(
        selected,
        columns=["path_id", "calendar_date", "error_day", "error_start_support", "error_backoff"],
    )


def apply_bid_blocks(
    frame, take, values, ref, library, *, origin, model, lead_days, intensity, seed, diagnostics
):
    """Add only the A conditional error to a supplied path, once, before VRE projection."""
    from .benchmarks import R

    validate_oof(library, origin)
    if (
        not library.model.eq(model).all()
        or not library.lead_days.eq(lead_days).all()
        or not library.library_cutoff.le(nem_time(origin)).all()
        or not (nem_series(library.label_available_at) < library.library_cutoff).all()
        or library.duplicated(KEY).any()
        or library.groupby("calendar_date")
        .size()
        .ne(library.groupby("calendar_date").expected_rows.first())
        .any()
    ):
        raise ValueError("wrong or incomplete OOF error library")
    if "innovation_applied" in frame and frame.innovation_applied.any():
        raise ValueError("bid innovation already applied")
    dates = _draw_starts(library, frame, seed)
    days = dates.set_index(["path_id", "calendar_date"]).error_day.reindex(
        pd.MultiIndex.from_frame(frame[["path_id", "calendar_date"]])
    )
    keys = ["calendar_date", "region_id", "physical", "block_id"]
    observed = library.assign(physical=_physical_keys(library)).set_index(
        keys, verify_integrity=True
    )
    target = frame[["region_id", "block_id"]].assign(
        calendar_date=days.to_numpy(), physical=_physical_keys(frame)
    )
    err = observed.reindex(pd.MultiIndex.from_frame(target[keys])).reset_index(drop=True)
    # The dated library may predate an entity's entry. Leave unsupported
    # entrants on their declared point prior, with no fictitious residual.
    active = take & err.active.eq(True).to_numpy() & (values[:, 10] > 0)
    vre = frame.fuel.isin(["solar", "wind"]).to_numpy()
    if not frame.loc[active, "fuel"].eq(err.loc[active, "fuel"]).all():
        raise ValueError("mixed OOF fuel regimes")
    diagnostics.setdefault("error_draws", {})[model] = dict(
        support_min=int(dates.error_start_support.min()),
        backed_off_days=int((dates.error_backoff > 0).sum()),
        missing_entry_rows=int((take & err.active.isna().to_numpy()).sum()),
        applied_rows=int(active.sum()),
        donor_days=dates.error_day.dt.strftime("%Y-%m-%d").tolist(),
    )
    for renewable in (False, True):
        use = active & (vre == renewable)
        if not use.any():
            continue
        z = err.loc[use]
        width = 5 if renewable else 11
        eps = z[ERROR_COLS[:width]].to_numpy(float)
        args = dict(
            mu=z[MEAN_COLS[:width]].to_numpy(float),
            locked=z[LOCK_COLS[:width]].to_numpy(bool),
            intensity=intensity,
        )
        fraction = (z.fraction_error - z.fraction_mean).to_numpy()
        if renewable:
            ref.loc[use, R] = innovate_weights(ref.loc[use, R].to_numpy(), eps, **args)
            cap = values[use, 11]
            values[use, 10] = cap * np.clip(values[use, 10] / cap + intensity * fraction, 0, 1)
        else:
            values[use] = innovate_curves(values[use], eps, fraction_error=fraction, **args)
