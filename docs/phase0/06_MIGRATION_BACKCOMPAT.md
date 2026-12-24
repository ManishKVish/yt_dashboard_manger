# Phase 0 — Migration and Backward-Compatibility Plan

## 1. Invariants (checked at the end of every phase)

| # | Invariant | How it is checked |
|---|---|---|
| I1 | `python three_channel_autopilot.py --status` works and prints all 4 channels | run it |
| I2 | A queue item written by the new code is publishable by the old code | schema test (see 07) |
| I3 | `pipeline_engine.publish_video` signature and behaviour unchanged | diff + unit test on flags |
| I4 | `publish_ledger` status rules unchanged | unit tests |
| I5 | `platform_targets.json` still decides the platform set | test reads the real file |
| I6 | Secrets never enter git, docs, logs or the DB | grep for token patterns before each commit |
| I7 | With `GROWTH_OS_ENABLED` unset, the system behaves exactly as today | run one slot with it unset |

## 2. Version control (first action of Phase 1)

There is no git repository today. Before any code change:

```
cd kids-shorts-automator
git init
printf '%s\n' '.env' 'channels/*/.env' 'token.json' 'channels/*/token.json' 'client_secret.json' \
  'cookies*.txt' 'output/' 'out/' 'temp/' 'cache/' '*.mp4' '*.mp3' '*.jpg' '*.png' '__pycache__/' \
  'backups/' > .gitignore
git add -A
git commit -m "Baseline before growth OS (Phase 0 zip in backups/phase0_20261213)"
git checkout -b feature/growth-os
```

The Phase 0 backup already exists at `backups/phase0_20261213/phase0_core_backup.zip`
(33 files: core code, 4 queues, records, state, docs). Restore is unzip into the root.
It does **not** contain `.env`, tokens, cookies or model/media files — on purpose.

## 3. Compatibility rules for the queue

Add keys, never rename or remove:

| Add | Type | Default when absent | Effect on old code |
|---|---|---|---|
| `content_type` | str | falls back to `type` | ignored |
| `experiment_id`, `experiment_arm` | str | none | ignored |
| `approval` | dict | none | ignored, but see status rule |
| `source_topic_id` | int | none | ignored |
| `packages` | dict | none | ignored, queue keys stay authoritative for the publisher |
| status `PENDING_APPROVAL` | new value | never present today | the scheduler already skips unknown statuses |

Never:
- change an `id`, `order` or `live_urls` value from the new code;
- write `PUBLISHED`;
- write `publish_failures`;
- reorder an existing array;
- touch `WONT_POST` rows.

## 4. JSON first, database as a shadow

Phase order for data:

1. **Read JSON, write JSON** (Phase 1-2). New tools read the queue and write only new files.
2. **Read JSON, write JSON + SQLite shadow** (Phase 3-4). Every write goes to JSON first, then to
   SQLite in the same code path. If the DB write raises, the JSON write stands and the run continues.
3. **Read SQLite, write JSON** (Phase 6). Only for derived data (snapshots, recommendations).
   The queue stays JSON because the publisher reads it.

A rebuild command `python -m growth_os db rebuild` recreates the whole DB from JSON at any time.
That is the escape hatch: the DB never becomes the only copy of anything the publisher needs.

## 5. Rollback per phase

| Phase | Rollback |
|---|---|
| 1 | restore the zip, or `git checkout main -- growth_optimizer.py post_archive.py` |
| 2 | delete `growth_os/` and its JSON output; no production file was edited |
| 3 | remove `PENDING_APPROVAL` rows by setting them back to `SCHEDULED`, or restore the queue `.bak` |
| 4 | the adapter is a new file; stop calling it. The old queue is untouched. |
| 5 | `platform_targets.json` is the switch: remove a platform and it is not attempted |
| 6 | the DB is derived; delete `state/growth_os.db` and rebuild |

Every phase also gets a numbered backup folder `backups/phaseN_<date>/` with the same file list
as Phase 0, plus a copy of the four queue files **before** that phase touched them.

## 6. Data safety

- Before any bulk queue write, copy `queue_database.json` to `queue_database.json.bak_phaseN_<time>`.
- Never run two writers on one channel. The hub and the autopilot are already a race (B-format 3);
  new tools take a lock file `channels/<ch>/.write.lock` and fail loudly instead of racing.
- Close `WONT_POST` rows stay in place until a separate, approved cleanup moves them to
  `channels/<ch>/queue_closed.json`.
- No migration ever requires an upload to test it: every test runs with a fake publisher
  (see 07) and never calls an API.

## 7. Rollout switches

| Env / config | Effect |
|---|---|
| `GROWTH_OS_ENABLED=0` (default) | new CLI runs read-only; nothing writes to the queue |
| `GROWTH_OS_ENABLED=1` | adapter may write `PENDING_APPROVAL` items |
| `GROWTH_OS_APPROVE=manual` (default) | every item needs a human approval row |
| `GROWTH_OS_APPROVE=auto` | not offered. Would break the approval rule. |
| `GROWTH_OS_DB=state/growth_os.db` | DB path |
| `GROWTH_OS_SNAPSHOT_MINUTES=60,360,1440,2880,10080,43200` | snapshot schedule |

## 8. Backward compatibility of the archive

`records/post_archive.json` and `export_posts.*` keep their current shape. New fields
(`content_type`, `experiment_id`, `age_key` numbers) are added; nothing is renamed.
`post_archive.py --fetch` stays the one YouTube read path, because it already costs only ~1 quota
unit per 50 videos.
