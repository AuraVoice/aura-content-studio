"""Stage 1: check episode.json before anything is spent. After `words`, check_timing() checks shot lengths."""
from __future__ import annotations

from pathlib import Path

from .common import Clock, StageError, load_episode, read_json, timed

KINDS = {"proof", "card", "mood", "number", "gfx"}
MAX_MOOD = 4
SHOT_MIN_S, SHOT_MAX_S = 0.8, 6.0


def claim_ref(ep: dict, ref: str) -> dict:
    """'4.1' -> line 4, claim 1."""
    try:
        li, ci = (int(x) for x in str(ref).split("."))
        return ep["lines"][li - 1]["claims"][ci - 1]
    except (ValueError, IndexError, KeyError):
        raise StageError(f"claim {ref!r} does not exist (use '<line>.<claim>', both counted from 1)")


def check(vdir: Path) -> list[str]:
    ep = load_episode(vdir)
    errs = []
    for k in ("topic", "voice", "sources", "lines", "shots"):
        if k not in ep:
            errs.append(f"episode.json has no '{k}'")
    if errs:
        return errs
    src_ids = {s["id"] for s in ep["sources"]}
    for s in ep["sources"]:
        if not str(s.get("url", "")).startswith("http"):
            errs.append(f"source {s.get('id')!r}: url must start with http")
    for i, line in enumerate(ep["lines"], 1):
        if not line.get("text", "").strip():
            errs.append(f"line {i}: empty text")
        claims = line.get("claims", [])
        if not claims and not line.get("no_claim"):
            errs.append(f"line {i}: no claims; add claims with a source quote, or 'no_claim': '<why>' (a question, a transition)")
        for j, c in enumerate(claims, 1):
            if c.get("source") not in src_ids:
                errs.append(f"line {i} claim {j}: source {c.get('source')!r} is not in sources")
            if len(str(c.get("quote", "")).strip()) < 8:
                errs.append(f"line {i} claim {j}: quote must be the exact sentence part from the page (8+ characters)")
    n_lines = len(ep["lines"])
    mood = 0
    for k, sh in enumerate(ep["shots"], 1):
        kind = sh.get("kind")
        if kind not in KINDS:
            errs.append(f"shot {k}: kind {kind!r} not one of {sorted(KINDS)}")
            continue
        at = str(sh.get("at", ""))
        try:
            if not 1 <= int(at.split(":")[0]) <= n_lines:
                errs.append(f"shot {k}: anchor {at!r} names a line that does not exist")
        except ValueError:
            errs.append(f"shot {k}: anchor {at!r} must start with a line number")
        if kind == "proof":
            try:
                claim_ref(ep, sh.get("claim"))
            except StageError as e:
                errs.append(f"shot {k}: {e}")
            if sh.get("view", "mark") not in ("mark", "top"):
                errs.append(f"shot {k}: view must be 'mark' or 'top'")
        elif kind in ("card", "number") and sh.get("img"):
            p = (vdir / str(sh["img"])).resolve()
            if not p.is_relative_to(vdir.resolve()):
                errs.append(f"shot {k}: image {sh['img']!r} is outside the video folder")
            elif not p.exists():
                errs.append(f"shot {k}: image {sh['img']!r} not found in the video folder")
        if kind == "card" and not sh.get("img"):
            errs.append(f"shot {k}: card shot needs 'img'")
        if kind == "number":
            if not sh.get("text"):
                errs.append(f"shot {k}: number shot needs 'text'")
        elif kind == "mood":
            mood += 1
            if len(str(sh.get("prompt", ""))) < 20:
                errs.append(f"shot {k}: mood prompt too short")
        elif kind == "gfx":
            if not (vdir / "compositions" / "gfx.html").exists():
                errs.append(f"shot {k}: gfx shot needs compositions/gfx.html")
    if mood > MAX_MOOD:
        errs.append(f"{mood} mood shots; at most {MAX_MOOD} (generated images are for mood only)")
    if not ep["shots"]:
        errs.append("no shots")
    elif not str(ep["shots"][0].get("at", "")).strip().startswith("1:"):
        errs.append("the first shot must start on line 1")
    return errs


@timed
def run(vdir: Path):
    errs = check(vdir)
    if errs:
        raise StageError("lint: " + "; ".join(errs))
    return {}


def loose_anchor(clock: Clock, anchor: str) -> bool:
    """True when the anchor's word sits in an unmatched run of more than 2 words: its time was spread,
    not heard, and may be off by a word or two (spec section 5, edge case 2)."""
    w = clock.word(anchor)
    if w.get("matched", True):
        return False
    line = clock.by_line[w["line"]]
    k = line.index(w)
    a = k
    while a > 0 and not line[a - 1].get("matched", True):
        a -= 1
    b = k
    while b + 1 < len(line) and not line[b + 1].get("matched", True):
        b += 1
    return b - a + 1 > 2


def check_timing(vdir: Path) -> tuple[list[str], list[str]]:
    """After words.json exists: errors (shots outside SHOT_MIN_S..SHOT_MAX_S, unresolvable or out-of-order
    anchors) and warnings (anchors on a word whose time was spread over a long misheard run)."""
    ep = load_episode(vdir)
    words = read_json(vdir / "assets" / "voice" / "words.json")
    clock = Clock(words)
    end = read_json(vdir / "assets" / "voice" / "lines.json")["film_s"]
    errs, warns, times = [], [], []
    for k, sh in enumerate(ep["shots"], 1):
        try:
            times.append((k, clock.at(sh["at"], sh.get("offset", 0.0))))
            if loose_anchor(clock, sh["at"]):
                warns.append(f"shot {k} ({sh['at']}): the word was not clearly heard; its time is estimated, check the cut")
        except StageError as e:
            errs.append(f"shot {k}: {e}")
    if errs:
        return errs, warns
    times[0] = (times[0][0], 0.0)  # the first shot always starts the film
    for (k, a), (_, b) in zip(times, times[1:] + [(None, end)]):
        if b < a:
            errs.append(f"shot {k + 1} ({ep['shots'][k]['at']}) starts before shot {k}: list shots in spoken order")
        elif b - a < SHOT_MIN_S:
            errs.append(f"shot {k} ({ep['shots'][k - 1]['at']}) lasts {b - a:.2f} s, under {SHOT_MIN_S} s")
        if b - a > SHOT_MAX_S and ep["shots"][k - 1].get("kind") != "gfx":
            errs.append(f"shot {k} ({ep['shots'][k - 1]['at']}) holds {b - a:.2f} s, over {SHOT_MAX_S} s: add a shot")
    return errs, warns
