"""Chronological cross-fitting of bounded, centred log-ratio corrections."""

import numpy as np
import pandas as pd
from .benchmarks import forecast, training_rows
from .contracts import BlockStackForecast, incremental_mw, normalize
from .structural import C1Stage1StructuralModel


def log_ratio(weights, eps=1e-4):
    z = np.log(normalize(weights) + eps)
    return z - z.mean(axis=1, keepdims=True)


class C1HierarchicalHybridModel(C1Stage1StructuralModel):
    def __init__(
        self,
        max_tree_depth=4,
        complexity_cap=False,
        n_splits=4,
        log_bound=1.0,
        **kwargs
    ):
        super().__init__(**kwargs)
        if n_splits < 1 or max_tree_depth < 1 or log_bound <= 0:
            raise ValueError("invalid GBDT configuration")
        self.max_tree_depth = (
            min(2, max_tree_depth) if complexity_cap else max_tree_depth
        )
        self.complexity_cap = complexity_cap
        self.n_splits = n_splits
        self.log_bound = log_bound

    def _features(self, x, anchor):
        cols = [
            "net_load_mw",
            "ramp_mw",
            "outages_mw",
            "gas_aud_gj",
            "coal_aud_t",
            "lgc_aud_mwh",
            "maxavail_mw",
        ]
        if self.feature_stage >= 2:
            cols.append("storage_minus_psl")
        if self.feature_stage >= 3:
            cols.append("residual_mw")
        data = x.reindex(columns=cols).astype(float)
        data["weekday"] = x.calendar_date.dt.weekday
        data["month"] = x.calendar_date.dt.month
        for col in [
            "block_id",
            "region_id",
            "fuel",
            "model_entity",
            "portfolio_resolved",
        ]:
            data[col] = pd.Categorical(x[col], categories=self.codes[col]).codes
        return np.column_stack([data, normalize(incremental_mw(anchor))])

    def fit(self, train_panel, context):
        from lightgbm import LGBMRegressor

        h = training_rows(train_panel, context)
        self.codes = {
            c: h[c].unique()
            for c in [
                "block_id",
                "region_id",
                "fuel",
                "model_entity",
                "portfolio_resolved",
            ]
        }
        self.oof_folds = []
        features = []
        targets = []
        dates = h.calendar_date.unique()
        for days in np.array_split(dates, self.n_splits + 1)[1:]:
            if len(days) == 0:
                continue
            cutoff = pd.Timestamp(days[0]) - pd.Timedelta(
                days=context.get("lead_days", 1)
            )
            before = h[h.calendar_date < cutoff]
            test = h[
                h.calendar_date.isin(days)
                & h.cohort_tier.eq("flagship")
                & (h.offered_mw > 0)
            ].reset_index(drop=True)
            if before.empty or test.empty:
                continue
            # No outer-window corporate scenario or forward prices in historical fits.
            fold = {"origin": cutoff}
            model = C1Stage1StructuralModel(
                self.prior_strength, self.feature_stage, self.tas_pool_challenger
            ).fit(before, fold)
            anchor = model.predict(test, fold).df
            self.oof_folds.append(
                (
                    before.calendar_date.max(),
                    cutoff,
                    test.calendar_date.min(),
                    len(test),
                )
            )
            features.append(self._features(test, anchor))
            targets.append(
                log_ratio(incremental_mw(test)) - log_ratio(incremental_mw(anchor))
            )
        self.trees = []
        if features:
            X = np.vstack(features)
            Y = np.vstack(targets).clip(-self.log_bound, self.log_bound)
            for y in Y.T:
                tree = LGBMRegressor(
                    n_estimators=24 if self.complexity_cap else 60,
                    learning_rate=0.04,
                    num_leaves=min(15, 2**self.max_tree_depth),
                    max_depth=self.max_tree_depth,
                    reg_alpha=0.3,
                    reg_lambda=15,
                    min_child_samples=30,
                    n_jobs=1,
                    random_state=17,
                    verbosity=-1,
                )
                self.trees.append(tree.fit(X, y))
        super().fit(train_panel, context)
        return self

    def predict(self, scenario_block_inputs, context) -> BlockStackForecast:
        base = super().predict(scenario_block_inputs, context)
        x = self._scenario(scenario_block_inputs, context)
        mw = incremental_mw(base.df)
        flag = x.cohort_tier.eq("flagship").to_numpy()
        if self.trees and flag.any():
            X = self._features(x, base.df)[flag]
            shift = np.column_stack(
                [m.booster_.predict(X, num_threads=1) for m in self.trees]
            )
            mw[flag] *= np.exp(shift.clip(-self.log_bound, self.log_bound))
        frac = (base.df.offered_mw / base.df.maxavail_mw.replace(0, np.nan)).fillna(0)
        return forecast(
            x,
            frac,
            mw,
            "C1",
            dict(
                **base.metadata,
                oof_rows=sum(f[-1] for f in self.oof_folds),
                max_tree_depth=self.max_tree_depth,
                complexity_cap=self.complexity_cap
            ),
        )
