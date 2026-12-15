# Aura Desktop: launch film (43 s)

Status: pass 4 rendered and reviewed (effects track only; the song is local to the owner's PC). 1920x1080 for X and LinkedIn,
43.0 s (39 s story plus a 4 s end card). Recut of `2026-12-14-desktop-trailer`, which is left as it was.
Spec: `.context/2-specs/SPEC-desktop-launch-film.md`.

## Brief
Owner, 2026-12-15: turn the trailer into a premium launch ad that sells using Aura, not its feature list. Hook in
3 s, real workflows that finish, one continuous story, better type, camera, transitions, pacing and sound sync,
no dead space or generic copy, real capabilities only, 40 to 45 s, a memorable close and a clear download CTA.

Direction: one evening on one desktop. Every window lives once on a single world canvas (`#w` in
`compositions/film.html`) and one camera travels it, so beats hand off by camera moves instead of fades. The story
connects: the numbers Aura pastes at 0:03 are the chart circled at 0:28; the meeting sets Friday, the fixed message
asks for Monday; the close pulls every window of the evening into the real right-edge lens that opened the film.

## Where the Aura pixels come from
Same sources as the trailer (its README has file:line refs): real component screenshots (`capture/components/`,
copied unchanged by `recipes/prepare.py`) and real live components recorded frame by frame (`capture/live/`).
Ghost text, circle ink and lead-in pill, and the Operator presence are rebuilt in HTML from source values
(owner exception 2026-12-14). No new capture.

## Beat table (30 fps)

| Time | Frame | What you see | Line | Sound |
|---|---|---|---|---|
| 0.0 | 0 | your request to Aura, huge, already typing ("YOU, TO AURA") | | key ticks |
| 1.25 | 37 | cut: the real Desktop task card snaps in, camera pulls back from 1.7x, lens lights, the teal Operator cursor is already copying the lab notes | Say it once. | sub hit, whoosh, card tick |
| 3.05 | 92 | sheet header clicked, 8 cells fill (rising ticks), card 1 then 2 verified | It does the busywork. | song lift (music.py) |
| 4.5 | 135 | mail raised, subject and body typed by the Operator | | keys |
| 7.25 | 218 | card says Checking; the draft sits unsent | Drafted. You hit send. | chime |
| 9.45 | 284 | camera glides into the same email at 1.42x; card leaves | | |
| 10.15 | 305 | you type "Can you double check", ghost text, Tab, teal sweep | It finishes your sentence. | Tab, sweep |
| 13.4 | 402 | camera drops to the group call (6:48 PM), Leave, the call flips into the real Meetings page, 2.5x on Summary and action items | No bot joined. Notes anyway. | whoosh, click, flip |
| 18.4 | 552 | camera slides left to the group doc (6:52 PM): select, real Writing Assist, Fix grammar, push 1.36x, Replace, teal bar sweeps the fix in | Typos gone. Tone right. | clicks, sweep |
| 23.0 | 690 | camera rises to the group chat (6:53 PM): Ctrl+Win, real dictation pill, raw words, the clean line lands | Talk. It types clean. | mic, land |
| 27.2 | 816 | back to the first desk (7:10 PM): tonight's numbers as a chart, Win+Alt, lead-in pill, ink round week 5, real lens lights | Ask about anything on screen. | ink, glow |
| 31.8 | 954 | long move right, NEXT MORNING 9:00 AM: real mock interview setup, Join, practice room, 1.98x on the follow-up question | Practice the hard part. | click, room tone |
| 36.45 | 1094 | line first, then the camera pulls out to 0.5x: the whole evening's desktop; every window flies into the real right-edge lens | One AI. Your whole desktop. | riser, sub hit |
| 39.0 | 1170 | end card: the icon arrives from the edge, Aura, "Your desktop AI agent.", CTA pill "Get Aura Desktop", auravoiceapp.com/desktop, Windows and macOS, held 4 s | | pad, chime on the CTA |

## Sound
- `recipes/cues.js` runs film.html in Playwright and writes every sound cue the picture emits (`window.__cues`:
  keys, clicks, cell ticks, camera whooshes, Tab, sweeps, flip, mic, land, ink, glow, room, riser, hits) to
  `recipes/cues.json`. `recipes/sfx.py` synthesizes each on its frame into `assets/music/sfx.mp3` (no samples;
  our audio; gitignored like all music). Rerun both after any timing change.
- `recipes/music.py` cuts song_570 so its lift lands at 3.0 s. Local only; license unverified.

## Pixel edits
| Edit | Where | Why |
|---|---|---|
| real components screenshotted with staged demo content (same files as the trailer) | `capture/components/` to `assets/screens/` | real pixels from the local build |
| real call lens and dictation pill recorded frame by frame (same files as the trailer) | `capture/live/*.mp4` | real components |
| lens 1.2x and dictation pill 3x real size; pill opens and closes with a 0.3 s vertical scale | `#lensA #lens5 #lensE #dict4` | readable at feed size |
| ghost text, circle ink and lead-in pill, Operator halo, pill and ring rebuilt in HTML from source values | film.html | owner exception; they draw over other apps |
| Operator cursor 1.6x real size; Desktop task card about 1.7x real size, pushed 1.12x at the second verified milestone | `#agent .ag`, `.op` | readability |
| Writing Assist popover 760 px wide (about 1.65x), bottom held back until Fix grammar | `#wa3` | the screenshot is the after-click state |
| teal sweeps over accepted ghost text and over the corrected paragraph | `#ghost2 #bar3` | film effect; the app types in place |
| meeting notes re-timed to under 1 s after Leave | `#call6 #meet6` | synthesis takes minutes in the app |
| one world canvas and one camera (0.5x to 2.5x); motion blur 2 to 4 px on camera moves, 10 px on the desk behind the hook | `#w`, `shot()` | continuous story instead of fades |
| windows of the evening fly into the real right-edge lens at the close; the lens recording stretches 1.25x vertically for 0.5 s as they arrive | film.html 37.95-39.05 s, `#lensE` | film graphic; callback to the lens at the open |
| your request shown huge before the cut, as film type (the app shows it inside the task card) | `#hook` | the hook; the card that follows shows the same sentence |
| clock pill (6:02 PM to NEXT MORNING, 9:00 AM), keycaps and "you said" chips | `#clock .key .said` | film captions; the app draws no clock or key hints |
| the chart window reads "Class results.xlsx, Chart 1" and plots the same 8 numbers the Operator pasted | `#chart5` | continuity; third-party window, generic |
| generic unbranded third-party windows, demo names (Emma Johnson, Diego) | `.win` | no brand, no real person |
| end card CTA pill "Get Aura Desktop" with the URL | endcard.html `#ec-btn` | owner asked for a clear download CTA (X and LinkedIn, not Play) |

## Decisions
- Dark studio ground `#0B0D10` (owner brief for the trailer) with a soft vignette; teal only on Aura UI, the clock dot and the CTA.
- Lines are Outfit 84 px, bottom left, words rise 45 ms apart. They say what it feels like, not feature names.
- The six "/month" tiles are gone: the first frame is your own request and Aura's real card is on screen at 1.3 s.
- Order follows the evening: Operator, the same email, the call, the message, the chat, the chart, next morning.
- "Drafted. You hit send.": the Operator drafts and never sends; the line says so.
- `studio.py check` passes with 0 errors. Its `line_unread` warnings count the word-by-word reveal as the text changing
  (each line is on screen 2 s or more), and `escaped_container` flags the world canvas by design (`#w` is a 1 px anchor
  the camera moves). The "+" keycap contrast warning is fixed (0.85 alpha).
- `CTA` text: the promo skill's "no Download/Try now" rule is a Play Store rule; this cut is for X and LinkedIn.

## Open items
See `video.json` `open_items`.

## Review passes
| Pass | Sheets | Critic listed | Fixed | Rejected (why) | Owner found, critic missed |
|---|---|---|---|---|---|
| 0 (stills, builder) | 32 stills, then 13 | hook caret drifted to the end of the hidden text; mail framed under the clock; call too small; doc cut off at the left; clock unreadable over white windows; chips over the chat title | caret follows typed text; mail 1.42x lower; call 1.2x; doc framed whole, popover pushed 1.36x on Fix grammar; clock on a dark pill; chips moved to the top row | | |
| 1 (first render) | contact.png, phone.png, 12 full-res frames | 19 items; worst 3: Operator shows computer control (rejected), hook is text on black with a half-masked first line, ghost text and Meetings summary unreadable on a phone | hook now plays over the live, blurred desk; first line starts after the cut; ghost text pushed to 2.12x, Meetings summary to 2.62x; call shortened; motion blur cut to 2 to 4 px; clock changes when the camera lands; no empty frame before the end card | Operator: owner approved keeping it (spec open items); macOS badge and no-bot copy are carried open items | |
| 2 | contact.png, phone.png, 16 full-res frames | 10 items; worst 3: dead blurred frame at the day jump (31.8 s), grey smear on white window bottoms, close over unreadable 0.3x windows | day jump lands sharp in 0.55 s with its line up; white windows reframed clear of the line area (chart 1.17x, chat 1.12x, doc 520 px tall, sheet 466 px) and a dark pool only behind the line; close pulls to 0.5x with the line up first | | |
| 3 | contact.png, phone.png | builder look: remaining items are polish (keycap chips touch window title bars at 24 s and 30 s; end card holds 3.5 s) | | kept: polish only | |
| 4 (evaluator) | contact.png at 15-18 s | evaluator: Meetings summary cropped at both edges at 2.62x; pixel-edit log out of step with film.html | Meetings framed on the summary and action items at 2.5x (whole line in frame); logs corrected (lens stretch, blur figures, fly-in row, element ids) | | |
