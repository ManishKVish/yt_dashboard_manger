# 03 — Autopilot, Scheduling, Quota & Reliability

## Windows Task Scheduler Jobs
| Task Name | Schedule (IST) | Script | Purpose |
|---|---|---|---|
| `KidsShorts_Hub` | At logon | `SERVICE_HUB.bat` | Starts `channel_hub_web.py` on `127.0.0.1:5050` |
| `KidsShorts_Autopilot_1400` | `14:00` daily | `SERVICE_AUTOPILOT_SLOT.bat` | Posts `sharper_daily` + `tinytunes` (max 2) |
| `KidsShorts_Autopilot_1700` | `17:00` daily | `SERVICE_AUTOPILOT_SLOT.bat` | Posts `sharper_daily` + `mansi_wanders` (if queued) |
| `KidsShorts_Autopilot_2000` | `20:00` daily | `SERVICE_AUTOPILOT_SLOT.bat` | Posts `gta6_central` |
| `KidsShorts_Analytics_Snapshot` | `23:30` daily | `SERVICE_ANALYTICS.bat` | Snapshots archive + performance matrix |

## YouTube Quota Management (`youtube_quota.py`)
- Daily limit: `10,000` units (`1,600` per upload + `50` per comment; `400` reserve = max `6` uploads/day).
- Resets at **midnight Pacific = `13:30 IST`**. All upload slots are scheduled after `13:30 IST`.

## Shared Lock, Reliability DB & Parking
- **Publish Lock:** `three_channel_autopilot.py`, `daily_scheduler.py`, and `channel_hub_web.py` share one publish lock to prevent concurrent duplicate uploads.
- **Reliability Ledger (`state/reliability.db`):** `RELIABILITY_MODE=shadow` in `.env` logs per-platform `publishing_jobs` (`PUBLISHED`, `RETRY_WAIT`, `INVALID_MEDIA`, etc.), `publishing_attempts`, and `platform_posts`.
- **Gap-Only Retries (`publish_ledger.py`):** If YouTube succeeds and Instagram fails, status becomes `PARTIAL` with `platform_gaps=['instagram']`. Retries never re-upload already-live platforms.
- **Error Budget (`channel_error_budget.json`):** Tracks consecutive failed runs per channel and pauses only that channel at `3` failures. Intentional `0 SCHEDULED` skips do not count as failures.
