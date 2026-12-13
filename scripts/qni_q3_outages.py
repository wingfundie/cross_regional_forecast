"""Keep schedule matches based on generation time separate from verified publication."""

import hashlib
import io
import json
import zipfile

import pandas as pd

from qni_q3_study import OUT, CACHE, read, save
from nemic.common import get
from nemic.experiments.nos import parse_snapshot
from nemic.experiments.nos_regime.outlook import week_dirs, snapshot, EXCLUDE_STATUS


def supplement(spells):
    folder = CACHE / "nos"
    folder.mkdir(exist_ok=True)
    for date in pd.date_range("2026-09-11", "2026-09-25", freq="7D"):
        times = spells.start[(spells.start > date) & (spells.start <= date + pd.Timedelta("7D"))]
        if times.empty:
            continue
        tag = date.strftime("PUBLIC_NETWORK_%Y%m%d")
        url = f"https://nemweb.com.au/Reports/ARCHIVE/Network/{tag}.zip"
        file = folder / (tag + ".json")
        if file.exists():
            meta = json.loads(file.read_text())
        else:
            data = get(url).content
            meta = dict(week_url=url, week_raw_sha256=hashlib.sha256(data).hexdigest(), members={})
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for at in times.unique():
                    member = max(
                        n for n in z.namelist() if n.split("_")[2] <= at.strftime("%Y%m%d%H%M%S")
                    )
                    blob = z.read(member)
                    assert len(blob) < 2_000_000
                    meta["members"][member] = hashlib.sha256(blob).hexdigest()
                    (folder / member).write_bytes(blob)
            file.write_text(json.dumps(meta))
        for member, digest in meta["members"].items():
            stamp = pd.to_datetime(member.split("_")[2], format="%Y%m%d%H%M%S")
            yield stamp, (folder / member, digest, meta)


def get_report(source, at):
    if not isinstance(source, tuple):
        return snapshot(source, at)
    path, digest, meta = source
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    generated, records = parse_snapshot(data, path.name)
    frames = [
        pd.DataFrame([r["fields"] for r in records.values() if r["table"] == t])
        for t in ["OUTAGEDETAIL", "OUTAGECONSTRAINTSET"]
    ]
    return generated, path.name, *frames, meta


def dates(s):
    return pd.to_datetime(
        s.str.replace("9999/12/31", "2200/12/31", regex=False), format="%Y/%m/%d %H:%M:%S"
    )


def run():
    spells = pd.read_csv(OUT / "contractions.csv", parse_dates=["start", "end"])
    spells = spells[spells.direction == "import_magnitude"].copy()
    catalog = {}
    for folder in week_dirs().path:
        reports = pd.read_parquet(folder / "reports.parquet")
        catalog.update(dict.fromkeys(reports.generated_nem, folder))
    catalog.update(supplement(spells))
    times = pd.DatetimeIndex(sorted(catalog))
    inv = read("GENCONSETINVOKE").drop_duplicates()
    for c in ["STARTINTERVALDATETIME", "ENDINTERVALDATETIME", "LASTCHANGED"]:
        inv[c] = dates(inv[c])
    assert inv.INVOCATION_ID.ne("").all()
    inv = inv.sort_values("LASTCHANGED")
    events, matches, audit = [], [], []
    for s in spells.itertuples():
        known = inv[inv.LASTCHANGED.le(s.start)].drop_duplicates("INVOCATION_ID", keep="last")
        active = known[
            (known.STARTINTERVALDATETIME <= s.end)
            & (known.ENDINTERVALDATETIME > s.start)
            & (known.SYSTEMNORMAL == "0")
            & (known.INTERVENTION == "N")
            & (known.ASCONSTRAINTTYPE == "NETWORK")
        ]
        events.append(
            active.assign(spell=s.spell)[
                [
                    "spell",
                    "INVOCATION_ID",
                    "GENCONSETID",
                    "LASTCHANGED",
                    "STARTINTERVALDATETIME",
                    "ENDINTERVALDATETIME",
                ]
            ]
        )
        i = times.get_indexer([s.start], method="pad", tolerance=pd.Timedelta("90min"))[0]
        record = dict(
            spell=s.spell,
            sets=active.GENCONSETID.nunique(),
            publication_verified=False,
            status="no recent report",
            outage_ids=0,
        )
        audit.append(record)
        if i < 0:
            continue
        stamp, member, d, b, meta = get_report(catalog[times[i]], s.start)
        assert stamp == times[i] and stamp <= s.start
        record.update(
            status="generation proxy",
            generated_nem=stamp,
            member=member,
            archive=meta["week_url"],
            sha256=meta["week_raw_sha256"],
        )
        d = d[
            ~d.RESUBMITOUTAGEID.isin(set(d.OUTAGEID))
            & ~d.OUTAGESTATUSCODE.str.upper().isin(EXCLUDE_STATUS)
        ]
        d = d[(dates(d.STARTTIME) < s.end) & (dates(d.ENDTIME) > s.start)]
        b = b[b.GENCONSETID.isin(active.GENCONSETID)]
        b = b[(dates(b.STARTINTERVAL) <= s.end) & (dates(b.ENDINTERVAL) > s.start)]
        z = b.merge(
            d[["OUTAGEID", "STARTTIME", "ENDTIME", "SUBSTATIONID", "EQUIPMENTID", "OUTAGESTATUSCODE"]],
            on="OUTAGEID",
        )
        z = z.merge(
            active[["GENCONSETID", "INVOCATION_ID", "STARTINTERVALDATETIME", "ENDINTERVALDATETIME"]],
            on="GENCONSETID",
        )
        if len(z):
            first = pd.concat(
                [
                    dates(z.STARTINTERVAL),
                    dates(z.STARTTIME) + pd.Timedelta("5min"),
                    z.STARTINTERVALDATETIME,
                ],
                axis=1,
            ).max(axis=1)
            last = pd.concat(
                [dates(z.ENDINTERVAL), dates(z.ENDTIME), z.ENDINTERVALDATETIME], axis=1
            ).min(axis=1)
            z = z[first <= last]
        record["outage_ids"] = z.OUTAGEID.nunique()
        matches.append(z.assign(spell=s.spell, generated_nem=stamp))
    save(pd.concat(events), "invoked_sets")
    save(pd.concat(matches).drop_duplicates(), "nos_generation_proxy")
    save(pd.DataFrame(audit), "spell_audit")
    print(pd.DataFrame(audit).groupby("status").outage_ids.agg(["count", "sum"]))


if __name__ == "__main__":
    run()
