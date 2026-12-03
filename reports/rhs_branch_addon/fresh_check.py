"""Frozen September check on three original DispatchIS days outside the development period."""
from pathlib import Path
import hashlib
import json
import sys

import pandas as pd

from rolling_bands import OUT, LEADS, FROZEN, build_bounds, timeline, make_features
from compare_publication import DISPATCHIS, parse_original
from evaluate import native_branch, ABLE, UNABLE

ROOT = OUT.parents[1]
sys.path.insert(0,str(ROOT))
from nemic.common import session

DAYS = ("20260901","20260905","20260908")


def main():
    _,history = timeline()
    results = []
    provenance = []
    for day in DAYS:
        name = f"PUBLIC_DISPATCHIS_{day}.zip"
        url = DISPATCHIS+name
        path = ROOT / "data/raw" / name
        if not path.exists():
            path = ROOT / "data/rhs_branch_addon/fresh" / name
            if not path.exists():
                with session().get(url,stream=True,timeout=(10,50)) as r:
                    r.raise_for_status()
                    content = bytearray()
                    for chunk in r.iter_content(262144):
                        content.extend(chunk)
                        if len(content)>14_000_000:
                            raise ValueError("Unexpected daily archive size")
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(content)
        records = parse_original(path)
        assert records.original_version.eq(1).all() and pd.to_datetime(records.original_effective_date).eq("2013-08-21").all()
        assert len(records)==576
        provenance.append(dict(day=day,url=url,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),records=len(records)))
        results.append(records)
    labels = pd.concat(results)
    rhs = labels.pivot(index="time",columns="constraint",values="original_rhs")
    rhs["state"] = native_branch(rhs)
    assert rhs.state.notna().all() and len(rhs)==864 and rhs.index.min()>history.index.max()
    rhs["day"] = rhs.index.normalize()
    scores = pd.read_csv(OUT / "band_scores.csv").query("model == 'preceding 28 days' and widened and state == 'both'").set_index("lead")
    policies = pd.read_csv(OUT / "policy_scores.csv").query("policy == 'selective seasonal'").set_index("lead")
    rows=[]
    for lead in LEADS:
        y = history.branch
        fit = y[(y.index<=FROZEN) & make_features(y,lead).notna().all(axis=1)]
        seasonal = fit.groupby([fit.index.hour,fit.index.weekday>=5]).mean()
        forecasts = build_bounds(history,sorted(rhs.day.unique()),lead)
        forecasts = forecasts[forecasts.model.eq("preceding 28 days")]
        joined = rhs.reset_index().merge(forecasts,on=["day","state"],validate="many_to_one").set_index("time")
        extra = scores.loc[lead,"padding_mw"]
        within = joined[ABLE].between(joined.lo_a-extra,joined.hi_a+extra) & joined[UNABLE].between(joined.lo_u-extra,joined.hi_u+extra)
        p = seasonal.reindex(pd.MultiIndex.from_arrays([joined.index.hour,joined.index.weekday>=5])).to_numpy()
        for label,cutoff in (("show both",0.),("selective seasonal",policies.loc[lead,"threshold"])):
            keep = ((p>=cutoff)&joined.state.eq(1))|((p<=1-cutoff)&joined.state.eq(0))
            for day, group in joined.groupby((joined.index-pd.Timedelta(minutes=1)).date):
                ix = group.index
                rows.append(dict(day=day,lead=lead,policy=label,n=len(ix),ordinary_able=int(group.state.sum()),
                                 branch_hits=int(keep.loc[ix].sum()),both_rhs_covered=int((within&keep).loc[ix].sum()),
                                 eligible_latest=group.last_input.max(),padding_mw=extra))
    pd.DataFrame(rows).to_csv(OUT / "september_check.csv",index=False)
    (OUT / "september_sources.json").write_text(json.dumps(provenance,indent=2))


if __name__ == "__main__":
    main()
