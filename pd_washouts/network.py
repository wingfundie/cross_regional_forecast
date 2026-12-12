"""Stream only the already selected regional solutions, links and equation rows."""
from datetime import datetime
import csv
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from . import fundamentals, stages, sources
from .native import members, CACHE, key, sha, dump, read


def projection(product, files, targets, runs):
    """Project machine-generated numeric tables only. Bid text never uses this fast path."""
    if not targets:
        return []
    stamps = {s.replace("-","/").encode() for s in targets}
    stamps |= {s.encode() for s in targets}
    pref = tuple(f"D,{report},{table},".encode() for report,table in fundamentals.TABLES[product]
                 if table not in ("UNIT_SOLUTION","UNIT_SCADA"))
    hash_key = key(product, sorted(targets), sorted(runs), [(p.name,sha(p)) for p in files],
                   sha(Path(__file__)), sha(Path(fundamentals.__file__)),sha(Path(sources.__file__)))
    name = CACHE/f"{product}-{hash_key}.zip"
    receipt = name.with_suffix(".json")
    if receipt.exists() and name.exists() and read(receipt)["sha256"]==sha(name):
        return [name]
    tmp = name.with_suffix(".part")
    counts = {}
    time_field = {"PD":b"DATETIME", "P5":b"INTERVAL_DATETIME", "DISPATCH":b"SETTLEMENTDATE"}[product]
    with ZipFile(tmp,"w",compression=ZIP_DEFLATED,compresslevel=2) as output:
        for path in files:
            with ZipFile(path) as archive:
                for member,container,info in members(archive):
                    base = member.split("!")[-1]
                    label = base.split("_")[2]
                    if product=="P5" and len(label)==12 and label not in runs:
                        continue
                    if product=="DISPATCH" and base.startswith("PUBLIC_DISPATCHIS_") and len(label)==12 and label not in runs:
                        continue
                    data = container.read(info)
                    rows = []
                    count = 0
                    time_columns = {}
                    for line in data.splitlines(keepends=True):
                        if line.startswith((b"I,",b"C,")):
                            rows.append(line)
                            if line.startswith(b"I,") and line[1:].startswith(tuple(q[1:] for q in pref)):
                                header = line.rstrip().split(b",")
                                fields = [v.strip(b'"') for v in header]
                                time_columns[tuple(header[1:4])] = fields.index(time_field)
                        elif line.startswith(pref):
                            # A match is only a pre-filter. The parser still checks exact
                            # delivery, sequence, revision, intervention and run fields.
                            index = time_columns[tuple(line.split(b",",4)[1:4])]
                            fields = line.rstrip().split(b",",index+1)
                            if any(part.count(b'"') % 2 for part in fields[4:index]):
                                stamp = next(csv.reader([line.decode("latin1")]))[index].encode("latin1")
                            else:
                                stamp = fields[index].strip(b'"')
                            if stamp in stamps:
                                rows.append(line)
                                count += 1
                    if count:
                        counts[member]=count
                        output.writestr(path.name+"/"+base, b"".join(rows))
    tmp.replace(name)
    dump(receipt,dict(sha256=sha(name),counts=counts))
    return [name]


def bridges(e,inputs):
    targets=stages.selected(e)
    pd={r["target"] for r in targets}
    actual={s for r in targets for s in r["dispatch_times"]}
    tag=lambda s: datetime.fromisoformat(s).strftime("%Y%m%d%H%M")
    f5={tag(s) for r in targets for s in r["final_p5_seqs"] if s}
    results=[]
    for product,paths,ends,runs in (
        ("PD",inputs["pd"],pd,set()),
        ("P5",inputs["p5"],actual,f5),
        ("DISPATCH",inputs["dispatch"]+inputs.get("prices",[]),actual,{tag(s) for s in actual})):
        print("Projecting",product,len(paths),flush=True)
        results.append(projection(product,paths,ends,runs))
    # The unit register is limited to dispatchable technologies. Regional VRE is
    # observed in the solution files, with no invented plant-level SCADA series.
    registry=stages.registry()
    # Only link limit setters and equations for mapped units can reach the
    # constraint bridge. Collect setters across all snapshots, including
    # neighbours where the same equation subsequently becomes non-binding.
    equations=set()
    for paths in results:
        for row in sources.rows(paths,{"INTERCONNECTOR_SOLN","INTERCONNECTORSOLN","INTERCONNECTORRES"}):
            equations.update(row[k] for k in ("EXPORTGENCONID","IMPORTGENCONID") if row.get(k))
    data=fundamentals.analyse(targets,*results,[],registry,equations=equations)
    for row in data["fundamentals"]:
        row["status"]="missing "+", ".join(row["missing"]) if row["unresolved"] else "matched"
    return data
