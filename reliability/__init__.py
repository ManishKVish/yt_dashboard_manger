#!/usr/bin/env python3
"""reliability - a fault-tolerant layer that sits beside the existing publisher.

What this package is
--------------------
The publisher (pipeline_engine.py) uploads. This package only watches and
records. It never uploads a video, never rewrites a queue file and never
changes a platform result.

The three modes (environment variable RELIABILITY_MODE)
    off      default. Reads nothing, writes nothing. The publisher is unchanged.
    shadow   records every attempt and every error. Changes no behaviour.
    enforce  same as shadow, and it also holds one platform back when that
             platform waits for a human (a dead token, a missing permission) or
             for its retry time. Other platforms still publish.

One platform can fail without stopping the others. A Facebook success stays a
success when Instagram fails, because each platform has its own job row.

Where the code sits
    db.py           the SQLite schema
    classify.py     what each error means and whether a retry can help
    credentials.py  channel-only credential lookup, fail closed
    media.py        film checks before an upload
    jobs.py         the job state machine and the retry clock
    preflight.py    task-aware health checks
    gate.py         the only hook the old publisher calls
    notify.py       grouped Telegram alerts
    watchdog.py     stuck jobs, expired jobs, daily summary
    cli.py          python -m reliability ...
"""

from __future__ import annotations

import os

__version__ = "1.0.0"

MODE_OFF = "off"
MODE_SHADOW = "shadow"
MODE_ENFORCE = "enforce"
MODES = (MODE_OFF, MODE_SHADOW, MODE_ENFORCE)


def mode(default: str = MODE_OFF) -> str:
    """The current mode. An unknown value falls back to `default`."""
    raw = (os.getenv("RELIABILITY_MODE") or "").strip().lower()
    return raw if raw in MODES else default


def enabled(default: str = MODE_OFF) -> bool:
    return mode(default) != MODE_OFF


def enforcing(default: str = MODE_OFF) -> bool:
    return mode(default) == MODE_ENFORCE
