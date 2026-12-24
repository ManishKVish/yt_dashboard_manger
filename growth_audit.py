#!/usr/bin/env python3
"""growth_audit.py — generic, data-driven 8-phase social media growth audit.

Reads channels/<channel>/analytics.json (written by yt_analytics.py from the
YouTube Analytics API) plus optional Instagram/Facebook exports, and produces a
Markdown report. Never invents numbers: every metric is either computed from the
supplied data or reported as "missing".

Usage:
  python growth_audit.py --channel sharper_daily --out report.md
      # reads channels/sharper_daily/analytics.json + queue_database.json

  python growth_audit.py --channel sharper_daily --analytics channels/sharper_daily/analytics.json \\
      --instagram exports/ig.csv --facebook exports/fb.csv --out report.md

  python growth_audit.py --channel "My Channel" --youtube exports/yt.csv --out report.md
      # legacy path: a YouTube Studio CSV export still works

  python growth_audit.py --channel sharper_daily --out report.md
      # no analytics.json -> honest "no data" report
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _read_csv(path):
    if not path or not Path(path).exists():
        return [], []
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = [r for r in reader]
            headers = reader.fieldnames or []
            return headers, rows
    except Exception as e:
        return [], [{"_error": str(e)}]


def _read_json(path):
    if not path or not Path(path).exists():
        return None
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as e:
        return {"_error": str(e)}


def _norm(s):
    return (s or "").strip().lower().replace(" ", "_").replace("-", "_")


def _find_col(headers, *needles):
    """Return the first header whose normalized name contains any needle."""
    nh = [_norm(h) for h in headers]
    for needle in needles:
        n = _norm(needle)
        for i, h in enumerate(nh):
            if n in h:
                return headers[i]
    return None


def _to_float(v):
    if v is None:
        return None
    s = str(v).strip().replace(",", "").replace("%", "").strip()
    if s == "" or s.lower() in ("n/a", "none", "null", "-", "—"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _to_int(v):
    f = _to_float(v)
    return int(f) if f is not None else None


def _safe_div(a, b):
    if a is None or b in (None, 0):
        return None
    return a / b


def _fmt(v, suffix="", decimals=2):
    if v is None:
        return "— (missing)"
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return "— (missing)"
        return f"{v:,.{decimals}f}{suffix}"
    return f"{v}{suffix}"


def _pct(v):
    return _fmt(v, "%", 2) if v is not None else "— (missing)"


def _md_table(headers, rows):
    if not rows:
        return "_No rows._"
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(h, "")) for h in headers) + " |")
    return "\n".join(out)


def _load_queue(path):
    if not path or not Path(path).exists():
        return []
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _slug(name):
    return (name or "").strip().lower().replace(" ", "_").replace("-", "_")


def _channel_dir(slug):
    return BASE_DIR / "channels" / _slug(slug)


def find_analytics(channel, analytics_path=None):
    """Return the analytics.json path for a channel folder, name, handle or path."""
    if analytics_path:
        p = Path(analytics_path)
        if p.is_dir():
            p = p / "analytics.json"
        if not p.exists():
            raise SystemExit(f"analytics file not found: {p}")
        return p
    direct = _channel_dir(channel) / "analytics.json"
    if direct.exists():
        return direct
    # Fall back to a scan: match the folder, the stored channel field, title or handle.
    want = _slug(channel)
    root = BASE_DIR / "channels"
    for p in sorted(root.glob("*/analytics.json")):
        if p.parent.name == want:
            return p
        data = _read_json(p) or {}
        if _slug(str(data.get("channel", ""))) == want:
            return p
        info = _read_json(p.parent / "channel_info.json") or {}
        for key in ("title", "handle", "folder", "channel_id"):
            if _slug(str(info.get(key, ""))) == want:
                return p
    return None


def _video_titles(slug):
    """videoId -> title, taken from the channel queue (live_urls.youtube.id)."""
    titles = {}
    for item in _load_queue(_channel_dir(slug) / "queue_database.json"):
        yt = (item.get("live_urls") or {}).get("youtube") or {}
        vid = yt.get("id") if isinstance(yt, dict) else None
        if vid:
            titles[vid] = (item.get("yt_title") or item.get("title") or "").strip()
    return titles


class Audit:
    def __init__(self, channel, yt_path, ig_path, fb_path, queue_path, out_path,
                 analytics_path=None):
        self.channel = channel
        self.yt_path = yt_path
        self.ig_path = ig_path
        self.fb_path = fb_path
        self.queue_path = queue_path
        self.out_path = out_path
        # channels/<slug>/analytics.json from yt_analytics.py is the YouTube source
        # of record. A CSV export stays supported as a fallback.
        self.analytics_path = find_analytics(channel, analytics_path)
        self.analytics = _read_json(self.analytics_path) if self.analytics_path else None
        if self.analytics and self.analytics.get("_error"):
            self.analytics = None
        self.slug = (
            (self.analytics or {}).get("channel")
            or (self.analytics_path.parent.name if self.analytics_path else None)
            or _slug(channel)
        )
        if not queue_path:
            queue_path = _channel_dir(self.slug) / "queue_database.json"
        self.queue_path = queue_path
        self.channel_info = _read_json(_channel_dir(self.slug) / "channel_info.json") or {}
        self.titles = _video_titles(self.slug)
        self.yt_headers, self.yt_rows = _read_csv(yt_path)
        self.ig_headers, self.ig_rows = _read_csv(ig_path)
        self.ig_json = _read_json(ig_path) if (ig_path and Path(ig_path).suffix.lower() == ".json") else None
        self.fb_headers, self.fb_rows = _read_csv(fb_path)
        self.fb_json = _read_json(fb_path) if (fb_path and Path(fb_path).suffix.lower() == ".json") else None
        self.queue = _load_queue(queue_path)
        self.lines = []

    def w(self, s=""):
        self.lines.append(s)

    def section(self, title):
        self.w(f"\n## {title}\n")

    def has_an(self):
        return bool(self.analytics) and bool(self.analytics.get("videos"))

    def has_yt(self):
        return bool(self.yt_rows) and not (len(self.yt_rows) == 1 and "_error" in self.yt_rows[0])

    def has_ig(self):
        return bool(self.ig_rows) and not (len(self.ig_rows) == 1 and "_error" in self.ig_rows[0])

    def has_fb(self):
        return bool(self.fb_rows) and not (len(self.fb_rows) == 1 and "_error" in self.fb_rows[0])

    def phase1_profile(self):
        self.section("Phase 1 — Channel Profile & Branding")
        info = self.channel_info or {}
        title = info.get("title")
        handle = info.get("handle")
        self.w("Data source: `channel_info.json` (from youtube.channels.list) plus the public profile.")
        self.w("")
        self.w("| Item | Status |")
        self.w("| --- | --- |")
        self.w(f"| Channel name | {title or self.channel} |")
        self.w(f"| Handle / URL | {handle} |" if handle
               else "| Handle / URL | — (missing; provide for public profile audit) |")
        self.w(f"| Channel id | {info.get('channel_id')} |" if info.get("channel_id")
               else "| Channel id | — (missing) |")
        self.w("| Bio / description | — (missing) |")
        self.w("| Banner / profile picture | — (missing) |")
        self.w("| Links in bio | — (missing) |")
        self.w("| Verification / category | — (missing) |")
        self.w("")
        self.w("Findings: name, handle and id are confirmed by the API. Bio, banner, bio links "
               "and category are not in the API output, so they stay missing until read from the "
               "public profile.")

    def phase2_content(self):
        self.section("Phase 2 — Content Inventory")
        if self.queue:
            statuses = {}
            for it in self.queue:
                s = it.get("status", "?")
                statuses[s] = statuses.get(s, 0) + 1
            self.w(f"Queue items found: **{len(self.queue)}**")
            self.w("")
            self.w("| Status | Count |")
            self.w("| --- | --- |")
            for s, c in sorted(statuses.items()):
                self.w(f"| {s} | {c} |")
            self.w("")
            platforms = {}
            for it in self.queue:
                for p, v in (it.get("live_urls") or {}).items():
                    if v:
                        platforms[p] = platforms.get(p, 0) + 1
            if platforms:
                self.w("Live platform counts:")
                self.w("")
                self.w("| Platform | Items live |")
                self.w("| --- | --- |")
                for p, c in sorted(platforms.items()):
                    self.w(f"| {p} | {c} |")
                self.w("")
            # content types
            types = {}
            for it in self.queue:
                t = it.get("type") or it.get("content_type") or "unknown"
                types[t] = types.get(t, 0) + 1
            self.w("Content types:")
            self.w("")
            self.w("| Type | Count |")
            self.w("| --- | --- |")
            for t, c in sorted(types.items(), key=lambda x: -x[1]):
                self.w(f"| {t} | {c} |")
            self.w("")
        else:
            self.w("No queue file provided. Content inventory unavailable.")
            self.w("")
        # From exports
        if self.has_yt():
            self.w(f"YouTube export rows: {len(self.yt_rows)}")
        if self.has_ig():
            self.w(f"Instagram export rows: {len(self.ig_rows)}")
        if self.has_fb():
            self.w(f"Facebook export rows: {len(self.fb_rows)}")
        if not (self.has_yt() or self.has_ig() or self.has_fb() or self.queue):
            self.w("No data provided. Nothing to inventory.")

    def _an_metrics(self):
        """YouTube metrics from channels/<slug>/analytics.json."""
        videos = (self.analytics or {}).get("videos") or {}
        if not videos:
            return None

        counts = {"views", "likes", "comments", "shares", "subscribersGained",
                  "videoThumbnailImpressions"}

        def total(key):
            vals = [_to_float(rec.get(key)) for rec in videos.values()]
            vals = [v for v in vals if v is not None]
            if not vals:
                return None
            s = sum(vals)
            return int(round(s)) if key in counts else s

        def mean(key):
            vals = [_to_float(rec.get(key)) for rec in videos.values()]
            vals = [v for v in vals if v is not None]
            return (sum(vals) / len(vals)) if vals else None

        views = {vid: (_to_int(rec.get("views")) or 0) for vid, rec in videos.items()}
        ranked = sorted(views.items(), key=lambda kv: kv[1], reverse=True)
        title = lambda vid: (self.titles.get(vid) or vid)[:60]
        minutes = total("estimatedMinutesWatched")
        # Reach fields appear only after yt_reach.py has run (bulk report).
        total_imp = total("videoThumbnailImpressions")
        imp_sum, ctr_x_imp = 0.0, 0.0
        for rec in videos.values():
            imp = _to_float(rec.get("videoThumbnailImpressions"))
            ctr = _to_float(rec.get("videoThumbnailImpressionsClickRate"))
            if imp and ctr is not None:
                imp_sum += imp
                ctr_x_imp += imp * ctr
        blended_ctr = (ctr_x_imp / imp_sum) if imp_sum else None
        top10 = ranked[:10]
        retention = []
        for vid, _v in top10:
            rec = videos.get(vid) or {}
            pct = _to_float(rec.get("averageViewPercentage"))
            views_n = int(_to_int(rec.get("views")) or 0)
            if pct is not None and views_n > 0:
                retention.append((title(vid), views_n, pct))
        return {
            "source": "analytics",
            "rows": len(videos),
            "fetched_at": (self.analytics or {}).get("fetched_at"),
            "window_days": (self.analytics or {}).get("window_days"),
            "reach_as_of": ((self.analytics or {}).get("reach") or {}).get("as_of", ""),
            "reach_days": ((self.analytics or {}).get("reach") or {}).get("window_days"),
            "total_views": total("views"),
            "total_impressions": total_imp,
            "avg_ctr": blended_ctr,
            "avg_view_duration": mean("averageViewDuration"),
            "avg_view_percentage": mean("averageViewPercentage"),
            "total_watch_time": (minutes / 60.0) if minutes is not None else None,
            "total_subs": total("subscribersGained"),
            "total_likes": total("likes"),
            "total_comments": total("comments"),
            "total_shares": total("shares"),
            "top": [(title(vid), v) for vid, v in ranked[:5]],
            "bottom": [(title(vid), v) for vid, v in ranked[-5:][::-1]],
            "views_list": list(views.values()),
            "retention": retention,
            "curves": (self.analytics or {}).get("retention") or {},
        }

    def _yt_metrics(self):
        if self.has_an():
            return self._an_metrics()
        if not self.has_yt():
            return None
        h = self.yt_headers
        col_views = _find_col(h, "views")
        col_imp = _find_col(h, "impressions")
        col_ctr = _find_col(h, "click-through", "ctr", "click through rate")
        col_avd = _find_col(h, "average view duration", "avg view duration", "average_view_duration")
        col_wt = _find_col(h, "watch time", "watch_time", "watchtime")
        col_subs = _find_col(h, "subscribers", "subscribers gained")
        col_likes = _find_col(h, "likes")
        col_comments = _find_col(h, "comments")
        col_shares = _find_col(h, "shares")
        col_title = _find_col(h, "video title", "title", "video")
        col_date = _find_col(h, "publish time", "published", "date")
        views = [_to_int(r.get(col_views)) for r in self.yt_rows if col_views]
        views = [v for v in views if v is not None]
        total_views = sum(views) if views else None
        imps = [_to_int(r.get(col_imp)) for r in self.yt_rows if col_imp]
        imps = [v for v in imps if v is not None]
        total_imp = sum(imps) if imps else None
        ctrs = [_to_float(r.get(col_ctr)) for r in self.yt_rows if col_ctr]
        ctrs = [v for v in ctrs if v is not None]
        avg_ctr = (sum(ctrs) / len(ctrs)) if ctrs else None
        avds = [_to_float(r.get(col_avd)) for r in self.yt_rows if col_avd]
        avds = [v for v in avds if v is not None]
        avg_avd = (sum(avds) / len(avds)) if avds else None
        wts = [_to_float(r.get(col_wt)) for r in self.yt_rows if col_wt]
        wts = [v for v in wts if v is not None]
        total_wt = sum(wts) if wts else None
        subs = [_to_int(r.get(col_subs)) for r in self.yt_rows if col_subs]
        subs = [v for v in subs if v is not None]
        total_subs = sum(subs) if subs else None
        likes = [_to_int(r.get(col_likes)) for r in self.yt_rows if col_likes]
        likes = [v for v in likes if v is not None]
        total_likes = sum(likes) if likes else None
        comments = [_to_int(r.get(col_comments)) for r in self.yt_rows if col_comments]
        comments = [v for v in comments if v is not None]
        total_comments = sum(comments) if comments else None
        shares = [_to_int(r.get(col_shares)) for r in self.yt_rows if col_shares]
        shares = [v for v in shares if v is not None]
        total_shares = sum(shares) if shares else None
        # top/bottom
        top = []
        if col_views and col_title:
            sorted_rows = sorted(self.yt_rows, key=lambda r: _to_int(r.get(col_views)) or 0, reverse=True)
            for r in sorted_rows[:5]:
                top.append((r.get(col_title, "")[:60], _to_int(r.get(col_views))))
        bottom = []
        if col_views and col_title:
            sorted_rows = sorted(self.yt_rows, key=lambda r: _to_int(r.get(col_views)) or 0)
            for r in sorted_rows[:5]:
                bottom.append((r.get(col_title, "")[:60], _to_int(r.get(col_views))))
        return {
            "source": "csv",
            "rows": len(self.yt_rows),
            "cols_found": {
                "views": col_views, "impressions": col_imp, "ctr": col_ctr,
                "avg_view_duration": col_avd, "watch_time": col_wt,
                "subscribers": col_subs, "likes": col_likes, "comments": col_comments,
                "shares": col_shares, "title": col_title, "date": col_date,
            },
            "total_views": total_views, "total_impressions": total_imp,
            "avg_ctr": avg_ctr, "avg_view_duration": avg_avd,
            "total_watch_time": total_wt, "total_subs": total_subs,
            "total_likes": total_likes, "total_comments": total_comments,
            "total_shares": total_shares, "top": top, "bottom": bottom,
            "views_list": views,
        }

    def phase3_youtube(self):
        self.section("Phase 3 — YouTube Performance")
        m = self._yt_metrics()
        if m is None:
            if self.analytics:
                self.w("`analytics.json` holds no video rows: this channel has no YouTube "
                       "video with data in the window yet.")
                self.w("")
                return
            self.w("No YouTube analytics for this channel. Phase skipped (no data).")
            self.w("")
            self.w("To complete: run `python yt_analytics.py --channel <channel>` to write "
                   "`channels/<channel>/analytics.json`, then run this audit again.")
            return
        if m["source"] == "analytics":
            rel = self.analytics_path.relative_to(BASE_DIR) if self.analytics_path else "analytics.json"
            self.w(f"Data source: `{str(rel).replace(chr(92), '/')}` "
                   f"(window {m['window_days']}d, fetched {m['fetched_at']}).")
            self.w(f"Videos with rows: **{m['rows']}**")
            self.w("")
        else:
            self.w(f"Data source: CSV export, rows (videos) **{m['rows']}**")
            self.w("")
            self.w("Columns matched:")
            self.w("")
            for k, v in m["cols_found"].items():
                self.w(f"- {k}: `{v}`" if v else f"- {k}: **missing**")
            self.w("")
        self.w("| Metric | Value |")
        self.w("| --- | --- |")
        self.w(f"| Total views | {_fmt(m['total_views'])} |")
        self.w(f"| Total impressions | {_fmt(m['total_impressions'])} |")
        self.w(f"| Blended CTR (weighted by impressions) | {_pct(m['avg_ctr'])} |")
        self.w(f"| Avg view duration (s) | {_fmt(m['avg_view_duration'], 's', 1)} |")
        self.w(f"| Total watch time (h) | {_fmt(m['total_watch_time'], '', 2)} |")
        self.w(f"| Subscribers gained | {_fmt(m['total_subs'])} |")
        self.w(f"| Total likes | {_fmt(m['total_likes'])} |")
        self.w(f"| Total comments | {_fmt(m['total_comments'])} |")
        self.w(f"| Total shares | {_fmt(m['total_shares'])} |")
        self.w("")
        if m["source"] == "analytics" and m["total_impressions"] is None:
            self.w("Impressions and CTR: **not available yet**. The query API refuses reach "
                   "metrics; the numbers come from the bulk reach report that `yt_reach.py` "
                   "collects. Run `python yt_reach.py` and check again after the first daily "
                   "report file appears.")
            self.w("")
        if m["source"] == "analytics" and m["total_impressions"] is not None:
            self.w(f"Reach numbers come from the bulk reach report (last {m['reach_days'] or '?'} "
                   f"days, {m['reach_as_of'] or 'unknown'}). CTR is weighted by impressions, "
                   "not a plain average of videos.")
            self.w("")
        if m["source"] == "analytics" and m["retention"]:
            self.w("Top 10 by views, with average share of the video watched:")
            self.w("")
            self.w("| Title | Views | Viewed on average |")
            self.w("| --- | --- | --- |")
            for t, v, p in m["retention"]:
                self.w(f"| {t} | {_fmt(v)} | {_fmt(p, '%', 1)} |")
            self.w("")
            if not m["curves"]:
                self.w("Retention curve by elapsed time: no rows returned. The API accepted the "
                       "query but has no data at these view counts.")
                self.w("")
        if m["total_views"] and m["total_impressions"]:
            overall_ctr = m["total_views"] / m["total_impressions"] * 100
            self.w(f"Overall views/impressions ratio: {_fmt(overall_ctr, '%', 2)}")
            self.w("")
        if m["views_list"]:
            avg_v = sum(m["views_list"]) / len(m["views_list"])
            self.w(f"Average views per video: {_fmt(avg_v, '', 1)}")
            self.w(f"Median views per video: {_fmt(sorted(m['views_list'])[len(m['views_list'])//2], '', 1)}")
            self.w("")
        if m["top"] and m["source"] != "analytics":
            self.w("Top 5 by views:")
            self.w("")
            self.w("| Title | Views |")
            self.w("| --- | --- |")
            for t, v in m["top"]:
                self.w(f"| {t} | {_fmt(v)} |")
            self.w("")
        if m["bottom"]:
            self.w("Bottom 5 by views:")
            self.w("")
            self.w("| Title | Views |")
            self.w("| --- | --- |")
            for t, v in m["bottom"]:
                self.w(f"| {t} | {_fmt(v)} |")
            self.w("")

    def _ig_metrics(self):
        if not self.has_ig():
            return None
        h = self.ig_headers
        col_reach = _find_col(h, "reach")
        col_plays = _find_col(h, "plays", "views")
        col_saves = _find_col(h, "saves")
        col_shares = _find_col(h, "shares")
        col_follows = _find_col(h, "follows", "follower")
        col_comments = _find_col(h, "comments")
        col_likes = _find_col(h, "likes")
        col_title = _find_col(h, "caption", "title", "media", "reel")
        reach = [_to_int(r.get(col_reach)) for r in self.ig_rows if col_reach]
        reach = [v for v in reach if v is not None]
        plays = [_to_int(r.get(col_plays)) for r in self.ig_rows if col_plays]
        plays = [v for v in plays if v is not None]
        saves = [_to_int(r.get(col_saves)) for r in self.ig_rows if col_saves]
        saves = [v for v in saves if v is not None]
        shares = [_to_int(r.get(col_shares)) for r in self.ig_rows if col_shares]
        shares = [v for v in shares if v is not None]
        follows = [_to_int(r.get(col_follows)) for r in self.ig_rows if col_follows]
        follows = [v for v in follows if v is not None]
        comments = [_to_int(r.get(col_comments)) for r in self.ig_rows if col_comments]
        comments = [v for v in comments if v is not None]
        likes = [_to_int(r.get(col_likes)) for r in self.ig_rows if col_likes]
        likes = [v for v in likes if v is not None]
        return {
            "rows": len(self.ig_rows),
            "cols_found": {
                "reach": col_reach, "plays": col_plays, "saves": col_saves,
                "shares": col_shares, "follows": col_follows, "comments": col_comments,
                "likes": col_likes, "title": col_title,
            },
            "total_reach": sum(reach) if reach else None,
            "total_plays": sum(plays) if plays else None,
            "total_saves": sum(saves) if saves else None,
            "total_shares": sum(shares) if shares else None,
            "total_follows": sum(follows) if follows else None,
            "total_comments": sum(comments) if comments else None,
            "total_likes": sum(likes) if likes else None,
            "save_rate": (_safe_div(sum(saves) if saves else None, sum(plays) if plays else None) or 0) * 100 if (saves and plays) else None,
            "share_rate": (_safe_div(sum(shares) if shares else None, sum(plays) if plays else None) or 0) * 100 if (shares and plays) else None,
        }

    def phase4_instagram(self):
        self.section("Phase 4 — Instagram Performance")
        m = self._ig_metrics()
        if m is None:
            self.w("No Instagram export provided. Phase skipped (no data).")
            self.w("")
            self.w("To complete: export Reels insights from Instagram (Professional Dashboard → Export).")
            return
        self.w(f"Rows in export: **{m['rows']}**")
        self.w("")
        for k, v in m["cols_found"].items():
            self.w(f"- {k}: `{v}`" if v else f"- {k}: **missing**")
        self.w("")
        self.w("| Metric | Value |")
        self.w("| --- | --- |")
        self.w(f"| Total reach | {_fmt(m['total_reach'])} |")
        self.w(f"| Total plays | {_fmt(m['total_plays'])} |")
        self.w(f"| Total saves | {_fmt(m['total_saves'])} |")
        self.w(f"| Total shares | {_fmt(m['total_shares'])} |")
        self.w(f"| Total follows from Reels | {_fmt(m['total_follows'])} |")
        self.w(f"| Total comments | {_fmt(m['total_comments'])} |")
        self.w(f"| Total likes | {_fmt(m['total_likes'])} |")
        self.w(f"| Save rate (saves/plays) | {_pct(m['save_rate'])} |")
        self.w(f"| Share rate (shares/plays) | {_pct(m['share_rate'])} |")
        self.w("")

    def _fb_metrics(self):
        if not self.has_fb():
            return None
        h = self.fb_headers
        col_reach = _find_col(h, "reach")
        col_views = _find_col(h, "views", "plays")
        col_shares = _find_col(h, "shares")
        col_comments = _find_col(h, "comments")
        col_likes = _find_col(h, "likes", "reactions")
        col_clicks = _find_col(h, "clicks", "link clicks")
        reach = [_to_int(r.get(col_reach)) for r in self.fb_rows if col_reach]
        reach = [v for v in reach if v is not None]
        views = [_to_int(r.get(col_views)) for r in self.fb_rows if col_views]
        views = [v for v in views if v is not None]
        shares = [_to_int(r.get(col_shares)) for r in self.fb_rows if col_shares]
        shares = [v for v in shares if v is not None]
        comments = [_to_int(r.get(col_comments)) for r in self.fb_rows if col_comments]
        comments = [v for v in comments if v is not None]
        likes = [_to_int(r.get(col_likes)) for r in self.fb_rows if col_likes]
        likes = [v for v in likes if v is not None]
        clicks = [_to_int(r.get(col_clicks)) for r in self.fb_rows if col_clicks]
        clicks = [v for v in clicks if v is not None]
        return {
            "rows": len(self.fb_rows),
            "cols_found": {
                "reach": col_reach, "views": col_views, "shares": col_shares,
                "comments": col_comments, "likes": col_likes, "clicks": col_clicks,
            },
            "total_reach": sum(reach) if reach else None,
            "total_views": sum(views) if views else None,
            "total_shares": sum(shares) if shares else None,
            "total_comments": sum(comments) if comments else None,
            "total_likes": sum(likes) if likes else None,
            "total_clicks": sum(clicks) if clicks else None,
        }

    def phase5_facebook(self):
        self.section("Phase 5 — Facebook Performance")
        m = self._fb_metrics()
        if m is None:
            self.w("No Facebook export provided. Phase skipped (no data).")
            self.w("")
            self.w("To complete: export Page insights from Facebook (Meta Business Suite → Export).")
            return
        self.w(f"Rows in export: **{m['rows']}**")
        self.w("")
        for k, v in m["cols_found"].items():
            self.w(f"- {k}: `{v}`" if v else f"- {k}: **missing**")
        self.w("")
        self.w("| Metric | Value |")
        self.w("| --- | --- |")
        self.w(f"| Total reach | {_fmt(m['total_reach'])} |")
        self.w(f"| Total views | {_fmt(m['total_views'])} |")
        self.w(f"| Total shares | {_fmt(m['total_shares'])} |")
        self.w(f"| Total comments | {_fmt(m['total_comments'])} |")
        self.w(f"| Total likes/reactions | {_fmt(m['total_likes'])} |")
        self.w(f"| Total link clicks | {_fmt(m['total_clicks'])} |")
        self.w("")

    def phase6_engagement(self):
        self.section("Phase 6 — Engagement & Audience")
        yt = self._yt_metrics()
        ig = self._ig_metrics()
        fb = self._fb_metrics()
        self.w("Cross-platform totals (only where data exists):")
        self.w("")
        self.w("| Platform | Views/Plays/Reach | Engagement (likes+comments+shares) |")
        self.w("| --- | --- | --- |")
        if yt:
            eng = (yt["total_likes"] or 0) + (yt["total_comments"] or 0) + (yt["total_shares"] or 0)
            self.w(f"| YouTube | {_fmt(yt['total_views'])} views | {_fmt(eng)} |")
        if ig:
            eng = (ig["total_likes"] or 0) + (ig["total_comments"] or 0) + (ig["total_shares"] or 0)
            self.w(f"| Instagram | {_fmt(ig['total_plays'])} plays | {_fmt(eng)} |")
        if fb:
            eng = (fb["total_likes"] or 0) + (fb["total_comments"] or 0) + (fb["total_shares"] or 0)
            self.w(f"| Facebook | {_fmt(fb['total_views'])} views | {_fmt(eng)} |")
        if not (yt or ig or fb):
            self.w("| — | no data | no data |")
        self.w("")
        self.w("Audience demographics: not available in standard exports. "
               "Requires YouTube Studio audience tab / IG Insights audience. "
               "Marked missing.")
        self.w("")
        self.w("Follower conversion: not computable without follower-gain per video. Marked missing.")

    def phase7_competitor(self):
        self.section("Phase 7 — Competitor & Gap Analysis")
        self.w("Competitor list not provided. Phase cannot be scored honestly.")
        self.w("")
        self.w("To complete: provide 3-5 competitor channel URLs/handles in your niche. "
               "I will compare posting frequency, formats, hooks, and engagement.")
        self.w("")
        self.w("Internal gap analysis (from queue data):")
        if self.queue:
            missing_plat = {}
            for it in self.queue:
                for p in ("youtube", "facebook", "instagram", "telegram"):
                    if not (it.get("live_urls") or {}).get(p):
                        missing_plat[p] = missing_plat.get(p, 0) + 1
            if missing_plat:
                self.w("")
                self.w("| Platform | Items missing |")
                self.w("| --- | --- |")
                for p, c in sorted(missing_plat.items()):
                    self.w(f"| {p} | {c} |")
                self.w("")
            else:
                self.w("All queued items are in sync across platforms.")
        else:
            self.w("No queue data provided.")

    def phase8_action_plan(self):
        self.section("Phase 8 — Action Plan")
        self.w("Recommendations are based ONLY on the data above. "
               "Where data is missing, the recommendation is to collect that data first.")
        self.w("")
        recs = []
        yt = self._yt_metrics()
        ig = self._ig_metrics()
        fb = self._fb_metrics()
        if yt and yt.get("source") != "analytics" and yt["avg_ctr"] is not None and yt["avg_ctr"] < 4:
            recs.append("YouTube CTR is below 4% — test new thumbnail styles and titles before increasing volume.")
        if yt and yt["avg_view_duration"] is not None and yt["avg_view_duration"] < 15:
            recs.append("Average view duration under 15s — strengthen the first 3 seconds (hook).")
        if yt and yt.get("avg_view_percentage") is not None and yt["avg_view_percentage"] < 50:
            recs.append(f"Average viewed is {yt['avg_view_percentage']:.1f}% of the video — "
                        "most viewers leave before the payoff, so shorten the build-up.")
        if yt and yt.get("source") == "analytics" and yt["total_impressions"] is None:
            recs.append("Impressions and CTR are still unmeasured: the query API has no reach "
                        "report, so run `python yt_reach.py` until the first bulk report lands. "
                        "Until then, thumbnail and title changes cannot be judged.")
        if yt and yt.get("total_impressions") and yt.get("avg_ctr") is not None \
                and yt["avg_ctr"] < 4:
            recs.append(f"Blended thumbnail CTR is {yt['avg_ctr']:.2f}% on "
                        f"{_fmt(yt['total_impressions'])} impressions — below 4%, so the "
                        "thumbnail and title lose most of the reach. Change those first.")
        if ig and ig["save_rate"] is not None and ig["save_rate"] < 1:
            recs.append("Instagram save rate under 1% — add save-worthy value (tips, lists, how-to).")
        if ig and ig["total_follows"] is not None and ig["total_follows"] == 0:
            recs.append("No follower conversion from Reels — add a follow CTA in the first 2 seconds.")
        if not (yt or ig or fb):
            recs.append("No analytics provided: run one post cycle, then export YouTube Studio + IG Insights + FB Insights, and re-run this script.")
        if not recs:
            recs.append("Data is too thin to give specific recommendations. Collect at least 2 weeks of exports first.")
        for i, r in enumerate(recs, 1):
            self.w(f"{i}. {r}")
        self.w("")
        self.w("Next data to collect:")
        self.w("- `python yt_analytics.py` on a schedule: views, watch time, retention per video.")
        self.w("- `python yt_reach.py` daily: impressions and CTR from the bulk reach report.")
        self.w("- Instagram Insights export: reach, plays, saves, shares, follows per Reel.")
        self.w("- Facebook Page Insights export: reach, views, shares, comments.")
        self.w("- Channel URLs/handles + competitor list for profile and competitor phases.")

    def _rel(self, p):
        if not p:
            return "none"
        try:
            return str(Path(p).resolve().relative_to(BASE_DIR)).replace("\\", "/")
        except Exception:
            return str(p)

    def run(self):
        name = (self.channel_info or {}).get("title")
        heading = f"{name} ({self.slug})" if name and _slug(name) != self.slug else self.slug
        self.w(f"# Growth Audit — {heading}")
        self.w("")
        self.w(f"Generated by `growth_audit.py`. Data sources:")
        self.w(f"- YouTube analytics: `{self._rel(self.analytics_path)}`")
        self.w(f"- YouTube CSV export (legacy): `{self._rel(self.yt_path)}`")
        self.w(f"- Instagram: `{self._rel(self.ig_path)}`")
        self.w(f"- Facebook: `{self._rel(self.fb_path)}`")
        self.w(f"- Queue: `{self._rel(self.queue_path)}`")
        self.w("")
        self.w("Rule: no number is invented. Missing data is marked `— (missing)`.")
        self.phase1_profile()
        self.phase2_content()
        self.phase3_youtube()
        self.phase4_instagram()
        self.phase5_facebook()
        self.phase6_engagement()
        self.phase7_competitor()
        self.phase8_action_plan()
        out = "\n".join(self.lines) + "\n"
        Path(self.out_path).write_text(out, encoding="utf-8")
        print(f"Wrote {self.out_path} ({len(self.lines)} lines)")


def main():
    ap = argparse.ArgumentParser(description="Generic 8-phase social media growth audit")
    ap.add_argument("--channel", required=True,
                    help="Channel folder, name or handle (e.g. sharper_daily)")
    ap.add_argument("--analytics",
                    help="analytics.json path (default: channels/<channel>/analytics.json)")
    ap.add_argument("--youtube", help="legacy YouTube Studio export CSV")
    ap.add_argument("--instagram", help="Instagram Insights export CSV/JSON")
    ap.add_argument("--facebook", help="Facebook Page Insights export CSV/JSON")
    ap.add_argument("--queue", help="queue_database.json path for content inventory"
                                    " (default: channels/<channel>/queue_database.json)")
    ap.add_argument("--out", default="growth_audit_report.md", help="Output Markdown path")
    args = ap.parse_args()
    audit = Audit(args.channel, args.youtube, args.instagram, args.facebook, args.queue,
                  args.out, args.analytics)
    if not audit.analytics_path and not audit.yt_path:
        raise SystemExit(
            f"no analytics found for {args.channel}: expected "
            f"channels/{_slug(args.channel)}/analytics.json (run yt_analytics.py first)"
        )
    audit.run()


if __name__ == "__main__":
    main()
