"""Tests for Phase 4: three packages per video, and the approval state machine.

All queue writes go to a temporary copy. No real queue is touched.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from growth_os import approval, limits, packaging, storytelling  # noqa: E402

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

PREVIEW = {
    "file": "out/preview/x.mp4",
    "thumb": "out/preview/x.jpg",
    "seconds": 21.1,
    "image_note": "brand card",
    "qc": {"passed": True},
}


def story(**over):
    return storytelling.build_storyboard(dict(ENTRY, **over))


class PackagingTest(unittest.TestCase):
    def test_limits_are_respected(self):
        doc = packaging.build(story(title="A" * 130), PREVIEW)
        yt = doc["packages"]["youtube"]
        fb = doc["packages"]["facebook"]
        ig = doc["packages"]["instagram"]
        self.assertLessEqual(len(yt["title"]), limits.YOUTUBE_TITLE)
        self.assertTrue(yt["title"].endswith("#Shorts"))
        self.assertLessEqual(len(fb["title"]), limits.FACEBOOK_TITLE)
        self.assertLessEqual(len(ig["caption"]), limits.INSTAGRAM_CAPTION)
        self.assertLessEqual(
            sum(len(t) + 1 for t in yt["tags"]),
            limits.YOUTUBE_TAGS_TOTAL_CHARS)
        self.assertTrue(doc["passed"], [c for c in doc["checks"] if not c["ok"]])

    def test_three_packages_differ(self):
        doc = packaging.build(story(), PREVIEW)
        titles = {doc["packages"]["youtube"]["title"],
                  doc["packages"]["facebook"]["title"],
                  doc["packages"]["instagram"]["caption"].splitlines()[0]}
        self.assertEqual(len(titles), 3)

    def test_hook_is_the_first_line(self):
        doc = packaging.build(story(), PREVIEW)
        self.assertEqual(
            doc["packages"]["youtube"]["description"].splitlines()[0],
            "WHICH ROAD?")
        self.assertEqual(
            doc["packages"]["instagram"]["caption"].splitlines()[0],
            "WHICH ROAD?")

    def test_bait_is_refused(self):
        doc = packaging.build(story(hook="99% FAIL THIS PUZZLE"), PREVIEW)
        self.assertFalse(doc["passed"])
        self.assertIn("no bait",
                      [c["name"] for c in doc["checks"] if not c["ok"]])

    def test_cut_words_keeps_whole_words(self):
        self.assertEqual(packaging.cut_words("aaa bbb ccc ddd", 7), "aaa bbb")
        self.assertEqual(packaging.cut_words("short", 99), "short")
        self.assertNotIn("c", packaging.cut_words("aaa bbb ccc", 5))

    def test_hash_changes_with_the_words(self):
        first = packaging.build(story(), PREVIEW)
        second = packaging.build(story(title="Another Title Entirely"), PREVIEW)
        self.assertNotEqual(first["content_hash"], second["content_hash"])

    def test_queue_row_needs_approval(self):
        doc = packaging.build(story(), PREVIEW)
        row = packaging.queue_row(doc, PREVIEW)
        self.assertEqual(row["status"], packaging.PENDING_STATUS)
        self.assertNotIn(row["status"], ("SCHEDULED", "PARTIAL"))
        for key in ("yt_title", "description", "tags", "fb_caption",
                    "ig_caption", "video_path", "hook"):
            self.assertIn(key, row)


class ApprovalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="approval_"))
        self.store_path = self.tmp / "approvals.json"
        self.doc = packaging.build(story(), PREVIEW)
        item = approval.new_item(self.doc, "tester")
        approval.submit(item, "tester")
        self.item = item

    def tearDown(self):
        for path in self.tmp.rglob("*"):
            if path.is_file():
                path.unlink()
        for path in sorted(self.tmp.rglob("*"), reverse=True):
            if path.is_dir():
                path.rmdir()
        self.tmp.rmdir()

    def test_state_machine_to_scheduled(self):
        approval.approve(self.item, "mansi")
        self.assertEqual(self.item["status"], approval.APPROVED)
        approval.schedule(self.item, "mansi")
        self.assertEqual(self.item["status"], approval.SCHEDULED)

    def test_edit_voids_the_approval(self):
        approval.approve(self.item, "mansi")
        old_hash = self.item["approved_hash"]
        approval.edit(self.item, "instagram", "caption",
                      "A new caption with the hook\n\nChanged words.", "mansi")
        self.assertEqual(self.item["status"], approval.PENDING)
        self.assertEqual(self.item["approved_hash"], "")
        self.assertNotEqual(self.item["content_hash"], old_hash)
        self.assertTrue(self.item["invalidated_by_edit"])

    def test_schedule_refuses_changed_words(self):
        approval.approve(self.item, "mansi")
        self.item["packages"]["youtube"]["title"] = "Changed by hand"
        with self.assertRaises(ValueError):
            approval.schedule(self.item, "mansi")
        self.assertEqual(self.item["status"], approval.PENDING)

    def test_schedule_needs_an_approval(self):
        with self.assertRaises(ValueError):
            approval.schedule(self.item, "mansi")

    def test_store_round_trip(self):
        approval.approve(self.item, "mansi")
        store = {"schema": 1, "items": {self.item["id"]: self.item}}
        approval.save(store, self.store_path)
        loaded = approval.load(self.store_path)
        self.assertEqual(loaded["items"][self.item["id"]]["status"],
                         approval.APPROVED)

    def _queue(self):
        path = self.tmp / "queue_database.json"
        path.write_text(json.dumps([{"id": "old_item", "status": "SCHEDULED"}],
                                   indent=2), encoding="utf-8")
        return path

    def test_write_queue_dry_run_writes_nothing(self):
        approval.approve(self.item, "mansi")
        approval.schedule(self.item, "mansi")
        path = self._queue()
        before = path.read_bytes()
        result = approval.write_queue(self.item, path, PREVIEW, apply=False)
        self.assertFalse(result["applied"])
        self.assertEqual(path.read_bytes(), before)

    def test_write_queue_adds_one_scheduled_row(self):
        approval.approve(self.item, "mansi")
        approval.schedule(self.item, "mansi")
        path = self._queue()
        result = approval.write_queue(self.item, path, PREVIEW, apply=True)
        self.assertTrue(result["applied"])
        self.assertTrue(Path(result["backup"]).exists())
        queue = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(queue), 2)
        self.assertEqual(queue[-1]["status"], "SCHEDULED")
        self.assertEqual(queue[-1]["approval"]["by"], "mansi")

    def test_queue_refuses_an_unapproved_item(self):
        path = self._queue()
        with self.assertRaises(ValueError):
            approval.write_queue(self.item, path, PREVIEW, apply=False)


if __name__ == "__main__":
    unittest.main()
