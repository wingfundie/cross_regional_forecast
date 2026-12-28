"""A shared vintage selection must remain specific to the request and origin."""

import pandas as pd
import pytest

from nemic.production import features


def test_selection_reuses_only_identical_origin_age_and_snapshot(monkeypatch):
    t = pd.Timestamp("2026-01-01", tz="Australia/Brisbane")
    delivery = t + pd.Timedelta(hours=2)
    frame = pd.DataFrame([
        dict(source="test", region="VIC1", variable="demand", member="central",
             delivery=delivery, interval_minutes=60, issue=t + pd.Timedelta(minutes=issue),
             received=t + pd.Timedelta(minutes=issue + 1),
             receipt_completed=t + pd.Timedelta(minutes=complete), run_id=run, value=value)
        for issue, complete, run, value in [(0, 5, "old", 5.), (10, 60, "new", 9.)]
    ])
    manifest = dict(recipe="regional-v1", features=["source_demand"], target="export")
    original = features.asof
    calls = []

    def count(*args):
        calls.append(args[1:])
        return original(*args)

    monkeypatch.setattr(features, "asof", count)
    requests = pd.DataFrame([
        dict(origin=t + pd.Timedelta(minutes=minute), delivery=delivery - pd.Timedelta(minutes=offset),
             connector="VNI", actual=1.)
        for minute in (30, 60) for offset in (30, 0)
    ])
    table = features.training_table(manifest, requests, frame)
    assert table.source_demand.tolist() == [5, 5, 9, 9]
    assert len(calls) == 2
    select = features.regional_selector(frame)
    args = t + pd.Timedelta(minutes=30), delivery, "VNI", frame
    direct = features.build(manifest, *args)
    cached = features.build(manifest, *args, _select=select)
    assert direct.attrs == cached.attrs
    assert cached.attrs["input_lineage"][0]["run_id"] == "old"
    with pytest.raises(ValueError, match="Missing features"):
        features.build(dict(manifest, max_age_hours=0.1), *args, _select=select)
    revised = features.training_table(manifest, requests, frame.assign(value=11.))
    assert revised.source_demand.eq(11).all()
