#!/usr/bin/env python3
"""reliability.gate - the only two calls the old publisher makes.

The publisher keeps its upload code. After it builds its result dict, it calls
`record_publish()` once. Before it starts a Meta upload, it asks
`blocked_platforms()`.

Nothing here can change a platform result:
    the record call never raises
    the block call changes a flag only in enforce mode
    a failure inside this module prints one line and the run continues

The content id is the file stem, so the same file retried by the queue maps to
the same three jobs. That is what makes the unique key useful.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import classify as C
from . import credentials as creds_mod
from . import jobs
from . import media
from .db import connect, initialize

_CONN = {"conn": None, "path": None}


def _conn():
    """One connection per process. Tables are created on first use."""
    path = os.getenv("RELIABILITY_DB") or None
    if _CONN["conn"] is not None and _CONN["path"] == path:
        return _CONN["conn"]
    initialize(path)
    _CONN["conn"] = connect(path)
    _CONN["path"] = path
    return _CONN["conn"]


def content_id_for(video_path=None, item_id: str = None) -> str:
    """Stable id for one piece of content: the queue id, else the file stem."""
    if item_id:
        return str(item_id)
    if video_path:
        return Path(video_path).stem
    return ""


def meta_without_channel(channel_dir: str, explicit_channel: bool,
                         platforms: dict) -> dict:
    """{platform: reason} when a Meta publish names no channel.

    A run outside a channel folder used to borrow the root token and a default
    Page id. The publisher asks this first and skips Meta when the answer is not
    empty. No account is guessed.
    """
    wanted = [p for p in ("facebook", "instagram") if (platforms or {}).get(p)]
    if not wanted or channel_dir or explicit_channel:
        return {}
    reason = "no channel folder and no channel_id: Meta needs a named account"
    return {platform: reason for platform in wanted}


def blocked_platforms(channel: str, platforms: dict, conn=None) -> dict:
    """{platform: reason} for platforms this run must not start, in enforce mode.

    off and shadow return {}: the caller keeps its own retry rules.
    """
    from . import enforcing

    if not enforcing() or not channel:
        return {}
    from .watchdog import held_platforms

    try:
        return held_platforms(conn or _conn(), channel, platforms)
    except Exception as e:
        print(f"  ⚠️ reliability gate could not check held platforms: {str(e)[:100]}")
        return {}


def record_publish(channel: str, results: dict, errors: dict = None,
                   platforms: dict = None, video_path=None, content_id: str = None,
                   conn=None) -> dict:
    """Write one job per platform for this run. Returns the three jobs.

    A platform with a result is confirmed live. A platform without one gets its
    error classified and its retry clock set. Each platform is handled on its
    own, so one failure cannot write off another.
    """
    from . import enabled

    if not enabled() or not channel:
        return {}
    out = {}
    try:
        conn = conn or _conn()
        cid = content_id or content_id_for(video_path)
        if not cid:
            return {}
        errors = errors if isinstance(errors, dict) else {}
        flags = platforms if isinstance(platforms, dict) else {}
        validation = None
        for platform in ("youtube", "facebook", "instagram"):
            if not flags.get(platform) and not (results or {}).get(platform):
                continue
            # Instagram gets two tries: each one costs a full upload, and Meta
            # marks a processor failure as not retriable on the same container.
            job = jobs.create_job(conn, cid, channel, platform,
                                  max_attempts=2 if platform == "instagram"
                                  else C.MAX_ATTEMPTS)
            out[platform] = job
            result = (results or {}).get(platform) or {}
            if result:
                post_id = result.get("id") or result.get("post_id") or result.get("message_id")
                if post_id:
                    out[platform] = jobs.confirm(conn, job["job_id"], str(post_id),
                                                 result.get("url") or "")
                    continue
            reason = errors.get(platform) or "no result was returned"
            verdict = C.classify(platform, reason)
            jobs.record_attempt(conn, job["job_id"], status="failed", verdict=verdict,
                                message=reason, response_body=reason)
            out[platform] = jobs.fail(conn, job["job_id"], verdict)
            if platform == "instagram" and video_path:
                validation = media.validate(Path(video_path))
                media.save_validation(conn, cid, validation)

        if video_path and validation is None and (results or {}).get("instagram"):
            validation = media.validate(Path(video_path))
            media.save_validation(conn, cid, validation)
        return out
    except Exception as e:
        # A record fault must never stop a publish or a retry.
        print(f"  ⚠️ reliability record skipped: {str(e)[:120]}")
        return out


def missing_channel() -> None:
    """Fail closed: the publisher calls this when it has no channel to name."""
    raise creds_mod.MissingCredentials(
        "a Meta publish needs an explicit channel; there is no default Page")
