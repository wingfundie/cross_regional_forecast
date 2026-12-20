"""Quarter boundaries and exclusive information cutoffs, in NEM time."""

from dataclasses import dataclass
import pandas as pd
from bidstack.layer2.contracts import NEM, nem_series, nem_time


@dataclass(frozen=True)
class Fold:
    quarter: str
    train_start: pd.Timestamp
    origin: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp
    lead_days: int
    mode: str
    diagnostic: bool

    def split(self, panel):
        dates = nem_series(panel.calendar_date)
        return (
            panel[
                (dates >= nem_time(self.train_start)) & (dates < nem_time(self.origin))
            ].copy(),
            panel[
                (dates >= nem_time(self.test_start)) & (dates < nem_time(self.test_end))
            ].copy(),
        )


def rolling_folds(stage_b=False, include_diagnostic=True):
    """Never touch FY27Q1. T-90 truncates the nominal warm-up before delivery."""
    first = (
        "2025-01-01"
        if stage_b
        else ("2025-07-01" if include_diagnostic else "2025-10-01")
    )
    train = pd.Timestamp("2023-07-01" if stage_b else "2024-08-01", tz=NEM)
    for start in pd.date_range(first, "2026-04-01", freq="QS", tz=NEM):
        p = start.tz_localize(None).to_period("Q-JUN")
        for lead in (90, 1):
            for mode in ("A", "B"):
                yield Fold(
                    f"FY{p.qyear%100:02}Q{p.quarter}",
                    train,
                    start - pd.Timedelta(days=lead),
                    start,
                    start + pd.DateOffset(months=3),
                    lead,
                    mode,
                    not stage_b and p.quarter == 1,
                )
