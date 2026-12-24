#!/usr/bin/env python3
"""meta_insights.py - bring Instagram and Facebook engagement into analytics.json.

Why this file exists: growth_optimizer.py now adds one Ask to each caption
(Instagram: save + send, Facebook: tag + share). Without per-item numbers that
Ask cannot be judged. This file reads the numbers that Meta already stores for
each published Reel and writes them into the channel's analytics.json.

This step is READ-ONLY on Meta. It sends GET requests only. It never creates,
updates or deletes a post, comment or message.

What can be measured, and what cannot
-------------------------------------
Instagram media insights (per Reel): saved, shares, total_interactions, views.
Instagram does not report follows per Reel, so follows are read once for the
account (follows_and_unfounds, 28 day window) instead of per item.
Facebook video insights (per Reel): post_video_followers (follows for that
Reel) and post_video_social_actions (comments + shares together). Facebook has
no saves metric and no separate shares number, so the two are stored under the
names that say exactly what they hold.

The numbers land in analytics.json under "meta":

    "meta": {
      "as_of": "...", "window_days": 28,
      "items": {"vid_x": {"title": "...", "cta": {"instagram": true},
                          "instagram": {"id": "...", "saved": 3, "shares": 1},
                          "facebook": {"id": "...", "follows": 2,
                                       "shares_and_comments": 5}}},
      "follows": {"instagram": {...}, "facebook": {...}},
      "summary": {...}          # totals and per-item averages, with and without the Ask
    }

A failed read keeps the previous numbers for that item, so a bad run cannot turn
a measured item into a zero.

Usage
  python meta_insights.py                     # all channels with a Meta token
  python meta_insights.py --channel tinytunes
  python meta_insights.py --report            # read the stored numbers only
  python meta_insights.py --dry-run           # fetch, print, write nothing
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHANNELS_DIR = BASE_DIR / "channels"
GRAPH = "https://graph.facebook.com/v21.0"
SOURCE = "graph-v21"

IG_MEDIA_METRICS = ("saved", "shares", "total_interactions", "views")
IG_MEDIA_CORE = ("saved", "shares", "total_interactions")
# Facebook keeps its own metric names in the item record, so a reader can check
# the number against the Meta reference. The summary maps them to plain names.
FB_FOLLOWS = "post_video_followers"
FB_SHARES = "post_video_social_actions"
FB_REEL_METRICS = (FB_FOLLOWS, FB_SHARES)

# The ask rule lives in growth_optimizer, so the measurement and the copy cannot
# drift apart. This tuple is only a fallback for a run where that import fails.
ASK_WORDS = ("SUBSCRIBE", "FOLLOW", "SAVE", "SEND", "SHARE", "TAG ", "COMMENT")

# Chats are read one item at a time, so a cap keeps the daily run short and the
# Graph rate limit safe. 40 items = 80 calls at most.
DEFAULT_LIMIT = 40
PAUSE_SECONDS = 0.3

NOTES = (
    "Instagram reports no follows per Reel; the account figure is in meta.follows.",
    "Facebook has no saves metric, and its per-Reel share count comes bundled "
    "with comments in post_video_social_actions.",
    "Meta insights can lag by up to 48 hours, so a fresh item can report nothing.",
)


class GraphError(RuntimeError):
    """A Graph API error with its code, so callers can tell the kinds apart."""

    def __init__(self, message: str, code=None):
        super().__init__(message)
        self.code = code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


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


def channel_config(ch: str) -> dict:
    """Token and ids for one channel from its OWN .env only.

    The root .env holds tinytunes' Page id. Using it as a fallback made another
    channel with a missing id read tinytunes' numbers (B46). No fallback now.
    """
    env = read_env(CHANNELS_DIR / ch / ".env")
    token = (env.get("META_ACCESS_TOKEN") or env.get("META_PAGE_ACCESS_TOKEN") or "").strip()
    return {
        "token": token,
        "page_id": (env.get("FACEBOOK_PAGE_ID") or "").strip(),
        "ig_id": (env.get("INSTAGRAM_ACCOUNT_ID") or "").strip(),
    }


def channels_with_meta() -> list[str]:
    return [p.name for p in sorted(CHANNELS_DIR.iterdir())
            if p.is_dir() and not p.name.startswith("_")
            and channel_config(p.name)["token"]]


def _get(path: str, params: dict) -> dict:
    """One read-only GET. Raises GraphError on an API error, so nothing is guessed."""
    import requests

    resp = requests.get(f"{GRAPH}/{path}", params=params, timeout=30)
    try:
        body = resp.json()
    except Exception:
        raise GraphError(f"HTTP {resp.status_code} with a body that is not JSON")
    if isinstance(body, dict) and body.get("error"):
        err = body["error"] or {}
        raise GraphError(f"{err.get('code')}/{err.get('error_subcode')}: "
                         f"{err.get('message')}", code=err.get("code"))
    return body if isinstance(body, dict) else {}


def _permission_hint(err: str) -> str:
    """The one reason that stops every read: the token scopes."""
    text = str(err).lower()
    if "permission" in text or "read_insights" in text or "(#10)" in str(err):
        return (" - the Meta token needs read_insights and "
                "instagram_manage_insights")
    return ""


def _is_invalid_metric(err: Exception) -> bool:
    text = str(err).lower()
    return ("invalid metric" in text or "nonexisting field" in text
            or "unsupported" in text or "must be one of" in text)


def _num(value):
    """A count from Graph, or None. Never turns a missing number into 0."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value) if float(value).is_integer() else round(float(value), 2)
    return None


def _values(body: dict) -> dict:
    """{metric name: count} from a media or video insights answer."""
    out = {}
    for row in (body or {}).get("data") or []:
        name = row.get("name")
        if not name:
            continue
        total = row.get("total_value")
        if isinstance(total, dict) and "value" in total:
            val = _num(total.get("value"))
            if val is not None:
                out[name] = val
            continue
        vals = row.get("values") or []
        if vals:
            val = _num((vals[-1] or {}).get("value"))
            if val is not None:
                out[name] = val
    return out


def _insights(path: str, metrics: tuple, token: str, **extra) -> dict:
    """Ask for a metric list, then retry without the optional ones on rejection."""
    try:
        return _values(_get(path, {"metric": ",".join(metrics), "access_token": token,
                                   **extra}))
    except GraphError as e:
        if not _is_invalid_metric(e) or metrics == IG_MEDIA_CORE:
            raise
        return _values(_get(path, {"metric": ",".join(IG_MEDIA_CORE),
                                   "access_token": token, **extra}))


def ig_media(media_id: str, token: str) -> dict:
    """Saves, shares, total interactions and views for one Instagram Reel."""
    got = _insights(f"{media_id}/insights", IG_MEDIA_METRICS, token)
    return {k: got[k] for k in IG_MEDIA_METRICS if k in got}


def fb_reel(video_id: str, token: str) -> dict:
    """Follows and comments+shares for one Facebook Reel (lifetime totals)."""
    got = _insights(f"{video_id}/video_insights", FB_REEL_METRICS, token)
    return {k: got[k] for k in FB_REEL_METRICS if k in got}


def _daily_values(body: dict) -> dict:
    """{day: count} from a day-period insights answer."""
    days = {}
    for row in (body or {}).get("data") or []:
        for val in row.get("values") or []:
            day = (val.get("end_time") or "")[:10]
            num = _num(val.get("value"))
            if day and num is not None:
                days[day] = num
    return days


def _breakdown(body: dict) -> dict:
    """Raw follow_type breakdown, stored as Meta labels them.

    The label names carry the meaning (a follow and an unfollow are different
    keys), so this file never guesses which one is which.
    """
    out = {}
    for row in (body or {}).get("data") or []:
        total = row.get("total_value") or {}
        for bd in total.get("breakdowns") or []:
            for res in bd.get("results") or []:
                key = "/".join(str(v) for v in (res.get("dimension_values") or [])) or "value"
                num = _num(res.get("value"))
                if num is not None:
                    out[key] = num
    return out


def ig_account_follows(ig_id: str, token: str, since: int,
                       until: int) -> dict:
    """Account-level follows and unfollows. Instagram has no per-Reel figure."""
    body = _get(f"{ig_id}/insights", {
        "metric": "follows_and_unfollows", "period": "day",
        "metric_type": "total_value", "breakdown": "follow_type",
        "since": since, "until": until, "access_token": token,
    })
    return {"metric": "follows_and_unfollows", "values": _breakdown(body),
            "since": since, "as_of": _now()}


def fb_page_follows(page_id: str, token: str, since: int, until: int) -> dict:
    """New Page follows per day, plus the Page follow total at the end of the range."""
    metrics = ("page_daily_follows_unique", "page_follows")
    try:
        body = _get(f"{page_id}/insights", {
            "metric": ",".join(metrics), "period": "day",
            "since": since, "until": until, "access_token": token,
        })
    except GraphError as e:
        if not _is_invalid_metric(e):
            raise
        body = _get(f"{page_id}/insights", {
            "metric": "page_daily_follows_unique", "period": "day",
            "since": since, "until": until, "access_token": token,
        })
    days = _daily_values(body)
    total = None
    for row in body.get("data") or []:
        if row.get("name") == "page_follows":
            vals = row.get("values") or []
            if vals:
                total = _num((vals[-1] or {}).get("value"))
    return {"metric": "page_daily_follows_unique", "days": days,
            "total_follows": total, "since": since, "as_of": _now()}


# ─────────────────────────── QUEUE ITEMS ───────────────────────────

def queue(ch: str) -> list:
    path = CHANNELS_DIR / ch / "queue_database.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    return data if isinstance(data, list) else []


def has_ask(caption: str) -> bool:
    """True when the caption already asks the viewer to do something."""
    try:
        from growth_optimizer import has_ask as rule
        return rule(caption)
    except Exception:
        text = str(caption or "").upper()
        return any(w in text for w in ASK_WORDS)


def _in_window(stamp: str, days: int) -> bool:
    try:
        when = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return False
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when > datetime.now(timezone.utc) - timedelta(days=days)


def items_to_measure(ch: str, days: int, limit: int) -> list:
    """Live items with a Meta id, newest first."""
    out = []
    for item in queue(ch):
        live = item.get("live_urls") or {}
        ig = live.get("instagram") or {}
        fb = live.get("facebook") or {}
        ig_id = ig.get("id") if isinstance(ig, dict) else None
        fb_id = fb.get("id") if isinstance(fb, dict) else None
        if not ig_id and not fb_id:
            continue
        if not _in_window(item.get("published_at"), days):
            continue
        out.append({
            "key": item.get("id") or (ig_id or fb_id),
            "title": item.get("yt_title") or item.get("title") or "",
            "published_at": item.get("published_at") or "",
            "ig_id": ig_id,
            "fb_id": fb_id,
            "ig_caption": item.get("ig_caption") or "",
            "fb_caption": item.get("fb_caption") or item.get("description") or "",
        })
    out.sort(key=lambda r: r["published_at"], reverse=True)
    return out[:limit] if limit else out


# ─────────────────────────── SUMMARY ───────────────────────────

def _avg(total, count):
    return round(total / count, 2) if count else None


def summarize(items: dict) -> dict:
    """Totals and per-item averages, split by whether the item carried the Ask."""
    def empty():
        return {"items": 0, "saved": 0, "shares": 0, "views": 0,
                "follows": 0, "shares_and_comments": 0,
                "ig_items": 0, "fb_items": 0, "with_ask": 0, "no_ask": 0}

    groups = {"instagram": {"with_ask": empty(), "no_ask": empty()},
              "facebook": {"with_ask": empty(), "no_ask": empty()}}
    totals = empty()

    for rec in items.values():
        ig = rec.get("instagram") or {}
        fb = rec.get("facebook") or {}
        cta = rec.get("cta") or {}
        if ig:
            totals["ig_items"] += 1
            for key in ("saved", "shares", "views"):
                totals[key] += int(ig.get(key) or 0)
            bucket = groups["instagram"]["with_ask" if cta.get("instagram") else "no_ask"]
            bucket["ig_items"] += 1
            for key in ("saved", "shares", "views"):
                bucket[key] += int(ig.get(key) or 0)
        if fb:
            follows = int(fb.get(FB_FOLLOWS) or 0)
            shares = int(fb.get(FB_SHARES) or 0)
            totals["fb_items"] += 1
            totals["follows"] += follows
            totals["shares_and_comments"] += shares
            bucket = groups["facebook"]["with_ask" if cta.get("facebook") else "no_ask"]
            bucket["fb_items"] += 1
            bucket["follows"] += follows
            bucket["shares_and_comments"] += shares
        totals["with_ask" if (cta.get("instagram") or cta.get("facebook")) else "no_ask"] += 1

    def group(ig_bucket, fb_bucket):
        return {
            "instagram": {"items": ig_bucket["ig_items"],
                          "avg_saved": _avg(ig_bucket["saved"], ig_bucket["ig_items"]),
                          "avg_shares": _avg(ig_bucket["shares"], ig_bucket["ig_items"]),
                          "avg_views": _avg(ig_bucket["views"], ig_bucket["ig_items"])},
            "facebook": {"items": fb_bucket["fb_items"],
                         "avg_follows": _avg(fb_bucket["follows"], fb_bucket["fb_items"]),
                         "avg_shares_and_comments": _avg(
                             fb_bucket["shares_and_comments"], fb_bucket["fb_items"])},
        }

    return {
        "as_of": _now(),
        "items": totals["ig_items"] + totals["fb_items"],
        "instagram": {"items": totals["ig_items"], "saved": totals["saved"],
                      "shares": totals["shares"], "views": totals["views"],
                      "avg_saved": _avg(totals["saved"], totals["ig_items"]),
                      "avg_shares": _avg(totals["shares"], totals["ig_items"])},
        "facebook": {"items": totals["fb_items"], "follows": totals["follows"],
                     "shares_and_comments": totals["shares_and_comments"],
                     "avg_follows": _avg(totals["follows"], totals["fb_items"]),
                     "avg_shares_and_comments": _avg(
                         totals["shares_and_comments"], totals["fb_items"])},
        "split_by_ask": {
            "with_ask": group(groups["instagram"]["with_ask"],
                              groups["facebook"]["with_ask"]),
            "no_ask": group(groups["instagram"]["no_ask"],
                            groups["facebook"]["no_ask"]),
        },
    }


# ─────────────────────────── MAIN WORK ───────────────────────────

def _read_analytics(ch: str) -> dict:
    path = CHANNELS_DIR / ch / "analytics.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _write_analytics(ch: str, data: dict) -> None:
    """One atomic write: the daily hook can kill this process on a timeout."""
    path = CHANNELS_DIR / ch / "analytics.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def collect(ch: str, days: int = 28, limit: int = DEFAULT_LIMIT,
            write: bool = True) -> dict:
    """Read Meta numbers for one channel and store them in analytics.json."""
    cfg = channel_config(ch)
    info = {"channel": ch, "items": 0, "ig": 0, "fb": 0, "errors": 0,
            "note": "", "wrote": False, "first_error": ""}
    if not cfg["token"]:
        info["note"] = "no Meta token in .env - nothing to read"
        return info

    wanted = items_to_measure(ch, days, limit)
    if not wanted:
        info["note"] = f"no live Instagram or Facebook item in the last {days} days"
        return info

    old = _read_analytics(ch)
    old_items = ((old.get("meta") or {}).get("items") or {})
    measured: dict = {}
    since = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    until = int(datetime.now(timezone.utc).timestamp())

    for item in wanted:
        key = item["key"]
        prev = old_items.get(key) or {}
        rec = {"title": item["title"], "published_at": item["published_at"],
               "cta": {"instagram": has_ask(item["ig_caption"]),
                       "facebook": has_ask(item["fb_caption"])}}

        if item["ig_id"]:
            try:
                got = ig_media(item["ig_id"], cfg["token"])
                rec["instagram"] = {"id": item["ig_id"], "as_of": _now(), **got}
                info["ig"] += 1
            except Exception as e:   # keep the last good numbers for this item
                rec["instagram"] = prev.get("instagram") or {}
                rec.setdefault("errors", {})["instagram"] = str(e)[:160]
                info["first_error"] = info["first_error"] or str(e)[:160]
                info["errors"] += 1
            time.sleep(PAUSE_SECONDS)

        if item["fb_id"]:
            try:
                got = fb_reel(item["fb_id"], cfg["token"])
                rec["facebook"] = {"id": item["fb_id"], "as_of": _now(), **got}
                info["fb"] += 1
            except Exception as e:
                rec["facebook"] = prev.get("facebook") or {}
                rec.setdefault("errors", {})["facebook"] = str(e)[:160]
                info["first_error"] = info["first_error"] or str(e)[:160]
                info["errors"] += 1
            time.sleep(PAUSE_SECONDS)

        if rec.get("instagram") or rec.get("facebook"):
            measured[key] = rec
    info["items"] = len(measured)

    follows = {}
    if cfg["ig_id"]:
        try:
            follows["instagram"] = ig_account_follows(cfg["ig_id"], cfg["token"],
                                                      since, until)
        except Exception as e:
            follows["instagram"] = {"error": str(e)[:160]}
            info["errors"] += 1
    if cfg["page_id"]:
        try:
            follows["facebook"] = fb_page_follows(cfg["page_id"], cfg["token"],
                                                  since, until)
        except Exception as e:
            follows["facebook"] = {"error": str(e)[:160]}
            info["errors"] += 1

    if not measured:
        reason = info["first_error"] or "no answer from Meta"
        info["note"] = (f"every read failed ({reason})"
                        f"{_permission_hint(reason)}; kept the old numbers")
        return info

    data = dict(old)
    data.setdefault("channel", ch)
    data["meta"] = {"source": SOURCE, "as_of": _now(), "window_days": days,
                    "items": measured, "follows": follows,
                    "summary": summarize(measured), "notes": list(NOTES)}
    if write:
        _write_analytics(ch, data)
        info["wrote"] = True
    else:
        info["summary"] = data["meta"]["summary"]
    return info


def report(ch: str) -> None:
    data = _read_analytics(ch)
    meta = data.get("meta") or {}
    if not meta:
        print(f"{ch:16s} no meta section yet - run without --report first")
        return
    s = meta.get("summary") or {}
    ig = s.get("instagram") or {}
    fb = s.get("facebook") or {}
    print(f"{ch:16s} as_of={meta.get('as_of', '?')[:19]} items={s.get('items', 0)}")
    print(f"    instagram {ig.get('items', 0)} item(s): saved {ig.get('saved', 0)}, "
          f"shares {ig.get('shares', 0)}, views {ig.get('views', 0)}")
    print(f"    facebook  {fb.get('items', 0)} item(s): follows {fb.get('follows', 0)}, "
          f"comments+shares {fb.get('shares_and_comments', 0)}")
    split = s.get("split_by_ask") or {}
    for label in ("with_ask", "no_ask"):
        part = split.get(label) or {}
        pig = part.get("instagram") or {}
        pfb = part.get("facebook") or {}
        print(f"    {label:9s} ig saved/item {pig.get('avg_saved')} "
              f"shares/item {pig.get('avg_shares')} | fb follows/item "
              f"{pfb.get('avg_follows')} comments+shares/item "
              f"{pfb.get('avg_shares_and_comments')}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Read Instagram and Facebook item insights")
    ap.add_argument("--channel")
    ap.add_argument("--days", type=int, default=28)
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    ap.add_argument("--report", action="store_true", help="read stored numbers only")
    ap.add_argument("--dry-run", action="store_true", help="fetch and print, write nothing")
    args = ap.parse_args(argv)

    if args.report:
        for ch in ([args.channel] if args.channel else
                   [p.name for p in sorted(CHANNELS_DIR.iterdir())
                    if p.is_dir() and not p.name.startswith("_")]):
            report(ch)
        return 0

    chans = [args.channel] if args.channel else channels_with_meta()
    failures = 0
    for ch in chans:
        try:
            info = collect(ch, days=args.days, limit=args.limit,
                           write=not args.dry_run)
            line = (f"{ch:16s} items={info['items']} ig={info['ig']} fb={info['fb']}")
            if info.get("wrote"):
                line += " -> analytics.json"
            if info.get("note"):
                line += f" - {info['note']}"
            print(line)
            if args.dry_run and info.get("summary"):
                s = info["summary"]
                print(f"    saved={s['instagram']['saved']} "
                      f"shares={s['instagram']['shares']} "
                      f"fb_follows={s['facebook']['follows']}")
        except Exception as e:
            print(f"{ch:16s} ERROR: {str(e)[:200]}")
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
