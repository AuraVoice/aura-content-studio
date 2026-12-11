# Style recipe: visual-first explainer (no presenter on screen)

The starting point for every faceless news or topic explainer. First built for
`videos/2026-12-11-sindarov-visual` (spec `.context/2-specs/SPEC-visual-explainer-recut.md`).
The script carries the story; the picture shows what the voice is saying. Text never carries it.

## Why

Measured 2026-12-11 on six reference shorts (ffmpeg scene cuts above 0.25, 1 fps contact sheets):

| Creator | Avg shot | Longest hold | What fills the frame |
|---|---|---|---|
| Vaibhav Sisinty (3 shorts) | 1.8 to 3.3 s | 6 to 11 s | the exact thing being said, full frame |
| Varun Mayya (3 shorts) | 4.6 to 7.3 s | 12 to 36 s | proof: headlines, posts, source pages with a yellow highlight |

Both have a face on half the frame. We have none, so the image takes the whole frame, as in
Vaibhav's full-screen cutaways. References are for study only, never used in a render.

## The rules

1. **One visual per spoken idea.** For each script line, list the nouns and numbers it says. Each
   gets a shot that shows it. Cut on the word: shot starts come from the voice's word timings
   (`hyperframes transcribe assets/voice/voice.mp3` -> `assets/voice/words.json`).
2. **Pace.** Average shot 2 to 3 s, no single picture held more than 6 s. A zoom to a new point on
   the same image counts as a change for the viewer, but `studio.py review` only counts hard cuts.
3. **Every frame is full.** Never a label on an empty background. Three shot kinds:
   - **proof**: a phone-width screenshot of the source page (1080x1920), the key sentence marked in
     yellow, a slow zoom to it. Strip cookie, app-install and donation overlays; never get past a
     bot check (drop the page instead).
   - **card**: any photo or page crop, sharp and full width, on a blurred, darkened copy of itself
     that fills the frame. Crop photos out of the proof screenshots when the supplied files are small.
   - **graphic**: a code-drawn scene that fills the frame (a board, 206 tiles, a podium, a score).
4. **Proof beats graphics.** If a real headline, table or photo shows the claim, use it. Graphics are
   for numbers and structure the sources do not picture.
5. **Everything moves.** Each shot has one move: push-in, pan, or zoom to a point. Hard cuts between
   shots, no fades.
6. **Captions low, loud and secondary.** Pictures stay full frame (owner, 2026-12-11: no black strip,
   no captions in the middle). Captions 1 to 2 lines at y 1370 (ending about 1520, above the
   platforms' own text), centred on the frame and 940 px wide: bold white, shadow outline, a
   semi-transparent dark backing per word, the key word in a yellow box, and "!" on punch-line
   sentence ends ("?" on questions). Each word appears when it is spoken (word timings), never
   before: a whole group shown at its first word reads ahead of the voice (owner, 2026-12-11). Keep the
   picture's key content (a highlighted sentence, a face, a table row) above y 1300. Fix words the
   transcriber gets wrong (names, "6-2" for "six too", "7.5" for 7½). Never merge caption groups
   across a sentence end.
7. **Voice pace.** The owner found Fish speed 1.2 too fast; 1.2 played at 0.88 (about 1.06) is right.
   Slow a finished voice with `voice_tempo` in `timing.json` (ffmpeg atempo in `prepare.py`) rather
   than re-rendering it; the film length follows the voice.
8. **Stamps.** One number or at most 3 words, big, on a dark plate, about 1 s, never on top of a
   proof page's text.
9. **Safe area.** Stamps stay inside x 100 to 800 (TikTok's right rail) and y 270 to 1300. Captions
   are centred (x 70 to 1010) between y 1370 and 1536; the owner prefers centred captions over
   clearing TikTok's rail. Images bleed to the edges.
10. **Zooms on text pages stay small** (1.08 to 1.25), so no line is cut at the frame edge.
11. **Generated images (Nano Banana Pro, later).** Mood and concept shots only (an empty hall, a
   board close-up, a diagram-like scene). Never a generated photo of a real person or a real event.
   The key lives in a local `.env`, never in chat or in git.

## Workflow

New explainers go through the pipeline: write `episode.json`, run `studio.py explain run <slug>`
(`docs/explainer-pipeline.md`). It automates the steps below. The hand workflow stays for one-off
videos with bespoke graphics, like the Sindarov reference.

1. `studio.py new <slug> --from 2026-12-11-sindarov-visual`, copy the voice in.
2. Transcribe the voice; write `recipes/captions.py` fixes for names.
3. Screenshot the sources (phone width, highlight the line each claim rests on); crop photos.
4. Shot list in the composition's `SHOTS` array: `{ t, kind, src or img, move }`, t from word starts.
5. `studio.py check`, stills with `snapshot --at`, render, `review` (prints the pace line).
6. Log the owner's yes or no with the reason in the README and `video.json` `review`.
