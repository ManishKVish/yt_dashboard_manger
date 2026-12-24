# Phase 0 — Phase-by-Phase Implementation Plan

Each phase ends with a report (test results, changed files, new env vars, rollback) and stops
until the user says continue. No phase edits the working uploader unless the phase name says so.

## Phase 0 — Audit (this phase, done)

Deliverables: this `docs/phase0/` set (8 reports), backup zip, ledger regression tests, running
`--status` check. No production file changed.
Exit test: `python -m unittest discover -s tests` passes; `three_channel_autopilot.py --status` prints 4 channels.

## Phase 1 — Metadata defects, archive reliability, analytics base (small, do first)

- Fix title truncation in `growth_optimizer._shorten_mobile_title`: cut at a word boundary,
  keep `#Shorts`, final length <= 100 chars, add `tests/test_titles.py`. Do **not** rewrite stored
  titles; add a repair command with a dry run for new items only.
- Add `python post_archive.py --fetch` to the daily run (after the last slot, same child-process
  pattern as the analytics refresh).
- Keep one list of platform limits in `growth_os/limits.py` (title 100, FB title 80, IG caption 2,200,
  FB description 63,206, Telegram caption 1,024) and make packaging use it.
- Add a report timer so `records/` never serves a number older than 24 h without saying so.
Exit test: title tests pass; one archive run produces the same post count as today.

## Phase 2 — Topic intelligence and calendar (new files only)

- `growth_os/research.py`: read the archive, the queue and public trend pages. 10-20 topics per
  channel with reason, format, hook, angle, complexity, freshness, risk flags, sources, timestamp.
  Gap logic from own data: format not posted in N days, topic never covered, format that lost.
- `growth_os/calendar.py`: daily and weekly plan, duplicate detection by title + topic similarity,
  format balance, respects the three slots and `platform_targets.json`.
- Output: `state/calendar_<week>.json`. Nothing is written to the queue.
Exit test: two channels produce >= 10 topics, no duplicate topic, every topic has a source or says `not checked`.

## Phase 3 — Storytelling and production orchestration

- `growth_os/channels.py`: per-brand templates (identity, audience, tone, language, formats,
  restrictions, hook templates, story templates). Extends `hook_library.json`, does not replace it.
- `growth_os/storytelling.py`: concept, first frame, storyboard, narration, visual prompts,
  music, caption timing, payoff, CTA.
- `growth_os/production.py`: calls existing producers; QC on resolution, aspect, fps, audio,
  duration, black frames, subtitles, hook, watermark, broken image; needs a real rendered preview.
Exit test: one concept per channel reaches a rendered file and passes QC, with no upload.

## Phase 4 — Platform packaging and approval dashboard

- `growth_os/packaging.py`: three different packages per video, limits enforced, no mid-word cut,
  no misleading bait. Master file kept.
- `growth_os/approval.py`: state machine + `content_hash`. New status `PENDING_APPROVAL` on the
  queue, which the scheduler already ignores.
- Hub: a read-only approval tab that shows the real preview and the three packages, with edit.
Exit test: an edited package invalidates its approval; an approved item becomes `SCHEDULED`.

## Phase 5 — Publisher integration

- `growth_os/adapter.py`: build the queue item exactly as today, then let the unchanged autopilot
  publish it. Pass `platforms=platform_flags(item)`. No new upload path.
- Add explicit `channel_id` to `publish_video` as an optional argument (default: current path guess).
  This is the only edit to `pipeline_engine.py`, and it is additive.
- Add the queue write lock.
Exit test: contract tests T13-T16 pass with the fake publisher; a `--status` run sees the new item.

## Phase 6 — Performance intelligence and experiments

- `growth_os/analytics.py`: snapshots at 1 h / 6 h / 24 h / 48 h / 7 d / 30 d, `quality` in
  ok / null / error. Read Meta only when rights exist; never print a missing number as 0.
- `growth_os/performance.py`: equal-age medians, minimum sample, outlier flag, experiment table,
  recommendation with evidence and confidence.
- First experiment on 1% Sharper: car tracking vs spatial reasoning vs memory, read at 24 h and 7 d.
Exit test: a recommendation names its evidence rows and its n.

## Order and dependency

```
0 (done) -> 1 -> 2 -> 3 -> 4 -> 5 -> 6
             \-> 6 needs 1 (fresh numbers) and 5 (stable ids)
2 needs 1's archive; 3 needs 2's topics; 4 needs 3's output; 5 needs 4's approval
```

## Cost

All phases use free tools. No new paid service. YouTube reads cost about 1 unit per 50 videos;
uploads stay at 5 a day, unchanged. Meta numbers stay unavailable until the user grants rights.

## What is deliberately not in the plan

- More uploads. The quota allows 6, the plan uses 5, and volume is not the current problem.
- A rewrite of the hub (6,312 lines). New screens are added beside it.
- PostgreSQL. One machine, one writer.
- Automatic publishing without approval.
