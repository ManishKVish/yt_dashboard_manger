import yt_dlp

queries = [
    ("vehicles", "vehicle song for kids nursery rhyme creative commons"),
    ("vehicles_wheels", "wheels on the bus song kids creative commons"),
    ("fruits", "apples and bananas song kids creative commons"),
    ("fruits_names", "fruit song for children nursery rhyme creative commons"),
    ("numbers", "numbers song for children 1 to 5 counting nursery rhyme creative commons")
]

ydl = yt_dlp.YoutubeDL({'quiet': True, 'extract_flat': True})
for cat, q in queries:
    print(f"\n=== Query: {cat} ({q}) ===")
    try:
        res = ydl.extract_info(f"ytsearch5:{q}", download=False)
        for e in res.get('entries', []):
            dur = e.get('duration') or 0
            print(f"  {e.get('id')} | {dur}s | {e.get('title')}")
    except Exception as err:
        print("Error:", err)
