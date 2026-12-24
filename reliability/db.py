#!/usr/bin/env python3
"""reliability.db - one small SQLite file that holds the publish record.

Why a database
--------------
The queue files say what is live for a video. They do not say what happened to
one upload attempt, why it failed, or when a retry is allowed. That history was
lost: a 9007 error hid the 400 error that caused it, and a YouTube error was
printed and then dropped.

Eight tables. Times are UTC text. No token, no secret and no password is ever
stored. A credential row keeps a short hash of the account and its health only.

Usage
  python -m reliability init
  from reliability import db; db.initialize()
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB = BASE_DIR / "state" / "reliability.db"
SCHEMA_VERSION = 1

TABLES = (
    "schema_migrations",
    "publishing_jobs",
    "publishing_attempts",
    "platform_credentials",
    "permission_checks",
    "media_validation",
    "platform_posts",
    "recovery_events",
    "notification_log",
)

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS schema_migrations (
        version    INTEGER PRIMARY KEY,
        applied_at TEXT NOT NULL
    )""",
    # One row per content, channel and platform. The unique key is the guard that
    # stops a retry, a restart or a second scheduler from making a second job.
    """CREATE TABLE IF NOT EXISTS publishing_jobs (
        job_id             TEXT PRIMARY KEY,
        content_id         TEXT NOT NULL,
        channel            TEXT NOT NULL,
        platform           TEXT NOT NULL,
        status             TEXT NOT NULL,
        attempt_count      INTEGER NOT NULL DEFAULT 0,
        max_attempts       INTEGER NOT NULL DEFAULT 4,
        next_retry_at      TEXT,
        last_error_code    TEXT,
        last_error_message TEXT,
        platform_post_id   TEXT,
        idempotency_key    TEXT NOT NULL UNIQUE,
        created_at         TEXT NOT NULL,
        updated_at         TEXT NOT NULL,
        expires_at         TEXT,
        UNIQUE (content_id, channel, platform)
    )""",
    # One row per upload or retry try. The full error body is kept here, so a
    # later 9007 cannot hide the 400 that came before it.
    """CREATE TABLE IF NOT EXISTS publishing_attempts (
        attempt_id      INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id          TEXT NOT NULL REFERENCES publishing_jobs(job_id) ON DELETE CASCADE,
        attempt_no      INTEGER NOT NULL,
        started_at      TEXT NOT NULL,
        ended_at        TEXT,
        status          TEXT,
        http_status     INTEGER,
        error_category  TEXT,
        error_code      TEXT,
        error_subcode   TEXT,
        error_type      TEXT,
        message         TEXT,
        response_body   TEXT,
        fbtrace_id      TEXT,
        container_id    TEXT,
        idempotency_key TEXT
    )""",
    # Health only. token_fingerprint is a short hash, never the token.
    """CREATE TABLE IF NOT EXISTS platform_credentials (
        cred_id           INTEGER PRIMARY KEY AUTOINCREMENT,
        channel           TEXT NOT NULL,
        platform          TEXT NOT NULL,
        account_id        TEXT,
        token_fingerprint TEXT,
        status            TEXT,
        scopes            TEXT,
        expires_at        TEXT,
        last_checked_at   TEXT,
        last_ok_at        TEXT,
        last_error        TEXT,
        UNIQUE (channel, platform)
    )""",
    """CREATE TABLE IF NOT EXISTS permission_checks (
        check_id            INTEGER PRIMARY KEY AUTOINCREMENT,
        channel             TEXT NOT NULL,
        platform            TEXT NOT NULL,
        operation           TEXT NOT NULL,
        required_permission TEXT,
        status              TEXT NOT NULL,
        detail              TEXT,
        checked_at          TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS media_validation (
        validation_id INTEGER PRIMARY KEY AUTOINCREMENT,
        content_id    TEXT,
        path          TEXT,
        sha256        TEXT,
        size_bytes    INTEGER,
        duration_s    REAL,
        width         INTEGER,
        height        INTEGER,
        fps           REAL,
        video_codec   TEXT,
        pix_fmt       TEXT,
        audio_codec   TEXT,
        valid         INTEGER,
        reason        TEXT,
        checked_at    TEXT NOT NULL,
        UNIQUE (content_id, sha256)
    )""",
    # A post is recorded here only after the platform confirms it, or after a
    # read-back finds it. This is what makes PUBLISHED mean "live", not "sent".
    """CREATE TABLE IF NOT EXISTS platform_posts (
        post_row_id      INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id           TEXT NOT NULL REFERENCES publishing_jobs(job_id) ON DELETE CASCADE,
        platform         TEXT NOT NULL,
        platform_post_id TEXT NOT NULL,
        url              TEXT,
        confirmed_at     TEXT NOT NULL,
        UNIQUE (platform, platform_post_id)
    )""",
    """CREATE TABLE IF NOT EXISTS recovery_events (
        event_id   INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id     TEXT,
        action     TEXT NOT NULL,
        outcome    TEXT,
        detail     TEXT,
        created_at TEXT NOT NULL
    )""",
    # A notification is sent once. The key is a hash of the facts, so ten runs
    # with the same fault make one alert, not ten.
    """CREATE TABLE IF NOT EXISTS notification_log (
        notif_id  INTEGER PRIMARY KEY AUTOINCREMENT,
        notif_key TEXT NOT NULL UNIQUE,
        channel   TEXT,
        kind      TEXT,
        sent_at   TEXT NOT NULL,
        text_hash TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS idx_jobs_status ON publishing_jobs(status, next_retry_at)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_channel ON publishing_jobs(channel, platform, status)",
    "CREATE INDEX IF NOT EXISTS idx_attempts_job ON publishing_attempts(job_id, attempt_no)",
    "CREATE INDEX IF NOT EXISTS idx_permission_channel ON permission_checks(channel, operation, checked_at)",
)


def utcnow() -> str:
    """Now, in the shape every other file in this project uses."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def db_path(path=None) -> Path:
    """Explicit path, then RELIABILITY_DB, then state/reliability.db."""
    if path:
        return Path(path)
    raw = (os.getenv("RELIABILITY_DB") or "").strip()
    return Path(raw) if raw else DEFAULT_DB


def connect(path=None) -> sqlite3.Connection:
    """One connection with foreign keys on and rows you can read by name."""
    target = db_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


@contextmanager
def open_db(path=None):
    """Read or write inside one transaction. Closes the file on the way out."""
    conn = connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        conn.close()


def initialize(path=None) -> Path:
    """Create every table and record the schema version. Safe to run again."""
    conn = connect(path)
    try:
        for statement in _SCHEMA:
            conn.execute(statement)
        row = conn.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
        current = int(row["v"] or 0) if row else 0
        if current < SCHEMA_VERSION:
            conn.execute(
                "INSERT OR REPLACE INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (SCHEMA_VERSION, utcnow()),
            )
        return db_path(path)
    finally:
        conn.close()


def schema_version(path=None) -> int:
    conn = connect(path)
    try:
        row = conn.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
        return int(row["v"] or 0) if row else 0
    except sqlite3.Error:
        return 0
    finally:
        conn.close()


def table_names(path=None) -> list:
    conn = connect(path)
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        return [r["name"] for r in rows if not r["name"].startswith("sqlite_")]
    finally:
        conn.close()
