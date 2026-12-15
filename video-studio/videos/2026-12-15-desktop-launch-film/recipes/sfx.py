"""Sound design for the launch film, synthesized here (no samples, so the audio is ours).

Every sound sits on a cue the picture emits: recipes/cues.js reads window.__cues from
compositions/film.html into recipes/cues.json; this file turns each cue into a short sound and
writes assets/music/sfx.mp3 (gitignored like all music). index.html plays it under the song.
Rerun both after any timing change:  node recipes/cues.js <gsap.min.js>  then  python recipes/sfx.py
"""
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

VIDEO = Path(__file__).resolve().parent.parent
CUES = VIDEO / "recipes" / "cues.json"
OUT = VIDEO / "assets" / "music" / "sfx.mp3"
LENGTH = 43.0   # video.json duration_s
FILM = 39.0     # the end card starts here (index.html)
SR = 48000
rng = np.random.default_rng(20261215)


def tt(d):
    return np.arange(int(d * SR)) / SR


def env(d, a=0.002, decay=0.05):
    t = tt(d)
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / decay)


def lp(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same") if k > 1 else x


def hp(x, k):
    return x - lp(x, k)


def noise(d):
    return rng.standard_normal(int(d * SR))


def key():
    d = 0.05
    body = np.sin(2 * np.pi * rng.uniform(1700, 2300) * tt(d)) * env(d, 0.0005, 0.006)
    clack = hp(noise(d), 6) * env(d, 0.0003, 0.004)
    return (0.5 * body + clack) * rng.uniform(0.55, 1.0)


def click():
    d = 0.12
    t = tt(d)
    down = hp(noise(d), 4) * env(d, 0.0002, 0.003)
    up = np.zeros_like(down)
    j = int(0.055 * SR)
    up[j:] = (hp(noise(d), 4) * env(d, 0.0002, 0.0025))[: len(up) - j] * 0.6
    thump = np.sin(2 * np.pi * 180 * t) * env(d, 0.001, 0.015) * 0.6
    return down + up + thump


def tick(n=0):
    scale = [880.0, 987.77, 1108.73, 1318.51, 1479.98, 1760.0, 1975.53, 2217.46]
    d = 0.09
    f = scale[n % len(scale)]
    return (np.sin(2 * np.pi * f * tt(d)) + 0.3 * np.sin(4 * np.pi * f * tt(d))) * env(d, 0.001, 0.025)


def whoosh(d=0.8):
    n = int(d * SR)
    t = np.arange(n) / SR
    shape = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2.2
    x = noise(d)
    # a band that sweeps up, then down: three fixed filters crossfaded along the move
    lo, mid, hi = lp(x, 40), lp(x, 12) - lp(x, 40), hp(x, 6)
    p = t / d
    mix = lo * (1 - p) + mid * np.sin(np.pi * p) * 1.4 + hi * p * 0.5
    return mix * shape * 2.2


def hit():
    d = 1.4
    t = tt(d)
    f = 38 + 70 * np.exp(-t * 18)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(d, 0.002, 0.45)
    air = lp(noise(d), 3) * env(d, 0.001, 0.05) * 0.35
    return sub * 1.4 + air


def chime():
    d = 1.6
    t = tt(d)
    out = np.zeros_like(t)
    for f, g in ((1318.51, 1.0), (1975.53, 0.6), (2637.02, 0.25)):
        out += np.sin(2 * np.pi * f * t) * g
    return out * env(d, 0.003, 0.35) * 0.55


def tab():
    d = 0.18
    t = tt(d)
    f = 700 + 900 * (t / d)
    k = key()
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(d, 0.002, 0.05) * 0.6 + np.pad(k, (0, len(t) - len(k))) * 1.1


def sweep(d=0.5):
    t = tt(d)
    x = hp(noise(d), 3)
    shape = np.sin(np.pi * t / d) ** 1.5
    shimmer = np.sin(2 * np.pi * (1800 + 1600 * t / d) * t) * 0.25
    return (x * 0.35 + shimmer) * shape


def flip():
    return whoosh(0.3) * 0.8


def mic():
    d = 0.35
    t = tt(d)
    f = 440 + 440 * (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) * 0.4


def land():
    d = 0.6
    t = tt(d)
    out = sum(np.sin(2 * np.pi * f * t) * g for f, g in ((659.25, 1.0), (987.77, 0.5), (1318.51, 0.25)))
    return out * env(d, 0.002, 0.12) * 0.6


def ink(d=0.8):
    t = tt(d)
    x = lp(hp(noise(d), 3), 2)
    trem = 0.6 + 0.4 * np.sin(2 * np.pi * 14 * t)
    return x * trem * np.sin(np.pi * t / d) ** 0.5 * 0.35


def pad(d=1.6, chord=(440.0, 554.37, 659.25, 880.0)):
    t = tt(d)
    out = sum(np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 1.004 * t) for f in chord)
    shape = np.minimum(1, t / 0.25) * np.minimum(1, (d - t) / 0.8)
    return out * shape * 0.16


def room():
    d = 1.6
    t = tt(d)
    x = lp(noise(d), 60)
    return x * np.minimum(1, t / 0.2) * np.minimum(1, (d - t) / 0.6) * 2.0


def rise(d=1.3):
    t = tt(d)
    f = 120 + 900 * (t / d) ** 2
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3
    air = hp(noise(d), 4) * (t / d) ** 2 * 0.5
    return (tone + air) * (t / d) ** 1.5


GAIN = {"key": 0.10, "click": 0.42, "tick": 0.22, "whoosh": 0.34, "hit": 0.95, "chime": 0.5, "tab": 0.4, "sweep": 0.4,
        "flip": 0.4, "mic": 0.35, "land": 0.45, "ink": 0.5, "glow": 0.6, "room": 0.35, "rise": 0.55, "pad": 0.7}


def make(c):
    k = c["kind"]
    if k == "key": return key()
    if k == "click": return click()
    if k == "tick": return tick(c.get("n", 0))
    if k == "whoosh": return whoosh(max(0.4, c.get("dur", 0.8)))
    if k == "hit": return hit()
    if k == "chime": return chime()
    if k == "tab": return tab()
    if k == "sweep": return sweep(c.get("dur", 0.5))
    if k == "flip": return flip()
    if k == "mic": return mic()
    if k == "land": return land()
    if k == "ink": return ink(c.get("dur", 0.8))
    if k == "glow": return pad(1.6, (440.0, 554.37, 659.25))
    if k == "room": return room()
    if k == "rise": return rise(c.get("dur", 1.3))
    if k == "pad": return pad(c.get("dur", 3.5), (293.66, 440.0, 554.37, 659.25))
    sys.exit(f"sfx: unknown cue kind '{k}'")


def main():
    if not CUES.exists():
        sys.exit(f"sfx: {CUES} is missing; run node recipes/cues.js first")
    cues = json.loads(CUES.read_text(encoding="utf-8"))["cues"]
    # the end card (endcard.html): the icon lands, then the call to action
    cues += [{"kind": "pad", "t": FILM, "dur": 3.6}, {"kind": "chime", "t": FILM + 0.65}]
    # the Desktop task card snaps in with the cut
    cues += [{"kind": "tick", "t": 1.3, "n": 5}]
    out = np.zeros(int(LENGTH * SR) + SR)
    for c in cues:
        s = make(c) * GAIN[c["kind"]]
        i = int(c["t"] * SR)
        j = min(len(out), i + len(s))
        out[i:j] += s[: j - i]
    out = out[: int(LENGTH * SR)]
    out = np.tanh(out * 1.2) / np.tanh(1.2)
    out *= 0.9 / max(1e-9, np.max(np.abs(out)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wav = OUT.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes())
    ffmpeg = shutil.which("ffmpeg") or sys.exit("sfx: ffmpeg is not on PATH")
    r = subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(wav), "-ac", "2", "-af", "loudnorm=I=-18:TP=-2:LRA=11",
                        "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "256k", str(OUT)], capture_output=True, text=True)
    wav.unlink()
    if r.returncode:
        sys.exit(f"sfx: ffmpeg failed ({r.returncode}): {r.stderr.strip()[-400:]}")
    print(f"sfx: {OUT} ({len(cues)} cues, {LENGTH} s)")


if __name__ == "__main__":
    main()
