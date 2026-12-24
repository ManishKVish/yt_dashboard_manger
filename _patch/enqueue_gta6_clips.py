#!/usr/bin/env python3
"""
enqueue_gta6_clips.py — add already-finished GTA 6 vertical clips to the queue.

Why this does not call render_funny_moment: every file in the pool already has
burned-in captions at y~285 and this channel's logo at y~90-210. The renderer
draws its own banner at y=140..315, so re-rendering would stack two caption
sets. These clips are finished 1080x1920 shorts, so they are copied and queued
directly.

Writes channels/gta6_central/queue_database.json only. ReviewQueueManager
.save_queue() also overwrites the root queue_database.json mirror, which
belongs to a different channel, so it is deliberately not used here.
"""

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SCRATCH = BASE.parent
SRC_DIR = SCRATCH / "upload_queue"
OUT_DIR = BASE / "output"
THUMB_DIR = OUT_DIR / "thumbnails"
QUEUE_PATH = BASE / "channels" / "gta6_central" / "queue_database.json"

sys.path.insert(0, str(BASE))
from footage_registry import register  # noqa: E402

# (slug, source file, title, yt_title, hook, description, tags)
CLIPS = [
    (
        "gta6_ishowspeed_meltdown",
        "GTA6_Viral_04_ishowspeed_reaction.mp4",
        "IShowSpeed Loses It Over GTA 6! (Reaction)",
        "IShowSpeed Loses His Mind at GTA 6 😱 #Shorts",
        "ISHOWSPEED REACTS TO GTA 6",
        "Speed reacting to GTA 6 finally being here. Wait for the reaction at the end!\n\nDo you agree with him? Comment below!\n\n#Shorts #GTA6 #IShowSpeed #GTA6Reaction #GamingMemes #ViceCity",
        ["GTA 6", "IShowSpeed", "GTA 6 Reaction", "GTA 6 Funny Moments", "Shorts"],
    ),
    (
        "gta6_carryminati_first_play",
        "GTA6_Central_02_carryminati_gta6_reaction.mp4",
        "CarryMinati Playing GTA 6 for the First Time!",
        "CarryMinati Plays GTA 6 for the First Time 🚗 #Shorts",
        "CARRYMINATI ON GTA 6",
        "Carry in Vice City for the first time. Did he spot the omni van?\n\nComment what you would do first in GTA 6!\n\n#Shorts #GTA6 #CarryMinati #GTA6Reaction #GamingMemes #ViceCity",
        ["GTA 6", "CarryMinati", "GTA 6 Reaction", "GTA 6 Funny Moments", "Shorts"],
    ),
    (
        "gta6_kai_cenat_13_years",
        "GTA6_Viral_05_kai_cenat_13_years.mp4",
        "Kai Cenat Waited 13 Years for GTA 6!",
        "Kai Cenat Waited 13 Years for This 💀 #Shorts",
        "KAI CENAT WAITED 13 YEARS",
        "13 years of waiting, and Kai finally gets GTA 6.\n\nWorth the wait? Comment below!\n\n#Shorts #GTA6 #KaiCenat #GTA6Reaction #GamingMemes",
        ["GTA 6", "Kai Cenat", "GTA 6 Reaction", "GTA 6 Funny Moments", "Shorts"],
    ),
    (
        "gta6_xqc_speechless",
        "GTA6_Viral_09_xqc_stunned_by_realism.mp4",
        "xQc Is Completely Speechless at GTA 6",
        "xQc Is Completely Speechless at GTA 6 😳 #Shorts",
        "XQC IS SPEECHLESS",
        "xQc went quiet when he saw this in GTA 6.\n\nWhat would make you speechless? Comment!\n\n#Shorts #GTA6 #xQc #GTA6Reaction #GamingMemes",
        ["GTA 6", "xQc", "GTA 6 Reaction", "GTA 6 Funny Moments", "Shorts"],
    ),
    (
        "gta6_adin_ross_first_60",
        "GTA6_Viral_08_adin_ross_vice_city_chase.mp4",
        "Adin Ross First 60 Seconds in GTA 6!",
        "Adin Ross First 60 Seconds in GTA 6 🔥 #Shorts",
        "ADIN ROSS FIRST 60 SECONDS",
        "Adin went straight to the 9ine club to see the hype in GTA 6.\n\nWhere would you go first? Comment!\n\n#Shorts #GTA6 #AdinRoss #GTA6Reaction #GamingMemes #ViceCity",
        ["GTA 6", "Adin Ross", "GTA 6 Reaction", "GTA 6 Funny Moments", "Shorts"],
    ),
    (
        "gta6_nextgen_graphics_melt",
        "GTA6_Viral_03_nextgen_physics.mp4",
        "GTA 6 Graphics Will Melt Your Screen",
        "GTA 6 Graphics Will Melt Your Screen 🤯 #Shorts",
        "GTA 6 GRAPHICS",
        "Vice City at night in GTA 6. This is next-gen lighting.\n\nRate the graphics 1 to 10 below!\n\n#Shorts #GTA6 #GTA6Graphics #ViceCity #RockstarGames #GamingMemes",
        ["GTA 6", "GTA 6 Graphics", "Vice City", "GTA 6 Gameplay", "Shorts"],
    ),
    (
        "gta6_same_road_24_years",
        "GTA6_Central_01_vice_city_vs_gta6.mp4",
        "Same Road, 24 Years Later (Vice City vs GTA 6)",
        "Same Road, 24 Years Later 🏍️ #Shorts",
        "SAME ROAD, 24 YEARS LATER",
        "The same Vice City road, 24 years apart.\n\nWhich version looks better? Comment 1 or 2!\n\n#Shorts #GTA6 #ViceCity #GTA6VsGTA #RockstarGames #Nostalgia",
        ["GTA 6", "Vice City", "GTA 6 vs GTA Vice City", "Nostalgia", "Shorts"],
    ),
    (
        "gta6_map_size_comparison",
        "GTA6_Viral_02_map_size_comparison.mp4",
        "GTA 6 Map Size Comparison",
        "GTA 6 Map Size Comparison 🗺️ #Shorts",
        "HOW BIG IS GTA 6",
        "Leonida is huge. Here is how the GTA 6 map compares.\n\nBig enough? Comment below!\n\n#Shorts #GTA6 #GTA6Map #Leonida #RockstarGames #GamingMemes",
        ["GTA 6", "GTA 6 Map", "Leonida", "GTA 6 Gameplay", "Shorts"],
    ),
    # Batch 2 — the rest of the pool that is actually a game moment.
    # Deliberately excluded: BlindingLights_04/_05 are real-life Miami drone
    # footage (someone else's aerial video, not the game), Viral_12 is a redacted
    # X screenshot about a private person, Story_01 is a plot spoiler, which
    # Rockstar names as an explicit takedown category.
    (
        "gta6_waited_13_years",
        "GTA6_BlindingLights_03_waited_13_years.mp4",
        "13 Years of Waiting, One Sunset",
        "13 Years of Waiting for This Sunset 🌅 #Shorts",
        "13 YEARS OF WAITING",
        "The first GTA 6 sunset after 13 years of waiting.\n\nWorth the wait? Comment below!\n\n#Shorts #GTA6 #ViceCity #RockstarGames #Nostalgia",
        ["GTA 6", "GTA 6 Sunset", "Vice City", "Rockstar Games", "Shorts"],
    ),
    (
        "gta6_kai_first_baby",
        "GTA6_Viral_06_kai_cenat_trailer_meltdown.mp4",
        "Kai Cenat Saw the First Baby in GTA History!",
        "Kai Cenat Saw the First Baby in GTA History 😂 #Shorts",
        "FIRST BABY IN GTA HISTORY",
        "Kai could not believe the first baby in GTA history.\n\nDid you spot it? Comment below!\n\n#Shorts #GTA6 #KaiCenat #GTA6FunnyMoments #GamingMemes",
        ["GTA 6", "Kai Cenat", "GTA 6 Funny Moments", "GTA 6 Reaction", "Shorts"],
    ),
    (
        "gta6_adin_driving_realism",
        "GTA6_Viral_07_adin_ross_graphics_disbelief.mp4",
        "Adin Ross Questions GTA 6 Driving Realism",
        "Adin Ross Questions GTA 6 Realism 😳 #Shorts",
        "IS THIS REAL?",
        "Adin thinks Rockstar made GTA 6 driving a little too realistic.\n\nToo realistic or just right? Comment!\n\n#Shorts #GTA6 #AdinRoss #GTA6Driving #GamingMemes",
        ["GTA 6", "Adin Ross", "GTA 6 Driving", "GTA 6 Reaction", "Shorts"],
    ),
    (
        "gta6_flightreacts_first_reaction",
        "GTA6_Viral_10_flightreacts_first_reaction.mp4",
        "FlightReacts First GTA 6 Reaction",
        "FlightReacts First GTA 6 Reaction 🔥 #Shorts",
        "FLIGHTREACTS FIRST REACTION",
        "FlightReacts seeing GTA 6 for the first time.\n\nSame reaction as you? Comment below!\n\n#Shorts #GTA6 #FlightReacts #GTA6Reaction #GamingMemes",
        ["GTA 6", "FlightReacts", "GTA 6 Reaction", "GTA 6 Funny Moments", "Shorts"],
    ),
    (
        "gta6_flightreacts_beach",
        "GTA6_Viral_11_flightreacts_beach_scene.mp4",
        "FlightReacts Discovers the GTA 6 Beach",
        "FlightReacts Discovers the GTA 6 Beach 🏖️ #Shorts",
        "HE FOUND THE BEACH",
        "FlightReacts finding the Vice City beach in GTA 6.\n\nBest beach in gaming? Comment!\n\n#Shorts #GTA6 #FlightReacts #ViceCity #GamingMemes",
        ["GTA 6", "FlightReacts", "Vice City Beach", "GTA 6 Reaction", "Shorts"],
    ),
    (
        "gta6_brazuca_reaction",
        "GTA6_Viral_13_reveal_countdown_screams.mp4",
        "Streamers React to Brazuca in GTA 6",
        "Streamers React to Brazuca in GTA 6 😂 #Shorts",
        "STREAMERS REACT TO BRAZUCA",
        "The exact second GTA 6 dropped, and the Brazuca moment broke everyone.\n\nWould you react the same? Comment!\n\n#Shorts #GTA6 #Brazuca #GTA6Reaction #GamingMemes",
        ["GTA 6", "Brazuca", "Streamers React", "GTA 6 Reaction", "Shorts"],
    ),
    (
        "gta6_speed_launch_hype",
        "GTA6_Viral_14_speed_countdown_hype.mp4",
        "Speed's Reaction the Second GTA 6 Dropped",
        "The Exact Second GTA 6 Dropped 😱 #Shorts",
        "THE EXACT SECOND IT DROPPED",
        "Speed's reaction the moment GTA 6 went live.\n\nWere you this hyped? Comment below!\n\n#Shorts #GTA6 #IShowSpeed #GTA6Launch #GamingMemes",
        ["GTA 6", "IShowSpeed", "GTA 6 Launch", "GTA 6 Reaction", "Shorts"],
    ),
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def duration_of(path: Path) -> float:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return float(out)
    except Exception:
        return 0.0


def thumb_at(video: Path, out: Path, seconds: float) -> bool:
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{seconds:.2f}", "-i", str(video),
             "-frames:v", "1", "-q:v", "2", str(out)],
            capture_output=True, check=True,
        )
        return out.exists()
    except Exception as exc:
        print(f"  ! thumbnail failed: {exc}")
        return False


def main() -> int:
    queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
    existing = {q.get("slug") for q in queue}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    THUMB_DIR.mkdir(parents=True, exist_ok=True)

    added = []
    for idx, (slug, filename, title, yt_title, hook, description, tags) in enumerate(CLIPS, 1):
        src = SRC_DIR / filename
        if not src.exists():
            print(f"SKIP {slug}: missing {filename}")
            continue
        if slug in existing:
            print(f"SKIP {slug}: already queued")
            continue

        # Truthful provenance: these came in as a downloaded pack; the burned-in
        # captions and logos are not ours to claim.
        rec = register(
            src,
            "third_party",
            note=f"unverified pack download; burned-in captions/logo; queued as {slug}",
            licence="",
        )

        master = OUT_DIR / f"{slug}_master.mp4"
        if not master.exists() or master.stat().st_size != src.stat().st_size:
            shutil.copy2(src, master)

        dur = duration_of(master)
        thumb = THUMB_DIR / f"{slug}_thumb.jpg"
        if not thumb_at(master, thumb, min(8.0, max(1.0, dur * 0.3))):
            thumb = None

        queue.append({
            "id": f"gta6_{slug}",
            "slug": slug,
            "channel": "gta6_central",
            "title": title,
            "hook": hook,
            "yt_title": yt_title,
            "description": description,
            "tags": tags,
            "ig_caption": f"{hook.title()} 🔥\n\n{description.splitlines()[0]}\n\n#gta6 #gta6clips #gamingmemes #gta6gameplay #vicecity #rockstargames",
            "fb_caption": f"{hook.title()} 🔥\n\n#GTA6 #GamingMemes #ViceCity #RockstarGames",
            "fb_title": title,
            "video_file": master.name,
            "video_path": str(master),
            "footage_sha256": rec.get("sha256", ""),
            "footage_source": "third_party",
            "thumbnail_file": thumb.name if thumb else "",
            "thumbnail_path": str(thumb) if thumb else "",
            "status": "SCHEDULED",
            "order": len(queue) + 1,
            "duration": round(dur, 2),
            "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "published_at": None,
            "live_urls": {"youtube": None, "facebook": None, "instagram": None, "telegram": None},
        })
        added.append((slug, round(dur, 1), bool(thumb)))

    QUEUE_PATH.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nQueued {len(added)} new item(s); channel queue now {len(queue)}.")
    for slug, dur, has_thumb in added:
        print(f"  {slug:34s} {dur:6.1f}s  thumb={'yes' if has_thumb else 'NO'}")
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    raise SystemExit(main())
