import configparser
from pathlib import Path

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
cred_path = Path(r"C:\Users\cloudbase-admin\Desktop\algo\shared-credentials\private\credentials.txt")

config = configparser.ConfigParser()
config.read(cred_path, encoding="utf-8")
tg_token = config["TELEGRAM"].get("BOT_TOKEN", "").strip()
tg_chat_id = config["TELEGRAM"].get("CHAT_ID", "").strip()

print(f"Adding Telegram Token (len={len(tg_token)}) and Chat ID ({tg_chat_id})")

for target_file in [BASE / ".env", BASE / "channels" / "tinytunes" / ".env"]:
    if target_file.exists():
        lines = target_file.read_text(encoding="utf-8").splitlines()
        new_lines = [l for l in lines if not l.startswith("TELEGRAM_BOT_TOKEN") and not l.startswith("TELEGRAM_CHAT_ID")]
        new_lines.append(f'TELEGRAM_BOT_TOKEN="{tg_token}"')
        new_lines.append(f'TELEGRAM_CHAT_ID="{tg_chat_id}"')
        target_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        print(f"Updated: {target_file}")
