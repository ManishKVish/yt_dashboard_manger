# Reliability layer — plan, findings and rollback

Date: 2026-12-14. Scope: make one platform able to fail without stopping the
other two, record every failure with its real cause, and ask a human only when a
human is needed.

Nothing was uploaded while this layer was built. No queue file was changed.

---

## 1. What was added

A new package, `reliability/`, beside the publisher. The publisher keeps its
upload code and its schedule. It now makes two extra calls:

    publish_video()  ->  gate.blocked_platforms()   before a Meta upload
    publish_video()  ->  gate.record_publish()      after the results are built

Both calls are wrapped. A fault inside the layer prints one line and the run
continues. The layer never changes a platform result.

### Diagram

    scheduler / autopilot / hub          (unchanged, one upload path)
                |
                v
       pipeline_engine.publish_video()    (unchanged upload code)
                |
      +---------+---------+----------+
      |         |         |          |
   YouTube   Facebook  Instagram   Telegram
      |         |         |          |
      +----+----+----+----+----------+
           |
           v
    reliability/gate.py   record one job per platform, classify the error
           |
           v
    reliability/jobs.py   state machine, retry clock, idempotency key
           |
           v
    state/reliability.db  SQLite: 8 tables
           |
           v
    watchdog + notify     every 2-5 min, one grouped Telegram alert

### Files

| File | Job |
| --- | --- |
| `reliability/db.py` | 8 tables, UTC text times, migrations, no secrets |
| `reliability/classify.py` | six error kinds, the state for each, backoff 0/30/120/600 s |
| `reliability/credentials.py` | channel-only lookup, fail closed, permission matrix |
| `reliability/media.py` | ffprobe facts, SHA-256, film checks, control-file command |
| `reliability/jobs.py` | create/transition/attempt/confirm, retry clock, stuck and expired |
| `reliability/preflight.py` | six task-aware checks, publishing separated from insights |
| `reliability/gate.py` | the only hook the old publisher calls |
| `reliability/notify.py` | grouped run report, daily summary, alert deduplication |
| `reliability/watchdog.py` | promote due jobs, park stuck jobs, expire old jobs |
| `reliability/cli.py` | `python -m reliability ...` |

### Changes inside existing files (two hunks in `pipeline_engine.py`)

1. `_load_env()`: the root run no longer falls back to tinytunes' Page id. A
   missing id means "not configured".
2. `publish_video()`: a Meta publish with no channel folder and no `channel_id`
   is refused before the upload. It says so and skips Facebook and Instagram.

No other existing file changed.

---

## 2. Root-cause findings (from the code, not from the report's hypotheses)

| # | Finding | Where | Status |
| --- | --- | --- | --- |
| F1 | A root run used the root Meta token and tinytunes' Page id | `pipeline_engine.py` `_load_env` | fixed: fail closed |
| F2 | The preflight asked Graph `/me` only, so a scope gap passed | `preflight.py` `_token_row` | new layer adds six checks per task |
| F3 | Instagram's upload body went to a log line, never to a record; the last reason overwrote the first | `_ig_upload_container`, `_publish_instagram_reel` | new layer stores each attempt row with its full body |
| F4 | A lost publish answer was retried like a rate limit | `_ig_publish` returns `rebuild=False`, but the ledger only had a text hint | new layer: `UNKNOWN_OUTCOME`, no retry |
| F5 | One item status covered four platforms, so a Facebook success was invisible | `publish_ledger.py` | new layer: one job per platform |
| F6 | `invalid_grant` (7-day Testing-mode refresh tokens) | not proven | see §6 |

Facts, not guesses: F1–F5 were read in the code above. F6 is still a
hypothesis. The Google Cloud consent-screen status was not read.

---

## 3. Job states

    PENDING -> PREFLIGHT -> UPLOADING -> PROCESSING -> PUBLISHED
                    |           |            |
                    +--> RETRY_WAIT | AUTH_REQUIRED | PERMISSION_REQUIRED
                         FAILED_PERMANENT | UNKNOWN_OUTCOME

`PUBLISHED` needs a platform post id, or a read-back that finds the post. An
upload id from an earlier step is not enough.

`UNKNOWN_OUTCOME` never auto-retries. A human or a read-back must decide.

## 4. Error policy

| Error | Kind | Automatic action | Human action |
| --- | --- | --- | --- |
| YouTube token expired, refresh works | — | refresh and continue | none |
| YouTube `invalid_grant` | AUTH | job -> AUTH_REQUIRED, no retry | sign in that channel |
| Meta token invalid (190) | AUTH | park, alert | sign in again |
| Meta right missing (200, 10) | PERMISSION | park the operation only | grant the right |
| Instagram processor failed (400) | TEMPORARY, 2 tries | fresh container, file checked | only if it repeats |
| Instagram 9007 | TEMPORARY | new container only when the upload outcome is known | diagnose the first error |
| Rate limit / 5xx | TEMPORARY | wait 0/30/120/600 s | none at first |
| Timeout after a publish call | UNKNOWN_OUTCOME | stop, check for the post | escalate if unsure |
| Invalid file | INVALID_MEDIA | stop | fix the file |

## 5. Phases

| Phase | State |
| --- | --- |
| 1 stop configuration mistakes | done: fail-closed channel, no root token, six task checks, every platform recorded |
| 2 reliable publishing | done: independent jobs, states, retry clock, duplicate guard, unknown outcome |
| 3 diagnose Instagram | built: full body, media facts, SHA-256, control file. Needs one real test |
| 4 health monitoring | built: token health, permission checks, watchdog, grouped alerts. Needs a scheduler |
| 5 analytics | the new layer treats insights as a side ability; the old analytics code is unchanged |

---

## 6. What is tested, what is not

Tested, offline, mocked APIs: 52 tests in `tests/test_reliability.py`. Full
suite: 157 tests, OK.

- a missing channel cannot borrow a credential — tested
- one platform fails, the others still publish — tested
- a permanent fault does not retry — tested
- a lost publish answer never auto-retries — tested
- a restart keeps the job state — tested
- the same alert is sent once — tested
- no token reaches the database — tested

Not tested: any real upload. The layer never published a video. The live
preflight reads in §7 are the only real API calls made.

Not proven: the Testing-mode explanation for `invalid_grant`. Read the Google
Cloud consent screen for the OAuth client behind each channel before changing
workspace settings.

## 7. First run, in the order to use

Run from the project folder. `PYTHONIOENCODING=utf-8` avoids the Windows
encoding fault.

1. `python -m reliability init` — create `state/reliability.db`.
2. `python -m reliability permissions` — print the matrix. No network.
3. `python -m reliability check --channel sharper_daily` — six live checks. Read only.
4. `python -m reliability dryrun --channel sharper_daily` — what a run would do.
5. Add `RELIABILITY_MODE=shadow` to the hub environment. One published item on
   `sharper_daily` fills the jobs. Then `python -m reliability jobs --channel sharper_daily`.
6. `python -m reliability summary` — the daily report, printed only.
7. `python -m reliability watchdog` — dry run. `--apply` writes.
8. Only after steps 1–7 look right: `RELIABILITY_MODE=enforce`, one controlled
   test per platform, then the other three channels.

### Schedules (Windows Task Scheduler)

| Job | Command | When |
| --- | --- | --- |
| token health | `RUN_RELIABILITY_HEALTH.bat` | daily 08:00 |
| publish watchdog | `RUN_PUBLISH_WATCHDOG.bat` | every 5 minutes |

## 8. Rollback

The layer is additive. Three ways back, smallest first:

1. Set `RELIABILITY_MODE=off` (or delete the line). The publisher then makes no
   call into the layer at all.
2. Delete `state/reliability.db`. No queue, no archive and no token is in it.
3. Revert the two hunks in `pipeline_engine.py` if the fail-closed check must go:
   the `explicit_channel` line, the Meta-refusal block, the gate block, and the
   two `record_publish` calls. `_load_env` gets its two default Page ids back.

Do step 1 first. It needs no file edit and no restart of the hub code path that
matters.

## 9. Manual actions that remain

| # | Action | Why |
| --- | --- | --- |
| M1 | Grant `pages_read_user_content`, `pages_manage_engagement`, `read_insights`, `instagram_manage_insights` in the Meta app | comments and insights fail with #200. Publishing works and is not blocked |
| M2 | Sign in to YouTube again for the channel that answers `invalid_grant` | the refresh token is refused |
| M3 | Read the Google Cloud consent screen for each OAuth client | prove or drop the Testing-mode theory |
| M4 | Enable the YouTube Reporting API for project `284338235866` | reach data for tinytunes |
| M5 | One controlled Instagram test with the control file | prove the 400 is the file, not the code |
| M6 | Two thumbnails return 403 on `gta6_central` and `mansi_wanders` | the token, not the layer |

## 10. Honest limits

- No social API gives 100 % success. This layer gives a true record, a safe
  retry rule and an alert that says what to do.
- The watchdog cannot publish. The autopilot still makes the only upload call.
  That is why a watchdog tick cannot post a video twice.
- Two Instagram tries per job is a choice, not a rule from Meta. Meta marks a
  processor failure as not retriable on the same container.
- Unit tests with mocks do not prove a live post. Steps in §7 do.
