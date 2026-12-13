"""Match observed import setters to as-of set definitions, invocations and NOS windows."""

import json

import pandas as pd

from qni_q3_study import CACHE, IC, OUT, LINKS, read, save, physical


def run():
    save(pd.DataFrame([json.loads(p.read_text()) for p in sorted(CACHE.glob("*.json"))]), "sources")
    spells = pd.read_csv(OUT / "contractions.csv", parse_dates=["start", "end"])
    spells = spells[spells.direction == "import_magnitude"]
    inv = pd.read_csv(
        OUT / "invoked_sets.csv", parse_dates=["STARTINTERVALDATETIME", "ENDINTERVALDATETIME"]
    )
    actual = physical(IC)
    defs = read("GENCONSET").drop_duplicates()
    for c in ["EFFECTIVEDATE", "LASTCHANGED"]:
        defs[c] = pd.to_datetime(defs[c], format="%Y/%m/%d %H:%M:%S")
    defs["VERSIONNO"] = pd.to_numeric(defs.VERSIONNO)
    fields = ["GENCONSETID", "EFFECTIVEDATE", "VERSIONNO"]
    versions = defs.groupby(fields).LASTCHANGED.max().reset_index()
    versions["available"] = versions[["EFFECTIVEDATE", "LASTCHANGED"]].max(axis=1)
    v = (
        inv.rename(columns={"LASTCHANGED": "invocation_changed"})
        .merge(spells[["spell", "start"]], on="spell")
        .merge(versions, on="GENCONSETID")
    )
    v = v[v.available <= v.start].sort_values(fields)
    v = v.drop_duplicates(["spell", "INVOCATION_ID"], keep="last")
    candidates = v.merge(defs[fields + ["GENCONID"]].drop_duplicates(), on=fields)
    observed = []
    for link in LINKS[:2]:
        obs = actual.loc[actual.link == link, ["time", "IMPORTGENCONID"]].rename(
            columns={"IMPORTGENCONID": "GENCONID"}
        )
        key = spells.loc[spells.link == link, ["start", "end", "spell"]].sort_values("start")
        a = pd.merge_asof(obs, key, left_on="time", right_on="start", allow_exact_matches=False)
        observed.append(a.loc[a.time <= a.end, ["spell", "time", "GENCONID"]])
    t = pd.concat(observed)
    t.spell = t.spell.astype(int)
    k = ["spell", "GENCONID"]
    summary = t.groupby(k).size().rename("intervals").reset_index()
    save(summary.sort_values(["spell", "intervals"], ascending=[True, False]), "spell_setters")
    z = t.merge(candidates, on=k)
    z = z[z.time.between(z.STARTINTERVALDATETIME, z.ENDINTERVALDATETIME)]
    keys = ["spell", "GENCONSETID", "INVOCATION_ID"]

    def counts(d, by):
        return d.groupby(by + ["GENCONID"]).time.agg(["nunique", "min", "max"]).reset_index()

    save(counts(z, keys + fields[1:] + ["LASTCHANGED", "invocation_changed"]), "setter_invocations")
    nos = pd.read_csv(OUT / "nos_generation_proxy.csv", dtype={"OUTAGEID": str})
    nos = nos[
        keys + ["OUTAGEID", "STARTINTERVAL", "ENDINTERVAL", "STARTTIME", "ENDTIME", "generated_nem"]
    ].drop_duplicates()
    matched = z.merge(nos, on=keys)
    for c in ["STARTINTERVAL", "ENDINTERVAL", "STARTTIME", "ENDTIME"]:
        matched[c] = pd.to_datetime(matched[c], format="%Y/%m/%d %H:%M:%S")
    m = matched[
        matched.time.between(matched.STARTINTERVAL, matched.ENDINTERVAL)
        & matched.time.between(matched.STARTTIME, matched.ENDTIME, inclusive="right")
    ]
    hits = counts(m, keys + ["OUTAGEID", "generated_nem"])
    save(hits, "setter_nos_proxy")
    print("Spells with setter links", z.spell.nunique(), m.spell.nunique())
    print(hits.sort_values("nunique", ascending=False).head(8).to_string(index=False))


if __name__ == "__main__":
    run()
