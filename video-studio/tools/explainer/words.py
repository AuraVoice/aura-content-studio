"""Stage 5: word timings in the script's own spelling.

`hyperframes transcribe` the mix, then line the transcript up against the script text we already know:
words are compared in one form (common.canon_tokens: number words and digits alike, so "206" matches
"two hundred and six"); matched words take the transcript's time, an unmatched run (a misheard name, "206" heard as
"two hundred and six") takes the time span of the transcript words it sits against, spread evenly.
So captions show "Sindarov", never "Cinderov", with no per-video fix map. A line whose audio does not
match its text (match ratio under MIN_RATIO) stops the build: the voice said something else.
Writes assets/voice/words.json: [{line, i, text, start, end}], film time.
"""
from __future__ import annotations

import difflib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .common import HYPERFRAMES, StageError, canon_tokens, file_sha, load_episode, read_json, script_tokens, timed, write_json

MIN_RATIO = 0.7
SLACK_S = 0.35  # a transcript word belongs to a line if it starts inside the line's window +- this


def transcribe(voice: Path) -> list[dict]:
    npx = shutil.which("npx")
    if not npx:
        raise StageError("words: npx not found; install Node.js 22+")
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([npx, "--yes", f"hyperframes@{HYPERFRAMES}", "transcribe", str(voice), "--dir", tmp],
                           capture_output=True, text=True)
        out = Path(tmp) / "transcript.json"
        if r.returncode or not out.exists():
            raise StageError(f"words: transcribe failed ({r.returncode}): {(r.stderr or r.stdout).strip()[-400:]}")
        data = json.loads(out.read_text(encoding="utf-8"))
    return data.get("words", data) if isinstance(data, dict) else data


def align_line(n: int, text: str, heard: list[dict], t0: float, t1: float) -> tuple[list[dict], float]:
    """Script words of one line with times from the transcript words heard in its window."""
    toks = script_tokens(text)
    s_can = canon_tokens(toks)
    h_can = canon_tokens([w["text"] for w in heard])
    s_form, h_form = [c for c, _ in s_can], [c for c, _ in h_can]
    ratio = difflib.SequenceMatcher(None, " ".join(s_form), " ".join(h_form), autojunk=False).ratio() if heard else 0.0
    times: list[tuple[float, float] | None] = [None] * len(toks)
    matched = [False] * len(toks)

    def spread(s_entries, h_entries, exact: bool) -> None:
        """Script words of s_entries share the time span of the heard words of h_entries, in order."""
        idx = sorted({i for _, ii in s_entries for i in ii})
        hidx = sorted({i for _, ii in h_entries for i in ii})
        if not idx or not hidx:
            return
        s, e = heard[hidx[0]]["start"], heard[hidx[-1]]["end"]
        step = (e - s) / len(idx)
        for m, i in enumerate(idx):
            times[i] = (s + m * step, s + (m + 1) * step)
            matched[i] = exact

    sm = difflib.SequenceMatcher(None, s_form, h_form, autojunk=False)
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "equal":  # pair by pair: "206" with the four words "two hundred and six"
            for k in range(a1 - a0):
                spread([s_can[a0 + k]], [h_can[b0 + k]], True)
        elif op == "replace":  # misheard run: spread over the span the transcript words took
            spread(s_can[a0:a1], h_can[b0:b1], False)
        # "delete" (script words not heard): filled below; "insert" (extra heard words): ignored
    # fill words still without a time between their neighbours (or the line window)
    k = 0
    while k < len(toks):
        if times[k] is not None:
            k += 1
            continue
        j = k
        while j < len(toks) and times[j] is None:
            j += 1
        s = times[k - 1][1] if k > 0 else t0
        e = times[j][0] if j < len(toks) else max(s + 0.2 * (j - k), t1)
        step = max(0.01, (e - s) / (j - k))
        for m in range(k, j):
            times[m] = (s + (m - k) * step, s + (m - k + 1) * step)
        k = j
    return ([{"line": n, "i": k + 1, "text": t, "start": round(a, 3), "end": round(b, 3), "matched": matched[k]}
             for k, (t, (a, b)) in enumerate(zip(toks, times))], ratio)


@timed
def run(vdir: Path):
    ep = load_episode(vdir)
    voice_dir = vdir / "assets" / "voice"
    voice = voice_dir / "voice.mp3"
    if not voice.exists():
        raise StageError("words: assets/voice/voice.mp3 missing; run the mix stage")
    plan = read_json(voice_dir / "lines.json")
    raw_path = voice_dir / "transcript.json"
    vkey = file_sha(voice)
    raw = read_json(raw_path, default={})
    cached = raw.get("voice_sha") == vkey
    if not cached:
        raw = {"voice_sha": vkey, "words": transcribe(voice)}
        write_json(raw_path, raw)
    wins = plan["lines"]
    # Whisper folds the silence before a word into its start, so a line's first word can "start" inside
    # the gap before it. Each heard word goes to the line whose window holds its midpoint (or the nearest).
    heard_by: dict[int, list[dict]] = {w["line"]: [] for w in wins}
    for w in raw["words"]:
        mid = (w["start"] + w["end"]) / 2
        win = min(wins, key=lambda x: 0 if x["start"] <= mid <= x["end"] else min(abs(mid - x["start"]), abs(mid - x["end"])))
        heard_by[win["line"]].append({**w, "start": max(w["start"], win["start"]), "end": min(max(w["end"], win["start"]), win["end"] + SLACK_S)})
    out, bad = [], []
    for line, win in zip(ep["lines"], wins):
        heard = heard_by[win["line"]]
        words, ratio = align_line(win["line"], line["text"], heard, win["start"], win["end"])
        if ratio < MIN_RATIO:
            bad.append(f"line {win['line']} (match {ratio:.2f}): script {line['text'][:80]!r}, "
                       f"heard {' '.join(w['text'] for w in heard)[:80]!r}")
        out.extend(words)
    write_json(voice_dir / "words.json", out)
    if bad:
        raise StageError("words: the voice does not say the script on " + " | ".join(bad))
    return {"status": "ok" if not cached else "cached", "words": len(out)}
