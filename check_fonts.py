from pathlib import Path
from fontTools.ttLib import TTFont

font_dir = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\assets\fonts")
for font_file in font_dir.glob("*.ttf"):
    try:
        f = TTFont(str(font_file))
        names = {}
        for r in f['name'].names:
            if r.nameID in (1, 2, 4, 16, 17):
                names[r.nameID] = r.toUnicode()
        print(f"{font_file.name}: {names}")
    except Exception as e:
        print(f"{font_file.name}: error {e}")
