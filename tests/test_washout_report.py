import json
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from pd_washouts.report import render


class Page(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.ids = set()
        self.links = []
        self.embedded_evidence = None
        self.reading_evidence = False
        self.feed(content)

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if "id" in fields:
            self.ids.add(fields["id"])
        if "href" in fields:
            self.links.append(fields["href"])
        if "src" in fields:
            self.links.append(fields["src"])
        self.reading_evidence = tag == "script" and fields.get("id") == "evidence"

    def handle_data(self, data):
        if self.reading_evidence:
            self.embedded_evidence = json.loads(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.reading_evidence = False


def fixture():
    day, region, target = "2025-06-12", "QLD1", "2025-06-12 08:30:00"
    identity = {"day": day, "region": region, "target": target}
    unit = {**identity, "duid": "BAT_TEST", "portfolio": "Example controller", "technology": "BESS", "direction": "GEN"}
    dispatch_times = [f"2025-06-12 08:{minute:02d}:00" for minute in range(5, 31, 5)]
    prices = [100, 93, 75, 55, 40, 20]
    return {
        "meta": {"start": day, "end": day, "status": "complete", "mpc": 10000, "floor": -1000},
        "daily": [{"day": day, "region": region, "pd_avg": 100, "actual_avg": 60, "pd_cap": 300, "actual_cap": 0}],
        "blocks": [{**identity, "first_pd": 520, "peak_pd": 710, "dispatch_mean": 64, "endpoint": 20,
                    "event_id": "synthetic-event", "n_dispatch": 6, "outcome": "early",
                    "dispatch_times": dispatch_times, "dispatch_prices": prices,
                    "durable_washout_issue": "2025-06-12 05:00:00"}],
        "trajectory": [{**identity, "product": "DISPATCH", "price": price, "delivery": delivery}
                       for price, delivery in zip(prices, dispatch_times)],
        "vintages": [{"day": day, "region": region, "label": "D-1 16:00", "targets": [target], "prices": [520]}],
        "stacks": [{**unit, "anchor": anchor, "prices": [-1000, 300, 550], "volumes": volumes}
                   for anchor, volumes in (("first", [10, 5, 15]), ("dispatch", [15, 5, 10]))],
        "movements": [{**unit, "anchor": "first", "released": 5}],
        "cases": [{**identity, "title": "Synthetic battery case", "summary": "Test fixture only."}],
        "revisions": [{**unit, "reason": "</script><script>alert(1)</script>", "offer_time": "2025-06-12 07:59:00"}],
        "portfolios": [{**unit, "anchor": "first", "observations": 1, "duids": 1, "released": 5}],
        "sources": [{"kind": "dispatch", "status": "cache", "coverage_count": 1}],
    }


class WashoutReportTest(unittest.TestCase):
    def test_blocked_run_shows_source_gaps_and_hides_results(self):
        data = fixture()
        data["meta"].update(status="blocked", notes=["Source acquisition failed DNS resolution."])
        data["issues"] = [{"kind": "dispatch", "code": "download_error", "detail": "DNS resolution failed"}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            render(data, root)
            report = (root / "index.html").read_text(encoding="utf-8")
            markdown = (root / "REPORT.md").read_text(encoding="utf-8")
            explorer = (root / "explorer.html").read_text(encoding="utf-8")
            for text in (report, markdown):
                self.assertIn("Run results unavailable", text)
                self.assertIn("DNS resolution failed", text)
                self.assertNotIn("Synthetic battery case", text)
            self.assertNotIn("<svg", report)
            self.assertEqual(set(Page(explorer).embedded_evidence["rows"]), {"sources", "issues"})

    def test_complete_run_renders_case_prices_and_offline_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = fixture()
            render(data, root)
            html = (root / "index.html").read_text(encoding="utf-8")
            explorer = (root / "explorer.html").read_text(encoding="utf-8")
            page = Page(html)
            for text in ("Synthetic battery case", "Native five-minute prices", "Offer bands for selected units",
                         "Durable washout issue", "BESS", "08:30:00", "At $300 5 MW"):
                self.assertIn(text, html)
            self.assertIn("<svg", html)
            self.assertNotIn(data["revisions"][0]["reason"], explorer)
            explorer_page = Page(explorer)
            self.assertEqual(explorer_page.embedded_evidence["rows"]["revisions"], data["revisions"])
            for parsed in (page, explorer_page):
                for link in parsed.links:
                    target = urlsplit(link)
                    self.assertFalse(target.scheme)
                    self.assertFalse(target.netloc)
                    if target.path:
                        self.assertTrue((root / target.path).is_file())
                    if target.fragment:
                        self.assertIn(target.fragment, parsed.ids)
            case_links = [parse_qs(urlsplit(link).query) for link in page.links]
            self.assertTrue(any(query.get("target") == [data["blocks"][0]["target"]] for query in case_links))

    def test_no_valid_prices_omits_market_sections(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            render({"meta": {"status": "complete"}, "blocks": [{"first_pd": None}]}, root)
            html = (root / "index.html").read_text(encoding="utf-8")
            self.assertIn("Price coverage unavailable", html)
            self.assertNotIn("<svg", html)
            self.assertNotIn("Daily price and cap payout", html)


if __name__ == "__main__":
    unittest.main()
