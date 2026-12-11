---
spec: SPEC-visual-explainer-recut
status: in_progress      # approved by owner 2026-12-11
owner_repos: [aura-content-studio]
arch_docs: [ARCH-video-studio.md]
profile: Resilient
created: 2026-12-11
kill_date: 2026-12-18
---

# SPEC: Visual-first explainer style, tested by re-cutting the Sindarov video

## 0. The story and the class it belongs to

You liked the Sindarov script but not the video. Right now I build an explainer like a slide deck:
each beat gets a small heading plus one small graphic, placed in the top third so it stays clear of
the platform's buttons. In the v3 render the content fills about 40% of the frame, the rest is
black, and at 12 s, 19 to 20 s and 26 to 30 s the voice talks over an empty or text-only frame. The
text carries the story, which is exactly what you do not want when no person is on screen.

What I want to do is write one style recipe, `video-studio/docs/style-visual-explainer.md`, where
the picture is the frame and text is a small sticker on it. Every script line gets a shot list:
full-frame images that show the thing being said, a new picture every 2 to 3 s, real proof
(headlines, tables, photos) over drawn graphics. Then I re-cut Sindarov with the same script, the
same voice files and the same music, and change only the visuals. If you say "this is the look",
the recipe is what the 5-a-day pipeline starts from.

Why it should work: I measured six reference shorts. Vaibhav Sisinty changes the picture every 1.8
to 3.3 s and always shows the noun being spoken; Varun Mayya puts the real source on screen. Both
use captions only as a small layer. Our v3 does neither.

### Measured references (2026-12-11, ffmpeg scene cuts > 0.25, 1 fps contact sheets)

| Video | Length | Cuts | Avg shot | Longest hold |
|---|---|---|---|---|
| vaibhav-sisinty/XDQIiBz53No (Neuralink) | 110 s | 60 | 1.8 s | 6.4 s |
| vaibhav-sisinty/vIr8rrD5XI0 (cockroach drones) | 111 s | 48 | 2.3 s | 8.2 s |
| vaibhav-sisinty/hZQA4CWPlzE (mouse surgery) | 122 s | 36 | 3.3 s | 11.5 s |
| varun-mayya/IRiGu6K4rA4 (encryption) | 85 s | 15 | 5.3 s | 12.5 s |
| varun-mayya/Ev885r_TPd0 (Riemann) | 79 s | 16 | 4.6 s | 22.1 s |
| varun-mayya/XYjgmrHa4xs (brain scan) | 110 s | 14 | 7.3 s | 35.8 s |

Their face fills half of every frame; ours has no face, so our images fill the whole frame, like
Vaibhav's full-screen cutaways (Neuralink short 0:03, 0:12, 0:18 to 0:20, 0:29 to 0:41).
References are for study only; no frame of theirs goes into our videos.

### The class

| Shape | Example | Wanted output | Fires? |
|---|---|---|---|
| Script line naming a real thing | "Sindarov won the World Cup" | full-frame real photo or the FIDE headline, push-in, highlight on the key line | yes |
| Script line with a number | "Two hundred and six players" | full-frame graphic of the number (206 tiles filling the frame), number stamped big for about 1 s | yes |
| Script line with a claim | "the youngest World Cup winner ever" | the source sentence on screen, highlighted | yes |
| Abstract or mood line | "So how does a player even get a shot?" | full-frame code-drawn scene (board, ladder); later a generated mood image | yes |
| Generated image of a real person or real moment | "Sindarov lifting the trophy" made by an image model | never; real photo or no photo | MUST NOT |
| Aura app ad (aura-mobile-short, buddy-keyboard) | phone UI video | unchanged: real app only, existing rules; this recipe does not apply | MUST NOT |
| Reference footage | a Vaibhav frame | never used in a render | MUST NOT |
| Script and voice | v3 lines | unchanged, same MP3s | MUST NOT |

## 1. ASCII block diagram

```
 recipes/script.json (v3, unchanged)          assets/voice/line-*.mp3 (v3, unchanged)
            |                                              |
            v                                              v
 * recipes/shots.json  <-- one row per shot:     * assets/voice/words.json
   line, start, kind (photo|proof|graphic|gen),     word timings, made once from the MP3s
   asset, move (push|pan|zoom-to), stamp text          |
            |                                              |
            v                                              v
 * assets/proof/*.png   headless-Chrome screenshots of the pages in video.json `sources`
 assets/photos/*.png    (owner-supplied, existing) + any the owner adds
            |
            v
 * compositions/story.html  full-frame shot layer + stamp layer + * caption layer (small, lower middle)
            |
            v
 studio.py check -> render -> review (* prints pace: cuts, avg shot, longest hold)
            |
            v
 renders/vertical-1080x1920.mp4   (new slug; v3 render untouched)

 * video-studio/docs/style-visual-explainer.md   the recipe every future explainer starts from
```
Lines marked `*` are new or changed.

## 2. End-to-end data flow

1. `python video-studio/tools/studio.py new 2026-12-11-sindarov-visual --from 2026-12-10-sindarov-explainer`
   (`tools/studio.py:cmd_new`) copies `vertical.html`, `compositions/`, `recipes/`. It does not copy
   assets, so I copy `assets/voice/`, `assets/photos/`, `assets/pages/` by hand. The music bed is
   rebuilt by `prepare` as before.
2. Word timings: transcribe each `assets/voice/line-N.mp3` once into `assets/voice/words.json`
   (`[{line, word, start, end}]`, offset by the line's beat time in `recipes/timing.json`). v3 used
   word timings but did not store them, and no Python speech-to-text is installed; I use the
   HyperFrames transcribe step if it exists, otherwise ask before installing anything.
3. Proof screenshots: headless Chrome on each URL in `video.json` `sources` (FIDE World Cup, chess.com
   final and game 13, Wikipedia WCC 2026, Al Jazeera), saved to `assets/proof/`, the same way v3 made
   `assets/pages/`. Each shot names the sentence or table row to highlight.
4. `recipes/shots.json`: the shot list below, one row per shot, times inside each line's beat from
   `timing.json`, cut points snapped to word starts from `words.json`.
5. `compositions/story.html`: rewrite the visual layer. One full-frame container per shot (image
   `object-fit: cover`, or a proof page scaled so its headline fills the width), one GSAP move per
   shot, a stamp layer for numbers (max 3 words), and a caption layer: two lines, lower middle,
   above the bottom 384 px safe band, one emphasized word per phrase, from `words.json`. The `T`
   object and the audio wiring stay as in v3.
6. `studio.py check`, then stills with `studio.py snapshot --at` on 8 shot midpoints, then
   `studio.py render` in the background, then `studio.py review`.
7. `tools/studio.py:cmd_review`: add a pace line per format, from the same ffmpeg scene filter used
   for the references: `pace: 41 cuts, avg 2.1 s, longest hold 5.8 s`. Print only; nothing written.
8. Owner watches the MP4 and says yes or no with a reason; both go in the video README and in
   `video.json` `review` (new key: `{pace, owner_verdict, reason, date}`).

### Shot list (v3 beat times; about 40 shots for 85 s)

| Line | Beat (s) | Shots (kind: what fills the frame) | Stamp |
|---|---|---|---|
| 1 | 0.0 to 5.0 | photo: sindarov-celebrating, push-in / proof: chess.com game 13 line "ranked 46th" highlighted | "#46" then "Champion" |
| 2 | 5.0 to 12.0 | photo: face crop of sindarov-celebrating, slow pan / graphic: Uzbek flag full frame / graphic: chessboard file, camera low on the pawn | "21" |
| 3 | 12.0 to 19.2 | proof: FIDE World Cup page header / graphic: 206 tiles filling the frame / graphic: tiles knocked out until one is left | "206" |
| 4 | 19.2 to 26.5 | proof: FIDE "crowned World Cup champion" headline, zoom to it / proof: chess.com final, "youngest" line highlighted / graphic: three podium slots | "19" |
| 5 | 26.5 to 37.6 | graphic: map, pin on Cyprus / proof: Wikipedia Candidates crosstable, his row highlighted / graphic: 6 8 0 full frame / proof: Al Jazeera headline | "6 wins, 0 losses" |
| 6 | 37.6 to 45.8 | photo: vs-gukesh-at-the-board, push-in / graphic: 14 empty game tiles full frame / graphic: "$200,000" over the tiles | "$200,000" |
| 7 to 11 | 45.8 to 62.7 | proof: the four ChessBase page cards, full width, zoom from page to headline, one per line; a small running score chip in a corner | "3 to 2", "6 to 5" |
| 12 | 62.7 to 69.0 | proof: chess.com game 13 headline / graphic: 7½ to 5½ full frame / photo: sindarov-celebrating, wide | "7½ to 5½" |
| 13 | 69.0 to 77.7 | photo: top10-performance-2026, zoom to row 1, then pan to row 33 | "2831" |
| 14 | 77.7 to 85.0 | graphic: pawn promotes to a queen, full frame / photo: sindarov-celebrating, slow pull-out | "19th" |

`gen` (Nano Banana Pro) shots: none in this cut. The recipe defines the slot (mood and concept
images only, never real people or real events) for later.

### Deviations from the plan above (recorded 2026-12-11, after the build)

- No `recipes/shots.json`: the shot list lives in the `SHOTS` array of `compositions/story.html`
  (one source of truth next to the code that animates it); the recipe doc makes that the standard.
- `assets/voice/words.json` is one `hyperframes transcribe` of the mixed `voice.mp3`, so its times
  are already film time (`{text, start, end, id}` per word); no per-line transcribe or offsets.
- Proof screenshots: `recipes/proof_shots.py` (Playwright, Chrome, phone width). It drops a page on
  a bot check instead of bypassing it; on 2026-12-11 all 7 pages loaded, including chess.com game 13.

### Revision 1 (owner feedback on the first render, 2026-12-11)

Owner: captions should not sit in the middle; the ranking box is misplaced; not every picture is
clearly visible (especially those with text); slow the voice and the pictures a little; the length
need not stay fixed.

| Change | How | Must not |
|---|---|---|
| Captions out of the middle | a dark caption strip from y 1230 to the bottom; captions at y 1290 inside it; pictures and graphics (board, tiles) moved fully above it | cover any picture |
| Ranking boxes | rows measured on the table image: row 1 at 26.0%, row 33 at 89.6% of its height; boxes centred on them; table framed to end above the strip | |
| Pictures readable | page zooms cut to 1.08 to 1.25 (no clipped text lines); scrim removed | |
| Slower | same Fish lines played at `voice_tempo` 0.88 in `prepare.py` (atempo, no re-render, files still byte-identical to v3); beat times in `timing.json` stretched by 1/0.88 (v3 kept as `T_v3`); `story.html` keeps v3-authored times and an outer timeline plays them at 0.88, so every cut keeps its word. Film 85 s to 96.6 s. Captions from a transcript of the slowed mix. | change the script or the voice |

Measured (`.context/4-scratchpad/runs/sync-rev1.log`): 12 anchor words in the slowed mix land
0.37 s before to 0.03 s after their planned cut (each cut was authored on the word's v3 start).

### Revision 2 (owner feedback on revision 1, 2026-12-11)

Owner: the black area at the bottom looks wrong; captions should sit lower; captions should have
exclamations and highlights.

| Change | How |
|---|---|
| No black strip | `#capband` removed; every picture is full frame again |
| Captions lower | top 1370 px, two lines end about 1520, just above the platforms' text band (1536) |
| Highlights | bold 64 px white, an outline built from text shadows (paint-order stroke draws over the fill in this Chrome), a semi-transparent dark backing so white pages stay readable, the key word in a yellow box, a pop (scale 0.82 to 1, back.out) |
| Exclamations | `captions.py` EXCLAIM: a sentence ending on a punch word ends in "!" (champion, out, ever, $200,000, spare, 2831, birthday, back); questions keep "?"; never mid-sentence |

### Revision 3 (owner feedback on revision 2, 2026-12-11)

Owner: captions show before the voice says them; captions are docked left instead of centred and
flowing; it feels congested.

| Change | How |
|---|---|
| Caption never ahead of the voice | `captions.py` writes each word with its spoken time; `story.html` reveals every word at that time (pop in), so a group grows with the voice instead of showing whole at its first word |
| Centred, free flowing | caption box x 70 to 1010 (centred on 540, 940 wide) instead of 100 to 790; the right end of a long line may reach TikTok's button column, which the owner accepted by asking for centred captions |
| Backing | one box per word (inline-blocks that touch), so no empty backing shows ahead of the words |

## 3. Latency and storage budget

| Stage | Budget | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| transcribe 14 lines | 120 s | unmeasured | 14 MP3s | words.json | none |
| proof screenshots | 60 s | unmeasured | 5 URLs | about 8 PNGs | none |
| render 85 s 9:16 | 10 min | unmeasured (v3 took a few minutes) | compositions, assets | 1 MP4 | `.build/` |
| review incl. pace | 30 s | unmeasured | 1 MP4 | 2 PNGs | none |
Viewer-perceived: none (offline video).

## 4. Resilience matrix

| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| headless Chrome screenshot | Resilient | 30 s per page | 1 | v3 already has 4 ChessBase pages; a page that blocks bots (chess.com did for game 13) is dropped and the shot uses a graphic | Ctrl+C | `proof: <url> failed: <reason>`; never bypass a bot check |
| transcription | Resilient | none | 0 | none; stop and ask | Ctrl+C | tool stderr kept |
| ffmpeg scene filter in review | Resilient | none | 0 | pace line says `pace: unavailable (<code>)`, review continues | Ctrl+C | ffmpeg stderr kept |
| HyperFrames render | Resilient (local) | none | 0 | none | Ctrl+C | CLI output |

## 5. Non-obvious edge cases

1. **Safe bands vs full frame.** `studio.json` reserves the top 270 px and bottom 384 px. Images
   bleed into both (fine, they are background); stamps and captions stay inside 270 to 1536 px, and
   captions stay out of the right action rail, as v3's text column did. `check` already enforces type
   size and safe area, so a caption in the wrong band fails it.
2. **A 2 to 3 s cut rhythm vs one long proof page.** The top10 table (line 13) is 8.7 s. One image,
   but three moves (row 1 zoom, pan, row 33 box) count as picture changes. The ffmpeg cut counter may
   not see a slow pan as a cut, so the pace line can read longer holds than a viewer feels; I report
   both the number and my read.
3. **Photo rights.** The three owner photos and the proof screenshots are news material, already an
   open item in v3. This cut makes them bigger and more central, so the open item becomes a
   publishing blocker, written in the README.

## 6. Cross-repo impact
- Contracts touched: none. Aura, Aura-Desktop, Aura-Web untouched.
- `studio.py review` gains a printed pace line; every other video's review just prints one more line.
- Deploy order: n/a.

## 7. UI
- No app UI. The stills from step 6 are shown to the owner before the full render.

## 8. Verification plan
- `python video-studio/tools/studio.py check 2026-12-11-sindarov-visual`
- `python video-studio/tools/studio.py snapshot 2026-12-11-sindarov-visual --format vertical --at <8 shot midpoints>`
- `python video-studio/tools/studio.py render 2026-12-11-sindarov-visual` (background, log to `.context/4-scratchpad/runs/`)
- `python video-studio/tools/studio.py review 2026-12-11-sindarov-visual` and `review 2026-12-10-sindarov-explainer` (pace line on both, to compare)
- Test policy: normal; `tools/` has no test suite, so the pace line is checked by running review on
  the six reference MP4s' numbers above (same filter, same threshold).

## 9. Acceptance criteria and the five lines

Pain: v3 visuals rejected. Evidence: about 40% of the frame used, text or empty frames at 12, 19 to 20, 26 to 30 s.
Smallest test: this one re-cut, same script and voice.
Kill metric: if the owner says no to this cut and to one more explainer made from the recipe by
2026-12-18, the recipe is dropped and we rebuild one Vaibhav short shot for shot to learn from it.
Undo cost: delete one doc, one video folder, and the pace print in review (about 15 lines).
Outcome counters: per video in `video.json` `review`: pace (cuts, avg shot, longest hold), owner
verdict with reason; once posted, 3-second hold and average watch %, rolled into `CATALOG.md`.

- [x] `video-studio/docs/style-visual-explainer.md` written: shot kinds, pace targets (avg shot 2 to 3 s, longest hold at most 6 s), caption and stamp rules, proof over graphics, the `gen` slot rule.
- [x] Re-cut rendered; `review` pace line shows avg shot at most 3 s and longest hold at most 6 s, or the gap is explained. (2.6 s avg; 8.1 s reading explained: two missed dark-to-dark cuts, longest real shot 5.5 s.)
- [x] No frame where the voice speaks over an empty or text-only screen (checked on the contact sheet).
- [x] Captions small, lower middle, never more than 2 lines; stamps at most 3 words.
- [x] Script, voice MP3s and music unchanged (file hashes match v3). Revision 1: script and the 14 line MP3s still match v3; voice.mp3 and the bed are rebuilt by `prepare` at voice_tempo 0.88, as the owner asked.
- [x] v3 slug and its render untouched.
- [x] No reference footage and no generated image of a real person or event in the render.
- [x] README and `video.json` updated: shot list, sources, photo-rights blocker, review counters.
- [x] ARCH-video-studio.md updated (pace line, recipe doc).
- [ ] Owner verdict recorded.
- [x] `tej-core:evaluator` PASSED (second pass, 2026-12-11; first pass rejected on four doc and evidence gaps, fixed).
