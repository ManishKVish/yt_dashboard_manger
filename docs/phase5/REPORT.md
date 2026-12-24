# Phase 5 — Report

Date: 2026-12-14. Scope: `growth_os/adapter.py`, the queue write lock, and the optional
`channel_id` argument in `pipeline_engine.publish_video`, as written in
`docs/phase0/08_PHASE_PLAN.md` §Phase 5.

This is the first phase that edits an existing production file. The edit is one optional
argument. Nothing was uploaded and no live queue was written.

## 1. What changed

| File | Change | Risk |
|---|---|---|
| `growth_os/adapter.py` | new: queue row in the current shape, queue lock, one publish call for tests and manual runs | low, it is not called by the autopilot |
| `pipeline_engine.py` | one new argument `channel_id: str = None` on `publish_video`, plus a name check | low: the default keeps the old path guess |
| `tests/test_adapter.py` | new: 9 tests, contract T13 to T16 with a fake publisher | none |
| `PROBLEMS.md` | B34 to B36 added | none |

There is one upload path. The autopilot still picks a SCHEDULED row and calls the same
`publish_video()`. `adapter.publish_once()` is for a manual run and for the tests; the
autopilot does not call it.

## 2. adapter.py

- `build_row()` returns the queue item in the shape the current rows use. `schema_problems()`
  checks every key and its type.
- `append()` writes one row under a lock, after a `.bak_approval_<time>` copy. It refuses an
  item that is not `SCHEDULED`, an item whose hash changed after approval, and an id
  already in the queue.
- `queue_lock()` uses a `.lock` file next to the queue. A lock older than 120 seconds is
  removed as left behind, so a crashed run cannot block the scheduler for ever.
- `publish_once()` sends only the platforms that are still missing, using
  `publish_ledger.platform_flags()`. It merges the results and lets the ledger derive the
  status.
- A `QuotaBlocked` stop returns early. The item keeps no live url and no failure record,
  because a spent quota is not a fault of this video.

## 3. pipeline_engine.py

Before: `channel_id` was guessed from the env file path. A copied `token.json` made the
guess pick the wrong channel (B14). Now the argument wins when given, and the guess stays as
the default. An unknown name raises `ValueError` before any network call.

The call at autopilot line 597 does not pass it, so behaviour there is unchanged.

## 4. Checks run

| Check | Result |
|---|---|
| `py_compile growth_os/adapter.py pipeline_engine.py` | exit 0 |
| `python -m unittest tests.test_adapter` | 9 tests, OK |
| `python -m unittest discover -s tests` | 83 tests, OK |
| `python -m growth_os.adapter --check` | 4 rows, 0 schema problems |
| `python three_channel_autopilot.py --status` | runs, 4 channels, same counts as before |

T13 to T16:

| Test | What it proves |
|---|---|
| T13 | every key the autopilot reads is present with the right type; a `PENDING_APPROVAL` row is not `SCHEDULED` or `PARTIAL` |
| T14 | a live YouTube result is not sent again; the missing platforms do retry |
| T15 | an explicit `channel_id` reaches the publisher; the new argument has a `None` default |
| T16 | a `QuotaBlocked` stop leaves the item byte-identical |

## 5. Not proven

- The live queues were not touched, so `--status` shows the same counts as before. The
  adapter row is not in a live queue, so `--status` does not print it yet. The row and its
  write path are tested on temporary copies only.
- No real upload happened. The publisher in the tests is a fake, as the phase plan says.
- The autopilot does not pass `channel_id`. Until it does, the argument only helps a caller
  that passes it, and the path guess stays in charge for the scheduler.

## 6. Rollback

- Revert the `channel_id` argument in `pipeline_engine.publish_video` (three lines: the
  parameter, the `channel_id or (`, and the name check). The old guess returns.
- Delete `growth_os/adapter.py` and `tests/test_adapter.py`. Nothing else imports them.

## 7. Next

Phase 6: `growth_os/analytics.py` and `growth_os/performance.py`. Meta numbers stay
unavailable until the user grants `read_insights` and `instagram_manage_insights`, so every
Meta cell must say "not read", never 0.
