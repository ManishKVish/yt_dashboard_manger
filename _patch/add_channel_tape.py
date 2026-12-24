#!/usr/bin/env python3
"""Add the all-channel tape to video_intelligence.py and the hub tab.

Adds only. Each anchor must appear the expected number of times, or the
script stops before it writes anything. A backup is taken first.
"""
from __future__ import annotations

import py_compile
import shutil
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
HUB = BASE / "channel_hub_web.py"
MOD = BASE / "video_intelligence.py"
STAMP = time.strftime("%Y%m%d_%H%M%S")


def read_text(path: Path) -> tuple[str, bool, bool]:
    raw = path.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    if bom:
        raw = raw[3:]
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    return text.replace("\r\n", "\n"), crlf, bom


def write_text(path: Path, text: str, crlf: bool, bom: bool) -> None:
    if crlf:
        text = text.replace("\n", "\r\n")
    data = text.encode("utf-8")
    if bom:
        data = b"\xef\xbb\xbf" + data
    path.write_bytes(data)


def sub(text: str, old: str, new: str, label: str, count: int = 1) -> str:
    found = text.count(old)
    if found != count:
        raise SystemExit(f"[stop] {label}: anchor found {found} times, expected {count}")
    print(f"  ok  {label}")
    return text.replace(old, new, count)


# ---------------------------------------------------------------- module part
MATRIX_HELPERS = '''

def _measured_sum(measured_videos, field):
    """Sum one field over the measured videos. None when nothing is measured."""
    if not measured_videos:
        return None
    return sum(int(v.get(field) or 0) for v in measured_videos)


def _blind_platforms(platforms) -> list:
    """Target platforms that have posts but no numbers."""
    return [PLATFORM_TITLES[n] for n, p in platforms.items()
            if p["target"] and p["posted"] and not p["measured"]]


def _gap_line(measured_videos, platforms) -> str:
    """One short sentence: the biggest gap the numbers show for this channel."""
    blind = _blind_platforms(platforms)
    if not measured_videos:
        if blind:
            return "No numbers yet. Blind on " + ", ".join(blind) + "."
        return "No numbers yet: nothing measured on this channel."
    high_ret = [v for v in measured_videos
                if (v["avg_view_percent"] or 0) >= 60 and (v["views"] or 0) < 50]
    if len(high_ret) >= 3:
        return "Reach: viewers stay, too few arrive. Change the title and the cover."
    early = [v for v in measured_videos if (v["avg_view_percent"] or 100) < 35]
    if len(early) >= 3:
        return "First seconds: viewers leave early. Cut the opening."
    if sum(v["shares"] or 0 for v in measured_videos) == 0:
        return "No shares. Nothing asks for one."
    if blind:
        return "Blind on " + ", ".join(blind) + ": the right is missing."
    return "No clear gap in the numbers yet."


def _matrix_row(channel, videos, measured_videos, platforms, channel_median) -> dict:
    """One row of the tape: this channel in one line."""
    pool = measured_videos or [v for v in videos if v["views"] is not None]
    best = max(pool, key=lambda v: v["views"] or 0) if pool else None
    views = [v["views"] for v in videos if v["views"] is not None]
    return {
        "channel": channel,
        "name": CHANNEL_NAMES.get(channel, channel),
        "videos": len(videos),
        "measured": len(measured_videos),
        "median_views": channel_median,
        "total_views": sum(views) if views else None,
        "best": ({"id": best["youtube_id"], "title": best["title"],
                  "views": best["views"]} if best else None),
        "shares": _measured_sum(measured_videos, "shares"),
        "subs": _measured_sum(measured_videos, "subs_gained"),
        "comments": _measured_sum(measured_videos, "comments"),
        "blind": _blind_platforms(platforms),
        "gap": _gap_line(measured_videos, platforms),
    }


def _next_actions(channel, videos, measured_videos, platforms, formats,
                  channel_median) -> list:
    """Short changes for the next video. Each one shows the numbers behind it."""
    out = []
    n = len(measured_videos)

    high_ret = [v for v in measured_videos
                if (v["avg_view_percent"] or 0) >= 60 and (v["views"] or 0) < 50]
    if len(high_ret) >= 3:
        out.append({
            "level": "action",
            "do": "Change the title, the cover and the posting hour. Do not re-edit these videos.",
            "why": (f"{len(high_ret)} videos keep "
                    f"{_round(_median([v['avg_view_percent'] for v in high_ret]))}% "
                    "of the viewers and still have under 50 views.")})

    early = [v for v in measured_videos if (v["avg_view_percent"] or 100) < 35]
    if len(early) >= 3:
        out.append({
            "level": "warn",
            "do": ("Cut the first 2 seconds. Start on the main action or the main "
                   "sound. Move the words later."),
            "why": (f"{len(early)} videos hold only "
                    f"{_round(_median([v['avg_view_percent'] for v in early]))}% "
                    "of the viewers.")})

    if n >= MIN_SAMPLE and sum(v["shares"] or 0 for v in measured_videos) == 0:
        out.append({
            "level": "warn",
            "do": "Add one clear ask at the end: 'Send this to one friend who needs it.'",
            "why": f"0 shares on {n} measured videos."})

    if n >= 10 and sum(v["subs_gained"] or 0 for v in measured_videos) == 0:
        out.append({
            "level": "warn",
            "do": "End on the next video: show one frame of it and say its name.",
            "why": f"0 subscribers gained on {n} measured videos."})

    if formats and channel_median:
        best = formats[0]
        if (best["videos"] >= MIN_FORMAT and best["median_views"]
                and best["median_views"] >= 3 * channel_median and len(formats) > 1):
            out.append({
                "level": "action",
                "do": (f"Make the next 3 videos in format '{best['format']}'. "
                       "Keep the same hook shape."),
                "why": (f"Median {best['median_views']} views against a channel "
                        f"median of {channel_median}.")})

    if n >= 3:
        out.append({
            "level": "info",
            "do": "Change one thing per video: either the cover or the title.",
            "why": ("CTR is not measured yet, so two changes at once cannot be "
                    "told apart.")})

    blind = _blind_platforms(platforms)
    if blind:
        out.append({
            "level": "warn",
            "do": (f"Add the missing app rights for {', '.join(blind)}, then log "
                   "in again."),
            "why": ("Those platforms have posts but no numbers, so no change "
                    "there can be checked.")})
    return out

'''


def patch_module(text: str) -> str:
    print("video_intelligence.py")
    text = sub(
        text,
        "The report is built from local files only, so it costs nothing and it cannot\n"
        "change anything.\n",
        "The report is built from local files only, so it costs nothing and it cannot\n"
        "change anything.\n\n"
        "The first block is one tape: one row per channel, the biggest gap, and the\n"
        "changes to make in the next video. Use those lines in the pipeline, then\n"
        "post, then come back and read the same table again.\n",
        "docstring: tape")

    text = sub(
        text,
        '    findings = _findings(channel, videos, measured_videos, platforms, formats,\n'
        '                         channel_median)\n',
        '    findings = _findings(channel, videos, measured_videos, platforms, formats,\n'
        '                         channel_median)\n'
        '    next_actions = _next_actions(channel, videos, measured_videos, platforms,\n'
        '                                 formats, channel_median)\n'
        '    row = _matrix_row(channel, videos, measured_videos, platforms,\n'
        '                      channel_median)\n',
        "build_channel: add row and actions")

    text = sub(
        text,
        '        "videos": videos[:40],\n'
        '        "findings": findings,\n'
        '    }\n',
        '        "videos": videos[:40],\n'
        '        "findings": findings,\n'
        '        "next_actions": next_actions,\n'
        '        "matrix_row": row,\n'
        '    }\n',
        "build_channel: return keys")

    text = sub(text, "\n\ndef _finding(", MATRIX_HELPERS + "\ndef _finding(",
               "add matrix helpers")

    text = sub(
        text,
        '        "findings": findings,\n'
        '        "channels": reports,\n',
        '        "findings": findings,\n'
        '        "matrix": [r["matrix_row"] for r in reports],\n'
        '        "channels": reports,\n',
        "build_report: matrix")

    text = sub(
        text,
        '    print(f"  videos {report[\'videos\']} | measured {report[\'measured_videos\']} "\n'
        '          f"| platforms with numbers: {\', \'.join(report[\'platforms_tracked\']) or \'none\'}")\n',
        '    print(f"  videos {report[\'videos\']} | measured {report[\'measured_videos\']} "\n'
        '          f"| platforms with numbers: {\', \'.join(report[\'platforms_tracked\']) or \'none\'}")\n'
        '    print_matrix(report)\n',
        "print_report: call matrix")

    text = sub(
        text,
        '        for f in ch["findings"]:\n'
        '            print(f"   [{f[\'level\']}/{f[\'confidence\']}] {f[\'title\']}")\n',
        '        for f in ch["findings"]:\n'
        '            print(f"   [{f[\'level\']}/{f[\'confidence\']}] {f[\'title\']}")\n'
        '        for a in ch.get("next_actions") or []:\n'
        '            print(f"   next: {a[\'do\']}")\n',
        "print_report: print actions")

    text = sub(
        text,
        "\ndef print_report(report: dict) -> None:",
        '''\ndef print_matrix(report: dict) -> None:
    """The tape: one line per channel."""
    rows = report.get("matrix") or []
    if not rows:
        return

    def cell(value) -> str:
        return "-" if value is None else str(value)

    print("\\nAll channels on one tape")
    print(f"  {'channel':16s} {'videos':>6s} {'nums':>5s} {'median':>7s} "
          f"{'best':>6s} {'share':>5s} {'subs':>5s} {'comm':>5s}  gap")
    for r in rows:
        best = (r.get("best") or {}).get("views")
        print(f"  {r['channel']:16s} {r['videos']:6d} {r['measured']:5d} "
              f"{cell(r['median_views']):>7s} {cell(best):>6s} "
              f"{cell(r['shares']):>5s} {cell(r['subs']):>5s} "
              f"{cell(r['comments']):>5s}  {r['gap']}")


def print_report(report: dict) -> None:''',
        "add print_matrix")

    text = sub(
        text,
        '        "platforms_tracked": platforms_tracked,\n',
        '        "platforms_tracked": platforms_tracked,\n'
        '        "total_views": sum(r["matrix_row"]["total_views"] or 0\n'
        '                           for r in reports),\n',
        "build_report: total views")
    return text


# ------------------------------------------------------------------- hub part
MATRIX_JS = """
      const mx = document.getElementById('viMatrix');
      if (mx) {
        const na = '<span style="color:#6b7280;">no data</span>';
        let t = '<div style="background:#0b1220;border:1px solid var(--card-border);border-radius:14px;padding:14px;">'
          + '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;align-items:baseline;">'
          + '<div style="font-size:14px;font-weight:800;color:#fff;">All channels on one tape</div>'
          + '<div style="font-size:11px;color:var(--text-muted);">One row per channel. A dash means no number, not zero.</div></div>'
          + '<div style="overflow-x:auto;"><table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:8px;">'
          + '<tr style="color:var(--text-muted);text-align:left;">'
          + ['Channel','Videos','Numbers','Median views','Best video','Shares','Subs','Comments','Blind','Biggest gap']
              .map(h => '<th style="padding:5px 6px;white-space:nowrap;">' + h + '</th>').join('')
          + '</tr>';
        (d.matrix || []).forEach(r => {
          const b = r.best || null;
          const best = b
            ? (b.id ? '<a href="https://youtube.com/shorts/' + viEsc(b.id) + '" target="_blank" style="color:#93c5fd;text-decoration:none;">' : '')
              + viEsc(b.views) + (b.id ? '</a>' : '')
              + ' <span style="color:#6b7280;">' + viEsc((b.title || '').slice(0, 30)) + '</span>'
            : na;
          const blind = (r.blind || []).length
            ? '<span style="color:#f59e0b;">' + viEsc(r.blind.join(', ')) + '</span>'
            : '<span style="color:#10b981;">none</span>';
          t += '<tr style="border-top:1px solid #1f2937;">'
            + '<td style="padding:5px 6px;color:#fff;font-weight:700;white-space:nowrap;">' + viEsc(r.name) + '</td>'
            + '<td style="padding:5px 6px;color:#e5e7eb;">' + viEsc(r.videos) + '</td>'
            + '<td style="padding:5px 6px;color:#e5e7eb;">' + viEsc(r.measured) + '</td>'
            + '<td style="padding:5px 6px;color:#e5e7eb;">' + viNum(r.median_views) + '</td>'
            + '<td style="padding:5px 6px;color:#e5e7eb;white-space:nowrap;">' + best + '</td>'
            + '<td style="padding:5px 6px;color:#e5e7eb;">' + viNum(r.shares) + '</td>'
            + '<td style="padding:5px 6px;color:#e5e7eb;">' + viNum(r.subs) + '</td>'
            + '<td style="padding:5px 6px;color:#e5e7eb;">' + viNum(r.comments) + '</td>'
            + '<td style="padding:5px 6px;">' + blind + '</td>'
            + '<td style="padding:5px 6px;color:#d1d5db;min-width:200px;">' + viEsc(r.gap) + '</td></tr>';
        });
        t += '</table></div>'
          + '<div style="font-size:11px;color:#6b7280;margin-top:6px;">Median views use YouTube analytics, or the post snapshot when analytics has no row. Comments are counts: the comment text is not stored.</div>'
          + '</div>';
        mx.innerHTML = t;
      }
"""

ACTIONS_JS = """        if ((ch.next_actions || []).length) {
          out += '<div style="margin-top:12px;font-size:12px;font-weight:700;color:#e5e7eb;">Next video: change this</div>';
          ch.next_actions.forEach(a => {
            out += '<div style="border-left:3px solid ' + (levelColor[a.level] || '#6b7280') + ';padding:6px 10px;margin-top:6px;background:#0f172a;border-radius:0 8px 8px 0;">'
              + '<div style="font-size:12px;color:#f3f4f6;">' + viEsc(a.do) + '</div>'
              + '<div style="font-size:11px;color:#9ca3af;margin-top:2px;">Why: ' + viEsc(a.why) + '</div></div>';
          });
        }
"""


def patch_hub(text: str) -> str:
    print("channel_hub_web.py")
    text = sub(
        text,
        '            \U0001F4CA Video Intelligence\n          </button>',
        '            \U0001F4CA All-Channel Tape\n          </button>',
        "tab label")

    text = sub(
        text,
        '                Reads the files on disk only. It never uploads, never changes a queue, and never calls a paid service.\n',
        '                One tape for every channel. Reads the files on disk only: no upload, no queue change, no paid service.<br>\n'
        '                Loop: generate \u2192 post \u2192 measure \u2192 change the next video. The measure step covers YouTube until the Meta rights and the Reporting API are on.\n',
        "tab subtitle")

    text = sub(
        text,
        '          <div id="viSummary" style="display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:16px;"></div>\n',
        '          <div id="viSummary" style="display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:16px;"></div>\n'
        '          <div id="viMatrix" style="margin-bottom:16px;"></div>\n',
        "matrix container")

    text = sub(text, "      let out = '';\n", MATRIX_JS + "      let out = '';\n",
               "matrix render")

    text = sub(text, "        if ((ch.findings || []).length) {\n",
               ACTIONS_JS + "        if ((ch.findings || []).length) {\n",
               "next actions render")
    return text


def main() -> int:
    hub_backup = HUB.with_name(f"channel_hub_web.py.bak_tape_{STAMP}")
    mod_backup = MOD.with_name(f"video_intelligence.py.bak_tape_{STAMP}")

    hub_text, hub_crlf, hub_bom = read_text(HUB)
    mod_text, mod_crlf, mod_bom = read_text(MOD)

    hub_new = patch_hub(hub_text)
    mod_new = patch_module(mod_text)

    shutil.copy2(HUB, hub_backup)
    shutil.copy2(MOD, mod_backup)
    print(f"  backup {hub_backup.name}")
    print(f"  backup {mod_backup.name}")

    write_text(HUB, hub_new, hub_crlf, hub_bom)
    write_text(MOD, mod_new, mod_crlf, mod_bom)

    for path in (HUB, MOD):
        py_compile.compile(str(path), doraise=True)
        print(f"  compile ok {path.name}")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
