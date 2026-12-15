---
spec: SPEC-desktop-launch-film
status: closing              # draft | approved | in_progress | closing | done
owner_repos: [aura-content-studio]
arch_docs: [ARCH-video-studio.md]
profile: Resilient
created: 2026-12-15
---

# SPEC: Aura Desktop launch film (43 s premium recut)

## 0. The story and the class it belongs to

The 63.6 s trailer reads like a tour of features. Each beat starts on a fresh window, a label
announces the feature ("Autocomplete", "Writing Assist"), the trick plays, the screen fades to
black, and the next one starts from scratch. Nine resets in a minute. The first 3 s are six grey
generic tiles, so nothing real shows up until second 3, and Aura's own UI only at about 8 s.

Right now `compositions/film.html` holds eight separate `.beat` blocks. Each has its own camera,
fades out over 150 ms, leaves the frame empty for 50 ms, then the next fades in. Captions sit in
a top-left band as eyebrow plus headline, and they name features.

What I want to do is make it one evening on one desktop. It's 6 PM and a student has a lab
report due. Every window lives on one big canvas, and a single camera travels across it, so each
moment hands off to the next instead of cutting. The data Aura pastes into the sheet becomes the
chart they circle later. The meeting that sets the deadline is the one the message asks to move.
The film opens on the payoff, mid-action: the student's own sentence, and the Operator already
filling the sheet. It ends with every window folding back into the Aura edge it came from,
then the CTA.

Why it should work: people remember a story that has stakes and a finish. Real windows, real Aura
components and one moving camera are what make product films feel expensive. Effects don't.

| Shape | Example | Wanted output | Fires? |
|---|---|---|---|
| new film, new slug | `videos/2026-12-15-desktop-launch-film/` | 43 s 1920x1080, one-canvas camera, story order | yes |
| original trailer | `videos/2026-12-14-desktop-trailer/**` | byte for byte unchanged | MUST NOT |
| other videos, `tools/studio.py`, shared assets | any | unchanged (no tool change needed) | MUST NOT |
| an Aura UI the app does not have | e.g. an answer card for circle to ask, a "Sent" state | never drawn | MUST NOT |
| real screenshots | `assets/screens/*.png` | copied unchanged from the original's `capture/` | MUST NOT be edited |
| music committed to git | `assets/music/*` | gitignored, never committed | MUST NOT |

## 1. ASCII block diagram
```
 2026-12-14-desktop-trailer/capture/*  (real, LFS)       [unchanged]
        |  * recipes/prepare.py of the NEW video copies them unchanged
        v
 2026-12-15-desktop-launch-film/
   assets/screens, assets/live                  *
   compositions/film.html   * ONE #world canvas 3840x2160, all windows placed once,
        |                     one camera tween list (#cam) walks it; no per-beat fades
   compositions/endcard.html * fold-to-edge close + CTA
   recipes/sfx.py           * synthesized clicks, keys, whooshes, sub hits on beat frames -> assets/music/sfx.mp3
   recipes/music.py         * song_570 re-cut so its lift lands on frame 90 (3.0 s)
        |  studio.py check / snapshot / render / review   (unchanged tool)
        v
 renders/landscape-1920x1080.mp4  -> review contact.png + phone.png -> critic -> fixes
```

## 2. End-to-end data flow (the film, frame by frame at 30 fps)
1. `python video-studio/tools/studio.py new 2026-12-15-desktop-launch-film --from 2026-12-14-desktop-trailer`.
2. Copy `capture/` from the original (same LFS objects); `studio.py prepare` copies them into `assets/`.
3. Beat map as planned (the built timings are in the video README beat table), 43.0 s, one continuous camera, captions as one kinetic line per beat (5 words or fewer):

| Time | Frame | What you see (real UI in bold) | Line | Sound |
|---|---|---|---|---|
| 0.0 | 0 | Close on the typed task (white on black, big), "Copy the week 1 to 8 results..." typing fast | (the task is the text) | key ticks |
| 1.2 | 36 | **Desktop task card** snaps in, camera pulls back fast: teal Operator cursor is already moving across lab notes | Say it once. | sub hit, whoosh |
| 3.0 | 90 | rows copy, the sheet fills cell by cell, card goes 0, 1, 2 verified | It does the busywork. | music lift, cell ticks |
| 7.5 | 225 | email to Emma drafts itself; card says Checking; the result holds: full sheet + draft, not sent | Done. Checked. Not sent. | soft chime |
| 10.5 | 315 | camera glides right inside the same mail window: you add a line, **ghost text**, Tab | It finishes your sentence. | Tab click, sweep |
| 14.0 | 420 | camera tilts down to the call window: Emma and You, Leave; flips into the **real Meetings page** summary | No bot joined. Notes anyway. | click, flip whoosh |
| 19.0 | 570 | glide left to the group doc: messy line, **Writing Assist** Fix grammar, Replace | Typos gone. Tone right. | click, sweep |
| 23.0 | 690 | slide to group chat: Ctrl+Win, the real **dictation pill** to a voice clip, gray raw words, clean line lands | Talk. It types clean. | mic up, land |
| 27.5 | 825 | back to the sheet from 0:03, now a chart: Win+Alt, ink circles the week 5 dip, the **real lens** lights | Ask about anything on screen. | ink draw, lens glow |
| 32.0 | 960 | camera falls into the night-before: **mock interview** setup, Join, practice room, follow-up caption | Practice the hard part. | room tone |
| 37.0 | 1110 | every window on the canvas pulls into the **real right-edge lens** (callback to the open) | One AI. Your whole desktop. | reverse whoosh, sub |
| 39.0 | 1170 | end card: icon, Aura, "Your desktop AI agent.", Windows and macOS badges, CTA pill "Get Aura Desktop", URL auravoiceapp.com/desktop, held 4 s | | music out 2 s |

4. Type: Outfit 600 lines at 84 px, word-by-word rise with 45 ms stagger, bottom left over a soft
   shadow (no hard top band). Geist Mono time stamp on a dark pill in the corner as the only
   recurring graphic; it ticks forward with the story (6:02 PM, 6:48, 6:52, 6:53, 7:10, then "NEXT MORNING,
   9:00 AM"), matching the Meetings screenshot (Dec 14, 6:21 PM). Teal stays reserved for Aura UI.
5. Camera: `#world` transforms only (translate + scale), `expo.inOut` travels of 0.6 to 0.9 s with
   a 2 to 4 px motion blur on the move (CSS `filter: blur` keyed to the travel), a slow 1.00 to 1.03
   drift on every hold so nothing is ever static. No fades between beats.
6. Sound: `recipes/sfx.py` writes `assets/music/sfx.mp3` from the beat table above (synthesized, our
   license). `recipes/music.py` cuts song_570 so the lift lands at 3.0 s. Both play from `index.html`.
7. `studio.py check`, `snapshot` at every beat and every camera move (landscape), render, `review`,
   then look at `contact.png` and `phone.png` (360 px, the phone-feed size), plus 1:1 crops at full
   resolution of each beat. Critic pass by a fresh agent, fix the 3 worst, re-render. Repeat until
   the critic's worst item is detail, not structure.

## 3. Latency and storage budget
| Stage | Budget | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| render 43 s, 1080p | under 10 min | about 4 min (render2, render3) | compositions, 8 PNGs, 2 MP4s | 1 MP4 (renders/ is gitignored, like other videos) | `.build/` |
| review | 15 s | unmeasured | 1 MP4 | 2 PNGs (gitignored) | none |
| sfx.py | 5 s | unmeasured | none | sfx.mp3 (gitignored) | none |
Viewer runtime 63.6 s before, 43.0 s after.

## 4. Resilience matrix
| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| studio.py render (HyperFrames) | Resilient (local) | none | none | none | Ctrl+C | CLI output |
| music.py (song_570 local only) | FastFail | n/a | 0 | `studio.py render --silent`: drops only `<audio id="music">`, the SFX track stays; `music.file` stays `assets/music/bed.mp3` | | `missing <path>: the ad-kit song is local only` |
| sfx.py | FastFail | n/a | 0 | none | | numpy/ffmpeg error kept |

## 5. Non-obvious edge cases
1. The song is not in this cloud session (music is never committed). I render here with
   `--silent`, which removes only `<audio id="music">`; the SFX is a second `<audio id="sfx">` that
   `build` copies with `assets/`. On your PC `recipes/prepare.py` rebuilds `bed.mp3` and a plain render
   mixes both. No tool change.
2. One canvas means every window is in the DOM the whole film. `check`'s layout pass will flag
   overlaps off camera; windows carry `data-layout-allow-overlap` as the original does, and
   anything outside the viewport at a given time is not on screen (camera crop), which stills prove.
3. Continuity: the Meetings screenshot says "Friday's presentation" and the Writing Assist
   screenshot moves it "to Monday". In this order that is the story (meeting sets Friday, then you
   ask to move it). No screenshot edit.

## 6. Cross-repo impact
- None. Aura-Desktop screenshots are reused unchanged; no new capture.
- Product truth checked against the original README refs: Desktop task card, ghost text, Writing
  Assist, dictation pill, circle to ask (voice answer, no card), no-bot meetings
  (`meetingCopy.ts:44`), mock interviews (Beta).

## 7. UI
- No app UI changes. Film only.

## 8. Verification plan
- `studio.py check 2026-12-15-desktop-launch-film`, `snapshot --at` every beat and move, `render`,
  `review`. Look at every still at full resolution and at 360 px. Critic pass logged in the README.
- Original untouched: `git diff --stat -- video-studio/videos/2026-12-14-desktop-trailer` empty.
- Test policy: no app code changes, so no npm suites.

## 9. Acceptance criteria
- [x] New slug renders to `renders/landscape-1920x1080.mp4`, 1920x1080, 30 fps, 43.0 s (`review` exit 0; runs/render4.log).
- [x] Real Aura UI on screen by 1.3 s (task card snaps in at the 1.25 s cut, desk live behind the hook from frame 0); no generic tiles.
- [x] No fade-to-empty between story beats; every move is a camera move on one canvas (stills and contact.png; review pace counts 3 cuts in 43 s).
- [x] Lines 84 px, 5 words or fewer, readable on `phone.png`; payoffs pushed (ghost text 2.12x, Meetings 2.5x). App screenshots keep their own type sizes, and the 0.5x close shows windows as images (check `text_below_floor` lists them).
- [x] SFX synced from the film's own cue list (recipes/cues.js, 266 cues); music.py re-cut for frame 90 (unverified here: the song is local to the owner's PC).
- [x] Every pixel edit logged in the new README and `video.json`; open items carried over.
- [x] Original trailer folder unchanged (`git diff --stat` empty).
- [x] Critic passes 1 and 2 recorded; their worst items fixed (one rejected with reason) and re-rendered (pass 3).
- [x] `tej-core:evaluator` PASSED (after one REJECTED: pixel-edit log fixed).

## Open items carried and new
- Music license (song_570) unverified: do not publish until confirmed.
- macOS badge vs Mac download availability (Aura-Web desktop page); confirm before posting.
- Writing Assist and mock interviews are Beta; Autocomplete and Writing Assist Windows only; no tags (owner 2026-12-14).
- CTA: the promo skill bans "Download/Try now" text, a Play Store rule. This film is for X and
  LinkedIn, so "Get Aura Desktop" plus the URL. If the cut goes to Play, swap the pill for the URL alone.
- CLAUDE.md "never claim autonomous clicking or computer control" governs the dormant Next.js app;
  the Operator (a real shipped feature, card says "working on this computer") stays as in the
  original. Flagged so you can veto.
