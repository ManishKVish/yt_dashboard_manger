"""Tests for Phase 6: readings with a quality word, and weak-evidence rules."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from growth_os import analytics, performance      # noqa: E402


def post(key, channel="sharper_daily", views=None, yt=True, published="2026-12-01T00:00:00Z",
         stats_at="2026-12-02T06:00:00Z", meta=True, fmt="taxi_highway",
         title="Which Exit Does the Car Take?"):
    platforms = {}
    if yt:
        platforms["youtube"] = {"id": "abc", "stats_at": stats_at}
        if views is not None:
            platforms["youtube"]["stats"] = {"views": views, "likes": 1,
                                             "comments": 0}
    if meta:
        platforms["facebook"] = {"id": "f1", "url": "https://example.invalid"}
    return {"key": key, "channel": channel, "title": title,
            "type": fmt, "published_at": published, "platforms": platforms}


class AnalyticsTest(unittest.TestCase):
    def test_bucket_for(self):
        self.assertEqual(analytics.bucket_for(0.5), 1)
        self.assertEqual(analytics.bucket_for(6), 6)
        self.assertEqual(analytics.bucket_for(30), 48)
        self.assertEqual(analytics.bucket_for(200), 720)
        self.assertEqual(analytics.bucket_for(900), 720)

    def test_age_hours(self):
        row = analytics.reading(post("k", views=5), "youtube")
        self.assertEqual(row["age_hours"], 30.0)
        self.assertEqual(row["bucket_hours"], 48)
        self.assertEqual(row["quality"], "ok")
        self.assertEqual(row["views"], 5)

    def test_meta_is_not_read(self):
        row = analytics.reading(post("k", views=5), "facebook")
        self.assertEqual(row["quality"], "not_read")
        self.assertIsNone(row["views"])
        self.assertIn("not copied yet", row["reason"])

    def test_missing_number_is_null_not_zero(self):
        row = analytics.reading(post("k", views=None), "youtube")
        self.assertEqual(row["quality"], "null")
        self.assertIsNone(row["views"])
        self.assertEqual(analytics.show(row["views"], row["quality"]), "-")

    def test_no_platform_is_null(self):
        row = analytics.reading(post("k", views=3, meta=False), "instagram")
        self.assertEqual(row["quality"], "null")

    def test_build_summary_counts(self):
        posts = {"a": post("a", views=10), "b": post("b", views=None)}
        doc = analytics.build(posts)
        self.assertEqual(doc["readings"][0]["quality"], "ok")
        self.assertIn("not_read", doc["counts"])
        self.assertIsNotNone(doc["summary"]["sharper_daily"]["by_platform"]
                             ["youtube"]["median_views"])


class PerformanceTest(unittest.TestCase):
    def make(self, views, channel="sharper_daily", bucket="2026-12-02T06:00:00Z",
             fmt="taxi_highway", prefix="p"):
        posts = {}
        for index, value in enumerate(views):
            key = f"{prefix}{index}"
            posts[key] = post(key, channel=channel, views=value, stats_at=bucket,
                              meta=False, fmt=fmt)
        return posts

    def doc(self, views, channel="sharper_daily"):
        posts = self.make(views, channel)
        analytics_doc = analytics.build(posts)
        return performance.build(analytics_doc, {"posts": posts})

    def test_minimum_sample_is_refused(self):
        doc = self.doc([10, 12])
        self.assertEqual(doc["recommendations"][0]["verdict"], "not enough data")
        self.assertEqual(doc["recommendations"][0]["confidence"], "none")

    def test_recommendation_names_evidence_and_n(self):
        doc = self.doc([10, 12, 11, 9, 8])
        rec = doc["recommendations"][0]
        self.assertEqual(rec["n"], 5)
        self.assertEqual(len(rec["evidence"]), 5)
        self.assertIn("median", rec["why"])

    def test_flat_formats_are_not_a_winner(self):
        # Two formats with the same small numbers: no lead.
        posts = {**self.make([3, 4, 5], fmt="taxi_highway", prefix="car"),
                 **self.make([4, 5, 6], fmt="matrix_3x3", prefix="grid")}
        doc = performance.build(analytics.build(posts), {"posts": posts})
        rec = doc["recommendations"][0]
        self.assertEqual(rec["verdict"], "no format stands out")
        self.assertEqual(rec["confidence"], "none")

    def test_outlier_is_flagged(self):
        doc = self.doc([1, 1, 1, 1000])
        row = doc["channels"]["sharper_daily"][0]
        self.assertEqual(len(row["outliers"]), 1)
        self.assertTrue(row["led_by_outlier"])
        self.assertEqual(row["top_share"], 1.0)

    def test_a_clear_winner_is_a_lead(self):
        posts = {**self.make([100, 110, 120], fmt="taxi_highway", prefix="car"),
                 **self.make([5, 6, 7], fmt="matrix_3x3", prefix="grid")}
        doc = performance.build(analytics.build(posts), {"posts": posts})
        rec = doc["recommendations"][0]
        self.assertEqual(rec["format"], "car puzzle")
        self.assertEqual(rec["verdict"], "test this format again")
        self.assertGreaterEqual(rec["ratio"], 1.5)
        self.assertEqual(len(rec["evidence"]), 3)

    def test_one_bucket_only(self):
        posts = self.make([5, 6, 7])
        posts["p0"]["platforms"]["youtube"]["stats_at"] = "2026-12-01T06:00:00Z"
        doc = performance.build(analytics.build(posts), {"posts": posts})
        buckets = {row["bucket_hours"] for row in doc["channels"]["sharper_daily"]}
        self.assertEqual(buckets, {6, 48})
        rec = doc["recommendations"][0]
        self.assertEqual(rec["verdict"], "not enough data")


if __name__ == "__main__":
    unittest.main()
