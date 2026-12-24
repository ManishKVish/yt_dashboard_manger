import os, sys, time, requests, subprocess
from pathlib import Path

BASE_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
sys.path.insert(0, str(BASE_DIR))

# Load env
env = {}
for line in (BASE_DIR / ".env").read_text().splitlines():
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"')

token  = env["META_ACCESS_TOKEN"]
ig_id  = env["INSTAGRAM_ACCOUNT_ID"].strip('"')
fb_id  = env["FACEBOOK_PAGE_ID"].strip('"')

# The same Meta stop as the hub and the autopilot, on the exact token used below.
from preflight import require_meta_or_exit
require_meta_or_exit(where="publish_all_approved", token=token)

# Verify token first
r = requests.get("https://graph.facebook.com/v21.0/me", params={"access_token": token, "fields": "id,name"})
print("Token check:", r.status_code, r.json())
if r.status_code != 200:
    raise RuntimeError("Token invalid! Cannot publish.")

# Get Page access token (needed for FB page posting)
page_r = requests.get(
    f"https://graph.facebook.com/v21.0/{fb_id}",
    params={"access_token": token, "fields": "access_token,name"}
)
page_data = page_r.json()
page_token = page_data.get("access_token", token)
print(f"Page: {page_data.get('name')} | Page token length: {len(page_token)}")

OUTPUT_DIR = BASE_DIR / "output"

# Videos to publish: (filename, ig_caption, fb_description, yt_title)
PUBLISH_QUEUE = [
    {
        "file": "PREVIEW_ONLY_vehicles_safe_zone_master.mp4",
        "caption": (
            "🚒 LEARN VEHICLE NAMES! 🚔🚂✈️\n\n"
            "Fire truck, police car, steam train & airplane — sing along with Tiny Tunes World! 🎵\n\n"
            "Perfect for toddlers learning vehicle names! Does your little one have a favourite? 👇\n\n"
            "#TinyTunesWorld #VehicleNames #LearnVehicles #KidsSongs #NurseryRhymes #ToddlerLearning "
            "#EducationalKids #KidsCartoon #BabyLearning #Shorts #Reels #KidsReels"
        ),
        "yt_title": "Learn Vehicle Names! 🚒🚔🚂✈️ | AI Kids Song | Tiny Tunes World",
        "yt_desc": (
            "Learn vehicle names with Tiny Tunes World! 🚒 Fire Truck, 🚔 Police Car, 🚂 Steam Train, ✈️ Airplane!\n\n"
            "Perfect for toddlers & preschoolers. Sing along with our catchy AI-generated song!\n\n"
            "📌 Subscribe for new educational songs every week!\n\n"
            "#TinyTunesWorld #VehicleNames #LearnVehicles #KidsSongs #ToddlerLearning #Shorts"
        ),
        "yt_tags": ["vehicle names", "learn vehicles", "kids songs", "nursery rhymes", "toddler learning", "Tiny Tunes World", "fire truck", "police car", "steam train", "airplane"],
    },
    {
        "file": "PREVIEW_ONLY_abc_phonics_safe_zone_master.mp4",
        "caption": (
            "🔤 ABC PHONICS SONG for Kids! 🌟\n\n"
            "A for Apple, B for Ball, C for Cat — learn the alphabet with Tiny Tunes World! 🎵\n\n"
            "Fun phonics for toddlers & preschoolers!\n\n"
            "#TinyTunesWorld #ABCSong #PhonicsForKids #AlphabetSong #KidsSongs #NurseryRhymes "
            "#ToddlerLearning #KidsReels #Shorts"
        ),
        "yt_title": "ABC Phonics Song for Kids! 🔤🌟 | A for Apple | Tiny Tunes World",
        "yt_desc": "Learn the ABC alphabet with fun phonics! A for Apple, B for Ball, C for Cat... Perfect for toddlers!\n\n#TinyTunesWorld #ABCSong #PhonicsForKids #Shorts",
        "yt_tags": ["ABC song", "phonics for kids", "alphabet song", "nursery rhymes", "toddler learning", "Tiny Tunes World"],
    },
    {
        "file": "PREVIEW_ONLY_fruits_safe_zone_master.mp4",
        "caption": (
            "🍌 LEARN FRUIT NAMES with Tiny Tunes World! 🍊🍓🍉\n\n"
            "Banana, Orange, Strawberry, Watermelon — can your little one name them all? 🎵\n\n"
            "#TinyTunesWorld #FruitNames #LearnFruits #KidsSongs #ToddlerLearning "
            "#EducationalKids #Shorts #KidsReels #Reels"
        ),
        "yt_title": "Learn Fruit Names! 🍌🍊🍓🍉 | Kids Educational Song | Tiny Tunes World",
        "yt_desc": "Learn fruit names with Tiny Tunes World! Banana, Orange, Strawberry, Watermelon & more!\n\n#TinyTunesWorld #FruitNames #LearnFruits #KidsSongs #Shorts",
        "yt_tags": ["fruit names", "learn fruits", "kids songs", "nursery rhymes", "toddler learning", "Tiny Tunes World"],
    },
    {
        "file": "PREVIEW_ONLY_numbers_safe_zone_master.mp4",
        "caption": (
            "🔢 COUNT 1 to 5 with Tiny Tunes World! 🦕🎈\n\n"
            "One, two, three, four, five — count along with cute 3D characters! 🎵\n\n"
            "#TinyTunesWorld #NumbersSong #Counting #LearnNumbers #KidsSongs #NurseryRhymes "
            "#ToddlerLearning #KidsReels #Shorts"
        ),
        "yt_title": "Count 1 to 5 Song for Kids! 🔢🦕 | Fun Number Learning | Tiny Tunes World",
        "yt_desc": "Count 1 to 5 with Tiny Tunes World! One, two, three, four, five with cute baby dinos & friends!\n\n#TinyTunesWorld #NumbersSong #Counting #KidsSongs #Shorts",
        "yt_tags": ["numbers song", "counting 1 to 5", "kids songs", "nursery rhymes", "toddler learning", "Tiny Tunes World"],
    },
]

def upload_to_instagram(video_path, caption):
    """Upload video as Reel to Instagram using resumable upload."""
    file_size = os.path.getsize(video_path)
    print(f"  → IG: Initiating upload for {Path(video_path).name} ({file_size/1024/1024:.1f} MB)...")
    
    init_r = requests.post(
        f"https://graph.facebook.com/v21.0/{ig_id}/media",
        data={
            "upload_type": "resumable",
            "media_type": "REELS",
            "caption": caption,
            "share_to_feed": "true",
            "access_token": token
        }, timeout=30
    ).json()
    
    cid = init_r.get("id")
    uri = init_r.get("uri")
    if not uri:
        print(f"  ✗ IG init failed: {init_r}")
        return None
    
    print(f"  → IG: Uploading bytes to URI...")
    with open(video_path, "rb") as f:
        up_r = requests.post(
            uri, data=f,
            headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(file_size), "Content-Type": "video/mp4"},
            timeout=180
        )
    print(f"  → IG: Upload response: {up_r.status_code}")
    
    # Poll for processing
    for attempt in range(20):
        time.sleep(6)
        st = requests.get(
            f"https://graph.facebook.com/v21.0/{cid}",
            params={"fields": "status_code", "access_token": token}, timeout=15
        ).json()
        status = st.get("status_code", "UNKNOWN")
        print(f"  → IG: Processing [{attempt+1}/20]: {status}")
        if status == "FINISHED":
            break
        if status == "ERROR":
            print(f"  ✗ IG processing error: {st}")
            return None
    
    pub_r = requests.post(
        f"https://graph.facebook.com/v21.0/{ig_id}/media_publish",
        data={"creation_id": cid, "access_token": token}, timeout=30
    ).json()
    
    post_id = pub_r.get("id")
    if post_id:
        print(f"  ✅ IG Published! Post ID: {post_id}")
    else:
        print(f"  ✗ IG publish failed: {pub_r}")
    return post_id

def upload_to_facebook(video_path, description):
    """Upload video as Reel to Facebook Page."""
    file_size = os.path.getsize(video_path)
    print(f"  → FB: Initiating upload for {Path(video_path).name}...")
    
    init_r = requests.post(
        f"https://graph.facebook.com/v21.0/{fb_id}/video_reels",
        data={"upload_phase": "start", "access_token": page_token}, timeout=30
    ).json()
    
    vid_id = init_r.get("video_id")
    upload_url = init_r.get("upload_url")
    if not upload_url:
        print(f"  ✗ FB init failed: {init_r}")
        return None
    
    print(f"  → FB: Uploading bytes...")
    with open(video_path, "rb") as f:
        up_r = requests.post(
            upload_url, data=f,
            headers={"Authorization": f"OAuth {page_token}", "offset": "0", "file_size": str(file_size), "Content-Type": "video/mp4"},
            timeout=180
        )
    print(f"  → FB: Upload response: {up_r.status_code}")
    
    # Publish
    time.sleep(5)
    pub_r = requests.post(
        f"https://graph.facebook.com/v21.0/{fb_id}/video_reels",
        data={
            "upload_phase": "finish",
            "video_id": vid_id,
            "video_state": "PUBLISHED",
            "description": description,
            "access_token": page_token
        }, timeout=30
    ).json()
    
    if pub_r.get("success"):
        print(f"  ✅ FB Published! Video ID: {vid_id}")
        return vid_id
    else:
        print(f"  ✗ FB publish failed: {pub_r}")
        return None

# === MAIN PUBLISH LOOP ===
results = []
for item in PUBLISH_QUEUE:
    video_file = OUTPUT_DIR / item["file"]
    if not video_file.exists():
        print(f"\n⚠️  Skipping (file not found): {item['file']}")
        continue
    
    print(f"\n{'='*60}")
    print(f"📤 Publishing: {item['file']}")
    print(f"{'='*60}")
    
    ig_id_result = upload_to_instagram(str(video_file), item["caption"])
    time.sleep(10)
    fb_id_result = upload_to_facebook(str(video_file), item["caption"])
    
    results.append({
        "file": item["file"],
        "ig": ig_id_result,
        "fb": fb_id_result,
    })
    
    # Throttle between videos
    print(f"  ⏳ Waiting 30s before next video...")
    time.sleep(30)

print("\n\n" + "="*60)
print("PUBLISH SUMMARY")
print("="*60)
for r in results:
    ig_ok = "✅" if r["ig"] else "✗"
    fb_ok = "✅" if r["fb"] else "✗"
    print(f"{ig_ok} IG | {fb_ok} FB | {r['file']}")
