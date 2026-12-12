import hashlib
import io
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

from pd_washouts.sources import acquire, rows


DAY = date(2026, 12, 5)
CSV = (
    'C,NEMP.WORLD,PRICES,AEMO,PUBLIC,2026/12/06,04:05:03,100,,99\r\n'
    'I,DREGION,,2,SETTLEMENTDATE,REGIONID,RRP\r\n'
    'D,DREGION,,2,"2026/12/05 04:05:00",QLD1,123.50\r\n'
    'I,DISPATCH,PRICE,7,SETTLEMENTDATE,RRP\r\n'
    'D,DISPATCH,PRICE,7,"2026/12/05 04:05:00",124.50\r\n'
    'C,END OF REPORT,6\r\n'
)


def zip_bytes(member, payload=CSV):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr(member, payload)
    return buffer.getvalue()


class _Reply(io.BytesIO):
    def __init__(self, url, data):
        super().__init__(data)
        self.url = url
        self.headers = {
            "Content-Length": str(len(data)),
            "Last-Modified": "Sat, 05 Dec 2026 18:06:00 GMT",
        }

    def geturl(self):
        return self.url


class SourcesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def save(self, directory, filename, data):
        path = self.root / directory / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_rows_preserve_native_empty_table_and_nested_provenance(self):
        path = self.save(
            "prices", "archive.zip",
            zip_bytes("original.zip", zip_bytes("prices.CSV", CSV)),
        )
        result = list(rows([path], {""}))
        self.assertEqual(result, [{
            "SETTLEMENTDATE": "2026/12/05 04:05:00",
            "REGIONID": "QLD1",
            "RRP": "123.50",
            "_report": "DREGION",
            "_table": "",
            "_version": "2",
            "_issued": "2026-12-06 04:05:03",
            "_member": "original.zip!prices.CSV",
            "_source": str(path),
        }])
        self.assertEqual([row["_version"] for row in rows([path])], ["2", "7"])
        self.assertEqual(list(rows([path], set())), [])

    def test_offline_prefers_scoped_original_cache_and_keeps_missing_days(self):
        name = "PUBLIC_PRICES_202612050000_20261206040503"
        data = zip_bytes(name + ".CSV")
        first = self.save("prices", name + ".zip", data)
        self.save("prices", "prices_2026-12-04.zip", b"out of scope")
        with patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("offline network")):
            paths, manifest, issues = acquire("prices", DAY, date(2026, 12, 6), self.root, offline=True)
        self.assertEqual(paths, [first])
        self.assertEqual(manifest[0]["source"], first.as_uri())
        self.assertEqual(manifest[0]["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(manifest[0]["bytes"], len(data))
        self.assertIsNone(manifest[0]["historical_receipt_time"])
        self.assertEqual([(row["code"], row["day"]) for row in issues], [
            ("source_coverage_missing", "2026-12-06"),
        ])

    def test_unsafe_archive_member_never_yields_data(self):
        path = self.save("prices", "prices_20261205.zip", zip_bytes("../prices.csv"))
        with self.assertRaisesRegex(ValueError, "Unsafe ZIP member"):
            list(rows([path]))
        paths, _, issues = acquire("prices", DAY, DAY, self.root, offline=True)
        self.assertEqual(paths, [])
        self.assertEqual([row["code"] for row in issues], ["invalid_cache", "source_coverage_missing"])

    def test_archives_and_current_reports_fill_exact_dispatch_slots(self):
        parent = "https://nemweb.com.au/Reports/"
        archive = parent + "ARCHIVE/DispatchIS_Reports/"
        current = parent + "CURRENT/DispatchIS_Reports/"
        first = "PUBLIC_DISPATCHIS_202612050405_1"
        last = "PUBLIC_DISPATCHIS_202612060400_2"
        daily = "PUBLIC_DISPATCHIS_20261205.zip"
        responses = {
            archive: f'<a href="{daily}">archive</a>'.encode(),
            archive + daily: zip_bytes(first + ".zip", zip_bytes(first + ".CSV")),
            current: (
                f'<a href="{last}.zip">last</a>'
                '<a href="PUBLIC_DISPATCHIS_202612050400_3.zip">too early</a>'
                '<a href="PUBLIC_DISPATCHIS_202612060405_4.zip">too late</a>'
                '<a href="http://nemweb.com.au/Reports/CURRENT/DispatchIS_Reports/'
                'PUBLIC_DISPATCHIS_202612060355_5.zip">insecure</a>'
            ).encode(),
            current + last + ".zip": zip_bytes(last + ".CSV"),
        }

        def open_report(request, timeout):
            self.assertGreater(timeout, 0)
            url = request.full_url
            return _Reply(url, responses[url])

        with patch("pd_washouts.sources.build_opener") as transport:
            transport.return_value.open.side_effect = open_report
            paths, manifest, issues = acquire("dispatch", DAY, DAY, self.root)
        self.assertEqual([path.name for path in paths], [daily, last + ".zip"], issues)
        self.assertEqual([row["coverage_start"] for row in manifest], [
            "2026-12-05 04:05:00", "2026-12-06 04:00:00",
        ])
        self.assertTrue(all(row["retrieved_utc"] and row["http_last_modified"] for row in manifest))
        self.assertEqual(sum(row["missing_count"] for row in issues), 286)
        _, cached, _ = acquire("dispatch", DAY, DAY, self.root, offline=True)
        self.assertEqual({row["sha256"]: row["retrieved_utc"] for row in cached}, {
            row["sha256"]: row["retrieved_utc"] for row in manifest
        })

    def test_predispatch_and_p5_opening_report_windows(self):
        pd = "PUBLIC_PREDISPATCHIS_202612041300_20261204123203"
        p5 = "PUBLIC_P5MIN_202612050300_20261205025502"
        for kind, name, first in (
            ("pd", pd, "2026-12-04 13:00:00"),
            ("p5", p5, "2026-12-05 03:00:00"),
        ):
            with self.subTest(kind=kind):
                path = self.save(kind, name + ".zip", zip_bytes(name + ".CSV"))
                paths, manifest, _ = acquire(kind, DAY, DAY, self.root, offline=True)
                self.assertEqual(paths, [path])
                self.assertEqual(manifest[0]["coverage_start"], first)

    def test_retries_then_records_source_failure_without_partial_zip(self):
        current = "https://nemweb.com.au/Reports/CURRENT/Public_Prices/"
        archive = current.replace("CURRENT", "ARCHIVE")
        name = "PUBLIC_PRICES_202612050000_20261206040503.zip"
        attempts = []

        def open_report(request, timeout):
            url = request.full_url
            attempts.append(url)
            if url == current:
                return _Reply(url, f'<a href="{name}">prices</a>'.encode())
            if url == archive:
                return _Reply(url, b"")
            raise HTTPError(url, 503, "Unavailable", None, None)

        with patch("pd_washouts.sources.build_opener") as transport:
            transport.return_value.open.side_effect = open_report
            paths, manifest, issues = acquire("prices", DAY, DAY, self.root)
        self.assertEqual(attempts, [current, current + name, current + name, archive])
        self.assertEqual((paths, manifest), ([], []))
        self.assertEqual([row["code"] for row in issues], [
            "source_zip_unavailable", "source_coverage_missing",
        ])
        self.assertEqual(list((self.root / "prices").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
