"""Conditional West Sydney transformer study. The workbook vintage postdates delivery."""
import io
import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0,str(ROOT))
from scripts.rhs_sydney_sources import BSP, fetch


def run():
    raw, source = fetch(BSP)
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    rows = iter(book["Avg"].values)
    col = next(rows).index("TOT_TX")
    trace = pd.Series({pd.Timestamp(r[0]):float(r[col]) for r in rows
                       if str(r[0])[:7] in {"2025-11","2025-12","2026-02","2026-03"} and r[col] is not None})
    book.close()
    market = pd.read_parquet(ROOT / "data/processed/regional_30min.parquet",columns=["demand"]).demand.unstack()["NSW1"]
    feed = pd.read_csv(ROOT / "local_exports/rhs_8_56/feeds/regional_forecasts.csv",parse_dates=["end","origin"])
    feed = feed.query("region == 'NSW1' and partition == 'routine'")
    preds = []
    for lag in (0,30):
        aligned = trace.copy()
        aligned.index = aligned.index + pd.Timedelta(minutes=lag)
        table = pd.concat([aligned.rename("site"),market.rename("region")],axis=1,join="inner").dropna()
        training = table[(table.index > "2025-11-01") & (table.index <= "2025-12-01")]
        assert training.index.max() < feed.origin.min()
        for f in feed.itertuples():
            d = training[(training.index.time == f.end.time()) & ((training.index-pd.Timedelta(seconds=1)).weekday < 5)]
            assert len(d) == 20
            for name, value in (("clock median",d.site.median()),("electrical share",f.pasa_weekly*(d.site/d.region).median())):
                preds.append({"end":f.end,"lead":f.lead,"origin":f.origin,"alignment_minutes":lag,"method":name,
                              "pred":value,"site":table.loc[f.end,"site"],"run":f.run})
    p = pd.DataFrame(preds)
    p["error"] = p.pred-p.site
    scores = p.groupby(["alignment_minutes","method","lead"]).error.agg(n="size",bias="mean",mae=lambda x:x.abs().mean())
    assert scores.n.eq(192).all() and p.notna().all().all()
    scores.to_csv(OUT / "west_site_scores.csv")
    p.to_csv(OUT / "west_site_predictions.csv",index=False)
    (OUT / "west_site_source.json").write_text(json.dumps(source,indent=2))


if __name__ == "__main__":
    run()
