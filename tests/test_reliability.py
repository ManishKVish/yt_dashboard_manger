"""Tests for the reliability layer. Offline, no API, no upload.

Each test names the promise it keeps, so a failure points at a rule:
    a missing channel cannot borrow a credential
    one platform fails and the others still publish
    a permanent fault does not retry for ever
    a lost publish answer never auto-retries
    a restart keeps the job state

Run:  python -m unittest discover -s tests -v
"""

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from reliability import classify as C  # noqa: E402
from reliability import credentials, db, gate, jobs, media, notify, preflight, watchdog  # noqa: E402

CHANNEL = "sharper_daily"
PAGE = "1436885516178307"
IG = "17841400000000001"
TOKEN = "EAAB-fake-token-for-tests"

PUB_SCOPES = ["pages_manage_posts", "instagram_content_publish",
              "pages_show_list", "business_management"]


def make_channel(root: Path, channel: str = CHANNEL, token: str = TOKEN,
                 page: str = PAGE, ig: str = IG) -> Path:
    folder = root / "channels" / channel
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    if token:
        lines.append(f"META_ACCESS_TOKEN={token}")
    if page:
        lines.append(f"FACEBOOK_PAGE_ID={page}")
    if ig:
        lines.append(f"INSTAGRAM_ACCOUNT_ID={ig}")
    (folder / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return folder


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db_file = self.root / "reliability.db"
        db.initialize(self.db_file)
        self.addCleanup(self.tmp.cleanup)

    def conn(self):
        return db.connect(self.db_file)

    def new_job(self, content="video_a", platform="youtube", channel=CHANNEL, **kw):
        with db.open_db(self.db_file) as conn:
            return jobs.create_job(conn, content, channel, platform, **kw)


class SchemaTest(Base):
    def test_every_table_is_created(self):
        names = db.table_names(self.db_file)
        expected = ("publishing_jobs", "publishing_attempts", "platform_credentials",
                    "permission_checks", "media_validation", "platform_posts",
                    "recovery_events", "notification_log")
        for table in expected:
            self.assertIn(table, names)
        self.assertEqual(db.schema_version(self.db_file), db.SCHEMA_VERSION)

    def test_initialize_twice_is_safe(self):
        db.initialize(self.db_file)
        db.initialize(self.db_file)
        self.assertEqual(db.schema_version(self.db_file), db.SCHEMA_VERSION)


class ClassifyTest(unittest.TestCase):
    def test_youtube_invalid_grant_needs_a_login(self):
        v = C.classify("youtube", "('invalid_grant: Token has been expired or revoked.')")
        self.assertEqual(v.kind, C.AUTH)
        self.assertEqual(v.status, C.AUTH_REQUIRED)
        self.assertFalse(v.retryable)

    def test_youtube_quota_is_temporary(self):
        v = C.classify("youtube", "quotaExceeded: The request cannot be completed")
        self.assertEqual(v.kind, C.TEMPORARY)
        self.assertTrue(v.retryable)

    def test_meta_190_is_auth(self):
        v = C.classify("facebook", "Error validating access token", code=190)
        self.assertEqual(v.status, C.AUTH_REQUIRED)

    def test_meta_200_is_permission(self):
        v = C.classify("facebook", "(#200) The user has not authorized the app", code=200)
        self.assertEqual(v.status, C.PERMISSION_REQUIRED)

    def test_instagram_400_processing_failure_is_recoverable(self):
        v = C.classify("instagram", "HTTP 400: code 9004 | ProcessingFailedError "
                                    "| data: {'retriable': false}")
        self.assertEqual(v.kind, C.TEMPORARY)
        self.assertTrue(v.retryable)

    def test_instagram_9007_after_a_dead_container(self):
        v = C.classify("instagram", "Media ID is not available", code=9007, subcode=2207027)
        self.assertEqual(v.kind, C.TEMPORARY)

    def test_lost_publish_answer_never_retries(self):
        v = C.classify("instagram", "HTTPSConnectionPool: Read timed out", operation="publish")
        self.assertEqual(v.status, C.UNKNOWN_OUTCOME)
        self.assertFalse(v.retryable)

    def test_explicit_unknown_outcome_wins(self):
        v = C.classify("youtube", "HTTP 503", outcome_unknown=True)
        self.assertEqual(v.status, C.UNKNOWN_OUTCOME)

    def test_unknown_error_on_a_publish_call_is_unsafe_to_retry(self):
        v = C.classify("facebook", "something new")
        self.assertEqual(v.status, C.UNKNOWN_OUTCOME)

    def test_backoff_is_0_30_120_600(self):
        class NoJitter:
            @staticmethod
            def uniform(a, b):
                return 0

        got = [C.backoff_delay(n, rng=NoJitter) for n in (1, 2, 3, 4, 5)]
        self.assertEqual(got, [0, 30, 120, 600, 600])

    def test_attempt_budget_stops_the_clock(self):
        v = C.classify("youtube", "HTTP 503")
        self.assertTrue(C.can_retry(v, 3, 4))
        self.assertFalse(C.can_retry(v, 4, 4))
        self.assertFalse(C.can_retry(C.classify("youtube", "invalid_grant"), 1, 4))


class JobTest(Base):
    def test_create_is_idempotent(self):
        first = self.new_job()
        second = self.new_job()
        self.assertEqual(first["job_id"], second["job_id"])
        with db.open_db(self.db_file) as conn:
            self.assertEqual(len(jobs.jobs_for(conn, CHANNEL)), 1)

    def test_published_needs_a_platform_post_id(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            with self.assertRaises(jobs.InvalidTransition):
                jobs.transition(conn, job["job_id"], C.PUBLISHED)

    def test_confirm_marks_the_post_live(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            done = jobs.confirm(conn, job["job_id"], "abc123", "https://youtu.be/abc123")
            self.assertEqual(done["status"], C.PUBLISHED)
            rows = conn.execute("SELECT * FROM platform_posts").fetchall()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["url"], "https://youtu.be/abc123")

    def test_auth_failure_parks_and_sets_no_retry_clock(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            jobs.record_attempt(conn, job["job_id"], status="failed")
            after = jobs.fail(conn, job["job_id"], C.classify("youtube", "invalid_grant"))
            self.assertEqual(after["status"], C.AUTH_REQUIRED)
            self.assertIsNone(after["next_retry_at"])

    def test_temporary_failure_sets_a_retry_time(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            jobs.record_attempt(conn, job["job_id"], status="failed")
            after = jobs.fail(conn, job["job_id"], C.classify("youtube", "HTTP 503"))
            self.assertEqual(after["status"], C.RETRY_WAIT)
            self.assertTrue(after["next_retry_at"])

    def test_four_failures_park_for_a_human(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            after = {}
            for _ in range(4):
                jobs.record_attempt(conn, job["job_id"], status="failed")
                after = jobs.fail(conn, job["job_id"], C.classify("youtube", "HTTP 503"))
            self.assertEqual(after["status"], C.FAILED_PERMANENT)
            self.assertEqual(after["attempt_count"], 4)

    def test_restart_keeps_the_retry_count(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            jobs.record_attempt(conn, job["job_id"], status="failed")
            jobs.fail(conn, job["job_id"], C.classify("youtube", "HTTP 503"))
        # A new process, a new connection: the state comes from the file.
        with db.open_db(self.db_file) as conn:
            again = jobs.get_job(conn, job["job_id"])
            self.assertEqual(again["status"], C.RETRY_WAIT)
            self.assertEqual(again["attempt_count"], 1)

    def test_unknown_outcome_waits_and_does_not_retry(self):
        job = self.new_job(platform="instagram")
        with db.open_db(self.db_file) as conn:
            jobs.record_attempt(conn, job["job_id"], status="failed")
            after = jobs.fail(conn, job["job_id"],
                              C.classify("instagram", "read timed out"))
            self.assertEqual(after["status"], C.UNKNOWN_OUTCOME)
            self.assertIsNone(after["next_retry_at"])
            self.assertEqual([j["job_id"] for j in jobs.due_jobs(conn, "2999-01-01T00:00:00Z")],
                             [])


class CredentialsTest(Base):
    def test_a_missing_channel_is_refused(self):
        with self.assertRaises(credentials.MissingCredentials):
            credentials.require_channel("")
        with self.assertRaises(credentials.MissingCredentials):
            credentials.require_channel("not_a_channel")

    def test_a_missing_file_is_refused(self):
        with self.assertRaises(credentials.MissingCredentials):
            credentials.load(CHANNEL, channels_dir=self.root / "channels")

    def test_the_root_env_is_never_used(self):
        (self.root / ".env").write_text(f"META_ACCESS_TOKEN={TOKEN}\nFACEBOOK_PAGE_ID={PAGE}\n",
                                        encoding="utf-8")
        make_channel(self.root, token="", page="", ig="")
        creds = credentials.load(CHANNEL, channels_dir=self.root / "channels")
        self.assertEqual(creds.meta_token, "")
        self.assertFalse(creds.has_meta)
        with self.assertRaises(credentials.MissingCredentials):
            credentials.for_platform(CHANNEL, "facebook", channels_dir=self.root / "channels")

    def test_an_instagram_job_needs_an_instagram_account(self):
        make_channel(self.root, ig="")
        with self.assertRaises(credentials.MissingCredentials):
            credentials.for_platform(CHANNEL, "instagram", channels_dir=self.root / "channels")

    def test_permission_gap_is_named(self):
        missing = credentials.missing_scopes(["pages_manage_posts"], "instagram_reel")
        self.assertEqual(missing, ["instagram_content_publish"])
        self.assertTrue(credentials.is_publishing("instagram_reel"))
        self.assertFalse(credentials.is_publishing("facebook_insights"))


class GateTest(Base):
    def setUp(self):
        super().setUp()
        make_channel(self.root)
        self._env = mock.patch.dict(os.environ, {"RELIABILITY_MODE": "off"})
        self._env.start()
        self.addCleanup(self._env.stop)
        self.chan = str(self.root / "channels")

    def record(self, results, errors=None, platforms=None):
        with db.open_db(self.db_file) as conn:
            with mock.patch.object(credentials, "CHANNELS_DIR", Path(self.chan)):
                return gate.record_publish(CHANNEL, results, errors=errors,
                                           platforms=platforms or {"youtube": True,
                                                                   "facebook": True},
                                           content_id="video_a", conn=conn)

    def test_off_mode_writes_nothing(self):
        self.assertEqual(self.record({"youtube": {"id": "y1"}}), {})
        with db.open_db(self.db_file) as conn:
            self.assertEqual(jobs.jobs_for(conn), [])

    def test_shadow_records_and_keeps_the_success(self):
        os.environ["RELIABILITY_MODE"] = "shadow"
        out = self.record({"youtube": {"id": "y1", "url": "u"},
                           "facebook": None},
                          errors={"facebook": "(#200) permission missing"})
        self.assertEqual(out["youtube"]["status"], C.PUBLISHED)
        self.assertEqual(out["facebook"]["status"], C.PERMISSION_REQUIRED)
        self.assertEqual(out["youtube"]["platform_post_id"], "y1")

    def test_one_failure_does_not_touch_another_platform(self):
        os.environ["RELIABILITY_MODE"] = "shadow"
        out = self.record({"youtube": {"id": "y1"}, "facebook": {"id": "f1"}},
                          errors={"instagram": "HTTP 400 processing failed"},
                          platforms={"youtube": True, "facebook": True,
                                     "instagram": True, "telegram": False})
        self.assertEqual(out["youtube"]["status"], C.PUBLISHED)
        self.assertEqual(out["facebook"]["status"], C.PUBLISHED)
        self.assertEqual(out["instagram"]["status"], C.RETRY_WAIT)

    def test_a_missing_channel_records_nothing(self):
        os.environ["RELIABILITY_MODE"] = "shadow"
        with db.open_db(self.db_file) as conn:
            self.assertEqual(gate.record_publish("", {"youtube": {"id": "y"}}, conn=conn), {})

    def test_shadow_never_blocks_a_platform(self):
        os.environ["RELIABILITY_MODE"] = "shadow"
        self.record({}, errors={"facebook": "Error validating access token (190)"},
                    platforms={"facebook": True})
        with db.open_db(self.db_file) as conn:
            self.assertEqual(gate.blocked_platforms(CHANNEL, {"facebook": True}, conn=conn), {})

    def test_enforce_holds_the_platform_that_needs_a_login(self):
        os.environ["RELIABILITY_MODE"] = "shadow"
        self.record({}, errors={"facebook": "Error validating access token (190)"},
                    platforms={"facebook": True})
        os.environ["RELIABILITY_MODE"] = "enforce"
        with db.open_db(self.db_file) as conn:
            blocked = gate.blocked_platforms(CHANNEL, {"facebook": True, "youtube": True},
                                             conn=conn)
        self.assertIn("facebook", blocked)
        self.assertNotIn("youtube", blocked)

    def test_meta_is_refused_when_the_run_names_no_channel(self):
        blocked = gate.meta_without_channel("", False, {"facebook": True,
                                                        "instagram": True})
        self.assertEqual(sorted(blocked), ["facebook", "instagram"])
        self.assertIn("named account", blocked["facebook"])

    def test_a_channel_folder_or_an_explicit_channel_allows_meta(self):
        self.assertEqual(gate.meta_without_channel("gta6_central", False,
                                                   {"facebook": True}), {})
        self.assertEqual(gate.meta_without_channel("", True, {"instagram": True}), {})
        self.assertEqual(gate.meta_without_channel("", False, {"youtube": True}), {})

    def test_no_token_reaches_the_database(self):
        os.environ["RELIABILITY_MODE"] = "shadow"
        self.record({"youtube": {"id": "y1"}, "facebook": None},
                    errors={"facebook": "HTTP 400 bad request"})
        raw = self.db_file.read_bytes()
        self.assertNotIn(TOKEN.encode(), raw)


class WatchdogTest(Base):
    def test_a_due_job_goes_back_to_pending(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            jobs.record_attempt(conn, job["job_id"], status="failed")
            jobs.fail(conn, job["job_id"], C.classify("youtube", "HTTP 503"))
            result = watchdog.tick(conn, now="2999-01-01T00:00:00Z", dry_run=False)
            self.assertEqual(result["promoted"], 1)
            self.assertEqual(jobs.get_job(conn, job["job_id"])["status"], C.PENDING)

    def test_a_dry_run_changes_no_status(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            jobs.record_attempt(conn, job["job_id"], status="failed")
            jobs.fail(conn, job["job_id"], C.classify("youtube", "HTTP 503"))
            watchdog.tick(conn, now="2999-01-01T00:00:00Z", dry_run=True)
            self.assertEqual(jobs.get_job(conn, job["job_id"])["status"], C.RETRY_WAIT)

    def test_a_stuck_upload_becomes_unknown(self):
        job = self.new_job(platform="instagram")
        with db.open_db(self.db_file) as conn:
            jobs.transition(conn, job["job_id"], C.UPLOADING)
            conn.execute("UPDATE publishing_jobs SET updated_at='2020-01-01T00:00:00Z' "
                         "WHERE job_id=?", (job["job_id"],))
            result = watchdog.tick(conn, dry_run=False)
            self.assertEqual(result["unknown"], 1)
            self.assertEqual(jobs.get_job(conn, job["job_id"])["status"],
                             C.UNKNOWN_OUTCOME)


class NotifyTest(Base):
    def test_a_partial_run_reads_as_one_grouped_alert(self):
        text = notify.run_report("gta6_central", [
            {"platform": "youtube", "status": C.PUBLISHED},
            {"platform": "facebook", "status": C.PUBLISHED},
            {"platform": "instagram", "status": C.FAILED_PERMANENT,
             "last_error_message": "the Reels processor failed on this file"},
        ])
        self.assertIn("PARTIAL SUCCESS", text)
        self.assertIn("Instagram - Failed", text)
        self.assertIn("What to do:", text)

    def test_the_same_alert_is_sent_once(self):
        with db.open_db(self.db_file) as conn:
            self.assertTrue(notify.first_time(conn, "k1", "gta6_central", "run", "text"))
            self.assertFalse(notify.first_time(conn, "k1", "gta6_central", "run", "text"))

    def test_daily_summary_counts_states(self):
        job = self.new_job()
        with db.open_db(self.db_file) as conn:
            jobs.record_attempt(conn, job["job_id"], status="failed")
            jobs.fail(conn, job["job_id"], C.classify("youtube", "invalid_grant"))
            text = notify.daily_summary(conn)
        self.assertIn(CHANNEL, text)
        self.assertIn("human 1", text)

    def test_dry_run_sends_nothing(self):
        self.assertIn("dry run", notify.send("hello", dry_run=True))


class MediaTest(Base):
    def test_a_missing_file_is_refused(self):
        result = media.validate(self.root / "not_there.mp4")
        self.assertFalse(result["ok"])
        self.assertTrue(any("no readable file" in p for p in result["problems"]))

    def test_a_file_no_decoder_reads_is_refused(self):
        junk = self.root / "junk.mp4"
        junk.write_bytes(b"0" * 40_000)
        result = media.validate(junk)
        self.assertFalse(result["ok"])
        self.assertTrue(any("not a valid video" in p for p in result["problems"]))

    def test_a_file_is_hashed_and_measured(self):
        target = self.root / "small.mp4"
        target.write_bytes(b"abc" * 1000)
        row = media.facts(target)
        self.assertEqual(row["size_bytes"], 3000)
        self.assertEqual(len(row["sha256"]), 64)

    def test_the_control_recipe_is_h264_aac_and_faststart(self):
        recipe = media.control_recipe()
        for part in ("libx264", "yuv420p", "aac", "+faststart", "1080x1920"):
            self.assertIn(part, recipe)


class FakeClient:
    """A Graph stand-in. No network, no token, no post."""

    def __init__(self, data=None, page=PAGE, ig=IG, fail=False):
        self.data = data or {}
        self.page, self.ig, self.fail = page, ig, fail
        self.calls = []

    def get(self, url, params, timeout=15):
        self.calls.append(url)
        if self.fail:
            raise RuntimeError("network is down")
        if url.endswith("/debug_token"):
            return {"data": self.data}
        if self.page and url.endswith("/" + str(self.page)):
            return {"id": self.page, "name": "Test Page"}
        if self.ig and url.endswith("/" + str(self.ig)):
            return {"id": self.ig, "username": "sharper"}
        return {"error": {"message": "not found"}}


class PreflightTest(Base):
    def setUp(self):
        super().setUp()
        self.folder = make_channel(self.root)
        self.channels = self.root / "channels"
        self.good = {"is_valid": True, "type": "PAGE", "profile_id": PAGE,
                     "scopes": list(PUB_SCOPES)}

    def run_check(self, operation, client):
        return preflight.check(CHANNEL, operation, client=client,
                               channels_dir=self.channels)

    def test_a_ready_instagram_account_passes(self):
        result = self.run_check("instagram_reel", FakeClient(self.good))
        self.assertEqual(result["status"], preflight.PASS, result)

    def test_a_valid_token_without_the_publish_right_fails(self):
        data = dict(self.good, scopes=["instagram_manage_insights"])
        result = self.run_check("instagram_reel", FakeClient(data))
        self.assertEqual(result["status"], preflight.FAIL)
        self.assertTrue(result["blocks_publishing"])

    def test_a_missing_insights_right_is_reported_but_does_not_block(self):
        result = self.run_check("facebook_insights", FakeClient(self.good))
        self.assertEqual(result["status"], preflight.FAIL)
        self.assertFalse(result["blocks_publishing"])

    def test_a_dead_token_is_named(self):
        result = self.run_check("facebook_reel", FakeClient({"is_valid": False}))
        self.assertEqual(result["status"], preflight.FAIL)
        self.assertTrue(any("not valid" in row["detail"] for row in result["checks"]))

    def test_a_token_for_another_page_is_refused(self):
        data = dict(self.good, profile_id="999999")
        result = self.run_check("facebook_reel", FakeClient(data))
        self.assertEqual(result["status"], preflight.FAIL)
        self.assertTrue(any(row["check"] == "3 account" and row["status"] == preflight.FAIL
                            for row in result["checks"]))

    def test_no_answer_is_unknown_and_does_not_claim_a_dead_token(self):
        result = self.run_check("facebook_reel", FakeClient(fail=True))
        self.assertEqual(result["status"], preflight.UNKNOWN)
        self.assertFalse(any(row["status"] == preflight.FAIL for row in result["checks"]))

    def test_youtube_without_a_file_fails_before_any_upload(self):
        result = self.run_check("youtube_upload", FakeClient(self.good))
        self.assertEqual(result["status"], preflight.FAIL)
        self.assertTrue(result["blocks_publishing"])

    def test_the_matrix_separates_publishing_from_insights(self):
        matrix = preflight.matrix()
        self.assertTrue(matrix["instagram_reel"]["blocks_publishing"])
        self.assertFalse(matrix["instagram_insights"]["blocks_publishing"])

    def test_auth_required_can_retry_directly_to_uploading(self):
        self.assertIn(C.UPLOADING, jobs.ALLOWED[C.AUTH_REQUIRED])
        self.assertIn(C.UPLOADING, jobs.ALLOWED[C.PERMISSION_REQUIRED])


if __name__ == "__main__":
    unittest.main()
