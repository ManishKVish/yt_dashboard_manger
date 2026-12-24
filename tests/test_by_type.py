import unittest

from growth_os import by_type


def post(channel, rid, views, title="t"):
    yt = {} if views is None else {"stats": {"views": views}}
    return {"channel": channel, "id": rid, "title": title, "platforms": {"youtube": yt}}


QUEUES = {
    "ch": [
        {"id": "a", "type": "taxi", "live_urls": {"youtube": {"id": "v1"}}},
        {"id": "b", "type": "taxi", "live_urls": {"youtube": {"id": "v2"}}},
        {"id": "c", "type": "race", "live_urls": {"youtube": {"id": "v3"}}},
        {"id": "d", "type": "race"},
    ]
}
ANALYTICS = {"ch": {"videos": {"v1": {"averageViewPercentage": 40.0},
                               "v2": {"averageViewPercentage": 80.0}}}}


class ByTypeTest(unittest.TestCase):
    def setUp(self):
        posts = {
            "ch:a": post("ch", "a", 1206),
            "ch:b": post("ch", "b", 4),
            "ch:c": post("ch", "c", 300),
            "ch:d": post("ch", "d", None),
        }
        self.report = by_type.summarise(posts, QUEUES, ANALYTICS)["channels"]["ch"]

    def test_unknown_is_not_zero(self):
        self.assertEqual(self.report["unknown"], 1)
        self.assertEqual(self.report["measured"], 3)
        self.assertEqual(self.report["views"], 1510)

    def test_hit_count_and_share(self):
        taxi = self.report["types"]["taxi"]
        self.assertEqual(taxi["hits"], 1)
        self.assertEqual(taxi["max"], 1206)
        self.assertEqual(taxi["share"], round(1210 / 1510, 3))

    def test_retention_median_ignores_unknown(self):
        taxi = self.report["types"]["taxi"]
        self.assertEqual(taxi["retention_n"], 2)
        self.assertEqual(taxi["retention_median"], 60.0)

    def test_row_without_type_is_named(self):
        posts = {"ch:x": post("ch", "x", 5)}
        report = by_type.summarise(posts, {"ch": [{"id": "x"}]}, {})
        self.assertIn(by_type.UNKNOWN, report["channels"]["ch"]["types"])

    def test_legacy_unknown_channel_is_counted_separate(self):
        posts = {"unknown:x": post("unknown", "x", None), "ch:a": post("ch", "a", 5)}
        report = by_type.summarise(posts, QUEUES, ANALYTICS)
        self.assertEqual(report["posts_without_channel"], 1)
        self.assertNotIn("unknown", report["channels"])


if __name__ == "__main__":
    unittest.main()
