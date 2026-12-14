"""Aura video studio CLI.

Every video lives in video-studio/videos/<YYYY-MM-DD-slug>/ and is described by its video.json.
This script assembles a throwaway HyperFrames project per format under video-studio/.build/ (so
one set of scene files serves 16:9, 9:16 and the feature graphic), then runs the pinned
HyperFrames CLI against it.

  python video-studio/tools/studio.py new <slug> --from <existing-slug>
  python video-studio/tools/studio.py prepare <slug>            # raw captures -> assets/screens
  python video-studio/tools/studio.py check <slug> [--format F]
  python video-studio/tools/studio.py snapshot <slug> --format F --at 0,2.5,6
  python video-studio/tools/studio.py preview <slug> --format F
  python video-studio/tools/studio.py render <slug> [--format F] [--silent]
  python video-studio/tools/studio.py review <slug> [--format F]  # contact + phone sheets, export check
  python video-studio/tools/studio.py catalog                   # regenerate CATALOG.md
  python video-studio/tools/studio.py explain new <slug> --topic "..."   # explainer folder from topics.txt
  python video-studio/tools/studio.py explain draft <slug>               # brief.json -> RunPod -> 3 samples (SPEC-scriptgen)
  python video-studio/tools/studio.py explain gate <slug> [--script]     # every claim must come from the brief
  python video-studio/tools/studio.py explain pod-setup                  # one time: fill the RunPod network volume
  python video-studio/tools/studio.py explain run <slug> [--from STAGE] [--no-render]
  python video-studio/tools/studio.py verdict <slug> yes|no --reason "..."
  python video-studio/tools/studio.py results <slug> --platform youtube --hold3 64 --watch 52 --views 1200

F is one of the formats declared in video.json (landscape, vertical, feature-graphic) or "all".
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import date
from fractions import Fraction
from pathlib import Path

STUDIO = Path(__file__).resolve().parent.parent
VIDEOS = STUDIO / "videos"
SHARED = STUDIO / "shared"
BUILD = STUDIO / ".build"
CONFIG = json.loads((STUDIO / "studio.json").read_text(encoding="utf-8"))
SLUG_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(-[a-z0-9]+)*$")
REQUIRED_KEYS = ("slug", "title", "status", "app", "formats", "duration_s", "music", "deliverables")


def die(msg: str) -> None:
    sys.exit(f"studio: {msg}")


# ------------------------------------------------------------------------------- video.json
def load_video(slug: str) -> tuple[Path, dict]:
    vdir = VIDEOS / slug
    meta_path = vdir / "video.json"
    if not meta_path.exists():
        die(f"no video at {vdir} (expected video.json). Existing: {', '.join(list_slugs()) or 'none'}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED_KEYS if k not in meta]
    if missing:
        die(f"{meta_path} is missing {missing}")
    if meta["slug"] != slug:
        die(f"{meta_path}: slug '{meta['slug']}' does not match its folder '{slug}'")
    for name, fmt in meta["formats"].items():
        root = vdir / fmt["root"]
        if not root.exists():
            die(f"format '{name}' points at {fmt['root']}, which does not exist")
    return vdir, meta


def list_slugs() -> list[str]:
    return sorted(p.name for p in VIDEOS.iterdir() if (p / "video.json").exists()) if VIDEOS.exists() else []


def pick_formats(meta: dict, fmt: str | None) -> list[str]:
    names = list(meta["formats"])
    if fmt in (None, "all"):
        return names
    if fmt not in names:
        die(f"unknown format '{fmt}'. This video has: {', '.join(names)}")
    return [fmt]


# ------------------------------------------------------------------------------- build
def reset_dir(path: Path) -> None:
    """Empty a build folder. On Windows a just-finished HyperFrames/Chrome process can hold the
    folder handle for a moment, so retry, then fall back to clearing its contents in place."""
    for _ in range(6):
        try:
            if path.exists():
                shutil.rmtree(path)
            path.mkdir(parents=True)
            return
        except PermissionError:
            time.sleep(0.5)
    for child in path.iterdir():
        shutil.rmtree(child) if child.is_dir() else child.unlink()


def build(slug: str, fmt: str, silent: bool = False) -> Path:
    """Assemble .build/<slug>-<fmt>/ : the format's root as index.html plus scenes and assets."""
    vdir, meta = load_video(slug)
    spec = meta["formats"][fmt]
    out = BUILD / f"{slug}-{fmt}"
    reset_dir(out)

    html = (vdir / spec["root"]).read_text(encoding="utf-8")
    if (vdir / "compositions").exists() and spec.get("kind") != "still":
        shutil.copytree(vdir / "compositions", out / "compositions")
    assets = out / "assets"
    if (vdir / "assets").exists():
        shutil.copytree(vdir / "assets", assets)
    else:
        assets.mkdir()
    shutil.copytree(SHARED / "fonts", assets / "fonts", dirs_exist_ok=True)
    for f in (SHARED / "brand").iterdir():
        shutil.copy2(f, assets / f.name)

    if 'id="music"' in html:
        music = meta["music"]
        src = (vdir / music["file"]) if music.get("file") else None
        if src and src.exists():
            shutil.copy2(src, assets / "music.mp3")
        elif silent:
            html = re.sub(r'\s*<audio id="music"[^>]*></audio>', "", html)
            print(f"studio: building {fmt} WITHOUT music (--silent)")
        else:
            die(f"music file '{music.get('file')}' is missing. Music is never committed (license per track); "
                f"put the track at {vdir / (music.get('file') or 'assets/music/<track>.mp3')} or pass --silent.")

    (out / "index.html").write_text(html, encoding="utf-8")
    (out / "hyperframes.json").write_text(json.dumps({
        "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
        "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
        "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
        "media": {"autoProxy": True},
        "authoringSkill": "hyperframes",
    }, indent=2), encoding="utf-8")
    (out / "meta.json").write_text(json.dumps({"id": f"{slug}-{fmt}", "name": f"{slug}-{fmt}"}), encoding="utf-8")
    (out / "package.json").write_text(json.dumps({"name": f"{slug}-{fmt}", "private": True, "type": "module"}),
                                      encoding="utf-8")
    return out


def hyperframes(project: Path, *args: str) -> int:
    npx = shutil.which("npx") or die("npx not found; install Node.js 22+")
    cmd = [npx, "--yes", f"hyperframes@{CONFIG['hyperframes_version']}", *args]
    print("studio: $", " ".join(cmd[1:]), f"  (in {project.relative_to(STUDIO.parent)})")
    return subprocess.call(cmd, cwd=project)


# ------------------------------------------------------------------------------- commands
def cmd_new(a):
    if not SLUG_RE.match(a.slug):
        die("slug must be YYYY-MM-DD-kebab-name, e.g. 2026-12-03-reels-memory")
    dst = VIDEOS / a.slug
    if dst.exists():
        die(f"{dst} already exists")
    src_dir, src_meta = load_video(a.from_slug)
    keep = ["index.html", "vertical.html", "compositions", "feature-graphic", "recipes"]
    dst.mkdir(parents=True)
    for name in keep:
        p = src_dir / name
        if p.is_dir():
            shutil.copytree(p, dst / name)
        elif p.exists():
            shutil.copy2(p, dst / name)
    for d in ("capture", "assets/screens", "assets/music", "renders"):
        (dst / d).mkdir(parents=True, exist_ok=True)
    meta = {**src_meta, "slug": a.slug, "title": a.title or a.slug, "status": "draft",
            "created": date.today().isoformat(), "deliverables": {}, "pixel_edits": []}
    (dst / "video.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (dst / "README.md").write_text(
        f"# {meta['title']}\n\nStatus: draft. Copied from `{a.from_slug}`.\n\n"
        "## Brief\n\n## Beat table\n\n| Time | Real screen | Caption |\n|---|---|---|\n\n"
        "## Pixel edits\n\n| Screen | Edit | Why |\n|---|---|---|\n\n## Decisions\n", encoding="utf-8")
    print(f"studio: created {dst}\n  next: capture raw screens into capture/, adapt recipes/prepare.py, "
          f"then `studio.py prepare {a.slug}`")


def cmd_prepare(a):
    vdir, _ = load_video(a.slug)
    recipe = vdir / "recipes" / "prepare.py"
    if not recipe.exists():
        die(f"{recipe} not found")
    sys.exit(subprocess.call([sys.executable, str(recipe)]))


def cmd_check(a):
    _, meta = load_video(a.slug)
    worst = 0
    for f in pick_formats(meta, a.format):
        worst = max(worst, hyperframes(build(a.slug, f, silent=True), "check"))
    sys.exit(worst)


def cmd_snapshot(a):
    _, meta = load_video(a.slug)
    vdir = VIDEOS / a.slug
    for f in pick_formats(meta, a.format):
        out = vdir / ".snapshots" / f
        project = build(a.slug, f, silent=True)
        args = ["snapshot", "--no-end", "-o", str(out)] + (["--at", a.at] if a.at else ["--review"])
        hyperframes(project, *args)
        print(f"studio: stills in {out}")


def cmd_preview(a):
    _, meta = load_video(a.slug)
    f = pick_formats(meta, a.format)[0]
    sys.exit(hyperframes(build(a.slug, f, silent=a.silent), "preview"))


def cmd_render(a):
    vdir, meta = load_video(a.slug)
    renders = vdir / "renders"
    renders.mkdir(exist_ok=True)
    for f in pick_formats(meta, a.format):
        spec = meta["formats"][f]
        project = build(a.slug, f, silent=a.silent)
        if spec.get("kind") == "still":
            shot = project / "_still"
            if hyperframes(project, "snapshot", "--at", "0", "--no-end", "-o", str(shot)):
                die(f"{f}: snapshot failed")
            png = sorted(shot.glob("*.png"))[0]
            from PIL import Image  # local import: only stills need Pillow
            im = Image.open(png).convert("RGB")  # store art must be 24-bit, no alpha
            w, h = spec["size"]
            if im.size != (w, h):
                die(f"{f}: rendered {im.size}, expected {w}x{h}")
            stem = renders / spec["output"]
            im.save(stem.with_suffix(".png"))
            im.save(stem.with_suffix(".jpg"), quality=95)
            print(f"studio: wrote {stem.with_suffix('.png').name} and .jpg")
        else:
            out = renders / spec["output"]
            code = hyperframes(project, "render", "-q", "delivery", "--video-frame-format", "png",
                               "--skill=hyperframes", "-o", str(out))
            if code:
                die(f"{f}: render failed ({code})")
    print("studio: done. Update video.json deliverables/status, then `studio.py catalog`.")


def ffmpeg_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        die(f"{name} not on PATH; install ffmpeg")
    return str(path)


def probe(mp4: Path) -> tuple[int, int, Fraction, float]:
    """Width, height, frame rate and duration of a rendered MP4, read with ffprobe."""
    out = subprocess.run(
        [ffmpeg_tool("ffprobe"), "-v", "error",
         "-select_streams", "v:0", "-show_entries", "stream=width,height,avg_frame_rate:format=duration",
         "-of", "json", str(mp4)], capture_output=True, text=True)
    if out.returncode:
        die(f"ffprobe failed on {mp4} ({out.returncode}): {out.stderr.strip()}")
    info = json.loads(out.stdout)
    if not info.get("streams"):
        die(f"{mp4} has no video stream")
    s = info["streams"][0]
    return s["width"], s["height"], Fraction(s["avg_frame_rate"]), float(info["format"]["duration"])


def sampled_count(fmt: str, mp4: Path, every_s: int) -> int:
    """How many frames ffmpeg's fps=1/every_s filter really emits for this file. Counted, not
    predicted: its rounding at the end of the stream does not follow the duration or nb_frames."""
    out = subprocess.run([ffmpeg_tool("ffmpeg"), "-v", "error", "-i", str(mp4), "-an", "-vf", f"fps=1/{every_s}",
                          "-f", "framemd5", "-"], capture_output=True, text=True)
    if out.returncode:
        die(f"{fmt}: ffmpeg failed counting frames ({out.returncode}): {out.stderr.strip()}")
    return sum(1 for line in out.stdout.splitlines() if line and not line.startswith("#"))


def pace(mp4: Path, dur: float) -> str:
    """How often the picture changes: ffmpeg scene cuts above 0.25, the same filter used to measure the
    reference shorts (docs/style-visual-explainer.md). Slow pans and zooms are not counted as cuts."""
    out = subprocess.run([ffmpeg_tool("ffmpeg"), "-v", "info", "-i", str(mp4), "-an",
                          "-vf", "select='gt(scene,0.25)',showinfo", "-f", "null", "-"], capture_output=True, text=True)
    if out.returncode:
        return f"pace: unavailable (ffmpeg {out.returncode}: {out.stderr.strip()[-200:]})"
    cuts = [float(t) for t in re.findall(r"pts_time:([\d.]+)", out.stderr)]
    edges = [0.0] + cuts + [dur]
    longest = max((b - a, a) for a, b in zip(edges, edges[1:]))
    return (f"pace: {len(cuts)} cuts, avg shot {dur / (len(cuts) + 1):.1f} s, "
            f"longest hold {longest[0]:.1f} s (from {longest[1]:.1f} s)")


def sheet(fmt: str, mp4: Path, png: Path, every_s: int, width: int, cols: int) -> None:
    """Tile one frame every `every_s` seconds, each stamped with its second, into one image.
    Runs from STUDIO so the font path has no drive colon (a colon breaks the filter syntax)."""
    tiles = sampled_count(fmt, mp4, every_s)
    rows = -(-tiles // cols)
    font = (SHARED / "fonts" / "GeistMono-Medium.ttf").relative_to(STUDIO).as_posix()
    size = max(14, width // 12)
    vf = (f"fps=1/{every_s},scale={width}:-2,"
          f"drawtext=fontfile={font}:text='%{{eif\\:t\\:d}} s':x=6:y=6:fontsize={size}:"
          f"fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4,"
          f"tile={cols}x{rows}:padding=4:color=0x333333")
    code = subprocess.call([ffmpeg_tool("ffmpeg"), "-v", "error", "-y",
                            "-i", str(mp4), "-vf", vf, "-frames:v", "1", "-update", "1", str(png)], cwd=STUDIO)
    if code:
        die(f"{fmt}: ffmpeg failed making {png.name} ({code})")


def cmd_review(a):
    """Contact sheet (1 frame/s) and phone sheet (1 frame/3 s at 360 px) per rendered video format,
    plus an export check of size, fps and duration against video.json. Exit 1 on any mismatch."""
    vdir, meta = load_video(a.slug)
    fps_want = Fraction(CONFIG["fps"])
    failed = False
    for f in pick_formats(meta, a.format):
        spec = meta["formats"][f]
        if spec.get("kind") == "still":
            print(f"studio: {f}: still, skipped (render checks its size)")
            continue
        mp4 = vdir / "renders" / spec["output"]
        if not mp4.exists():
            print(f"studio: {f}: not rendered ({mp4.relative_to(vdir)} missing)")
            failed = failed or a.format == f
            continue
        w, h, fps, dur = probe(mp4)
        problems = []
        if [w, h] != list(spec["size"]):
            problems.append(f"size {w}x{h}, expected {spec['size'][0]}x{spec['size'][1]}")
        if fps != fps_want:
            problems.append(f"fps {fps}, expected {fps_want}")
        want_s = float(spec.get("duration_s", meta["duration_s"]))  # a cut-down format may set its own
        if abs(dur - want_s) > 1 / CONFIG["fps"]:
            problems.append(f"duration {dur:.2f} s, expected {want_s} s")
        out = vdir / ".snapshots" / "review" / f
        out.mkdir(parents=True, exist_ok=True)
        sheet(f, mp4, out / "contact.png", every_s=1, width=240, cols=8)
        sheet(f, mp4, out / "phone.png", every_s=3, width=360, cols=6)
        state = "EXPORT MISMATCH: " + "; ".join(problems) if problems else "export ok"
        print(f"studio: {f}: {w}x{h} {fps} fps {dur:.2f} s, {state}")
        print(f"studio:   {pace(mp4, dur)}")
        print(f"studio:   {(out / 'contact.png').relative_to(STUDIO.parent)}")
        print(f"studio:   {(out / 'phone.png').relative_to(STUDIO.parent)}")
        failed = failed or bool(problems)
    sys.exit(1 if failed else 0)


def cmd_catalog(_args):  # noqa: ARG001
    rows = []
    for slug in list_slugs():
        _, m = load_video(slug)
        fmts = ", ".join(f"{n} {'x'.join(map(str, s['size']))}" for n, s in m["formats"].items())
        files = "<br>".join(f"[`{Path(p).name}`](videos/{slug}/{p})" for p in m["deliverables"].values()) or "none yet"
        rows.append(f"| [`{slug}`](videos/{slug}/README.md) | {m['title']} | {m['status']} | "
                    f"{m['app']['name']} {m['app']['version']} | {m['duration_s']} s | {fmts} | {files} |")
    from explainer.pipeline import explainer_summary  # noqa: PLC0415
    text = ("# Video catalog\n\nGenerated by `python video-studio/tools/studio.py catalog` from each "
            "`videos/*/video.json`. Do not edit by hand.\n\n"
            "| Video | Title | Status | App build | Length | Formats | Deliverables |\n"
            "|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n" + explainer_summary())
    (STUDIO / "CATALOG.md").write_text(text, encoding="utf-8")
    print(f"studio: CATALOG.md lists {len(rows)} video(s)")


def cmd_explain(a):
    """Explainer pipeline (tools/explainer/, docs/explainer-pipeline.md)."""
    from explainer import pipeline  # noqa: PLC0415 - numpy, Pillow and Playwright load only for explainers
    if a.action == "next":
        print(pipeline.next_topic() or "explain: topics.txt has no untaken topic")
    elif a.action == "new":
        if not SLUG_RE.match(a.slug or "") or not a.topic:
            die("explain new <YYYY-MM-DD-slug> --topic \"...\"")
        pipeline.cmd_new(a.slug, a.topic, a.trigger)
    elif a.action == "pod-setup":
        from scriptgen import draft  # noqa: PLC0415
        sys.exit(draft.cmd_pod_setup())
    elif a.action in ("draft", "gate"):
        if not a.slug:
            die(f"explain {a.action} <slug>")
        load_video(a.slug)
        from explainer.common import StageError  # noqa: PLC0415
        from scriptgen import draft, gate  # noqa: PLC0415 - SPEC-scriptgen
        try:
            if a.action == "draft":
                sys.exit(draft.cmd_draft(a.slug))
            sys.exit(gate.cmd_gate_script(a.slug) if a.script else gate.cmd_gate_samples(a.slug))
        except StageError as e:
            die(f"explain {a.action}: {e}")
    else:
        if not a.slug:
            die("explain run <slug>")
        load_video(a.slug)
        sys.exit(pipeline.cmd_run(a.slug, a.start, not a.no_render))


def cmd_verdict(a):
    load_video(a.slug)
    from explainer import pipeline  # noqa: PLC0415
    pipeline.cmd_verdict(a.slug, a.verdict, a.reason or "")


def cmd_results(a):
    load_video(a.slug)
    from explainer import pipeline  # noqa: PLC0415
    pipeline.cmd_results(a.slug, a.platform, a.hold3, a.watch, a.views)


def main():
    ap = argparse.ArgumentParser(prog="studio.py", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new"); p.add_argument("slug"); p.add_argument("--from", dest="from_slug", required=True)
    p.add_argument("--title"); p.set_defaults(fn=cmd_new)
    p = sub.add_parser("prepare"); p.add_argument("slug"); p.set_defaults(fn=cmd_prepare)
    p = sub.add_parser("check"); p.add_argument("slug"); p.add_argument("--format"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("snapshot"); p.add_argument("slug"); p.add_argument("--format"); p.add_argument("--at")
    p.set_defaults(fn=cmd_snapshot)
    p = sub.add_parser("preview"); p.add_argument("slug"); p.add_argument("--format", default="landscape")
    p.add_argument("--silent", action="store_true"); p.set_defaults(fn=cmd_preview)
    p = sub.add_parser("render"); p.add_argument("slug"); p.add_argument("--format")
    p.add_argument("--silent", action="store_true", help="render without music when the track is absent")
    p.set_defaults(fn=cmd_render)
    p = sub.add_parser("review"); p.add_argument("slug"); p.add_argument("--format"); p.set_defaults(fn=cmd_review)
    p = sub.add_parser("catalog"); p.set_defaults(fn=cmd_catalog)
    p = sub.add_parser("explain", help="explainer pipeline: new, draft, gate, run, next, pod-setup")
    p.add_argument("action", choices=["new", "draft", "gate", "run", "next", "pod-setup"]); p.add_argument("slug", nargs="?")
    p.add_argument("--script", action="store_true", help="gate: judge videos/<slug>/script.md instead of the samples")
    p.add_argument("--topic"); p.add_argument("--trigger", default="session", choices=["session", "telegram"])
    p.add_argument("--from", dest="start", help="rerun from this stage"); p.add_argument("--no-render", action="store_true")
    p.set_defaults(fn=cmd_explain)
    p = sub.add_parser("verdict", help="record the owner's yes or no on an explainer")
    p.add_argument("slug"); p.add_argument("verdict", choices=["yes", "no"]); p.add_argument("--reason")
    p.set_defaults(fn=cmd_verdict)
    p = sub.add_parser("results", help="record a platform's numbers for a posted explainer")
    p.add_argument("slug"); p.add_argument("--platform", required=True, choices=["youtube", "instagram", "tiktok"])
    p.add_argument("--hold3", type=float, help="3 s hold or 'stayed to watch', percent")
    p.add_argument("--watch", type=float, help="average percent viewed"); p.add_argument("--views", type=int)
    p.set_defaults(fn=cmd_results)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
