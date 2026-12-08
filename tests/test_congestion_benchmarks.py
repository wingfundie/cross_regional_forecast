import pandas as pd
import pytest

from nemic.congestion.benchmarks import _clock, _matched_scores, _parse


def _fixture(day, omitted=(), duplicated=False):
    lines = ["C,NEMP.WORLD,PREDISPATCHIS,AEMO,PUBLIC,2026/03/01,23:31:00"]
    for table, identifier, value, ids in (
        ("REGION_PRICES", "REGIONID", "RRP", ["NSW1", "QLD1", "VIC1", "SA1", "TAS1"]),
        ("INTERCONNECTOR_SOLN", "INTERCONNECTORID", "MWFLOW", ["NSW1-QLD1"]),
    ):
        lines.append(f"I,PREDISPATCH,{table},1,PREDISPATCHSEQNO,RUNNO,INTERVENTION,DATETIME,{identifier},{value}")
        for i, stamp in enumerate(_clock(day)):
            for key in ids:
                if (key, i) not in omitted:
                    lines.append(f"D,PREDISPATCH,{table},1,123,1,0,{stamp},{key},-3")
                if key == "NSW1-QLD1" and i == 47:
                    lines.append(f"D,PREDISPATCH,{table},1,123,1,{0 if duplicated else 1},{stamp},{key},99")
    return "\n".join(lines).encode()


def test_complete_coherent_vintage_rejects_missing_or_conflicting_records():
    day, created = pd.Timestamp("2026-03-02"), pd.Timestamp("2026-03-01 23:31")
    wide, seq = _parse(_fixture(day), created, day, ["QNI"])
    assert seq == "123" and len(wide) == 48
    assert wide.index[-1] == pd.Timestamp("2026-03-03 00:00")
    assert wide.iloc[-1]["QNI.flow"] == -3
    assert _parse(_fixture(day, [("NSW1", 0)]), created, day, ["QNI"]) is None
    assert _parse(_fixture(day, duplicated=True), created, day, ["QNI"]) is None
    with pytest.raises(ValueError, match="creation timestamp"):
        _parse(_fixture(day), day, day, ["QNI"])


def test_three_way_score_drops_days_missing_either_control():
    days = ["2025-01-01", "2025-01-02"]
    primary = pd.DataFrame({"date": days, "link": "QNI", "method": "network",
                            "flow_mae": [3, 9], "spread_mae": [2, 5]})
    daily = pd.DataFrame([{"date": d, "link": "QNI", "benchmark": b, "flow_error": 6, "spread_error": 4}
                          for d, b in [(days[0], "previous_day"), (days[1], "previous_day"), (days[0], "aemo_predispatch")]])
    scores, _ = _matched_scores(primary, daily)
    assert scores.loc[scores["sample"].eq("all_days_with_persistence"), "days"].item() == 2
    overlap = scores.loc[scores["sample"].eq("same_days_all_three")]
    assert len(overlap) == 2 and (overlap.half_hours == 48).all()
    assert (overlap.flow_skill_pct == 50).all()
