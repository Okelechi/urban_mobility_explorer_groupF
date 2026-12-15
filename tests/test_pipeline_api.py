"""End-to-end check on generated data: clean, load, then call every endpoint."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

TMP = tempfile.mkdtemp()
os.environ["MOBILITY_DB"] = os.path.join(TMP, "test.db")

from backend import config  # noqa: E402

config.PROCESSED_CSV = os.path.join(TMP, "clean.csv")
config.LOG_DIR = TMP
config.EXCLUDED_LOG = os.path.join(TMP, "excluded.csv")
config.SUSPICIOUS_LOG = os.path.join(TMP, "suspicious.csv")
config.CLEANING_SUMMARY = os.path.join(TMP, "summary.json")

import csv  # noqa: E402

import make_sample  # noqa: E402
from backend.db.load_db import load  # noqa: E402
from backend.pipeline.clean import run  # noqa: E402


class PipelineApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = os.path.join(TMP, "raw.csv")
        rows = make_sample.make_rows(3000)
        with open(raw, "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        cls.summary = run(raw)
        load(os.environ["MOBILITY_DB"])
        from backend.api.app import app
        cls.client = app.test_client()

    def test_bad_rows_are_excluded(self):
        reasons = self.summary["excluded_by_reason"]
        for reason in ("missing_value", "duplicate_id", "invalid_timestamp",
                       "invalid_passenger_count", "invalid_vendor", "zero_distance"):
            self.assertIn(reason, reasons)
        self.assertEqual(self.summary["kept_rows"] + self.summary["excluded_rows"],
                         self.summary["raw_rows"])

    def test_endpoints(self):
        for url in ("/api/meta", "/api/summary", "/api/trips", "/api/stats/hourly",
                    "/api/stats/weekly-heatmap", "/api/stats/distance-histogram",
                    "/api/stats/speed-spread", "/api/zones/top", "/api/routes/top",
                    "/api/zones/slowest?min_trips=1", "/api/data-quality",
                    "/api/trips?trip_type=airport&sort=distance_km&order=asc"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_filters_are_validated(self):
        self.assertEqual(self.client.get("/api/summary?hour_min=99").status_code, 400)
        self.assertEqual(self.client.get("/api/trips?sort=password").status_code, 400)
        self.assertEqual(self.client.get("/api/trips/unknown").status_code, 404)

    def test_top_zones_are_ranked(self):
        zones = self.client.get("/api/zones/top?k=5").get_json()["zones"]
        counts = [z["trips"] for z in zones]
        self.assertEqual(counts, sorted(counts, reverse=True))


if __name__ == "__main__":
    unittest.main()
