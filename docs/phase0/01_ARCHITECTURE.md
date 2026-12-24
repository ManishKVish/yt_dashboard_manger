# Phase 0 — Repository Architecture Report

Audit date: 2026-12-13. Read-only audit. No production publishing code was changed.

## 1. What the project is

A single Windows folder that produces and publishes vertical Shorts for four brands.
It is not a package. Every module sits in the root folder and imports its neighbours by name.
The Python environment is global (`python` on PATH, plus a hard-coded Python 3.11 path in some `.bat` files).

| Item | Value |
|---|---|
| Root | `C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator` |
| Python files in root | ~150 |
| Core publish modules | 6 |
| Web servers | 2 (`channel_hub_web.py` on port 5050, `web_server.py` legacy) |
| Databases | none. JSON files only. |
| Tests | none before this phase |
| Version control | **none**. `git status` says "not a git repository". |

## 2. Layers

```
RUN_DAILY_3CHANNEL.bat  ->  three_channel_autopilot.py   (the live scheduler)
START.bat               ->  channel_hub_web.py           (the live hub, port 5050)
RUN_DAILY_12PM_AUTOPILOT.bat -> daily_scheduler.py       (legacy, tinytunes only)
START_WEB_DASHBOARD.bat ->  web_server.py                (legacy dashboard)
```

Live path (the one that posts 5 videos a day):

```
three_channel_autopilot.run_daily_post(slot)
  1. preflight.meta_readiness()          stop if the Meta token cannot carry a run
  2. youtube_quota.readiness()           stop if today's units are gone
  3. for each channel in the slot:
       publish_ledger.get_next_scheduled()   pick first SCHEDULED/PARTIAL item that
                                             still has a missing platform
       pipeline_engine.KidsShortsPipeline.publish_video()
       publish_ledger.mark_published()       merge results, count failures, finalize
  4. error budget: 3 failed runs in a row pauses a channel
  5. save autopilot_state.json
  6. refresh_analytics_once_a_day()      yt_analytics -> yt_reach -> meta_insights
  7. last slot of the day: ensure_queues_have_content(5)
```

## 3. Module groups

| Group | Modules | Role |
|---|---|---|
| Schedule / entry | `three_channel_autopilot.py`, `daily_scheduler.py`, `auto_runner.py`, `auto_studio_daemon.py`, `autonomous_studio.py` | decide when and what to post |
| Publish core | `pipeline_engine.py` | the only real publish implementation: YouTube, Facebook Reels, Instagram Reels, first comment, Telegram |
| Publish helpers | `publish_ledger.py`, `youtube_quota.py`, `preflight.py` | truth about "is it live", quota, token readiness |
| Older publisher | `multi_publisher.py`, `pipeline.py` | a second, smaller YouTube/FB/IG path used by legacy scripts and `web_server.py` |
| Metadata | `growth_optimizer.py`, `hook_library.json` | title trim, cover hook, captions, CTA, thumbnail, cover bake |
| Production | `pipeline_engine` (image, song, render, encode), `dynamic_producer.py`, `*_producer.py`, `render_*.py`, `assemble_*.py` | make the video file |
| Queue / topics | `channels/<ch>/queue_database.json`, `topics_database.json`, `topics_catalog.json`, `review_queue_manager.py`, `topic_queue_manager.py`, `puzzle_injector.py` | content supply |
| Analytics | `yt_analytics.py`, `yt_reach.py`, `meta_insights.py`, `post_archive.py`, `growth_audit.py` | numbers |
| Hub | `channel_hub_web.py` (6,312 lines), templates inside the file | manual control, preview, publish, tokens |
| Support | `drive_delivery.py`, `cookie_jars.py`, `auth_server.py`, `sync_to_gdrive.py`, `_send_telegram_alert`, `preflight.send_telegram` | side services |

## 4. Configuration

| File | Scope | Notes |
|---|---|---|
| `.env` | root, shared | Gemini, Meta app id/secret, Telegram, YouTube privacy, made-for-kids default |
| `channels/<ch>/.env` | per channel | page id, IG account id, Meta token, Telegram, channel name |
| `channels/<ch>/token.json` | per channel | YouTube OAuth refresh token |
| `client_secret.json` | root | one OAuth client for all four channels |
| `platform_targets.json` | all channels | which platforms each channel uses. Read live on every call, edited without restart. |
| `config.json` | legacy tinytunes | topics and schedule for the old dashboard |

`pipeline_engine.publish_video()` works out the channel from the **path of the env file**
(`"sharper_daily" in env_str`). This is the only channel identity that reaches the publisher.
It is fragile but it is the current contract.

## 5. Strengths to keep

- `publish_ledger.py` is a solid piece of design: per-platform truth, cool-offs, transient
  versus permanent faults, `WONT_POST` close, duplicate-id repair. Do not replace it.
- Preflight stops a whole slot before any upload when Meta or quota cannot work.
- Quota accounting is conservative and per Pacific day.
- Queue writes keep a `.json.bak` copy.
- `post_archive.py` already reads the queue as the single source of published posts.

## 6. Structural weaknesses

1. **Three ways to publish.** `pipeline_engine.publish_video`, `multi_publisher.publish_to_all_platforms`,
   and `daily_scheduler` each own an upload path. Two of them duplicate FB and IG code.
2. **Three web entry points** (`channel_hub_web`, `web_server`, `studio_hub` CLI).
3. **State spread over 8+ JSON files** with no schema version and no foreign keys:
   `autopilot_state.json`, `channel_error_budget.json`, `youtube_quota.json`,
   `published_database.json`, `history.json`, `records/post_archive.json`, 4 queue files, 1 root mirror.
4. **No approval stage.** A `SCHEDULED` item is published on the next slot automatically.
5. **No experiment concept.** The queue has a loose `type` key on sharper_daily only.
6. **No tests, no git.** Any change is unverified by machine and unrevertable by tool.
7. **Hub file is 6,312 lines** in one class-free Flask file with HTML in strings.
8. **Two `queue_database.json` layouts** (older items lack `type`, `scheduled_at`, `dead_letter`).

## 7. Facts about the accounts and limits (2026-12-13)

- All four channels use one Google project `284338235866`: 10,000 units a day, 1,600 per upload, so 6 uploads is the hard ceiling.
- `platform_targets.json`: tinytunes YT+FB, sharper_daily YT+IG+FB, gta6_central YT+FB, mansi_wanders YT+IG.
- Meta: page tokens work for posting, but first comment and insights need rights the app does not have (`A1`, `B6`).
- YouTube quota was spent at audit time. It resets 13:30 IST on 2026-12-14.
