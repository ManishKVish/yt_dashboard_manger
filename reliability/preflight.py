#!/usr/bin/env python3
"""reliability.preflight - a health check that knows which task it serves.

The old check asked one question: does Graph answer /me? A token can answer
that and still lack instagram_content_publish, or point at another Page. On
2026-12-07 the check passed and the Facebook comment failed with #200.

This check asks six questions for one named task:
    1 is the credential there?
    2 is the token valid?
    3 is it the token for this account?
    4 does it hold the permission this task needs?
    5 can it reach the Page or the Instagram account?
    6 is the publishing capability available?

A missing insights or comment permission is reported and never stops a post.
Only a publishing task can stop a publish.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import credentials as creds_mod
from .credentials import MissingCredentials

PASS, FAIL, UNKNOWN = "PASS", "FAIL", "UNKNOWN"
GRAPH = "https://graph.facebook.com/v21.0"

META_OPS = ("facebook_reel", "facebook_comment", "facebook_insights",
            "instagram_reel", "instagram_insights")
OPS = ("youtube_upload",) + META_OPS


class Http:
    """The only network door. A test passes its own object with get()."""

    def get(self, url: str, params: dict, timeout: int = 15) -> dict:
        import requests

        return requests.get(url, params=params, timeout=timeout).json()


def _row(name: str, status: str, detail: str) -> dict:
    return {"check": name, "status": status, "detail": detail}


def debug_token(client, token: str) -> dict:
    return client.get(f"{GRAPH}/debug_token",
                      {"input_token": token, "access_token": token}) or {}


def token_data(client, token: str) -> tuple:
    """(data, reason). data is empty when Graph refused or could not answer."""
    try:
        body = debug_token(client, token)
    except Exception as e:
        return {}, f"could not check the token: {str(e)[:80]}"
    if not isinstance(body, dict):
        return {}, "debug_token gave no answer"
    if body.get("error"):
        return {}, str((body.get("error") or {}).get("message") or "debug_token failed")[:120]
    return dict(body.get("data") or {}), ""


def youtube_facts(channel: str, channels_dir=None) -> dict:
    root = Path(channels_dir) if channels_dir else creds_mod.CHANNELS_DIR
    token_file = root / channel / "token.json"
    facts = {"path": str(token_file), "refresh_token": False, "scopes": [],
             "expiry": None, "expired": None, "error": ""}
    if not token_file.exists():
        facts["error"] = f"no token.json in channels/{channel}"
        return facts
    try:
        data = json.loads(token_file.read_text(encoding="utf-8"))
    except Exception as e:
        facts["error"] = f"token.json unreadable: {str(e)[:80]}"
        return facts
    facts["refresh_token"] = bool(data.get("refresh_token"))
    facts["scopes"] = list(data.get("scopes") or [])
    facts["expiry"] = data.get("expiry")
    if facts["expiry"]:
        try:
            when = datetime.fromisoformat(str(facts["expiry"]).replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            facts["expired"] = when <= datetime.now(timezone.utc)
        except ValueError:
            facts["expired"] = None
    return facts


def _youtube_checks(channel: str, channels_dir) -> list:
    rows = []
    facts = youtube_facts(channel, channels_dir)
    if facts["error"]:
        return [_row("1 present", FAIL, facts["error"]),
                _row("2 valid", UNKNOWN, "not checked: no file"),
                _row("4 permission", FAIL, "no token, so no scope")]
    rows.append(_row("1 present", PASS, Path(facts["path"]).name))
    if not facts["refresh_token"]:
        rows.append(_row("2 valid", FAIL, "no refresh_token: this channel must sign in"))
    elif facts["expired"]:
        rows.append(_row("2 valid", PASS, "access token expired; a refresh is needed"))
    else:
        rows.append(_row("2 valid", PASS, "refresh_token present"))
    rows.append(_row("3 account", UNKNOWN, "not read: this check makes no API call"))
    missing = creds_mod.missing_scopes(facts["scopes"], "youtube_upload")
    if missing:
        rows.append(_row("4 permission", FAIL,
                         f"{len(facts['scopes'])} scope(s), missing "
                         f"{', '.join(s.rsplit('/', 1)[-1] for s in missing)}"))
    else:
        rows.append(_row("4 permission", PASS, "youtube.upload scope present"))
    rows.append(_row("5 endpoint", UNKNOWN, "not read: an upload read costs quota"))
    rows.append(_row("6 capability", PASS if facts["refresh_token"] else FAIL,
                     "upload needs a refresh_token"))
    return rows


def _meta_token_checks(creds, client) -> tuple:
    """(rows, token data, why the token could not be judged).

    A third value matters: no answer from Graph is not the same as a refused
    token, and only a refusal may stop a post.
    """
    rows = []
    if not creds.meta_token:
        return ([_row("1 present", FAIL, f"no Meta token in channels/{creds.channel}/.env"),
                 _row("2 valid", UNKNOWN, "not checked: no token"),
                 _row("3 account", UNKNOWN, "not checked: no token")], {}, "no token")
    rows.append(_row("1 present", PASS, f"channels/{creds.channel}/.env"))
    data, why = token_data(client, creds.meta_token)
    if why:
        rows.append(_row("2 valid", UNKNOWN, why))
        rows.append(_row("3 account", UNKNOWN, "not checked"))
        return rows, {}, why
    if not data.get("is_valid"):
        rows.append(_row("2 valid", FAIL, "the token is not valid"))
        rows.append(_row("3 account", UNKNOWN, "not checked: token invalid"))
        return rows, data, ""
    expires = data.get("expires_at") or 0
    if not expires:
        rows.append(_row("2 valid", PASS, "valid, no expiry reported"))
    else:
        left = expires - datetime.now(timezone.utc).timestamp()
        if left <= 0:
            rows.append(_row("2 valid", FAIL, f"expired {-left / 3600:.0f} h ago"))
        elif left < 3600:
            rows.append(_row("2 valid", FAIL, f"expires in {left / 60:.0f} min"))
        else:
            rows.append(_row("2 valid", PASS, f"valid, {left / 86400:.1f} days left"))
    ok, why2 = creds_mod.check_account(creds.meta_token, creds.page_id, {"data": data})
    rows.append(_row("3 account", PASS if ok else FAIL, why2))
    return rows, data, ""


def check(channel: str, operation: str, client=None, channels_dir=None,
          creds=None) -> dict:
    """Run the six checks for one task. Never raises for a normal fault."""
    client = client or Http()
    if operation not in OPS:
        raise ValueError(f"unknown operation {operation!r}")
    try:
        creds = creds or creds_mod.load(channel, channels_dir)
    except MissingCredentials as e:
        return {"channel": channel, "operation": operation, "status": FAIL,
                "detail": str(e), "checks": [_row("1 present", FAIL, str(e))],
                "blocks_publishing": creds_mod.is_publishing(operation)}

    rows = []
    if operation == "youtube_upload":
        rows = _youtube_checks(creds.channel, channels_dir)
    else:
        token_rows, data, token_why = _meta_token_checks(creds, client)
        rows.extend(token_rows)
        scopes = list((data or {}).get("scopes") or [])
        missing = creds_mod.missing_scopes(scopes, operation)
        if not data:
            rows.append(_row("4 permission", UNKNOWN, "not checked: no token data"))
        elif missing:
            rows.append(_row("4 permission", FAIL,
                             f"missing {', '.join(missing)} (token has {len(scopes)})"))
        else:
            rows.append(_row("4 permission", PASS, f"{len(scopes)} scope(s) cover it"))

        if operation.startswith("instagram"):
            account = creds.ig_account_id
            if not account:
                rows.append(_row("5 endpoint", FAIL, "no INSTAGRAM_ACCOUNT_ID in channel .env"))
            else:
                try:
                    body = client.get(f"{GRAPH}/{account}", {"fields": "username,id",
                                                             "access_token": creds.meta_token})
                except Exception as e:
                    rows.append(_row("5 endpoint", UNKNOWN, f"could not read: {str(e)[:80]}"))
                else:
                    if body.get("error"):
                        rows.append(_row("5 endpoint", FAIL,
                                         f"{str((body.get('error') or {}).get('message'))[:90]}"))
                    elif body.get("id"):
                        rows.append(_row("5 endpoint", PASS,
                                         f"Instagram @{body.get('username') or body.get('id')}"))
                    else:
                        rows.append(_row("5 endpoint", UNKNOWN, "no answer for this account"))
        else:
            page = creds.page_id
            if not page:
                rows.append(_row("5 endpoint", FAIL, "no FACEBOOK_PAGE_ID in channel .env"))
            elif not data:
                rows.append(_row("5 endpoint", UNKNOWN, "not checked: no token data"))
            else:
                try:
                    body = client.get(f"{GRAPH}/{page}", {"fields": "name,id",
                                                          "access_token": creds.meta_token})
                except Exception as e:
                    rows.append(_row("5 endpoint", UNKNOWN, f"could not read: {str(e)[:80]}"))
                else:
                    if body.get("error"):
                        rows.append(_row("5 endpoint", FAIL,
                                         f"{str((body.get('error') or {}).get('message'))[:90]}"))
                    elif body.get("id"):
                        rows.append(_row("5 endpoint", PASS, f"Page {body.get('name') or page}"))
                    else:
                        rows.append(_row("5 endpoint", UNKNOWN, "no answer for this Page"))

        if not creds.meta_token:
            rows.append(_row("6 capability", FAIL, "no token, so no publishing"))
        elif data and not data.get("is_valid"):
            rows.append(_row("6 capability", FAIL, "the token was refused"))
        elif token_why:
            rows.append(_row("6 capability", UNKNOWN, token_why))
        else:
            rows.append(_row("6 capability", PASS, "the account can be reached"))

    fails = [r for r in rows if r["status"] == FAIL]
    unknowns = [r for r in rows if r["status"] == UNKNOWN]
    status = FAIL if fails else (UNKNOWN if unknowns else PASS)
    detail = (fails[0]["detail"] if fails else
              (unknowns[0]["detail"] if unknowns else "all checks passed"))
    return {"channel": creds.channel, "operation": operation, "status": status,
            "detail": detail, "checks": rows,
            "blocks_publishing": creds_mod.is_publishing(operation)}


def check_channel(channel: str, client=None, channels_dir=None) -> list:
    """Every task for one channel: publishing first, then comments and insights."""
    return [check(channel, op, client=client, channels_dir=channels_dir) for op in OPS]


def save_checks(conn, results: list) -> None:
    """Store each check, one row per permission. Latest row wins in a report."""
    from .db import utcnow

    now = utcnow()
    for result in results:
        for row in result.get("checks") or []:
            conn.execute(
                """INSERT INTO permission_checks
                   (channel, platform, operation, required_permission, status, detail, checked_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (result["channel"], _platform_of(result["operation"]), result["operation"],
                 _permission_of(result["operation"]), row["status"],
                 f"{row['check']}: {row['detail']}"[:400], now))


def _platform_of(operation: str) -> str:
    return operation.split("_", 1)[0]


def _permission_of(operation: str) -> str:
    needs = creds_mod.ALL_SCOPES.get(operation) or ()
    return ", ".join(needs) if needs else ""


def matrix() -> dict:
    """The permission matrix: which task needs which right."""
    out = {}
    for table, kind in ((creds_mod.PUBLISH_PERMISSIONS, "publishing"),
                        (creds_mod.SIDE_PERMISSIONS, "side")):
        for operation, needs in table.items():
            out[operation] = {"permissions": list(needs), "blocks_publishing":
                              kind == "publishing"}
    return out
