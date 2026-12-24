#!/usr/bin/env python3
"""reliability.watchdog - keep the job record true between runs.

It does three things and no fourth:
    a job whose wait is over goes back to PENDING
    a job left in UPLOADING by a dead run becomes UNKNOWN_OUTCOME, because the
      publish may have worked
    a job past its lifetime stops waiting for a human

It never uploads. The autopilot still makes the only upload call, from the
queue. That is why a watchdog tick cannot post a video twice.
"""

from __future__ import annotations

import hashlib

from . import classify as C
from . import jobs
from .db import utcnow

STUCK_MINUTES = 30


def tick(conn, now: str = None, notify: bool = False, dry_run: bool = True) -> dict:
    """One pass. Returns what it changed. Safe to run every two minutes."""
    now = now or utcnow()
    result = {"promoted": 0, "unknown": 0, "expired": 0, "text": ""}
    # Read the three lists first. A job that just got its turn this tick must not
    # also be expired or called stuck in the same pass.
    due = jobs.due_jobs(conn, now)
    stuck = jobs.stuck_jobs(conn, STUCK_MINUTES, now)
    touched = {job["job_id"] for job in due} | {job["job_id"] for job in stuck}
    expired = [job for job in jobs.expired_jobs(conn, now)
               if job["job_id"] not in touched]

    for job in due:
        result["promoted"] += 1
        if dry_run:
            jobs.event(conn, "watchdog:would_promote", "dry-run", job["job_id"])
            continue
        jobs.transition(conn, job["job_id"], C.PENDING, action="watchdog:retry_due",
                        detail=f"wait ended at {job.get('next_retry_at')}")

    for job in stuck:
        result["unknown"] += 1
        if dry_run:
            continue
        jobs.transition(conn, job["job_id"], C.UNKNOWN_OUTCOME,
                        error_code=C.UNKNOWN_OUTCOME,
                        error_message="the run stopped mid-upload; the post may exist",
                        action="watchdog:stuck", detail=f"stuck in {job['status']}")

    for job in expired:
        result["expired"] += 1
        if dry_run:
            continue
        jobs.transition(conn, job["job_id"], C.FAILED_PERMANENT, error_code="EXPIRED",
                        error_message="job lifetime ended while waiting for a human",
                        action="watchdog:expired")

    if notify and not dry_run and (result["promoted"] or result["unknown"]):
        from . import notify as notify_mod

        text = (f"Watchdog {now[:16]}\n"
                f"{result['promoted']} job(s) ready to retry\n"
                f"{result['unknown']} job(s) may have published: check before a retry")
        key = "watchdog|" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        if notify_mod.first_time(conn, key, kind="watchdog", text=text):
            result["text"] = notify_mod.send(text, dry_run=False)
    return result


def held_platforms(conn, channel: str, platforms: dict, now: str = None) -> dict:
    """{platform: reason} for platforms this run must not touch, in enforce mode only."""
    blocked = {}
    for platform, wanted in (platforms or {}).items():
        if not wanted or platform == "telegram":
            continue
        job = jobs.held_for_human(conn, channel, platform)
        if job:
            blocked[platform] = (f"{job['status'].replace('_', ' ').lower()}: "
                                 f"{job.get('last_error_message') or 'waiting for a human'}")
            continue
        waiting = jobs.next_retry_for(conn, channel, platform)
        retry_at = waiting.get("next_retry_at")
        if retry_at and retry_at > (now or utcnow()):
            blocked[platform] = f"retry waits until {retry_at}"
    return blocked
