# Aura Desktop: 70s trailer

Status: pass 4 (faster Operator, whole film 1.085x, ad-kit song). 1920x1080 (X and LinkedIn), 63.6 s, ad-kit song (license unverified), no voice. Made with `studio.py new --from 2026-12-14-desktop-one-app`;
that 30 s cut is left as it was. Spec: `.context/2-specs/SPEC-desktop-trailer-70s.md`.

## Brief
The owner's 2026-12-14 brief: a 70 s hand-made launch trailer on a dark studio ground (`#0B0D10`), real
window frames, teal only on Aura moments, curved cursor paths with a short hover before each click, and spring
camera punches. Owner decisions in chat:
- Unpriced "/month" tiles (no dollar figures; there is no source for them).
- No platform tag on any beat, although Autocomplete and Writing Assist are Windows only.
- The brief's live interview beat ("Invisible to screen share", "unfair advantage in live interviews") was
  replaced with mock interview practice. Claude would not make an ad selling hidden answers in a real
  interview. The owner agreed.

## Where the Aura pixels come from
- Real components, 2x screenshots from a local Vite build of Aura-Desktop (source as of 2026-12-14) in
  headless Chromium, with demo data from mocked Tauri IPC. Harness: `Aura-Desktop/.context/4-scratchpad/promo-shots/`
  (gitignored). Raw files are in `capture/components/` and `recipes/prepare.py` copies them unchanged.
  - `writing.png`: the Writing Assist rewrite popover after "Fix grammar" (`src/writing/WritingSurface.tsx:262-351`,
    presets `src/lib/writing.ts:42-49`). The rewrite result is mocked demo text.
  - `operator-0/1/2/check.png`: the chat Desktop task card while running, with 0, 1 and 2 milestones verified
    and then Checking (`src/overlay/ChatSlot.tsx:1042-1147`). `DesktopTaskOfferCard` is private, so the
    harness re-exports it at serve time; `src/` itself is unchanged.
  - `meetings.png`: the Meetings page, Insights tab (copied from the one-app cut).
  - `interview-setup.png`, `interview.png`: the mock interview setup and the practice call room with captions.
- Real components recorded frame by frame (pass 3): the right-edge call lens (`src/overlay/NotchBar.tsx`, edge right,
  with `CallFog`) and the listening dictation pill (`src/dictation/DictationHud.tsx`). Harness `shoot_live.py` steps a
  Playwright fake clock one frame at a time and sets the call or mic level from a voice clip's loudness before each
  frame (`stubs/useCallLevels.ts` feeds the lens). Raw: `capture/live/lens.mp4`, `dict.mp4`; `prepare.py` copies them.
- Rebuilt in HTML from source values (owner exception, 2026-12-14), because they draw over other apps:
  ghost text (`src-tauri/src/autocomplete/ghost.rs:67-71`), the circle ink and "Aura is about to look" pill
  (`src/region/RegionOverlay.tsx`, `src/lib/copy.ts:107`), and the Operator presence: halo, pill, labels and
  click ring (`src/presence/PresenceRoot.css:246-327`, labels `PresenceRoot.tsx:62-82`).

## Beat table (30 fps)

Pass 4 (owner, 2026-12-14): Operator beat tightened by 1.5 s (faster typing and cell filling), then the whole film
plays 1.085x faster (authored 62.5 s of film in 57.6 s; `SPEED` in film.html). Total 63.6 s. Music: ad-kit song_570,
its lift on the Operator drop.

| Time | Frame | Stage | Caption | Music |
|---|---|---|---|---|
| 0.0 | 0 | six unpriced "/month" app windows drop in | Six AI apps. Six bills. | intro |
| 3.13 | 94 | the real right-edge lens slides in; the tiles pull into it 40 ms apart and its fog swells | One AI for your desktop. (3.96) | builds |
| 5.53 | 166 | the typed task, the real Desktop task card, the teal Operator cursor copies notes, fills the sheet, drafts the email (never sends); card 0 to 2 verified, pushes in, then Checking | You ask. Aura does it. | lift (song 116.15 s) |
| 17.05 | 512 | mail compose, 1.35x punch, typing, ghost text, Tab, teal sweep | Autocomplete anywhere. | |
| 22.58 | 677 | messy paragraph, real Writing Assist popover, Fix grammar, Replace, teal bar sweeps the fix in | Fix typos and tone. | |
| 28.11 | 843 | Ctrl+Win, the real dictation pill moving with a voice clip, raw words in gray, the clean line lands | Speak messy. Send polished. | |
| 33.64 | 1009 | Win+Alt, lead-in pill, ink round the week 5 dip, the question, the real lens lights | Circle anything on screen. | |
| 39.17 | 1175 | 2-person call (Emma, You), Leave, the card turns into the real Meetings page, 2.0x on Summary | Meeting notes. Zero bots. | |
| 44.70 | 1341 | real mock interview setup, Join interview, the practice room | Walk in already rehearsed. | |
| 51.15 | 1534 | push onto the follow-up caption (1.9x) | Practice the hard follow-ups. | |
| 57.6 | 1728 | end card: icon with breathing glow, Aura, "Your desktop AI agent.", Windows and macOS badges, auravoiceapp.com/desktop | | 2 s fade out |

## Pixel edits
| Edit | Where | Why |
|---|---|---|
| real components screenshotted with staged demo content | `capture/components/` to `assets/screens/` | real pixels from the local build |
| real call lens (`NotchBar` edge right, `CallFog`) and real dictation pill (`DictationHud` listening) recorded frame by frame in the harness, levels from a voice clip's loudness (Fish `energetic-male` sample) | `capture/live/*.mp4` (harness `shoot_live.py`, fake clock) | owner: the HTML redraws looked wrong; real components instead |
| lens drawn 1.2x real size, dictation pill 3x; the pill opens with a 0.3 s vertical scale from 0.3x and closes the same way | `#lens1`, `#lens5`, `#dict4` | readable at feed size; film transition |
| ghost text, circle ink and lead-in pill, Operator halo/pill/ring still rebuilt in HTML from source values | `compositions/film.html` | owner exception; they draw over other apps |
| Writing Assist popover drawn 760 px wide (about 1.65x real), shown first with its bottom held back, then revealed on Fix grammar | beat 3 | the screenshot is the after-click state; before the click the popover has no result area |
| teal light bar sweeping the corrected text in, and a teal sweep over accepted ghost text | beats 2, 3 | film effect; in the app Replace types the text in place |
| Operator cursor drawn 1.6x real size | beat 7 | readable at feed size; real pill is 14 px |
| Operator card drawn about 1.7x its real size, pushed a further 1.3x (about 2.2x), held about 1.3 s, at the second verified milestone; window actions (copy, cell typing, email typing) staged in generic windows | beat 7 | readability; the Operator really works in the user's apps, these windows are stand-ins |
| whole film re-timed 1.085x faster; Operator typing about 1.7x faster and cells fill every 0.09 s (was 0.16) | `SPEED` and beat 7 in film.html | owner, 2026-12-14: "a bit faster" |
| meeting notes re-timed to under 1 s after Leave | beat 6 | synthesis takes minutes in the app |
| camera punches: 1.06x slow drift on the Operator stage, 1.35x mail, 1.1x popover, 1.15x chat, 1.35x chart, 2.0x Meetings, 1.7x interview setup, 1.4x then 1.9x onto the interview follow-up caption | beats 2-8 | readable at feed size |
| buttons in staged windows rounded (Send pill, keycaps 20 px) | `.sendb`, `.key` | owner, 2026-12-14 |
| keycaps, "you said" chips and the typed task box | `.key`, `.said`, `#prompt7` | film captions; the app draws no key hints |
| third-party windows generic and unbranded, demo names (Emma Johnson, Diego) | `.win` | no brand, no real person |
| six generic "/month" tiles collapsing into the lens | beat 1 | film graphic; no brand, no price |

## Decisions
- Dark studio ground `#0B0D10` with a soft key light and grain (owner brief), instead of the light ground in
  `docs/scene-authoring.md`. Captions sit on a dark top band, so zoomed windows slide under it.
- End card shows Windows and macOS badges because the owner's 2026-12-14 brief asks for "macOS & Windows" badges.
  This overrides `src/lib/product.ts:18-19` ("Only market Aura Desktop for Windows"), a guardrail written for the
  dormant Next.js campaign app; the one-app cut already said "Mac and Windows". Aura-Desktop has a macOS build path
  (`src-tauri/src/macos_window.rs`), but the Mac download is unconfirmed: see open items before posting.
- The hook is a film graphic (generic tiles) for 3.13 s, against the skill's "real UI in the first 1.5 s". The owner's
  brief sets this hook. The real Aura edge lens appears at 3.13 s and the real Desktop task card at about 7.9 s, inside
  the skill's "real app within 10 s".
- Windows 11 window controls, since Aura is Windows first.
- Continuity: beat 3's demo text moves the presentation to Monday while the Meetings screenshot says Friday. Left as is
  (both are separate demo scenes; the Writing screenshot would need a reshoot).
- Circle to ask has no text answer card: Buddy answers by voice, so the beat ends on the lens lighting.
- "Zero bots": Aura records the meeting without joining as a bot (`Aura-Desktop/src/lib/meetingCopy.ts:44`).
- Student scenes throughout (lab report, group project, class sheet). Demo names are a varied cast: Emma Johnson, Diego (owner, 2026-12-14).

## Open items
See `video.json` `open_items`.

## Review passes
| Pass | Sheets | Critic listed | Fixed | Rejected (why) | Owner found, critic missed |
|---|---|---|---|---|---|
| 5 (names) | stills 10.5-42 s | owner: the demo names read as one background; use a varied cast | Maya Chen and Jonah became Emma Johnson and Diego; Operator card and Meetings page reshot with Emma | | |
| 4 (faster, ad-kit song) | stills 7.5-17.2 s | owner: Operator a bit slow, whole film a bit slow, code-made music 0/10 | Operator 1.5 s shorter; film 1.085x; song_570 cut so its lift meets the drop | | |
| 3 (Operator first, real lens and pill, music) | contact.png | owner on pass 2: liked Operator and interview, disliked the redrawn waveform and notch | real components recorded; Operator moved to 6 s; music; rounded buttons | | redrawn notch and waveform looked wrong (owner) |
| 1 (first render) | contact.png, phone.png | 19 items; worst 3: follow-up line cropped out at 60-63 s, Operator card unreadable at phone size, Writing punch clipping the doc at 14-15 s | interview push now ends 1.9x on the follow-up line; task card pushes to 1.3x at the verified moment; popover drawn larger (760 px) with a 1.1x punch that keeps the doc in frame | static holds at 26-29 s and 33-35 s, small end-card badges (kept for this pass); no answer card for circle to ask (Buddy answers by voice) | |
