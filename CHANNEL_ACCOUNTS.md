# Channel Account Ownership Mapping

Durable reference for all 4 channels in `kids-shorts-automator`.

| Channel | YouTube | Instagram | Facebook Page | YouTube / Google Account | Meta (FB + IG) Account |
|---|---|---|---|---|---|
| `tinytunes` (Tiny Tunes World) | [@tinytunesworld_official_kids](https://www.youtube.com/@tinytunesworld_official_kids) `UChJVY901M5SSrdoRfPREMRA` | `@tiny_tunes_world_official` — "Tiny Tunes World \| Toddler Songs" (ID `17841468458303215`) | "Tiny Tunes World" — https://www.facebook.com/1441643909035205 (ID `1441643909035205`) | `garimasawaliya19@gmail.com` | `manishkv9099@gmail.com` |
| `sharper_daily` (1% Sharper Every Day) | [@1percent_sharper_daily](https://www.youtube.com/@1percent_sharper_daily) `UC6cH5vohTLlo1cLxsLlF3Cg` | `@1_percent_sharper_every_day` — "1% Sharper \| Brain Puzzles & IQ" (ID `17841471844646360`) | "1% Sharper Every Day in 20 Second" — https://www.facebook.com/1436885516178307 (ID `1436885516178307`) | `garimasawaliya19@gmail.com` | `manishkv9099@gmail.com` |
| `gta6_central` (GTA 6 Central) | [@gta6centralclips-j3g](https://www.youtube.com/@gta6centralclips-j3g) `UCzqTX4H150oqTaL3gHHBYgg` | `@gta6_central_official` — "GTA 6 Central \| Vice City Leaks" (ID `17841457738391097`) | "GTA 6 Central" — https://www.facebook.com/1496710183518189 (ID `1496710183518189`) | `garimasawaliya19@gmail.com` | `manishkv9099@gmail.com` |
| `mansi_wanders` (Mansi Wanders) | [@mansiwanders](https://www.youtube.com/@mansiwanders) `UCFNovL5Ydm0ojElcM07ohbg` | `@mansiwanders` — "Mansi Wanders" (ID `17841469781935243`) | "Mansi Wanders" — https://www.facebook.com/1488422831019821 (ID `1488422831019821`) | `manishkv9099@gmail.com` | `manishkv9099@gmail.com` |

The Instagram names and Facebook Page names above were read from the Meta Graph API
on 2026-12-13 with the page tokens in `channels/<channel>/.env`.

## Which platform each channel posts to

From `platform_targets.json` (read by `publish_ledger.py`):

| Channel | YouTube | Facebook | Instagram | Telegram |
|---|---|---|---|---|
| `tinytunes` | yes | yes | no (off) | no |
| `sharper_daily` | yes | yes | yes | no |
| `gta6_central` | yes | yes | no | no |
| `mansi_wanders` | yes | no | yes | no |

## OAuth & API Notes
- **YouTube OAuth Client (`client_secret.json`)**: GCP Project `284338235866` (`client_id`: `284338235866-vqgva224k4bj0gcb8uri0en4mfujki1h.apps.googleusercontent.com`). Project owner: `garimasawaliya19@gmail.com` or `manishkv9099@gmail.com`.
  - `youtubeanalytics.googleapis.com` — **enabled and working** (verified 2026-12-09; all 4 tokens carry `yt-analytics.readonly`).
  - `youtubereporting.googleapis.com` (YouTube Reporting API) — **not enabled** as of 2026-12-09. Needed only for thumbnail impressions and CTR: the Analytics query API refuses reach metrics. `yt_reach.py` uses it; enable it in the GCP console, signed in as the project owner.
- **YouTube channel ids** (from `channels/<folder>/channel_info.json`, checked with `youtube.channels.list` on 2026-12-09): `tinytunes` = `UChJVY901M5SSrdoRfPREMRA` (`@tinytunesworld_official_kids`), `sharper_daily` = `UC6cH5vohTLlo1cLxsLlF3Cg` (`@1percent_sharper_daily`), `gta6_central` = `UCzqTX4H150oqTaL3gHHBYgg` (`@gta6centralclips-j3g`), `mansi_wanders` = `UCFNovL5Ydm0ojElcM07ohbg` (`@mansiwanders`).
- **Meta App (`TinyTunesAuto`)**: App ID `1738663900564643` (`META_APP_ID` + `META_APP_SECRET` in root `.env` for `fb_exchange_token` 60-day/permanent page tokens).
- **YouTube `yt-dlp` Cookies**: `cookies.txt` + `deno` (`%APPDATA%\yt-dlp\config`); `cookie_jars.py` auto-syncs newer `*cookie*.txt` exports from `Downloads`.
