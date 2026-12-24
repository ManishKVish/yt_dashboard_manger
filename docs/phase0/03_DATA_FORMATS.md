# Phase 0 — Data and File-Format Report

## 1. Queue item (the most important object)

Path: `channels/<channel>/queue_database.json`. A JSON array. One array element is one video.
A copy of the last written queue is also written to the root `queue_database.json` (legacy mirror).
`save_queue()` keeps `queue_database.json.bak` before every write.

Keys seen on 2026-12-13 (4 files, 117 items):

| Key | Type | Meaning | Present on |
|---|---|---|---|
| `id` | str | stable id, e.g. `car_batch01_07`, `gta6_...` | all |
| `slug` | str | file-name stem | all |
| `channel` | str | `tinytunes` / `sharper_daily` / `gta6_central` / `mansi_wanders` | all |
| `title` | str | internal title | all |
| `yt_title` | str | the YouTube title as uploaded | all |
| `description` | str | YouTube description | all |
| `tags` | list[str] | YouTube tags (not hashtags) | all |
| `hook` | str | on-screen hook, max 4 words after `clean_hook` | all |
| `cover_hook` | str | text put on the generated cover | most |
| `ig_caption` | str | Instagram caption | all |
| `fb_caption` | str | Facebook description | all |
| `fb_title` | str | Facebook title (cut to 80 chars at publish) | all |
| `pinned_comment` | str | text of the first comment | most |
| `first_comment` | dict | `{platform: {post_id, ...}}` proof a comment is live | some |
| `type` | str | content format, e.g. `taxi_highway`, `pov_quiz`, `letter_phonics` | sharper_daily only |
| `answer` / `answer_at_6h` | str | puzzle answer, optional 6 h follow-up | sharper_daily |
| `is_image_only` | bool | POV PNG: Facebook photo path, no video | some |
| `video_file` / `video_path` | str | file name / absolute path | all |
| `thumbnail_file` / `thumbnail_path` | str | cover | most |
| `thumb_offset_ms` | int | 0 when a cover is baked at t=0 | all |
| `cover_baked` | bool | cover is already in the video | some |
| `duration` | num | seconds | some |
| `footage_source`, `footage_sha256`, `source_url`, `asset_note` | str | provenance | gta6 / mansi |
| `drive` | dict | Google Drive copy | some |
| `order` | int | queue priority | all |
| `generated_at` | ISO str | created | all |
| `scheduled_at` | ISO str | `YYYY-MM-DDTHH:MM`, not before this time | sharper_daily |
| `published_at` | ISO str | first live time | some |
| `status` | str | see below | all |
| `live_urls` | dict | `{platform: {id, url}}` — the only truth about what is live | all |
| `platform_gaps` | list | missing platforms, written by `finalize()` | most |
| `publish_failures` | dict | per-platform failure record | some |
| `dead_letter` | bool | needs a human | rare |
| `attempts` | int | old counter | gta6 only |
| `closed_reason`, `closed_at` | str | why an item is `WONT_POST` | tinytunes |

### Status values

| Status | Set by | Meaning |
|---|---|---|
| `SCHEDULED` | generator, `finalize` | not live anywhere, or every platform failed |
| `PARTIAL` | `finalize` | live on some target platforms, gaps remain |
| `PUBLISHED` | `finalize` | every target platform confirmed |
| `NEEDS_RENDER` | operator | file not ready, never touched by the scheduler |
| `WONT_POST` | `close_if_file_missing` | operator decision, file gone, gaps cannot close |

### Counts at audit time

| Channel | items | PUBLISHED | PARTIAL | SCHEDULED | WONT_POST |
|---|---|---|---|---|---|
| tinytunes | 40 | 16 | 0 | 1 | 23 |
| sharper_daily | 58 | 28 | 2 | 28 | 0 |
| gta6_central | 15 | 10 | 1 | 4 | 0 |
| mansi_wanders | 4 | 4 | 0 | 0 | 0 |
| **total** | **117** | **58** | **3** | **33** | **23** |

The queue is thin where it matters: tinytunes has 1 ready item, mansi_wanders has 0.

## 2. Other data files

| File | Shape | Writer | Reader |
|---|---|---|---|
| `autopilot_state.json` | `{slots: {"dateTslot": {...}}, runs: [...30], analytics_refresh: {...}}` | autopilot | autopilot, hub |
| `channel_error_budget.json` | `{channel: {consecutive_failures, paused}}` | autopilot | autopilot, hub |
| `youtube_quota.json` | `{day: {units, uploads, exhausted}}`, Pacific day keys | `youtube_quota` | autopilot, pipeline |
| `published_database.json` | list of 342 `{timestamp, file, title, results}` | `pipeline_engine._record_publication` | legacy scripts |
| `history.json` | multi-platform history list | `multi_publisher` | `web_server` |
| `records/post_archive.json` | `{posts: {key: {...}}, legacy: {...}}`, 423 rows | `post_archive.py` | export, report |
| `records/export_posts.json` | 84 posts + 339 legacy + accounts + caveats | `post_archive.py --export` | analysis |
| `channels/<ch>/analytics.json` | per-video and per-day numbers, `NULL` when not measured | `yt_analytics`, `yt_reach`, `meta_insights` | hub, archive |
| `channels/<ch>/queue_cursor.json` | last posted index | producers | producers |
| `topics_database.json` | list of topic objects with `hook`, `tags`, `status` | topic tools | hub, producers |
| `platform_targets.json` | `{default: [...], channels: {...}}` | operator | ledger |
| `hook_library.json` | hook templates per channel and format | operator | lint, archive |

## 3. Identity rules (must not break)

- **Queue item id** is the join key everywhere: hub, ledger, archive, logs. Never change it.
- **`live_urls` is the truth.** A post counts as published only when every target platform has a value there.
- Instagram is stored as a **media id only**; the public shortcode URL is not derivable and is not stored.
  This is a real gap (`B7`).
- The archive keys a post by `channel + id`, and falls back to `unknown` for 339 older rows.

## 4. Format problems found

1. **Two generations of items.** 23 tinytunes rows and older rows have no `type`, no `scheduled_at`,
   and different `order` meaning. Nothing validates the shape.
2. **Root mirror.** `save_queue()` writes the same array to `queue_database.json` at the root. Nothing
   reads it any more, and a stale copy invites confusion.
3. **No schema version, no writer lock.** Two processes can load-modify-save the same channel file
   (hub and autopilot). Last writer wins.
4. **No foreign keys.** `published_database.json` and the queue share no id, so a platform result
   cannot be traced from the raw record to the queue item.
5. **Numbers have three states, informally.** `0`, `null` and missing all appear. Only
   `post_archive` treats `null` as "not measured". Any new report must keep that distinction.
6. **Titles are stored truncated** (`B11`): `_shorten_mobile_title()` cuts at a fixed index, so
   words break (`... Ice Blue Sphe`). The queue holds the damaged text, and the archive copies it.

## 5. Size and growth

| File | Size now |
|---|---|
| `records/post_archive.json` | 407 KB |
| `records/export_posts.json` | 338 KB |
| `channels/sharper_daily/queue_database.json` | 134 KB |
| `channels/tinytunes/queue_database.json` | 99 KB |
| `channels/<ch>/queue_database.json.bak*` | 30+ files, never cleaned |

JSON is fine at this size. It stops being fine when snapshots at 1 h / 6 h / 24 h / 48 h / 7 d / 30 d
for every post exist: that is 6 rows per post per platform, and a full rewrite on each save.
This is the trigger for the SQLite layer in Module 11.
