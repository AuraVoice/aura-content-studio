"""Stage 3: one Fish Audio MP3 per script line, cached by what was sent.

assets/voice/line-<hash>.mp3, where the hash covers (tts text, voice, model, speed): an unchanged line is
never sent again. Generalised from videos/2026-12-11-sindarov-visual/recipes/voice.py.
"""
from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

from .common import StageError, load_episode, need_key, sha, timed

API = "https://api.fish.audio/v1/tts"


def line_file(vdir: Path, ep: dict, line: dict) -> Path:
    v = ep["voice"]
    h = sha(line.get("tts", line["text"]), v["reference_id"], v["model"], v["speed"])
    return vdir / "assets" / "voice" / f"line-{h}.mp3"


def fetch(key: str, ep: dict, line: dict, n: int) -> bytes:
    v = ep["voice"]
    body = json.dumps({"text": line.get("tts", line["text"]), "reference_id": v["reference_id"],
                       "format": "mp3", "prosody": {"speed": v["speed"]}}).encode()
    for attempt in range(3):  # retry 429 and 5xx only, with backoff and jitter
        req = urllib.request.Request(API, data=body, method="POST", headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json", "model": v["model"]})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            detail = e.read()[:300].decode(errors="replace")
            if e.code == 429 or e.code >= 500:
                if attempt < 2:
                    time.sleep(2 ** attempt * 2 + random.random())
                    continue
            raise StageError(f"voice: Fish HTTP {e.code} on line {n}: {detail}")
        except (urllib.error.URLError, TimeoutError) as e:  # connection error or read timeout: transient
            if attempt < 2:
                time.sleep(2 ** attempt * 2 + random.random())
                continue
            raise StageError(f"voice: Fish unreachable on line {n}: {getattr(e, 'reason', e)}")
    raise StageError(f"voice: Fish kept failing on line {n}")


@timed
def run(vdir: Path):
    ep = load_episode(vdir)
    (vdir / "assets" / "voice").mkdir(parents=True, exist_ok=True)
    todo = [(n, line) for n, line in enumerate(ep["lines"], 1) if not line_file(vdir, ep, line).exists()]
    if not todo:
        return {"status": "cached", "fish_chars": 0}
    key = need_key("FISH_API_KEY", "voice")
    chars, sent = 0, 0
    try:
        for n, line in todo:
            chars += len(line.get("tts", line["text"]))  # counted when sent: Fish may bill a failed reply
            audio = fetch(key, ep, line, n)
            if len(audio) < 1000:
                raise StageError(f"voice: Fish returned {len(audio)} bytes for line {n}")
            line_file(vdir, ep, line).write_bytes(audio)
            sent += 1
            print(f"voice: line {n} done")
    except Exception as e:  # noqa: BLE001 - re-raised with what was spent, so the failed row counts it
        msg = str(e) if isinstance(e, StageError) else f"voice: {type(e).__name__}: {e}"
        raise StageError(msg, units={"fish_chars": chars, "lines": sent}) from e
    return {"fish_chars": chars, "lines": sent}
