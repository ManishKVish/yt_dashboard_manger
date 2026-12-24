# 🎬 Tiny Tunes World — Shorts Automator

An automated, low-resource YouTube Shorts pipeline running on Windows VPS (3 GB RAM).
It finds trending kids rhymes & songs, uses Gemini AI to detect the single most engaging 30-45s musical hook, reformats horizontal videos into vertical 9:16 layout with bright yellow kids subtitles, and publishes automatically to **@tinytunesworld**.

---

## 🚀 Live First Upload
* **Video ID:** `j1b93iKbnFo`
* **Shorts URL:** https://youtube.com/shorts/j1b93iKbnFo
* **Status:** Uploaded as `private` (ready for preview in YouTube Studio)

---

## 📁 Key Files
* `pipeline.py`: Main processing pipeline (search ➡️ transcript ➡️ Gemini AI ➡️ 9:16 crop ➡️ subtitle burn ➡️ YouTube upload).
* `auto_runner.py`: Automation runner with built-in topic rotation for kids tunes.
* `token.json`: Saved permanent OAuth credentials (no login required anymore).
* `cookies.txt`: YouTube session cookies to bypass VPS datacenter IP blocks.
* `.env`: Configuration settings (Gemini API key, Privacy Status, COPPA flag).

---

## ⚙️ Configuration (`.env`)

```ini
# Change to "public" when you want new videos to go live immediately
YOUTUBE_PRIVACY_STATUS="private"

# Keep true for kids rhymes / COPPA compliance
YOUTUBE_MADE_FOR_KIDS=true
```

---

## 🛠️ Usage

### Run a single topic on demand:
```powershell
python auto_runner.py "wheels on the bus nursery rhyme"
```

### Run with automatic topic rotation:
```powershell
python auto_runner.py
```
