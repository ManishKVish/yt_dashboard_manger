# 01 — Accounts, Logins & Permissions

## Channel-to-Account Mapping

| Channel ID | Display Name | YouTube / Google Email | Facebook & Instagram Email | `platform_targets.json` | `madeForKids` |
|---|---|---|---|---|---|
| `tinytunes` | Tiny Tunes World | `garimasawaliya19@gmail.com` | `manishkv9099@gmail.com` | YouTube, Facebook | `True` (ONLY this channel) |
| `sharper_daily` | 1% Sharper Every Day | `garimasawaliya19@gmail.com` | `manishkv9099@gmail.com` | YouTube, Instagram, Facebook | `False` |
| `gta6_central` | GTA 6 Central | `garimasawaliya19@gmail.com` | `manishkv9099@gmail.com` | YouTube, Facebook | `False` |
| `mansi_wanders` | Mansi Wanders | `manishkv9099@gmail.com` | `manishkv9099@gmail.com` | YouTube, Instagram | `False` |

## Google Cloud & YouTube OAuth
- **Project:** `theta-maker-515017-s9` (ID `284338235866`)
- **Enabled APIs:** YouTube Data API v3, YouTube Analytics API, YouTube Reporting API (`youtubereporting.googleapis.com`).
- **Token files:** `channels/<ch>/token.json` (must contain `youtube.upload`, `youtube.readonly`, `yt-analytics.readonly`, `youtube.force-ssl`, plus `refresh_token`).
- **Re-auth command:** `python reauth_youtube.py <channel>` (opens `http://localhost:8080/`).
- **Important:** While OAuth Consent Screen is in `Testing`, Google expires refresh tokens every 7 days. Completing Branding + clicking **Publish app** makes them permanent.
- **Custom Thumbnails (`403`):** Requires YouTube Studio **Intermediate features** (phone verification) per channel.

## Meta (Facebook + Instagram)
- **App:** `TinyTunesAuto` (ID `1738663900564643`)
- **OAuth Redirect URI:** `https://localhost:8443/meta/callback`
- **Token storage:** `channels/<ch>/.env` (`META_ACCESS_TOKEN` / `META_PAGE_ACCESS_TOKEN`). Root `.env` `META_ACCESS_TOKEN` is disabled.
- **Required Permissions (all 10 granted):** `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `pages_manage_metadata`, `pages_manage_engagement`, `pages_read_user_content`, `read_insights`, `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`.

## Hub Login Verification
- Endpoint: `GET /api/logins/status` in `channel_hub_web.py` tests live Google OAuth refresh and live Meta `debug_token` (never trusts file existence alone).
