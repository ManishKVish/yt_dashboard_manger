# Generator feedback hook — architecture and plan

Date: 2026-12-14
Status: PLAN ONLY. No production code changed. Wait for review.

---

## 1. Answer to the first question

Do the four channels share one generator? **Neither. It is mixed.**

There are **four separate producer scripts** that make the video files.
Above them sits **one shared spine** that queues, renders helpers and publishes.
Beside them sits a **second, newer plan layer** (`growth_os/`) that is not yet
connected to the hub.

So: not one generator with four configs. Not four full stacks. Four producers on
one common pipeline.

### 1.1 Shared spine (one copy of each file, channel is a parameter)

| File | Job |
|---|---|
| `channel_hub_web.py` | Flask hub on 127.0.0.1:5050. UI, buttons, job runs. |
| `three_channel_autopilot.py` | Scheduler. 3 slots, 5 uploads a day. |
| `daily_scheduler.py` | Older review-queue scheduler. |
| `background_batch_producer.py` | **The one generation dispatcher.** `queue_batch_generation(channel_id, count)` starts one worker thread per channel. |
| `review_queue_manager.py` | Reads and writes `channels/<ch>/queue_database.json`. One queue file per channel, same schema. |
| `pipeline_engine.py` | `KidsShortsPipeline`: scene images, song, audio master, parallax render, captions, encode, `publish_video()`. |
| `multi_publisher.py`, `publish_ledger.py`, `preflight.py`, `reliability/`, `growth_optimizer.py` | Publish targets, retry ledger, pre-checks, reliability gate, thumbnail and metadata. |

### 1.2 Per-channel generation (separate code per channel)

| Channel | Producer | Where the topic comes from |
|---|---|---|
| tinytunes | `_run_pixar_batch("tinytunes")` in `background_batch_producer.py` | `channels/tinytunes/topics_catalog.json` |
| gta6_central | `gta6_funny_producer.produce_gta6_funny_batch` (dispatcher) plus `gta6_news_producer.py` by hand | own script list / `topics_catalog.json` |
| sharper_daily | Puzzles rendered **outside this repo** (`scratch/motion_puzzles`, `scratch/20-second-puzzle/output`), injected by `puzzle_injector.py` and `inject_sharper_daily_car_puzzles()` | `channels/sharper_daily/puzzle_types.json` |
| mansi_wanders | `mansi_producer.py`, `mansi_dance_producer.py` — run by hand, not by the dispatcher | `channels/mansi_wanders/topics_catalog.json` |

Note: if the dispatcher ever gets `mansi_wanders`, it falls back to the generic
Pixar path, not to `mansi_producer.py`. That is a real gap, not a plan item here.

### 1.3 The newer layer `growth_os/` (read-and-plan, not wired to the hub)

`research` → `calendar` → `storytelling` → `production` (preview render) →
`packaging` → `approval` → `adapter` → the same queue files.
It writes `state/` and `out/preview/` only. The hub does not call it.

### 1.4 Where the seams are (exact lines)

- `background_batch_producer.py:68` — channel dispatch (`gta6_central` vs the rest).
- `background_batch_producer.py:100` — `_run_pixar_batch`: topic pick, then the queue row (`id`, `slug`, `title`, `hook`, `yt_title`, `description`, `tags`, `order`).
- `three_channel_autopilot.py:344` — `generate_next_for_channel(ch, count)`.
- `channel_hub_web.py:1205, 1293, 1359, 2769` — the four places the hub asks for a new batch.
- `channels/<ch>/queue_database.json` — the row schema every producer writes.

**Consequence.** There is no single generator config to edit. A hook must sit at
**the queue row** and **the topic pick**. That is two small, shared seams, not
four rewrites.

---

## 2. What I will build (design)

### 2.1 One new module: `growth_os/brief.py`

Read-only. It imports `video_intelligence.build_report()` and the archive. It
writes files. It never writes a queue, never publishes, never edits the tape.

```
python -m growth_os.brief --channel sharper_daily
python -m growth_os.brief --all
python -m growth_os.brief --all --json
```

Output:
- `state/briefs/<channel>.json` — the latest brief per channel (overwritten).
- `state/briefs/history.jsonl` — one line per issued brief, append-only.

### 2.2 Brief shape (for every channel)

```json
{
  "brief_id": "b_sharper_daily_20261214_01",
  "channel": "sharper_daily",
  "created_at": "2026-12-14T17:10:00Z",
  "objective": "Improve video discovery",
  "current_format": "race_40s",
  "recommended_format": "race_40s",
  "evidence": {
    "format": "race_40s",
    "format_median_views": 278,
    "channel_median_views": 4,
    "sample_size": 3,
    "window_days": 30,
    "source": "records/post_archive.json + channels/sharper_daily/analytics.json"
  },
  "metric_definitions": {
    "views": "YouTube viewCount at snapshot time",
    "retention": "averageViewPercentage, YouTube only",
    "impressions": null,
    "ctr": null
  },
  "successful_traits": ["fast visual change in the first seconds"],
  "problems_to_test": [
    {"id": "t1", "change": "new opening hook, same puzzle type", "why": "hook untested at n=3"},
    {"id": "t2", "change": "clearer first frame", "why": "packaging is a guess while CTR is missing"}
  ],
  "suggested_hook": "CAN YOU TRACK IT?",
  "suggested_duration_s": 40,
  "visual_changes": ["one clear subject on the first frame"],
  "packaging": {
    "youtube": {"title_idea": "...", "note": "CTR unknown, so this is a test, not a fix"},
    "instagram": {"note": "no Instagram data yet"},
    "facebook": {"note": "no Facebook data yet"}
  },
  "avoid_repeat": ["card_07", "race_40s_02"],
  "confidence": "low",
  "confidence_reason": "3 measured videos for this format",
  "unavailable": ["impressions", "ctr", "instagram metrics", "facebook metrics",
                  "comment text", "telegram views"],
  "approval_required": true
}
```

Rules the module must obey:

1. **Missing is not zero.** A missing metric is `null` and its name goes in
   `unavailable`. It is never `0`, never dropped.
2. **Every claim names its metric.** "Views are low" is allowed. "The cover
   caused low views" is not allowed while impressions and CTR are missing.
   In that case the text says "possible packaging or distribution issue".
3. **Confidence from sample size and metric presence:**
   - `n < 3` → `insufficient data`
   - `3..5` → `low`
   - `6..10` → `medium`
   - `11+` → `medium-high`
   - any brief that leans on a missing metric is capped at `low`.
4. **No format is abandoned on a small sample.** A format can be recommended
   for *more tests*; it cannot be marked "the winner" below `medium`.
5. **No repeats.** `avoid_repeat` is built from the archive slugs and titles,
   the channel queue slugs, and `topics_catalog.json` entries already used.
6. **Human approval stays.** `approval_required` is always `true`.

### 2.3 What the producers get (phased)

- **Phase 1 — no producer change at all.** The brief exists as files and in the
  hub. A human reads it and acts. This is the safe default.
- **Phase 2 — the queue row carries advice, not commands.** One producer change:
  add `brief_id` and `suggested_hook` to the row. The review queue shows them.
  Nothing auto-applies. If the fields are missing, every producer works as today.
- **Phase 3 — measure the loop.** `state/briefs/outcomes.jsonl` joins
  `brief_id` → published video id → snapshot numbers, so we can say whether a
  suggestion helped.

---

## 3. Implementation order

| # | Step | Files | Check |
|---|---|---|---|
| 0 | Optional: soften the tape wording ("possible packaging issue") | `video_intelligence.py` `_next_actions` only, ~3 lines | `py_compile`, tape still renders |
| 1 | `growth_os/brief.py` + CLI + history file | new file | `py_compile`; run `--all`; 4 briefs written, no queue file changed (compare mtime) |
| 2 | Confidence and missing-metric rules as a small test | `tests/test_brief.py` | run that one test file |
| 3 | Hub panel: "Generator brief" under the tape tab, read-only + Copy button | `channel_hub_web.py`, `/api/brief` | `/api/brief` 200, panel opens in the browser |
| 4 | Queue row gets `brief_id` + `suggested_hook` | `background_batch_producer.py`, `growth_os/adapter.py` | one dry-run row diff; no status change |
| 5 | Outcome join and a weekly line | `growth_os/brief.py` + tape | one join on real rows |

Step 0 is your call. It is the only change that touches the analysis module, and
you asked to keep that module intact. I recommend it, because the sentence
"change the title and cover" is not supported by the data we have.

---

## 4. What I will not touch

- No change to publishing, retries, queues, scheduler, Telegram or FFmpeg.
- No rewrite of any producer. Additions only.
- No new paid service. No AI. No SQLite.
- No queue writes from the analysis or brief layer.
- Existing backup pattern stays (`.bak_<tag>_<stamp>` before each edit).

## 5. Open decisions for you

1. Step 0 wording patch: yes or no?
2. Brief location: `growth_os/brief.py` (package, matches the newer layer) or
   `generator_brief.py` at the root (matches `video_intelligence.py`)? I pick
   `growth_os/brief.py`.
3. First channel to wire in Phase 2: `sharper_daily` (most measured) or
   `tinytunes` (most videos)? I pick `sharper_daily`.
4. Do you want the brief to pick the next **topic** too, or only the packaging
   and the format? Picking topics crosses into the queue, so I would keep it out
   of Phase 1.
