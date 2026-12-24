# Phase 2 — Report

Date: 2026-12-14. Scope: `growth_os/research.py` and `growth_os/calendar.py`, as written in
`docs/phase0/08_PHASE_PLAN.md` §Phase 2.

No existing file was edited. No queue file was written. Nothing was published.

## 1. What changed

| File | Change | Risk |
|---|---|---|
| `growth_os/research.py` | new: topics from our archive, our queues and an optional free trend read | none, it only reads |
| `growth_os/calendar.py` | new: daily and weekly plan in `state/calendar_<week>.json` | none, it only reads |
| `tests/test_research_calendar.py` | new: 13 tests | none |
| `state/research_2026-12-14.json` | first research file, 4 channels, 48 topics | none |
| `state/calendar_2026-W51.json` | first week plan, 33 of 35 slots filled | none |
| `state/trend_cache.json` | 8 saved trend answers, 2 free queries per channel | none |
| `PROBLEMS.md` | B22, B23, B24 added | none |

There is no edit to `pipeline_engine.py`, `publish_ledger.py`, `preflight.py`,
`three_channel_autopilot.py`, `platform_targets.json` or any `queue_database.json`.

## 2. research.py

Inputs, in this order of trust:

1. `records/post_archive.json` — what we posted, when, and its YouTube views.
2. `channels/<channel>/queue_database.json` — what is ready and what title is already used.
3. YouTube autocomplete (`suggestqueries.google.com`), only with `--trends`. Free, no key.
   A failure becomes `not checked`, never a guess.

Each topic carries: `id`, `channel`, `title`, `angle`, `reason`, `gap_kinds`, `format`,
`hook` (a stem, marked as Phase 3 work), `complexity`, `freshness`, `risk_flags`, `sources`,
`researched_at`, `score`.

Gap rules, each with the number that proves it:

- `format idle` — the format was last posted more than N days ago (14 for tinytunes and
  mansi_wanders, 10 for the other two).
- `topic never covered` — a seed's key words appear in no posted or queued title.
- `format lost` — 3 or more measured posts with a median below half of the channel median.
  This is a warning. The topic then carries the flag "this format is below the channel median".

Duplicate rule: title similarity = the larger of token overlap (Jaccard) and character ratio.
A new topic at 0.75 or more against another topic on the same channel is dropped and counted.

## 3. calendar.py

- Slots are read from `three_channel_autopilot.py` with `ast`, not by import. The autopilot
  prints and touches state at import, and this file must not do that. A parse failure falls
  back to a copy, and `SLOTS_FALLBACK` says so.
- Platforms come from `platform_targets.json`, per channel.
- Week: ISO week of the Monday, default this week. `--days` limits the length.
- Format balance: no format in two slots of the same channel in a row, and no format above
  half of that channel's week.
- Duplicate rule: 0.80 against every title already in the week, on any channel.
- A channel that runs out of topics leaves a slot empty. The file says it in
  `checks.empty_slots`, `channels.<ch>.shortage` and `notes`. It does not repeat a topic.

Output: `state/calendar_<week>.json`. Top keys: `week`, `week_start`, `week_end`, `slots`,
`channels`, `days` (each day has a `slots` list), `checks`, `notes`.

## 4. Checks run

| Check | Result |
|---|---|
| `python -m py_compile` on the 3 new files | exit 0 |
| `python -m unittest tests.test_research_calendar -v` | 13 tests, OK |
| `python -m unittest discover -s tests` | 35 tests, OK (22 old + 13 new) |
| `python -m growth_os.research --trends` | exit 0, 4 channels, 12 topics each, trend `checked` |
| `python -m growth_os.calendar --week 2026-W51` | exit 0, 33 of 35 slots, `state/calendar_2026-W51.json` |
| `md5sum -c` on the 4 queue files, before and after both runs | all 4 OK, no queue byte changed |

Exit test of the plan: tinytunes 12 topics, sharper_daily 12 (both 10 or more); no duplicate
topic in any channel; every topic has an `own_data` source and a `public_trend` source that
is either a real suggestion with its URL or says `not checked`.

## 5. What the first files show

- Gaps found: tinytunes 11, sharper_daily 12, gta6_central 12, mansi_wanders 9.
- The 09:00 and 14:00 sharper_daily slots use 14 topics a week, and the seed list has 12.
  Two slots stay empty in 2026-W51. Recorded as B22.
- Trend read on 2026-12-14: `checked` for all 4 channels. The best match was
  "nursery rhymes for toddlers bedtime" for the tinytunes bedtime topic. That is one shared
  word, not search volume. Recorded as B24.

## 6. Limits of this phase

- The seed topics in `research.py` are my own starting list, not measured winners. They exist
  so that the phase has a working pool. Each one says the subject is uncovered, which is
  checked against the archive, but nothing says the subject will do well.
- Format labels for tinytunes, gta6_central and mansi_wanders are inferred from title words,
  because those queues have no `type` (B23).
- `freshness` can only say `trending` or `not checked`. It does not say "this week is a
  festival" or "this month is exam season".
- No number from Instagram or Facebook is used. The format choice rests on YouTube views only,
  and the file says this in `notes`.

## 7. Rollback

Both files are new, and both write only inside `state/`. To roll back:

```
rm growth_os/research.py growth_os/calendar.py tests/test_research_calendar.py
rm -r state/
```

Nothing else reads them, so the autopilot, the hub and the publisher keep working.

## 8. Next

Phase 3: `growth_os/channels.py` (per-brand templates) and `growth_os/storytelling.py`,
then `growth_os/production.py`. It needs the topics from this phase and one real rendered
preview per channel, with no upload.
