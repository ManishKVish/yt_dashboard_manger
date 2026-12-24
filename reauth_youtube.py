"""Re-authorize YouTube OAuth for one channel.

Usage (one channel per run — each channel is a different Google/brand account):
    python reauth_youtube.py tinytunes
    python reauth_youtube.py sharper_daily
    python reauth_youtube.py gta6_central
    python reauth_youtube.py mansi_wanders

Writes channels/<channel>/token.json. Keep the terminal window open until the
browser tab says "Success" — the callback is served on http://localhost:8080/.

Use this whenever a channel's uploads start failing with
"invalid_grant: Token has been expired or revoked" (Google expires refresh
tokens for apps left in "Testing" publishing status after 7 days).
"""

import sys
import os
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from google_auth_oauthlib.flow import InstalledAppFlow

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
CLIENT_SECRET_FILE = BASE_DIR / "client_secret.json"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    # yt_analytics.py: retention, watch time and traffic source per video.
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    # temp/fix_kids_flag.py: videos.update on the audience flag.
    # pipeline_engine.py: commentThreads.insert for the first comment.
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
PORT = 8080  # default; override with:  python reauth_youtube.py <channel> --port 8081


CHANNEL_LABELS = {
    # mirrors CHANNEL_DISPLAY in channel_hub_web.py, minus the emoji
    "tinytunes": "Tiny Tunes World",
    "sharper_daily": "1% Sharper Every Day",
    "gta6_central": "GTA 6 Central",
    "mansi_wanders": "Mansi Wanders",
}


def _find_name(obj, keys=("channel_title", "short_name", "title", "name",
                          "channel_name", "brand_name", "display_name")):
    """Depth-first search for a non-empty string under one of these keys."""
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
        for v in obj.values():
            found = _find_name(v, keys)
            if found:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _find_name(v, keys)
            if found:
                return found
    return ""


def channel_label(ch_dir):
    """Best-effort human name for a channel (reads its branding/metadata file)."""
    for fname in ("branding.json", "channel.json", "meta.json"):
        p = ch_dir / fname
        if p.is_file():
            try:
                name = _find_name(json.loads(p.read_text(encoding="utf-8")))
            except Exception:
                name = ""
            if name:
                return name
    return CHANNEL_LABELS.get(ch_dir.name, "")


def login_hint(ch_dir):
    """Email to pre-select on Google's screen, if we know it."""
    env = os.environ.get("YT_LOGIN_HINT", "").strip()
    if env:
        return env
    p = ch_dir / "account.txt"
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if "@" in line:
                return line
    return ""


def _short(e):
    msg = str(e).replace("\n", " ").strip()
    return f"{type(e).__name__}: {msg[:140]}" if msg else type(e).__name__


def _resolve_channel(creds):
    """The YouTube channel(s) this token authorises."""
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    return yt.channels().list(part="snippet", mine=True).execute().get("items", []) or []


def info_path(ch_dir):
    return ch_dir / "channel_info.json"


def read_info(ch_dir):
    p = info_path(ch_dir)
    if not p.is_file():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except Exception as e:
        print(f"[!] channels/{ch_dir.name}/channel_info.json is unreadable ({_short(e)}) "
              f"- ignoring it.", flush=True)
        return None


def write_info(ch_dir, channel, cid, title, handle=""):
    """Atomic write so a crash mid-save cannot leave a half-written record."""
    data = {
        "channel_id": cid,
        "title": title,
        "handle": handle,
        "folder": channel,
        "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "youtube.channels.list(mine=True)",
    }
    p = info_path(ch_dir)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def startup_check(ch_dir):
    """Compare the saved channel record with what the existing token resolves to."""
    saved = read_info(ch_dir)
    if not saved:
        return
    print(f'[*] Saved channel: "{saved.get("title")}" (id {saved.get("channel_id")})', flush=True)
    token_file = ch_dir / "token.json"
    if not token_file.is_file():
        return
    try:
        from google.oauth2.credentials import Credentials
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
        items = _resolve_channel(creds)
    except Exception as e:
        print(f"[i] Current token could not be checked ({_short(e)}) "
              f"- normal when its refresh token has already expired.", flush=True)
        return
    if not items:
        print("[!] WARNING: current token works but has no YouTube channel attached.", flush=True)
        return
    current_id = items[0]["id"]
    current_title = items[0]["snippet"]["title"]
    if saved.get("channel_id") and saved["channel_id"] != current_id:
        print(f'[!] WARNING: saved channel {saved["channel_id"]} ("{saved.get("title")}") '
              f'does not match the current token: {current_id} ("{current_title}").', flush=True)
        print("    The token in this folder belongs to a different channel - re-authorize it.",
              flush=True)
    else:
        print(f"[*] Current token matches the saved channel.", flush=True)


def verify_and_save(creds, ch_dir, channel, label, force=False):
    """Post-save: report the real channel, then record it in channel_info.json."""
    try:
        items = _resolve_channel(creds)
    except Exception as e:
        print(f"[!] Token saved, but could not verify which channel it is: {_short(e)}", flush=True)
        return
    if not items:
        print("[!] Token saved, but that Google account has no YouTube channel.", flush=True)
        return

    it = items[0]
    cid = it["id"]
    title = it["snippet"]["title"]
    handle = it["snippet"].get("customUrl", "")
    print(f'[*] This token belongs to: "{title}"  (id {cid})', flush=True)
    if len(items) > 1:
        print(f"[i] That account owns {len(items)} channels; recording the first: {title} "
              f"({cid}).", flush=True)

    saved = read_info(ch_dir)
    if saved and saved.get("channel_id") and saved["channel_id"] != cid:
        print(f'[!] WARNING: channel_info.json holds {saved["channel_id"]} '
              f'("{saved.get("title")}") but this token is {cid} ("{title}").', flush=True)
        if force:
            print("    --force-info given: overwriting the saved record.", flush=True)
        else:
            print("    Saved record was NOT overwritten. If you picked the wrong account, re-run",
                  flush=True)
            print("    this channel. If the channel genuinely changed, re-run with --force-info.",
                  flush=True)
            return
    elif not saved:
        expect = (label or channel).lower().replace("_", " ")
        words = [w for w in expect.split() if len(w) > 3]
        if words and not any(w in title.lower() for w in words):
            print(f'[!] WARNING: expected "{label or channel}" - check that you signed in as '
                  f'the right account.', flush=True)

    write_info(ch_dir, channel, cid, title, handle)
    print(f"[*] Wrote channels/{channel}/channel_info.json", flush=True)


def main():
    if len(sys.argv) < 2:
        print("Usage: python reauth_youtube.py <channel>")
        print("Channels:", ", ".join(sorted(p.name for p in (BASE_DIR / "channels").iterdir() if p.is_dir())))
        return 2

    channel = sys.argv[1].strip()
    port = PORT
    if "--port" in sys.argv:
        try:
            port = int(sys.argv[sys.argv.index("--port") + 1])
        except (IndexError, ValueError):
            print("[-] --port needs a number, e.g. --port 8081")
            return 2
    ch_dir = BASE_DIR / "channels" / channel
    if not ch_dir.is_dir():
        print(f"[-] Unknown channel '{channel}'. Available: "
              + ", ".join(sorted(p.name for p in (BASE_DIR / "channels").iterdir() if p.is_dir())))
        return 2

    token_file = ch_dir / "token.json"
    label = channel_label(ch_dir)
    hint = login_hint(ch_dir)

    flow = InstalledAppFlow.from_client_secrets_file(
        str(CLIENT_SECRET_FILE), SCOPES, redirect_uri=f"http://localhost:{port}/"
    )
    kwargs = {"prompt": "consent", "access_type": "offline"}
    if hint:
        kwargs["login_hint"] = hint
    auth_url, expected_state = flow.authorization_url(**kwargs)

    pretty = label or channel
    banner = [
        "=" * 64,
        f"  AUTHORIZING CHANNEL : {pretty}",
        f"  FOLDER              : channels/{channel}",
        f"  SIGN IN AS          : {hint or 'the Google account that owns ' + pretty}",
        f"  LOCAL PAGE          : http://localhost:{port}/",
        "=" * 64,
        "  Google's own sign-in page never names the channel - the local page",
        "  opening now does. If the wrong account is already signed in, click",
        '  "Use another account".',
        "=" * 64,
    ]
    page = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>Authorize {pretty}</title></head>"
        "<body style='font-family:Segoe UI,Arial,sans-serif;max-width:660px;"
        "margin:56px auto;padding:0 22px;color:#202124'>"
        f"<p style='letter-spacing:.14em;font-size:12px;color:#5f6368;margin:0'>"
        "YOUTUBE RE-AUTHORIZATION</p>"
        f"<h1 style='margin:6px 0 4px'>{pretty}</h1>"
        f"<p style='color:#5f6368;margin:0 0 26px'>channel folder: "
        f"<code>{channel}</code></p>"
        f"<p>Sign in as the Google account that owns <b>{pretty}</b>."
        " If Chrome is already signed in as a different account, choose"
        " <b>Use another account</b> on the next screen.</p>"
        f"<p><a href=\"{auth_url}\" style='display:inline-block;padding:14px 26px;"
        "background:#1a73e8;color:#fff;text-decoration:none;border-radius:6px;"
        "font-size:17px;font-weight:600'>Continue to Google</a></p>"
        "<p style='color:#5f6368;font-size:13px'>After you approve, this page will"
        " name the YouTube channel the new token actually belongs to.</p>"
        "</body></html>"
    )
    for line in banner:
        print(line, flush=True)
    startup_check(ch_dir)
    state = {"authorized": False, "denied": False}

    print(f"[*] Channel: {channel}  →  {token_file}")
    print("AUTH_URL_START", flush=True)
    print(auth_url, flush=True)
    print("AUTH_URL_END", flush=True)

    class OAuthHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            params = parse_qs(urlparse(self.path).query)
            if "error" in params:
                state["denied"] = True
                err = params.get("error", ["unknown"])[0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(
                    f"<h2>Google refused the request: {err}</h2>"
                    "<p>Close this tab and re-run the script.</p>".encode()
                )
                print(f"[!] Google returned an error: {err}", flush=True)
                return
            if "code" not in params:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(page.encode("utf-8"))
                return
            if params.get("state", [None])[0] != expected_state:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"<h2>Older login tab - close it and use the newest one.</h2>")
                print("[!] Ignored stale OAuth callback.", flush=True)
                return
            try:
                flow.fetch_token(code=params["code"][0])
                token_file.parent.mkdir(parents=True, exist_ok=True)
                token_file.write_text(flow.credentials.to_json(), encoding="utf-8")
                state["authorized"] = True
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(
                    f"<h1>Success - YouTube OAuth updated for {channel}.</h1>"
                    "<p>You can close this tab. Uploads will work now.</p>".encode()
                )
                print(f"[+] Saved fresh token for {channel}.", flush=True)
                verify_and_save(flow.credentials, ch_dir, channel, label,
                                force="--force-info" in sys.argv)
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                self.wfile.write(f"Error fetching token: {e}".encode())
                print(f"[-] Error fetching token: {e}", flush=True)

    try:
        server = HTTPServer(("localhost", PORT), OAuthHandler)
    except OSError as e:
        print(f"[-] Port {PORT} is busy ({e}). Close the other reauth/auth window and retry.")
        return 1

    print(f"[*] Waiting for the Google callback on http://localhost:{PORT}/ ...", flush=True)
    try:
        os.system(f'start "" "http://localhost:{port}/"')
    except Exception as e:
        print(f"[-] Could not auto-open the browser: {e}", flush=True)
        print(f"    Open http://localhost:{port}/ manually.", flush=True)

    server.timeout = 20
    deadline = time.time() + 600
    while not state["authorized"] and not state["denied"] and time.time() < deadline:
        server.handle_request()
    server.server_close()
    if state["authorized"]:
        return 0
    if state["denied"]:
        print("[-] Authorization was denied in the browser - nothing saved.", flush=True)
    else:
        print("[-] Timed out after 10 minutes with no callback - nothing saved.", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
