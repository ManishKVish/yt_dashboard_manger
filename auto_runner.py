import time
import random
import sys
import os
import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from pipeline import run_pipeline, TEMP_DIR, OUTPUT_DIR

KIDS_TOPICS = [
    "wheels on the bus nursery rhymes",
    "five little monkeys jumping on the bed",
    "twinkle twinkle little star for toddlers",
    "old macdonald had a farm kids song",
    "abc alphabet song for toddlers cartoon",
    "numbers counting song 1 to 10 for kids",
    "cute animal sounds song for children",
    "head shoulders knees and toes dance song",
    "baa baa black sheep nursery rhyme",
    "humpty dumpty sat on a wall cartoon song",
    "baby shark dance song for kids",
    "clean up song for toddlers routine",
    "if you're happy and you know it clap your hands",
    "finger family rhyme for nursery",
    "bingo dog song cartoon for kids"
]

def log(msg: str):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] {msg}"
    print(formatted, flush=True)
    with open(BASE_DIR / "automator.log", "a", encoding="utf-8") as f:
        f.write(formatted + "\n")

def cleanup_old_files():
    """Keep VPS disk usage minimal by cleaning temp and older output files."""
    try:
        now = time.time()
        # Clean temp directory completely
        for f in TEMP_DIR.glob("*"):
            if f.is_file():
                try:
                    f.unlink()
                except Exception:
                    pass
        # Clean output directory older than 3 days
        for f in OUTPUT_DIR.glob("*.mp4"):
            if f.is_file() and (now - f.stat().st_mtime > 3 * 86400):
                try:
                    f.unlink()
                except Exception:
                    pass
    except Exception as e:
        log(f"[!] Cleanup notice: {e}")

def run_once(custom_topic: str = None):
    cleanup_old_files()
    topic = custom_topic or random.choice(KIDS_TOPICS)
    log("="*70)
    log(f"🎬 [TINY TUNES WORLD AUTOMATOR] Running pipeline for topic: '{topic}'")
    log("="*70)
    try:
        run_pipeline(topic)
        log("[+] Pipeline cycle completed successfully! Short uploaded to @tinytunesworld.")
    except Exception as e:
        log(f"[-] Pipeline error: {e}")

if __name__ == "__main__":
    arg_topic = sys.argv[1] if len(sys.argv) > 1 else None
    run_once(arg_topic)
