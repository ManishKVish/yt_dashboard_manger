"""Persist the verified channel identity and warn when a token disagrees with it.

Adds to reauth_youtube.py:
  * channels/<channel>/channel_info.json  {channel_id, title, handle, folder,
    verified_at, source} written atomically after a successful verification.
  * startup_check(): prints the saved record, and if the existing token.json
    resolves to a different channel id, warns before you start the flow.
  * verify_and_save(): post-save verification now records the identity. On an id
    mismatch it does NOT overwrite the saved record (a wrong-account login must
    not destroy the reference); --force-info accepts the change deliberately.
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
    "import json\nimport time\n",
    "import json\nimport time\nfrom datetime import datetime, timezone\n",
    "import datetime",
)

# Replace the old report-only helper with record + compare helpers.
patch(
    '''def report_channel(creds, channel, label):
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
                  f'as the wrong account. Re-run this channel if so.', flush=True)''',
    '''def _short(e):
    msg = str(e).replace("\\n", " ").strip()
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
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8")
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
    print(f"[*] Wrote channels/{channel}/channel_info.json", flush=True)''',
    "record + compare helpers",
)

# Startup check: run it right after the banner.
patch(
    """    for line in banner:
        print(line, flush=True)""",
    """    for line in banner:
        print(line, flush=True)
    startup_check(ch_dir)""",
    "call startup_check",
)

# Post-save call site.
patch(
    "                report_channel(flow.credentials, channel, label)",
    "                verify_and_save(flow.credentials, ch_dir, channel, label,\n"
    '                                force="--force-info" in sys.argv)',
    "call verify_and_save",
)

open(P, "w", encoding="utf-8", newline="").write(src)
print("written:", P)
