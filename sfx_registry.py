#!/usr/bin/env python3
"""
sfx_registry.py — audit the meme SFX the GTA 6 videos are built on.

Content ID matches audio automatically; a visual match is usually a manual review.
The GTA 6 videos rest on eight mp3s and nothing records where they came from, so
ripped meme audio is the cheapest avoidable claim on the channel.

A file counts as verified only once you write a licence note for it:

  python sfx_registry.py --audit
  python sfx_registry.py --set faaa --licence "recorded by me"

The producer warns while anything is unverified and refuses to render when
STRICT_SFX=1.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REGISTRY = BASE_DIR / "audio_registry.json"
SFX_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\audio_assets\meme_sfx")

LICENCE_NOTE = (
    "'verified' means you wrote the licence note yourself: your own recording, a "
    "purchased licence, or a CC0/public-domain source with its URL saved."
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def load() -> dict:
    if not REGISTRY.exists():
        return {"version": 1, "audio": {}}
    try:
        data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except Exception:
        return {"version": 1, "audio": {}}
    data.setdefault("audio", {})
    return data


def save(data: dict) -> None:
    REGISTRY.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def sfx_files() -> dict:
    if not SFX_DIR.exists():
        return {}
    return {p.stem: p for p in sorted(SFX_DIR.glob("*.mp3"))}


def audit() -> dict:
    """Register any new files, then report what is still unverified."""
    data = load()
    files = sfx_files()
    entries = data["audio"]
    changed = False

    for name, path in files.items():
        if name not in entries:
            entries[name] = {"file": str(path), "licence": "", "source_url": "", "verified": False}
            changed = True
    if changed:
        save(data)

    return {
        "files": files,
        "entries": entries,
        "unverified": [n for n in files if not (entries.get(n) or {}).get("verified")],
        "missing": [n for n in entries if n not in files],
    }


def verified_names() -> set:
    """Names with a licence note recorded. One read, not one per file."""
    return {name for name, entry in load()["audio"].items() if entry.get("verified")}


def _cmd_audit() -> int:
    state = audit()
    print(f"SFX directory: {SFX_DIR}")
    print(f"{len(state['files'])} mp3 file(s), {len(state['unverified'])} unverified\n")
    for name in sorted(state["files"]):
        entry = state["entries"].get(name) or {}
        mark = "OK  " if entry.get("verified") else "!!!!"
        print(f"[{mark}] {name:22s} {(entry.get('licence') or '(no licence note)')[:60]}")
    if state["missing"]:
        print(f"\n{len(state['missing'])} registry entr(ies) point at missing files: "
              f"{', '.join(sorted(state['missing']))}")
    print("\n" + LICENCE_NOTE)
    return 0


def _cmd_set(name: str, licence: str, source_url: str) -> int:
    state = audit()
    if name not in state["files"]:
        print(f"No such SFX: {name}. Known: {', '.join(sorted(state['files']))}")
        return 1
    data = load()
    entry = data["audio"].setdefault(name, {})
    entry.update({
        "licence": licence,
        "source_url": source_url,
        "verified": bool(licence.strip()),
        "updated_at": _now(),
    })
    save(data)
    print(f"{name}: verified={entry['verified']}  {licence}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    ap = argparse.ArgumentParser(description="Meme SFX licence audit")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--set", metavar="NAME")
    ap.add_argument("--licence", default="")
    ap.add_argument("--source-url", default="")
    args = ap.parse_args()

    if args.set:
        raise SystemExit(_cmd_set(args.set, args.licence, args.source_url))
    raise SystemExit(_cmd_audit())
