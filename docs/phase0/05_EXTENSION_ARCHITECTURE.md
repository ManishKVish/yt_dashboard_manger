# Phase 0 — Proposed Extension Architecture

## 1. Rule that shapes every choice

The publisher is a black box that works. The new system sits **beside** it and **feeds** it.
Nothing in `pipeline_engine.py`, `publish_ledger.py`, `preflight.py`, `youtube_quota.py`,
`platform_targets.json` or the queue schema is rewritten. They are called.

## 2. New package: `growth_os/`

A new folder, imported by new code only. Old scripts keep working without it.

```
growth_os/
  __init__.py
  config.py        channels.py   brand.yaml-like channel config in one JSON: identity, audience,
                                 tone, formats, frequency, restrictions, hook + story templates
  db.py            SQLite: schema, migrations, one writer lock, JSON import/export
  models.py        dataclasses: Topic, Idea, Script, Asset, Package, Approval, Job, Post,
                                 Snapshot, Experiment, Recommendation. Stable ids.
  research.py      Module 2: trend + gap analysis from own data. No invented news.
  calendar.py      Module 3: daily/weekly plan, duplicate detection, format balance
  storytelling.py  Module 4: concept + storyboard + narration from per-brand templates
  production.py    Module 5: orchestration over EXISTING producers + QC checks
  packaging.py     Module 6: per-platform metadata, word-safe truncation, limits
  approval.py      Module 7: state machine, version hash, platform subsets
  adapter.py       Module 8: queue item -> existing publish_video, through the ledger
  analytics.py     Module 9: snapshots at 1h/6h/24h/48h/7d/30d, NULL vs 0 vs ERROR
  performance.py   Module 10: equal-age comparison, medians, min sample, experiments
  dashboard.py     Module 12: read-mostly views on top of the existing hub
  cli.py           `python -m growth_os <command>`
```

Why a package and not more root scripts: the root already has ~150 files, and a package gives
one import surface, one place for the DB, and one CLI.

## 3. Where it plugs in

```
            ┌───────────── research / calendar / storytelling ─────────────┐
            │  writes Topic, Idea, Script, Package rows (SQLite)          │
            └───────────────────────────┬────────────────────────────────┘
                                        ▼
                       production orchestration (calls existing producers)
                                        ▼
                              QC checks + real preview
                                        ▼
                     approval (state machine, version hash, per platform)
                                        ▼
        adapter.py: render one queue item dict EXACTLY as today's schema
                                        ▼
   channels/<ch>/queue_database.json  ──►  three_channel_autopilot (unchanged)
                                        ▼
                    pipeline_engine.publish_video(platforms=flags)  (unchanged)
                                        ▼
                    publish_ledger.mark_published()  (unchanged)
                                        ▼
              analytics snapshots (existing scripts + new snapshot writer)
```

The adapter is the only new writer to the queue, and it writes the same keys the autopilot
already reads. If the growth OS is switched off, the queue still works and the autopilot still posts.

## 4. Approval gate without touching the scheduler

The scheduler picks the first `SCHEDULED` item that still has a gap. A new item must therefore not
be `SCHEDULED` until a human approves it.

Proposal: a new status value `PENDING_APPROVAL`, written only by `growth_os`. The scheduler
already ignores anything that is not `SCHEDULED` or `PARTIAL`, so no scheduler change is needed.
At approval, the item becomes `SCHEDULED` and `order` is set. This is a one-word change on an
existing enum, and it is backward compatible: old items never carry it.

`NEEDS_RENDER` shows the operator states are already tolerated. The same mechanism carries the rest:
`IDEA -> SCRIPT_GENERATED -> ASSETS_GENERATED -> VIDEO_RENDERED -> QUALITY_CHECKED ->
PENDING_APPROVAL -> APPROVED/SCHEDULED -> PUBLISHING -> PUBLISHED`, plus `REJECTED`,
`REVISION_REQUIRED`, `FAILED`, `CANCELLED`.

Approval validity: store `content_hash` (sha256 of video file size+mtime+title+captions+thumb) on
the approval row. Any later edit changes the hash, so the approval no longer matches, and the item
returns to `REVISION_REQUIRED`. No time-based rule can fake this.

## 5. Database

SQLite first, at `state/growth_os.db`. Why: one machine, one scheduler, one hub. WAL mode plus a
single writer process is enough. PostgreSQL only if a second worker ever appears.

```sql
channels(id, name, audience, tone, language, formats_json, targets_json, restrictions_json)
platform_accounts(id, channel_id, platform, account_id, display_name, enabled)
topics(id, channel_id, title, angle, reason, format, hook, complexity, freshness,
       risk_flags_json, sources_json, researched_at, used_post_id)
ideas(id, topic_id, channel_id, status, created_at)
scripts(id, idea_id, version, storyboard_json, narration, cta, hash, created_at)
assets(id, script_id, kind, path, sha256, duration, created_at)
packages(id, script_id, platform, title, description, tags_json, caption,
         hashtags_json, thumb_path, limits_checked_at, hash)
approvals(id, package_id, version_hash, decision, platform_set_json, user, decided_at, note)
jobs(id, package_id, state, attempts, last_error, updated_at)
posts(id, channel_id, queue_item_id UNIQUE, script_id, published_at, yt_id, fb_id, ig_id, urls_json)
snapshots(id, post_id, platform, age_key, taken_at, views, reach, impressions, likes, comments,
          shares, saves, watch_time, avg_view_sec, retention, followers_delta,
          quality)  -- quality in ('ok','null','error')
experiments(id, channel_id, name, variable, arms_json, start_at, end_at, status)
experiment_posts(experiment_id, post_id, arm)
recommendations(id, channel_id, text, evidence_json, confidence, created_at, status)
```

Rules: `posts.queue_item_id` is the join to the existing queue id. `snapshots.quality` keeps the
0 / NULL / ERROR distinction the old code only implies. Nothing is ever deleted; rows are closed.

Migration: `growth_os db import` reads the queue files, `published_database.json` and
`records/post_archive.json` and fills `posts` + first snapshot. The JSON files stay the source of
truth for the publisher forever; the DB is the read model and the workbench.

## 6. Learning model (Module 10) — small sample, honest answers

- Compare only at equal age (`age_key`), never "24 h vs 7 d".
- Report median and count, not the mean; show the minimum sample (n >= 5 per arm before a claim).
- Keep reach, retention and engagement apart. One viral post is an outlier, not a result.
- Experiment flow for 1% Sharper: three arms (car tracking, spatial reasoning, memory), same
  production quality, same slot, same length band, one post per arm per day, block on day of week.
  Read at 24 h and 7 d. Promote the winner, then start the next experiment.
- Every recommendation stores evidence rows and a confidence word: `low` (n<5 or 1 outlier),
  `medium` (n>=5, stable), `high` (n>=5 in two separate weeks).

## 7. Free-tool constraint

No paid service is added. Trend input comes from public sources (YouTube search suggestions,
Google Trends public pages, the channels' own comments) and is stored with `sources_json` and a
timestamp. Where a source cannot be reached, the field says `not checked` — never a made-up number.

## 8. What this does not do

- It does not produce more uploads by itself. The quota allows 6 uploads a day and the plan uses 5.
- It does not train a model. "AI" here means deterministic rules plus the existing Gemini calls
  that the project already pays nothing extra for.
- It does not touch the working uploader.
