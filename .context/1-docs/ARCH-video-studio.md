# ARCH: Video studio (code-built promo videos)

Scope: `video-studio/`, the pipeline that turns real phone or desktop captures into Play Store,
Reels/Shorts/TikTok videos and the Play feature graphic, rendered with HyperFrames. Independent
of the Next.js app. Resilience profile: **Resilient** (offline local tooling, user-run renders).
Sources: `video-studio/README.md`, `video-studio/studio.json`, `video-studio/tools/studio.py`,
`.claude/skills/aura-promo-video/SKILL.md`, read 2026-11-23.

## 1. ASCII Block Diagram
```
[Phone over adb]  screenrecord / screencap
        |
        v
 videos/<slug>/capture/        (raw, LFS)
        |  recipes/prepare.py  (ffmpeg trims, tools/patchlib.py text patches)
        v                      studio.py prepare <slug>
 videos/<slug>/assets/screens/ (LFS)
        |
        v
 videos/<slug>/compositions/*  one scene set, `layout` variable picks 16:9 or 9:16
        |  studio.py check | snapshot | preview | render
        v
 video-studio/.build/<format>/  (throwaway HyperFrames project per format, pinned 0.9.77)
        v
 videos/<slug>/renders/  landscape-1920x1080.mp4, vertical-1080x1920.mp4, feature-graphic (LFS)
        |
        v
 studio.py review  -> videos/<slug>/.snapshots/review/<format>/{contact,phone}.png
        |              + ffprobe size/fps/duration vs video.json (exit 1 on mismatch)
        |              -> critic pass (fresh agent) -> WHERE/PROBLEM/CHANGE/KEEP fixes
        v
 studio.py catalog -> video-studio/CATALOG.md
```

## 2. End-to-End User Data Flow
1. `studio.py new <slug> --from <slug>` (`tools/studio.py:cmd_new`): copies scenes, roots, feature
   graphic and recipe, never captures, screens, renders or music.
2. Capture per `video-studio/docs/capture.md` (demo account, Do Not Disturb, no personal data).
3. `studio.py prepare` (`cmd_prepare`) runs the video's `recipes/prepare.py`.
4. `studio.py check` (`cmd_check`), `snapshot` (`cmd_snapshot`), `preview` (`cmd_preview`): contrast, layout and
   vertical safe area (top 270 px, bottom 384 px, type floor 28 px, `studio.json`).
5. `studio.py render` (`cmd_render`) assembles `.build/` per format and runs the pinned CLI;
   `catalog` rewrites `CATALOG.md`.
6. `studio.py review` (`cmd_review`): ffprobe each rendered MP4 against `formats.<f>.size`,
   `studio.json` `fps` and `duration_s` (per format if set, else the video's), then ffmpeg tiles a
   contact sheet (1 frame/s) and a phone sheet (1 frame/3 s, 360 px) into gitignored `.snapshots/`.
   Stills are skipped; an unrendered format is reported, and fails only when named with `--format`.
   The critic pass and fix format are in `docs/scene-authoring.md` (Review after render).

## 3. Latency & DB/Storage Read-Write Budget
| Stage | Budget ms | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| render per format | user-run | unmeasured | compositions, screens, fonts | renders/ | `.build/` (gitignored) |
| review per 40 s format | 15000 | about 10 s (buddy-keyboard, 2026-12-08) | 1 MP4 | 2 PNGs in `.snapshots/review/` (gitignored) | none |

## 4. Resilience Profile
| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| HyperFrames CLI via studio.py | Resilient (local) | none | none | none | Ctrl+C | CLI output |
| prepare recipe | Resilient (local) | none | none | none | | recipe fails if any frame matches no patch state |
| ffprobe / ffmpeg in `review` | Resilient (local) | none | none | none | Ctrl+C | `studio: <format>: ffmpeg failed making <sheet> (<code>)`, ffprobe stderr kept |
| ffmpeg or ffprobe not on PATH | FastFail | n/a | none | none | | `studio: <tool> not on PATH; install ffmpeg` |

## 5. Non-Negotiable Invariants, Micro-Rules & Must-Not-Fire Edge Cases
- Real app only: rename, re-time or remove real UI, never invent it; log every pixel edit in the
  video README and `video.json` `pixel_edits`.
- Scene roots carry no `data-width`/`data-height` (lessons-learnt 2026-11-21); one root per
  HyperFrames project, so `studio.py` builds per format.
- Patches cover descenders and the union of text rows across every frame (`docs/pixel-patching.md`).
- Never show a desktop-only feature in a phone video, and vice versa.
- Music is never committed (`.gitignore` `videos/*/assets/music/`); unverified license means do
  not publish. Renders, captures and fonts go through Git LFS (`.gitattributes`).
- Promo video: real app within 10 s, captions on every beat, no "Download/Try now" text, end card
  2 s or more. Feature graphic: no device frames, badges or superlatives, no pure white/black
  ground, 24-bit no alpha (`docs/store-rules.md`).
