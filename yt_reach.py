#!/usr/bin/env python3
"""yt_reach.py - bring thumbnail impressions and CTR into analytics.json.

Why this file exists: the YouTube Analytics query API refuses reach metrics
(400 "query is not supported"). Google lists reach reports as bulk-only, so the
only API route is the YouTube Reporting API report type channel_reach_basic_a1.

Bulk reports are daily files. After the job is created, the first report covers
the creation day and is usually downloadable within 24-48 hours, so the numbers
appear on a later run, not on the run that creates the job.

How the numbers are kept correct over time
-----------------------------------------
Every daily file is stored as its own slice inside analytics.json:

    "reach": {
      "window_days": 28,
      "read": ["report-id-1", "report-id-2"],       # files already downloaded
      "days": {                                      # per day, per video
        "2026-12-08": {
          "vid1": {"imp": 1000.0, "cimp": 1000.0, "cx": 40.0}
        }
      }
    }

`imp` is that day's impressions, `cimp` the impressions that came with a CTR and
`cx` the sum of impressions x CTR. A video's totals are rebuilt from the days
inside the window, so a day that drops out removes exactly its own contribution,
and the CTR stays weighted by impressions instead of being averaged per file.

Each run downloads only report files that are not in `read` yet. A rebuild from
scratch happens on the first run, when `window_days` changes, or when the report
job changes.

The daily autopilot calls this file with no flags. That path is read-only: it
only downloads report files. Creating the reporting job is a one-time setup step
(`--setup`) because it writes to the Google project.

Usage
  python yt_reach.py --setup              # once per channel: create the reach job
  python yt_reach.py                      # read-only: ingest reports that exist
  python yt_reach.py --status             # list jobs and report files only
  python yt_reach.py --channel tinytunes  # one channel
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_DIR = BASE_DIR / "channels"
REPORT_TYPE = "channel_reach_basic_a1"
IMPR = "video_thumbnail_impressions"
CTR = "video_thumbnail_impressions_ctr"
PROJECT_ID = "284338235866"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _write_json(path: Path, data: dict) -> None:
    """Write in one step: the daily hook can kill this process on a timeout, and a
    half-written analytics.json would lose views as well as impressions."""
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def channels_with_tokens() -> list[str]:
    return [
        p.name for p in sorted(CHANNELS_DIR.iterdir())
        if p.is_dir() and not p.name.startswith("_") and (p / "token.json").exists()
    ]


def _service(ch: str):
    from googleapiclient.discovery import build

    import yt_analytics

    return build("youtubereporting", "v1",
                 credentials=yt_analytics._credentials(ch), cache_discovery=False)


def _channel_id(ch: str) -> str:
    path = CHANNELS_DIR / ch / "channel_info.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("channel_id", "")
    except Exception:
        return ""


def find_job(svc) -> dict | None:
    import time
    for attempt, wait_s in enumerate((2, 6, 15, 0)):
        try:
            jobs = svc.jobs().list().execute().get("jobs") or []
            return next((j for j in jobs if j.get("reportTypeId") == REPORT_TYPE), None)
        except Exception as e:
            if ("429" in str(e) or "Quota" in str(e)) and wait_s > 0:
                time.sleep(wait_s)
                continue
            raise


def list_reports(svc, job_id: str) -> list[dict]:
    out, token = [], None
    while True:
        resp = svc.jobs().reports().list(jobId=job_id, pageToken=token).execute()
        out.extend(resp.get("reports") or [])
        token = resp.get("nextPageToken")
        if not token:
            break
    return out


def report_text(svc, job_id: str, report_id: str) -> str:
    """Download one report file and return its CSV text."""
    meta = svc.jobs().reports().get(jobId=job_id, reportId=report_id).execute()
    url = meta.get("downloadUrl")
    if not url:
        raise RuntimeError(f"report {report_id} has no downloadUrl")
    # svc._http is the authorised httplib2 client, so the signed URL gets a token.
    _resp, body = svc._http.request(url, headers={"accept-encoding": "gzip"})
    if isinstance(body, bytes):
        try:
            body = gzip.decompress(body)
        except OSError:
            pass
        return body.decode("utf-8", "replace")
    return str(body)


def _float(v):
    s = str(v if v is not None else "").strip()
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def aggregate_by_day(rows: list[dict]) -> dict[str, dict[str, dict]]:
    """CSV rows -> {day: {video_id: {"imp", "cimp", "cx"}}}.

    A row without a CTR value adds impressions but no click data, so a video's CTR
    stays unknown instead of becoming a made-up 0%.
    """
    days: dict[str, dict[str, dict]] = {}
    for row in rows:
        vid = (row.get("video_id") or "").strip()
        day = _norm_day(row.get("date") or "")
        if not vid or not day:
            continue
        imp = _float(row.get(IMPR)) or 0.0
        ctr = _float(row.get(CTR))
        cell = days.setdefault(day, {}).setdefault(
            vid, {"imp": 0.0, "cimp": 0.0, "cx": 0.0})
        cell["imp"] += imp
        if ctr is not None:
            cell["cimp"] += imp
            cell["cx"] += imp * ctr
    return days


def totals_from_days(day_map: dict[str, dict]) -> dict[str, dict]:
    """Sum the day slices inside the window: impressions plus weighted CTR."""
    acc: dict[str, dict] = {}
    for vids in day_map.values():
        for vid, cell in (vids or {}).items():
            total = acc.setdefault(vid, {"imp": 0.0, "cimp": 0.0, "cx": 0.0})
            total["imp"] += float(cell.get("imp") or 0.0)
            total["cimp"] += float(cell.get("cimp") or 0.0)
            total["cx"] += float(cell.get("cx") or 0.0)
    return {
        vid: {
            "impressions": int(round(total["imp"])),
            "ctr": round(total["cx"] / total["cimp"], 2) if total["cimp"] else None,
        }
        for vid, total in acc.items()
    }


def _norm_day(raw: str) -> str:
    """Reporting API CSV dates are YYYYMMDD; the rest of the tool uses YYYY-MM-DD."""
    s = (raw or "").strip()
    if len(s) == 8 and s.isdigit():
        return f"{s[0:4]}-{s[4:6]}-{s[6:8]}"
    return s


def _in_window_date(day: str, days: int) -> bool:
    try:
        cutoff = datetime.now(timezone.utc).date().toordinal() - days
        return datetime.strptime(_norm_day(day), "%Y-%m-%d").date().toordinal() > cutoff
    except ValueError:
        return False


def _in_window(report: dict, days: int) -> bool:
    return _in_window_date((report.get("startTime") or "")[:10], days)


def _read_csv_rows(svc, job_id: str, report_id: str, cid: str) -> list[dict]:
    rows = []
    for row in csv.DictReader(io.StringIO(report_text(svc, job_id, report_id))):
        row_cid = (row.get("channel_id") or "").strip()
        if cid and row_cid and row_cid != cid:
            continue       # a row from another channel must not land here
        rows.append(row)
    return rows


def ingest(ch: str, mode: str = "read", days: int = 28) -> dict:
    """Read new reach reports for one channel.

    mode="read"   the daily path: downloads only files not read yet. Writes nothing
                  unless new rows arrived or a day left the window, so a missing,
                  empty or failed report keeps yesterday's numbers in place.
    mode="setup"  also creates the report job when it is missing.
    mode="status"  lists jobs and report files, downloads nothing.
    """
    svc = _service(ch)
    info: dict = {"channel": ch, "job_id": None, "reports": 0, "new": 0,
                  "rows": 0, "videos": 0, "days": 0}

    job_cache = CHANNELS_DIR / ch / "yt_reach_job.json"
    job = None
    if mode != "setup" and job_cache.exists():
        try:
            cached = json.loads(job_cache.read_text(encoding="utf-8"))
            if cached.get("id"):
                job = cached
        except Exception:
            job = None
    if job is None:
        job = find_job(svc)
        if job is None:
            if mode != "setup":
                info["note"] = "no reach job yet - run `python yt_reach.py --setup` once"
                return info
            job = svc.jobs().create(
                body={"reportTypeId": REPORT_TYPE, "name": f"reach_basic_{ch}"}
            ).execute()
            info["created"] = True
        try:
            job_cache.write_text(json.dumps({"id": job.get("id"), "reportTypeId": job.get("reportTypeId", REPORT_TYPE)}, indent=2), encoding="utf-8")
        except Exception:
            pass
    info["job_id"] = job.get("id")

    reports = list_reports(svc, job["id"])
    info["reports"] = len(reports)
    if not reports:
        info["note"] = ("job exists, no report file yet: bulk reports appear about "
                        "a day after the job starts")
        return info
    if mode == "status":
        return info

    path = CHANNELS_DIR / ch / "analytics.json"
    data: dict = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    old_reach = data.get("reach") or {}

    # A full rebuild is needed when there is no usable day history for this job.
    rebuild = (not isinstance(old_reach.get("days"), dict)
               or old_reach.get("window_days") != days
               or old_reach.get("job_id") != job["id"])
    day_map: dict[str, dict] = {} if rebuild else dict(old_reach["days"])
    read: set[str] = set() if rebuild else set(old_reach.get("read") or [])

    in_window = [r for r in reports if _in_window(r, days)]
    todo = [r for r in in_window if r.get("id") not in read]
    info["new"] = len(todo)

    cid = _channel_id(ch)
    failed = 0
    rows: list[dict] = []
    for rep in todo:
        try:
            report_rows = _read_csv_rows(svc, job["id"], rep["id"], cid)
        except Exception:      # one bad file must not lose the others, or the others
            failed += 1
            continue           # stay unread on purpose: the next run retries it
        rows.extend(report_rows)
        for day, vids in aggregate_by_day(report_rows).items():
            bucket = day_map.setdefault(day, {})
            for vid, cell in vids.items():
                keep = bucket.setdefault(vid, {"imp": 0.0, "cimp": 0.0, "cx": 0.0})
                for key in keep:
                    keep[key] += cell[key]
        read.add(rep["id"])

    info["rows"] = len(rows)

    # A day that left the window must take its own numbers with it, and its report
    # id leaves `read` so the list cannot grow without limit.
    kept_days = {d: v for d, v in day_map.items() if _in_window_date(d, days)}
    dropped = len(day_map) - len(kept_days)
    in_window_ids = {r.get("id") for r in in_window}
    read = {rid for rid in read if rid in in_window_ids}
    day_map = kept_days
    info["days"] = len(day_map)

    totals = totals_from_days(day_map)
    info["videos"] = len(totals)

    if not rows and not dropped and not rebuild:
        info["note"] = (f"{failed} new report file(s) failed - will retry, kept old numbers"
                        if failed else "up to date - no new report file")
        return info
    if not totals and not dropped:
        # Nothing usable arrived and nothing aged out: keep yesterday's numbers.
        info["note"] = (f"{failed} report download(s) failed - kept old numbers" if failed
                        else "report files held no usable rows - kept old numbers")
        return info

    videos = data.setdefault("videos", {})
    for vid, rec in totals.items():
        entry = videos.setdefault(vid, {})
        entry["videoThumbnailImpressions"] = rec["impressions"]
        entry["videoThumbnailImpressionsClickRate"] = rec["ctr"]
    # A video whose every day left the window keeps no reach fields.
    for vid, entry in list(videos.items()):
        if vid not in totals:
            for key in ("videoThumbnailImpressions", "videoThumbnailImpressionsClickRate"):
                entry.pop(key, None)
            if not entry:
                videos.pop(vid, None)

    data["channel"] = data.get("channel") or ch
    data["reach"] = {
        "source": REPORT_TYPE,
        "job_id": job["id"],
        "as_of": _now(),
        "window_days": days,
        "read": sorted(read),
        "days": day_map,
    }
    data.pop("reach_note", None)   # old query-API refusal note; no longer true
    _write_json(path, data)
    return info


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="YouTube Reporting API reach ingest")
    ap.add_argument("--channel")
    how = ap.add_mutually_exclusive_group()
    how.add_argument("--setup", action="store_true",
                     help="create the reach job when it is missing (one-time setup)")
    how.add_argument("--status", action="store_true",
                     help="only list jobs and report files; download nothing")
    ap.add_argument("--days", type=int, default=28,
                    help="window in days; keep it equal to yt_analytics --days")
    args = ap.parse_args(argv)
    mode = "setup" if args.setup else "status" if args.status else "read"

    chans = [args.channel] if args.channel else channels_with_tokens()
    failures = 0
    for ch in chans:
        try:
            info = ingest(ch, mode=mode, days=args.days)
            line = (f"{ch:16s} job={info.get('job_id')} files={info['reports']} "
                    f"new={info['new']} days={info['days']} videos={info['videos']}")
            if info.get("created"):
                line += " (job created)"
            if info.get("note"):
                line += f" - {info['note']}"
            print(line)
        except Exception as e:
            msg = str(e)
            if "SERVICE_DISABLED" in msg or "has not been used in project" in msg:
                print(f"{ch:16s} BLOCKED: YouTube Reporting API is disabled for "
                      f"project {PROJECT_ID}. Enable it here: "
                      f"https://console.developers.google.com/apis/api/"
                      f"youtubereporting.googleapis.com/overview?project={PROJECT_ID}")
            else:
                print(f"{ch:16s} ERROR: {msg[:200]}")
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
