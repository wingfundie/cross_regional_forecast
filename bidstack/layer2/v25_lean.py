"""Origin-local Stage A bid models and the shared rolling/forward adapter.

All quantities are unrounded RRN MW. Only the origin-local fit may see labels.
Forecasts use a single fleet-wide scenario, including for a one-region winner.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

import numpy as np
import pandas as pd

from bidstack.config import DIURNAL_BLOCKS, NEM_REGIONS
from bidstack.layer3.engine import BLOCKS, MW, REGIMES
from bidstack.layer3.trained import (
    check_curves,
    evaluate_slots_from_blocks,
    incremental_tranches,
    inputs,
    overlays,
    reconcile_entity_to_regional,
    weighted_regime_shares,
)

from .benchmarks import DRIVERS, R, W, lookup, prepare, training_rows, vre_weights
from .contracts import (
    BlockStackForecast,
    ID_COLS,
    Q_COLS,
    VRE_REGIME_COLS,
    nem_series,
    nem_time,
    normalize,
)
from .error_blocks import STAGE_A_END, reconcile_regimes
from .structural import coal_priors, fuel_shift, reprice

B1_STEPS = (
    "B1_legacy",
    "B1_cumulative_median",
    "B1_seasonal_mean",
    "B1_trailing_90d",
    "B1_hurdle",
    "B1_joint",
    "B1_v25",
)
ROUTES = (
    *B1_STEPS,
    "B1_legacy_cap",
    "C1_parent",
    "C1_fuel",
    "C1_structural",
    "C1_residual",
    "B2_hybrid",
    "B2_hybrid_B3",
)
FUELS = ["gas_aud_gj", "coal_aud_t", "lgc_aud_mwh", "storage_minus_psl"]
VRE = ("wind", "solar")
KEY = ["calendar_date", "model_entity", "block_id"]
_BY_ENTITY = ["model_entity", "block_id", "day_type"]
_CUM = [f"cum{i}" for i in range(10)]
_MED = [f"med{i}" for i in range(11)]
_REGIME_MED = [f"median_{c}" for c in R]
_BASE = ["frac", *W, *DRIVERS, "support"]
_MEASURES = [*_BASE, *_CUM, *_MED, "median_frac", *_REGIME_MED]


def eligible_history(panel, origin):
    """Reapply the complete-day, release, month and quarter embargo at each fit."""
    origin = nem_time(origin)
    if pd.isna(origin):
        raise ValueError("missing issue time")
    dates = nem_series(panel.calendar_date)
    keep = (dates < STAGE_A_END) & (dates.dt.normalize() < origin.normalize())
    for field in ("known_at", "issued_at", "published_at", "received_at", "label_available_at"):
        if field in panel:
            keep &= nem_series(panel[field]) < origin
    x = panel.loc[keep].copy()
    x["calendar_date"] = dates[keep]
    if (
        x.empty
        or x.duplicated(KEY).any()
        or (x.calendar_date != x.calendar_date.dt.normalize()).any()
    ):
        raise ValueError("empty, duplicated or non-daily training history")
    for col in x.select_dtypes(include="category"):
        x[col] = x[col].astype(object)  # No unused outer categories in an inner fit.
    if "loss_factor_basis" in x and not x.loss_factor_basis.eq("v2_corrected").all():
        raise ValueError("v2_corrected training targets required")
    if "population" in x and not x.population.eq("stage_a").all():
        raise ValueError("unexpected training population")
    censored = x.calendar_date.dt.to_period("Q").dt.end_time >= origin
    for col in [*VRE_REGIME_COLS, *R, "s_lgc_pegged"]:
        if col in x:
            x.loc[censored, col] = np.nan
    if "coal_aud_t" in x:
        x.loc[x.calendar_date.dt.to_period("M").dt.end_time >= origin, "coal_aud_t"] = np.nan
    return x.sort_values(KEY).reset_index(drop=True)


def _history(panel, origin):
    x = eligible_history(panel, origin)
    h = training_rows(x, {"origin": origin})
    h["station"] = h.station.fillna(h.model_entity)
    vre = h.fuel.isin(VRE) & (h.offered_mw > 0)
    ready = vre & (h.calendar_date.dt.to_period("Q").dt.end_time < origin)
    h[R] = np.nan
    gap = np.array([], float)
    if ready.any():
        if not set(VRE_REGIME_COLS).issubset(h):
            raise ValueError("missing VRE regime observations")
        raw = h.loc[ready, list(VRE_REGIME_COLS)].to_numpy(float)
        total = h.loc[ready, "offered_mw"].to_numpy(float)
        mw = reconcile_regimes(raw, total)
        gap = abs(raw.sum(1) - total)
        h.loc[ready, R] = mw / total[:, None]
    h[_CUM] = h[Q_COLS].div(h.offered_mw.replace(0, np.nan), axis=0).to_numpy()
    return h, dict(
        packing_corrections=int((gap > 1e-4).sum()),
        max_packing_gap_mw=float(gap.max(initial=0)),
        censored_vre_rows=int((vre & ~ready).sum()),
    )


def _summary(h, keys):
    by = h.groupby(keys, observed=True)
    table = by[["frac", *W, *DRIVERS]].mean()
    table["support"] = by.calendar_date.nunique()
    med = by[[*_CUM, *W, "frac", *R]].median()
    med.columns = [*_CUM, *_MED, "median_frac", *_REGIME_MED]
    empty = med[_MED].sum(axis=1).eq(0)
    med.loc[empty, _MED] = table.loc[empty, W].to_numpy()
    return table.join(med)[_MEASURES]


def _fallback(rows, tables, columns, *, required):
    """An unsupported group continues down the fixed hierarchy, never to zero."""
    out = pd.DataFrame(np.nan, index=rows.index, columns=columns)
    for keys, table in tables:
        missing = out[required].isna()
        if not missing.any():
            break
        found = lookup(table, rows.loc[missing], keys)
        out.loc[missing] = found[columns].to_numpy()
    if out[required].isna().any():
        raise ValueError(f"no eligible {required} support")
    return out


def _seasonal_tables(h):
    active = h[h.maxavail_mw > 0]
    tables = []
    for base in (["model_entity"], ["region_id", "fuel"]):
        for period in (["year", "season"], ["season"], []):
            keys = [*base, "block_id", "day_type", *period]
            tables.append((keys, _summary(active, keys)))
    for keys in [["region_id", "fuel", "block_id"], ["fuel", "block_id"]]:
        tables.append((keys, _summary(active, keys)))
    supported = h[h[R].notna().all(axis=1)]
    regimes = []
    for keys in [
        [*_BY_ENTITY, "season"],
        ["model_entity", "block_id", "season"],
        ["region_id", "fuel", "block_id", "season"],
        ["region_id", "fuel", "block_id"],
        ["fuel", "block_id"],
    ]:
        # Estimate the delivered-VRE proportions by ratio of sums, not by
        # averaging percentages with wildly different denominators.
        rows = supported[keys + ["offered_mw"]].copy()
        rows[R] = supported[R].mul(supported.offered_mw, axis=0)
        sums = rows.groupby(keys, observed=True)[["offered_mw", *R]].sum()
        sums[R] = weighted_regime_shares(
            sums[R].to_numpy()[:, None], sums.offered_mw.to_numpy()[:, None], axis=1
        )
        regimes.append((keys, sums[R]))
    return tables, regimes


def _load_bins(x, cuts):
    bins = np.full(len(x), -1, dtype=int)
    if "net_load_mw" in x:
        levels = lookup(cuts, x, ["region_id", "block_id"]).to_numpy()
        load = x.net_load_mw.to_numpy(float)
        ok = np.isfinite(load) & np.isfinite(levels).all(axis=1)
        bins[ok] = (load[ok, None] > levels[ok]).sum(axis=1)
    return bins


def _responses(h):
    """Net-load quartiles, empirical state probabilities and whole-vector means."""
    if "net_load_mw" not in h:
        return None
    cells = ["region_id", "block_id"]
    cuts = (
        h.drop_duplicates(["calendar_date", *cells])
        .groupby(cells, observed=True)
        .net_load_mw.quantile([0.25, 0.5, 0.75])
        .unstack()
    )
    x = h[h.fuel.isin(["battery", "gas", "hydro"]) & (h.maxavail_mw > 0)].copy()
    x["load_bin"] = _load_bins(x, cuts)
    x = x[x.load_bin >= 0].copy()
    if x.empty:
        return None
    x["state"] = np.select(
        [x.q_300 <= 0, x.q_300 >= x.maxavail_mw - 1e-9], ["zero", "full"], default="partial"
    )
    # Each row is a complete allocation per available MW, including the
    # implicit twelfth coordinate (unoffered). A zero bid has no tranches.
    x[W] = x[W].fillna(0).mul(x.frac, axis=0)
    keys = [*_BY_ENTITY, "load_bin"]
    by = x.groupby(keys, observed=True)
    joint = by[W].mean()
    joint["support"] = by.calendar_date.nunique()
    # Step 5 changes the state probabilities alone. Interior composition
    # conditional on participation is independent of the net-load bin.
    interior = x.groupby([*_BY_ENTITY, "state"], observed=True)[W].transform("mean")
    hurdle = x[keys].join(interior).groupby(keys, observed=True)[W].mean()
    return cuts, hurdle, joint


def _parents(h):
    """Date-balanced portfolio parents, excluding all controllers of the child."""
    keys = ["portfolio_resolved", "region_id", "fuel", "block_id", "day_type", "season"]
    supported = (
        h.cohort_tier.eq("flagship")
        & h.portfolio_resolved.notna()
        & ~h.portfolio_resolved.isin(["Other", "Unknown", ""])
        & (h.maxavail_mw > 0)
    )
    history = h.loc[supported, [*keys, "station", "calendar_date", "frac", *W]].copy()
    history[W] = history[W].fillna(0).mul(history.frac, axis=0)
    parts = []
    for _, peers in history.groupby(keys[:3], observed=True):
        stations = peers.station.unique()
        if len(stations) < 2:
            continue
        for child in stations:
            others = peers[peers.station != child]
            daily = others.groupby([*keys, "calendar_date"], observed=True)[W].mean()
            table = daily.groupby(level=keys).mean()
            table["parent_days"] = daily.groupby(level=keys).size()
            table["station"] = child
            parts.append(table.reset_index())
    if not parts:
        return None
    return [*keys, "station"], pd.concat(parts).set_index([*keys, "station"], verify_integrity=True)


def _base_shares(ref, route):
    if route in ("B1_legacy", "B1_legacy_cap"):
        return normalize(ref[_MED].fillna(0)) * ref.median_frac.to_numpy()[:, None]
    if route == "B1_cumulative_median":
        cum = ref[_CUM].fillna(0).to_numpy()
        return np.diff(cum, prepend=0.0, append=1.0, axis=1) * ref.median_frac.to_numpy()[:, None]
    return ref[W].fillna(0).to_numpy() * ref.frac.to_numpy()[:, None]


def _fit_profiles(hourly, evening_hh, origin):
    """Fit from raw eligible observations. A full-sample library leaks into folds."""
    if hourly is None and evening_hh is None:
        return None
    if hourly is None or evening_hh is None:
        raise ValueError("hourly and evening profiles must be fitted together")
    result = []
    for data, field, n in ((hourly, "hour_start", 24), (evening_hh, "evening_hh_start", 12)):
        t = nem_series(data[field])
        keep = (t < STAGE_A_END) & (t < origin.normalize())
        for col in ("published_at", "received_at", "label_available_at"):
            if col in data:
                keep &= nem_series(data[col]) < origin
        if not keep.any():
            raise ValueError("no eligible lift profiles")
        h = data.loc[keep, ["model_entity", *MW]].copy()
        t = t[keep]
        h["season"] = t.dt.month % 12 // 3
        h["slot"] = t.dt.hour if n == 24 else (t.dt.hour - 15) * 2 + t.dt.minute // 30
        if (
            not h.slot.between(0, n - 1).all()
            or data.loc[keep].duplicated(["model_entity", field]).any()
        ):
            raise ValueError("duplicate or invalid lift profile observations")
        keys = ["model_entity", "slot"]
        overall = h.groupby(keys, observed=True)[list(MW)].mean()
        seasonal = h.groupby(["season", *keys], observed=True)[list(MW)].mean()
        result.append((n, overall, seasonal))
    return result


def _profile_arrays(fitted, names):
    if fitted is None:
        return np.ones((4, len(names), 36, 11)), np.ones((4, len(names), 36))
    parts = []
    for n, overall, seasonal in fitted:
        index = pd.MultiIndex.from_product([names, range(n)], names=overall.index.names)
        parent = overall.reindex(index)
        # New entities have no inherited slot pattern. A unit-flat seed leaves
        # their supported block means unchanged. No future profile is borrowed.
        values = []
        for s in range(4):
            if s in seasonal.index.levels[0]:
                z = seasonal.loc[s].reindex(index).fillna(parent)
            else:
                z = parent
            values.append(z.fillna(1).to_numpy(float).reshape(len(names), n, 12))
        parts.append(np.stack(values))
    mw = np.ascontiguousarray(np.concatenate(parts, axis=2))
    return np.ascontiguousarray(incremental_tranches(mw)), mw[..., 11]


def _route_vector(x, route):
    if isinstance(route, str):
        names = pd.Series(route, index=x.index)
    else:
        names = x.region_id.map(route)
    if not names.isin(ROUTES).all():
        raise ValueError("uncovered region or unknown v25 route")
    return names


class V25Model:
    """One fit for the complete set of lean controls at one issue and lead."""

    def __init__(self, panel, origin, *, lead_days=90, hourly=None, evening_hh=None):
        from .analogues import SharedDayMatcher

        self.origin = nem_time(origin)
        if lead_days not in (1, 90):
            raise ValueError("lead_days must be 1 or 90")
        self.lead_days = lead_days
        h, self.audit = _history(panel, self.origin)
        self.last = h.calendar_date.max()
        self.days = int(h.calendar_date.nunique())
        self.cold_starts = tuple(
            h.groupby("model_entity").offered_mw.max().loc[lambda v: v == 0].index
        )
        self.tables, self.regimes = _seasonal_tables(h)
        recent = h[
            (h.calendar_date >= self.origin.normalize() - pd.Timedelta(days=90))
            & (h.maxavail_mw > 0)
        ]
        self.recent = recent.groupby(_BY_ENTITY, observed=True)[["frac", *W]].mean()
        self.response = _responses(h)
        self.parent = _parents(h)
        self.priors = coal_priors(origin_date=self.origin).copy()
        self.matcher = SharedDayMatcher(h)
        # Inactive donors have no price-allocation evidence. Keep them in the
        # distance calculation, and route their affected rows to the baseline.
        self.donors = h.loc[h.offered_mw > 0].set_index(KEY, verify_integrity=True)[_BASE]
        self.profiles = _fit_profiles(hourly, evening_hh, self.origin)
        self.residual = None
        self.error_libraries = {}
        self.audit.update(
            origin=str(self.origin),
            train_last=str(self.last),
            train_days=self.days,
            lead_days=lead_days,
            coal_prior_stations=sorted(self.priors),
            profile_basis="flat" if self.profiles is None else "origin_seasonal",
        )

    def __getstate__(self):
        # Only the fixed seasonal design and lift are cached. A previous
        # prediction must never affect bundle identity or future fits.
        return {k: v for k, v in self.__dict__.items() if not k.startswith("_cache")}

    def _shapes(self, names):
        key = tuple(names)
        if getattr(self, "_cache_entities", None) != key:
            self._cache_profiles = _profile_arrays(self.profiles, names)
            self._cache_entities = key
        return self._cache_profiles

    def _reference(self, x):
        # Collapse repeated paths before joining the fixed seasonal hierarchy.
        keys = ["model_entity", "region_id", "fuel", "block_id", "day_type", "season", "year"]
        design = pd.util.hash_pandas_object(x[keys], index=False).to_numpy()
        if np.array_equal(design, getattr(self, "_cache_design", None)):
            return self._cache_reference.copy()
        unique = x[keys].drop_duplicates()
        ref = _fallback(
            unique.assign(year=unique.year - 1), self.tables, _MEASURES, required="frac"
        )
        ref[R] = np.nan
        mask = unique.fuel.isin(VRE)
        if mask.any():
            ref.loc[mask, R] = _fallback(
                unique.loc[mask], self.regimes, R, required=R[0]
            ).to_numpy()
        ref.index = pd.MultiIndex.from_frame(unique)
        result = lookup(ref, x, keys)
        # Single-entry cache. Avoid retaining a large, user-supplied batch.
        if len(x) <= 50000:
            self._cache_design = design
            self._cache_reference = result.copy()
        return result

    def _b1(self, x, ref, name):
        shares = _base_shares(ref, name)
        if name in ("B1_trailing_90d", "B1_hurdle", "B1_joint", "B1_v25"):
            recent = lookup(self.recent, x, _BY_ENTITY)
            ok = recent.frac.notna().to_numpy()
            if name in ("B1_joint", "B1_v25"):
                # Keep the non-responsive control unchanged from step 5.
                # Responsive rows shrink toward the seasonal joint prior.
                ok &= ~x.fuel.isin(["battery", "hydro", "gas"]).to_numpy()
            shares[ok] = (
                recent.loc[ok, W].fillna(0).to_numpy() * recent.frac[ok].to_numpy()[:, None]
            )
        if name in ("B1_hurdle", "B1_joint", "B1_v25") and self.response is not None:
            cuts, hurdle, joint = self.response
            rows = x.assign(load_bin=_load_bins(x, cuts))
            keys = [*_BY_ENTITY, "load_bin"]
            table = hurdle if name == "B1_hurdle" else joint
            conditional = lookup(table, rows, keys)
            ok = conditional.w0.notna().to_numpy()
            weight = np.ones(ok.sum())
            if name != "B1_hurdle":
                dates = conditional.support[ok].to_numpy()
                weight = dates / (dates + 20)
            shares[ok] += (conditional.loc[ok, W].to_numpy() - shares[ok]) * weight[:, None]
        return shares

    def _c1(self, x, ref, name):
        shares = _base_shares(ref, "B1_seasonal_mean")
        if self.parent is not None:
            keys, table = self.parent
            peers = lookup(table, x, keys)
            ok = (x.cohort_tier.eq("flagship") & peers.parent_days.notna()).to_numpy()
            # Cap the prior strength at 15 independent dates. Count the child
            # and parent support only once per calendar day.
            strength = peers.parent_days[ok].clip(upper=15).to_numpy()
            alpha = strength / (strength + ref.support[ok].to_numpy())
            shares[ok] += alpha[:, None] * (peers.loc[ok, W].to_numpy() - shares[ok])
        if name == "C1_parent":
            return shares
        water = name in ("C1_structural", "C1_residual")
        flag = x.cohort_tier.eq("flagship")
        shift = fuel_shift(x, ref, hydro=water, priors=self.priors)
        use = ((flag | ((x.region_id == "TAS1") & (x.fuel == "hydro"))) & (shift != 0)).to_numpy()
        shares[use] = reprice(shares[use], shift[use], "tiered") * shares[use].sum(1, keepdims=True)
        if name == "C1_residual":
            if self.residual is None:
                raise ValueError("fit an eligible OOF residual before requesting C1_residual")
            shares = self.residual.apply(x, shares)
        return shares

    def _b2(self, x, ref, routes, seed, repricing, b3_blend, metadata, central):
        from .analogues import donor_diagnostics

        log = self.matcher.match(x, seed=seed, include_neighbours=central)
        match = lookup(log.set_index(["path_id", "calendar_date"]), x, ["path_id", "calendar_date"])
        seasonal = _base_shares(ref, "B1_seasonal_mean")
        shares = seasonal.copy()
        dispatchable = (~x.fuel.isin(VRE) & routes.str.startswith("B2_")).to_numpy()
        supported = np.zeros(len(x), bool)
        # OOF A innovations use the conditional mean, not another stochastic
        # neighbour. A missing entity retains its seasonal contribution for
        # that draw. The weights of the other dates are never renormalized.
        choices = (
            [(match[f"neighbour_{j}"], match[f"weight_{j}"].to_numpy()) for j in range(5)]
            if central
            else [(match.donor_date, np.ones(len(x)))]
        )
        for dates, probability in choices:
            rows = dispatchable & (probability > 0) & dates.notna().to_numpy()
            if not rows.any():
                continue
            design = x.loc[rows].assign(calendar_date=dates[rows])
            donor = lookup(self.donors, design, KEY)
            donor = donor[donor.frac.notna()]
            ids = donor.index.to_numpy()
            supported[ids] = True
            weights = donor[W].to_numpy(copy=True)
            if repricing != "none" and len(ids):
                shift = fuel_shift(x.loc[ids], donor, priors=self.priors)
                change = (shift != 0) & x.loc[ids, "cohort_tier"].eq("flagship").to_numpy()
                weights[change] = reprice(weights[change], shift[change], repricing)
            vector = weights * donor.frac.to_numpy()[:, None]
            if central:
                shares[ids] += probability[ids, None] * (vector - seasonal[ids])
            else:
                shares[ids] = vector
        protect = (
            routes.eq("B2_hybrid_B3") & x.fuel.str.endswith("coal") & x.block_id.eq(BLOCKS[2])
        ).to_numpy()
        shares[protect] = (1 - b3_blend) * shares[protect] + b3_blend * seasonal[protect]
        metadata.update(
            donors=log,
            donor_diagnostics=donor_diagnostics(log),
            seasonal_fallback_rows=int((~supported & dispatchable).sum()),
            conditional_centre=central,
            b3_coal_rows=int(protect.sum()),
        )
        return shares

    def predict(
        self,
        frame,
        route="B1_v25",
        *,
        seed=42,
        repricing="tiered",
        b3_blend=1.0,
        sigma_lgc=3.0,
        intensity=0.0,
        analogue_mean=False,
    ):
        """Predict MW and supported five-regime shares in the input row order.

        Pass a route ID or a region -> route map. B2 variants use the same
        fleet donor even when just one region is routed to the analogue.
        """
        if (
            repricing not in ("none", "uniform", "tiered")
            or b3_blend not in (0, 0.5, 1)
            or not np.isfinite(sigma_lgc)
            or sigma_lgc < 0
            or intensity not in (0, 0.5, 1)
        ):
            raise ValueError("invalid v25 treatment")
        x = prepare(frame)
        if (
            not len(x)
            or x.duplicated(["path_id", *KEY]).any()
            or x.calendar_date.isna().any()
            or (x.calendar_date < self.origin.normalize() + pd.Timedelta(days=self.lead_days)).any()
            or x.calendar_date.between(STAGE_A_END, "2026-10-01", inclusive="left").any()
        ):
            raise ValueError("invalid, overlapping or quarantined delivery grid")
        x["station"] = x.station.fillna(x.model_entity)
        routes = _route_vector(x, route)
        ref = self._reference(x)
        shares = np.zeros((len(x), 11))
        metadata = dict(self.audit, innovation_applied=bool(intensity))
        vre = x.fuel.isin(VRE).to_numpy()
        b2 = routes.str.startswith("B2_").to_numpy()
        if b2.any():
            all_b2 = self._b2(x, ref, routes, seed, repricing, b3_blend, metadata, analogue_mean)
            shares[b2] = all_b2[b2]
        for name in routes[~b2].unique():
            rows = routes.eq(name)
            predict = self._b1 if name.startswith("B1_") else self._c1
            shares[rows] = predict(x.loc[rows], ref.loc[rows], name)
        # VRE follows the supported seasonal reference for every route,
        # regardless of the donor's offer fraction or censored regime columns.
        shares[vre] = _base_shares(ref.loc[vre], "B1_seasonal_mean")
        # The finite 35-donor control keeps the legacy normalized medians
        # wherever supported, with the same strict packing and support gates.
        legacy = (
            vre & routes.isin(["B1_legacy", "B1_legacy_cap", "B1_cumulative_median"]).to_numpy()
        )
        if legacy.any():
            active = legacy & (ref[_REGIME_MED].sum(axis=1) > 0).to_numpy()
            regime = ref.loc[active, _REGIME_MED].to_numpy(float)
            ref.loc[active, R] = regime / regime.sum(1, keepdims=True)
            shares[legacy] = _base_shares(ref.loc[legacy], "B1_legacy")
        frac = shares.sum(1)
        if not np.isfinite(shares).all() or (shares < -1e-12).any() or (frac > 1 + 1e-10).any():
            raise ArithmeticError("invalid predicted allocation")
        cap = x.maxavail_mw.to_numpy(float)
        offered = cap * np.clip(frac, 0, 1)
        w = normalize(shares)
        values = np.column_stack(
            (np.minimum(w.cumsum(1)[:, :10], 1) * offered[:, None], offered, cap)
        )
        check_curves(values)
        if intensity:
            from .error_blocks import apply_bid_blocks

            for name in routes.unique():
                if name not in self.error_libraries:
                    raise ValueError(f"no eligible OOF error library for {name}")
                library = self.error_libraries[name]
                if name.startswith("B2_") and library.attrs.get("analogue_treatment") != (
                    repricing,
                    b3_blend if name == "B2_hybrid_B3" else 0.0,
                ):
                    raise ValueError("OOF analogue treatment differs from this forecast")
                if (
                    "source_sha256" in self.audit
                    and not library.source_sha256.eq(self.audit["source_sha256"]).all()
                ):
                    raise ValueError("OOF library from another source snapshot")
                apply_bid_blocks(
                    x,
                    routes.eq(name).to_numpy(),
                    values,
                    ref,
                    library,
                    origin=self.origin,
                    model=name,
                    lead_days=self.lead_days,
                    intensity=intensity,
                    seed=seed,
                    diagnostics=metadata,
                )
        if vre.any():
            if not np.isfinite(x.loc[vre, "lgc_aud_mwh"]).all():
                raise ValueError("missing VRE scenario LGC")
            ref["sigma_lgc"] = sigma_lgc
            w = vre_weights(x, ref, w)
            values[vre, :10] = np.minimum(w[vre].cumsum(1)[:, :10], 1) * values[vre, 10:11]
        check_curves(values)
        out = x[ID_COLS].copy()
        out[list(MW)] = values
        out[R] = ref[R].to_numpy()
        return BlockStackForecast(out, route if isinstance(route, str) else "regional", metadata)


@dataclass
class SlotPath:
    """One unrounded path. Slots and blocks retain the explicit offered-MW column."""

    days: pd.DatetimeIndex
    entities: pd.DataFrame
    regions: np.ndarray
    blocks: np.ndarray
    slots: np.ndarray
    regimes: np.ndarray
    audit: dict

    def regional(
        self,
        segments="hh",
        *,
        columns=None,
        cf=None,
        resource_mw=None,
        vre_supply_mode="submitted",
        exclude=None,
    ):
        values = evaluate_slots_from_blocks(
            self.slots,
            vre_mask=self.entities.fuel.isin(VRE).to_numpy(),
            cf=cf,
            resource_mw=resource_mw,
            vre_supply_mode=vre_supply_mode,
            segments=segments,
        )
        return reconcile_entity_to_regional(values, self.regions, columns=columns, exclude=exclude)


def evaluate_path(
    model,
    frame,
    route="B1_v25",
    *,
    seed=42,
    repricing="tiered",
    b3_blend=1.0,
    sigma_lgc=3.0,
    intensity=0.0,
    pack=None,
    slot_caps=None,
):
    """Use exactly the same lift, optional overlays and HH kernel in both modes.

    The input contains one path and all five blocks per active entity-day.
    Absent controller-day combinations in the union have zero MW.
    """
    if frame.path_id.nunique() != 1:
        raise ValueError("evaluate_path expects one path")
    pred = model.predict(
        frame,
        route,
        seed=seed,
        repricing=repricing,
        b3_blend=b3_blend,
        sigma_lgc=sigma_lgc,
        intensity=intensity,
    )
    bids = pred.df
    if pack is not None:
        overlays(bids, frame.reset_index(drop=True), pack)
    keys = ["calendar_date", "block_id", "model_entity"]
    entities = (
        bids[["model_entity", "region_id", "reporting_bucket", "cohort_tier", "fuel"]]
        .drop_duplicates()
        .sort_values("model_entity", ignore_index=True)
    )
    if (
        entities.model_entity.duplicated().any()
        or not bids.block_id.isin(BLOCKS).all()
        or not bids.groupby(["calendar_date", "model_entity"], observed=True).size().eq(5).all()
    ):
        raise ValueError("incomplete active blocks or inconsistent entity hierarchy")
    days = pd.DatetimeIndex(bids.calendar_date.unique()).sort_values()
    index = pd.MultiIndex.from_product([days, BLOCKS, entities.model_entity], names=keys)
    if "physical_mw" in frame:
        bids["physical_mw"] = frame.physical_mw.to_numpy(float)
    ordered = bids.set_index(keys, verify_integrity=True).reindex(index, fill_value=0.0)
    shape = (len(days), 5, len(entities))
    z = check_curves(ordered[list(MW)].to_numpy(float).reshape(*shape, 12))
    regimes = ordered[R].to_numpy(float).reshape(*shape, 5)
    profiles, availability = model._shapes(entities.model_entity)
    groups = np.asarray(days.month % 12 // 3, dtype=int)
    cap = ~_route_vector(entities, route).isin(B1_STEPS[:-1]).to_numpy()
    if slot_caps is not None and not cap.all():
        raise ValueError("explicit slot caps require a cap-aware route")
    if cap.any():
        from .lift import cap_aware_lift

        physical = (
            ordered.physical_mw.to_numpy().reshape(shape) if "physical_mw" in ordered else None
        )
        slots = cap_aware_lift(
            z,
            profiles,
            groups,
            slot_caps=slot_caps,
            physical_mw=physical,
            capacity_profiles=availability if slot_caps is None else None,
        )
        if not cap.all():
            slots[:, :, ~cap] = evaluate_slots_from_blocks(
                z[:, :, ~cap], profiles[:, ~cap], groups, vre_supply_mode="submitted"
            )
    else:
        slots = evaluate_slots_from_blocks(z, profiles, groups, vre_supply_mode="submitted")
    regions = np.array([NEM_REGIONS.index(r) for r in entities.region_id])
    rebuilt = evaluate_slots_from_blocks(slots, segments="block", vre_supply_mode="submitted")
    error = float(np.max(abs(rebuilt - z)))
    if error > 1e-8:
        raise ArithmeticError("block MW did not reconcile")
    pred.metadata["max_block_mean_error_mw"] = error
    return SlotPath(days, entities, regions, z, slots, regimes, pred.metadata)


class V25Predictor:
    """Adapter for run_v25, replay and exact_shapley with LP disabled."""

    def __init__(
        self,
        model,
        routes="B1_v25",
        *,
        digest=None,
        repricing="tiered",
        b3_blend=1.0,
        sigma_lgc=3.0,
        intensity=0.0,
    ):
        import joblib

        self.model = model
        self.routes = (
            dict.fromkeys(NEM_REGIONS, routes)
            if isinstance(routes, str)
            else {r: routes[r] for r in NEM_REGIONS}
        )
        self.options = dict(
            repricing=repricing, b3_blend=b3_blend, sigma_lgc=sigma_lgc, intensity=intensity
        )
        identity = digest or joblib.hash(model)
        spec = sha256(repr((self.routes, self.options)).encode()).hexdigest()[:16]
        self.model_id = f"v25_lean:{identity}:{model.lead_days}:{spec}"

    def predict(self, scenario_inputs, assumption_pack):
        return _ForwardFleet(self, scenario_inputs, assumption_pack)


class _ForwardFleet:
    """Keep only one full HH path. Regional arrays are inexpensive to retain."""

    def __init__(self, predictor, x, pack):
        self.predictor, self.x, self.pack = predictor, x, pack
        self.d = d = x.draws
        self.routes = predictor.routes
        self.audit = dict(predictor.model.audit, **predictor.options, max_block_mean_error_mw=0.0)
        self._last = None
        self._regimes = {}
        self._base = inputs(d.entities, d.days.tz_localize(None), pack)
        if not d.entities.model_entity.is_monotonic_increasing:
            raise ValueError("forward entities must be in canonical order")
        # Freeze this coalition's inputs. The engine may reuse ScenarioInputs
        # with different quotes during paired attribution.
        self._cap = x.daily_mw.copy()
        self._cap[..., d.entities.model_entity.isin(predictor.model.cold_starts)] = 0.0
        load = x.requirement.copy()
        for j in np.flatnonzero(d.vre):
            load[..., d.reg[j]] -= self._cap[:, :, None, j] * x.cf[d.fuels[j]][..., d.reg[j]]
        self._net = np.stack(
            [load[:, :, 2 * a : 2 * b].mean(2) for _, a, b, _ in DIURNAL_BLOCKS], axis=2
        )
        self._logs = {}

    def _submitted(self, i):
        if self._last is not None and self._last[0] == i:
            return self._last[1]
        d = self.d
        frame = self._base.copy()
        frame["path_id"] = i
        frame["maxavail_mw"] = np.repeat(self._cap[i, :, None, :], 5, axis=1).ravel()
        frame["physical_mw"] = frame.maxavail_mw
        frame["net_load_mw"] = self._net[i][:, :, d.reg].ravel()
        result = evaluate_path(
            self.predictor.model,
            frame,
            self.routes,
            seed=d.seed,
            pack=self.pack,
            **self.predictor.options,
        )
        if not np.array_equal(d.entities.model_entity, result.entities.model_entity):
            raise ValueError("forward hierarchy changed in slot evaluation")
        self.audit["max_block_mean_error_mw"] = max(
            self.audit["max_block_mean_error_mw"], result.audit["max_block_mean_error_mw"]
        )
        if "donors" in result.audit:
            self._logs[i] = result.audit["donors"]
        duration = np.array([b - a for _, a, b, _ in DIURNAL_BLOCKS])
        offered = result.blocks[:, :, d.vre, 10] * duration[None, :, None]
        self._regimes[i] = (
            (result.regimes[:, :, d.vre] * offered[..., None]).sum(0),
            offered.sum(0),
        )
        self._last = (i, result.slots)
        return result.slots

    @property
    def regime_totals(self):
        from dataclasses import asdict
        from .analogues import donor_diagnostics

        d = self.d
        for i in range(d.n):
            if i not in self._regimes:
                self._submitted(i)
        if self._logs:
            self.audit["donor_diagnostics"] = asdict(
                donor_diagnostics(pd.concat([self._logs[i] for i in range(d.n)], ignore_index=True))
            )
        total = [sum(self._regimes[i][j] for i in range(d.n)) for j in (0, 1)]
        return {
            name: (total[0][:, k], total[1][:, k])
            for k, name in enumerate(d.entities.model_entity[d.vre])
        }

    @property
    def shares(self):
        return {
            name: dict(zip(REGIMES, weighted_regime_shares(mw, offered)))
            for name, (mw, offered) in self.regime_totals.items()
        }

    def path(self, i, resolution, *, vre_supply_mode="clip"):
        d = self.d
        slots = self._submitted(i)
        if isinstance(resolution, str) and resolution == "hh" and vre_supply_mode == "submitted":
            return slots.copy()
        cf = None
        if d.vre.any() and vre_supply_mode != "submitted":
            cf = np.stack(
                [self.x.cf[d.fuels[e]][i, :, :, d.reg[e]] for e in np.flatnonzero(d.vre)], axis=-1
            )
        return evaluate_slots_from_blocks(
            slots, vre_mask=d.vre, cf=cf, vre_supply_mode=vre_supply_mode, segments=resolution
        )

    def regional(self, segments, columns, exclude_storage=False, *, vre_supply_mode="clip"):
        return np.stack(
            [
                reconcile_entity_to_regional(
                    self.path(i, segments, vre_supply_mode=vre_supply_mode),
                    self.d.reg,
                    columns=columns,
                    exclude=self.d.bess if exclude_storage else None,
                )
                for i in range(self.d.n)
            ]
        )
