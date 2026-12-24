"""Make reauth_youtube.py tell the human WHICH CHANNEL a browser flow belongs to.

Why: the Google consent URL is identical for every channel (it only carries the
client_id + scopes). The channel is chosen by which Google account signs in, so
"which channel is this link for?" could not be answered once the tab was open.

Changes:
  1. `python reauth_youtube.py <channel>` now opens http://localhost:<port>/
     instead of going straight to Google. That page names the channel in the
     tab title and on screen, with a "Continue to Google" button.
  2. Terminal banner shows CHANNEL / ACCOUNT / PORT before anything happens.
  3. Optional `channels/<channel>/account.txt` (one email on the first line) or
     env YT_LOGIN_HINT pre-selects that Google account via login_hint.
  4. After the token is saved, calls channels.list(mine=True) and prints the
     real channel title + id, warning if it does not look like the expected one.
  5. `--port N` so two channels can be authorized on two different ports.

Writer: LF file, so patch with LF first and fall back to CRLF.
"""
import sys
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "reauth_youtube.py"
src = open(P, "r", encoding="utf-8", newline="").read()


def patch(old, new, label):
    global src
    for o, n in ((old, new), (old.replace("\n", "\r\n"), new.replace("\n", "\r\n"))):
        if src.count(o) == 1:
            src = src.replace(o, n)
            print(f"OK [{label}]")
            return
    sys.exit(f"FAIL [{label}]: {src.count(old)} matches, expected 1")


patch(
    "import sys\nimport os\nimport time\n",
    "import sys\nimport os\nimport json\nimport time\n",
    "import json",
)

# --- helpers -------------------------------------------------------------
patch(
    '''PORT = 8080
''',
    '''PORT = 8080  # default; override with:  python reauth_youtube.py <channel> --port 8081


def _find_name(obj, keys=("channel_title", "title", "name", "channel_name",
                          "brand_name", "display_name")):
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
    return ""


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


def report_channel(creds, channel, label):
    """Ask YouTube which channel this token really is, right after saving."""
    try:
        from googleapiclient.discovery import build
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        items = yt.channels().list(part="snippet", mine=True).execute().get("items", [])
    except Exception as e:
        print(f"[!] Token saved, but could not verify which channel it is: {e}", flush=True)
        return
    if not items:
        print("[!] Token saved, but that Google account has no YouTube channel.", flush=True)
        return
    expect = (label or channel).lower().replace("_", " ")
    words = [w for w in expect.split() if len(w) > 3]
    for it in items:
        title = it["snippet"]["title"]
        print(f'[*] This token belongs to: "{title}"  (id {it["id"]})', flush=True)
        if words and not any(w in title.lower() for w in words):
            print(f'[!] WARNING: expected "{label or channel}" - you probably signed in '
                  f'as the wrong account. Re-run this channel if so.', flush=True)
''',
    "helpers",
)

# --- arg parsing + redirect port -----------------------------------------
patch(
    '''    channel = sys.argv[1].strip()
    ch_dir = BASE_DIR / "channels" / channel''',
    '''    channel = sys.argv[1].strip()
    port = PORT
    if "--port" in sys.argv:
        try:
            port = int(sys.argv[sys.argv.index("--port") + 1])
        except (IndexError, ValueError):
            print("[-] --port needs a number, e.g. --port 8081")
            return 2
    ch_dir = BASE_DIR / "channels" / channel''',
    "parse --port",
)

# --- banner + login_hint + interstitial page ------------------------------
patch(
    '''    token_file = ch_dir / "token.json"
    flow = InstalledAppFlow.from_client_secrets_file(
        str(CLIENT_SECRET_FILE), SCOPES, redirect_uri=f"http://localhost:{PORT}/"
    )
    auth_url, expected_state = flow.authorization_url(prompt="consent", access_type="offline")''',
    '''    token_file = ch_dir / "token.json"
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
        f"<p><a href=\\"{auth_url}\\" style='display:inline-block;padding:14px 26px;"
        "background:#1a73e8;color:#fff;text-decoration:none;border-radius:6px;"
        "font-size:17px;font-weight:600'>Continue to Google</a></p>"
        "<p style='color:#5f6368;font-size:13px'>After you approve, this page will"
        " name the YouTube channel the new token actually belongs to.</p>"
        "</body></html>"
    )
    for line in banner:
        print(line, flush=True)''',
    "banner + login_hint",
)

# --- serve the interstitial for non-callback GETs ------------------------
patch(
    '''            if "code" not in params:
                self.send_response(204)
                self.end_headers()
                return''',
    '''            if "code" not in params:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(page.encode("utf-8"))
                return''',
    "interstitial page",
)

# --- open the local page instead of Google directly ----------------------
patch(
    '''    try:
        os.system(f'start "" "{auth_url}"')
    except Exception as e:
        print(f"[-] Could not auto-open the browser: {e}", flush=True)
        print("    Open the AUTH_URL above manually.", flush=True)''',
    '''    try:
        os.system(f'start "" "http://localhost:{port}/"')
    except Exception as e:
        print(f"[-] Could not auto-open the browser: {e}", flush=True)
        print(f"    Open http://localhost:{port}/ manually.", flush=True)''',
    "open local page",
)

# --- verify after save ---------------------------------------------------
patch(
    '''                print(f"[+] Saved fresh token for {channel}.", flush=True)''',
    '''                print(f"[+] Saved fresh token for {channel}.", flush=True)
                report_channel(flow.credentials, channel, label)''',
    "post-save verify",
)

open(P, "w", encoding="utf-8", newline="").write(src)
print("written:", P)
