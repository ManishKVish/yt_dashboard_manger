#!/usr/bin/env python3
"""growth_os.approval - the approval state machine.

States
------
DRAFT              built, not sent for approval
PENDING_APPROVAL   waiting for a human; a queue row with this status is not
                   picked up, because the autopilot reads only SCHEDULED and
                   PARTIAL
APPROVED           a human approved these exact words
SCHEDULED          the row is in a queue and may publish
REJECTED           a human said no, with a reason

The rule that makes the state worth having
------------------------------------------
`content_hash` is one hash over the words that go live. An approval records the
hash it saw. Any edit changes the hash, and the state falls back to
PENDING_APPROVAL. A schedule needs the current hash to equal the approved hash,
so approved words are the words that publish.

Files
-----
state/approvals.json holds one record per video. Nothing else is written until
`--apply-queue PATH` is given, and that writes a `.bak_approval_<time>` copy
first.

Usage
  python -m growth_os.approval --week 2026-W51 --submit
  python -m growth_os.approval --list
  python -m growth_os.approval --approve <id> --by mansi
  python -m growth_os.approval --edit <id> --platform youtube --field title \
      --value "New title" --by mansi
  python -m growth_os.approval --schedule <id> --by mansi
  python -m growth_os.approval --ledger
  python -m growth_os.approval --write-queue <id> --queue PATH --apply
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import packaging
except ImportError:                                  # run as a plain script
    import packaging                                 # type: ignore

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_DIR = BASE_DIR / "state"
STORE = STATE_DIR / "approvals.json"

SCHEMA = 1
DRAFT = "DRAFT"
PENDING = packaging.PENDING_STATUS
APPROVED = "APPROVED"
SCHEDULED = "SCHEDULED"
REJECTED = "REJECTED"
STATES = (DRAFT, PENDING, APPROVED, SCHEDULED, REJECTED)

# A state only moves along these lines. `edit` is handled by edit(), not here,
# because it depends on the hash as well as the state.
ALLOWED = {
    DRAFT: (PENDING, REJECTED),
    PENDING: (APPROVED, REJECTED, DRAFT),
    APPROVED: (SCHEDULED, PENDING, REJECTED),
    SCHEDULED: (PENDING,),
    REJECTED: (DRAFT,),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def load(store: Path | None = None) -> dict:
    path = Path(store) if store else STORE
    if not path.exists():
        return {"schema": SCHEMA, "updated": "", "items": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise SystemExit(f"{path} is not valid JSON. Fix or remove it.")
    data.setdefault("items", {})
    return data


def save(store: dict, path: Path | None = None) -> Path:
    path = Path(path) if path else STORE
    path.parent.mkdir(parents=True, exist_ok=True)
    store["updated"] = _now()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(store, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    tmp.replace(path)
    return path


def _note(item: dict, status: str, by: str, text: str) -> None:
    item.setdefault("history", []).append(
        {"at": _now(), "from": item.get("status") or "", "to": status,
         "by": by, "note": text})


def new_item(package_doc: dict, by: str = "") -> dict:
    """A record for one package set, in state DRAFT."""
    row_id = f"{package_doc['channel']}_{package_doc.get('topic_id') or 'preview'}"
    return {
        "id": row_id,
        "channel": package_doc["channel"],
        "storyboard_id": package_doc.get("storyboard_id") or "",
        "status": DRAFT,
        "content_hash": package_doc.get("content_hash") or "",
        "hook": package_doc.get("hook") or "",
        "approved_hash": "",
        "approved_by": "",
        "approved_at": "",
        "reject_reason": "",
        "source": package_doc.get("source") or {},
        "packages": package_doc.get("packages") or {},
        "history": [{"at": _now(), "from": "", "to": DRAFT, "by": by,
                     "note": "built"}],
    }


def submit(item: dict, by: str = "") -> dict:
    if item.get("status") not in (DRAFT, REJECTED):
        raise ValueError(f"{item['id']} is {item.get('status')}, not DRAFT")
    _note(item, PENDING, by, "sent for approval")
    item["status"] = PENDING
    return item


def approve(item: dict, by: str, note: str = "") -> dict:
    """Approve the words on screen now. The hash is stored with the approval."""
    if not by:
        raise ValueError("An approval needs a name in --by")
    if item.get("status") not in (DRAFT, PENDING, APPROVED):
        raise ValueError(f"{item['id']} is {item.get('status')}, not approvable")
    current = packaging.content_hash(item["packages"])
    _note(item, APPROVED, by, note or f"approved hash {current[-8:]}")
    item["status"] = APPROVED
    item["approved_hash"] = current
    item["content_hash"] = current
    item["approved_by"] = by
    item["approved_at"] = _now()
    return item


def edit(item: dict, platform: str, field: str, value: str,
         by: str = "") -> dict:
    """Change one field. An approval of the old words does not carry over."""
    package = (item.get("packages") or {}).get(platform)
    if not isinstance(package, dict):
        raise KeyError(f"{item['id']} has no {platform} package")
    if field not in package:
        raise KeyError(f"{platform} has no field {field!r}. "
                       f"Known: {', '.join(package)}")
    before = item.get("status")
    package[field] = value
    item["content_hash"] = packaging.content_hash(item["packages"])
    item["edited_by"] = by or ""
    item["edited_at"] = _now()
    if before in (APPROVED, SCHEDULED) and item["content_hash"] != item.get("approved_hash"):
        _note(item, PENDING, by, "package edited, so the approval is void")
        item["status"] = PENDING
        item["approved_hash"] = ""
        item["approved_by"] = ""
        item["approved_at"] = ""
        item["invalidated_by_edit"] = True
    else:
        _note(item, before, by, f"{platform}.{field} edited")
    return item


def reject(item: dict, by: str, reason: str) -> dict:
    if not reason:
        raise ValueError("A rejection needs a reason")
    _note(item, REJECTED, by, reason)
    item["status"] = REJECTED
    item["reject_reason"] = reason
    return item


def schedule(item: dict, by: str = "") -> dict:
    """Move APPROVED to SCHEDULED. Refuses when the words changed."""
    if item.get("status") != APPROVED:
        raise ValueError(f"{item['id']} is {item.get('status')}, so it cannot "
                         f"become SCHEDULED")
    current = packaging.content_hash(item["packages"])
    if current != item.get("approved_hash"):
        _note(item, PENDING, by, "hash changed, so the approval is void")
        item["status"] = PENDING
        item["approved_hash"] = ""
        raise ValueError(f"{item['id']} was edited after approval; "
                         f"approve the new words first")
    _note(item, SCHEDULED, by, "ready for the queue")
    item["status"] = SCHEDULED
    return item


# --------------------------------------------------------------------------- #
# queue write
# --------------------------------------------------------------------------- #

def write_queue(item: dict, queue_path: Path, preview: dict | None = None,
                apply: bool = False) -> dict:
    """Add one SCHEDULED row to a queue file. Backup first, then atomic write.

    The row is refused unless the item is SCHEDULED and its hash still matches
    the approved hash. A dry run makes no file.
    """
    queue_path = Path(queue_path)
    if item.get("status") != SCHEDULED:
        raise ValueError(f"{item['id']} is {item.get('status')}, so it cannot "
                         f"enter a queue")
    current = packaging.content_hash(item["packages"])
    if current != item.get("approved_hash"):
        raise ValueError(f"{item['id']} changed after approval; "
                         f"approve it again")
    if not queue_path.exists():
        raise FileNotFoundError(queue_path)
    queue = json.loads(queue_path.read_text(encoding="utf-8"))
    if not isinstance(queue, list):
        raise ValueError(f"{queue_path} does not hold a list")

    doc = {"channel": item["channel"], "topic_id":
           item["id"].split("_", 1)[1] if "_" in item["id"] else "",
           "hook": item.get("hook") or "", "packages": item["packages"],
           "content_hash": current,
           "storyboard_id": item.get("storyboard_id") or ""}
    row = packaging.queue_row(doc, preview)
    row["id"] = item["id"]
    row["slug"] = item["id"]
    row["status"] = "SCHEDULED"
    row["approval"] = {"status": SCHEDULED, "content_hash": current,
                       "by": item.get("approved_by") or "",
                       "at": item.get("approved_at") or ""}

    ids = {str(r.get("id")) for r in queue if isinstance(r, dict)}
    if row["id"] in ids:
        raise ValueError(f"{row['id']} is already in {queue_path}")
    queue.append(row)

    result = {"queue": str(queue_path), "row": row, "applied": False,
              "backup": ""}
    if not apply:
        return result
    backup = queue_path.with_name(
        queue_path.name + f".bak_approval_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    shutil.copyfile(queue_path, backup)
    tmp = queue_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(queue, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    tmp.replace(queue_path)
    result.update({"applied": True, "backup": str(backup)})
    return result


# --------------------------------------------------------------------------- #
# command line
# --------------------------------------------------------------------------- #

def _store_items(args) -> dict:
    store = load(Path(args.store) if args.store else None)
    return store


def _find(store: dict, item_id: str) -> dict:
    for item in store["items"].values():
        if item.get("id") == item_id:
            return item
    raise SystemExit(f"No item {item_id}. Run --list.")


def html(store: dict, previews: dict | None = None,
         base: Path | None = None) -> str:
    """A read-only page with the three packages and the state of each video.

    It is one file. It has no form and no button, so it cannot approve anything
    by accident. The hub can link to it; this module does not edit the hub.
    """
    previews = previews or {}
    rows = []
    for item in store.get("items", {}).values():
        preview = previews.get(item["channel"]) or {}
        blocks = []
        for platform, package in (item.get("packages") or {}).items():
            fields = "".join(
                f"<div class='field'><b>{k}</b><pre>{_esc(v)}</pre></div>"
                for k, v in package.items())
            blocks.append(f"<div class='pkg'><h4>{platform}</h4>{fields}</div>")
        history = "".join(
            f"<li>{_esc(s.get('at'))} {_esc(s.get('from'))} to "
            f"{_esc(s.get('to'))} by {_esc(s.get('by'))}: "
            f"{_esc(s.get('note'))}</li>"
            for s in item.get("history") or [])
        video = preview.get("file") or ""
        shot = preview.get("thumb") or ""
        if shot and base is not None:
            try:
                # A relative src, so the page works from state/ and from a copy.
                shot = os.path.relpath(shot, str(base)).replace("\\", "/")
            except (ValueError, OSError):
                pass
        rows.append(f"""<section>
<h2>{_esc(item['channel'])} 
<span class='status {item['status'].lower()}'>{item['status']}</span></h2>
<p class='hash'>hash {_esc(item.get('content_hash'))} approved 
{_esc(item.get('approved_hash') or 'not yet')}</p>
{('<img src="' + _esc(shot) + '" alt="first frame">') if shot else ''}
<p class='video'>{_esc(video)}</p>
<div class='packages'>{''.join(blocks)}</div>
<ul class='history'>{history}</ul>
</section>""")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Approval view</title>
<style>
body{{font:15px/1.45 system-ui,sans-serif;margin:0;padding:24px;
background:#0f1115;color:#e7e9ee}}
h1{{font-size:20px;margin:0 0 4px}}
.status{{font-size:12px;padding:3px 8px;border-radius:10px;
background:#2a2f3a;vertical-align:middle}}
.status.approved{{background:#1d5c3a}} .status.pending_approval{{background:#6b4b12}}
.status.scheduled{{background:#1d3f6b}} .status.rejected{{background:#6b1d1d}}
.status.draft{{background:#333}}
section{{border-top:1px solid #262b36;padding:18px 0}}
.packages{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));
gap:12px}}
.pkg{{background:#171b23;padding:10px 12px;border-radius:8px}}
.pkg h4{{margin:0 0 6px;text-transform:capitalize;font-size:13px;color:#9aa4b6}}
pre{{white-space:pre-wrap;word-break:break-word;margin:0 0 8px;font:13px/1.4 ui-monospace,monospace}}
b{{font-size:12px;color:#7f8a9c}}
img{{max-width:180px;border-radius:8px;margin:8px 0;display:block}}
.hash,.video{{font:12px ui-monospace,monospace;color:#8b95a7;margin:4px 0}}
.history{{font-size:12px;color:#8b95a7}}
</style></head><body>
<h1>Approval view</h1>
<p class='hash'>Read only. No button, no form. Updated {_esc(store.get('updated'))}.</p>
{''.join(rows) or '<p>No item yet.</p>'}
</body></html>"""


def _esc(value) -> str:
    text = str(value if value is not None else "")
    return (text.replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace('"', "&quot;"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--week", help="ISO week for --submit")
    parser.add_argument("--packages", help="packages file for --submit")
    parser.add_argument("--store", help="approval store file")
    parser.add_argument("--submit", action="store_true",
                        help="add the packages file to the store")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--ledger", action="store_true",
                        help="print every item and its history")
    parser.add_argument("--approve", metavar="ID")
    parser.add_argument("--reject", metavar="ID")
    parser.add_argument("--reason", default="")
    parser.add_argument("--schedule", metavar="ID")
    parser.add_argument("--edit", metavar="ID")
    parser.add_argument("--platform", default="")
    parser.add_argument("--field", default="")
    parser.add_argument("--value", default="")
    parser.add_argument("--write-queue", metavar="ID")
    parser.add_argument("--queue", help="queue file for --write-queue")
    parser.add_argument("--preview", help="preview file for the video fields")
    parser.add_argument("--by", default="", help="who approves")
    parser.add_argument("--note", default="")
    parser.add_argument("--apply", action="store_true",
                        help="really write the queue (default: dry run)")
    parser.add_argument("--html", help="write a read-only approval page here")
    args = parser.parse_args(argv)

    store = _store_items(args)
    path = Path(args.store) if args.store else STORE
    changed = False

    if args.submit:
        src = Path(args.packages) if args.packages else None
        if src is None:
            week = args.week or ""
            files = sorted(STATE_DIR.glob(f"packages_{week}.json"
                                          if week else "packages_*.json"))
            if not files:
                print("No packages file. Run growth_os.packaging first.")
                return 2
            src = files[-1]
        doc = json.loads(src.read_text(encoding="utf-8"))
        for package_doc in doc.get("packages") or []:
            record = new_item(package_doc, args.by)
            if record["id"] in store["items"]:
                print(f"  kept {record['id']}: already in the store")
                continue
            submit(record, args.by)
            store["items"][record["id"]] = record
            print(f"  added {record['id']}: {record['status']}")
        changed = True

    if args.edit:
        item = _find(store, args.edit)
        if not (args.platform and args.field):
            raise SystemExit("--edit needs --platform and --field")
        edit(item, args.platform, args.field, args.value, args.by)
        print(f"  {item['id']}: {item['status']} "
              f"(hash {item['content_hash'][-8:]})")
        changed = True

    if args.approve:
        item = _find(store, args.approve)
        approve(item, args.by or "unnamed", args.note)
        print(f"  {item['id']}: {item['status']} "
              f"(approved hash {item['approved_hash'][-8:]})")
        changed = True

    if args.reject:
        item = _find(store, args.reject)
        reject(item, args.by or "unnamed", args.reason or "not said")
        print(f"  {item['id']}: {item['status']}")
        changed = True

    if args.schedule:
        item = _find(store, args.schedule)
        try:
            schedule(item, args.by or "unnamed")
        except ValueError as exc:
            save(store, path)
            raise SystemExit(str(exc))
        print(f"  {item['id']}: {item['status']}")
        changed = True

    if args.write_queue:
        item = _find(store, args.write_queue)
        previews = {}
        if args.preview:
            doc = json.loads(Path(args.preview).read_text(encoding="utf-8"))
            previews = {r.get("channel"): r for r in doc.get("previews") or []}
        queue = Path(args.queue) if args.queue else None
        if queue is None:
            raise SystemExit("--write-queue needs --queue PATH")
        result = write_queue(item, queue, previews.get(item["channel"]),
                             apply=args.apply)
        print(f"  row {result['row']['id']} -> {queue}"
              f"{' (written)' if result['applied'] else ' (dry run)'}")
        if result["backup"]:
            print(f"  backup {result['backup']}")

    if changed:
        save(store, path)

    if args.html:
        previews = {}
        if args.preview:
            doc = json.loads(Path(args.preview).read_text(encoding="utf-8"))
            previews = {r.get("channel"): r for r in doc.get("previews") or []}
        out = Path(args.html)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html(store, previews, out.parent), encoding="utf-8")
        print(f"  approval page: {out}")

    if args.list or not any((args.submit, args.approve, args.reject,
                             args.schedule, args.edit, args.write_queue,
                             args.ledger)):
        current = _store_items(args)
        if not current["items"]:
            print("No items yet. Run --submit after growth_os.packaging.")
        for item in current["items"].values():
            print(f"{item['id']:26s} {item['status']:16s} "
                  f"hash {str(item.get('content_hash'))[-8:]} "
                  f"approved {str(item.get('approved_hash') or '-')[-8:]}")

    if args.ledger:
        for item in store["items"].values():
            print(f"\n{item['id']}  {item['status']}")
            for step in item.get("history") or []:
                print(f"  {step['at']}  {step['from'] or '-':16s} -> "
                      f"{step['to']:16s} {step['by'] or '-'}  {step['note']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
