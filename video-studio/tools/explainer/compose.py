"""Stage 7: build compositions/story.html and vertical.html from episode.json and the word timings.

Shots, stamps and captions name words; here they become film seconds. Captions follow the grouping of
videos/2026-12-11-sindarov-visual/recipes/captions.py, with the episode's `key` words (yellow) and
`punch` lines ("!") instead of that video's hand lists. Always rebuilt: it takes well under a second.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from PIL import Image

from .common import TEMPLATE, Clock, StageError, load_episode, norm, read_json, timed, update_video
from .lint import check_timing, claim_ref
from .mood import mood_file

MAX_WORDS, PER_WORD, GAP_S = 5, 0.37, 0.6


def size(path: Path) -> tuple[int, int]:
    if not path.exists():
        raise StageError(f"compose: image {path.name} missing")
    with Image.open(path) as im:
        return im.size


def resolve_shot(vdir: Path, ep: dict, sh: dict, t: float, proof: dict) -> dict:
    kind = sh["kind"]
    out: dict = {"t": t}
    if kind == "proof":
        ref = str(sh["claim"])
        li, ci = ref.split(".")
        c = claim_ref(ep, ref)
        view = sh.get("view", "mark")
        name = f"{c['source']}-top.png" if view == "top" else f"{c['source']}-L{li}C{ci}.png"
        y = proof["claims"].get(f"{c['source']}-L{li}C{ci}", {}).get("y", 0.5) if view == "mark" else 0.42
        w, h = size(vdir / "assets" / "proof" / name)
        out.update(kind="page", src=f"assets/proof/{name}", W=1080, H=round(1080 * h / w),
                   move=sh.get("move") or [[0.5, y, 1.0], [0.5, y, 1.12 if view == "mark" else 1.08]])
    elif kind == "mood":
        f = mood_file(vdir, sh["prompt"])
        iw, ih = size(f)
        s = max(1080 / iw, 1920 / ih)
        out.update(kind="page", src=f"assets/mood/{f.name}", W=round(iw * s), H=round(ih * s),
                   move=sh.get("move") or [[0.5, 0.5, 1.0], [0.5, 0.47, 1.12]])
    elif kind == "card":
        iw, ih = size(vdir / sh["img"])
        w = sh.get("w") or (1080 if iw >= ih else 860)
        out.update(kind="card", src=sh["img"], W=w, H=round(w * ih / iw),
                   move=sh.get("move") or [[0.5, 0.5, 1.0], [0.5, 0.45, 1.15]])
    elif kind == "number":
        out.update(kind="number", text=html.escape(sh["text"]), sub=html.escape(sh.get("sub", "")),
                   src=sh.get("img", ""))
    elif kind == "gfx":
        out.update(kind="gfx", el=sh["el"])
    return out


def captions(ep: dict, words: list[dict], end: float) -> list:
    keys = {i: {norm(k) for k in line.get("key", [])} for i, line in enumerate(ep["lines"], 1)}
    punch = {i for i, line in enumerate(ep["lines"], 1) if line.get("punch")}
    groups, cur = [], []
    for k, w in enumerate(words):
        last_of_line = k + 1 == len(words) or words[k + 1]["line"] != w["line"]
        if cur and (w["start"] - cur[-1]["end"] > GAP_S or len(cur) == MAX_WORDS):
            groups.append(cur); cur = []
        cur.append(w)
        if last_of_line or re.search(r"[.?!:]$", w["text"]) or (w["text"].endswith(",") and len(cur) >= 3):
            groups.append(cur); cur = []
    if cur:
        groups.append(cur)
    # merge a group shown too briefly into the next, inside one sentence, while it stays short
    i = 0
    while i < len(groups) - 1:
        g, nxt = groups[i], groups[i + 1]
        same_sentence = g[-1]["line"] == nxt[0]["line"] and not re.search(r"[.?!:]$", g[-1]["text"])
        if same_sentence and nxt[0]["start"] - g[0]["start"] < PER_WORD * len(g) + 0.1 and len(g) + len(nxt) <= MAX_WORDS + 2:
            groups[i] = g + nxt
            del groups[i + 1]
        else:
            i += 1
    out = []
    for k, g in enumerate(groups):
        text = [html.escape(w["text"].rstrip(",.;:")) for w in g]
        last = g[-1]["text"]
        if last.endswith("?"):
            text[-1] = text[-1].rstrip("?") + "?"
        elif last.endswith("!") or (g[-1]["line"] in punch and last.endswith(".")
                                    and (k + 1 == len(groups) or groups[k + 1][0]["line"] != g[-1]["line"])):
            text[-1] = text[-1].rstrip("!") + "!"
        em = next((j for j, w in enumerate(g) if norm(w["text"]) in keys[w["line"]]), -1)
        if em < 0:
            em = next((j for j, w in enumerate(g) if re.search(r"\d|\$", w["text"])), -1)
        if k + 1 < len(groups):
            nxt = groups[k + 1][0]["start"]
            until = nxt if nxt - g[-1]["end"] <= 1.0 else g[-1]["end"] + 0.8
        else:
            until = end
        out.append([round(g[0]["start"], 3), round(until, 3), [[t, round(w["start"], 3)] for t, w in zip(text, g)], em])
    return out


@timed
def run(vdir: Path):
    ep = load_episode(vdir)
    errs, warns = check_timing(vdir)
    if errs:
        raise StageError("compose: " + "; ".join(errs))
    for w in warns:
        print(f"compose: warning: {w}")
    words = read_json(vdir / "assets" / "voice" / "words.json")
    end = read_json(vdir / "assets" / "voice" / "lines.json")["film_s"]
    proof = read_json(vdir / "assets" / "proof" / "proof.json", default={"claims": {}})
    clock = Clock(words)
    shots = []
    for k, sh in enumerate(ep["shots"]):
        t = 0.0 if k == 0 else clock.at(sh["at"], sh.get("offset", 0.0))
        shots.append(resolve_shot(vdir, ep, sh, t, proof))
    stamps = []
    for st in ep.get("stamps", []):
        a = clock.at(st["at"], st.get("offset", 0.0))
        cls = " ".join(c for c in ("gold" if st.get("gold") else "", "sm" if len(st["text"]) > 5 else "") if c)
        stamps.append([a, round(a + st.get("dur", 1.2), 3), html.escape(st["text"]), st.get("top", 300), cls])
    caps = captions(ep, words, end)
    at = {a: clock.at(a) for a in ep.get("gfx_anchors", [])}
    data = (f"const SHOTS = {json.dumps(shots, ensure_ascii=False)};\n      const STAMPS = {json.dumps(stamps, ensure_ascii=False)};\n"
            f"      const CAPS = {json.dumps(caps, ensure_ascii=False)};\n      const AT = {json.dumps(at)};\n      const END = {end};")
    src = (TEMPLATE / "story.html").read_text(encoding="utf-8")
    gfx_html, gfx_js = vdir / "compositions" / "gfx.html", vdir / "compositions" / "gfx.js"
    src = src.replace("/*@DATA@*/", data.replace("</", "<\\/"))  # no episode text can close the <script>
    src = src.replace("<!--@GFX@-->", gfx_html.read_text(encoding="utf-8") if gfx_html.exists() else "")
    src = src.replace("/*@GFXJS@*/", gfx_js.read_text(encoding="utf-8") if gfx_js.exists() else "")
    (vdir / "compositions").mkdir(exist_ok=True)
    (vdir / "compositions" / "story.html").write_text(src, encoding="utf-8")
    root = (TEMPLATE / "vertical.html").read_text(encoding="utf-8").replace("@DUR@", f"{end}")
    (vdir / "vertical.html").write_text(root, encoding="utf-8")
    update_video(vdir, duration_s=end)
    return {"shots": len(shots), "captions": len(caps), "film_s": end, "anchor_warnings": len(warns)}
