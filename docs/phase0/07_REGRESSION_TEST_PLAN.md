# Phase 0 — Regression Test Plan

Goal: prove after every phase that publishing still works, without one real upload.

## 1. Test levels

| Level | Runs | Uses network | Uses real queue files | Can publish |
|---|---|---|---|---|
| L0 static | `python -m py_compile` on changed files | no | no | no |
| L1 unit | `python -m unittest discover -s tests` | no | read-only | no |
| L2 contract | fake queue in temp dir + fake publisher | no | no (copy) | no |
| L3 dry run | `three_channel_autopilot.py --status` | no | read-only | no |
| L4 live smoke | one slot with a real upload | yes | yes | **yes** |

L0-L3 run on every change. L4 runs only when the user says so, because it spends quota
(1,600 units) and puts a public video live.

## 2. Published core contract tests (L1)

These exist now in `tests/test_publish_ledger.py` and pass:

| Test | Asserts |
|---|---|
| T1 image-only targets | a POV PNG needs `facebook` + `telegram`, never YouTube |
| T2 missing platforms | `live_urls={youtube: x}` on a YT+FB+IG channel leaves `facebook`, `instagram` |
| T3 platform flags | a live YouTube platform is `False` in `platform_flags`, so a retry cannot re-upload |
| T4 finalize | no gaps -> `PUBLISHED`; some live -> `PARTIAL`; none live -> `SCHEDULED` |
| T5 operator states | `WONT_POST` and `NEEDS_RENDER` survive `finalize` |
| T6 success clears failures | a later success removes that platform's failure record |
| T7 cool-off | 2 failures park a platform; a third try inside the window is blocked |
| T8 transient rule | an `HTTP 400` reason gets 3 h, not 168 h |
| T9 dedupe | two items with one id collapse to one, the copy with more live URLs wins |
| T10 close/reopen | a missing file closes the item; a present file reopens it as `PARTIAL`/`SCHEDULED` |
| T11 targets | `channel_targets("gta6_central")` is `(youtube, facebook)` from the real config |

## 3. Tests to add in Phase 1

| Test | Asserts |
|---|---|
| T12 title cut | `_shorten_mobile_title` never ends mid-word, never exceeds 100 chars, keeps `#Shorts`, and is idempotent (B11/B15) |
| T13 queue schema | a queue written by the adapter has every key the autopilot reads, correct types |
| T14 no double publish | with the same item, two adapters in a row cannot both spend a YouTube upload (fake publisher counts calls) |
| T15 channel identity | an explicit `channel_id` wins over the path guess (B14) |
| T16 quota stop | `QuotaBlocked` leaves the item untouched and writes no failure record |
| T17 archive stability | `post_archive.py --build` on a fixed queue copy yields the same `records/post_archive.json` counters |

## 4. Contract test harness (L2) — design

```
tests/
  fixtures/queue_small.json       4 items: SCHEDULED, PARTIAL, WONT_POST, image-only
  fake_pipeline.py                class FakePipeline: publish_video/publish_photo
                                  records calls, returns canned results, can raise
  test_adapter_contract.py        adapter writes an item; autopilot.get_next_scheduled sees it
```

`FakePipeline.publish_video` must accept the exact keyword arguments the real one accepts.
If a keyword is renamed in the real pipeline, the fake breaks and the test fails — that is the point.

The test copies `channels/<ch>/queue_database.json` into a temp dir, points the module at the
temp path, and never touches the real file.

## 5. Dry-run checks (L3)

```
python three_channel_autopilot.py --status
python post_archive.py --lint-hooks
python publish_ledger.py --report
python -m growth_os doctor
```

Expected: 4 channels listed, no traceback, no `PARTIAL` item older than a week without a reason.

## 6. Live smoke test (L4) — rules

1. Only with the user's explicit yes.
2. Only after the quota check reports units available.
3. One channel, one item, one platform set, `--slot` chosen by hand.
4. Read the result in the hub, then check `live_urls` and `status` in the queue file.
5. Never run two live smokes in one day: 5 planned uploads plus a smoke can hit the 6-upload ceiling.

## 7. What must never appear in a test

- a real `token.json` or `.env` value;
- a call to `graph.facebook.com` or `googleapis.com`;
- a write to `published_database.json`;
- a change to `platform_targets.json`.

## 8. Reporting format after each phase

```
Phase N
changed files: ...
new env vars: ...
L0: pass/fail (command)
L1: pass/fail, N tests
L2: pass/fail, N tests
L3: output of --status
L4: not run / result
rollback: command
```
