# How to Add a New Channel to AI Auto-Studio

Adding a 2nd, 3rd, or 10th channel is simple:

### Step 1: Duplicate this folder
Copy the `_template` folder and rename it to your new channel name (e.g. `animals_facts` or `bedtime_stories` or `gaming_clips`).

### Step 2: Set up your Channel `.env`
Create or edit `.env` in your new channel folder with that channel's credentials:
```env
# Replicate API (same key can be used across all channels)
REPLICATE_API_TOKEN="r8_..."

# Channel Socials
CHANNEL_NAME="My Second Channel"
CHANNEL_HANDLE="@mysecondchannel"

# YouTube OAuth (copy client_secret.json and token.json into this folder)
YOUTUBE_CLIENT_SECRET_FILE="client_secret.json"
YOUTUBE_MADE_FOR_KIDS=true
YOUTUBE_PRIVACY_STATUS="public"

# Facebook & Instagram
FACEBOOK_PAGE_ID="YOUR_PAGE_ID"
INSTAGRAM_ACCOUNT_ID="YOUR_IG_ID"
META_ACCESS_TOKEN="YOUR_META_TOKEN"
```

### Step 3: Add your Channel Logo & Topics
- Place your channel's watermark logo as `logo.jpg` in this folder.
- Fill `topics_catalog.json` with the video ideas and lyrics for this channel.

### Step 4: Run
Start `START_STUDIO.bat` and select `[4] Switch Channel` — select your new channel, and the studio will produce and post for it!
