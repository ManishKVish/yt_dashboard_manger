#!/usr/bin/env python3
"""
footage_registry.py — where did this clip come from, and may we use it?

Nothing recorded the provenance of source footage: the GTA 6 catalogue pointed at
six mp4s by path and nothing else. Four channels share one Google account, so a
reused-content judgment on one can escalate on all of them.

Default deny. A file with no entry, or with source "unclassified", is refused.

Sources
  own           you recorded it (console capture, phone)   allowed
  licensed      stock with a licence you can produce       allowed
  third_party   someone else's upload                      refused unless
                                                           ALLOW_THIRD_PARTY_CLIPS=1
  unclassified  present but unverified                     refused

CLI
  python footage_registry.py --list
  python footage_registry.py --register "clip.mp4" --source own --note "PS5 capture"
  python footage_registry.py --seed-dir "C:\\...\\upload_queue" --source unclassified
  python footage_registry.py --check "clip.mp4"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REGISTRY_PATH = BASE_DIR / "footage_registry.json"

ALLOWED_SOURCES = ("own", "licensed")
KNOWN_SOURCES = ALLOWED_SOURCES + ("third_party", "unclassified")


class RightsError(RuntimeError):
    """Raised when a producer tries to use footage it may not use."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def load() -> dict:
    if not REGISTRY_PATH.exists():
        return {"version": 1, "files": {}}
    try:
        data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"version": 1, "files": {}}
    data.setdefault("version", 1)
    data.setdefault("files", {})
    return data


def save(data: dict) -> None:
    REGISTRY_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _third_party_allowed() -> bool:
    return (os.getenv("ALLOW_THIRD_PARTY_CLIPS") or "").strip().lower() in ("1", "true", "yes", "on")


def register(path, source: str, note: str = "", licence: str = "") -> dict:
    path = Path(path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"No such file: {path}")
    if source not in KNOWN_SOURCES:
        raise ValueError(f"source must be one of {KNOWN_SOURCES}")

    digest = sha256(path)
    data = load()
    entry = data["files"].get(digest) or {}
    entry.update({
        "path": str(path),
        "name": path.name,
        "source": source,
        "note": note or entry.get("note", ""),
        "licence": licence or entry.get("licence", ""),
        "registered_at": entry.get("registered_at") or _now(),
        "updated_at": _now(),
    })
    data["files"][digest] = entry
    save(data)
    return {"sha256": digest, **entry}


def lookup(path) -> dict | None:
    path = Path(path)
    if not path.exists():
        return None
    return load()["files"].get(sha256(path))


def check(path) -> tuple:
    """(allowed, reason, record)"""
    path = Path(path)
    if not path.exists():
        return False, f"file missing: {path}", None

    rec = lookup(path)
    if not rec:
        return False, "not in footage_registry.json (run --register)", None

    source = rec.get("source") or "unclassified"
    if source in ALLOWED_SOURCES:
        return True, f"allowed ({source})", rec
    if source == "third_party":
        if _third_party_allowed():
            return True, "third_party, enabled by ALLOW_THIRD_PARTY_CLIPS", rec
        return False, "third-party footage; ALLOW_THIRD_PARTY_CLIPS is off", rec
    return False, f"source is '{source}' — classify with --register --source own|licensed", rec


def require_allowed(path) -> dict:
    ok, reason, rec = check(path)
    if not ok:
        raise RightsError(f"{Path(path).name}: {reason}")
    return rec


def _cmd_seed_dir(directory, source: str) -> int:
    root = Path(directory)
    if not root.exists():
        print(f"Not found: {root}")
        return 1
    added = 0
    for path in sorted(root.rglob("*.mp4")):
        if lookup(path):
            continue
        register(path, source, note="seeded")
        added += 1
    print(f"Seeded {added} file(s) from {root} as '{source}'.")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    ap = argparse.ArgumentParser(description="Footage provenance registry")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--register", metavar="FILE")
    ap.add_argument("--source", choices=KNOWN_SOURCES, default="unclassified")
    ap.add_argument("--note", default="")
    ap.add_argument("--licence", default="")
    ap.add_argument("--seed-dir", metavar="DIR")
    ap.add_argument("--check", metavar="FILE")
    args = ap.parse_args()

    if args.register:
        rec = register(args.register, args.source, args.note, args.licence)
        ok, reason, _ = check(args.register)
        print(f"{rec['sha256'][:12]}  {'ALLOWED' if ok else 'REFUSED'}  {reason}")
    elif args.seed_dir:
        raise SystemExit(_cmd_seed_dir(args.seed_dir, args.source))
    elif args.check:
        ok, reason, _ = check(args.check)
        print(f"{'ALLOWED' if ok else 'REFUSED'}: {reason}")
        raise SystemExit(0 if ok else 1)
    else:
        files = load()["files"]
        if not files:
            print("Registry is empty. Register footage first.")
        for digest, rec in files.items():
            print(f"{rec.get('source', '?'):13s} {digest[:12]}  {rec.get('name', '')}")
