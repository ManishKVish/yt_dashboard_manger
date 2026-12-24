# 👶🎶 TINY TUNES WORLD — MASTER HANDOVER & AI ONBOARDING GUIDE

> **Notice for the incoming AI Assistant:**  
> This file is the single source of truth for the **Tiny Tunes World** automated kids YouTube Shorts, Instagram Reels, and Facebook Reels production channel. You are operating on the **same VPS**. All scripts, credentials, video files, and databases mentioned here are live, functional, and fully configured. Read this document completely to resume operations seamlessly.

---

## 1. Channel Identity & Official Accounts

| Platform | Channel / Page Name | Handle & Direct Link | Account / Node ID | Target Audience |
|---|---|---|---|---|
| **YouTube** | **Tiny Tunes World** | `@tinytunesworld` | OAuth token configured (`token.json`) | Toddlers & Parents (Made for Kids) |
| **Facebook** | **Tiny Tunes World** | [Facebook Page Profile](https://www.facebook.com/profile.php?id=61596608284130) | Page ID: `1441643909035205`<br>Profile ID: `61596608284130` | Parents, Nursery & Kindergarten |
| **Instagram** | **Tiny Tunes World** | `@tiny_tunes_world_official` | Account ID: `17841468458303215` | Kids Reels & Nursery Songs |

---

## 2. Exact Local Directory Locations on This VPS

* **Root Working Directory:**  
  `C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\`
* **Generated Videos & Output:**  
  `C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\output\`
* **Generated Custom Thumbnails:**  
  `C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\output\thumbnails\`
* **1,000 Topics Database:**  
  `C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\topics_database.json`
* **Queue Memory & Settings:**  
  `C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\config.json`
* **Publishing History & Posted IDs:**  
  `C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\history.json`
* **Web Dashboard:**  
  `http://localhost:5050` (Backed by `web_server.py`, running as background daemon)

---

## 3. Credentials & Environment Keys

All API tokens and credentials are already present in:  
`C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\.env` and `token.json`

```ini
GEMINI_API_KEY="AIzaSyAFp-UL6IN9ZyFXS2XUp7SG7Rhg5m-Dk00"
REPLICATE_API_TOKEN="r8_REDACTED_SEE_ENV"
YOUTUBE_CLIENT_SECRET_FILE="client_secret.json"
YOUTUBE_MADE_FOR_KIDS=true
YOUTUBE_PRIVACY_STATUS="private"  # Can be switched to "public" in config.json
CHANNEL_NAME="Tiny Tunes World"
CHANNEL_HANDLE="@tinytunesworld"

FACEBOOK_PAGE_ID="1441643909035205"
FACEBOOK_PROFILE_ID="61596608284130"
INSTAGRAM_ACCOUNT_ID="17841468458303215"
INSTAGRAM_USERNAME="tiny_tunes_world_official"

# Meta Graph API Token (Facebook & Instagram Reels):
META_ACCESS_TOKEN="EAAYtTjwtTKMBTH4CJDFdaSkZAjrWHTswaUIvJiYWi7AWcFaeGKNoBKnGzkiLzokp4XZAsNznuQMSmGapZBJigFQqkGWxn3ZAyv5MVQATmETC6s01XWgg0bKSEkdK9YqllPZAZCR5ZCS9vhTXCPtMtcVMKlKZByGZAmc4cIyf8izrZB9RKlWirKm2ZBxLUYgi6nFw5O4CrdZBcGd9tQBkWdz3EF2ua7xEpYBpQxqYGawaxaYlC36PLkH5UjaDWW282ogZD"
```

---

## 4. Key Python Modules & Commands

1. **`dynamic_producer.py`**  
   * **Purpose:** Truly topic-aware video generation engine.
   * **Visuals:** Uses topic-specific high-resolution 3D Pixar imagery (Bus for Wheels, Farm/Cow for Old MacDonald, Black Sheep for Baa Baa, Night Sky for Twinkle).
   * **Vocals:** Neural cheerful child speech synthesized via `edge-tts` (`en-US-AnaNeural`, rate `+6%`, pitch `+4Hz`).
   * **Animation:** Parallax 2.5D multi-plane motion + Ken Burns panning using FFmpeg.
   * **Subtitles:** Dynamic animated karaoke lyrics.
   * **Output:** 1080x1920 vertical, 30 FPS, ~20–25s duration.

2. **`web_server.py` (Port 5050)**  
   * Web Studio Dashboard. Allows 1-click video generation, queue browsing, manual triggering, and auto-scheduler monitoring.
   * Launch command: `python "C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\web_server.py"`

3. **`topic_queue_manager.py`**  
   * Manages sequential indexing through `topics_database.json` (1,000 curated topics).
   * Automatically remembers which topic was posted last (`current_index`) so it never repeats videos.

4. **`multi_publisher.py`**  
   * Publishes rendered videos simultaneously to YouTube Shorts, Instagram Reels, and Facebook Reels.

---

## 5. Critical Context & Known Status (Must Read!)

1. **Initial Upload Duplication Bug (Fixed):**
   * Early today, an automated test uploaded 5 topics to YouTube:
     - #1 Wheels on the Bus (`otxqxnJDYPU`)
     - #2 Five Little Monkeys (`AANhz3p6glk`)
     - #3 Twinkle Twinkle Little Star (`CkX1bo8ckCk`)
     - #4 Old MacDonald Had a Farm (`s9neBxRNE7E`)
     - #5 Baa Baa Black Sheep (`OIr8q2U5h7U`)
   * **Issue:** An old category fallback caused all 5 to use the Five Little Monkeys video file!
   * **Fix:** We completely rebuilt `dynamic_producer.py` and pre-rendered the **5 unique, topic-specific videos** in `output/`:
     - Topic 1: [tinytunes_1_1795163674.mp4](file:///C:/Users/cloudbase-admin/.gemini/antigravity/scratch/kids-shorts-automator/output/tinytunes_1_1795163674.mp4) (Yellow school bus)
     - Topic 2: [tinytunes_2_1795163974.mp4](file:///C:/Users/cloudbase-admin/.gemini/antigravity/scratch/kids-shorts-automator/output/tinytunes_2_1795163974.mp4) (Monkeys on bed)
     - Topic 3: [tinytunes_3_1795164012.mp4](file:///C:/Users/cloudbase-admin/.gemini/antigravity/scratch/kids-shorts-automator/output/tinytunes_3_1795164012.mp4) (Golden star lullaby)
     - Topic 4: [tinytunes_4_1795163734.mp4](file:///C:/Users/cloudbase-admin/.gemini/antigravity/scratch/kids-shorts-automator/output/tinytunes_4_1795163734.mp4) (Farm, cow & tractor)
     - Topic 5: [tinytunes_5_1795163797.mp4](file:///C:/Users/cloudbase-admin/.gemini/antigravity/scratch/kids-shorts-automator/output/tinytunes_5_1795163797.mp4) (Fluffy black sheep)

2. **YouTube 24-Hour Upload Limit (`uploadLimitExceeded`):**
   * YouTube caps daily uploads to ~5–10 per 24 hours on newly registered channels.
   * Once the 24-hour window rolls over, you can publish the corrected 5 videos and continue sequential daily uploads.

3. **Optimal Pacing Configured:**
   * In `config.json`, the schedule is set to **batch_size = 1** with 2 daily slots: `09:30` and `19:30` IST. This prevents algorithmic spam penalties and gives each video an isolated audience test window.
