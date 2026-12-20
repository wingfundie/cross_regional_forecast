"""Fit conditional incremental MW shapes using pre-origin data only."""

import numpy as np
import pandas as pd
from bidstack.layer2.contracts import (
    decode_panel,
    incremental_mw,
    nem_time,
    nem_series,
    NEM,
)

ZONE = dict(
    NSW1="Sydney", QLD1="Brisbane", TAS1="Hobart", SA1="Adelaide", VIC1="Melbourne"
)
W = [f"inc{i}" for i in range(11)]


class DiurnalLibrary:
    def __init__(self, min_days=3):
        self.min_days = min_days
        self.tables = {}
        self.thresholds = {}

    def _keys(self, x, time, fit=False):
        x = x.copy().reset_index(drop=True)
        t = nem_series(x[time])
        x["season"] = (t.dt.month % 12) // 3
        x["slot"] = t.dt.hour * 2 + t.dt.minute // 30
        if "local_clock_or_sunset_bin" not in x:
            x["local_clock_or_sunset_bin"] = 0
            for region, idx in x.groupby("region_id", observed=True).groups.items():
                local = (
                    t.loc[idx]
                    .dt.tz_localize(NEM)
                    .dt.tz_convert("Australia/" + ZONE[region])
                )
                x.loc[idx, "local_clock_or_sunset_bin"] = (
                    local.dt.hour * 2 + local.dt.minute // 30
                )
        if "net_load_tercile" not in x:
            x["net_load_tercile"] = 1
            if "net_load_mw" in x:
                for region, idx in x.groupby("region_id", observed=True).groups.items():
                    z = x.loc[idx, "net_load_mw"]
                    if fit:
                        self.thresholds[time, region] = z.quantile(
                            [1 / 3, 2 / 3]
                        ).to_numpy()
                    if (time, region) in self.thresholds:
                        x.loc[idx, "net_load_tercile"] = np.searchsorted(
                            self.thresholds[time, region], z
                        )
        return x

    def fit(self, hourly_df, evening_hh_df, cutoff):
        self.cutoff = nem_time(cutoff)
        self.tables.clear()
        self.thresholds.clear()
        for source, time in [
            (hourly_df, "hour_start"),
            (evening_hh_df, "evening_hh_start"),
        ]:
            if source is None:
                continue
            t = nem_series(source[time])
            eligible = (
                t + pd.Timedelta(minutes=60 if time == "hour_start" else 30)
                <= self.cutoff
            )
            if time == "evening_hh_start":
                eligible &= t.dt.hour.between(15, 20)
            x = self._keys(decode_panel(source.loc[eligible]), time, True)
            x[W] = incremental_mw(x)
            x["day"] = nem_series(x[time]).dt.normalize()
            self.tables[time] = []
            for base in (["model_entity"], ["region_id", "fuel"]):
                for extra in (
                    ["season", "net_load_tercile", "local_clock_or_sunset_bin"],
                    ["season"],
                    [],
                ):
                    keys = base + extra + ["slot"]
                    g = x.groupby(keys, observed=True)
                    threshold = self.min_days if base == ["model_entity"] else 1
                    self.tables[time].append(
                        (
                            keys,
                            g[W]
                            .mean()
                            .loc[g.day.nunique() >= threshold]
                            .astype("float32"),
                        )
                    )
        return self

    def profiles(self, frame, time):
        x = self._keys(frame, time)
        result = np.full((len(x), 11), np.nan)
        for keys, table in self.tables.get(time, []):
            missing = np.isnan(result[:, 0])
            if not missing.any():
                break
            result[missing] = table.reindex(
                pd.MultiIndex.from_frame(x.loc[missing, keys])
            ).to_numpy()
        return np.nan_to_num(result, nan=1.0)
