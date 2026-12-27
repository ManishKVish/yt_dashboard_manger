# 04 — Performance Matrix, Analytics & Growth Loop

## Data Collection Scripts
- `yt_analytics.py`: Fetches YouTube views, average view duration, retention curves, likes, comments, and subscribers gained into `channels/<ch>/analytics.json`.
- `yt_reach.py`: Fetches YouTube Reporting API bulk CSVs (`video_thumbnail_impressions`, `video_thumbnail_impressions_ctr`), normalizing `YYYYMMDD` dates via `_norm_day()` with `429` backoff.
- `meta_insights.py`: Fetches Instagram Reels views, saves, shares, likes, and comments + Facebook post metadata into `channels/<ch>/analytics.json`.
- `python -m growth_os.analytics --snapshot`: Builds `records/post_archive.json`, `records/POSTS_REPORT.md`, `state/analytics_<date>.json`, and `state/analytics_history.json`.

## Experiment Matrix & Feedback Loop
- `python -m growth_os.performance`: Writes `state/performance_<date>.json`. Compares formats inside the same age bucket (`168h`, `720h`) and rejects single-outlier dominance.
- `growth_os/feedback.py`: Tags each `SCHEDULED` item with **one** test variable (`cover_hook` or `title`). `experiment_winner()` promotes a winning arm once `n >= 3` measured posts beat the channel median without outlier bias.
- **Hub UI:** Open `http://127.0.0.1:5050` → **All-Channel Tape** (`video_intelligence.py`) to inspect cross-channel medians and next-video actions.
