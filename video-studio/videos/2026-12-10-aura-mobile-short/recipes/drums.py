"""Synthesize this short's drum track in code: no samples, no third-party audio, so it is ours to use.

A swung boom-bap groove (kick, snare, hats) at 100 BPM, plus accents on the film's own moments:
a pop when each real UI piece opens into a gap, a soft crash at each beat change, a whoosh into the
card opening out, and a big kick + crash + sub hit on the end card. The groove stops there and the
hit rings out, so the loop back to frame 0 is clean.

Writes assets/music/drums.mp3 (gitignored like all music; rebuilt by `studio.py prepare`).
Times below are the scene's timeline (compositions/rebus.html); keep the two in step.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

VIDEO = Path(__file__).resolve().parent.parent
OUT = VIDEO / "assets" / "music" / "drums.mp3"
FFMPEG = shutil.which("ffmpeg") or sys.exit("ffmpeg is not on PATH (winget install ffmpeg)")

SR = 44100
LENGTH = 13.0
BPM = 100
STEP = 60 / BPM / 4            # one 16th note
SWING = 0.58                   # off 16ths pushed late, the boom-bap feel
GROOVE_END = 10.2              # the end card lands here

BEAT_STARTS = [2.35, 4.60, 8.05]           # beats 2, 3, 4 come in
POPS = [0.43, 2.73, 5.10, 9.03]            # icon, call button, card, Memory switch (chip pop moments)
WHOOSH_TO = 6.5                            # the card starts opening out
rng = np.random.default_rng(7)             # fixed seed: the track is identical every run


def env(n, decay):
    return np.exp(-np.arange(n) / (decay * SR))


def band(x, lo=None, hi=None, order=2):
    if lo and hi:
        sos = butter(order, [lo, hi], "bandpass", fs=SR, output="sos")
    elif lo:
        sos = butter(order, lo, "highpass", fs=SR, output="sos")
    else:
        sos = butter(order, hi, "lowpass", fs=SR, output="sos")
    return sosfilt(sos, x)


def kick(dur=0.45, f0=140, f1=45):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.035)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.16)
    click = band(rng.standard_normal(n), lo=2000) * env(n, 0.004) * 0.3
    return body + click


def snare(dur=0.3):
    n = int(dur * SR)
    t = np.arange(n) / SR
    noise = band(rng.standard_normal(n), 1500, 9000) * env(n, 0.07)
    tone = np.sin(2 * np.pi * 185 * t) * env(n, 0.04) * 0.6
    return noise * 0.8 + tone


def hat(dur=0.06, decay=0.012):
    n = int(dur * SR)
    return band(rng.standard_normal(n), lo=7000) * env(n, decay)


def crash(dur=2.2, decay=0.7):
    n = int(dur * SR)
    return band(rng.standard_normal(n), lo=4000) * env(n, decay) * (1 - env(n, 0.004))


def pop(dur=0.12):
    """A short wooden pop for a chip opening: a falling sine blip with a tick."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 520 + 700 * np.exp(-t / 0.02)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.035)


def whoosh(dur=0.45):
    n = int(dur * SR)
    ramp = np.linspace(0, 1, n) ** 2.5
    return band(rng.standard_normal(n), 600, 6000) * ramp


def sub(dur=2.4, f=49):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * env(n, 0.8) * (1 - env(n, 0.003))


def place(mix, sound, at, gain):
    i = int(round(at * SR))
    j = min(len(mix), i + len(sound))
    if 0 <= i < len(mix):
        mix[i:j] += sound[: j - i] * gain


def step_time(k):
    """Time of 16th step k, with the odd 16ths swung late."""
    pair, odd = divmod(k, 2)
    return pair * 2 * STEP + (2 * STEP * SWING if odd else 0)


def build() -> np.ndarray:
    mix = np.zeros(int(LENGTH * SR))
    K, S, H, OH = kick(), snare(), hat(), hat(0.3, 0.09)
    k = 0
    while step_time(k) < GROOVE_END - 0.01:
        t, s = step_time(k), k % 16
        if s in (0, 10):
            place(mix, K, t, 0.95)
        if s == 7:
            place(mix, K, t, 0.5)                       # ghost kick before the "and"
        if s in (4, 12):
            place(mix, S, t, 0.55)
        if s == 14:
            place(mix, OH, t, 0.10)
        elif s % 2 == 0:
            place(mix, H, t, 0.16 if s % 4 == 0 else 0.11)
        else:
            place(mix, H, t, 0.05)                      # ghost 16ths
        k += 1

    for t in BEAT_STARTS:
        place(mix, crash(1.4, 0.35), t, 0.10)
    for t in POPS:
        place(mix, pop(), t, 0.32)
    place(mix, whoosh(), WHOOSH_TO - 0.45, 0.10)

    # the end card: one big hit that rings out to the loop point
    place(mix, kick(0.8, 160, 42), GROOVE_END, 1.0)
    place(mix, crash(), GROOVE_END, 0.16)
    place(mix, sub(), GROOVE_END, 0.45)
    place(mix, snare(), GROOVE_END, 0.35)

    mix = np.tanh(mix * 1.2)                            # gentle glue, no hard clipping
    fade = int(0.6 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    return mix / np.max(np.abs(mix)) * 0.89             # about -1 dBFS peak


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pcm = (build() * 32767).astype(np.int16)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "drums.wav"
        wavfile.write(wav, SR, np.column_stack([pcm, pcm]))
        subprocess.run([FFMPEG, "-v", "error", "-i", str(wav), "-c:a", "libmp3lame", "-b:a", "192k",
                        "-y", str(OUT)], check=True)
    print(f"drums written to {OUT}")


if __name__ == "__main__":
    main()
