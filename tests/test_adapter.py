"""Contract tests T13 to T16 from docs/phase0/07_REGRESSION_TEST_PLAN.md.

The publisher is a fake. No network call and no upload happen here.
"""

import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from growth_os import adapter, packaging, storytelling        # noqa: E402
from youtube_quota import QuotaBlocked                        # noqa: E402

ENTRY = {
    "topic_id": "t_abc1234567",
    "title": "Which Exit Does the Car Take?",
    "format": "car puzzle",
    "hook": "WHICH ROAD?",
    "angle": "One junction, one honest answer.",
    "reason": "car puzzle is 31 days idle",
    "freshness": "evergreen",
    "risk_flags": [],
    "sources": [{"type": "own_data"}],
    "platforms": ["youtube", "facebook", "instagram"],
    "date": "2026-12-14",
    "time": "09:00",
    "channel": "sharper_daily",
}


class FakePublisher:
    def __init__(self, live=("youtube",), raise_exc=None):
        self.live = set(live)
        self.raise_exc = raise_exc
        self.calls = []
        self.last_errors = {}

    def publish_video(self, video, title, description, tags, **kw):
        self.calls.append({"platforms": dict(kw.get("platforms") or {}),
                           "channel_id": kw.get("channel_id"),
                           "title": title})
        if self.raise_exc:
            raise self.raise_exc
        return {p: ({"id": f"{p}_1"} if on and p in self.live else None)
                for p, on in (kw.get("platforms") or {}).items()}


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="adapter_"))
        self.video = self.tmp / "preview.mp4"
        self.video.write_bytes(b"not a real video")
        preview = {"file": str(self.video), "thumb": str(self.tmp / "p.jpg"),
                   "seconds": 21.1, "image_note": "brand card",
                   "qc": {"passed": True}}
        self.doc = packaging.build(storytelling.build_storyboard(ENTRY), preview)
        self.row = adapter.build_row(self.doc, preview)

    def tearDown(self):
        for path in sorted(self.tmp.rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()
        self.tmp.rmdir()

    def scheduled(self):
        row = json.loads(json.dumps(self.row))
        row["status"] = "SCHEDULED"
        row["approval"] = {"status": "SCHEDULED",
                           "content_hash": self.doc["content_hash"],
                           "by": "tester", "at": "2026-12-14T00:00:00Z"}
        return row

    # T13 -------------------------------------------------------------------
    def test_T13_queue_schema(self):
        self.assertEqual(adapter.schema_problems(self.scheduled()), [])
        row = self.scheduled()
        for key in ("yt_title", "description", "tags", "ig_caption",
                    "fb_caption", "fb_title", "video_path", "thumbnail_path",
                    "order", "live_urls", "platform_gaps"):
            self.assertIn(key, row)
        self.assertEqual(row["status"], "SCHEDULED")

    def test_T13_a_pending_row_is_not_scheduled(self):
        self.assertEqual(self.row["status"], "PENDING_APPROVAL")
        self.assertNotIn(self.row["status"], ("SCHEDULED", "PARTIAL"))

    # T14 -------------------------------------------------------------------
    def test_T14_no_double_publish(self):
        row = self.scheduled()
        fake = FakePublisher(live=("youtube",))
        first = adapter.publish_once(row, fake)
        self.assertEqual(first["results"].get("youtube"), {"id": "youtube_1"})
        youtube_calls = sum(1 for c in fake.calls if c["platforms"].get("youtube"))
        self.assertEqual(youtube_calls, 1)
        adapter.publish_once(row, fake)
        youtube_calls = sum(1 for c in fake.calls if c["platforms"].get("youtube"))
        self.assertEqual(youtube_calls, 1, "a live platform was sent again")
        self.assertEqual(len(fake.calls), 2, "the missing platforms retry")
        self.assertTrue(fake.calls[1]["platforms"].get("facebook"))
        self.assertFalse(fake.calls[1]["platforms"].get("youtube"))

    def test_T14_nothing_left_is_skipped(self):
        row = self.scheduled()
        row["live_urls"] = {"youtube": {"id": "a"}, "facebook": {"id": "b"},
                            "instagram": {"id": "c"}}
        fake = FakePublisher()
        result = adapter.publish_once(row, fake)
        self.assertIn("skipped", result)
        self.assertEqual(fake.calls, [])

    # T15 -------------------------------------------------------------------
    def test_T15_explicit_channel_is_passed(self):
        fake = FakePublisher()
        adapter.publish_once(self.scheduled(), fake, channel_id="mansi_wanders")
        self.assertEqual(fake.calls[0]["channel_id"], "mansi_wanders")

    def test_T15_publish_video_accepts_channel_id(self):
        tree = ast.parse((ROOT / "pipeline_engine.py").read_text(encoding="utf-8"))
        found = None
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "publish_video":
                defaults = node.args.defaults
                found = {"args": [a.arg for a in node.args.args],
                         "default": (defaults[-1] if defaults else None)}
        self.assertIsNotNone(found, "publish_video is missing")
        self.assertIn("channel_id", found["args"])
        self.assertIsInstance(found["default"], ast.Constant)
        self.assertIsNone(found["default"].value, "the new argument must be optional")

    # T16 -------------------------------------------------------------------
    def test_T16_quota_block_leaves_the_item_alone(self):
        row = self.scheduled()
        before = json.loads(json.dumps(row))
        fake = FakePublisher(raise_exc=QuotaBlocked("quota spent"))
        result = adapter.publish_once(row, fake)
        self.assertTrue(result["quota_blocked"])
        self.assertEqual(row, before, "a quota stop changed the item")

    # queue write -----------------------------------------------------------
    def test_append_writes_one_row_under_a_lock(self):
        path = self.tmp / "queue_database.json"
        path.write_text(json.dumps([{"id": "old", "status": "SCHEDULED"}]),
                        encoding="utf-8")
        item = {"id": self.row["id"], "channel": "sharper_daily",
                "hook": "WHICH ROAD?", "storyboard_id": "sb_1",
                "status": "SCHEDULED",
                "approved_hash": self.doc["content_hash"],
                "approved_by": "tester", "approved_at": "2026-12-14T00:00:00Z",
                "packages": self.doc["packages"]}
        result = adapter.append(item, path, {"file": str(self.video),
                                             "thumb": "", "seconds": 21.1},
                                apply=True)
        self.assertTrue(result["applied"])
        self.assertFalse((self.tmp / "queue_database.json.lock").exists())
        queue = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(queue), 2)

    def test_the_lock_keeps_a_second_writer_out(self):
        path = self.tmp / "queue.json"
        path.write_text("[]", encoding="utf-8")
        with adapter.queue_lock(path):
            with self.assertRaises(adapter.QueueLocked):
                with adapter.queue_lock(path, wait=0.2):
                    pass
        with adapter.queue_lock(path):
            pass


if __name__ == "__main__":
    unittest.main()
