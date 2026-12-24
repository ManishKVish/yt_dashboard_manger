#!/usr/bin/env python3
"""reliability.classify - what each error means, and whether a retry can help.

One generic retry() is why this system hurts. A dead OAuth token was retried
like a slow server, and a lost publish answer was retried like a rate limit.
Each error now gets a policy.

The six error kinds
    TEMPORARY       a later try can work (rate limit, 5xx, timeout before send)
    AUTH            the credential is dead or the token is not for this account
    PERMISSION      the token is valid but the app lacks the right
    INVALID_MEDIA   the platform refused this file
    PERMANENT       the platform refused for good (bad parameter, blocked app)
    UNKNOWN_OUTCOME the publish call may have worked; a retry could post twice

Only TEMPORARY is retried on a clock. UNKNOWN_OUTCOME is never retried until
the platform says whether the post exists.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

TEMPORARY = "TEMPORARY"
AUTH = "AUTH"
PERMISSION = "PERMISSION"
INVALID_MEDIA = "INVALID_MEDIA"
PERMANENT = "PERMANENT"
UNKNOWN_OUTCOME = "UNKNOWN_OUTCOME"

RETRYABLE = (TEMPORARY,)

# The job states. A job reaches PUBLISHED only through confirm(), which needs a
# platform post id or a read-back that finds the post.
PENDING = "PENDING"
PREFLIGHT = "PREFLIGHT"
UPLOADING = "UPLOADING"
PROCESSING = "PROCESSING"
PUBLISHED = "PUBLISHED"
RETRY_WAIT = "RETRY_WAIT"
AUTH_REQUIRED = "AUTH_REQUIRED"
PERMISSION_REQUIRED = "PERMISSION_REQUIRED"
FAILED_PERMANENT = "FAILED_PERMANENT"
UNKNOWN_OUTCOME = "UNKNOWN_OUTCOME"

STATES = (PENDING, PREFLIGHT, UPLOADING, PROCESSING, PUBLISHED, RETRY_WAIT,
          AUTH_REQUIRED, PERMISSION_REQUIRED, FAILED_PERMANENT, UNKNOWN_OUTCOME)
OPEN_STATES = (PENDING, PREFLIGHT, UPLOADING, PROCESSING, RETRY_WAIT,
               AUTH_REQUIRED, PERMISSION_REQUIRED, UNKNOWN_OUTCOME)

# The state a job takes for each error kind.
STATE_FOR_KIND = {
    TEMPORARY: RETRY_WAIT,
    AUTH: AUTH_REQUIRED,
    PERMISSION: PERMISSION_REQUIRED,
    INVALID_MEDIA: FAILED_PERMANENT,
    PERMANENT: FAILED_PERMANENT,
    UNKNOWN_OUTCOME: UNKNOWN_OUTCOME,
}

# Where the platform holds the answer until a human acts. These wait, and the
# watchdog reminds. They never auto-retry.
HUMAN_KINDS = (AUTH, PERMISSION)

MAX_ATTEMPTS = 4
MAX_JOB_HOURS = 6

# 0, 30s, 2min, 10min. Attempt 5 does not exist: the job then parks and alerts.
BACKOFF_SECONDS = (0, 30, 120, 600)

_YOUTUBE_HINTS = (
    ("invalid_grant", AUTH),
    ("invalid_client", AUTH),
    ("unauthorized_client", AUTH),
    ("invalid_request", PERMANENT),
    ("quotaexceeded", TEMPORARY),
    ("dailylimitexceeded", TEMPORARY),
    ("ratelimitexceeded", TEMPORARY),
    ("userratelimitexceeded", TEMPORARY),
    ("insufficientpermissions", PERMISSION),
    ("forbidden", PERMISSION),
    ("unauthorized", AUTH),
    ("uploadlimitexceeded", PERMANENT),
    ("invalid video", INVALID_MEDIA),
    ("invalid media", INVALID_MEDIA),
    ("badrequest", INVALID_MEDIA),
    ("unavailable", TEMPORARY),
    ("internalerror", TEMPORARY),
    ("backenderror", TEMPORARY),
    ("timed out", TEMPORARY),
    ("timeout", TEMPORARY),
    ("connection", TEMPORARY),
    ("temporar", TEMPORARY),
)

# Meta Graph error codes that are worth a later try.
_META_TEMPORARY_CODES = {1, 2, 4, 17, 32, 341, 613, 80000, 80001, 80002, 80003,
                         80004, 80005, 80006, 80008}
_META_PERMISSION_CODES = {10, 200, 294}
_META_AUTH_CODES = {102, 190, 463, 467, 458, 459, 460, 464}


@dataclass(frozen=True)
class Verdict:
    """The policy for one error."""

    kind: str
    status: str
    retryable: bool
    reason: str
    needs_human: bool = False

    @property
    def human(self) -> bool:
        return self.status in (AUTH_REQUIRED, PERMISSION_REQUIRED)


def _verdict(kind: str, reason: str) -> Verdict:
    return Verdict(kind=kind, status=STATE_FOR_KIND[kind], retryable=kind in RETRYABLE,
                   reason=reason, needs_human=kind in HUMAN_KINDS)


def _text(*parts) -> str:
    return " ".join(str(p) for p in parts if p not in (None, "")).lower()


def classify(platform: str, message: str = "", code=None, subcode=None,
             http_status=None, outcome_unknown: bool = False,
             operation: str = "publish") -> Verdict:
    """Judge one error. Never raises.

    `outcome_unknown` is the caller saying: the request left this machine and no
    answer came back. Then no retry is safe.
    """
    if outcome_unknown:
        return _verdict(UNKNOWN_OUTCOME, "publish request sent, no answer: check "
                                         "for the post before any retry")
    text = _text(platform, message, code, subcode, http_status)
    try:
        code_i = int(code) if code not in (None, "") else None
    except (TypeError, ValueError):
        code_i = None
    try:
        sub_i = int(subcode) if subcode not in (None, "") else None
    except (TypeError, ValueError):
        sub_i = None
    try:
        http_i = int(http_status) if http_status not in (None, "") else None
    except (TypeError, ValueError):
        http_i = None
    if http_i is None:
        # The publisher stores its error as one line of text, e.g.
        # "HTTP 400: code 9004 | ...". Read the status from that line.
        found = re.search(r"http\s*(\d{3})", text)
        if found:
            http_i = int(found.group(1))
    if code_i is None:
        # `_err_text()` writes Meta's code in brackets: "(190) Error validating
        # access token". Read it, or a dead token looks like an unknown error.
        found = re.search(r"\((?:#)?(\d{3,5})\)", text)
        if found:
            code_i = int(found.group(1))

    if platform == "youtube":
        return _classify_youtube(text, http_i)
    if platform in ("facebook", "instagram", "meta"):
        verdict = _classify_meta(text, code_i, sub_i, http_i)
        if verdict:
            return verdict
    return _classify_generic(text, http_i, operation)


def _classify_youtube(text: str, http_status) -> Verdict:
    for hint, kind in _YOUTUBE_HINTS:
        if hint in text:
            if kind == AUTH:
                return _verdict(AUTH, "the token was refused: the channel must "
                                      "sign in again")
            if kind == PERMISSION:
                return _verdict(PERMISSION, "the token lacks the right this "
                                            "operation needs")
            if kind == PERMANENT:
                return _verdict(PERMANENT, "the request was refused for good")
            if kind == INVALID_MEDIA:
                return _verdict(INVALID_MEDIA, "YouTube refused this video file")
            return _verdict(TEMPORARY, "a later try can work")
    if http_status in (429, 500, 502, 503, 504):
        return _verdict(TEMPORARY, f"YouTube answered HTTP {http_status}")
    if http_status in (401,):
        return _verdict(AUTH, "YouTube answered 401")
    if http_status in (403,):
        return _verdict(PERMISSION, "YouTube answered 403")
    return _verdict(PERMANENT, "YouTube refused, and no retry rule fits")


def _classify_meta(text: str, code, subcode, http_status):
    # A file the Reels processor could not encode. Meta marked it
    # `retriable:false`, which means do not retry the same container. The same
    # file uploaded fine two hours later on 2026-12-12, so a fresh container
    # with a checked file is the safe recovery. The policy still allows only two
    # tries for Instagram, and media.py checks the file first.
    if "processingfailed" in text or "processing failed" in text or subcode == 2207027:
        return _verdict(TEMPORARY, "the Reels processor failed on this file: a "
                                   "fresh container may work")
    if code == 9007 or "media id is not available" in text or "not ready" in text:
        # A dead container, not a dead token. A new container is allowed only
        # when the upload outcome is known.
        return _verdict(TEMPORARY, "the container never finished processing")
    if code in _META_AUTH_CODES or "session has expired" in text or \
            "access token" in text and "expired" in text:
        return _verdict(AUTH, f"the Meta token was refused (code {code})")
    if code in _META_PERMISSION_CODES or "(#200)" in text or "permission" in text:
        return _verdict(PERMISSION, f"the app lacks this permission (code {code})")
    if code in _META_TEMPORARY_CODES or "rate limit" in text or "please retry" in text:
        return _verdict(TEMPORARY, f"Meta asked for a later try (code {code})")
    if "must be a valid" in text or "invalid parameter" in text or code == 100:
        return _verdict(PERMANENT, "Meta refused a parameter")
    if http_status == 429:
        return _verdict(TEMPORARY, "Meta rate limit (HTTP 429)")
    if http_status in (500, 502, 503, 504):
        return _verdict(TEMPORARY, f"Meta answered HTTP {http_status}")
    if http_status == 401:
        return _verdict(AUTH, "Meta answered 401")
    return None


def _classify_generic(text: str, http_status, operation: str) -> Verdict:
    if "timed out" in text or "timeout" in text or "connection" in text \
            or "connectionreset" in text:
        # A lost answer on a publish call is not a safe retry.
        if operation == "publish":
            return _verdict(UNKNOWN_OUTCOME, "the call timed out with no answer")
        return _verdict(TEMPORARY, "the call timed out")
    if http_status == 429 or "rate limit" in text or "too many requests" in text:
        return _verdict(TEMPORARY, "rate limited")
    if http_status in (500, 502, 503, 504):
        return _verdict(TEMPORARY, f"server error HTTP {http_status}")
    if http_status == 401 or "unauthorized" in text:
        return _verdict(AUTH, "unauthorized")
    if http_status == 403 or "permission" in text:
        return _verdict(PERMISSION, "permission refused")
    if http_status and 400 <= int(http_status) < 500:
        return _verdict(PERMANENT, f"refused with HTTP {http_status}")
    if operation == "publish":
        return _verdict(UNKNOWN_OUTCOME, "no clear answer from the platform")
    return _verdict(PERMANENT, "no retry rule fits this error")


def backoff_delay(attempt_no: int, rng=None) -> int:
    """Seconds to wait after this failed attempt, with jitter.

    attempt_no is 1 for the first failure. The rule is 0, 30, 120, 600 seconds.
    Jitter adds at most 20%, so ten jobs do not wake at the same second.
    """
    index = max(0, min(int(attempt_no or 1) - 1, len(BACKOFF_SECONDS) - 1))
    base = BACKOFF_SECONDS[index]
    if base == 0:
        return 0
    pick = rng or random
    return int(base * (1 + pick.uniform(0, 0.2)))


def can_retry(verdict: Verdict, attempt_no: int, max_attempts: int = MAX_ATTEMPTS) -> bool:
    """True when a clock retry is both allowed for this error and still in budget."""
    if not verdict.retryable:
        return False
    return int(attempt_no or 0) < int(max_attempts or MAX_ATTEMPTS)
