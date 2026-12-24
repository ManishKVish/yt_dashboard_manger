"""Undo the bogus back-fill (fake id UC_GOOD from a leftover test monkeypatch) and
re-run it against the real YouTube API with a clean, unpatched module."""
import importlib.util
import json
import pathlib

PROJ = pathlib.Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
FAKE = "UC_GOOD"

spec = importlib.util.spec_from_file_location("reauth", PROJ / "reauth_youtube.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

print("STEP 1: remove records written by the fake resolver")
for ch_dir in sorted(p for p in (PROJ / "channels").iterdir() if p.is_dir()):
    p = ch_dir / "channel_info.json"
    if not p.is_file():
        continue
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"  {ch_dir.name:16} unreadable, leaving alone: {e}")
        continue
    if d.get("channel_id") == FAKE:
        p.unlink()
        print(f"  {ch_dir.name:16} deleted bogus record ({FAKE})")
    else:
        print(f"  {ch_dir.name:16} real id {d.get('channel_id')} - kept")

assert "_resolve_channel" not in dir()  # no monkeypatch in this script at all

print("\nSTEP 2: back-fill from the live API")
from google.oauth2.credentials import Credentials

for ch_dir in sorted(p for p in (PROJ / "channels").iterdir() if p.is_dir()):
    tok = ch_dir / "token.json"
    if not tok.is_file():
        print(f"  {ch_dir.name:16} no token.json - skipped")
        continue
    try:
        creds = Credentials.from_authorized_user_file(str(tok), m.SCOPES)
    except Exception as e:
        print(f"  {ch_dir.name:16} token unreadable: {m._short(e)}")
        continue
    m.verify_and_save(creds, ch_dir, ch_dir.name, m.channel_label(ch_dir))

print("\nSTEP 3: final records on disk")
for ch_dir in sorted(p for p in (PROJ / "channels").iterdir() if p.is_dir()):
    p = ch_dir / "channel_info.json"
    if p.is_file():
        d = json.loads(p.read_text(encoding="utf-8"))
        print(f"  {ch_dir.name:16} {d['channel_id']}  {d['title']!r}")
    else:
        print(f"  {ch_dir.name:16} (no record)")
