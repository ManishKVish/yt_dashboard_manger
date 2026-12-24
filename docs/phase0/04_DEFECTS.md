# Phase 0 — Existing Defects Report

Two groups. **A** comes from the running system and `PROBLEMS.md`. **B** is what the code audit
found and nobody logged yet. Each entry says what it costs and what blocks it.

## A. Defects already on record

| Id | Defect | Cost | Status |
|---|---|---|---|
| A1 | Facebook first comment fails on all 4 pages: `pages_read_user_content`, `pages_manage_engagement` are not granted | no first-comment engagement on FB | blocked on Meta review |
| A2 | Meta login asks for 10 rights, app grants 6 | insights and comments unavailable | blocked on Meta |
| A3 | No valid redirect URI for the local page | OAuth re-auth is manual | open |
| A4 | Hub edits not live (hub not restarted) | operator cannot see new checks | needs restart |
| A5 | YouTube quota spent | no uploads until 13:30 IST 2026-12-14 | wait |
| B1 | Custom thumbnail refused (403) on `gta6_central`, `mansi_wanders` | weak covers on 2 channels | open |
| B2 | Root `.env` Meta token is dead | a legacy script can read the dead token | open |
| B3 | YouTube reach report blocked for `tinytunes`; Reporting API disabled for the project | no impressions or CTR | GCP console |
| B4 | Wrong "made for kids" flag was written on some tinytunes videos | compliance risk on live videos | partly fixed (code), live videos need edit |
| B5 | No music claim or mute check | a claimed audio can mute a video | not built |
| B6 | Meta insights cannot be read: no `read_insights`, no `instagram_manage_insights` | IG/FB numbers are unknown, not zero | blocked on Meta |
| B7 | Many live posts have no YouTube link on record | archive cannot join to the platform | open |
| B8 | Hooks missing or not repeated in some videos | weak first 2 seconds | open |
| B9 | Almost all views sit on 4 posts (2,848 of 3,046) | totals mislead | fact, not a bug |
| B10 | `tinytunes` 1 ready item, `mansi_wanders` 0 | the queue starves | open |
| B11 | Stored titles cut mid-word: `... Ice Blue Sphe`, `| 3D Pixar Animation | T... #Shorts` | broken titles saved in data, poor mobile display | **confirmed in code, fix in Phase 1** |

## B. Found in the code audit (not on record)

### B12. Two publishers, duplicated Meta code
`pipeline_engine.publish_video` and `multi_publisher.publish_to_all_platforms` each implement
Facebook Reels and Instagram Reels uploads with different error handling.
`web_server.py`, `pipeline.py`, `dynamic_producer.py` and `autonomous_studio.py` call the second one.
Cost: a fix in one path does not fix the other; `multi_publisher` has no ledger, no quota guard,
no preflight, and no `made for kids` handling. Risk: a legacy script can bypass every guard.

### B13. `daily_scheduler.py` can double-post
It selects `SCHEDULED` items itself, does not use `publish_ledger` or `platform_targets.json`, and
marks items `PUBLISHED` on its own. If it runs while the autopilot runs, the same video can go
live twice. It is launched by `RUN_DAILY_12PM_AUTOPILOT.bat`.

### B14. Channel identity is guessed from a path string
`publish_video` decides the channel by substring (`"gta6" in env_str`). A new folder name or a
different call order silently posts with another channel's category and kids flag. Fix: pass
`channel_id` explicitly, with the string check as fallback.

### B15. Title cut is not measured in characters or bytes
`_shorten_mobile_title(title, 68)` cuts at an index, then appends `... #Shorts`. Emoji and
multi-byte characters make the real length differ, and YouTube's limit is 100 characters, mobile
display is about 60. The rule should cut at a word boundary and test the final string.

### B16. Cover baking copies the video on every publish
`publish_video` writes `<name>_3plat_cover.mp4` each time it is called. A `PARTIAL` retry makes
another copy. Output grows and disk pressure on a 3 GB VPS is real (`preflight.check_disk`).

### B17. No second-dimension learning
The queue records `type` only for `sharper_daily`, and no field marks an experiment. There is no
way to compare "car tracking vs spatial reasoning vs memory" at equal age. The data needed exists
in `analytics.json`; the structure to compare it does not.

### B18. Archive is manual
`post_archive.py --fetch` is not in any schedule. So `records/` numbers can be days old and
`PROBLEMS.md` B9 was computed from a stale file. Fix: add one daily step, or run it before any report.

### B19. 33 `SCHEDULED` items, 23 dead rows
`tinytunes` holds 23 `WONT_POST` items in the same array. Every reader filters them out by hand.
They should move to a closed file so counts mean something.

### B20. No tests, no git
Nothing checks the ledger rules, the platform flags, or the state machine. A wrong edit is found
only after a live run. Backup today is a manual zip (`backups/phase0_20261213/`).

### B21. Windows code page
Several scripts print emoji. Some reconfigure stdout to UTF-8, some do not. A redirected run can
crash on `UnicodeEncodeError`. Run pattern must keep `PYTHONIOENCODING=utf-8`.

## Severity order for Phase 1

1. B11 + B15 (title cut) — cheap, touches every post, visible in search.
2. B13 (double-post risk) — one wrong `.bat` click duplicates a video publicly.
3. B12 + B14 (publisher duplication, channel guess) — makes every later module unsafe.
4. B6 + B18 (analytics truth and freshness) — without numbers, no learning.
5. B16, B19, B10 — hygiene and supply.
6. A1, A2, B1, B3 — external, cannot be fixed in code.
