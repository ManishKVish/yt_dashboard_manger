import os
import sys
import json
import base64
import sqlite3
import subprocess
import ctypes
from ctypes import wintypes
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

class DATA_BLOB(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]

def dpapi_decrypt(encrypted_bytes):
    blob_in = DATA_BLOB(len(encrypted_bytes), ctypes.create_string_buffer(encrypted_bytes))
    blob_out = DATA_BLOB()
    if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
        data = ctypes.string_at(blob_out.pbData, blob_out.cbData)
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)
        return data
    raise RuntimeError("DPAPI decryption failed")

def export_live_chrome_cookies(output_path: Path):
    temp_dir = output_path.parent / "temp"
    temp_dir.mkdir(exist_ok=True)
    temp_db = temp_dir / "Cookies_live.db"

    # Step 1: Use VSS to snapshot locked Chrome cookies safely
    vss_proc = subprocess.run(["vssadmin", "create", "shadow", "/for=C:"], capture_output=True, text=True)
    shadow_vol = None
    for line in vss_proc.stdout.splitlines():
        if "GLOBALROOT" in line:
            shadow_vol = line.strip().split()[-1]
            break

    if shadow_vol:
        if not shadow_vol.startswith("\\\\?\\"):
            shadow_vol = "\\\\?\\" + shadow_vol
        chrome_cookies_vss = f"{shadow_vol}\\Users\\cloudbase-admin\\AppData\\Local\\Google\\Chrome\\User Data\\Default\\Network\\Cookies"
        subprocess.run(["cmd", "/c", "copy", chrome_cookies_vss, str(temp_db)], capture_output=True)
        # Clean up shadow copy
        subprocess.run(["vssadmin", "delete", "shadows", "/for=C:", "/all", "/quiet"], capture_output=True)
    else:
        # Fallback copy
        import shutil
        src = Path(r"C:\Users\cloudbase-admin\AppData\Local\Google\Chrome\User Data\Default\Network\Cookies")
        shutil.copyfile(src, temp_db)

    # Step 2: Get Chrome AES Key
    local_state_path = Path(r"C:\Users\cloudbase-admin\AppData\Local\Google\Chrome\User Data\Local State")
    local_state = json.loads(local_state_path.read_text(encoding="utf-8"))
    enc_key = base64.b64decode(local_state["os_crypt"]["encrypted_key"])[5:]
    aes_key = dpapi_decrypt(enc_key)
    aesgcm = AESGCM(aes_key)

    # Step 3: Read SQLite cookies
    conn = sqlite3.connect(str(temp_db))
    cursor = conn.cursor()
    cursor.execute("SELECT host_key, name, path, is_secure, expires_utc, encrypted_value FROM cookies WHERE host_key LIKE '%youtube%' OR host_key LIKE '%google.com'")
    rows = cursor.fetchall()
    conn.close()

    try:
        temp_db.unlink()
    except Exception:
        pass

    cookies_lines = [
        "# Netscape HTTP Cookie File",
        "# https://curl.se/docs/http-cookies.html",
        "# Exported automatically from Chrome\n"
    ]

    for host, name, path, is_sec, expires, enc_val in rows:
        try:
            if enc_val.startswith(b"v10") or enc_val.startswith(b"v11"):
                iv = enc_val[3:15]
                payload = enc_val[15:]
                decrypted = aesgcm.decrypt(iv, payload, None).decode("utf-8", errors="ignore")
            else:
                decrypted = dpapi_decrypt(enc_val).decode("utf-8", errors="ignore")

            # Convert Chrome microsecond timestamp (since 1601) to Unix epoch (since 1970)
            exp_sec = max(int(expires / 1000000 - 11644473600), 2147483647) if expires else 2147483647
            is_sec_str = "TRUE" if is_sec else "FALSE"
            include_sub = "TRUE" if host.startswith(".") else "FALSE"
            cookies_lines.append(f"{host}\t{include_sub}\t{path}\t{is_sec_str}\t{exp_sec}\t{name}\t{decrypted}")
        except Exception:
            pass

    output_path.write_text("\n".join(cookies_lines) + "\n", encoding="utf-8")
    print(f"[+] Fresh cookies.txt generated with {len(cookies_lines)} cookies!")
    return len(cookies_lines)

if __name__ == "__main__":
    out = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator\cookies.txt")
    export_live_chrome_cookies(out)
