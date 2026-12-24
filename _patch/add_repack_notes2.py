"""Add the two findings from the first real repack run to PROBLEMS.md."""
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PATH = BASE / "PROBLEMS.md"
MARK = "### G5."

BLOCK = """### G5. YouTube caps thumbnail uploads per account
- Seen 2026-12-14 during the first repack. Ten covers went up, then every
  `thumbnails.set` call returned HTTP 429: "The user has uploaded too many
  thumbnails recently".
- The cap is per account, not per video and not quota units. It does not show
  in `youtube_quota.py`. We do not know the reset time. It is hours, not seconds.
- Effect: a repack cannot set 19 covers in one run. Do about 10, wait, then run
  again. A second run skips videos that already match, so nothing is sent twice.
- Command to finish the covers later:
  `python -m growth_os.repack --render --apply --thumbs --include-holds`

### G6. Nine queue rows point at videos that are not on YouTube
- Ids: `LUSnXSpCQJQ`, `9kO6NrPrQGQ`, `-8SINzPz8Ug`, `ZpcX6-_zdgc`,
  `uaaLUXFfsrY`, `XkMDh1T13Qw`, `mW_fZUNb1ZY`, `JveEeEfZp8c`, `OSURnKgSMyM`.
- `videos.list` with all four channel tokens returns no item. `oembed` returns
  404, so the video is not public either.
- Effect: the queue calls them live, but there is nothing to update. A repack
  reports them as missing. This is not a packaging fault.
- Cause not known. The archive rows for these ids hold no view count and no
  post time, so the upload may never have finished.

### G7. `--apply --thumbs` alone sends no cover
- A cover file path is filled only by `--render` in the same run.
- Seen 2026-12-14: the first apply changed 17 titles and descriptions and set
  zero covers, with no error.
- Fixed: the run now says so and turns the cover step off. Use `--render`.

"""


def main() -> int:
    text = PATH.read_text(encoding="utf-8")
    if MARK in text:
        print("already present")
        return 0
    head, sep, tail = text.rpartition("\n---\n")
    if sep:
        text = head + "\n" + BLOCK + sep + tail
    else:
        text = text.rstrip("\n") + "\n\n" + BLOCK
    PATH.write_text(text, encoding="utf-8")
    print(f"added G5..G7, file is {len(text.splitlines())} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
