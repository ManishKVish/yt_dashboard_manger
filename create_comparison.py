from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ARTIFACT_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")
user_img_path = ARTIFACT_DIR / ".user_uploaded" / "media_1795368699772_de77d692.jpg"
new_frame_path = ARTIFACT_DIR / "veh_sz_frame3.jpg"

img_before = Image.open(user_img_path).convert("RGB")
img_after = Image.open(new_frame_path).convert("RGB")

# Target height: 1200px
h = 1200
w_before = int(img_before.width * (h / img_before.height))
w_after = int(img_after.width * (h / img_after.height))

img_before_res = img_before.resize((w_before, h), Image.Resampling.LANCZOS)
img_after_res = img_after.resize((w_after, h), Image.Resampling.LANCZOS)

# Create side-by-side canvas
pad = 30
header_h = 90
total_w = w_before + w_after + pad * 3
total_h = h + header_h + pad * 2

canvas = Image.new("RGB", (total_w, total_h), (25, 25, 30))
draw = ImageDraw.Draw(canvas)

# Paste images
x1 = pad
y = header_h + pad
canvas.paste(img_before_res, (x1, y))

x2 = x1 + w_before + pad
canvas.paste(img_after_res, (x2, y))

# Draw labels
try:
    font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 38)
    subfont = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 24)
except:
    font = ImageFont.load_default()
    subfont = font

# Headers
draw.text((x1 + 20, 25), "BEFORE (Your Feedback)", fill=(255, 90, 90), font=font)
draw.text((x1 + 20, 70), "Text blocking face & hook too low", fill=(200, 200, 200), font=subfont)

draw.text((x2 + 20, 25), "AFTER (Remastered Master)", fill=(80, 230, 120), font=font)
draw.text((x2 + 20, 70), "Middle 100% clear | Subtitles below | Word-by-word yellow glow", fill=(200, 200, 200), font=subfont)

out_comp = ARTIFACT_DIR / "train_before_after_comparison.jpg"
canvas.save(out_comp, quality=95)
print("Saved comparison:", out_comp.stat().st_size)
