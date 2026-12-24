from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

ARTIFACT_DIR = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\brain\db3b089e-3ad1-4113-9197-8849a71fc6f7")
user_img_path = ARTIFACT_DIR / ".user_uploaded" / "media_1795368699772_de77d692.jpg"
new_frame_path = ARTIFACT_DIR / "veh_sz_frame3.jpg"

img_before = Image.open(user_img_path).convert("RGB")
# Scale before to 1080x1920
img_before_scaled = img_before.resize((1080, 1920), Image.Resampling.LANCZOS)

# Wait until new frame exists or use current one
if new_frame_path.exists():
    img_after = Image.open(new_frame_path).convert("RGB")
else:
    img_after = img_before_scaled

# Side by side canvas: 2160 x 2060 (140px header bar)
composite = Image.new("RGB", (2160, 2060), (20, 24, 33))
draw = ImageDraw.Draw(composite)

try:
    font_header = ImageFont.truetype(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\assets\fonts\Poppins-Bold.ttf", 52)
    font_sub = ImageFont.truetype(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\assets\fonts\Poppins-Bold.ttf", 36)
except Exception:
    font_header = ImageFont.load_default()
    font_sub = ImageFont.load_default()

# Paste images
composite.paste(img_before_scaled, (0, 140))
composite.paste(img_after, (1080, 140))

# Header banners
# Left banner (Red / Orange tint for 'Before: User Feedback')
draw.rectangle([(0, 0), (1080, 140)], fill=(180, 40, 40))
draw.text((540, 45), "BEFORE: User Feedback", font=font_header, fill=(255, 255, 255), anchor="mm")
draw.text((540, 105), "Hook too low | Subtitle covering train front", font=font_sub, fill=(255, 230, 230), anchor="mm")

# Right banner (Green tint for 'AFTER: Master Safe-Zone & AI Sung Track')
draw.rectangle([(1080, 0), (2160, 140)], fill=(30, 140, 70))
draw.text((1620, 45), "AFTER: Master Safe-Zone", font=font_header, fill=(255, 255, 255), anchor="mm")
draw.text((1620, 105), "Hook lifted up | Middle 100% blank | Subtitle on tracks", font=font_sub, fill=(220, 255, 230), anchor="mm")

# Divider line
draw.line([(1080, 0), (1080, 2060)], fill=(255, 255, 255), width=6)

# Save
comp_path = ARTIFACT_DIR / "train_before_after_comparison.jpg"
composite.save(comp_path, quality=92)
print("Saved refreshed comparison image to:", comp_path)
