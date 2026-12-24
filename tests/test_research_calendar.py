"""Phase 2 checks: topics from growth_os.research, plan from growth_os.calendar.

These tests read the real archive and queues. They never write a queue.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from growth_os import calendar, research  # noqa: E402

REQUIRED = ("id", "channel", "title", "angle", "reason", "format", "hook",
            "complexity", "freshness", "risk_flags", "sources", "researched_at")


class ResearchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        archive = research.load_archive()
        posts = archive.get("posts") or {}
        cls.blocks = {}
        for channel in research.CHANNELS:
            cls.blocks[channel] = research.build_channel(
                channel, posts, research.load_queue(channel), None,
                archive.get("generated_at") or "", date.today())

    def test_two_channels_have_ten_topics(self):
        for channel in ("tinytunes", "sharper_daily"):
            self.assertGreaterEqual(len(self.blocks[channel]["topics"]), 10,
                                    channel)

    def test_every_channel_has_ten_topics(self):
        for channel, block in self.blocks.items():
            with self.subTest(channel=channel):
                self.assertGreaterEqual(len(block["topics"]), 10)
                self.assertLessEqual(len(block["topics"]), 20)

    def test_no_duplicate_topic_per_channel(self):
        for channel, block in self.blocks.items():
            topics = block["topics"]
            for i, first in enumerate(topics):
                for second in topics[i + 1:]:
                    self.assertLess(
                        research.similarity(first["title"], second["title"]),
                        research.SAME_TOPIC,
                        f"{channel}: {first['title']} / {second['title']}")

    def test_every_topic_has_its_fields(self):
        for channel, block in self.blocks.items():
            ids = set()
            for topic in block["topics"]:
                with self.subTest(channel=channel, topic=topic.get("title")):
                    for key in REQUIRED:
                        self.assertIn(key, topic)
                    self.assertNotIn(topic["id"], ids)
                    ids.add(topic["id"])
                    self.assertLessEqual(len(topic["title"]), 100)
                    self.assertLessEqual(len(topic["hook"]), 45)
                    self.assertTrue(topic["reason"])
                    self.assertIn(topic["complexity"], ("low", "medium", "high"))
                    self.assertIn(topic["freshness"],
                                  ("evergreen", "seasonal", "trending",
                                   "not checked"))

    def test_every_topic_has_a_source(self):
        for channel, block in self.blocks.items():
            for topic in block["topics"]:
                with self.subTest(channel=channel, topic=topic["title"]):
                    self.assertTrue(topic["sources"])
                    every = all(s.get("kind") for s in topic["sources"])
                    self.assertTrue(every)
                    trend = [s for s in topic["sources"]
                             if s.get("kind") == "public_trend"]
                    self.assertTrue(trend)
                    self.assertTrue(trend[0].get("ref")
                                    or trend[0].get("status") == "not checked")

    def test_gap_reasons_come_from_own_data(self):
        block = self.blocks["sharper_daily"]
        kinds = {gap["kind"] for gap in block["gaps"]}
        self.assertTrue(kinds)
        self.assertTrue(kinds <= {"format idle", "topic never covered",
                                  "format lost"})
        for gap in block["gaps"]:
            self.assertTrue(gap["detail"])
            self.assertIsInstance(gap["evidence"], dict)


class CalendarTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.doc, cls.research_path = research.run(
            channels=["sharper_daily", "mansi_wanders"],
            out=Path(cls.tmp.name) / "research.json")
        cls.start = date(2026, 12, 14)
        cls.cal = calendar.plan_week(cls.doc, cls.start, days=7)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_week_key_and_range(self):
        self.assertEqual(self.cal["week"], "2026-W51")
        self.assertEqual(self.cal["week_start"], "2026-12-14")
        self.assertEqual(self.cal["week_end"], "2026-12-20")
        self.assertEqual(len(self.cal["days"]), 7)

    def test_slots_come_from_the_autopilot(self):
        self.assertEqual([s["time"] for s in self.cal["slots"]],
                         [t for t, _ in calendar.read_slots()])
        for entry in self._entries():
            allowed = dict((t, chs) for t, chs in calendar.read_slots())
            self.assertIn(entry["channel"], allowed[entry["time"]])

    def test_platforms_match_the_targets(self):
        targets = calendar.load_targets()
        for entry in self._entries():
            self.assertEqual(entry["platforms"], targets[entry["channel"]])

    def test_no_duplicate_topic_or_title(self):
        entries = self._entries()
        ids = [e["topic_id"] for e in entries]
        self.assertEqual(len(ids), len(set(ids)))
        for i, first in enumerate(entries):
            for second in entries[i + 1:]:
                self.assertLess(
                    research.similarity(first["title"], second["title"]),
                    calendar.DUP_TITLE,
                    f"{first['title']} / {second['title']}")

    def test_format_balance(self):
        for channel, block in self.cal["channels"].items():
            if not block["planned"]:
                continue
            for name, count in block["formats"].items():
                self.assertLessEqual(
                    count, max(1, calendar.MAX_FORMAT_SHARE * (
                        self.cal["days_planned"] * sum(
                            1 for _t, chs in calendar.read_slots()
                            if channel in chs))) + 0.5, f"{channel} {name}")

    def test_every_entry_carries_its_source(self):
        for entry in self._entries():
            self.assertTrue(entry["sources"])
            self.assertTrue(entry["reason"])
            self.assertTrue(entry["format"])

    def test_written_file_has_the_week_in_its_name(self):
        path = calendar.save_calendar(self.cal, Path(self.tmp.name) / "cal.json")
        self.assertTrue(path.exists())
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["week"], "2026-W51")
        self.assertEqual(saved["checks"]["planned"],
                         sum(len(d["slots"]) for d in saved["days"]))

    def _entries(self):
        return [entry for day in self.cal["days"] for entry in day["slots"]]


if __name__ == "__main__":
    unittest.main()
