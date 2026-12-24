#!/usr/bin/env python3
"""Add the read-only Video Intelligence tab to channel_hub_web.py.

Run from the hub folder:  python _patch/add_video_intelligence_tab.py
It makes one backup, then inserts five blocks. Every anchor must match once.
"""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

TARGET = Path("channel_hub_web.py")

TAB_BUTTON = """          <button class="tab-btn" data-tab="tab-intel" onclick="switchTab('tab-intel')">
            \U0001F4CA Video Intelligence
          </button>
"""

TAB_PANE = """        <!-- TAB: VIDEO INTELLIGENCE (read-only, no AI, no cost) -->
        <div id="tab-intel" class="tab-pane">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
            <div>
              <h3 style="color:#38bdf8; font-size:16px; font-weight:700; margin:0;">\U0001F4CA Video Intelligence</h3>
              <p style="font-size:12px; color:var(--text-muted); margin:4px 0 0;">
                Reads the files on disk only. It never uploads, never changes a queue, and never calls a paid service.
              </p>
            </div>
            <button class="btn btn-secondary" style="padding:7px 12px; font-size:12px;" onclick="loadVideoIntel()">\U0001F504 Refresh</button>
          </div>
          <div id="viSummary" style="display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin-bottom:16px;"></div>
          <div id="viBody"><div style="color:var(--text-muted); font-size:13px;">Loading analysis...</div></div>
        </div>

"""

ROUTE = """@app.route("/api/video_intelligence")
def api_video_intelligence():
    \"\"\"Read-only report for the Video Intelligence tab. No write, no network.\"\"\"
    try:
        from video_intelligence import build_report
        return jsonify({"ok": True, **build_report(request.args.get("channel"))})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)[:300]}), 500


"""

SWITCH_HOOK = "      if (tabId === 'tab-intel') loadVideoIntel();\n"

JS = r"""    function viEsc(s) {
      return String(s == null ? '' : s)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }
    function viNum(n, suffix) {
      if (n === null || n === undefined) return '<span style="color:#6b7280;">not measured</span>';
      return viEsc(n) + (suffix || '');
    }
    async function loadVideoIntel() {
      const body = document.getElementById('viBody');
      const sum = document.getElementById('viSummary');
      if (!body) return;
      body.innerHTML = '<div style="color:var(--text-muted); font-size:13px;">Reading the files...</div>';
      let d;
      try {
        const r = await fetch('api/video_intelligence');
        d = await r.json();
      } catch (e) {
        body.innerHTML = '<div style="color:#ef4444; font-size:13px;">Could not read the report: ' + viEsc(e) + '</div>';
        return;
      }
      if (!d || !d.ok) {
        body.innerHTML = '<div style="color:#ef4444; font-size:13px;">Report failed: ' + viEsc((d && d.error) || 'unknown') + '</div>';
        return;
      }
      const box = (label, value, hint) => '<div style="background:#0f172a;border:1px solid var(--card-border);border-radius:12px;padding:12px 14px;">'
        + '<div style="font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:.5px;font-weight:700;">' + label + '</div>'
        + '<div style="font-size:22px;font-weight:800;color:#fff;margin-top:4px;">' + value + '</div>'
        + (hint ? '<div style="font-size:11px;color:var(--text-muted);margin-top:2px;">' + hint + '</div>' : '')
        + '</div>';
      const tracked = (d.platforms_tracked || []);
      sum.innerHTML = box('Videos read', viEsc(d.videos), 'posts in the archive')
        + box('With numbers', viEsc(d.measured_videos), 'YouTube only')
        + box('Platforms with data', String(tracked.length), tracked.join(', ') || 'none')
        + box('Findings', String((d.findings || []).length), 'fixed rules, no AI');

      const levelColor = { action: '#10b981', warn: '#f59e0b', info: '#60a5fa' };
      let out = '';
      (d.channels || []).forEach(ch => {
        out += '<div style="background:#0b1220;border:1px solid var(--card-border);border-radius:14px;padding:16px;margin-bottom:14px;">';
        out += '<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;align-items:baseline;">'
          + '<div style="font-size:15px;font-weight:800;color:#fff;">' + viEsc(ch.name) + '</div>'
          + '<div style="font-size:12px;color:var(--text-muted);">' + viEsc(ch.channel) + ' · videos ' + viEsc(ch.video_count)
          + ' · measured ' + viEsc(ch.measured_count) + ' · median views ' + viNum(ch.median_views) + '</div></div>';

        out += '<table style="width:100%;border-collapse:collapse;font-size:12px;margin:10px 0 4px;">'
          + '<tr style="color:var(--text-muted);text-align:left;"><th style="padding:4px 6px;">Platform</th><th style="padding:4px 6px;">On</th><th style="padding:4px 6px;">Posted</th><th style="padding:4px 6px;">With numbers</th><th style="padding:4px 6px;">State</th></tr>';
        ['youtube', 'instagram', 'facebook', 'telegram'].forEach(name => {
          const p = (ch.platforms || {})[name];
          if (!p) return;
          const color = p.measured ? '#10b981' : (p.posted ? '#f59e0b' : '#6b7280');
          out += '<tr style="border-top:1px solid #1f2937;">'
            + '<td style="padding:4px 6px;color:#e5e7eb;font-weight:600;">' + name + '</td>'
            + '<td style="padding:4px 6px;color:var(--text-muted);">' + (p.target ? 'yes' : 'no') + '</td>'
            + '<td style="padding:4px 6px;color:#e5e7eb;">' + viEsc(p.posted) + '</td>'
            + '<td style="padding:4px 6px;color:#e5e7eb;">' + viEsc(p.measured) + '</td>'
            + '<td style="padding:4px 6px;color:' + color + ';">' + viEsc(p.state) + '</td></tr>';
        });
        out += '</table>';
        const notes = Object.keys(ch.platforms || {}).filter(n => ch.platforms[n].note)
          .map(n => '<div style="font-size:11px;color:#9ca3af;">· ' + viEsc(ch.platforms[n].note) + '</div>').join('');
        out += notes;

        if ((ch.findings || []).length) {
          out += '<div style="margin-top:12px;font-size:12px;font-weight:700;color:#e5e7eb;">What the rules say</div>';
          ch.findings.forEach(f => {
            out += '<div style="border-left:3px solid ' + (levelColor[f.level] || '#6b7280') + ';padding:6px 10px;margin-top:6px;background:#0f172a;border-radius:0 8px 8px 0;">'
              + '<div style="font-size:12px;font-weight:700;color:#f3f4f6;">' + viEsc(f.title)
              + ' <span style="font-weight:400;color:#6b7280;font-size:11px;">(' + viEsc(f.confidence) + ' confidence)</span></div>'
              + '<div style="font-size:11px;color:#9ca3af;margin-top:2px;">' + viEsc(f.detail) + '</div>'
              + '<div style="font-size:11px;color:#64748b;margin-top:2px;font-family:monospace;">' + viEsc(JSON.stringify(f.evidence)) + '</div>'
              + '</div>';
          });
        }

        if ((ch.formats || []).length) {
          out += '<div style="margin-top:12px;font-size:12px;font-weight:700;color:#e5e7eb;">Formats (from the post id)</div>'
            + '<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:4px;">'
            + '<tr style="color:var(--text-muted);text-align:left;"><th style="padding:4px 6px;">Format</th><th style="padding:4px 6px;">Videos</th><th style="padding:4px 6px;">Median views</th><th style="padding:4px 6px;">Median viewed</th><th style="padding:4px 6px;">Sample</th></tr>';
          ch.formats.slice(0, 8).forEach(f => {
            out += '<tr style="border-top:1px solid #1f2937;">'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viEsc(f.format) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viEsc(f.videos) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(f.median_views) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(f.median_view_percent, '%') + '</td>'
              + '<td style="padding:4px 6px;color:' + (f.small_sample ? '#f59e0b' : '#10b981') + ';">' + (f.small_sample ? 'too small' : 'ok') + '</td></tr>';
          });
          out += '</table>';
        }

        if ((ch.videos || []).length) {
          out += '<div style="margin-top:12px;font-size:12px;font-weight:700;color:#e5e7eb;">Latest videos</div>'
            + '<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:4px;">'
            + '<tr style="color:var(--text-muted);text-align:left;"><th style="padding:4px 6px;">Date</th><th style="padding:4px 6px;">Views</th><th style="padding:4px 6px;">Viewed</th><th style="padding:4px 6px;">Shares</th><th style="padding:4px 6px;">Title</th></tr>';
          ch.videos.slice(0, 8).forEach(v => {
            const title = v.youtube_id
              ? '<a href="https://youtube.com/shorts/' + viEsc(v.youtube_id) + '" target="_blank" style="color:#93c5fd;text-decoration:none;">' + viEsc(v.title || v.id) + '</a>'
              : viEsc(v.title || v.id);
            out += '<tr style="border-top:1px solid #1f2937;">'
              + '<td style="padding:4px 6px;color:#9ca3af;">' + viEsc(v.date || '-') + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(v.views) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(v.avg_view_percent, '%') + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + viNum(v.shares) + '</td>'
              + '<td style="padding:4px 6px;color:#e5e7eb;">' + title + '</td></tr>';
          });
          out += '</table>';
        }
        out += '</div>';
      });

      out += '<div style="background:#0b1220;border:1px solid var(--card-border);border-radius:14px;padding:16px;margin-bottom:14px;">'
        + '<div style="font-size:14px;font-weight:800;color:#fff;">What each platform needs</div>'
        + '<div style="font-size:11px;color:var(--text-muted);margin:4px 0 10px;">Add a right in the Meta app Use cases and in the Google consent screen. Then log in again, so the new token carries it.</div>';
      Object.keys(d.rights || {}).forEach(key => {
        const p = d.rights[key];
        out += '<div style="margin-top:10px;">'
          + '<div style="font-size:13px;font-weight:700;color:#f3f4f6;">' + viEsc(p.label) + '</div>'
          + '<table style="width:100%;border-collapse:collapse;font-size:12px;margin-top:4px;">';
        (p.rights || []).forEach(pair => {
          out += '<tr style="border-top:1px solid #1f2937;">'
            + '<td style="padding:4px 6px;color:#93c5fd;font-family:monospace;white-space:nowrap;">' + viEsc(pair[0]) + '</td>'
            + '<td style="padding:4px 6px;color:#d1d5db;">' + viEsc(pair[1]) + '</td></tr>';
        });
        out += '</table>'
          + '<div style="font-size:11px;color:#f59e0b;margin-top:3px;">' + viEsc(p.also) + '</div>';
        if (key === 'youtube' && d.rights_state) {
          const per = Object.keys(d.rights_state).map(c => {
            const scopes = (d.rights_state[c] || {}).youtube || [];
            const has = (p.rights || []).filter(pr => scopes.indexOf(pr[0]) >= 0).length;
            return viEsc(c) + ' ' + has + '/' + (p.rights || []).length;
          }).join(' · ');
          out += '<div style="font-size:11px;color:#9ca3af;margin-top:3px;">Logged-in token: ' + per + '</div>';
        }
        out += '</div>';
      });
      out += '</div>';

      out += '<div style="background:#0b1220;border:1px solid var(--card-border);border-radius:14px;padding:16px;">'
        + '<div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:6px;">What this tab cannot show yet</div>'
        + (d.limits || []).map(l => '<div style="font-size:12px;color:#9ca3af;margin-top:3px;">· ' + viEsc(l) + '</div>').join('')
        + '<div style="font-size:11px;color:#6b7280;margin-top:8px;">Read at ' + viEsc(d.as_of) + '. No setting was changed.</div>'
        + '</div>';
      body.innerHTML = out;
    }

"""


def insert_once(text: str, anchor: str, block: str, before: bool = True) -> str:
    count = text.count(anchor)
    if count != 1:
        raise SystemExit(f"anchor found {count} times, expected 1: {anchor[:60]!r}")
    if before:
        return text.replace(anchor, block + anchor, 1)
    return text.replace(anchor, anchor + block, 1)


def main() -> int:
    if not TARGET.exists():
        raise SystemExit("run this from the hub folder (channel_hub_web.py not found)")
    text = TARGET.read_text(encoding="utf-8")
    if "tab-intel" in text:
        raise SystemExit("the Video Intelligence tab is already in this file")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = TARGET.with_name(f"channel_hub_web.py.bak_vi_{stamp}")
    shutil.copy2(TARGET, backup)

    # 1. Tab button before the Logins button.
    text = insert_once(
        text,
        '          <button class="tab-btn" data-tab="tab-logins" onclick="switchTab(\'tab-logins\')">',
        TAB_BUTTON)

    # 2. The pane, before the Channel Studio pane.
    text = insert_once(
        text,
        "        <!-- TAB: CHANNEL STUDIO",
        TAB_PANE)

    # 3. The switch handler line.
    text = insert_once(
        text,
        "      if (tabId === 'tab-logins') loadLogins();\n",
        SWITCH_HOOK, before=False)

    # 4. The JS, before the queue state.
    text = insert_once(text, "    let currentQueueData = [];", JS)

    # 5. The route, before the index route.
    text = insert_once(text, '@app.route("/")\ndef index():', ROUTE)

    TARGET.write_text(text, encoding="utf-8")
    print(json.dumps({"ok": True, "backup": backup.name, "lines": text.count("\n")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
