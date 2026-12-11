# Explainer (visual-first re-cut): how Sindarov became world champion

Status: revision 1 rendered 2026-12-11 (96.6 s), waiting for the owner's verdict. Same script and
voice lines as `2026-12-10-sindarov-explainer` v3 (untouched); the picture follows
`video-studio/docs/style-visual-explainer.md`. Spec: `.context/2-specs/SPEC-visual-explainer-recut.md`.

Revision 1 (owner feedback on the first render): captions moved into a dark strip at the bottom
(y 1230 down) with every picture above it; ranking boxes centred on rows 1 and 33 as measured on the
table; smaller zooms on text pages; voice played at 0.88 (`timing.json` `voice_tempo`, `prepare.py`
atempo) and the whole film stretched by the same factor through an outer timeline in `story.html`.
Times in the tables below are authored (v3) times; film time is authored time / 0.88.

Revision 2 (owner: no black area at the bottom, captions lower, exclamations and highlights): the
caption strip is gone and pictures are full frame again; captions sit at y 1370 in bold white with a
shadow outline and a light dark backing, the key word in a yellow box, a pop in, and "!" on
punch-line sentence ends (`recipes/captions.py` EXCLAIM).

Revision 3 (owner: captions came before the voice; docked left; congested): every caption word now
appears at the moment it is spoken (word times in `recipes/captions.json`), and captions are centred
on the frame and 940 px wide.

Why: the owner liked the v3 script but not its visuals (small labels in the top third of a dark
frame, empty stretches at 12, 19 to 20 and 26 to 30 s, text carrying the story).

## What is on screen

40 shots in `compositions/story.html` `SHOTS`, each starting on the word it shows
(`assets/voice/words.json`). Kinds: proof (source page screenshots, `assets/proof/`), card (photo or
page crop on a blurred copy of itself), graphic (code-drawn: flag, board file, 206 tiles, podium,
Candidates tally, match grid over the board photo, final score).

| Line | Time (s) | Shots |
|---|---|---|
| 1 | 0 to 4.5 | chess.com champion art; chess.com "world number-46" sentence; chess.com "Crowned 19th" headline |
| 2 | 4.5 to 12.5 | Wikipedia portrait; Uzbek flag + "21"; Sindarov vs Gukesh at the board; board file with the three steps |
| 3 | 12.5 to 19.6 | chess.com World Cup art; FIDE "206 players" sentence; 206 tiles knocked out to one, camera dives in |
| 4 | 19.6 to 26.1 | FIDE photo + "19"; chess.com "youngest ever World Cup champion"; podium Sindarov, Wei Yi, Esipenko |
| 5 | 26.1 to 34.8 | pawn to rank 4; Wikipedia Candidates infobox (Cyprus, 8 players); 14 rounds, 6 WIN 8 DRAW; "10 points of 14" |
| 6 | 34.8 to 45.1 | pawn to rank 6; 14 empty games; Al Jazeera headline; Wikipedia "Defending champion" Gukesh photo; "$200,000" |
| 7 to 11 | 45.1 to 62.4 | match grid fills game by game between the four ChessBase report cards; "2 in a row", "Birthday win" |
| 12 | 62.4 to 68.5 | grid with game 13; "7½ to 5½" full frame; Wikipedia "19th undisputed" sentence |
| 13 | 68.5 to 76.9 | Al Jazeera board photo; top-10 table, row 1 boxed; row 33 boxed red |
| 14 | 76.9 to 85 | pawn promotes; chess.com art + "19th"; Wikipedia portrait pulls out |

Captions: 48 groups from `recipes/captions.py` (word timings, names corrected: the transcriber hears
"Cinderov" and "Javakir"), lower middle on a dark backing, one yellow word each.

## Pixel edits

| Asset | Edit | Why |
|---|---|---|
| `assets/proof/*-mark.png` | one sentence wrapped in a yellow highlight before the screenshot | point at the line the claim rests on (Varun Mayya style) |
| `assets/proof/*.png` | fixed and sticky overlays removed (cookie banners, chess.com app prompt, Wikipedia donation banner) | they are not the source; they covered it |
| `assets/crops/*.png` | photos cropped out of the proof screenshots (no other change). Boxes (left, top, right, bottom): hero-g13 and hero-wc (60, 404, 1020, 952) of chesscom-g13-top and chesscom-final-top; wiki-portrait (228, 72, 852, 928) of wiki-candidates-mark; aj-board (0, 1036, 1080, 1752) of aljazeera-top; fide-photo (56, 1028, 1024, 1668) of fide-worldcup-top | supplied photos are small (465x372); page photos are sharper |
| `assets/photos`, `assets/pages` | none (copied from v3) | |

## Sources

As v3 (`video.json` `sources`), plus Wikipedia "Candidates Tournament 2026" (infobox: Pegeia,
Cyprus; 8 competitors; 10 points of 14). Third place and Wei Yi as runner-up: FIDE World Cup report.

## Open items

- **Publishing blocker: image rights.** The photos and page screenshots (chess.com, FIDE, Al Jazeera,
  ChessBase, the owner-supplied FIDE press photos) are news material, now the main visuals. Check
  reuse rights before posting. Wikipedia's portrait and infobox photos are likely Commons-licensed:
  check each file's license and attribution.
- Fish voice license unverified (carried from v3).
- Sound effects in the music bed were timed to v3's moves; they still sit on the same beats, but a
  few no longer land on a visible move.
- HyperFrames `check` warns `line_unread` on most captions: at voice speed 1.2 word-synced captions
  are shorter than its reading floor. Expected for this style (captions are secondary).

## Review passes

| Pass | Found | Fixed |
|---|---|---|
| check 1 | captions in the bottom UI band; match grid past the side edges; stamps over the score | captions to 1110 px, grid narrowed, stamps below the score |
| render + review | pace line: 32 cuts, avg 2.6 s, longest hold 8.1 s from 76.9 s; v3 measures 0 cuts (fades on dark). The 8.1 s is two dark-to-dark cuts (79.6, 82.2 s) the detector misses; they are on the contact sheet. Longest real shot 5.5 s (match grid, 42.2 to 47.7 s) | nothing to fix; recorded |
| revision 3 render + review | 96.6 s, export ok; pace unchanged (34 cuts, avg 2.8 s, longest hold 7.0 s from 80.3 s). Contact sheet: captions centred, words appear one by one with the voice (0 s "he was ranked", 9 s "even get") | recorded |
| revision 2 render + review | first render failed at the final rename (EPERM: the previous MP4 was open in the owner's player); re-rendered after it was closed. 96.6 s, export ok; pace 34 cuts, avg 2.8 s, longest hold 7.0 s from 80.3 s (top-10 table; the row-33 cut at 85.2 s is on the contact sheet). Stills: paint-order stroke drew over the letter fill in this Chrome, replaced by a shadow outline; captions on white pages needed a light dark backing | recorded |
| revision 1 render + review | 96.6 s, export ok; pace line 29 cuts, avg 3.2 s, longest hold 16.3 s from 80.3 s: the constant dark caption strip hides cuts from the detector; the cuts at 85.2, 87.3, 90.5 and 93.4 s are on the contact sheet. By the shot list: avg 2.4 s, longest 6.2 s (match grid) | recorded; the pace line is a lower bound on cuts with a fixed strip |
| stills 1 | captions hard to read on white pages; flag stars misplaced; "206" stamp on page text; text pages zoomed too far; podium under captions; "Birthday win" wrapped | dark caption backing, stars right-aligned, stamp moved to the tiles, zooms 1.12 to 1.2, podium raised, nowrap |

## Reproduce

The shot list is the `SHOTS` array in `compositions/story.html`. Word timings come from one
transcribe of the mixed voice, so they are film time already.

```powershell
npx -y hyperframes@0.9.77 transcribe video-studio/videos/2026-12-11-sindarov-visual/assets/voice/voice.mp3 --dir video-studio/videos/2026-12-11-sindarov-visual
# then move transcript.json to assets/voice/words.json (transcribe after `prepare`: it is the slowed mix;
# words-v3.json is the transcript of the v3-speed mix)
python video-studio/videos/2026-12-11-sindarov-visual/recipes/proof_shots.py video-studio/videos/2026-12-11-sindarov-visual/assets/proof
# crops in assets/crops/ were cut from the proof shots (boxes in the README pixel-edit log)
python video-studio/tools/studio.py prepare 2026-12-11-sindarov-visual   # slowed voice mix + bed
python video-studio/videos/2026-12-11-sindarov-visual/recipes/captions.py
python video-studio/tools/studio.py check  2026-12-11-sindarov-visual
python video-studio/tools/studio.py render 2026-12-11-sindarov-visual
python video-studio/tools/studio.py review 2026-12-11-sindarov-visual
```
