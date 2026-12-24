# Proof test — plan and first findings

Date: 2026-12-14. Status: Step 0 open. No upload has been made for this test.

## 1. What I got wrong

On 2026-12-14 I told you "the 25D car-chase format wins; repeat it". The data does not
support that sentence. Same script, same batch, same style:

| Post | Type | Views | Watched % |
|---|---|---|---|
| car_batch01_07 | taxi_highway | 1,206 | not stored |
| car_batch01_06 | taxi_highway | 7 | 84.3 |
| car_batch01_04 | taxi_highway | 4 | 178.5 |
| car_batch01_01 | taxi_highway | 2 | 79.1 |
| car_batch01_02, _03, _05 | taxi_highway | no number | — |
| race_40s_03 | racing_25d_storm_chase_v2 | 1,052 | not stored |
| race_40s_01 | racing_25d_highway_storm | 298 | 49.5 |
| race_40s_02 | racing_25d_f1_storm | 2 | 128.1 |

The best video in the family has the **lowest** watch percentage (49.5). The videos with
1,206 and 1,052 views have no stored retention.

So the hits are not a content property that we can copy. Three hits out of about ten
attempts in one family is a hit rate near 30%, and two of the hits may be luck.

## 2. What this changes

- Retention does not separate hits from duds in our own data. The duds retain better.
- At 2 to 300 views, no content change can be measured. The sample is too small.
- The missing fact is **distribution**: impressions and traffic source. We do not store
  them. `channels/sharper_daily/analytics.json` has no `reach` key, and the YouTube
  Reporting API is disabled for `tinytunes` (PROBLEMS B3).
- So the first step is not 6 more uploads. It is reading how the 4 hits were found.

## 3. Step 0 — read distribution (this week, no upload, no money)

In YouTube Studio → Analytics → Content → pick one video → "How viewers found this video",
plus impressions and views. Do this for four videos:

| Use | Video id | Views |
|---|---|---|
| hit | `vWTiRSCySvE` (race 40s storm F1) | 298 |
| hit | race_40s_03 (bomb car chase) | 1,052 |
| dud | `JYyTIJRxAXU` (car bomb 30s) | 13 |
| dud | car_batch01_06 (taxi) | 7 |

Write the traffic source and the impressions for each into this file.

Or run `python yt_reach.py sharper_daily` if the Reporting API is enabled for that
channel. It writes impressions and CTR into `analytics.json`.

## 4. Decision after Step 0

| What Step 0 shows | What it means | Next |
|---|---|---|
| Impressions are much higher than views on the hits | The feed showed them; people swiped | Improve the first second and the cover. Run Step 1 |
| The hits came from shares (Facebook, Telegram, a group) | The video was not the cause | Repeat the share path. Stop content tuning |
| Impressions are near zero on both hits and duds | The account has a reach limit | Check channel state, made-for-kids flag and privacy before any more production |

## 5. Step 1 — 9 posts, one family, 3 weeks (only if Step 0 says the feed is the lever)

- 3 posts a week from the chase family. Ready taxi masters exist in
  `motion_puzzles/batch_car_01/`; new storm renders need `generate_car_batch_01.py` and the
  race manifest in `motion_puzzles/v3_final_30s/`.
- One variable only: cover text (a curiosity question vs a "99%" claim).
- 3 posts per arm is too few for a fair A/B test. Treat this as a hit-rate measurement,
  not a proof.
- Record for each post: views, impressions, watch %, traffic source, at 7 days.
- Decision rules:
  - 0 or 1 of 9 reach 100 views: stop volume on this family.
  - 2 or 3 of 9: that is the base rate. Keep 1 or 2 a week, do not scale.
  - 4 or more of 9: the family is real. Scale it, then test covers.

## 6. Hard limits

- No publish without approval. No schedule change. No new upload path.
- A missing number stays unknown. It is never a zero.
- This test costs no money. Free sources only.

## 7. The read

`python -m growth_os.by_type` prints views by content type for all four channels, with
unknown rows counted and retention shown where it exists. It reads
`records/post_archive.json`, the four queues and `channels/<ch>/analytics.json`.
