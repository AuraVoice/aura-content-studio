---
spec: SPEC-video-review-loop
status: closing
owner_repos: [aura-content-studio]
arch_docs: [ARCH-video-studio.md]
profile: Resilient
created: 2026-12-08
---

# SPEC: Review loop for rendered videos (borrowed from the 2.5D motion studio course)

## 0. The story and the class it belongs to
Problems in our videos turn up after the render, when someone finally looks at the MP4. Two of the
four video-studio lessons in `lessons-learnt.txt` (the 9:16 phone cut off at y=1080, and patch
leftovers that single-frame checks missed, both 2026-11-21) were found that way. Today the skill
just says "sample the rendered MP4s at 1 fps and look", every video does that its own way, and the
agent that built the scenes reviews its own work.

What I want to do is borrow the review loop from the course (source text:
`.context/4-scratchpad/ARTICLE-2.5d-motion-studio.md`, "How to build a 2.5D motion studio with Opus 5.5",
@Y0urDumble, 2026-10-27): one command that turns each render into two sheets and checks the export
against `video.json`, then a critic pass by a fresh agent that did not build the video, with every
fix written as WHERE / PROBLEM / CHANGE / KEEP so it cannot wander. Sheets are cheap and the critic
has no attachment to the scenes, so problems should surface before the owner sees anything.

Borrowed: contact sheet, phone-size sheet, ffprobe export check, critic-not-author pass, 4-field
fix format, beats and music cues written as frame numbers. Not borrowed: Blender, 2D characters,
story scripts, voiceover, earshot, range re-render (our `snapshot --at` already covers stills).

| Shape | Example input | Wanted output | Fires? |
|---|---|---|---|
| core | `studio.py review 2026-11-23-buddy-keyboard` after a render | `.snapshots/review/<format>/contact.png` and `phone.png` per video format, ffprobe line per format, exit 0 | yes |
| wrong export | a vertical render that is 1080x1080, or 25 fps, or 2 s shorter than `duration_s` | sheets still made, the mismatch printed, exit 1 | yes, fails |
| near miss 1 | `feature-graphic` (kind `still`) format | skipped with a note; stills are checked by `render`'s size check already | MUST NOT sheet or fail |
| near miss 2 | a format declared in `video.json` with no MP4 in `renders/` yet | reported as "not rendered", exit 1 only if `--format` named it | MUST NOT crash |
| near miss 3 | `check`, `snapshot`, `render`, `catalog` and every existing video | unchanged behaviour and files | MUST NOT change |

## 1. ASCII block diagram
```
renders/<format>.mp4 --(ffprobe)-------> *size / fps / duration vs video.json + studio.json
        |
        +--(ffmpeg fps=1, timestamp, tile)---> *.snapshots/review/<format>/contact.png
        +--(ffmpeg fps=1/3, 360 px, tile)----> *.snapshots/review/<format>/phone.png
                                                    |
                                      *critic agent (fresh, sheets + README beat table only)
                                                    |
                                      *3 worst fixes as WHERE/PROBLEM/CHANGE/KEEP
                                                    |
                    snapshot --at <fixed seconds>  ->  render  ->  review again
```

## 2. End-to-end data flow
1. `video-studio/tools/studio.py:cmd_review` (new): `load_video`, `pick_formats`; skip `kind: still`.
2. Per video format: `ffprobe -show_entries stream=width,height,avg_frame_rate:format=duration`
   on `renders/<spec.output>`; compare to `spec.size`, `studio.json` `fps`, `video.json`
   `duration_s` (tolerance one frame, 1/30 s).
3. Contact sheet: `fps=1`, scale to 240 px wide, `drawtext` of the second (font
   `shared/fonts/GeistMono-Medium.ttf`, passed by path so Windows ffmpeg needs no fontconfig),
   tiled 8 columns, rows = ceil(duration / 8). Phone sheet: `fps=1/3`, 360 px wide, 6 columns.
4. Prints one line per format and the sheet paths; exit 1 if any export check failed.
5. Docs: SKILL.md step 6 and `docs/scene-authoring.md` gain the critic pass, the fix format, the
   frame-numbered beat and cue table, and the README "Review passes" counters table.

## 3. Latency and storage budget
| Stage | Budget ms | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| review per 40 s format | 15000 | about 10 s per format (buddy-keyboard run, 2026-12-08) | 1 MP4 | 2 PNGs in gitignored `.snapshots/` | none |
Nothing new in git; no new stored data.

## 4. Resilience matrix
| Call | Profile | Timeout | Retries | Fallback chain | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| ffprobe / ffmpeg via subprocess | Resilient (local) | none | 0 | none | Ctrl+C | `studio: <format>: ffmpeg failed making <sheet> (<code>)`, ffmpeg stderr passes through |
| ffmpeg not on PATH | FastFail | n/a | 0 | none | | `studio: ffmpeg/ffprobe not on PATH` |

## 5. Non-obvious edge cases
1. Windows ffmpeg `drawtext` without `fontfile` fails on builds without fontconfig, and a `C:`
   path breaks the filter's `:` parsing. `sheet` runs ffmpeg from `video-studio/` and passes the
   font as a relative path, so there is no drive colon to escape.
2. adb captures are VFR (lessons-learnt 2026-11-23), but renders are HyperFrames CFR at 30 fps, so
   `fps=1` timestamps on a render match real time; review never runs on `capture/`.
3. The tile count cannot be predicted from the duration or `nb_frames`: on a 40.17 s render with
   1205 frames, ffmpeg's `fps=1` emits 40 frames (0 to 39 s) and `fps=1/3` emits 14. Predicting
   gave an empty last row. `sampled_count` counts what the filter really emits (one framemd5 pass,
   a few seconds), and rows are ceil(tiles / cols).
4. Found on first run: `2026-11-30-keyboard-2-23` in-app formats are 6.8 to 9.2 s while the video's
   `duration_s` is 40.15, so review flagged them. A format may now set its own `duration_s`; that
   video's `video.json` is left as is (not part of this task) and still reports the mismatch.

## 6. Cross-repo impact
None. Local tooling only.

## 7. UI (if any)
None.

## 8. Verification plan
- Run `studio.py review 2026-11-23-buddy-keyboard` (renders exist): look at both sheets, check the
  ffprobe lines match `video.json`.
- Run it on `2026-11-21-play-store-launch` with `--format feature-graphic` (must skip, exit 0).
- Run `studio.py check 2026-11-23-buddy-keyboard` before and after: same result.
- Counters (owner rule 5): each video README gets a "Review passes" table: pass number, sheets
  made, problems listed by the critic, fixed, rejected with reason, problems the owner found that
  the critic missed. First real use: the Aura Desktop Reels ad.
- Kill metric: if by 2027-01-15 the critic pass has caught nothing the owner did not spot first in
  the Aura Desktop ad and the next video, delete the critic step and keep only the sheets.

## 9. Acceptance criteria
- [x] `review` makes both sheets per video format, observed by opening them.
- [x] A wrong export (size, fps or duration) exits 1 with the reason.
- [x] Still formats are skipped; unrendered formats are reported, not crashed on.
- [x] `check`, `snapshot`, `render`, `catalog` unchanged.
- [x] SKILL.md, scene-authoring.md, README CLI list and ARCH-video-studio.md updated.
- [x] `tej-core:evaluator` PASSED (2026-12-08, third pass).
