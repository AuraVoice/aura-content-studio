"""Shared helpers for the explainer pipeline (`studio.py explain`).

One explainer is one data file, videos/<slug>/episode.json (schema: docs/explainer-pipeline.md).
Every other file in the video folder is built from it by the stages in this package.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
from datetime import datetime
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
STUDIO = TOOLS.parent
REPO = STUDIO.parent
VIDEOS = STUDIO / "videos"
TEMPLATE = STUDIO / "shared" / "explainer"
TOPICS = STUDIO / "topics.txt"
HYPERFRAMES = json.loads((STUDIO / "studio.json").read_text(encoding="utf-8"))["hyperframes_version"]


class StageError(Exception):
    """A stage could not finish. The message says which line, shot or call failed and why.
    `units` carries what the stage spent before it failed (Fish characters, Gemini images), so the
    failed row in runs.jsonl still counts paid calls."""

    def __init__(self, msg: str, units: dict | None = None):
        super().__init__(msg)
        self.units = units or {}


def load_env() -> None:
    """Read KEY=value lines from the repo's .env into the environment (existing variables win).
    No dependency: the file is gitignored and holds plain lines."""
    path = REPO / ".env"
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def need_key(name: str, stage: str) -> str:
    load_env()
    val = os.environ.get(name)
    if not val:
        raise StageError(f"{stage}: {name} is not set (.env at the repo root or the environment)")
    return val


def sha(*parts) -> str:
    h = hashlib.sha1()
    for p in parts:
        h.update(json.dumps(p, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:16]


def file_sha(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:16]


def read_json(path: Path, default=None):
    if not path.exists():
        if default is not None:
            return default
        raise StageError(f"missing {path.relative_to(REPO)}")
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_episode(vdir: Path) -> dict:
    ep = read_json(vdir / "episode.json")
    if not isinstance(ep, dict):
        raise StageError("episode.json must be a JSON object")
    return ep


def log_run(vdir: Path, stage: str, status: str, seconds: float, **units) -> None:
    """One row per stage run in videos/<slug>/runs.jsonl: ok, cached or failed:<reason>, plus units spent."""
    row = {"at": datetime.now().isoformat(timespec="seconds"), "stage": stage, "status": status,
           "seconds": round(seconds, 2), **units}
    with (vdir / "runs.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def update_video(vdir: Path, **fields) -> None:
    """Merge top-level fields into video.json."""
    path = vdir / "video.json"
    meta = read_json(path)
    meta.update(fields)
    write_json(path, meta)


# ------------------------------------------------------------------ words and anchors
def norm(tok: str) -> str:
    """Lowercase, letters and digits only: how script and transcript words are compared."""
    return re.sub(r"[^0-9a-z½]", "", tok.lower().replace("’", "'"))


def script_tokens(text: str) -> list[str]:
    return [t for t in text.split() if norm(t)]


_UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = {w: 10 * k for k, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9}
_ORD = {"first": 1, "second": 2, "third": 3, "fifth": 5, "eighth": 8, "ninth": 9, "twelfth": 12}
NUMWORD = {**{w: k for k, w in enumerate(_UNITS)}, **_TENS}


def _num_word(w: str) -> tuple[int | None, bool]:
    """('sixth' -> 6, ordinal), ('forty' -> 40, not), ('cat' -> None)."""
    if w in NUMWORD:
        return NUMWORD[w], False
    if w in _ORD:
        return _ORD[w], True
    if w.endswith("ieth") and w[:-4] + "y" in _TENS:
        return _TENS[w[:-4] + "y"], True
    if w.endswith("th") and w[:-2] in NUMWORD:
        return NUMWORD[w[:-2]], True
    if w.endswith("th") and w[:-2] in _SCALES:
        return _SCALES[w[:-2]], True
    return None, False


def canon_tokens(tokens: list[str]) -> list[tuple[str, list[int]]]:
    """Compare form of a word list: one entry per word, except a run of number words, which becomes one
    entry in digits. 'two hundred and six' and '206' both give '206'; 'forty-sixth' and '46th' give
    '46#'. Returns (form, indices of the original tokens it covers)."""
    subs: list[tuple[str, int]] = []
    for k, t in enumerate(tokens):
        low = t.lower().replace("’", "'")
        digits = re.fullmatch(r"\$?([\d,]+(?:\.\d+)?)(st|nd|rd|th)?[^\w]*", low)
        if digits:
            subs.append(("#" + digits.group(1).replace(",", "") + ("#" if digits.group(2) else ""), k))
            continue
        for part in re.sub(r"[^a-z0-9'\- ]", "", low).replace("-", " ").split():
            subs.append((re.sub(r"[^0-9a-z]", "", part), k))
    out: list[tuple[str, list[int]]] = []
    i = 0
    while i < len(subs):
        w, k = subs[i]
        if w.startswith("#"):
            out.append((w[1:], [k])); i += 1; continue
        val, ordinal = _num_word(w)
        if val is None and w not in _SCALES:
            if w:
                out.append((w, [k]))
            i += 1
            continue
        total, cur, idx, j = 0, 0, [], i
        while j < len(subs):
            w2, k2 = subs[j]
            v2, o2 = _num_word(w2)
            if w2 in _SCALES or (o2 and w2[:-2] in _SCALES):
                scale = _SCALES.get(w2) or _SCALES[w2[:-2]]
                cur = max(cur, 1) * scale
                if scale >= 1000:
                    total, cur = total + cur, 0
                ordinal = o2
            elif v2 is not None:
                cur += v2
                ordinal = o2
            elif w2 == "and" and j + 1 < len(subs) and _num_word(subs[j + 1][0])[0] is not None and idx:
                pass
            else:
                break
            idx.append(k2)
            j += 1
            if ordinal:
                break
        out.append((f"{total + cur}{'#' if ordinal else ''}", sorted(set(idx))))
        i = j
    return out


class Clock:
    """Resolves anchors like "3:knockout", "3:#5" (word 5, counted from 1) and "3:end" to film seconds,
    from assets/voice/words.json."""

    def __init__(self, words: list[dict]):
        self.by_line: dict[int, list[dict]] = {}
        for w in words:
            self.by_line.setdefault(w["line"], []).append(w)

    def word(self, anchor: str) -> dict:
        m = re.fullmatch(r"\s*(\d+)\s*:\s*(.+?)\s*", str(anchor))
        if not m:
            raise StageError(f"anchor {anchor!r}: expected '<line>:<word>', '<line>:#<n>' or '<line>:end'")
        line, what = int(m.group(1)), m.group(2)
        ws = self.by_line.get(line)
        if not ws:
            raise StageError(f"anchor {anchor!r}: line {line} has no words")
        if what == "end":
            return ws[-1]
        if what.startswith("#"):
            k = int(what[1:])
            if not 1 <= k <= len(ws):
                raise StageError(f"anchor {anchor!r}: line {line} has {len(ws)} words")
            return ws[k - 1]
        want = norm(what)
        for w in ws:
            if norm(w["text"]) == want:
                return w
        raise StageError(f"anchor {anchor!r}: no word {what!r} in line {line} ({' '.join(w['text'] for w in ws)})")

    def at(self, anchor: str, offset: float = 0.0) -> float:
        w = self.word(anchor)
        t = w["end"] if str(anchor).strip().endswith(":end") else w["start"]
        return round(max(0.0, t + offset), 3)


def tool(name: str, stage: str) -> str:
    """Full path of ffmpeg or ffprobe, or a StageError naming the missing tool."""
    path = shutil.which(name)
    if not path:
        raise StageError(f"{stage}: {name} not on PATH; install ffmpeg")
    return path


def timed(fn):
    """Run a stage, log it to runs.jsonl with its seconds, re-raise failures with the reason kept.
    Any exception gets its failed row (a StageError as is, anything else as StageError '<Type>: <msg>')."""
    def wrap(vdir: Path, *a, **k):
        t0 = time.time()
        stage = fn.__module__.rsplit(".", 1)[-1]
        try:
            res = fn(vdir, *a, **k) or {}
        except StageError as e:
            log_run(vdir, stage, f"failed:{str(e)[:300]}", time.time() - t0, **e.units)
            raise
        except Exception as e:  # noqa: BLE001 - kept with its type and re-raised as the stage's failure
            msg = f"{stage}: {type(e).__name__}: {e}"
            log_run(vdir, stage, f"failed:{msg[:300]}", time.time() - t0)
            raise StageError(msg) from e
        status = res.pop("status", "ok")
        log_run(vdir, fn.__module__.rsplit(".", 1)[-1], status, time.time() - t0, **res)
        return status
    wrap.__name__ = fn.__name__
    return wrap
