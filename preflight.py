#!/usr/bin/env python3
"""
preflight.py — the daily check that would have caught the last two silent failures.

Instagram and Facebook publishing died on 5 Dec 2026 and nothing said so; the hub
has served code older than the file on disk. Same class: something stopped and the
system stayed quiet.

Checks
  hub       listening on :5050, and started after channel_hub_web.py last changed
  meta      per-channel Meta token: valid, expiry
  google    per-channel token.json: refresh_token present, analytics scope
  queues    SCHEDULED depth, and items live with platforms missing
  disk      free space
  output    render output size

Usage
  python preflight.py                # check + Telegram if configured
  python preflight.py --no-telegram

Exit 1 if any check FAILs. An unreachable API reports UNKNOWN and never fails the
run: not being able to reach Graph is not proof that a token is dead.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_DIR = BASE_DIR / "channels"
HUB_FILE = BASE_DIR / "channel_hub_web.py"
PORT = 5050

PASS, FAIL, UNKNOWN = "PASS", "FAIL", "UNKNOWN"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _result(name, status, detail, **extra) -> dict:
    return {"check": name, "status": status, "detail": detail, **extra}


def read_env(path: Path) -> dict:
    out = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def _real_channels() -> list:
    """Channel folders only — `_template` is scaffolding, not a live channel."""
    if not CHANNELS_DIR.exists():
        return []
    return sorted(p for p in CHANNELS_DIR.iterdir() if p.is_dir() and not p.name.startswith("_"))


# ─────────────────────────── HUB FRESHNESS ───────────────────────────

def _listener_pid(port: int):
    try:
        if sys.platform.startswith("win"):
            res = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True, timeout=20)
            for line in (res.stdout or "").splitlines():
                parts = line.split()
                if len(parts) >= 5 and "LISTENING" in line.upper() and parts[1].endswith(f":{port}"):
                    return int(parts[-1])
            return None
        res = subprocess.run(["lsof", "-ti", f":{port}"], capture_output=True, text=True, timeout=20)
        pids = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip()]
        return int(pids[0]) if pids else None
    except Exception:
        return None


def _process_start(pid: int):
    try:
        if not sys.platform.startswith("win"):
            return None
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             f"try {{ (Get-Process -Id {pid} -ErrorAction Stop).StartTime.ToString('o') }} catch {{ '' }}"],
            capture_output=True, text=True, timeout=25,
        )
        raw = (res.stdout or "").strip()
        return datetime.fromisoformat(raw) if raw else None
    except Exception:
        return None


def check_hub() -> dict:
    pid = _listener_pid(PORT)
    if not pid:
        return _result("hub", FAIL, f"nothing is listening on :{PORT} — the hub is down")
    started = _process_start(pid)
    if not started or not HUB_FILE.exists():
        return _result("hub", UNKNOWN, f"listening as PID {pid}; could not compare with file mtime", pid=pid)

    file_mtime = datetime.fromtimestamp(HUB_FILE.stat().st_mtime, tz=timezone.utc)
    if file_mtime > started:
        return _result(
            "hub", FAIL,
            f"hub (PID {pid}) started {(file_mtime - started).total_seconds() / 60:.0f} min "
            f"before channel_hub_web.py changed — stale code, restart it",
            pid=pid,
        )
    return _result("hub", PASS, f"PID {pid}, running code at least as new as disk", pid=pid)


# ─────────────────────────── TOKENS ───────────────────────────

META_MIN_MINUTES = 60  # one rule for the daily report and the run stop


def _debug_token(token: str):
    """debug_token data for one token. Raises when Graph cannot be reached."""
    import requests

    return requests.get(
        "https://graph.facebook.com/v21.0/debug_token",
        params={"input_token": token, "access_token": token},
        timeout=15,
    ).json()


def _token_row(label: str, token: str) -> dict:
    """Judge one Meta token. This is the only rule: valid, and not about to expire."""
    row = {"channel": label, "status": PASS, "minutes": None, "detail": ""}
    token = (token or "").strip()

    if not token:
        row.update(status=FAIL, detail="no token in .env")
        return row
    try:
        body = _debug_token(token)
    except Exception as e:
        row.update(status=UNKNOWN, detail=f"could not check token: {str(e)[:60]}")
        return row

    data = (body or {}).get("data") or {}
    if (body or {}).get("error") or not data:
        err = ((body or {}).get("error") or {}).get("message") or "debug_token failed"
        row.update(status=FAIL, detail=f"rejected: {str(err)[:60]}")
    elif not data.get("is_valid"):
        row.update(status=FAIL, detail="not valid")
    else:
        expires = data.get("expires_at") or 0
        if not expires:  # page tokens report 0: they do not expire
            row["detail"] = "valid, no expiry reported"
        else:
            minutes = (expires - _now().timestamp()) / 60
            row["minutes"] = minutes
            if minutes <= 0:
                row.update(status=FAIL, detail=f"expired {abs(minutes):.0f} min ago")
            elif minutes < META_MIN_MINUTES:
                row.update(status=FAIL, detail=f"expires in {minutes:.0f} min")
            elif minutes < 1440:
                row["detail"] = f"valid, {minutes:.0f} min left"
            else:
                row["detail"] = f"valid, {minutes / 1440:.1f} days left"
    return row


def _meta_token_states(channels=None) -> list:
    """One row per channel that uses Facebook or Instagram.

    check_meta() turns these rows into the daily report, meta_readiness() into the
    one line that stops a run, and require_meta() into the stop itself, so every
    caller always agrees.
    """
    from publish_ledger import CHANNELS, channel_targets

    if channels is not None:
        names = list(channels)
    else:
        names = [ch for ch in CHANNELS
                 if {"facebook", "instagram"} & set(channel_targets(ch))]

    root_env = read_env(BASE_DIR / ".env")
    rows = []
    for ch in names:
        env = read_env(CHANNELS_DIR / ch / ".env")
        # The channel file is the only source for a channel. Borrowing the root
        # token checked one account and reported it as another; the root token is
        # also the old one that logged out, so a channel without its own token is
        # a real fault that must show up as one.
        token = (env.get("META_ACCESS_TOKEN")
                 or env.get("META_PAGE_ACCESS_TOKEN") or "").strip()
        row = _token_row(ch, token)
        if not token:
            row["detail"] = f"no Meta token in channels/{ch}/.env"
        rows.append(row)
    return rows


def check_meta(channels=None) -> list:
    """Daily report rows, one per channel."""
    return [_result(f"meta/{r['channel']}", r["status"], r["detail"])
            for r in _meta_token_states(channels)]


def _readiness(rows: list) -> tuple:
    """(ok, one short line) from judged rows: can a run start its Meta uploads now?

    A missing, rejected or nearly expired token stops the run before it spends an
    upload attempt and writes a failure record. A token that cannot be checked does
    not stop it: no answer is not proof that the token is dead.
    """
    if not rows:
        return True, "no channel uses Facebook or Instagram"

    bad = [r for r in rows if r["status"] == FAIL]
    if bad:
        return False, f"Meta token problem for {bad[0]['channel']}: {bad[0]['detail']}"

    checked = [r for r in rows if r["status"] == PASS]
    if not checked:
        return True, "Meta token not checked, run continues"
    minutes = [r["minutes"] for r in checked if r["minutes"]]
    if not minutes:
        return True, "Meta token ok, no expiry reported"
    soonest = min(minutes)
    if soonest < 120:
        return True, f"Meta token ok, {soonest:.0f} min left"
    return True, f"Meta token ok, {soonest / 1440:.0f} days left"


def meta_readiness(channels=None) -> tuple:
    """(ok, one short line) for the given channels, or for every Meta channel."""
    return _readiness(_meta_token_states(channels))


class MetaNotReady(RuntimeError):
    """Raised when a publish route must not start its Facebook/Instagram uploads."""


def require_meta(channel: str = None, where: str = "", token: str = None) -> None:
    """Stop a publish route when the Meta token cannot carry it.

    One rule for every route. Pass a channel to read its .env, or pass the exact
    token the caller will use. Prints the same one line the autopilot prints.
    """
    if token is not None:
        rows = [_token_row(where or "token", token)]
    else:
        rows = _meta_token_states([channel] if channel else None)
    ok, line = _readiness(rows)
    tag = f"[{where}] " if where else ""
    print(f"  {'✅' if ok else '⛔'}  {tag}Preflight: {line}")
    if not ok:
        raise MetaNotReady(line)


def require_meta_or_exit(channel: str = None, where: str = "", token: str = None) -> None:
    """For run-once scripts: stop the process with a clean line, not a traceback."""
    try:
        require_meta(channel=channel, where=where, token=token)
    except MetaNotReady as e:
        print(f"     Stopped before any upload: {e}")
        raise SystemExit(1)


def check_meta_links() -> list:
    """Each channel's Instagram account must sit on that channel's own Page.

    A wrong id in a channel .env is the one Meta error that cannot be seen in a
    token check: the token is valid, the upload works, and the post lands on
    another account. This compares the page link with the id the channel will use.
    """
    import requests

    results = []
    for ch_dir in _real_channels():
        ch = ch_dir.name
        env = read_env(ch_dir / ".env")
        token = (env.get("META_ACCESS_TOKEN") or env.get("META_PAGE_ACCESS_TOKEN") or "").strip()
        page = (env.get("FACEBOOK_PAGE_ID") or "").strip()
        ig = (env.get("INSTAGRAM_ACCOUNT_ID") or "").strip()
        if not page and not ig:
            continue
        name = f"meta-link/{ch}"
        if not (page and ig and token):
            missing = ", ".join(k for k, v in (("FACEBOOK_PAGE_ID", page),
                                               ("INSTAGRAM_ACCOUNT_ID", ig)) if not v)
            results.append(_result(name, FAIL, f"missing {missing or 'Meta token'} in channel .env"))
            continue
        try:
            body = requests.get(
                f"https://graph.facebook.com/v21.0/{page}",
                params={"fields": "instagram_business_account", "access_token": token},
                timeout=20,
            ).json()
        except Exception as e:
            results.append(_result(name, UNKNOWN, f"could not check: {str(e)[:80]}"))
            continue
        if body.get("error"):
            results.append(_result(name, UNKNOWN, f"page read failed: {str(body['error'].get('message'))[:80]}"))
            continue
        linked = str(((body.get("instagram_business_account") or {}).get("id")) or "")
        if not linked:
            results.append(_result(name, FAIL,
                                   f"Page {page} links no Instagram account — IG posts will fail"))
        elif linked != ig:
            results.append(_result(name, FAIL,
                                   f"channel .env IG {ig} is not the Page's IG {linked}"))
        else:
            results.append(_result(name, PASS, f"Page {page} links IG {ig}"))
    return results


def check_google() -> list:
    results = []
    for ch_dir in _real_channels():
        token_file = ch_dir / "token.json"
        name = f"google/{ch_dir.name}"
        if not token_file.exists():
            results.append(_result(name, UNKNOWN, "no token.json"))
            continue
        try:
            data = json.loads(token_file.read_text(encoding="utf-8"))
        except Exception as e:
            results.append(_result(name, FAIL, f"token.json unreadable: {str(e)[:100]}"))
            continue
        if not data.get("refresh_token"):
            results.append(_result(name, FAIL, "no refresh_token — re-authorise this channel"))
            continue
        scopes = data.get("scopes") or []
        note = f"refresh_token present, {len(scopes)} scope(s)"
        if not any("yt-analytics" in s for s in scopes):
            note += " [no yt-analytics.readonly -> analytics needs re-consent]"
        results.append(_result(name, PASS, note))
    return results


# ─────────────────────────── QUEUES ───────────────────────────

def check_queues() -> list:
    from publish_ledger import CHANNELS, channel_summary

    results = []
    for ch in CHANNELS:
        if not (CHANNELS_DIR / ch).exists():
            continue
        s = channel_summary(ch)
        runway = s["scheduled"]
        if runway == 0:
            results.append(_result(f"queue/{ch}", FAIL, "0 SCHEDULED — tomorrow posts nothing"))
        elif runway < 3:
            results.append(_result(f"queue/{ch}", FAIL, f"{runway} SCHEDULED (~{runway} day runway)"))
        else:
            results.append(_result(f"queue/{ch}", PASS, f"{runway} SCHEDULED (~{runway} days)"))

        gaps = len(s["published_with_gaps"])
        if s["partial"] or gaps:
            results.append(_result(f"publish/{ch}", FAIL,
                                   f"{s['partial']} PARTIAL, {gaps} live with platforms missing"))
        else:
            results.append(_result(f"publish/{ch}", PASS, "every live item has all platforms"))
    return results


# ─────────────────────────── HOST ───────────────────────────

def check_disk() -> list:
    try:
        usage = shutil.disk_usage(str(BASE_DIR))
    except Exception as e:
        return [_result("disk", UNKNOWN, str(e)[:120])]
    free_gb = usage.free / (1024 ** 3)
    return [_result("disk", FAIL if free_gb < 5 else PASS,
                    f"{free_gb:.1f} GB free of {usage.total / (1024 ** 3):.0f} GB")]


def check_output() -> list:
    out = BASE_DIR / "output"
    if not out.exists():
        return [_result("output", UNKNOWN, "no output directory")]
    total = count = 0
    for p in out.rglob("*.mp4"):
        total += p.stat().st_size
        count += 1
    return [_result("output", PASS, f"{count} mp4, {total / (1024 ** 3):.2f} GB")]


# ─────────────────────────── REPORT ───────────────────────────

def run_checks() -> list:
    return ([check_hub()] + check_meta() + check_meta_links() + check_google()
            + check_queues() + check_disk() + check_output())


def render_text(rows: list) -> str:
    icon = {PASS: "OK  ", FAIL: "FAIL", UNKNOWN: "??  "}
    lines = [f"PREFLIGHT {_now().strftime('%Y-%m-%d %H:%M UTC')}"]
    lines += [f"[{icon.get(r['status'], '??  ')}] {r['check']:20s} {r['detail']}" for r in rows]
    fails = sum(1 for r in rows if r["status"] == FAIL)
    unknown = sum(1 for r in rows if r["status"] == UNKNOWN)
    lines.append(f"\n{fails} FAIL, {unknown} UNKNOWN, {len(rows) - fails - unknown} PASS")
    return "\n".join(lines)


def send_telegram(text: str) -> str:
    env = read_env(BASE_DIR / ".env")
    token = env.get("TELEGRAM_BOT_TOKEN")
    chat = env.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return "Telegram not configured (no TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID)"
    try:
        import requests

        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat, "text": text[:3900], "disable_web_page_preview": True},
            timeout=20,
        )
        return "Telegram sent" if r.status_code == 200 else f"Telegram HTTP {r.status_code}"
    except Exception as e:
        return f"Telegram failed: {str(e)[:120]}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Daily preflight health check")
    ap.add_argument("--no-telegram", action="store_true")
    args = ap.parse_args(argv)

    rows = run_checks()
    text = render_text(rows)
    print(text)
    if not args.no_telegram:
        print(send_telegram(text))
    return 1 if any(r["status"] == FAIL for r in rows) else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
