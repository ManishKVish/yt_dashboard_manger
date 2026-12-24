# Phase 6 — Report

Date: 2026-12-14. Scope: `growth_os/analytics.py` and `growth_os/performance.py`, as written in
`docs/phase0/08_PHASE_PLAN.md` §Phase 6.

No existing file was edited. No queue was written. Nothing was published.

## 1. What changed

| File | Change | Risk |
|---|---|---|
| `growth_os/analytics.py` | new: one reading per post and platform, with a quality word | none, it only reads |
| `growth_os/performance.py` | new: equal-age table, outlier flag, recommendation with evidence | none, it only reads |
| `tests/test_analytics_performance.py` | new: 12 tests | none |
| `state/analytics_2026-12-14.json` | 324 readings for 4 channels | none |
| `state/analytics_history.json` | first and last value per post, platform and bucket | none |
| `state/performance_2026-12-14.json` | experiment table and 4 recommendations | none |
| `PROBLEMS.md` | B37 to B41 added | none |

## 2. analytics.py

One row per post and platform: the numbers, `stats_at`, `age_hours`, `bucket_hours`
(1 h, 6 h, 24 h, 48 h, 168 h, 720 h) and a quality word.

| Quality | Meaning |
|---|---|
| `ok` | the platform gave a number |
| `null` | no number, or no post on that platform |
| `not_read` | the platform was not asked |

`show()` prints `ok` numbers, a dash for `null` and `[not_read]` for `not_read`. A missing
number is never printed as 0.

Meta is never called. Instagram and Facebook rows say `not_read` with the reason: the
`read_insights` and `instagram_manage_insights` rights are missing.

Of 423 archive rows, 84 carry a channel. 339 legacy rows carry none, so they are counted in
`posts_without_channel` and left out of every table. Mixing them into an "unknown" channel
made a 339-row block that nobody can act on.

## 3. performance.py

- Compares posts only inside the same age bucket.
- `MIN_SAMPLE = 3`. A group with fewer measured posts is marked `enough: false` and gets no
  winner.
- An outlier is a value more than three times the median of its own group. `top_share` says
  how much of the group's views the largest video holds.
- `baseline()` is the channel median of its own format medians. A format must reach 1.5
  times the baseline to be called a lead. Without this rule, "letter phonics" was named the
  winner at a median of 1.5 views while every format sat at 1 to 2.
- Confidence is `none`, `low` or `medium`. `medium` needs 8 or more posts, no
  outlier-led group, and a ratio of 2 or more.
- Every recommendation carries `evidence`, the list of post keys, and `n`.

## 4. What the data says

| Channel | Highest measured format | n | Median views | Channel median | Verdict |
|---|---|---|---|---|---|
| tinytunes | letter phonics, 720 h | 10 | 1.5 | 1.2 | no format stands out |
| sharper_daily | grid puzzle, 720 h | 5 | 6 | 5.8 | no format stands out |
| gta6_central | other, 168 h | 3 | 0 | 0 | no format stands out |
| mansi_wanders | dance trend, 6 h | 1 | 3 | - | not enough data |

The honest reading: the channel medians are between 0 and 6 views, so there is no winning
format in the data. Two car puzzle videos hold 1,206 and 1,052 views; they are outliers in a
group of 6 measured posts and are not proof that the format wins. The real problem is reach,
not format choice. Phase 6 cannot choose a format from 43 measured posts out of 423.

## 5. Checks run

| Check | Result |
|---|---|
| `py_compile` on both modules | exit 0 |
| `python -m unittest tests.test_analytics_performance` | 12 tests, OK |
| `python -m unittest discover -s tests` | 95 tests, OK |
| `python -m growth_os.analytics` | 324 readings, 43 with YouTube numbers |
| `python -m growth_os.performance` | 4 recommendations, each with evidence and n |
| `md5sum` of the four queues before and after | unchanged |

## 6. Limits

- Only YouTube numbers exist. Meta needs the two rights.
- Most ages come from `generated_at`, because `published_at` is often empty. A bucket is
  therefore approximate.
- A reading is one point in time, not a curve. The history file records the first and the
  last value seen in each bucket; it cannot show the shape between them.
- No experiment was run. The plan's first experiment (car tracking vs spatial reasoning vs
  memory on 1% Sharper) needs new posts with equal ages. The table is ready for it.
- `--channel` writes a `_partial_` file, so it cannot overwrite the full day file.

## 7. Rollback

Delete `growth_os/analytics.py`, `growth_os/performance.py`,
`tests/test_analytics_performance.py`, `state/analytics_*.json`,
`state/analytics_history.json` and `state/performance_*.json`.

## 8. After Phase 6

The plan is finished. What is still blocked is not code: Meta rights, YouTube quota, and
thumbnails for two channels. See `PROBLEMS.md`.
