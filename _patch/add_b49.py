"""Add B49 to PROBLEMS.md: the status poll writes to a missing element."""
from pathlib import Path

path = Path("PROBLEMS.md")
text = path.read_text(encoding="utf-8")

anchor = "## C. Not checked yet (we changed code, but did not test it live)"
if "B49." in text:
    raise SystemExit("B49 is already in PROBLEMS.md")
if text.count(anchor) != 1:
    raise SystemExit("section C anchor not found once")

block = """### B49. The hub status poll writes to a missing element
- Seen 2026-12-14 in the browser console, on the new Video Intelligence tab.
- `loadStatus` sets `credsBadges.innerHTML`, but no element has that id.
- Effect: the console logs an error every 3.5 seconds. The page still works.
- Cause: the badge row left the template, but the write stayed in the script.
- Status: OPEN. Not fixed here, because this task added the new tab only.

"""

path.write_text(text.replace(anchor, block + anchor, 1), encoding="utf-8")
print("B49 added")
