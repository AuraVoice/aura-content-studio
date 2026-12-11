"""Render the narration: one Fish Audio MP3 per line of recipes/script.json, into assets/voice/line-N.mp3.

Needs FISH_API_KEY in the environment. Writes assets/voice/lines.json (text, duration) for the record.
Run:  python recipes/voice.py            (all lines)
      python recipes/voice.py 6 7 9      (only these lines)
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

VDIR = Path(__file__).resolve().parent.parent
SCRIPT = json.loads((VDIR / "recipes" / "script.json").read_text(encoding="utf-8"))
OUT = VDIR / "assets" / "voice"
API = "https://api.fish.audio/v1/tts"


def duration_s(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"voice: ffprobe failed on {path.name}: {r.stderr.strip()}")
    return round(float(r.stdout.strip()), 2)


def render(key: str, line: dict) -> None:
    v = SCRIPT["voice"]
    body = json.dumps({"text": line.get("tts", line["text"]), "reference_id": v["reference_id"],
                       "format": "mp3", "prosody": {"speed": v["speed"]}}).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "model": v["model"]})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            audio = r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"voice: Fish HTTP {e.code} on line {line['line']}: {e.read()[:300].decode(errors='replace')}")
    (OUT / f"line-{line['line']}.mp3").write_bytes(audio)


def main() -> None:
    key = os.environ.get("FISH_API_KEY")
    if not key:
        raise SystemExit("voice: FISH_API_KEY is not set")
    only = {int(a) for a in sys.argv[1:]}
    OUT.mkdir(parents=True, exist_ok=True)
    for line in SCRIPT["lines"]:
        if not only or line["line"] in only:
            render(key, line)
            print(f"voice: line {line['line']} done")
    record = {"voice": f"Fish '{SCRIPT['voice']['name']}' {SCRIPT['voice']['reference_id']}",
              "model": SCRIPT["voice"]["model"], "speed": SCRIPT["voice"]["speed"],
              "lines": [{"line": l["line"], "text": l["text"], "duration_s": duration_s(OUT / f"line-{l['line']}.mp3")}
                        for l in SCRIPT["lines"]]}
    (OUT / "lines.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print("voice: wrote lines.json")


if __name__ == "__main__":
    main()
