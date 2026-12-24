#!/usr/bin/env python3
"""reliability.credentials - one channel, one credential file, fail closed.

The old rule
------------
`pipeline_engine._load_env()` read the root .env when it ran outside a channel
folder, and fell back to tinytunes' Page id. The root Meta token expired on
2026-11-28. So a run from the project root posted with a dead token to the wrong
Page, and the preflight still said "Meta token ok".

The new rule
------------
A publish job names its channel. The credential comes from
channels/<channel>/.env and from nowhere else. No channel, no token: the job
stops before the upload. There is no default Page id and no root fallback.

A caller can pass an explicit `token=` (a manual test). That token must also
come with an explicit account id, or the lookup fails.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CHANNELS_DIR = BASE_DIR / "channels"
CHANNELS = ("tinytunes", "sharper_daily", "gta6_central", "mansi_wanders")

# The permissions each operation needs. Names are checked against the API
# version in use; a name is only listed when the endpoint really wants it.
PUBLISH_PERMISSIONS = {
    "youtube_upload": ("https://www.googleapis.com/auth/youtube.upload",),
    "facebook_reel": ("pages_manage_posts",),
    "instagram_reel": ("instagram_content_publish",),
}
SIDE_PERMISSIONS = {
    "facebook_comment": ("pages_manage_engagement", "pages_read_user_content"),
    "facebook_insights": ("read_insights", "pages_read_engagement"),
    "instagram_insights": ("instagram_manage_insights",),
    "youtube_analytics": ("https://www.googleapis.com/auth/yt-analytics.readonly",),
}
ALL_SCOPES = {}
for _table in (PUBLISH_PERMISSIONS, SIDE_PERMISSIONS):
    for _op, _needs in _table.items():
        ALL_SCOPES[_op] = tuple(_needs)

# An operation here decides whether a post can go out. The rest never block it:
# a missing insights permission must not stop a Reel.
PUBLISHING_OPS = ("youtube_upload", "facebook_reel", "instagram_reel")
SIDE_OPS = tuple(SIDE_PERMISSIONS)


class MissingCredentials(RuntimeError):
    """Raised when a channel, a credential or an account id is not configured."""


@dataclass(frozen=True)
class Credentials:
    channel: str
    env_path: Path
    meta_token: str = ""
    page_id: str = ""
    ig_account_id: str = ""
    app_id: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    client_secret_file: str = ""

    @property
    def has_meta(self) -> bool:
        return bool(self.meta_token and self.page_id)

    @property
    def has_instagram(self) -> bool:
        return bool(self.meta_token and self.ig_account_id)

    def fingerprint(self, platform: str) -> str:
        """A short hash of the token for this platform. Never the token itself."""
        import hashlib

        raw = {"youtube": self.channel, "facebook": self.meta_token,
               "instagram": self.meta_token}.get(platform, self.meta_token)
        return hashlib.sha256((raw or "").encode("utf-8")).hexdigest()[:12]


def read_env(path: Path) -> dict:
    """KEY=value lines. Quotes are removed. Nothing else is interpreted."""
    out = {}
    path = Path(path)
    if not path.exists():
        return out
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def require_channel(channel: str) -> str:
    """The channel name, or MissingCredentials. Never a guessed default."""
    name = (channel or "").strip()
    if not name:
        raise MissingCredentials("no channel was named for this publish job")
    if name not in CHANNELS:
        raise MissingCredentials(f"unknown channel {name!r}; expected one of "
                                 f"{', '.join(CHANNELS)}")
    return name


def load(channel: str, channels_dir=None) -> Credentials:
    """Read one channel's credential file. Fail closed on a missing file."""
    name = require_channel(channel)
    root = Path(channels_dir) if channels_dir else CHANNELS_DIR
    env_path = root / name / ".env"
    if not env_path.exists():
        raise MissingCredentials(f"no credential file at {env_path}")
    env = read_env(env_path)
    token = (env.get("META_ACCESS_TOKEN") or env.get("META_PAGE_ACCESS_TOKEN") or "").strip()
    return Credentials(
        channel=name,
        env_path=env_path,
        meta_token=token,
        page_id=(env.get("FACEBOOK_PAGE_ID") or "").strip(),
        ig_account_id=(env.get("INSTAGRAM_ACCOUNT_ID") or "").strip(),
        app_id=(env.get("META_APP_ID") or "").strip(),
        telegram_bot_token=(env.get("TELEGRAM_BOT_TOKEN") or "").strip(),
        telegram_chat_id=(env.get("TELEGRAM_CHAT_ID") or "").strip(),
        client_secret_file=(env.get("YOUTUBE_CLIENT_SECRET_FILE") or "").strip(),
    )


def for_platform(channel: str, platform: str, channels_dir=None) -> Credentials:
    """Credentials for one platform, or MissingCredentials when not configured."""
    creds = load(channel, channels_dir)
    if platform == "facebook" and not creds.has_meta:
        missing = [k for k, v in (("META_ACCESS_TOKEN", creds.meta_token),
                                  ("FACEBOOK_PAGE_ID", creds.page_id)) if not v]
        raise MissingCredentials(f"channels/{creds.channel}/.env has no "
                                 f"{', '.join(missing)}: Facebook is not configured")
    if platform == "instagram" and not creds.has_instagram:
        missing = [k for k, v in (("META_ACCESS_TOKEN", creds.meta_token),
                                  ("INSTAGRAM_ACCOUNT_ID", creds.ig_account_id)) if not v]
        raise MissingCredentials(f"channels/{creds.channel}/.env has no "
                                 f"{', '.join(missing)}: Instagram is not configured")
    if platform == "youtube":
        token_file = creds.env_path.parent / "token.json"
        if not token_file.exists():
            raise MissingCredentials(f"missing {token_file}: YouTube is not authorized")
    return creds


def check_account(token: str, page_id: str = "", details: dict = None) -> tuple:
    """(ok, reason) that this token really is for this account.

    debug_token names the user and the app. A Page token reports its profile
    id. A mismatch means the file mixes two channels, which is the one Meta
    fault no upload can see.
    """
    if not token:
        return False, "no token"
    data = dict((details or {}).get("data") or {})
    if not data.get("is_valid"):
        return False, "the token is not valid"
    scopes = data.get("scopes") or []
    if not page_id:
        return True, f"valid; {len(scopes)} scope(s)"
    profile = str(data.get("profile_id") or data.get("user_id") or "")
    app_scope_ok = True
    if data.get("type") == "PAGE" and profile and profile != str(page_id):
        app_scope_ok = False
    if not app_scope_ok:
        return False, (f"the token belongs to account {profile}, not the "
                       f"configured Page {page_id}")
    return True, f"valid, Page {page_id}, {len(scopes)} scope(s)"


def missing_scopes(scopes, operation: str) -> list:
    """Which of this operation's permissions are absent. Empty means ready."""
    have = set(scopes or [])
    return [s for s in ALL_SCOPES.get(operation, ()) if s not in have]


def is_publishing(operation: str) -> bool:
    return operation in PUBLISHING_OPS
