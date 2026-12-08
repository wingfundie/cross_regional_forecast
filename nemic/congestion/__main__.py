"""Build, serve and verify the congestion-driver study from the repository root."""
from __future__ import annotations

import argparse
import gzip
import json
import os
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib import import_module
from urllib.request import urlopen
import webbrowser
from threading import Timer

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import BadRequest

from .common import DATA, EVIDENCE, REPORT, ROOT, sha, write_json


def create_app():
    from .day import library, native_rows
    from .quarter import quarter_catalog, quarter_scenario
    from . import replay
    from .presentation import render_explorer
    app=Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"]=2_000_000
    app.json.sort_keys=False

    @app.after_request
    def compress(response):
        if (response.status_code==200 and not response.direct_passthrough and
                request.accept_encodings["gzip"]>0 and response.mimetype in {"application/json","text/html"}):
            blob=response.get_data()
            if len(blob)>4096:
                response.set_data(gzip.compress(blob,compresslevel=4))
                response.headers["Content-Encoding"]="gzip"
                response.vary.add("Accept-Encoding")
        return response

    @app.errorhandler(ValueError)
    @app.errorhandler(KeyError)
    @app.errorhandler(TypeError)
    @app.errorhandler(BadRequest)
    def invalid(exc):
        return jsonify(error=str(exc)),400

    @app.errorhandler(FileNotFoundError)
    def missing(exc):
        return jsonify(error=f"Missing research evidence: {exc.filename or exc}. Run python -m nemic.congestion build."),503

    @app.get("/")
    @app.get("/index.html")
    def home():
        return render_explorer()

    @app.get("/report.html")
    @app.get("/report.md")
    def report():
        return send_from_directory(REPORT,request.path[1:])

    @app.get("/evidence/<path:filename>")
    def evidence(filename):
        return send_from_directory(EVIDENCE,filename)

    @app.get("/api/catalog")
    def catalog():
        from .northern import catalog as northern_catalog
        result=library().catalogue()
        result["qni_states"]=[state for state in northern_catalog()["states"] if state["id"] in result["qni_states"]]
        result["default_date"]=json.loads((EVIDENCE/"day_example.json").read_text("utf-8"))["date"]
        result["quarter"]=quarter_catalog()
        result["replay"]=json.loads((EVIDENCE/"replay_catalog.json").read_text("utf-8"))
        return jsonify(result)

    @app.get("/api/day/<date>/inputs")
    def inputs(date):
        return jsonify(library().inputs(date))

    @app.get("/api/day/<date>/intervals")
    def intervals(date):
        return jsonify(native_rows(date,request.args.get("link")))

    def payload():
        value=request.get_json(silent=True)
        if not isinstance(value,dict):
            raise ValueError("Supply a JSON object.")
        return value

    @app.post("/api/day")
    def scenario():
        return jsonify(library().scenario(payload()))

    @app.post("/api/replay")
    def replay_scenario():
        data=payload()
        if data.get("scenario_id")=="custom" or "controls" in data:
            value=replay.custom(data["case_id"],data.get("controls",[]),data.get("pec_capacity_mw",0))
        else:
            value=replay.query(data["case_id"],data["scenario_id"])
        return jsonify(value)

    @app.post("/api/quarter")
    def quarter():
        data=payload()
        return jsonify(quarter_scenario(data["quarter"],data["as_of"],data.get("view"),data.get("paths",500),data.get("seed",941)))

    return app


def render():
    from .presentation import render_reports
    evidence={key:json.loads((EVIDENCE/name).read_text("utf-8")) for key,name in
              {"day":"day_summary.json","quarter":"quarter_summary.json","replay":"replay_catalog.json"}.items()}
    render_reports(REPORT,evidence)
    manifest={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(REPORT.rglob("*"))
              if p.is_file() and p.name!="manifest.json" and "qa" not in p.parts}
    for p in sorted(Path(__file__).parent.iterdir()):
        if p.suffix in {".py",".html",".css",".js"}:
            manifest[p.relative_to(ROOT).as_posix()]=sha(p)
    macro = ROOT / "execution/congestion_drivers"
    for name in ("build_quarter_ahead_evidence.py", "HANDOFF.md", "QUARTER_AHEAD_VALUATION.md",
                 "quarter_ahead_cap_attribution.png"):
        p = macro / name
        manifest[p.relative_to(ROOT).as_posix()] = sha(p)
    for rel, expected in json.loads((EVIDENCE / "quarter_ahead_inputs.json").read_text("utf-8")).items():
        manifest[rel] = expected
    inputs=json.loads((DATA/"day_inputs.json").read_text("utf-8"))
    native=[DATA/"native"/name for name in inputs["native_partitions"]]
    compiled=[DATA/f"replay_{case['case_id']}_{case['model_sha256']}.json" for case in evidence["replay"]["cases"]]
    for p in (DATA/"day_inputs.json",DATA/"half_hour.parquet",DATA/"unit_inputs.json",DATA/"unit_paths.parquet",
              DATA/"quarter_commissioning_5min.parquet",DATA/"quarter_days.parquet",DATA/"daily_errors.parquet",
              DATA/"day_benchmarks_paired.parquet",*native,*compiled,
              ROOT/"data/forecast_experiments/conditional_regimes_v1/bundle/manifest.json"):
        manifest[p.relative_to(ROOT).as_posix()]=sha(p)
    write_json(REPORT/"manifest.json",{"sha256":manifest,"rebuild":"python -m nemic.congestion build","render":"python -m nemic.congestion report"})


def verify():
    from bs4 import BeautifulSoup
    manifest=json.loads((REPORT/"manifest.json").read_text("utf-8"))["sha256"]
    for rel,expected in manifest.items():
        if sha(ROOT/rel)!=expected:
            raise ValueError(f"Hash mismatch: {rel}")
    for name in ["index.html","report.html"]:
        doc=BeautifulSoup((REPORT/name).read_text("utf-8"),"html.parser")
        if any(tag.get("src","").startswith(("https:","http:","//")) for tag in doc.select("[src]")):
            raise ValueError(f"External render dependency: {name}")
        for tag in doc.select("a[href]"):
            href=tag["href"]
            if href.startswith("#") and len(href)>1 and not doc.find(id=href[1:]):
                raise ValueError(f"Unresolved anchor: {name} {href}")
            if not href.startswith(("#","/","http:","https:","data:","mailto:","javascript:")) and not (REPORT/href.split("#")[0]).exists():
                raise ValueError(f"Broken local link: {name} {href}")
    print(f"Verified {len(manifest)} file hashes and both offline pages.")


@contextmanager
def build_owner():
    """The operating system releases the research-build lock on process exit."""
    DATA.mkdir(parents=True,exist_ok=True)
    with (DATA/"build.lock").open("a+b") as stream:
        if stream.tell()==0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(f"A build owns {DATA/'build.lock'}. Inspect build_status.json for its stage.") from exc
        yield


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["prepare","units","northern","evaluate","benchmarks","quarter","replay","report","build","serve","verify","status"])
    parser.add_argument("--port",type=int,default=8064)
    parser.add_argument("--open",action="store_true",help="Open the local explorer in the default browser.")
    args=parser.parse_args(argv)
    if args.stage=="status":
        state=DATA/"build_status.json"
        print(state.read_text("utf-8") if state.exists() else "No CLI stage has been recorded.")
        return
    if args.stage=="serve":
        address=f"http://127.0.0.1:{args.port}/"
        if args.open:
            try:
                with urlopen(address,timeout=2) as existing:
                    if b"<title>Congestion explorer" in existing.read(1024):
                        webbrowser.open(address)
                        return
            except OSError:
                pass
        from .day import library
        library()
        if args.open:
            Timer(1.0,lambda:webbrowser.open(address)).start()
        create_app().run(host="127.0.0.1",port=args.port,debug=False,threaded=True)
        return
    stages={"prepare":("data","prepare"),"units":("units","build"),"northern":("northern","build"),
            "quarter":("quarter","build"),"evaluate":("assessment","build"),"benchmarks":("benchmarks","build"),
            "replay":("replay","build"),"report":(None,render),"verify":(None,verify)}
    with build_owner():
        path=DATA/"build_status.json"
        ledger=json.loads(path.read_text("utf-8")) if path.exists() else {}
        for name in list(stages) if args.stage=="build" else [args.stage]:
            entry={"pid":os.getpid(),"started":datetime.now(timezone.utc).isoformat(),"status":"running"}
            ledger[name]=entry
            write_json(path,ledger)
            print(f"Running {name}",flush=True)
            try:
                module,action=stages[name]
                if module is not None:
                    action=getattr(import_module("."+module,__package__),action)
                action()
                entry["status"]="completed"
            except Exception as exc:
                entry.update(status="failed",reason=str(exc))
                raise
            finally:
                entry["finished"]=datetime.now(timezone.utc).isoformat()
                write_json(path,ledger)


if __name__=="__main__":
    main()
