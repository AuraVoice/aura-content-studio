"""`studio.py explain new|run|next` and `studio.py verdict|results`: the explainer pipeline's entry points.

run: lint -> proof -> voice -> mix -> words -> mood -> compose -> audio, then the existing
studio.py check, render and review, then score. Stops at the first failure with the stage and reason in
video.json (`status: failed`) and runs.jsonl. Stages whose inputs did not change log `cached`.
"""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

from . import audio, compose, lint, mix, mood, proof, voice, words
from .common import (STUDIO, TEMPLATE, TOPICS, VIDEOS, Clock, StageError, load_episode, log_run, read_json,
                     update_video, write_json)

STAGES = {"lint": lint.run, "proof": proof.run, "voice": voice.run, "mix": mix.run, "words": words.run,
          "mood": mood.run, "compose": compose.run, "audio": audio.run}
STUDIO_PY = STUDIO / "tools" / "studio.py"

EPISODE_SKELETON = {
    "topic": "",
    "voice": {"provider": "Fish Audio", "reference_id": "3df6f0a0b0f349dbb0f9425e50c36a5b",
              "name": "Documentary Narrator", "model": "s2.1-pro-free", "speed": 1.2, "tempo": 0.88},
    "sources": [],
    "lines": [],
    "shots": [],
    "stamps": [],
}

PIXEL_EDITS = [
    {"asset": "assets/proof/*-L*C*.png", "edit": "the quoted sentence wrapped in a yellow highlight before the screenshot",
     "why": "point at the line the claim rests on"},
    {"asset": "assets/proof/*.png", "edit": "fixed and sticky overlays removed (cookie banners, app prompts, donation banners)",
     "why": "they are not the source and covered it"},
    {"asset": "assets/mood/*.png", "edit": "generated (Nano Banana Pro), mood shots only, no real person or event",
     "why": "no source photo shows the idea"},
]


# ------------------------------------------------------------------ topics.txt
def topic_lines() -> list[str]:
    return TOPICS.read_text(encoding="utf-8").splitlines() if TOPICS.exists() else []


def next_topic() -> str | None:
    for line in topic_lines():
        s = line.strip()
        if s and not s.startswith("#") and not s.startswith("[taken"):
            return s
    return None


def mark_taken(topic: str, slug: str) -> None:
    """Rewrite the topic's line as '[taken <slug>] <topic>', or append it taken if it is not listed."""
    lines, done = topic_lines(), False
    for k, line in enumerate(lines):
        if line.strip() == topic.strip() and not done:
            lines[k] = f"[taken {slug}] {line.strip()}"
            done = True
    if not done:
        lines.append(f"[taken {slug}] {topic.strip()}")
    TOPICS.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ commands
def cmd_new(slug: str, topic: str, trigger: str) -> Path:
    vdir = VIDEOS / slug
    if vdir.exists():
        raise SystemExit(f"explain: {vdir} already exists")
    (vdir / "compositions").mkdir(parents=True)
    (vdir / "renders").mkdir()
    write_json(vdir / "episode.json", {**EPISODE_SKELETON, "topic": topic.split("|")[0].strip()})
    # vertical.html and story.html are placeholders until compose writes them from shared/explainer/
    (vdir / "vertical.html").write_text((TEMPLATE / "vertical.html").read_text(encoding="utf-8").replace("@DUR@", "10"),
                                        encoding="utf-8")
    write_json(vdir / "video.json", {
        "slug": slug, "title": topic.split("|")[0].strip(), "status": "draft", "kind": "explainer",
        "created": date.today().isoformat(), "topic": topic, "trigger": trigger,
        "campaign": "Explainer short (Reels, Shorts, TikTok), not an Aura ad. Fish voiceover, synthesized music.",
        "app": {"name": "none (explainer, no app screens)", "version": "n/a", "device": "n/a"},
        "duration_s": 10,
        "formats": {"vertical": {"root": "vertical.html", "size": [1080, 1920], "output": "vertical-1080x1920.mp4"}},
        "music": {"file": "assets/music/bed.mp3", "source": "synthesized by tools/explainer/audio.py, no samples",
                  "license": "original, owned: no third-party audio", "committed": False},
        "deliverables": {}, "style": "video-studio/docs/style-visual-explainer.md",
        "pixel_edits": PIXEL_EDITS,
        "review": {"owner_verdict": None, "reason": None, "date": None},
        "results": [],
    })
    (vdir / "README.md").write_text(
        f"# {topic.split('|')[0].strip()}\n\nExplainer built by `studio.py explain` from `episode.json` "
        "(docs/explainer-pipeline.md). Every other file here is generated; edit `episode.json` and rerun.\n\n"
        "## Pixel edits\n\n| Asset | Edit | Why |\n|---|---|---|\n"
        + "".join(f"| `{p['asset']}` | {p['edit']} | {p['why']} |\n" for p in PIXEL_EDITS)
        + "\n## Review\n\n| Date | Verdict | Reason |\n|---|---|---|\n", encoding="utf-8")
    mark_taken(topic, slug)
    print(f"explain: created {vdir.relative_to(STUDIO.parent)}; write episode.json, then `studio.py explain run {slug}`")
    return vdir


def studio(*args: str) -> int:
    return subprocess.call([sys.executable, str(STUDIO_PY), *args])


def score(vdir: Path) -> dict:
    """Facts about the cut, not a prediction of hold: what the first seconds show, pace, sourcing."""
    sys.path.insert(0, str(STUDIO / "tools"))
    import studio as studio_mod  # noqa: PLC0415 - studio.py is a script; imported only for pace()
    ep = load_episode(vdir)
    meta = read_json(vdir / "video.json")
    clock = Clock(read_json(vdir / "assets" / "voice" / "words.json"))
    end = meta["duration_s"]
    times = [0.0] + [clock.at(sh["at"], sh.get("offset", 0.0)) for sh in ep["shots"][1:]]
    lens = [b - a for a, b in zip(times, times[1:] + [end])]
    claims = meta.get("claims", {})
    mp4 = vdir / "renders" / "vertical-1080x1920.mp4"
    return {
        "duration_s": end,
        "first_cut_s": round(times[1], 2) if len(times) > 1 else None,
        "first_word_s": read_json(vdir / "assets" / "voice" / "words.json")[0]["start"],
        "shots": len(times), "avg_shot_s": round(statistics.mean(lens), 2), "longest_shot_s": round(max(lens), 2),
        "detector": studio_mod.pace(mp4, end) if mp4.exists() else "not rendered",
        "claims_sourced": claims.get("sourced", 0), "claims_total": sum(claims.values()),
        "mood_shots": sum(1 for sh in ep["shots"] if sh["kind"] == "mood"),
    }


def cmd_run(slug: str, start: str | None, render: bool) -> int:
    vdir = VIDEOS / slug
    if not (vdir / "episode.json").exists():
        raise SystemExit(f"explain: no episode.json in {vdir}")
    names = list(STAGES)
    if start and start not in names:
        raise SystemExit(f"explain: unknown stage {start!r}; stages: {', '.join(names)}")
    from scriptgen import gate, ledger  # noqa: PLC0415 - SPEC-scriptgen: no build without a passed gate
    blocked = gate.build_blocked(slug)
    if blocked:
        update_video(vdir, status="failed", failed_stage="gate", failed_reason=blocked)
        print(f"explain: FAILED at gate: {blocked}")
        return 1
    update_video(vdir, status="building", failed_stage=None, failed_reason=None)
    t_all = time.time()
    # lint always runs, also with --from: episode.json may have changed since the last full run
    for name in ["lint"] + [n for n in names[names.index(start) if start else 0:] if n != "lint"]:
        try:
            status = STAGES[name](vdir)
            print(f"explain: {name}: {status}")
        except StageError as e:
            update_video(vdir, status="failed", failed_stage=name, failed_reason=str(e)[:1500])
            print(f"explain: FAILED at {name}: {e}")
            return 1
    if not render:
        update_video(vdir, status="composed")
        return 0
    for step, args in (("check", ("check", slug)), ("render", ("render", slug)), ("review", ("review", slug))):
        t0 = time.time()
        code = studio(*args)
        log_run(vdir, step, "ok" if code == 0 else f"failed:exit {code}", time.time() - t0)
        if code:
            update_video(vdir, status="failed", failed_stage=step, failed_reason=f"studio.py {step} exited {code}")
            print(f"explain: FAILED at {step} (exit {code})")
            return 1
    t0 = time.time()
    try:
        sc = score(vdir)
    except Exception as e:  # noqa: BLE001 - recorded as the run's failure with its type
        msg = f"score: {type(e).__name__}: {e}"
        log_run(vdir, "score", f"failed:{msg[:300]}", time.time() - t0)
        update_video(vdir, status="failed", failed_stage="score", failed_reason=msg[:1500])
        print(f"explain: FAILED at score: {msg}")
        return 1
    log_run(vdir, "score", "ok", time.time() - t0)
    update_video(vdir, status="waiting_review", deliverables={"vertical": "renders/vertical-1080x1920.mp4"}, score=sc)
    log_run(vdir, "pipeline", "ok", time.time() - t_all)
    lrow = ledger.get(slug)
    if lrow and lrow.get("writer") and lrow.get("status") == "in_build":
        ledger.upsert(slug, status="rendered",
                      videos=[{"slug": slug, "duration_s": sc["duration_s"]}])
    studio("catalog")
    print(f"explain: done: {(vdir / 'renders' / 'vertical-1080x1920.mp4').relative_to(STUDIO.parent)}")
    return 0


def cmd_verdict(slug: str, verdict: str, reason: str) -> None:
    vdir = VIDEOS / slug
    meta = read_json(vdir / "video.json")
    today = date.today().isoformat()
    review = {**meta.get("review", {}), "owner_verdict": verdict, "reason": reason, "date": today}
    update_video(vdir, review=review, status="approved" if verdict == "yes" else "rejected")
    with (vdir / "README.md").open("a", encoding="utf-8") as f:
        f.write(f"| {today} | {verdict} | {reason or ''} |\n")
    log_run(vdir, "verdict", f"{'approved' if verdict == 'yes' else 'rejected'}", 0, reason=reason)
    from scriptgen import ledger  # noqa: PLC0415 - SPEC-scriptgen: the ledger row follows the video
    if ledger.get(slug):
        ledger.upsert(slug, verdict={"owner": verdict, "reason": reason or None, "date": today})
    studio("catalog")
    print(f"explain: {slug}: verdict {verdict}")


def cmd_results(slug: str, platform: str, hold3: float | None, watch: float | None, views: int | None) -> None:
    vdir = VIDEOS / slug
    meta = read_json(vdir / "video.json")
    row = {"platform": platform, "read": date.today().isoformat(), "views": views,
           "hold_3s_pct": hold3, "avg_viewed_pct": watch}
    results = [r for r in meta.get("results", []) if r["platform"] != platform] + [row]
    update_video(vdir, results=results, status="posted")
    log_run(vdir, "results", "ok", 0, **row)
    from scriptgen import ledger  # noqa: PLC0415 - SPEC-scriptgen: the ledger row follows the video
    lrow = ledger.get(slug)
    if lrow:
        posted = [p for p in lrow.get("posted") or [] if p.get("platform") != platform]
        posted.append({"platform": platform, "slug": slug, "date": row["read"], "note": "recorded by studio.py results"})
        lres = [r for r in lrow.get("results") or [] if r.get("platform") != platform] + [row]
        ledger.upsert(slug, posted=posted, results=lres, status="posted")
    studio("catalog")
    print(f"explain: {slug}: {platform} recorded: {json.dumps(row)}")


def explainer_summary() -> str:
    """Totals for CATALOG.md: made, approved, rejected by reason, posted, median hold and watch %."""
    rows = [read_json(p) for p in sorted(VIDEOS.glob("*/video.json"))]
    ex = [m for m in rows if m.get("kind") == "explainer"]
    if not ex:
        return ""
    holds = [r["hold_3s_pct"] for m in ex for r in m.get("results", []) if r.get("hold_3s_pct") is not None]
    watch = [r["avg_viewed_pct"] for m in ex for r in m.get("results", []) if r.get("avg_viewed_pct") is not None]
    rejected = [m["review"].get("reason") or "no reason" for m in ex if m.get("review", {}).get("owner_verdict") == "no"]
    by_trigger: dict[str, int] = {}
    for m in ex:
        by_trigger[m.get("trigger", "session")] = by_trigger.get(m.get("trigger", "session"), 0) + 1
    med = lambda xs: f"{statistics.median(xs):.0f}%" if xs else "n/a"  # noqa: E731
    return ("\n## Explainers\n\n"
            f"Made {len(ex)} ({', '.join(f'{k} {v}' for k, v in sorted(by_trigger.items()))}); "
            f"waiting {sum(m['status'] == 'waiting_review' for m in ex)}, "
            f"approved {sum(m.get('review', {}).get('owner_verdict') == 'yes' for m in ex)}, "
            f"rejected {len(rejected)}, failed {sum(m['status'] == 'failed' for m in ex)}, "
            f"posted {sum(bool(m.get('results')) for m in ex)}. "
            f"Median 3 s hold {med(holds)}, median average viewed {med(watch)}.\n"
            + "".join(f"- rejected: {re.sub(r'\\s+', ' ', r)[:120]}\n" for r in rejected)
            + scriptgen_summary())


def scriptgen_summary() -> str:
    """SPEC-scriptgen counters per writer: runs, pod failures, facts fixed rate, gate rejects, owner approvals."""
    from scriptgen import ledger  # noqa: PLC0415
    runs = [r for r in ledger.rows() if r.get("writer")]
    if not runs:
        return ""
    out = []
    for w in sorted({r["writer"] for r in runs}):
        rs = [r for r in runs if r["writer"] == w]
        total = sum(r.get("facts_total") or 0 for r in rs)
        fixed = sum(r.get("facts_fixed") or 0 for r in rs)
        verdicts = [r["verdict"]["owner"] for r in rs if r.get("verdict")]
        out.append(f"{w}: {len(rs)} runs, pod failed {sum(bool(r.get('pod_failed')) for r in rs)}, "
                   f"facts fixed {fixed}/{total}, gate rejected {sum(r.get('status') == 'rejected' for r in rs)}, "
                   f"approved {verdicts.count('yes')}/{len(verdicts)}")
    return "\nScript writers (scripts-ledger.jsonl): " + "; ".join(out) + ".\n"
