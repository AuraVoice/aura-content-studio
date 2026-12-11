"""Stage 4: the narration mix in film time.

Lines back to back at voice.tempo (ffmpeg atempo, the owner's 0.88), 0.25 s apart, 0.5 s after a punch
line, then loudnorm. Writes assets/voice/voice.mp3 and assets/voice/lines.json (each line's film-time
start and end, and the film length = last line end + TAIL_S). From the Sindarov recipes/prepare.py.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from .common import StageError, load_episode, read_json, sha, timed, tool, write_json
from .voice import line_file

LEAD_S, GAP_S, PUNCH_GAP_S, TAIL_S = 0.2, 0.25, 0.5, 1.5
SR = 44100


def duration(path: Path) -> float:
    r = subprocess.run([tool("ffprobe", "mix"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        raise StageError(f"mix: ffprobe failed on {path.name}: {r.stderr.strip()}")
    return float(r.stdout.strip())


@timed
def run(vdir: Path):
    ep = load_episode(vdir)
    tempo = float(ep["voice"].get("tempo", 0.88))
    files = [line_file(vdir, ep, line) for line in ep["lines"]]
    missing = [f"line {n}" for n, f in enumerate(files, 1) if not f.exists()]
    if missing:
        raise StageError(f"mix: no audio for {', '.join(missing)}; run the voice stage")
    voice_dir = vdir / "assets" / "voice"
    key = sha([f.name for f in files], tempo, LEAD_S, GAP_S, PUNCH_GAP_S)
    record = read_json(voice_dir / "lines.json", default={})
    if record.get("key") == key and (voice_dir / "voice.mp3").exists():
        return {"status": "cached"}
    lines, t = [], LEAD_S
    for n, (f, line) in enumerate(zip(files, ep["lines"]), 1):
        length = duration(f) / tempo
        lines.append({"line": n, "start": round(t, 3), "end": round(t + length, 3), "file": f.name})
        t += length + (PUNCH_GAP_S if line.get("punch") else GAP_S)
    film = round(lines[-1]["end"] + TAIL_S, 2)
    cmd = [tool("ffmpeg", "mix"), "-y", "-v", "error"]
    for f in files:
        cmd += ["-i", str(f)]
    parts = [f"[{i}:a]atempo={tempo},aresample={SR},adelay={int(l['start'] * 1000)}:all=1[a{i}]"
             for i, l in enumerate(lines)]
    mixin = "".join(f"[a{i}]" for i in range(len(lines)))
    flt = (";".join(parts) + f";{mixin}amix=inputs={len(lines)}:normalize=0,apad,atrim=0:{film},"
           "loudnorm=I=-15:TP=-1.5:LRA=7[out]")
    cmd += ["-filter_complex", flt, "-map", "[out]", "-ac", "2", "-b:a", "192k", str(voice_dir / "voice.mp3")]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise StageError(f"mix: ffmpeg failed ({r.returncode}): {r.stderr.strip()[-400:]}")
    write_json(voice_dir / "lines.json", {"key": key, "tempo": tempo, "film_s": film, "lines": lines})
    return {"film_s": film}
