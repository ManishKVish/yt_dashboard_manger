from faster_whisper import WhisperModel
from pathlib import Path
import json

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
audio_file = BASE / "temp" / "minimax_sung_vehicles_full.mp3"

print("Loading Whisper model...")
model = WhisperModel("base", device="cpu", compute_type="int8")

print(f"Transcribing {audio_file.name} with word timestamps...")
segments, info = model.transcribe(str(audio_file), word_timestamps=True, language="en")

results = []
for segment in segments:
    print(f"[{segment.start:.2f}s -> {segment.end:.2f}s] {segment.text}")
    seg_dict = {
        "start": segment.start,
        "end": segment.end,
        "text": segment.text,
        "words": []
    }
    if segment.words:
        for word in segment.words:
            print(f"   ({word.start:.2f}s -> {word.end:.2f}s) {word.word}")
            seg_dict["words"].append({
                "word": word.word,
                "start": word.start,
                "end": word.end,
                "probability": word.probability
            })
    results.append(seg_dict)

out_json = BASE / "temp" / "whisper_word_timestamps.json"
with open(out_json, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print("Saved word timestamps to:", out_json)
