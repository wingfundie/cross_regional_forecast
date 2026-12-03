"""Render the offline research note and package its compact evidence."""
from pathlib import Path
import base64
import hashlib
import json
import re
from zipfile import ZipFile, ZIP_DEFLATED

import markdown
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from bs4 import BeautifulSoup

OUT = Path(__file__).resolve().parent


def chart():
    cases = pd.read_csv(OUT / "sa/transition_replays.csv", parse_dates=["end"])
    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.2), sharey=True)
    for name, title, ax in zip(["late_bypass_on","late_bypass_off"],["27 February evening","27–28 February midnight"],axes):
        part = cases[cases.window.eq(name)].sort_values("end")
        xx = list(range(len(part)))
        ax.plot(xx, part.published_rhs / 1000, color="#1b6673", lw=1.7, marker="o", ms=3.5)
        ax.set_xticks(xx[::3], part.end.dt.strftime("%H:%M").iloc[::3])
        ax.set_title(title, loc="left", fontsize=11)
        ax.spines[["top","right","left"]].set_visible(False)
        ax.tick_params(length=0, pad=6)
        ax.grid(axis="y", color="#e1e5e7")
        ax.set_ylim(0,11)
        ax.set_xlabel("Interval ending, NEM time",fontsize=9)
    axes[0].set_ylabel("Dispatch RHS (thousand MW)")
    fig.subplots_adjust(left=.1,right=.98,bottom=.21,top=.86,wspace=.12)
    fig.savefig(OUT / "switch.png", dpi=165,facecolor="white")
    plt.close(fig)
    policy = pd.read_csv(OUT / "policy_scores.csv")
    fig, ax = plt.subplots(figsize=(8.8,3.3))
    for label, title, color, shape in [("show both","Both states retained","#1b6673","o"),
            ("selective seasonal","Seasonal branch selection","#ab583c","s")]:
        frame = policy[policy.policy.eq(label)]
        ax.plot(range(len(frame)),100*frame.both_rhs_covered, color=color, lw=2, marker=shape, label=title)
    ax.set_xticks(range(5),[8,10,21,42,56])
    ax.set_xlabel("Forecast lead (days)")
    ax.set_ylim(75,100)
    ax.set_ylabel("Joint RHS coverage (%)")
    ax.spines[["top","right"]].set_visible(False)
    ax.grid(axis="y",color="#e1e5e7",linewidth=.7)
    ax.legend(frameon=False,loc="lower left",ncol=2,fontsize=9)
    fig.subplots_adjust(left=.11,right=.97,bottom=.21,top=.9)
    fig.savefig(OUT / "bands.png",dpi=165,facecolor="white")
    plt.close(fig)


def build():
    chart()
    files = [p for p in sorted(OUT.rglob("*")) if p.is_file()
             and not any(s.startswith(".") or s == "__pycache__" for s in p.relative_to(OUT).parts)
             and p.suffix in {".py",".json",".csv",".tsv",".md",".parquet",".png"}
             and p != OUT / "manifest.json" and p.name not in {"desktop.png","mobile.png"}]
    manifest = {str(p.relative_to(OUT).as_posix()):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (OUT / "manifest.json").write_text(json.dumps(manifest,indent=2))
    with ZipFile(OUT / "evidence.zip", "w", compression=ZIP_DEFLATED) as bundle:
        for p in [*files, OUT / "manifest.json"]:
            bundle.write(p,p.relative_to(OUT))
    body = markdown.markdown((OUT / "report.md").read_text(encoding="utf-8"),extensions=["tables","toc"])
    soup = BeautifulSoup(body,"html.parser")
    for img in soup.find_all("img"):
        img["src"] = "data:image/png;base64," + base64.b64encode((OUT / img["src"]).read_bytes()).decode()
    for table in soup.find_all("table"):
        table.wrap(soup.new_tag("div",attrs={"class":"table-scroll","tabindex":"0"}))
    for a in soup.find_all("a",href=True):
        path = a["href"]
        if re.match(r"^(https?:|#)",path):
            continue
        p = OUT / path
        assert p.is_file(), path
        a["download"] = p.name
        mime = "application/zip" if p.suffix == ".zip" else "application/octet-stream"
        a["href"] = "data:"+mime+";base64,"+base64.b64encode(p.read_bytes()).decode()
    css = """*{box-sizing:border-box}body{margin:0;background:white;color:#172b34;font:18px/1.6 Georgia,serif}main{max-width:910px;margin:auto;padding:50px 34px 90px}header{font:650 12px Arial,sans-serif;letter-spacing:.13em;color:#32636b;border-bottom:1px solid #a7babd;padding-bottom:13px}h1{font-weight:500;font-size:clamp(35px,6vw,57px);line-height:1.04;max-width:800px;margin:36px 0 22px}h2{font-size:29px;line-height:1.14;margin:49px 0 17px}h3{font-size:21px;margin:28px 0 8px}p{margin:12px 0}li{margin:7px 0}a{color:#135967;text-underline-offset:3px;overflow-wrap:anywhere}img{max-width:100%;display:block;margin:15px auto}.table-scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font:15px/1.45 Arial,sans-serif}td,th{padding:9px 10px;text-align:left;vertical-align:top;border-bottom:1px solid #dce1e2}th{background:#edf3f2}blockquote{border-left:3px solid #43858b;margin:20px 0;padding-left:17px}code{font-size:.84em}@media(max-width:600px){main{padding:23px 17px 60px}body{font-size:17px}td,th{padding:8px 6px;font-size:13px}ul,ol{padding-left:22px}}"""
    head = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Which dispatch limits can be forecast?</title><style>'+css+'</style><main><header>NEM CONSTRAINT RESEARCH &nbsp; / &nbsp; 8–56 DAY STUDY ADDENDUM</header>'
    (OUT / "index.html").write_text(head+str(soup)+"</main></html>",encoding="utf-8")


if __name__ == "__main__":
    build()
