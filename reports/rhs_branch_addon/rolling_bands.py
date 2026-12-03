"""Calibrate simultaneous two-equation RHS ranges conditional on the selected Basslink state."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0,str(OUT / "pair"))
from evaluate import ABLE, UNABLE, timeline, make_features, threshold_for_coverage

FROZEN = pd.Timestamp("2025-09-30 23:55")
MODELS = ("September cutoff", "preceding 28 days")
LEADS = (8,10,21,42,56)


def build_bounds(rhs, days, lead):
    rows = []
    base = rhs.loc[:FROZEN].dropna(subset=["branch",ABLE,UNABLE])
    for day in days:
        latest = day - pd.Timedelta(days=lead+1)
        assert FROZEN < latest
        moving = rhs.loc[(rhs.index > latest-pd.Timedelta(days=28)) & (rhs.index <= latest)]
        for state in (0,1):
            frozen = base.loc[base.branch.eq(state),[ABLE,UNABLE]]
            recent = moving.loc[moving.branch.eq(state),[ABLE,UNABLE]].dropna()
            for name in MODELS:
                fallback = name == MODELS[1] and len(recent)<24
                hist = frozen if name == MODELS[0] or fallback else recent
                assert len(hist)>=24 and hist.index.max()<=latest
                q = hist.quantile([.025,.975])
                rows.append(dict(day=day, lead=lead, state=state, model=name, fallback=fallback, history_n=len(hist),
                                 last_input=hist.index.max(), lo_a=q.at[.025,ABLE],hi_a=q.at[.975,ABLE],
                                 lo_u=q.at[.025,UNABLE],hi_u=q.at[.975,UNABLE]))
    return pd.DataFrame(rows)


def main():
    _,rhs=timeline()
    cal = pd.date_range("2025-12-01","2025-12-31")
    evaluation = pd.date_range("2026-03-01","2026-08-31")
    eligible = rhs.index.normalize().isin(cal.union(evaluation))
    truth = rhs.loc[eligible,["branch",ABLE,UNABLE]].dropna().rename(columns={"branch":"state"})
    truth["day"] = truth.index.normalize()
    summaries, bands, policies, monthly = [], [], [], []
    for lead in LEADS:
        bounds = build_bounds(rhs,cal.union(evaluation),lead)
        y = rhs.branch
        fit = y[(y.index<=FROZEN) & make_features(y,lead).notna().all(axis=1)]
        seasonal = fit.groupby([fit.index.hour,fit.index.weekday>=5]).mean()
        p = pd.Series(seasonal.reindex(pd.MultiIndex.from_arrays([y.index.hour,y.index.weekday>=5])).to_numpy(),index=y.index)
        in_cal = y.index.normalize().isin(cal)
        gate = threshold_for_coverage(y[in_cal],p[in_cal],.9)
        for method, table in bounds.groupby("model"):
            observed = truth.join(p.rename("probability")).merge(table,on=["day","state"],validate="many_to_one")
            misses = np.maximum.reduce([np.zeros(len(observed)), observed.lo_a-observed[ABLE],
                        observed[ABLE]-observed.hi_a,observed.lo_u-observed[UNABLE],observed[UNABLE]-observed.hi_u])
            training = observed.day.isin(cal)
            assert training.sum() == len(cal)*288 and (~training).sum() == len(evaluation)*288
            padding = np.quantile(misses[training],.9,method="higher")
            table = table.copy()
            table["december_padding_mw"] = padding
            bands.append(table)
            if method == MODELS[1]:
                for label, cutoff in (("show both",0.),("selective seasonal",gate)):
                    a, u = observed.probability.ge(cutoff), observed.probability.le(1-cutoff)
                    state_kept = (a & observed.state.eq(1)) | (u & observed.state.eq(0))
                    complete = state_kept & (misses<=padding)
                    s = pd.DataFrame({"month":observed.day.dt.strftime("%Y-%m"),"branch_present":state_kept,
                                      "two_paths":a & u,"both_rhs_covered":complete}).loc[~training]
                    policies.append(dict(lead=lead,policy=label,n=len(s),threshold=cutoff,
                                         **s.drop(columns="month").mean().to_dict()))
                    for month, seg in s.groupby("month"):
                        monthly.append(dict(lead=lead,policy=label,month=month,n=len(seg),
                                            **seg.drop(columns="month").mean().to_dict()))
            for adjustment in (False,True):
                extra = padding if adjustment else 0.
                for state in ("both",0,1):
                    keep = ~training if state == "both" else (~training & observed.state.eq(state))
                    kept = observed[keep]
                    summaries.append(dict(lead=lead, model=method, widened=adjustment, state=state,
                        padding_mw=extra,n=int(keep.sum()), covered=int((misses[keep]<=extra).sum()),
                        coverage=np.mean(misses[keep]<=extra),
                        conditional_mean_width_mw=.5*((kept.hi_a-kept.lo_a)+(kept.hi_u-kept.lo_u)).mean()+2*extra,
                        fallback_rows=int(kept.fallback.sum())))
    pd.concat(bands).to_csv(OUT / "daily_branch_bands.csv",index=False)
    pd.DataFrame(summaries).to_csv(OUT / "band_scores.csv",index=False)
    pd.DataFrame(policies).to_csv(OUT / "policy_scores.csv",index=False)
    pd.DataFrame(monthly).to_csv(OUT / "policy_by_month.csv",index=False)


if __name__ == "__main__":
    main()
