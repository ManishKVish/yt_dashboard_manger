"""Give reauth_youtube.py real display names (branding.json uses `short_name`,
and three channels have no branding.json at all, so labels came back empty)."""
import sys
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "reauth_youtube.py"
src = open(P, "r", encoding="utf-8", newline="").read()


def patch(old, new, label):
    global src
    for o, n in ((old, new), (old.replace("\n", "\r\n"), new.replace("\n", "\r\n"))):
        if src.count(o) == 1:
            src = src.replace(o, n)
            print(f"OK [{label}]")
            return
    sys.exit(f"FAIL [{label}]: {src.count(old)} matches, expected 1")


patch(
    '''def _find_name(obj, keys=("channel_title", "title", "name", "channel_name",
                          "brand_name", "display_name")):''',
    '''CHANNEL_LABELS = {
    # mirrors CHANNEL_DISPLAY in channel_hub_web.py, minus the emoji
    "tinytunes": "Tiny Tunes World",
    "sharper_daily": "1% Sharper Every Day",
    "gta6_central": "GTA 6 Central",
    "mansi_wanders": "Mansi Wanders",
}


def _find_name(obj, keys=("channel_title", "short_name", "title", "name",
                          "channel_name", "brand_name", "display_name")):''',
    "label map + short_name",
)

patch(
    '''            if name:
                return name
    return ""''',
    '''            if name:
                return name
    return CHANNEL_LABELS.get(ch_dir.name, "")''',
    "label fallback",
)

open(P, "w", encoding="utf-8", newline="").write(src)
print("written:", P)
