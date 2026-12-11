"""Stage 6: generated mood images (Nano Banana Pro), for `kind: "mood"` shots only.

Before any image call, a Gemini text model judges whether the prompt depicts an identifiable real person
or a specific real event (a model judge, not a word list: architecture-invariants). Yes means
refused:real_subject and the build stops. Images are cached by (prompt, model): an unchanged rerun spends
nothing. Keys from .env: GEMINI_API_KEY; models GEMINI_IMAGE_MODEL (default gemini-3-pro-image-preview)
and GEMINI_TEXT_MODEL. Writes assets/mood/<hash>.png and assets/mood/mood.json.
"""
from __future__ import annotations

import base64
import json
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

from .common import StageError, load_episode, need_key, read_json, sha, timed, update_video, write_json

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
STYLE = (" Vertical 9:16 photograph, cinematic light, shallow depth of field, rich but natural colour. "
         "No text, no letters, no logos, no watermark, no recognisable real person.")
JUDGE = ("You check prompts for an image generator used in factual news explainers. Answer whether the "
         "image this prompt asks for would depict an identifiable real person (named, or described so a "
         "viewer would take it as them) or a specific real event presented as if photographed. Generic "
         "scenes, objects, places without a real event, anonymous people and abstract concepts are fine.\n\n"
         "Prompt:\n<prompt>\n{prompt}\n</prompt>")


def image_model() -> str:
    return os.environ.get("GEMINI_IMAGE_MODEL", "gemini-3-pro-image-preview")


def mood_file(vdir: Path, prompt: str) -> Path:
    return vdir / "assets" / "mood" / f"{sha(prompt, image_model())}.png"


def call(key: str, model: str, body: dict, what: str, timeout: int, retries: int, paid: bool = False) -> dict:
    """paid: a read timeout is not retried (the image may already be made and billed)."""
    data = json.dumps(body).encode()
    for attempt in range(retries + 1):
        req = urllib.request.Request(API.format(model=model), data=data, method="POST",
                                     headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            detail = e.read()[:300].decode(errors="replace")
            if (e.code == 429 or e.code >= 500) and attempt < retries:
                time.sleep(3 + random.random() * 2)
                continue
            raise StageError(f"mood: Gemini HTTP {e.code} on {what}: {detail}")
        except (urllib.error.URLError, TimeoutError) as e:  # connection error or read timeout: transient
            if attempt < retries and not (paid and isinstance(e, TimeoutError)):
                time.sleep(3 + random.random() * 2)
                continue
            raise StageError(f"mood: Gemini unreachable on {what}: {getattr(e, 'reason', e)}")
    raise StageError(f"mood: Gemini kept failing on {what}")


def judge(key: str, prompt: str, k: int) -> tuple[bool, str]:
    model = os.environ.get("GEMINI_TEXT_MODEL", "gemini-3.5-flash")
    res = call(key, model, {
        "contents": [{"parts": [{"text": JUDGE.format(prompt=prompt)}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": {
            "type": "OBJECT", "properties": {"real_subject": {"type": "BOOLEAN"}, "why": {"type": "STRING"}},
            "required": ["real_subject", "why"]}}}, f"judge for shot {k}", 30, 1)
    try:
        verdict = json.loads(res["candidates"][0]["content"]["parts"][0]["text"])
        return bool(verdict["real_subject"]), str(verdict["why"])[:200]
    except (KeyError, IndexError, ValueError) as e:
        raise StageError(f"mood: judge for shot {k} returned no verdict ({type(e).__name__}); shot not generated")


def generate(key: str, prompt: str, k: int) -> bytes:
    res = call(key, image_model(), {
        "contents": [{"parts": [{"text": prompt + STYLE}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16", "imageSize": "2K"}}},
        f"image for shot {k}", 120, 1, paid=True)
    for cand in res.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                return base64.b64decode(inline["data"])
    reason = res.get("promptFeedback", {}).get("blockReason") or (res.get("candidates") or [{}])[0].get("finishReason")
    raise StageError(f"mood: Gemini returned no image for shot {k} ({reason})")


@timed
def run(vdir: Path):
    ep = load_episode(vdir)
    shots = [(k, sh) for k, sh in enumerate(ep["shots"], 1) if sh.get("kind") == "mood"]
    out = vdir / "assets" / "mood"
    record = read_json(out / "mood.json", default={})
    counts = {"generated": 0, "cached": 0, "refused": 0}
    todo = []
    for k, sh in shots:
        if mood_file(vdir, sh["prompt"]).exists():
            counts["cached"] += 1
        else:
            todo.append((k, sh))
    refused = []
    if todo:
        key = need_key("GEMINI_API_KEY", "mood")
        out.mkdir(parents=True, exist_ok=True)
        try:
            # judge every prompt first: one refusal stops the stage before any image is paid for
            for k, sh in todo:
                real, why = judge(key, sh["prompt"], k)
                if real:
                    counts["refused"] += 1
                    record[str(k)] = {"prompt": sh["prompt"], "status": "refused:real_subject", "why": why}
                    refused.append(f"shot {k}: {why}")
            for k, sh in ([] if refused else todo):
                png = generate(key, sh["prompt"], k)
                mood_file(vdir, sh["prompt"]).write_bytes(png)
                counts["generated"] += 1
                record[str(k)] = {"prompt": sh["prompt"], "status": "generated", "model": image_model(),
                                  "file": mood_file(vdir, sh["prompt"]).name}
                print(f"mood: shot {k} generated")
        except Exception as e:  # noqa: BLE001 - re-raised with the images already paid for
            msg = str(e) if isinstance(e, StageError) else f"mood: {type(e).__name__}: {e}"
            raise StageError(msg, units={"gemini_images": counts["generated"]}) from e
        finally:  # paid images are recorded even when a later shot fails
            write_json(out / "mood.json", record)
            update_video(vdir, mood=counts)
    else:
        update_video(vdir, mood=counts)
    if refused:
        raise StageError("mood: refused:real_subject (a generated image of a real person or event) on " + " | ".join(refused),
                         units={"gemini_images": counts["generated"], "refused": counts["refused"]})
    return {"status": "ok" if todo else "cached", "gemini_images": counts["generated"]}
