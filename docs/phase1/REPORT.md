# Phase 1 — Report

Date: 2026-12-13. Scope: the four items in `docs/phase0/08_PHASE_PLAN.md` §Phase 1.
No publishing code path was rewritten. Nothing was uploaded.

## 1. What changed

| File | Change | Risk |
|---|---|---|
| `growth_os/__init__.py` | new package | none, nothing imports it yet except `limits` |
| `growth_os/limits.py` | new: one list of platform limits | none |
| `growth_optimizer.py` | word-safe title cut, `_clip()`, limits from `growth_os` | low: same function names, same call sites |
| `three_channel_autopilot.py` | `refresh_archive_once_a_day()`, `_run_step(*extra)` | low: runs after the last slot, never raises |
| `post_archive.py` | `freshness()`, `FRESH_HOURS`, one line in the report header | none: report text only |
| `tests/test_titles.py` | new: 11 tests | none |
| `PROBLEMS.md` | B11, B15, B18 closed; D8, D9 added | none |

## 2. The title cut (B11, B15)

Old rule: `clean[:max_len - 11].rstrip() + "... #Shorts"`. It cut at an index, so a word broke,
and it counted Python characters, so an emoji counted as 1 while the platform counts 2.

New rule, in `_shorten_mobile_title`:

1. Strip `#Shorts` and `#Reels`, collapse spaces.
2. If `title + " #Shorts"` fits the target, return it.
3. Else cut at the last space that fits, then add `... #Shorts`.
4. Measure with `_title_len()`, which returns the larger of characters and UTF-16 units.
5. Cap the target at `limits.YOUTUBE_TITLE` (100).
6. If one word is longer than the budget, hard-cut it. The result is still under the cap.

A second run on the result returns the same string, so a repair pass cannot damage a title.

`_clip()` applies the same word-boundary rule to the 80-character Facebook title, which used a
plain `[:80]` slice before.

## 3. The repair command was dropped, on purpose

The plan asked for a repair command with a dry run. I wrote it and ran the dry run. It found a
blocking fact:

```
batch_20_10_mot_plasma_gold
  title    'Only 1% Solve This! Plasma Rose BG + Solar Gold & Rose Spher'
  yt_title 'Only 1% Solve This! Plasma Rose BG + Solar Gold & Rose Spheres 🧠 #Shorts'
```

The queue `title` field already holds the cut string. The full text is not stored anywhere. A
repair pass would copy `... Rose Spher` into `yt_title` and lose the emoji. That is worse than
leaving the row alone. The command is removed. Old rows stay as they are; new rows use the new
rule. This is the honest limit of the fix.

## 4. Daily archive step (B18)

`refresh_archive_once_a_day()` runs `post_archive.py --fetch` in its own process, after the 20:00
slot, at most once a day. It uses the same pattern as the analytics refresh: a failure prints one
line and the run continues. State key: `archive_refresh` in `autopilot_state.json`.
Timeout: `POST_ARCHIVE_TIMEOUT`, default 300 s.

`post_archive.py --fetch` rebuilds the archive first, so one step does both jobs.

## 5. Report freshness

`records/POSTS_REPORT.md` now starts with the age of the newest stored number:

- `Numbers are fresh: newest read 1.5 h ago (...)` when 24 h or less.
- `**Numbers are 51.2 h old** ... Run python post_archive.py --fetch` when older.
- `No number is stored yet.` when the archive has no statistics.

## 6. Checks run

```
python -m unittest discover -s tests        -> 22 tests OK (11 ledger + 11 title)
python -m py_compile <6 files>              -> exit 0
python three_channel_autopilot.py --status  -> 4 channels, exit 0
python post_archive.py --build              -> same post count as before
```

Not checked: a live 20:00 run, because that would publish. The archive step is only proven to
import and to be wired; it has not run inside a real slot.

## 7. Rollback

Copy the file back from `backups/phase0_20261213/phase0_core_backup.zip`, or revert the six files
above. `growth_os/` can be deleted; nothing else imports it.

## 8. Next

Phase 2 (topic intelligence and calendar) is new files only. Phase 3 holds the open request about
hooks and storytelling on all four channels.
