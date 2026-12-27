# 07 — Troubleshooting & Runbook

## Common Issues & Fixes

| Symptom | Cause | Fix |
|---|---|---|
| `invalid_grant: Token has been expired or revoked` | Google OAuth app in `Testing` (7-day expiry) | Run `python reauth_youtube.py <ch>` (and publish OAuth app after completing Branding) |
| `403: authenticated user doesn't have permissions to upload and set custom video thumbnails` | Channel lacks YouTube Studio Intermediate features | Enable Intermediate features (phone verification) in YouTube Studio → Settings → Channel → Feature eligibility |
| `400 ProcessingFailedError` on Instagram Reels | Corrupt/stub `.mp4` or non-faststart codec | Validated pre-upload by `reliability.media.validate()`; re-encode with `libx264 yuv420p 30fps aac 44100 stereo +faststart` |
| `HttpError 429` in `yt_reach.py` | Reporting API `jobs.list` burst limit | Handled automatically by `2s / 6s / 15s` backoff in `yt_reach.find_job()` |
| Drive `403 Quota exceeded` | Queries/min rate limit on Google Drive API | Retries automatically in `drive_delivery.py` without failing publish |
| Hub `:5050` down or stale code | Server restart or code edit | Restart via `SERVICE_HUB.bat` or `python channel_hub_web.py` |
| Channel paused in `channel_error_budget.json` | 3 consecutive failed runs | Fix root cause, then click Resume in Hub or run `python three_channel_autopilot.py --resume <channel>` |

## Quick Health Checks
```powershell
python -m py_compile pipeline_engine.py channel_hub_web.py three_channel_autopilot.py
python -m unittest discover -s tests
python freebuff_bridge\monitor_and_decide.py
```
