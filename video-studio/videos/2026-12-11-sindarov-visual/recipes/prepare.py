"""Build the explainer's audio from recipes/timing.json.

1. assets/voice/voice.mp3: the fourteen Fish narration lines (assets/voice/line-N.mp3, rendered once
   for v3) played at timing.json voice_tempo and placed at their beat start plus a short lead.
2. assets/music/bed.mp3: a music bed and sound effects synthesized here with numpy: no samples, no
   third-party audio, so the license is ours. Gitignored like all music; rebuilt by `studio.py prepare`.

Every sound-effect time below is a beat time plus the same offset the scene uses in
compositions/story.html, so a sound lands on the frame its move starts.
"""
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

VDIR = Path(__file__).resolve().parent.parent
TIMING = json.loads((VDIR / "recipes" / "timing.json").read_text(encoding="utf-8"))
T = TIMING["T"]
SR = 44100
END = T["end"]
N = int(END * SR)
rng = np.random.default_rng(2026)


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"prepare: {cmd[0]} failed ({r.returncode}): {r.stderr.strip()[-600:]}")


# ------------------------------------------------------------------ voice
def build_voice() -> None:
    lines = [VDIR / "assets" / "voice" / f"line-{i}.mp3" for i in range(1, len(TIMING["voice_lines"]) + 1)]
    missing = [p.name for p in lines if not p.exists()]
    if missing:
        raise SystemExit(f"prepare: missing narration {missing}; render them first (README, Sound)")
    lead = TIMING["voice_lead_s"]
    starts = [T[b] + lead for b in TIMING["voice_lines"]]
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for p in lines:
        cmd += ["-i", str(p)]
    tempo = TIMING.get("voice_tempo", 1.0)  # slower delivery without re-rendering the Fish lines
    parts = [f"[{i}:a]atempo={tempo},aresample={SR},adelay={int(s * 1000)}:all=1[a{i}]" for i, s in enumerate(starts)]
    mix = "".join(f"[a{i}]" for i in range(len(lines)))
    flt = ";".join(parts) + f";{mix}amix=inputs={len(lines)}:normalize=0,apad,atrim=0:{END},loudnorm=I=-15:TP=-1.5:LRA=7[out]"
    cmd += ["-filter_complex", flt, "-map", "[out]", "-ac", "2", "-b:a", "192k",
            str(VDIR / "assets" / "voice" / "voice.mp3")]
    run(cmd)


# ------------------------------------------------------------------ synthesis helpers
def env_exp(n: int, decay_s: float) -> np.ndarray:
    return np.exp(-np.arange(n) / (decay_s * SR))


def add(buf: np.ndarray, t: float, sig: np.ndarray, gain: float) -> None:
    i = int(t * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def smooth(x: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(x, np.ones(k) / k, mode="same")


def tick(freq=2200.0, dur=0.035):
    n = int(dur * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * freq * t) * env_exp(n, dur / 4)


def pop(f0=520.0, f1=980.0, dur=0.09):
    n = int(dur * SR); t = np.arange(n) / SR
    f = np.linspace(f0, f1, n)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, dur / 3) * np.minimum(1, t * 400)


def tock(freq=760.0, dur=0.12):
    """A wooden piece set down on a board: a short tone plus a soft knock of filtered noise."""
    n = int(dur * SR); t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * freq * t) * env_exp(n, 0.025)
    knock = smooth(rng.standard_normal(n), 12) * env_exp(n, 0.012) * 2.5
    return tone + knock


def chime(base=880.0, dur=1.8):
    n = int(dur * SR); t = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * base * m * t) * env_exp(n, dur / (2 + m))
            for m, a in ((1, 1.0), (2.01, 0.5), (3.02, 0.28), (4.2, 0.12)))
    return s * np.minimum(1, t * 300)


def whoosh(dur=0.45):
    n = int(dur * SR); t = np.arange(n) / SR
    shape = np.sin(np.pi * t / dur) ** 2
    return smooth(rng.standard_normal(n), 30) * shape * 1.4


def boom(dur=1.4):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 70 * np.exp(-t * 3) + 38
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 0.45) * np.minimum(1, t * 200)


# ------------------------------------------------------------------ music bed
def build_bed() -> np.ndarray:
    """A low pulse in A minor at 96 BPM: soft kick, closed hat, a pad and a bass note per bar
    (Am, F, C, G). Quiet, so the voice sits on top. Fades in over 1 s and out over the last 2.5 s."""
    bed = np.zeros(N)
    beat = 60 / 96
    bar = 4 * beat
    chords = [(220.0, 261.63, 329.63, 110.0), (174.61, 220.0, 261.63, 87.31),
              (196.0, 261.63, 329.63, 130.81), (196.0, 246.94, 293.66, 98.0)]
    nbar = int(bar * SR); tb = np.arange(nbar) / SR
    attack = np.minimum(1, tb / 0.6) * np.minimum(1, (bar - tb) / 0.4)
    k = 0
    t0 = 0.0
    while t0 < END:
        a, b, c, bass = chords[k % 4]
        pad = sum(np.sin(2 * np.pi * f * tb) + 0.6 * np.sin(2 * np.pi * f * 1.003 * tb) for f in (a, b, c))
        add(bed, t0, pad * attack * 0.05, 1.0)
        add(bed, t0, np.sin(2 * np.pi * bass * tb) * attack * 0.16, 1.0)
        for q in range(4):
            kn = int(0.3 * SR); tk = np.arange(kn) / SR
            if q in (0, 2):
                kick = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-tk * 22) + 45) / SR) * env_exp(kn, 0.09)
                add(bed, t0 + q * beat, kick, 0.34)
            add(bed, t0 + q * beat + beat / 2, smooth(rng.standard_normal(int(0.04 * SR)), 2) * env_exp(int(0.04 * SR), 0.008), 0.05)
        t0 += bar
        k += 1
    fade = np.ones(N)
    fi, fo = int(1.0 * SR), int(2.5 * SR)
    fade[:fi] = np.linspace(0, 1, fi)
    fade[-fo:] = np.linspace(1, 0, fo)
    return bed * fade


# ------------------------------------------------------------------ sound effects on the visible moves
def build_sfx() -> np.ndarray:
    fx = np.zeros(N)
    b1, b2, b3, b4, b5, b6, b7, b8, b9 = (T[k] for k in ("b1", "b2", "b3", "b4", "b5", "b6", "b7", "b8", "b9"))
    # 1. strike through #46, crown lands
    add(fx, b1 + 2.55, whoosh(0.5), 0.35)
    add(fx, b1 + 3.2, chime(880), 0.32)
    # 2. photo rises, name lands, flag, the file's three labels
    add(fx, b2 + 0.2, whoosh(0.4), 0.2)
    add(fx, b2 + 0.7, pop(), 0.25)
    add(fx, b2 + 2.2, whoosh(0.35), 0.18)
    for k in range(3):
        add(fx, T["file1"] + 0.4 + 0.3 * k, tick(1800 + 300 * k), 0.22)
    # 3. 206 dots pop in, then get knocked out, one survives
    for k in range(10):
        add(fx, b3 + 1.0 + k * 0.085, pop(480 + 40 * k, 900 + 40 * k, 0.06), 0.12)
    for k in range(16):
        add(fx, b3 + 4.0 + k * 0.15, tick(1500 - 40 * k, 0.03), 0.09 * (1 - k / 20))
    add(fx, b3 + 6.5, chime(1046.5, 1.4), 0.3)
    # 4. age 19, the pawn's first step
    add(fx, b4 + 1.5, pop(400, 820, 0.12), 0.3)
    add(fx, T["adv1"] + 0.8, tock(), 0.4); add(fx, T["adv1"] + 1.38, tock(820), 0.45)
    add(fx, T["adv1"] + 1.4, chime(1318.5, 0.9), 0.14)
    # 5. tallies, bars, the second step
    add(fx, b5 + 5.0, pop(), 0.25); add(fx, b5 + 5.6, pop(700, 1300), 0.3); add(fx, b5 + 6.0, pop(440, 760), 0.2)
    add(fx, b5 + 6.3, whoosh(0.7), 0.22)
    add(fx, T["adv2"] + 0.4, tock(), 0.4); add(fx, T["adv2"] + 0.98, tock(820), 0.45)
    add(fx, T["adv2"] + 1.0, chime(1318.5, 0.9), 0.14)
    # 6. the photo at the board, then 14 empty games, the $200,000 pill
    add(fx, b6 + 1.8, whoosh(0.4), 0.2)
    for g in range(1, 15):
        add(fx, b6 + 5.1 + g * 0.05, tick(2400, 0.02), 0.08)
    add(fx, b6 + 6.4, pop(620, 1240, 0.1), 0.28)
    # 7 and 8. each game result is a piece set down; wins brighter, the loss lower
    # same times as the games list in story.html; each report card swooshes in before its game lands
    g5, g6, g11, g12 = (T[k] for k in ("g5", "g6", "g11", "g12"))
    games = [(b7 + 0.8, "d"), (b7 + 1.0, "d"), (b7 + 1.2, "d"), (b7 + 1.4, "d"), (g5 + 2.6, "w"), (g6 + 2.6, "w"),
             (g11 + 0.1, "d"), (g11 + 0.3, "d"), (g11 + 0.5, "d"), (g11 + 0.7, "d"), (g11 + 3.0, "l"), (g12 + 3.8, "w")]
    freq = {"d": 700.0, "w": 980.0, "l": 420.0}
    for t, r in games:
        add(fx, t, tock(freq[r]), 0.38 if r != "d" else 0.26)
    for t in (g5 + 0.1, g6 + 0.1, g11 + 0.9, g12 + 0.1):
        add(fx, t, whoosh(0.4), 0.2)
    add(fx, b8 + 0.9, tock(700), 0.3)
    add(fx, b8 + 2.4, chime(987.8, 1.6), 0.3)
    # 8b. the performance table: rises, row 1 boxed (bright), row 33 boxed (low)
    yr = T["yr"]
    add(fx, yr + 0.4, whoosh(0.45), 0.2)
    add(fx, yr + 2.6, pop(700, 1300), 0.3)
    add(fx, yr + 4.8, chime(1046.5, 1.2), 0.2)
    add(fx, yr + 6.2, tock(420), 0.35)
    # 9. last step and promotion
    add(fx, b9 + 0.9, tock(), 0.4); add(fx, b9 + 1.58, tock(820), 0.45)
    add(fx, b9 + 1.8, boom(), 0.5)
    add(fx, b9 + 1.8, chime(659.25, 2.6), 0.35); add(fx, b9 + 1.82, chime(987.8, 2.6), 0.25)
    return fx


def write_wav(path: Path, x: np.ndarray) -> None:
    x = x / max(1e-9, np.max(np.abs(x))) * 0.89
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def main() -> None:
    build_voice()
    bed = build_bed() + build_sfx()
    music_dir = VDIR / "assets" / "music"
    music_dir.mkdir(parents=True, exist_ok=True)
    wav = music_dir / "bed.wav"
    write_wav(wav, bed)
    # the bed sits under the voice: scaled here, the <audio> volume does the rest
    run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-ac", "2", "-b:a", "192k", str(music_dir / "bed.mp3")])
    wav.unlink()
    print("prepare: wrote assets/voice/voice.mp3 and assets/music/bed.mp3")


if __name__ == "__main__":
    main()
