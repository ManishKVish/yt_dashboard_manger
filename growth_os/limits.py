"""Platform limits in one place.

Every module that cuts copy imports these numbers. Do not copy a number into
another file, so a limit changes in one place only.

Checked December 2026 against the platform help pages.
"""

# YouTube: a longer title is rejected by the API.
YOUTUBE_TITLE = 100
YOUTUBE_DESCRIPTION = 5000
YOUTUBE_TAGS_TOTAL_CHARS = 500

# Facebook Reels: the title field and the description field.
FACEBOOK_TITLE = 80
FACEBOOK_DESCRIPTION = 63206

# Instagram Reels: the caption.
INSTAGRAM_CAPTION = 2200

# Telegram: the caption under a video or photo.
TELEGRAM_CAPTION = 1024

# How much of a title a phone shows before it cuts the line. This is a display
# target, not a platform limit: a longer title is still accepted.
MOBILE_TITLE = {
    "tinytunes": 68,
    "sharper_daily": 72,
    "gta6_central": 70,
    "mansi_wanders": 68,
}
MOBILE_TITLE_DEFAULT = 68
