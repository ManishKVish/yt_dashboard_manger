"""Phase 0 regression tests for the publishing contract.

These tests are read-only and offline. They test pure functions of publish_ledger
and the real platform_targets.json. They never call an API and never write a queue.

Run:  python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import publish_ledger as L  # noqa: E402


def item(**kw):
    base = {
        "id": "t1",
        "channel": "gta6_central",          # targets: youtube + facebook
        "status": "SCHEDULED",
        "live_urls": {},
        "is_image_only": False,
    }
    base.update(kw)
    return base


class TargetsTest(unittest.TestCase):
    def test_t11_channel_targets_from_real_config(self):
        self.assertEqual(L.channel_targets("gta6_central"), ("youtube", "facebook"))
        self.assertEqual(L.channel_targets("mansi_wanders"), ("youtube", "instagram"))

    def test_t1_image_only_skips_video_platforms(self):
        ch = {"tinytunes": ("youtube", "facebook")}
        self.assertEqual(L.channel_targets("tinytunes"), ch["tinytunes"])
        it = item(channel="tinytunes", is_image_only=True)
        self.assertEqual(L.targets_for(it), ("facebook",))
        self.assertEqual(L.missing_platforms(it), ["facebook"])


class FlagsTest(unittest.TestCase):
    def test_t2_missing_platforms(self):
        it = item(channel="sharper_daily",
                  live_urls={"youtube": {"id": "x", "url": "u"}})
        self.assertEqual(L.missing_platforms(it), ["facebook", "instagram"])

    def test_t3_flags_never_retry_a_live_platform(self):
        it = item(channel="sharper_daily",
                  live_urls={"youtube": {"id": "x", "url": "u"},
                             "facebook": {"id": "y", "url": "v"}})
        flags = L.platform_flags(it)
        self.assertFalse(flags["youtube"])
        self.assertFalse(flags["facebook"])
        self.assertTrue(flags["instagram"])
        self.assertFalse(flags["telegram"])


class StatusTest(unittest.TestCase):
    def test_t4_finalize(self):
        none_live = item()
        self.assertEqual(L.finalize(none_live), "SCHEDULED")

        some_live = item(live_urls={"youtube": {"id": "x", "url": "u"}})
        self.assertEqual(L.finalize(some_live), "PARTIAL")
        self.assertEqual(some_live["platform_gaps"], ["facebook"])

        all_live = item(live_urls={"youtube": {"id": "x", "url": "u"},
                                   "facebook": {"id": "y", "url": "v"}})
        self.assertEqual(L.finalize(all_live), "PUBLISHED")
        self.assertEqual(all_live["platform_gaps"], [])

    def test_t5_operator_states_survive_finalize(self):
        for state in ("WONT_POST", "NEEDS_RENDER"):
            it = item(status=state)
            self.assertEqual(L.finalize(it), state)


class FailureTest(unittest.TestCase):
    def test_t6_success_clears_a_failure_record(self):
        it = item()
        L.record_attempt(it, {"facebook": None}, {"youtube": False, "facebook": True},
                         {"facebook": "HTTP 400 processing failed"})
        self.assertIn("facebook", it["publish_failures"])

        L.record_attempt(it, {"facebook": {"id": "y", "url": "v"}},
                         {"youtube": False, "facebook": True})
        # record_attempt() removes the whole key when no failure is left.
        self.assertNotIn("facebook", it.get("publish_failures") or {})

    def test_t7_two_failures_park_the_platform(self):
        it = item()
        flags = {"youtube": False, "facebook": True}
        for _ in range(L.MAX_PLATFORM_FAILURES):
            L.record_attempt(it, {}, flags, {"facebook": "invalid OAuth token"})
        record = L.last_failure(it, "facebook")
        self.assertEqual(record["count"], L.MAX_PLATFORM_FAILURES)
        self.assertIn("retry_after", record)
        self.assertIn("facebook", L.blocked_platforms(it))

    def test_t8_transient_fault_rests_hours_not_a_week(self):
        it = item()
        flags = {"youtube": False, "facebook": True}
        for _ in range(L.MAX_PLATFORM_FAILURES):
            L.record_attempt(it, {}, flags, {"facebook": "HTTP 400 processing failed"})
        record = L.last_failure(it, "facebook")
        self.assertEqual(record["cool_off_hours"], L.TRANSIENT_RETRY_HOURS)
        self.assertTrue(record.get("transient"))


class QueueTest(unittest.TestCase):
    def test_t9_dedupe_keeps_the_record_with_more_live_urls(self):
        queue = [
            {"id": "a", "live_urls": {"youtube": {"id": "1", "url": "u"}}},
            {"id": "a", "live_urls": {"youtube": {"id": "1", "url": "u"},
                                      "facebook": {"id": "2", "url": "v"}}},
            {"id": "b"},
        ]
        kept, dropped = L.dedupe_queue(queue)
        self.assertEqual([i["id"] for i in kept], ["a", "b"])
        self.assertEqual(len(dropped), 1)
        self.assertIn("facebook", kept[0]["live_urls"])

    def test_t10_close_and_reopen_follow_the_file(self):
        missing = str(Path(BASE_DIR) / "output" / "does_not_exist_phase0.mp4")
        it = item(video_path=missing)
        self.assertTrue(L.close_if_file_missing(it))
        self.assertEqual(it["status"], "WONT_POST")
        self.assertFalse(L.close_if_file_missing(it))       # already closed

        # A present file reopens it; use this test file itself as a stand-in file.
        it2 = item(video_path=str(Path(__file__).resolve()), status="WONT_POST")
        changed, reason = L.reopen_if_file_present(it2)
        self.assertTrue(changed, reason)
        self.assertEqual(it2["status"], "SCHEDULED")


if __name__ == "__main__":
    unittest.main()
