"""Stage 8: the music bed, synthesized here (no samples, no third-party audio, so the license is ours),
plus one quiet whoosh just before each cut, timed from the same word anchors as the shots.
Writes assets/music/bed.mp3 (gitignored like all music). Bed from the Sindarov recipes/prepare.py.
"""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

from .common import Clock, StageError, load_episode, read_json, timed, tool

SR = 44100


def env_exp(n: int, decay_s: float) -> np.ndarray:
    return np.exp(-np.arange(n) / (decay_s * SR))


def smooth(x: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(x, np.ones(k) / k, mode="same")


def add(buf: np.ndarray, t: float, sig: np.ndarray, gain: float) -> None:
    i = int(t * SR)
    if 0 <= i < len(buf):
        j = min(len(buf), i + len(sig))
        buf[i:j] += sig[: j - i] * gain


def whoosh(rng, dur=0.35):
    n = int(dur * SR); t = np.arange(n) / SR
    return smooth(rng.standard_normal(n), 30) * np.sin(np.pi * t / dur) ** 2 * 1.4


def bed(end: float, rng) -> np.ndarray:
    """A low pulse in A minor at 96 BPM: soft kick, closed hat, a pad and a bass note per bar (Am, F, C, G)."""
    n = int(end * SR)
    out = np.zeros(n)
    beat = 60 / 96
    bar = 4 * beat
    chords = [(220.0, 261.63, 329.63, 110.0), (174.61, 220.0, 261.63, 87.31),
              (196.0, 261.63, 329.63, 130.81), (196.0, 246.94, 293.66, 98.0)]
    nbar = int(bar * SR); tb = np.arange(nbar) / SR
    attack = np.minimum(1, tb / 0.6) * np.minimum(1, (bar - tb) / 0.4)
    k, t0 = 0, 0.0
    while t0 < end:
        a, b, c, bass = chords[k % 4]
        pad = sum(np.sin(2 * np.pi * f * tb) + 0.6 * np.sin(2 * np.pi * f * 1.003 * tb) for f in (a, b, c))
        add(out, t0, pad * attack * 0.05, 1.0)
        add(out, t0, np.sin(2 * np.pi * bass * tb) * attack * 0.16, 1.0)
        for q in range(4):
            kn = int(0.3 * SR); tk = np.arange(kn) / SR
            if q in (0, 2):
                kick = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-tk * 22) + 45) / SR) * env_exp(kn, 0.09)
                add(out, t0 + q * beat, kick, 0.34)
            hat = smooth(rng.standard_normal(int(0.04 * SR)), 2) * env_exp(int(0.04 * SR), 0.008)
            add(out, t0 + q * beat + beat / 2, hat, 0.05)
        t0 += bar
        k += 1
    fade = np.ones(n)
    fi, fo = int(1.0 * SR), int(2.5 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    return out * fade


@timed
def run(vdir: Path):
    ep = load_episode(vdir)
    end = read_json(vdir / "assets" / "voice" / "lines.json")["film_s"]
    clock = Clock(read_json(vdir / "assets" / "voice" / "words.json"))
    rng = np.random.default_rng(2026)
    mix = bed(end, rng)
    cuts = [clock.at(sh["at"], sh.get("offset", 0.0)) for sh in ep["shots"][1:]]
    for t in cuts:
        add(mix, t - 0.2, whoosh(rng), 0.16)
    mix = mix / max(1e-9, np.max(np.abs(mix))) * 0.89
    music = vdir / "assets" / "music"
    music.mkdir(parents=True, exist_ok=True)
    wav = music / "bed.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    r = subprocess.run([tool("ffmpeg", "audio"), "-y", "-v", "error", "-i", str(wav), "-ac", "2", "-b:a", "192k", str(music / "bed.mp3")],
                       capture_output=True, text=True)
    wav.unlink()
    if r.returncode:
        raise StageError(f"audio: ffmpeg failed ({r.returncode}): {r.stderr.strip()[-400:]}")
    return {"cuts": len(cuts)}
