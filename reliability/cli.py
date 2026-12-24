#!/usr/bin/env python3
"""reliability.cli - every job in one place.

  python -m reliability init                     create the database
  python -m reliability health                  credential health for all channels
  python -m reliability permissions             the permission matrix
  python -m reliability check --channel X        task-aware checks (reads Graph)
  python -m reliability jobs [--channel X] [--status S]
  python -m reliability summary [--send]        daily report (dry run by default)
  python -m reliability watchdog [--apply]      promote, park, expire
  python -m reliability media PATH              film checks for one file
  python -m reliability control                 the known-good test file command
  python -m reliability dryrun --channel X      what a run would do, no upload

`--apply` and `--send` are the only switches that write or send. Every other
command is read-only.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import classify as C
from . import credentials as creds_mod
from . import db, jobs, media, notify, preflight
from .credentials import MissingCredentials


def _print_checks(results: list) -> int:
    bad = 0
    for result in results:
        mark = {"PASS": "OK  ", "FAIL": "FAIL", "UNKNOWN": "??  "}.get(result["status"], "??  ")
        blocks = " [stops a post]" if result["status"] == "FAIL" and result["blocks_publishing"] else ""
        print(f"[{mark}] {result['channel']:14s} {result['operation']:20s} "
              f"{result['detail']}{blocks}")
        for row in result["checks"]:
            if row["status"] != "PASS":
                print(f"         {row['check']:14s} {row['status']:7s} {row['detail']}")
        if result["status"] == "FAIL":
            bad += 1
    return bad


def cmd_init(args) -> int:
    path = db.initialize()
    print(f"database ready: {path} (schema {db.schema_version()})")
    print("tables: " + ", ".join(db.table_names()))
    return 0


def cmd_permissions(args) -> int:
    matrix = preflight.matrix()
    for operation, row in matrix.items():
        kind = "stops a post" if row["blocks_publishing"] else "never stops a post"
        print(f"{operation:20s} {kind:18s} {', '.join(row['permissions'])}")
    return 0


def cmd_check(args) -> int:
    client = preflight.Http()
    channels = [args.channel] if args.channel else list(creds_mod.CHANNELS)
    results = []
    for channel in channels:
        results.extend(preflight.check_channel(channel, client=client))
    _print_checks(results)
    # The exit code answers one question: can a post go out? A missing insights
    # or comment right is reported and does not fail the daily job.
    blocking = [r for r in results if r["status"] == "FAIL" and r["blocks_publishing"]]
    side = [r for r in results if r["status"] == "FAIL" and not r["blocks_publishing"]]
    if side:
        print(f"\n{len(side)} side ability check(s) failed. Publishing is not blocked.")
    if blocking:
        print(f"\n{len(blocking)} publishing check(s) failed. A post would stop.")
    if args.save:
        with db.open_db() as conn:
            preflight.save_checks(conn, results)
        print(f"saved {len(results)} check(s) to permission_checks")
    return 1 if blocking else 0


def cmd_health(args) -> int:
    """Credential rows: present, valid, expiry. Writes platform_credentials."""
    channels = [args.channel] if args.channel else list(creds_mod.CHANNELS)
    client = preflight.Http()
    rows = []
    for channel in channels:
        try:
            creds = creds_mod.load(channel)
        except MissingCredentials as e:
            rows.append((channel, "meta", "MISSING", str(e)))
            continue
        data, why = preflight.token_data(client, creds.meta_token) if creds.meta_token else ({}, "no token")
        status = "OK" if data.get("is_valid") else ("UNKNOWN" if why else "FAIL")
        detail = why or ("valid" if data.get("is_valid") else "not valid")
        rows.append((channel, "meta", status, detail))
        facts = preflight.youtube_facts(channel)
        yt = "MISSING" if facts["error"] else ("FAIL" if not facts["refresh_token"] else "OK")
        rows.append((channel, "youtube", yt,
                     facts["error"] or f"refresh_token {'present' if facts['refresh_token'] else 'absent'}"))
    for channel, platform, status, detail in rows:
        print(f"[{status:7s}] {channel:14s} {platform:8s} {detail}")
    if not args.no_save:
        with db.open_db() as conn:
            for channel, platform, status, detail in rows:
                conn.execute(
                    """INSERT INTO platform_credentials
                       (channel, platform, account_id, status, last_checked_at, last_error)
                       VALUES (?,?,?,?,?,?)
                       ON CONFLICT (channel, platform) DO UPDATE SET
                         status=excluded.status, last_checked_at=excluded.last_checked_at,
                         last_error=excluded.last_error""",
                    (channel, platform, "", status, db.utcnow(), "" if status == "OK" else detail))
    return 1 if any(r[2] in ("FAIL", "MISSING") for r in rows) else 0


def cmd_jobs(args) -> int:
    with db.open_db() as conn:
        rows = jobs.jobs_for(conn, args.channel, args.status)
    if not rows:
        print("no jobs recorded yet")
        return 0
    for job in rows:
        print(f"{job['channel']:14s} {job['platform']:9s} {job['status']:19s} "
              f"try {job['attempt_count']}/{job['max_attempts']} "
              f"{job['content_id'][:34]:34s} {(job.get('last_error_message') or '')[:60]}")
    return 0


def cmd_summary(args) -> int:
    with db.open_db() as conn:
        text = notify.daily_summary(conn)
    print(text)
    if args.send:
        print("\n" + notify.send(text, dry_run=False))
    return 0


def cmd_watchdog(args) -> int:
    with db.open_db() as conn:
        result = watchdog_tick(conn, apply=args.apply, notify_on=args.notify)
    print(json.dumps(result, indent=2))
    if not args.apply:
        print("\nDRY RUN. Use --apply to write.")
    return 0


def watchdog_tick(conn, apply: bool = False, notify_on: bool = False) -> dict:
    from . import watchdog

    return watchdog.tick(conn, notify=notify_on, dry_run=not apply)


def cmd_media(args) -> int:
    from pathlib import Path

    result = media.validate(Path(args.path), require_audio=args.require_audio)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


def cmd_control(args) -> int:
    print("Build the known-good control file, then publish it once by hand:")
    print(media.control_recipe())
    return 0


def cmd_dryrun(args) -> int:
    """Say what the layer would do for one channel. No upload, no network write."""
    channel = args.channel
    try:
        creds = creds_mod.load(channel)
    except MissingCredentials as e:
        print(f"STOP: {e}")
        return 1
    print(f"channel     : {creds.channel}")
    print(f"credential  : {creds.env_path}")
    print(f"facebook    : {'configured' if creds.has_meta else 'NOT configured'}")
    print(f"instagram   : {'configured' if creds.has_instagram else 'NOT configured'}")
    matrix = preflight.matrix()
    with db.open_db() as conn:
        for operation in preflight.OPS:
            job = jobs.held_for_human(conn, channel,
                                      preflight._platform_of(operation))
            state = job.get("status") if job else "none waiting"
            print(f"{operation:20s} {matrix[operation]['permissions'][0]:24s} "
                  f"{state}")
    print("\nNo upload was made. No network write was made.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="reliability", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command")

    sub.add_parser("init", help="create the database").set_defaults(func=cmd_init)
    sub.add_parser("permissions", help="print the permission matrix").set_defaults(
        func=cmd_permissions)

    p = sub.add_parser("check", help="task-aware checks")
    p.add_argument("--channel")
    p.add_argument("--save", action="store_true")
    p.add_argument("--live", action="store_true", help="accepted for symmetry: the "
                   "Meta checks already read Graph")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("health", help="credential health")
    p.add_argument("--channel")
    p.add_argument("--no-save", action="store_true")
    p.set_defaults(func=cmd_health)

    p = sub.add_parser("jobs", help="list jobs")
    p.add_argument("--channel")
    p.add_argument("--status", choices=list(C.STATES))
    p.set_defaults(func=cmd_jobs)

    p = sub.add_parser("summary", help="daily report")
    p.add_argument("--send", action="store_true", help="send it to Telegram")
    p.set_defaults(func=cmd_summary)

    p = sub.add_parser("watchdog", help="promote, park, expire")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--notify", action="store_true")
    p.set_defaults(func=cmd_watchdog)

    p = sub.add_parser("media", help="film checks for one file")
    p.add_argument("path")
    p.add_argument("--require-audio", action="store_true")
    p.set_defaults(func=cmd_media)

    sub.add_parser("control", help="known-good test file").set_defaults(func=cmd_control)

    p = sub.add_parser("dryrun", help="what a run would do")
    p.add_argument("--channel", required=True)
    p.set_defaults(func=cmd_dryrun)
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if not getattr(args, "func", None):
        ap.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
