"""Append section G to PROBLEMS.md, once.

Facts found while building growth_os/repack.py. Idempotent: a second run does
nothing when the heading is already there.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "PROBLEMS.md"
HEAD = "## G. Repack notes (2026-12-14)"

BODY = """## G. Repack notes (2026-12-14)

### G1. A live post keeps its words on Facebook and Instagram
- YouTube allows a change: `videos.update` for the title and the description,
  `thumbnails.set` for the cover.
- The Meta Graph API has no call to change the text of a published video. An
  Instagram caption cannot be edited after publish either.
- Effect: a repack reaches YouTube only. The old words stay live on Meta until
  the rights and the API allow a change.

### G2. The old cover text is part of the picture
- The claim ("99% MISS IT!") is drawn into the JPEG. It cannot be painted out
  without cutting the puzzle.
- Solution used: take a frame from the video, draw one red band at the top, put
  the new hook there. The band is y 0..340 and stops above the puzzle.
- A video with no local file cannot get a new cover. The plan says so.

### G3. A repack spends YouTube quota
- `videos.update` costs 50 units. `thumbnails.set` costs 50 units.
- One channel of 23 titles and 17 covers costs about 2,000 units of the 10,000
  a day. One upload already costs 1,600.
- Run a repack on a day with few uploads, or split it.

### G4. No written packaging strategy
- The rules live in `growth_os/channels.py` (restrictions, tone, call to
  action), `growth_os/limits.py` (lengths) and `growth_os/packaging.py`
  (bait list, hook first line). There is no single page called "the strategy".
- Effect: every repack must name the rule it follows. `growth_os/repack.py`
  does that in its header and in each plan row.

---

"""


def main() -> int:
    raw = TARGET.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8")
    if HEAD in text:
        print("already there, nothing to do")
        return 0
    body = BODY if crlf else BODY.replace("\r\n", "\n")
    if not text.endswith(("\n", "\r\n")):
        text += "\r\n" if crlf else "\n"
    text += body
    if crlf:
        text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    TARGET.write_bytes(text.encode("utf-8"))
    print(f"added section G, {len(text.splitlines())} lines now")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
