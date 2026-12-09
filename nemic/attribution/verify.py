"""Stage verify: manifest hashes, an offline report page, resolvable anchors and links, and cited evidence on disk."""
import argparse
import json
import re

from bs4 import BeautifulSoup

from nemic.attribution.common import REPORT, ROOT, manifest_sha

REMOTE = re.compile(r"^(https?:)?//", re.I)
LOADS = {"script": "src", "link": "href", "img": "src", "source": "srcset", "iframe": "src", "audio": "src", "video": "src"}
LOCAL_SCHEMES = ("#", "http:", "https:", "data:", "mailto:", "javascript:")


def check_hashes():
    manifest = json.loads((REPORT / "manifest.json").read_text("utf-8"))["sha256"]
    bad = [rel for rel, expected in manifest.items() if not (ROOT / rel).is_file() or manifest_sha(ROOT / rel) != expected]
    if bad:
        raise ValueError(f"{len(bad)} manifest hashes do not match, first: {bad[:5]}")
    return len(manifest)


def check_page(name):
    page = BeautifulSoup((REPORT / name).read_text("utf-8"), "html.parser")
    remote = [f"{tag.name} {tag[attr]}" for tag, attr in ((t, LOADS[t.name]) for t in page.find_all(list(LOADS)))
              if tag.has_attr(attr) and REMOTE.match(tag[attr].strip())]
    remote += [f"style {m}" for style in page.find_all("style") for m in re.findall(r"(@import[^;]+|url\(\s*['\"]?(?:https?:)?//[^)]+\))", style.text)]
    if remote:
        raise ValueError(f"{name} loads network resources: {remote[:5]}")
    ids = {tag["id"] for tag in page.find_all(id=True)}
    anchors = links = 0
    for tag in page.find_all("a", href=True):
        href = tag["href"]
        if href.startswith("#") and len(href) > 1:
            anchors += 1
            if href[1:] not in ids:
                raise ValueError(f"{name}: unresolved anchor {href}")
        elif not href.startswith(LOCAL_SCHEMES):
            links += 1
            if not (REPORT / href.split("#")[0]).exists():
                raise ValueError(f"{name}: broken local link {href}")
    charts = len(page.select(".interactive-exhibit script[type='application/json']"))
    return anchors, links, charts


def check_markdown():
    text = (REPORT / "report.md").read_text("utf-8")
    targets = {t for t in re.findall(r"\]\(([^)\s]+)\)", text) if not t.startswith(LOCAL_SCHEMES)}
    targets |= set(re.findall(r"(?<![\w/.])((?:\.\./)*[\w./-]*evidence/[\w./-]+\.(?:csv|json))", text))
    missing = sorted(t for t in targets if not (REPORT / t).exists())
    if missing:
        raise ValueError(f"report.md cites missing files: {missing[:5]}")
    return len(targets)


def main(argv=None):
    argparse.ArgumentParser(prog="python -m nemic.attribution verify", description=__doc__).parse_args(argv)
    hashes = check_hashes()
    anchors, links, charts = check_page("report.html")
    cited = check_markdown()
    print(f"verify: {hashes} manifest hashes match; report.html loads nothing remote, {charts} interactive charts, "
          f"{anchors} anchors and {links} local links resolve; report.md cites {cited} files, all present")
