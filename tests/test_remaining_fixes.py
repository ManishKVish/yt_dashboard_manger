"""Checks for the four small fixes: seeds, queue lock, channel_id, --snapshot."""

import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import publish_ledger as ledger                          # noqa: E402
from growth_os import analytics, research                 # noqa: E402


class SeedsTest(unittest.TestCase):
    def test_sharper_daily_can_fill_a_week(self):
        # Two slots a day, seven days: 14 topics.
        self.assertGreaterEqual(len(research.SEEDS["sharper_daily"]), 14)


class QueueLockTest(unittest.TestCase):
    def test_save_queue_takes_the_growth_lock(self):
        src = (ROOT / "publish_ledger.py").read_text(encoding="utf-8")
        body = src.split("def save_queue")[1].split("\ndef ")[0]
        self.assertIn("queue_lock", body)

    def test_save_queue_writes_and_leaves_no_lock(self):
        tmp = Path(tempfile.mkdtemp(prefix="qlock_"))
        old = ledger.CHANNELS_DIR
        ledger.CHANNELS_DIR = tmp
        try:
            ledger.save_queue("t", [{"id": "x"}])
            out = tmp / "t" / "queue_database.json"
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), [{"id": "x"}])
            self.assertFalse((tmp / "t" / "queue_database.json.lock").exists())
        finally:
            ledger.CHANNELS_DIR = old


class AutopilotChannelIdTest(unittest.TestCase):
    def test_every_publish_video_call_names_the_channel(self):
        tree = ast.parse((ROOT / "three_channel_autopilot.py").read_text(encoding="utf-8"))
        calls = [node for node in ast.walk(tree)
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Attribute)
                 and node.func.attr == "publish_video"]
        self.assertEqual(len(calls), 1)
        names = [k.arg for k in calls[0].keywords]
        self.assertIn("channel_id", names)


class SnapshotTest(unittest.TestCase):
    def test_snapshot_reads_numbers_then_writes_history(self):
        tmp = Path(tempfile.mkdtemp(prefix="snap_"))
        archive = tmp / "archive.json"
        archive.write_text(json.dumps({
            "generated_at": "2026-12-14T00:00:00Z",
            "posts": {"sharper_daily:p1": {
                "key": "sharper_daily:p1", "channel": "sharper_daily",
                "published_at": "2026-12-01T00:00:00Z",
                "platforms": {"youtube": {
                    "id": "v1", "stats_at": "2026-12-02T00:00:00Z",
                    "stats": {"views": 7, "likes": 1, "comments": 0}}}}}}),
            encoding="utf-8")
        called = []
        old = analytics.refresh_numbers
        analytics.refresh_numbers = lambda: (called.append(1), 0)[1]
        try:
            code = analytics.main(["--archive", str(archive),
                                   "--out", str(tmp / "out.json"),
                                   "--history", str(tmp / "hist.json"),
                                   "--snapshot"])
        finally:
            analytics.refresh_numbers = old
        self.assertEqual(code, 0)
        self.assertEqual(called, [1])
        doc = json.loads((tmp / "out.json").read_text(encoding="utf-8"))
        self.assertTrue(doc["fresh_read"])
        hist = json.loads((tmp / "hist.json").read_text(encoding="utf-8"))
        self.assertEqual(len(hist["entries"]), 1)


if __name__ == "__main__":
    unittest.main()
