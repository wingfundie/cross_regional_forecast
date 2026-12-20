"""Joint daily donor selection across the entire modelled fleet."""

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from bidstack.config import RRN_PRICE_KNOTS
from .benchmarks import B1SeasonalModel, forecast, vre_weights, lookup, W, VALUES
from .contracts import BlockStackForecast
from .structural import fuel_shift, reprice

FEATURES = [
    "net_load_mw",
    "ramp_mw",
    "outages_mw",
    "gas_aud_gj",
    "coal_aud_t",
    "lgc_aud_mwh",
]


def _ladder_weights(rows, ladder, shifts, mode):
    """Reprice retained, capped RRN bands before collapsing to fixed knots.

    band_mw is already weighted by interval count within the donor block.
    Several DUIDs and several ladder changes can belong to a single block.
    """
    keys = ["model_entity", "block_id", "donor_date"]
    data = (
        rows[keys]
        .assign(row=rows.index, shift=shifts)
        .merge(ladder, how="inner", on=keys)
    )
    prices = data.price_rrn.to_numpy(float)
    factors = np.ones(len(data))
    if mode == "tiered":
        factors = np.interp(
            prices,
            [*RRN_PRICE_KNOTS, 1500.0],
            [0, 0, 0.1, 0.2, 0.7, 1, 1, 1, 0.5, 0.1, 0],
        )
    bins = np.searchsorted(RRN_PRICE_KNOTS, prices + data["shift"].to_numpy() * factors)
    ids, positions = np.unique(data.row.to_numpy(), return_inverse=True)
    mw = np.zeros((len(ids), 11))
    np.add.at(mw, (positions, bins), data.band_mw.to_numpy())
    active = mw.sum(1) > 0
    return ids[active], mw[active]


class B2JointDonorAnalogueModel(B1SeasonalModel):
    def __init__(
        self,
        donor_mode="shared",
        repricing_mode="tiered",
        max_distance=3.0,
        k=5,
        seed=0,
    ):
        if donor_mode not in ("shared", "independent") or repricing_mode not in (
            "none",
            "uniform",
            "tiered",
        ):
            raise ValueError("invalid donor or repricing mode")
        if k < 1 or max_distance < 0:
            raise ValueError("invalid donor support")
        self.donor_mode, self.repricing_mode = donor_mode, repricing_mode
        self.k, self.max_distance, self.seed = k, max_distance, seed

    def fit(self, train_panel, context):
        super().fit(train_panel, context)
        self.features = [
            f for f in FEATURES if f in self.history and self.history[f].notna().any()
        ]
        self.keys = ["calendar_date", "model_entity", "block_id"]
        self.curves = self.history.set_index(self.keys, verify_integrity=True)[VALUES]
        self.ladder = None
        if context.get("rrn_bands") is not None:
            bands = context["rrn_bands"][self.keys + ["price_rrn", "band_mw"]].copy()
            from .contracts import nem_series

            bands["calendar_date"] = nem_series(bands.calendar_date)
            bands = bands.merge(
                self.history[self.keys + ["offered_mw"]], on=self.keys, validate="m:1"
            )
            if (
                not np.isfinite(bands[["price_rrn", "band_mw"]]).all().all()
                or (bands.band_mw < 0).any()
            ):
                raise ValueError("invalid donor ladder")
            totals = bands.groupby(self.keys, observed=True).band_mw.transform("sum")
            if not np.allclose(totals, bands.offered_mw, atol=0.251):
                raise ValueError("incomplete donor ladder")
            self.ladder = bands.rename(columns={"calendar_date": "donor_date"})
        return self

    def _match(self, h, x, rng):
        # Keep each region/block dimension. The shared distance is not a NEM average.
        features = [f for f in self.features if f in x and x[f].notna().any()]
        if not features or h.empty:
            return []

        def matrix(rows, keys):
            return (
                rows.groupby(keys + ["region_id", "block_id"], observed=True)[features]
                .mean()
                .unstack(["region_id", "block_id"])
            )

        train = matrix(h, ["calendar_date"])
        test = matrix(x, ["path_id", "calendar_date"])
        train = train.reindex(columns=test.columns).dropna()
        if train.empty:
            return []
        scale = train.std(ddof=0).replace(0, 1)
        center = train.mean()
        a = ((train - center) / scale).to_numpy()
        b = ((test - center) / scale).to_numpy()
        day = h.groupby("calendar_date").day_type.first().reindex(train.index)
        wanted = (
            x.groupby(["path_id", "calendar_date"]).day_type.first().reindex(test.index)
        )
        result = []
        for start in range(0, len(b), 512):
            d = cdist(b[start : start + 512], a) / np.sqrt(a.shape[1])
            for j, dist in enumerate(d, start):
                valid = np.where(
                    (day.to_numpy() == wanted.iloc[j]) & (dist <= self.max_distance)
                )[0]
                if not len(valid):
                    continue
                near = valid[np.argsort(dist[valid], kind="stable")[: self.k]]
                prob = np.exp(-0.5 * (dist[near] ** 2 - dist[near].min() ** 2))
                prob /= prob.sum()
                donor = rng.choice(near, p=prob)
                result.append(
                    (
                        *test.index[j],
                        train.index[donor],
                        float(dist[donor]),
                        float(1 / (prob @ prob)),
                    )
                )
        return result

    def predict(self, scenario_block_inputs, context) -> BlockStackForecast:
        x = self._scenario(scenario_block_inputs, context)
        rng = np.random.default_rng(context.get("seed", self.seed))
        keys = ["path_id", "calendar_date"]
        if self.donor_mode == "shared":
            logs = self._match(self.history, x, rng)
        else:
            logs = []
            for entity, group in x.groupby("model_entity", observed=True):
                h = self.history[self.history.model_entity == entity]
                logs.extend(
                    (p, d, entity, *rest) for p, d, *rest in self._match(h, group, rng)
                )
            keys += ["model_entity"]
        columns = keys + ["donor_date", "distance", "N_eff"]
        match = pd.DataFrame(logs, columns=columns)
        donors = x[keys].drop_duplicates().merge(match, how="left", on=keys)
        joined = x.merge(donors, on=keys, how="left", validate="m:1")
        ref = lookup(
            self.curves,
            x.assign(calendar_date=pd.to_datetime(joined.donor_date)),
            self.keys,
        )
        miss = ref.frac.isna()
        if miss.any():
            ref.loc[miss] = self._reference(x.loc[miss])
        w = ref[W].fillna(0).to_numpy()
        ok = (~miss).to_numpy()
        shift = fuel_shift(x, ref)
        w[ok] = reprice(w[ok], shift[ok], self.repricing_mode)
        exact = 0
        if self.ladder is not None and self.repricing_mode != "none" and ok.any():
            ids, mw = _ladder_weights(
                joined.loc[ok], self.ladder, shift[ok], self.repricing_mode
            )
            w[ids] = mw
            exact = len(ids)
        dynamic = (
            miss if self.repricing_mode == "none" else pd.Series(True, index=x.index)
        )
        moved = vre_weights(x, ref, w.copy())
        w[dynamic] = moved[dynamic]
        audit = donors.astype(object).where(donors.notna(), None)
        for c in ("calendar_date", "donor_date"):
            audit[c] = audit[c].map(lambda v: None if v is None else str(v))
        return forecast(
            x,
            ref.frac,
            w,
            "B2",
            dict(
                donor_mode=self.donor_mode,
                repricing_mode=self.repricing_mode,
                donors=audit.to_dict("records"),
                fallback_share=float(miss.mean()),
                exact_ladder_rows=exact,
            ),
        )
