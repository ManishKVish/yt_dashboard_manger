#!/usr/bin/env python3
"""Compact the tape table from 10 columns to 6, so it fits the panel column."""
from __future__ import annotations

import py_compile
import shutil
import sys
import time
from pathlib import Path

HUB = Path(__file__).resolve().parent.parent / "channel_hub_web.py"

OLD_HEAD = """          + ['Channel','Videos','Numbers','Median views','Best video','Shares','Subs','Comments','Blind','Biggest gap']
              .map(h => '<th style="padding:5px 6px;white-space:nowrap;">' + h + '</th>').join('')
"""

NEW_HEAD = """          + ['Channel','Videos','Median views','Best video','Shares · subs · comm','Biggest gap']
              .map(h => '<th style="padding:5px 6px;white-space:nowrap;">' + h + '</th>').join('')
"""

OLD_ROW = """          const blind = (r.blind || []).length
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
"""

NEW_ROW = """          const blind = (r.blind || []).length
            ? ' · <span style="color:#f59e0b;">blind: ' + viEsc(r.blind.join(', ')) + '</span>'
            : '';
          t += '<tr style="border-top:1px solid #1f2937;">'
            + '<td style="padding:6px;color:#fff;font-weight:700;white-space:nowrap;">' + viEsc(r.name)
            + '<div style="font-size:10px;color:#6b7280;font-weight:400;">' + viEsc(r.channel) + blind + '</div></td>'
            + '<td style="padding:6px;color:#e5e7eb;white-space:nowrap;">' + viEsc(r.videos)
            + '<div style="font-size:10px;color:#6b7280;">' + viEsc(r.measured) + ' with numbers</div></td>'
            + '<td style="padding:6px;color:#e5e7eb;">' + viNum(r.median_views) + '</td>'
            + '<td style="padding:6px;color:#e5e7eb;white-space:nowrap;">' + best + '</td>'
            + '<td style="padding:6px;color:#e5e7eb;white-space:nowrap;">' + viNum(r.shares) + ' · '
            + viNum(r.subs) + ' · ' + viNum(r.comments) + '</td>'
            + '<td style="padding:6px;color:#d1d5db;min-width:220px;">' + viEsc(r.gap) + '</td></tr>';
"""


def main() -> int:
    raw = HUB.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for label, old, new in (("header row", OLD_HEAD, NEW_HEAD),
                            ("body row", OLD_ROW, NEW_ROW)):
        if text.count(old) != 1:
            raise SystemExit(f"[stop] {label}: found {text.count(old)} times")
        text = text.replace(old, new, 1)
        print(f"  ok  {label}")
    backup = HUB.with_name(f"channel_hub_web.py.bak_tape_{time.strftime('%Y%m%d_%H%M%S')}")
    shutil.copy2(HUB, backup)
    print(f"  backup {backup.name}")
    out = text.replace("\n", "\r\n") if crlf else text
    HUB.write_bytes(out.encode("utf-8"))
    py_compile.compile(str(HUB), doraise=True)
    print("  compile ok")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
