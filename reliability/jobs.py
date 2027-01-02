#!/usr/bin/env python3
"""reliability.jobs - one job per content, channel and platform.

The old record kept a platform result on the queue item. That is why one
Facebook success was invisible: the item had one status for all platforms, and
a retry worked from "what is missing", not from "what happened".

A job here is a small row that moves through named states. A failed platform
stops its own job. The other jobs do not see it.

    PENDING -> PREFLIGHT -> UPLOADING -> PROCESSING -> PUBLISHED
                    |            |            |
                    +--> RETRY_WAIT / AUTH_REQUIRED / PERMISSION_REQUIRED
                         / FAILED_PERMANENT / UNKNOWN_OUTCOME

PUBLISHED needs a platform post id. Nothing else sets it.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta, timezone

from . import classify as C
from .db import utcnow

ALLOWED = {
    C.PENDING: (C.PREFLIGHT, C.UPLOADING, C.RETRY_WAIT, C.AUTH_REQUIRED,
                C.PERMISSION_REQUIRED, C.FAILED_PERMANENT, C.UNKNOWN_OUTCOME),
    C.PREFLIGHT: (C.UPLOADING, C.RETRY_WAIT, C.AUTH_REQUIRED, C.PERMISSION_REQUIRED,
                  C.FAILED_PERMANENT, C.UNKNOWN_OUTCOME),
    C.UPLOADING: (C.PROCESSING, C.PUBLISHED, C.RETRY_WAIT, C.AUTH_REQUIRED,
                  C.PERMISSION_REQUIRED, C.FAILED_PERMANENT, C.UNKNOWN_OUTCOME),
    C.PROCESSING: (C.PUBLISHED, C.RETRY_WAIT, C.AUTH_REQUIRED, C.PERMISSION_REQUIRED,
                   C.FAILED_PERMANENT, C.UNKNOWN_OUTCOME),
    C.RETRY_WAIT: (C.PENDING, C.PREFLIGHT, C.UPLOADING, C.AUTH_REQUIRED, C.PERMISSION_REQUIRED,
                   C.FAILED_PERMANENT, C.UNKNOWN_OUTCOME),
    # Only a read-back or a human can leave this state.
    C.UNKNOWN_OUTCOME: (C.PUBLISHED, C.FAILED_PERMANENT, C.RETRY_WAIT),
    C.AUTH_REQUIRED: (C.PENDING, C.PREFLIGHT, C.UPLOADING, C.FAILED_PERMANENT),
    C.PERMISSION_REQUIRED: (C.PENDING, C.PREFLIGHT, C.UPLOADING, C.FAILED_PERMANENT),
    C.PUBLISHED: (),
    C.FAILED_PERMANENT: (C.PENDING,),
}

PLATFORMS = ("youtube", "facebook", "instagram", "telegram")


class InvalidTransition(ValueError):
    """Raised when a state change would hide a publish result."""


def _parse(value):
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def idempotency_key(content_id: str, channel: str, platform: str) -> str:
    """The same content on the same account is one job, whatever the caller does."""
    raw = f"{content_id}|{channel}|{platform}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def create_job(conn, content_id: str, channel: str, platform: str,
               max_attempts: int = C.MAX_ATTEMPTS,
               lifetime_hours: int = C.MAX_JOB_HOURS) -> dict:
    """Make the job, or return the one that already exists.

    The unique key on (content_id, channel, platform) does the work, so a
    restart, a second scheduler or a double click cannot make two jobs.
    """
    from .credentials import require_channel

    channel = require_channel(channel)
    if not content_id:
        raise ValueError("content_id is required")
    if platform not in PLATFORMS:
        raise ValueError(f"unknown platform {platform!r}")
    key = idempotency_key(content_id, channel, platform)
    now = utcnow()
    expires = (datetime.now(timezone.utc)
               + timedelta(hours=lifetime_hours)).isoformat(timespec="seconds").replace("+00:00", "Z")
    conn.execute(
        """INSERT OR IGNORE INTO publishing_jobs
           (job_id, content_id, channel, platform, status, attempt_count, max_attempts,
            next_retry_at, idempotency_key, created_at, updated_at, expires_at)
           VALUES (?,?,?,?,?,0,?,NULL,?,?,?,?)""",
        (str(uuid.uuid4()), content_id, channel, platform, C.PENDING,
         int(max_attempts), key, now, now, expires),
    )
    return get_job_by_key(conn, key)


def _row_to_job(row) -> dict:
    return dict(row) if row is not None else {}


def get_job(conn, job_id: str) -> dict:
    row = conn.execute("SELECT * FROM publishing_jobs WHERE job_id = ?", (job_id,)).fetchone()
    return _row_to_job(row)


def get_job_by_key(conn, key: str) -> dict:
    row = conn.execute("SELECT * FROM publishing_jobs WHERE idempotency_key = ?",
                       (key,)).fetchone()
    return _row_to_job(row)


def find_job(conn, content_id: str, channel: str, platform: str) -> dict:
    row = conn.execute(
        "SELECT * FROM publishing_jobs WHERE content_id=? AND channel=? AND platform=?",
        (content_id, channel, platform)).fetchone()
    return _row_to_job(row)


def jobs_for(conn, channel: str = None, status: str = None, content_id: str = None) -> list:
    sql, args = "SELECT * FROM publishing_jobs WHERE 1=1", []
    if channel:
        sql += " AND channel = ?"
        args.append(channel)
    if status:
        sql += " AND status = ?"
        args.append(status)
    if content_id:
        sql += " AND content_id = ?"
        args.append(content_id)
    sql += " ORDER BY created_at"
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def transition(conn, job_id: str, status: str, *, error_code: str = None,
               error_message: str = None, next_retry_at: str = None,
               platform_post_id: str = None, action: str = None,
               detail: str = None) -> dict:
    """Move one job. Refuses a move that would lose a publish result."""
    job = get_job(conn, job_id)
    if not job:
        raise InvalidTransition(f"no job {job_id}")
    current = job.get("status")
    if status not in C.STATES:
        raise InvalidTransition(f"unknown status {status!r}")
    if status != current and status not in ALLOWED.get(current, ()):
        raise InvalidTransition(f"{current} -> {status} is not allowed for job {job_id}")
    if status == C.PUBLISHED and not (platform_post_id or job.get("platform_post_id")):
        raise InvalidTransition("PUBLISHED needs a platform post id")
    now = utcnow()
    conn.execute(
        """UPDATE publishing_jobs SET status=?, updated_at=?,
             last_error_code=COALESCE(?, last_error_code),
             last_error_message=COALESCE(?, last_error_message),
             next_retry_at=?, platform_post_id=COALESCE(?, platform_post_id)
           WHERE job_id=?""",
        (status, now, error_code, error_message,
         next_retry_at if status == C.RETRY_WAIT else None,
         platform_post_id, job_id),
    )
    _event(conn, job_id, action or f"state:{status}", "ok", detail or "")
    return get_job(conn, job_id)


def record_attempt(conn, job_id: str, *, status: str, http_status=None,
                   verdict: C.Verdict = None, message: str = "", response_body: str = None,
                   fbtrace_id: str = None, container_id: str = None) -> int:
    """Store one try, with the full error body and nothing cut short."""
    job = get_job(conn, job_id)
    if not job:
        raise InvalidTransition(f"no job {job_id}")
    attempt_no = int(job.get("attempt_count") or 0) + 1
    now = utcnow()
    cur = conn.execute(
        """INSERT INTO publishing_attempts
           (job_id, attempt_no, started_at, ended_at, status, http_status, error_category,
            error_code, error_subcode, error_type, message, response_body, fbtrace_id,
            container_id, idempotency_key)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (job_id, attempt_no, now, now, status, http_status,
         verdict.kind if verdict else None,
         str(getattr(verdict, "code", "") or "") or None,
         None, None, message or (verdict.reason if verdict else None),
         response_body, fbtrace_id, container_id, job.get("idempotency_key")),
    )
    conn.execute("UPDATE publishing_jobs SET attempt_count=?, updated_at=? WHERE job_id=?",
                 (attempt_no, now, job_id))
    return int(cur.lastrowid)


def fail(conn, job_id: str, verdict: C.Verdict, rng=None, max_attempts: int = None) -> dict:
    """Apply the policy for one error: wait, park, or stop for good.

    A retry is scheduled only for a TEMPORARY error inside the attempt budget.
    AUTH, PERMISSION, INVALID_MEDIA and PERMANENT go to a human or to the bin:
    they never enter a retry loop. UNKNOWN_OUTCOME waits for a check.
    """
    job = get_job(conn, job_id)
    if not job:
        raise InvalidTransition(f"no job {job_id}")
    limit = int(max_attempts or job.get("max_attempts") or C.MAX_ATTEMPTS)
    attempt_no = int(job.get("attempt_count") or 0)
    status = verdict.status
    retry_at = None
    action = f"policy:{verdict.kind}"
    if verdict.retryable:
        if C.can_retry(verdict, attempt_no, limit):
            delay = C.backoff_delay(max(1, attempt_no), rng)
            retry_at = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat(
                timespec="seconds").replace("+00:00", "Z")
            action = f"retry in {delay}s"
        else:
            status = C.FAILED_PERMANENT
            action = "attempt budget used: parked for a human"
    target = status
    current = job.get("status")
    if target != current and target not in ALLOWED.get(current, ()):
        # A job already published must stay published.
        if current == C.PUBLISHED:
            return job
        target = C.FAILED_PERMANENT
    return transition(conn, job_id, target, error_code=verdict.kind,
                      error_message=verdict.reason, next_retry_at=retry_at,
                      action=action, detail=verdict.reason)


def confirm(conn, job_id: str, platform_post_id: str, url: str = None) -> dict:
    """Record a confirmed live post. The only way to reach PUBLISHED."""
    if not platform_post_id:
        raise InvalidTransition("a confirmed post needs a platform id")
    job = get_job(conn, job_id)
    if not job:
        raise InvalidTransition(f"no job {job_id}")
    if job.get("status") != C.PUBLISHED:
        # A fresh job is PENDING, and PENDING cannot jump to PUBLISHED: the
        # platform confirmed, so the job did pass the upload step.
        if C.PUBLISHED not in ALLOWED.get(job["status"], ()):
            transition(conn, job_id, C.UPLOADING, action="confirm:platform answered")
        transition(conn, job_id, C.PUBLISHED, platform_post_id=str(platform_post_id),
                   action="confirmed live", detail=url or "")
    conn.execute(
        """INSERT OR IGNORE INTO platform_posts
           (job_id, platform, platform_post_id, url, confirmed_at) VALUES (?,?,?,?,?)""",
        (job_id, job["platform"], str(platform_post_id), url or "", utcnow()),
    )
    return get_job(conn, job_id)


def due_jobs(conn, now: str = None) -> list:
    """Jobs whose wait is over. They go back to PENDING for the scheduler."""
    now = now or utcnow()
    rows = conn.execute(
        """SELECT * FROM publishing_jobs
           WHERE status=? AND (next_retry_at IS NULL OR next_retry_at <= ?)
           ORDER BY next_retry_at""", (C.RETRY_WAIT, now)).fetchall()
    return [dict(r) for r in rows]


def stuck_jobs(conn, minutes: int = 30, now: str = None) -> list:
    """Jobs that sit in a working state too long: the run died mid-upload."""
    now_dt = _parse(now) or datetime.now(timezone.utc)
    cutoff = (now_dt - timedelta(minutes=minutes)).isoformat(
        timespec="seconds").replace("+00:00", "Z")
    rows = conn.execute(
        """SELECT * FROM publishing_jobs
           WHERE status IN (?,?,?) AND updated_at <= ? ORDER BY updated_at""",
        (C.PREFLIGHT, C.UPLOADING, C.PROCESSING, cutoff)).fetchall()
    return [dict(r) for r in rows]


def expired_jobs(conn, now: str = None) -> list:
    """Jobs past their lifetime that still wait for a human."""
    now = now or utcnow()
    rows = conn.execute(
        """SELECT * FROM publishing_jobs WHERE expires_at IS NOT NULL
           AND expires_at <= ? AND status IN (?,?,?,?,?)""",
        (now, C.PENDING, C.PREFLIGHT, C.RETRY_WAIT, C.AUTH_REQUIRED,
         C.PERMISSION_REQUIRED)).fetchall()
    return [dict(r) for r in rows]


def held_for_human(conn, channel: str, platform: str) -> dict:
    """The blocking job for this content-less check: any human-waiting job."""
    row = conn.execute(
        """SELECT * FROM publishing_jobs WHERE channel=? AND platform=?
           AND status IN (?,?) ORDER BY updated_at DESC LIMIT 1""",
        (channel, platform, C.AUTH_REQUIRED, C.PERMISSION_REQUIRED)).fetchone()
    return _row_to_job(row)


def next_retry_for(conn, channel: str, platform: str) -> dict:
    row = conn.execute(
        """SELECT * FROM publishing_jobs WHERE channel=? AND platform=? AND status=?
           ORDER BY updated_at DESC LIMIT 1""",
        (channel, platform, C.RETRY_WAIT)).fetchone()
    return _row_to_job(row)


def _event(conn, job_id: str, action: str, outcome: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO recovery_events (job_id, action, outcome, detail, created_at) "
        "VALUES (?,?,?,?,?)", (job_id, action, outcome, (detail or "")[:500], utcnow()))


def event(conn, action: str, outcome: str = "ok", detail: str = "", job_id: str = None) -> None:
    """One line in the recovery history, with or without a job."""
    _event(conn, job_id, action, outcome, detail)


def summary(conn, channel: str = None) -> dict:
    """Counts per platform and state. This is what the daily report prints."""
    sql = "SELECT platform, status, COUNT(*) AS n FROM publishing_jobs"
    args = []
    if channel:
        sql += " WHERE channel=?"
        args.append(channel)
    sql += " GROUP BY platform, status"
    out = {}
    for row in conn.execute(sql, args).fetchall():
        out.setdefault(row["platform"], {})[row["status"]] = row["n"]
    return out
