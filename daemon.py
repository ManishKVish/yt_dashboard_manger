"""
Tiny Tunes World - Autonomous Background Daemon 🦕🎬

Runs continuously in the background on your Windows VPS.
Every interval, it:
1. Cleans old temporary and cache files to preserve the 50 GB VPS disk.
2. Picks a rotating kids rhymes / song topic.
3. Extracts a Creative Commons video.
4. Finds the viral 30-45s musical hook with Gemini.
5. Generates the Transformative Solution C layout (top header, logo watermark cover, bottom handle, rhythm-chunked subtitles).
6. Uploads directly to @tinytunesworld via cached token.json.
7. Logs all actions with timestamps to automator.log.
"""

import os
import sys
import time
import random
import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from auto_runner import run_once, cleanup_old_files, log

# Interval between automated uploads (in hours)
INTERVAL_HOURS = 8  # 3 Shorts per day

def run_daemon():
    log("="*60)
    log("🚀 TINY TUNES WORLD AUTONOMOUS DAEMON STARTED")
    log(f"⏰ Schedule Interval: Every {INTERVAL_HOURS} hours (3 Shorts / day)")
    log("="*60)

    while True:
        try:
            run_once()
        except Exception as e:
            log(f"⚠️ Error during automated cycle: {e}")

        next_run = datetime.datetime.now() + datetime.timedelta(hours=INTERVAL_HOURS)
        log(f"💤 Sleeping until next automated post at {next_run.strftime('%Y-%m-%d %H:%M:%S')}")
        time.sleep(INTERVAL_HOURS * 3600)

if __name__ == "__main__":
    run_daemon()
