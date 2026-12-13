"""Independently replay each score from the published profile and the five-minute extracts."""

import hashlib
import json

import numpy as np
import pandas as pd

from qni_q3_study import OUT, CACHE, IC, LINKS, save

files = pd.read_csv(OUT / "sources.csv")
assert len(files) == 266
for r in files.itertuples():
    assert hashlib.sha256((CACHE / r.file).read_bytes()).hexdigest() == r.extract_sha256
rank = pd.read_csv(OUT / "rankings.csv")
p = pd.read_csv(OUT / "forecast_profiles.csv")
scores = pd.read_csv(OUT / "scores.csv", dtype={"period": str})
assert len(scores) == 828 and scores.excluded.eq(0).all()
keys = ["link", "target", "sample", "method"]
quarters = scores[(scores.period == "Q3") & (scores.method != "persistence")].copy()
quarters["sample"] = quarters.year.map({2024: "2024+2025", 2025: "2024+2025", 2026: "2026"})
metrics = ["mae", "bias", "evening_mae", "within_50", "near_mae", "skill_vs_persistence"]
expected = quarters.groupby(keys)[metrics].mean()
expected["rank"] = expected.groupby(level=keys[:-1]).mae.rank(method="min")
pd.testing.assert_frame_equal(rank.set_index(keys).sort_index(), expected, check_dtype=False)
spells = pd.read_csv(OUT / "contractions.csv", parse_dates=["start", "end"]).set_index("spell")
for name in ["invoked_sets", "setter_invocations", "setter_nos_proxy", "spell_audit"]:
    data = pd.read_csv(OUT / (name + ".csv")).join(spells.start, on="spell")
    for c in ["LASTCHANGED", "generated_nem", "invocation_changed", "EFFECTIVEDATE"]:
        if c in data:
            t = pd.to_datetime(data[c])
            assert (t.isna() | (t <= data.start)).all()
    if "publication_verified" in data:
        assert not data.publication_verified.any() and len(data) == 558
summary = []
verified = 0
for year in range(2024, 2027):
    a = pd.concat(pd.read_parquet(CACHE / f"{IC}_{year}{m:02d}.parquet") for m in [7, 8, 9, 10])
    a = a.astype(
        {"INTERVENTION": int, "RUNNO": int, "MWFLOW": float, "IMPORTLIMIT": float, "EXPORTLIMIT": float}
    )
    a = a.sort_values(["INTERVENTION", "RUNNO", "LASTCHANGED"], ascending=False).drop_duplicates(
        ["INTERCONNECTORID", "SETTLEMENTDATE"]
    )
    a["time"] = pd.to_datetime(a.SETTLEMENTDATE, format="%Y/%m/%d %H:%M:%S")
    a = a[(a.time > pd.Timestamp(year, 7, 1, 4)) & (a.time <= pd.Timestamp(year, 10, 1, 4))]
    for link, g in a.groupby("INTERCONNECTORID"):
        grid = pd.date_range(pd.Timestamp(year, 7, 1, 4, 5), periods=4416 * 6, freq="5min")
        g = g.sort_values("time")
        assert np.array_equal(grid.values, g.time.values)
        ends = grid[5::6]
        days = (ends - pd.Timedelta("4h5min")).normalize()
        hh = pd.DataFrame(
            {
                "time": ends,
                "day_type": np.where(days.weekday < 5, "weekday", "weekend"),
                "slot": ends.strftime("%H:%M"),
                "month": days.strftime("%Y-%m"),
            }
        )
        for target, values in dict(
            flow=g.MWFLOW,
            export=g.EXPORTLIMIT,
            export_magnitude=g.EXPORTLIMIT.abs(),
            import_signed=-g.IMPORTLIMIT,
            import_magnitude=g.IMPORTLIMIT.abs(),
        ).items():
            hh[target] = values.to_numpy().reshape(-1, 6).mean(axis=1)
        for target, profiles in p[p.link == link].groupby("target"):
            z = hh.merge(profiles, on=["month", "day_type", "slot"], validate="many_to_one")
            assert len(z) == 4416
            subset = scores[(scores.link == link) & (scores.year == year) & (scores.target == target)]
            tight = (
                z.flow - z.export
                if target in ("export", "export_magnitude")
                else z.flow + z.import_signed
            ).abs() <= 5 + 1e-9
            for r in subset.itertuples():
                mask = z.month.str.endswith(r.period) if r.period != "Q3" else z.time.notna()
                err = z[r.method] - z[target]
                ae = err.abs()
                peak = mask & z.time.dt.hour.mul(60).add(z.time.dt.minute).between(961, 1260)
                assert r.n == mask.sum() and r.evening_n == peak.sum()
                assert np.allclose(
                    [ae[mask].mean(), err[mask].mean(), ae[peak].mean(), (ae[mask] <= 50 + 1e-9).mean()],
                    [r.mae, r.bias, r.evening_mae, r.within_50],
                    atol=0.00001,
                    rtol=0,
                ), (
                    r,
                    ae[mask].mean(),
                    err[mask].mean(),
                    ae[peak].mean(),
                    (ae[mask] <= 50 + 1e-9).mean(),
                )
                if target != "flow":
                    assert r.near_n == (mask & tight).sum()
                    assert np.isclose(ae[mask & tight].mean(), r.near_mae, atol=0.00001, equal_nan=True)
                verified += 1
                if (
                    r.period == "Q3"
                    and year <= 2025
                    and link == LINKS[0]
                    and target == "import_magnitude"
                ):
                    for name, omit in [
                        ("all", []),
                        ("without_1038", [1038]),
                        ("without_long_sep25", [1038, 1039, 1042]),
                    ]:
                        use = mask.copy()
                        for n in omit:
                            use &= ~z.time.between(
                                spells.at[n, "start"], spells.at[n, "end"], inclusive="right"
                            )
                        summary.append(
                            dict(year=year, case=name, method=r.method, n=use.sum(), mae=ae[use].mean())
                        )
assert verified == len(scores)
save(pd.DataFrame(summary), "sensitivity")
(OUT / "replay_summary.json").write_text(
    json.dumps(
        dict(
            extract_hashes_checked=len(files),
            score_rows_replayed=verified,
            excluded_observations=int(scores.excluded.sum()),
            ranking_rows_checked=len(rank),
            primary_spells=int((spells.direction == "import_magnitude").sum()),
            publication_verified=False,
            IFC="UNTESTED",
        ),
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(verified, "score rows verified against reshaped five-minute data")
print(pd.DataFrame(summary).groupby(["method", "case"]).mae.mean().unstack().round(2))
