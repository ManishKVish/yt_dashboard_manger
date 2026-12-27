# Hardening & Log Audit Report — 2026-12-27

Executed directly per `freebuff_bridge/NEXT_PROMPT.txt`.

## 1. Queue & State Confirmed
- `sharper_daily`: `race_40s_04_mountain_tunnel` published today (YT + FB + IG + Drive); `mot_3marbles_01` is now #1 `SCHEDULED` (`scheduled=13`).
- `tinytunes`: `tt_num_03` published today (YT + FB + Drive); `scheduled=7`.
- `gta6_central`: `gta6_xbox_one_can_play` published today (YT + FB + Drive); `scheduled=6`.
- `mansi_wanders`: `scheduled=0` (untouched).
- Queue media audit: the 3 `.png` `SCHEDULED` items in `sharper_daily` (`batch_20_20_laser_17m_plasma`, `car_batch01_19`, `batch_15_04_laser_17m_supernova`) all have `is_image_only: true` (intentional Facebook photo posts).

## 2. Fixes Applied
- **A. Windows `[WinError 32]` Temp Cover Cleanup (`pipeline_engine.py`, `three_channel_autopilot.py`)**:
  - Closed `media._fd` in a `finally:` block after `req.next_chunk()` completes.
  - Added `gc.collect()` + 3-attempt unlink retry (`0.5s`, `1.5s`, `3.0s`) for `*_3plat_cover.mp4`.
  - Added startup sweep of stale `output/*_3plat_cover.mp4` files in `three_channel_autopilot.run_daily_post()`.
  - Swept existing `xbox_one_can_play_master_3plat_cover.mp4` (`0` remaining).
- **B. Queue Media Audit**: Verified all `SCHEDULED`/`PARTIAL` items across `tinytunes`, `sharper_daily`, and `gta6_central` have valid `.mp4` paths or `is_image_only: true`.
- **C. `yt_reach.py` 429 Quota Caching**: Cached `job_id` per channel in `channels/<ch>/yt_reach_job.json` so normal runs skip `jobs().list()` unless `mode == "setup"`.
- **D. `mansi_wanders` Empty Queue Handling (`three_channel_autopilot.py`)**: Empty `mansi_wanders` continues cleanly without incrementing `run_log["errors"]`.
- **E. Hub 404s & `/api/logins/status` Cache (`channel_hub_web.py`)**:
  - Added `OUTPUT_DIR / "tinytunes" / "numbers"` and `OUTPUT_DIR / "tinytunes"` to `stream_thumb()` search paths.
  - Added 60s TTL in-memory cache `_LOGINS_CACHE` to `api_logins_status()` (bypassed with `?refresh=1`).
- **F. `reliability.db` & Regression Test**:
  - Reconciled 1 expired `RETRY_WAIT` row (`20_second_puzzle_smooth_v2` from `2026-12-24`) to `FAILED`.
  - Added `test_publish_video_handles_dict_media_validate` in `tests/test_remaining_fixes.py`.

## 3. Checks
- `py_compile`: clean on `pipeline_engine.py`, `yt_reach.py`, `channel_hub_web.py`, `three_channel_autopilot.py`, `tests/test_remaining_fixes.py`.
- `python -m unittest discover -s tests`: **160 tests, OK**.
- `three_channel_autopilot.py --status`: runways `tinytunes=7`, `sharper_daily=13`, `gta6_central=6`, `mansi_wanders=0`.
- **Note on Windows Task Scheduler:** `KidsShorts_Autopilot_1400/1700/2000` are configured as `Logon Mode: Interactive only`, so they did not run on `2026-12-26` when no interactive session was active. Keep the user session signed in or switch task logon mode if unattended headless runs are required.
