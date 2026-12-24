# Phase 0 — Publishing Dependency Diagram

## 1. The one real publisher

```
                         ┌──────────────────────────────┐
                         │ KidsShortsPipeline           │
                         │ pipeline_engine.py            │
                         │ __init__(env_file, token_file)│
                         └──────────────┬───────────────┘
                                        │ publish_video(...)
   ┌────────────────────────────────────┼────────────────────────────────────┐
   │                                    │                                    │
   ▼                                    ▼                                    ▼
1. YouTube Shorts                   2. Facebook Reels                  3. Instagram Reels
   youtube_quota.require()             GET /{page_id}?fields=access_token  _publish_instagram_reel()
   get_youtube_service()               POST /{page_id}/video_reels start    POST /{ig_id}/media
   videos().insert() 1600 units        POST upload_url (rupload)            POST upload_uri
   thumbnails().set()                  POST video_reels finish             poll status_code
   privacyStatus = "public"            title[:80]                          POST /media_publish
   title[:100]                         description = fb_caption
   madeForKids: tinytunes only
                                       4. First comment (_first_comments_safe)
                                          YouTube, Facebook, Instagram. Skipped where
                                          the platform disallows it (kids = no YT comments).
                                       5. Telegram sendVideo (optional per channel)
                                       6. _record_publication() -> published_database.json
                                       returns {"youtube": {...}, "facebook": {...},
                                                "instagram": {...}, "telegram": {...}}
```

Before any of that, `publish_video` does three things that change the file it uploads:

- `growth_optimizer.generate_high_ctr_thumbnail()` makes a cover JPG from the title.
- `growth_optimizer.bake_cover_into_video()` writes `<name>_3plat_cover.mp4` and uploads **that**
  copy to all three platforms. The master file is left untouched (good).
- `preflight.require_meta()` raises before YouTube is called when a Meta platform is requested
  and the token is dead. This is the guard that stops a wasted upload.

## 2. Callers (entry points) — who can publish

| Caller | Function | Used today |
|---|---|---|
| `three_channel_autopilot.py` | `run_daily_post` -> `publish_video` / `publish_photo` | **yes, live scheduler** |
| `channel_hub_web.py` | 6 routes -> `publish_video` / `publish_photo` (lines 1560, 1923, 1997, 2000, 2007, 2267, 2819, 3962) | yes, manual |
| `daily_scheduler.py` | `run_daily_batch` -> `publish_video` | legacy, still runnable |
| `auto_studio_daemon.py` | `pipeline.publish_video` | legacy |
| `multi_publisher.publish_to_all_platforms` | own YouTube+FB+IG upload | used by `pipeline.py`, `web_server.py`, `autonomous_studio.py`, `dynamic_producer.py`, `build_and_upload_johny.py` |
| one-off scripts (`post_*.py`, `publish_*.py`, `produce_alphabet_series.py`, `temp/*.py`) | `publish_video` / `publish_to_all_platforms` | run by hand |

So there are two publishers, not one. Any new system must call `publish_video` and must not
add a third path.

## 3. Guard chain around a publish

```
platform_targets.json ──► publish_ledger.channel_targets(ch)
                              │
queue item ──► missing_platforms(item) ──► platform_flags(item) = {yt, fb, ig, tg: bool}
                              │
                              ├─ blocked_platforms(item)  -> skip / park item
                              └─ preflight.require_meta(ch) -> MetaNotReady
                                        │
youtube_quota.require()  ◄──────────────┘  QuotaBlocked
                                        │
                                        ▼
                                  publish_video(platforms=flags, ...)
                                        │
                                        ▼
                        self.last_errors {platform: reason}
                        self.last_comment_state {platform: {...}}
                                        │
                                        ▼
                    publish_ledger.record_attempt() + finalize()
                        SCHEDULED / PARTIAL / PUBLISHED / WONT_POST
```

Rules the adapter must keep:

1. Pass `platforms=platform_flags(item)`, never `True` everywhere. That is what stops a retry
   from uploading to YouTube a second time.
2. Read `pipeline.last_errors` and `pipeline.last_comment_state` after the call.
3. Go through `mark_published()` or the failure counters and cool-offs break.
4. Keep `preflight.require_meta` and `youtube_quota.require` in place.

## 4. Failure and retry behaviour

- Per platform, `publish_failures[p] = {count, last_attempt, reason, retry_after, cool_off_hours, transient}`.
- 2 failures park the platform. Transient fault: 3 h cool-off, up to 5 tries. Permanent: 168 h.
- Every gap blocked -> the queue item is skipped, not starred.
- 3 runs in a row with nothing live -> channel paused; `--resume CHANNEL` clears it.
- Partial publish -> item stays `PARTIAL` and only the gaps are retried.
- A failed run never marks a platform published. `merge_results` only ever adds truth.

## 5. Analytics dependencies

```
yt_analytics.py  -> YouTube Analytics API (views, retention)  -> channels/<ch>/analytics.json
yt_reach.py      -> YouTube Reporting API (impressions, CTR)  -> blocked: API not enabled
meta_insights.py -> Graph API (IG media, FB reel)             -> blocked: missing rights
post_archive.py  -> queue live_urls + youtube.videos.list     -> records/post_archive.json
post_archive.py --export                                      -> records/export_posts.{json,csv}
```

`three_channel_autopilot.refresh_analytics_once_a_day()` runs the first three in child
processes, once a day, after the slot. A failure there can never stop a publish (by design).

## 6. Diagram of data that crosses module borders

```
channels/<ch>/queue_database.json   the only object shared by producer, scheduler,
                                    publisher, ledger, archive and hub
platform_targets.json               read by ledger on every call
.env + channels/<ch>/.env           read by pipeline_engine, preflight, meta_insights
autopilot_state.json                slots, runs, analytics_refresh
published_database.json             342 raw publish records, written by pipeline_engine
records/post_archive.json           derived, 423 rows, written by post_archive
```
