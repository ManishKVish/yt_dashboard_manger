# -*- coding: utf-8 -*-
"""Replace the Instagram block in pipeline_engine.py with the recovery version."""

import shutil
from pathlib import Path

BASE = Path(r"C:\Users\cloudbase-admin\.gemini\antigravity\scratch\kids-shorts-automator")
SRC = BASE / "pipeline_engine.py"
BACKUP = BASE / "backups" / "ig_retry_20261211" / "pipeline_engine.py"

METHODS = '''    # ------------------------------------------------------------------
    # Instagram Reels: container upload with recovery
    # ------------------------------------------------------------------
    # A container that never encodes answers 9007 ("Media ID is not
    # available") on every publish call. Waiting longer does not fix it:
    # only a fresh container does. Each step has a time budget, and the
    # whole step has a total budget, so a stuck upload cannot hang a run.

    def _ig_seconds(self, name, default):
        """Read a seconds budget from .env, else the default."""
        raw = (getattr(self, "env", {}) or {}).get(name) or os.environ.get(name, "")
        try:
            value = int(float(str(raw).strip()))
        except (TypeError, ValueError):
            return default
        return value if value > 0 else default

    @staticmethod
    def _ig_err(resp):
        """(code, subcode, short text) for a Graph error body."""
        err = (resp or {}).get("error") if isinstance(resp, dict) else None
        err = err if isinstance(err, dict) else {}
        return err.get("code"), err.get("error_subcode"), _err_text(resp)

    @staticmethod
    def _ig_not_ready(code, subcode, text):
        """True while Meta says the container is not ready yet."""
        return code == 9007 or subcode == 2207027 or "not ready" in str(text).lower()

    def _ig_upload_container(self, video_path: Path, caption: str, thumb_offset_ms: int):
        """Start one container and put the file in it.

        Returns (container_id, None) when the file landed. Returns
        (container_id or None, reason) when this container is dead.
        """
        try:
            size = video_path.stat().st_size
        except OSError as e:
            return None, f"video file not readable: {e}"

        try:
            init_r = requests.post(
                f"https://graph.facebook.com/v21.0/{self.ig_account_id}/media",
                data={
                    "upload_type": "resumable",
                    "media_type": "REELS",
                    "caption": caption,
                    "thumb_offset": str(int(thumb_offset_ms)),
                    "share_to_feed": "true",
                    "access_token": self.meta_token
                }, timeout=30
            ).json()
        except Exception as e:
            return None, f"container start failed: {e}"

        cid = init_r.get("id")
        uri = init_r.get("uri")
        if not uri:
            return cid, _err_text(init_r) if init_r.get("error") else "container start gave no upload uri"

        # This upload used to be unchecked. When the file does not land, the
        # container never encodes and every publish call says 9007.
        try:
            with open(video_path, "rb") as f:
                up = requests.post(
                    uri, data=f,
                    headers={"Authorization": f"OAuth {self.meta_token}", "offset": "0",
                             "file_size": str(size), "Content-Type": "video/mp4"},
                    timeout=600
                )
        except Exception as e:
            return cid, f"file upload failed: {e}"

        if up.status_code != 200:
            return cid, f"file upload HTTP {up.status_code}: {str(up.text)[:120]}"
        body = {}
        try:
            body = up.json() or {}
        except Exception:
            pass
        if isinstance(body, dict) and body.get("success") is False:
            return cid, f"file upload refused: {str(up.text)[:120]}"
        print(f"    \u2705 Instagram container {cid}: file uploaded ({size / 1e6:.1f} MB)")
        return cid, None

    def _ig_wait_ready(self, cid: str, deadline: float):
        """Poll status_code until FINISHED. Returns (ok, reason)."""
        started = time.time()
        poll = 3
        last = None
        while time.time() < deadline:
            time.sleep(max(1, min(poll, deadline - time.time())))
            try:
                st = requests.get(
                    f"https://graph.facebook.com/v21.0/{cid}",
                    params={"fields": "status_code,status", "access_token": self.meta_token},
                    timeout=30
                ).json()
            except Exception as e:
                print(f"    \u26a0\ufe0f Instagram status check failed: {e}")
                continue
            code = st.get("status_code")
            if code != last:
                print(f"    \u23f3 Instagram container {cid}: {code or _err_text(st)}"
                      f" after {int(time.time() - started)}s")
                last = code
            if code == "FINISHED":
                return True, ""
            if code == "ERROR":
                return False, _err_text(st) or "processing error"
            poll = min(poll * 2, 15)
        return False, f"not encoded after {int(time.time() - started)}s"

    def _ig_publish(self, cid: str, deadline: float):
        """Ask media_publish for an id.

        Returns (post_id, reason, safe_to_rebuild). Only a clean "not ready"
        answer allows a rebuild, because a lost answer may have published.
        """
        wait = 2
        reason = "no answer"
        while True:
            try:
                pub_r = requests.post(
                    f"https://graph.facebook.com/v21.0/{self.ig_account_id}/media_publish",
                    data={"creation_id": cid, "access_token": self.meta_token}, timeout=30
                ).json()
            except Exception as e:
                # A lost answer may still have published, so a new container
                # could post the Reel twice. Stop instead.
                return None, f"publish call failed: {e}", False
            post_id = pub_r.get("id")
            if post_id:
                return post_id, "", False
            code, subcode, text = self._ig_err(pub_r)
            reason = text or str(pub_r)
            if not self._ig_not_ready(code, subcode, text):
                return None, reason, False
            if time.time() + wait >= deadline:
                return None, reason, True
            print(f"    \u23f3 Instagram container {cid} not ready ({code}), retry in {wait}s")
            time.sleep(wait)
            wait = min(wait * 2, 20)

    def _publish_instagram_reel(self, video_path: Path, caption: str, thumb_offset_ms: int):
        """Upload and publish one Reel, with a fresh container after a stuck one.

        Returns {"id": post_id} on success. On failure returns None and sets
        last_errors["instagram"]. A new container is built only after a clean
        9007 answer, so a Reel that already published is never posted twice.
        """
        if not hasattr(self, "last_errors") or self.last_errors is None:
            self.last_errors = {}
        total = self._ig_seconds("IG_TOTAL_BUDGET", 900)
        ready_budget = self._ig_seconds("IG_READY_BUDGET", 300)
        publish_budget = self._ig_seconds("IG_PUBLISH_BUDGET", 150)
        tries = max(1, min(self._ig_seconds("IG_CONTAINERS", 2), 3))
        deadline = time.time() + total
        reason = "not started"

        for attempt in range(1, tries + 1):
            if time.time() >= deadline:
                reason = f"time budget of {total}s used up"
                break
            cid, bad = self._ig_upload_container(video_path, caption, thumb_offset_ms)
            if not cid:
                reason = bad or "container start failed"
                print(f"    \u26a0\ufe0f Instagram attempt {attempt}/{tries}: {reason}")
                continue
            if not bad:
                ok, why = self._ig_wait_ready(cid, min(time.time() + ready_budget, deadline))
                if not ok:
                    bad = why
            if bad:
                reason = bad
                print(f"    \u26a0\ufe0f Instagram container {cid} is dead: {bad}")
            else:
                post_id, why, rebuild = self._ig_publish(
                    cid, min(time.time() + publish_budget, deadline))
                if post_id:
                    return {"id": post_id}
                reason = why
                print(f"    \u26a0\ufe0f Instagram publish failed: {why}")
                if not rebuild:
                    break
            if attempt < tries and time.time() < deadline:
                print(f"    \U0001f501 Instagram: fresh container {attempt + 1}/{tries}")

        self.last_errors["instagram"] = reason
        print(f"    \u2717 Instagram Reel not published: {reason}")
        return None

'''

BLOCK = '''        # 3. Instagram Reels
        if platforms.get("instagram", True):
            print(f"\\n  \U0001f4e4 [3/3] Uploading to Instagram Reels...")
            try:
                ig = self._publish_instagram_reel(
                    Path(upload_video_path), ig_cap_final, thumb_offset_ms)
                if ig:
                    results["instagram"] = ig
                    print(f"    \u2705 Instagram Reel Published: ID {ig['id']}")
            except Exception as e:
                print(f"    \u2717 Instagram upload failed: {e}")
                self.last_errors["instagram"] = _err_text(e)
        else:
            print("  \u23ed\ufe0f Instagram skipped per platform setting.")
'''

text = SRC.read_text(encoding="utf-8")

anchor = "    def publish_photo(self, photo_path: Path"
assert text.count(anchor) == 1, "publish_photo anchor missing or repeated"
assert "_publish_instagram_reel" not in text, "methods already inserted"

start = text.find("        # 3. Instagram Reels\n")
assert start != -1, "Instagram block start not found"
end_marker = '            print("  \u23ed\ufe0f Instagram skipped per platform setting.")\n'
end = text.find(end_marker, start)
assert end != -1, "Instagram block end not found"
end += len(end_marker)

old_block = text[start:end]
assert "/media_publish" in old_block and "45" in old_block, "unexpected Instagram block"

BACKUP.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(SRC, BACKUP)

text = text[:start] + BLOCK + text[end:]
anchor_pos = text.find(anchor)
text = text[:anchor_pos] + METHODS + text[anchor_pos:]

SRC.write_text(text, encoding="utf-8")
print("backup:", BACKUP)
print("old block lines:", old_block.count("\n"), "-> new:", BLOCK.count("\n"))
print("methods inserted:", text.count("def _publish_instagram_reel(") == 1)
