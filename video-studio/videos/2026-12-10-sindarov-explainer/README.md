# Explainer: how Sindarov went from World Cup winner to world champion

Status: v3 in progress (2026-12-10). The owner asked for three photos (who he is) and a more spelled-out
script. Done: photos in `assets/photos/` (copies in `aura-content-studio/nuggets and news/sindarov-world-chess-champion/`),
photo beats in b2 and b6, a new beat `yr` (FIDE's 2026 classical performance table, rows 1 and 33 boxed),
the v3 script in `recipes/script.json` (Gukesh spelled "Goo-kesh" for the voice), `recipes/voice.py`.
2026-12-11: the match reports as page cards in beat 7 (owner: "the web pages of the images that happened
during the game"). Headless Chrome screenshots of ChessBase India games 5, 11, 12 and ChessBase game 6,
cropped to headline and lead photo (`assets/pages/`; full pages in `nuggets and news/.../pages/`). Line 7
split into five lines (b7, g5, g6, g11, g12) so each card holds about 2 to 3.5 s; game 12's line adds
"on his twenty-first birthday" (ChessBase India game 12 caption). No game 13 card: the ChessBase India
URL is a 404 and chess.com answers headless Chrome with a bot check (not bypassed).
Unverified: the "Top 10 of 2026" table (2831) came from the owner; a web search found no page with it.
2026-12-11: v3 rendered, 85.0 s. The 14 lines were rendered with the Fish key from Aura's backend/.env
(`FISH_AUDIO_API_KEY`, passed to recipes/voice.py as FISH_API_KEY); v2 lines kept in assets/voice/v2/.
T re-timed to whisper word timings per line; on the final MP4 the anchor words land within 0.5 s of
plan. Mix -15.7 LUFS, peak -1.3 dBFS. The report cards and #s-dim carry data-layout-allow-occlusion
(the dimmed grid under a card is intended). v2 below: 9:16 only, 61.0 s, 30 fps. Not an
Aura ad: a news explainer built entirely in code (type, a chess file diagram, dots, tallies, a game
grid). Every beat is synced to the narration by word timings.

## Brief

Javokhir Sindarov clinched the world title on 2026-12-10 with a draw in game 13. The explainer
answers one question: how do you even get a shot at the title? The spine is a single board file
with a pawn on it. The pawn advances one step per stage (World Cup, Candidates, title match) and
promotes to a queen on the last rank.

## Voiceover script (read this; on-screen text is not the script word for word)

| # | Starts (s) | Line |
|---|---|---|
| 1 | 0.0 | Two years ago, he was ranked forty-sixth in the world. Today, he's world chess champion. |
| 2 | 5.4 | This is Javokhir Sindarov. Twenty-one, from Uzbekistan. So how do you even get a shot at the title? |
| 3 | 12.6 | Step one: the World Cup. Two hundred and six players, pure knockout. Lose a match, you're out. |
| 4 | 18.8 | Last November, at nineteen, Sindarov won it, the youngest World Cup winner ever. The top three move on. |
| 5 | 25.8 | Step two: the Candidates, in Cyprus. Fourteen rounds. He won six, lost none, and finished a point and a half clear. |
| 6 | 33.2 | Step three: a fourteen-game match against the champion, Gukesh. Every win is worth two hundred thousand dollars. |
| 7 | 39.4 | Four draws. Then Sindarov wins two in a row. Gukesh strikes back in game eleven; Sindarov answers in game twelve. |
| 8 | 47.6 | A draw in game thirteen makes it seven and a half to five and a half, with a game to spare. |
| 9 | 52.6 | The pawn reached the last rank. Sindarov is the nineteenth undisputed world champion. |

## Sound

- **Voice:** Fish Audio library voice "Documentary Narrator" (`3df6f0a0b0f349dbb0f9425e50c36a5b`),
  model `s2.1-pro-free`, speed 1.2, one MP3 per script line in `assets/voice/line-N.mp3`
  (`assets/voice/lines.json`). Picked by Claude from 3 auditions (`assets/voice/audition/`) on the
  owner's "surprise me". `s3-pro` returned HTTP 402: the Fish account has no API credit.
- **Sync:** each line starts 0.2 s after its beat (`recipes/timing.json`); visual moves sit on the
  word that names them (whisper word timings per line). Checked on the final MP4: anchor words land
  within 0.35 s of plan.
- **Music and effects:** synthesized by `recipes/prepare.py` (96 BPM pad, bass, soft kick and hat in
  A minor; pops, ticks, wooden "piece set down" tocks per game, chimes, a promotion boom). Owned,
  gitignored, rebuilt by `prepare`.
- **Mix:** voice loudness-normalized to -15 LUFS in `prepare`, bed at volume 0.32. Final MP4:
  -15.4 LUFS integrated, -1.2 dBFS peak.

## Beat table (30 fps, pre-voice v1; current times are the T object in story.html)

| # | Time (s) | Frames | On screen |
|---|---|---|---|
| 1 | 0.0 to 5.2 | 0 to 156 | "WORLD RANK · DEC 2024" / **#46** (frame 0 thumbnail), struck through at 1.9 s; gold crown, **World champion**, DEC 10, 2026 |
| 2 | 5.4 to 12.4 | 162 to 372 | **Javokhir Sindarov**, Uzbek flag bar, 21 · UZBEKISTAN; then the question and the board file (pawn on rank 2, Step 1 to 3 labels) |
| 3 | 12.6 to 18.6 | 378 to 558 | 206 dots pop in; **206 players**; "Lose a match, you're out"; dots knocked out (seeded order) until one gold dot is left |
| 4 | 18.8 to 25.6 | 564 to 768 | WINNER · GOA, NOV 2025, **19** years old, "Youngest World Cup winner ever"; then "The top 3 go to the Candidates", pawn rank 2 to 4, World Cup turns gold |
| 5 | 25.8 to 33.0 | 774 to 990 | STEP 2 · CANDIDATES, CYPRUS, 14 rounds, **6 / 8 / 0** wins, draws, losses; bars 10 vs 8½; "1½ points clear"; pawn rank 4 to 6 |
| 6 | 33.2 to 39.2 | 996 to 1176 | STEP 3 · TITLE MATCH, "vs Gukesh, the champion", 14 empty game cells, "$200,000 per win" |
| 7 | 39.4 to 47.4 | 1182 to 1422 | Cells fill with Sindarov's result per game (½ ½ ½ ½ 1 1 ½ ½ ½ ½ 0 1), running score |
| 8 | 47.6 to 52.4 | 1428 to 1572 | Game 13 ½, score **7½ to 5½** turns gold, cell 14 dims, "Won with a game to spare" |
| 9 | 52.6 to 58.0 | 1578 to 1740 | Board file returns, pawn rank 6 to 8, promotes to a gold queen, "The 19th undisputed world champion" |

Re-timing to the recorded voiceover: every beat start is one number in the `T` object in
`compositions/story.html` (`b2`, `file1`, `b3`, ...). Move those, change `end` and the three
`58`s in `vertical.html` and `duration_s` in `video.json` if the length changes.

## Facts and sources

| Claim on screen or in the script | Source |
|---|---|
| World no. 46 when Gukesh won the title, Dec 2024 | chess.com game 13 report |
| Clinched Thursday 10 Dec 2026 with a draw in game 13; 7½ to 5½; a game to spare; 19th undisputed world champion | chess.com game 13 report; Wikipedia, World Chess Championship 2026 |
| Game results ½ ½ ½ ½ 1 1 ½ ½ ½ ½ 0 1 ½ | chess.com match table; Wikipedia game headings |
| $200,000 per game won | chess.com; Wikipedia |
| 21, born 8 Dec 2005, Uzbek | Wikipedia infobox; chess.com ("the 21-year-old world champion") |
| World Cup: Goa, Nov 2025, 206 players, knockout; age 19; youngest World Cup champion | FIDE; chess.com World Cup final report |
| Top three of the World Cup qualify for the Candidates | FIDE; Wikipedia Candidates table |
| Candidates in Cyprus, 14 rounds, 10/14, 6 wins, no losses; next best Giri 8½ | Wikipedia; Al Jazeera (15 Apr 2026) |

URLs are in `video.json` `sources`. Not used (no source on the pages read): "first world champion
from Uzbekistan", "youngest world champion".

## Decisions

- Explainer, not an ad: no Aura brand, no end card, ends on the one idea.
- No photo of Sindarov (licensing); the name, the flag colours and the chess pieces carry it.
- Pawn promotes to a queen, not a king: a pawn can never become a king.
- Candidates shown as a tally (6 / 8 / 0), not a game-by-game row, because the round order of his
  wins was not checked.
- Text column sits left of centre and narrows below 840 px to stay clear of TikTok's action rail.

## Open items

- Photos (v3): the owner supplied them. The two match photos and the table look like FIDE press
  material; check reuse rights before publishing. This reverses the v2 decision of no photos.

- Fish voice license unverified (free model, community library voice): check Fish's terms before
  publishing.
- Whisper hears "Sindarov" as "Cinderov": listen to the name in lines 2, 4 and 7.
- At about 26 to 28.5 s only the Step 2 header is on screen while the voice says "the Candidates, in Cyprus".
- Content sits in the top half (the platform safe band, 288 to 1248 px); the bottom half is empty
  ground where the platform draws captions and the handle.
- `check` lint warns `nested_structure_needs_subcomposition` on `#bg` in `vertical.html`. Harmless.

## Review passes

| Pass | Sheets | Found | Fixed |
|---|---|---|---|
| check | n/a | CSS transform on GSAP-scaled elements; "World champion" wrapped into the date; 4 lines in TikTok's rail; game numbers 2.4:1 contrast; "1½ points clear" held 0.66 s; 3.9 s dead stretch | all fixed; film cut from 60 s to 58 s |
| v1 | contact-sheet stills, phone.png | game number crowded the ½ result in each cell | result moved to the cell's bottom right |

## Reproduce

```powershell
python video-studio/tools/studio.py check  2026-12-10-sindarov-explainer
python video-studio/tools/studio.py render 2026-12-10-sindarov-explainer
python video-studio/tools/studio.py review 2026-12-10-sindarov-explainer
```
