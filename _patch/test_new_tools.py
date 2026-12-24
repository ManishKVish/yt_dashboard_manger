#!/usr/bin/env python3
"""Offline checks for the publish ledger, footage registry, SFX audit and cut renderer.

Run:  py -3 _patch/test_new_tools.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import footage_registry
import one_shoot_cuts
import preflight
import publish_ledger
import sfx_registry
import yt_analytics


class LedgerTests(unittest.TestCase):
    def test_dedupe_real_duplicate_shape(self):
        # Exact shape observed in channels/gta6_central/queue_database.json.
        queue = [
            {"id": "gta6_gta6_florida_man_faaa", "status": "PUBLISHED", "order": 1,
             "live_urls": {"youtube": {"id": "6PiOepkHy3U"},
                           "facebook": {"id": "2708439989587503"},
                           "instagram": None, "telegram": {"message_id": 2337}}},
            {"id": "gta6_basketball_bonk", "status": "PUBLISHED", "order": 2,
             "live_urls": {"youtube": {"id": "lH4h5tGfAf0"}}},
            {"id": "gta6_gta6_florida_man_faaa", "status": "PUBLISHED", "order": 7,
             "live_urls": {"youtube": None, "facebook": {"id": "2708439989587503"},
                           "instagram": None, "telegram": {"message_id": 2337}}},
        ]
        out, dropped = publish_ledger.dedupe_queue(queue)
        self.assertEqual(len(out), 2)
        self.assertEqual(dropped[0]["id"], "gta6_gta6_florida_man_faaa")
        # the keeper keeps its YouTube id, which the duplicate never had
        self.assertEqual(out[0]["live_urls"]["youtube"]["id"], "6PiOepkHy3U")

    def test_merge_never_clobbers(self):
        item = {"live_urls": {"youtube": {"id": "abc"}, "facebook": None}}
        publish_ledger.merge_results(item, {"youtube": None, "facebook": {"id": "fb1"}})
        self.assertEqual(item["live_urls"]["youtube"]["id"], "abc")
        self.assertEqual(item["live_urls"]["facebook"]["id"], "fb1")

    def test_finalize_states(self):
        item = {"status": "SCHEDULED", "live_urls": {}}
        self.assertEqual(publish_ledger.finalize(item), "SCHEDULED")

        publish_ledger.merge_results(item, {"facebook": {"id": "1"}})
        self.assertEqual(publish_ledger.finalize(item), "PARTIAL")
        self.assertIn("youtube", item["platform_gaps"])

        publish_ledger.merge_results(item, {
            "youtube": {"id": "2"}, "instagram": {"id": "3"}, "telegram": {"message_id": 4},
        })
        self.assertEqual(publish_ledger.finalize(item), "PUBLISHED")
        self.assertEqual(item["platform_gaps"], [])

    def test_image_only_targets(self):
        item = {"is_image_only": True,
                "live_urls": {"facebook": {"id": "1"}, "telegram": {"message_id": 9}}}
        self.assertEqual(publish_ledger.finalize(item), "PUBLISHED")

    def test_platform_flags_only_missing(self):
        flags = publish_ledger.platform_flags({"live_urls": {"youtube": {"id": "x"}}})
        self.assertFalse(flags["youtube"])
        self.assertTrue(flags["facebook"])
        self.assertTrue(flags["instagram"])
        self.assertTrue(flags["telegram"])


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = footage_registry.REGISTRY_PATH
        footage_registry.REGISTRY_PATH = Path(self.tmp.name) / "reg.json"
        self.clip = Path(self.tmp.name) / "clip.mp4"
        self.clip.write_bytes(b"not really a video" * 100)

    def tearDown(self):
        footage_registry.REGISTRY_PATH = self.orig
        os.environ.pop("ALLOW_THIRD_PARTY_CLIPS", None)
        self.tmp.cleanup()

    def test_default_deny(self):
        ok, reason, _ = footage_registry.check(self.clip)
        self.assertFalse(ok)
        self.assertIn("not in footage_registry", reason)

    def test_own_allowed(self):
        footage_registry.register(self.clip, "own", note="PS5 capture")
        ok, reason, _ = footage_registry.check(self.clip)
        self.assertTrue(ok, reason)

    def test_third_party_gated(self):
        footage_registry.register(self.clip, "third_party")
        self.assertFalse(footage_registry.check(self.clip)[0])
        os.environ["ALLOW_THIRD_PARTY_CLIPS"] = "1"
        self.assertTrue(footage_registry.check(self.clip)[0])

    def test_unclassified_refused(self):
        footage_registry.register(self.clip, "unclassified")
        ok, reason, _ = footage_registry.check(self.clip)
        self.assertFalse(ok)
        self.assertIn("unclassified", reason)

    def test_require_allowed_raises(self):
        with self.assertRaises(footage_registry.RightsError):
            footage_registry.require_allowed(self.clip)


class SfxTests(unittest.TestCase):
    def test_audit_runs(self):
        state = sfx_registry.audit()
        self.assertIn("unverified", state)
        if state["files"]:
            self.assertTrue(state["unverified"], "audit should flag unverified audio by default")

    def test_verified_names_is_a_set(self):
        self.assertIsInstance(sfx_registry.verified_names(), set)


class CutPlannerTests(unittest.TestCase):
    def test_prettify(self):
        self.assertEqual(one_shoot_cuts.prettify("goa-beach_look2"), "GOA BEACH LOOK 2")

    def test_segments_do_not_overlap(self):
        segs = one_shoot_cuts.plan_segments(60.0, 3, 22.0, 6.0)
        self.assertEqual(len(segs), 3)
        for (s1, l1), (s2, _l2) in zip(segs, segs[1:]):
            self.assertLessEqual(s1 + l1, s2 + 0.001)

    def test_short_clip_skipped(self):
        self.assertEqual(one_shoot_cuts.plan_segments(3.0, 3, 22.0, 6.0), [])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not available")
class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.src = Path(cls.tmp.name) / "goa-look2.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=size=640x480:rate=25:duration=3",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
             "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(cls.src)],
            check=True, capture_output=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _dims(self, path):
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True,
        ).stdout.strip()
        return tuple(int(x) for x in out.split(","))

    def test_crop_and_blur_render_1080x1920(self):
        hook = one_shoot_cuts.make_hook_png("GOA LOOK 2", Path(self.tmp.name) / "h.png")
        for style in ("crop", "blur"):
            out = Path(self.tmp.name) / f"out_{style}.mp4"
            one_shoot_cuts.render_cut(self.src, 0.5, 1.5, hook, out, style)
            self.assertEqual(self._dims(out), (1080, 1920), style)


class AnalyticsTests(unittest.TestCase):
    def test_live_ids_from_real_queue(self):
        ids = yt_analytics.live_video_ids("gta6_central")
        self.assertIsInstance(ids, list)
        self.assertEqual(len(ids), len(set(ids)), "ids must be unique")


class PreflightTests(unittest.TestCase):
    def test_run_checks_returns_flat_rows(self):
        # Guards the dict-vs-list join in run_checks(), which no other test touched.
        rows = preflight.run_checks()
        self.assertGreater(len(rows), 5)
        for row in rows:
            self.assertIsInstance(row, dict)
            self.assertIn("check", row)
            self.assertIn(row["status"], (preflight.PASS, preflight.FAIL, preflight.UNKNOWN))

    def test_queues_check_runs(self):
        rows = preflight.check_queues()
        self.assertTrue(rows)
        for row in rows:
            self.assertIn(row["status"], (preflight.PASS, preflight.FAIL, preflight.UNKNOWN))
            self.assertTrue(row["detail"])

    def test_render_text(self):
        text = preflight.render_text([{"check": "x", "status": preflight.FAIL, "detail": "boom"}])
        self.assertIn("FAIL", text)
        self.assertIn("boom", text)

    def test_stale_hub_is_detected(self):
        """A hub started before the file changed must FAIL."""
        with tempfile.TemporaryDirectory() as td:
            hub = Path(td) / "channel_hub_web.py"
            hub.write_text("# hub", encoding="utf-8")
            changed_at = datetime.fromtimestamp(hub.stat().st_mtime, tz=timezone.utc)

            orig = (preflight.HUB_FILE, preflight._listener_pid, preflight._process_start)
            preflight.HUB_FILE = hub
            preflight._listener_pid = lambda port: 4242
            preflight._process_start = lambda pid: changed_at - timedelta(minutes=30)
            try:
                stale = preflight.check_hub()
                preflight._process_start = lambda pid: changed_at + timedelta(minutes=30)
                fresh = preflight.check_hub()
            finally:
                preflight.HUB_FILE, preflight._listener_pid, preflight._process_start = orig

            self.assertEqual(stale["status"], preflight.FAIL)
            self.assertIn("stale code", stale["detail"])
            self.assertEqual(fresh["status"], preflight.PASS)

    def test_dead_gta6_items_are_flagged(self):
        summary = publish_ledger.channel_summary("gta6_central")
        self.assertTrue(summary["published_with_gaps"], "expected live items missing platforms")


if __name__ == "__main__":
    unittest.main(verbosity=2)
