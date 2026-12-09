# Buddy Keyboard 2.23: talk, reply, write

Status: draft, screens being prepared. Copied from `2026-11-23-buddy-keyboard`.

## Brief

The 2.23.0 keyboard features the 11-23 video does not show: voice typing with the teal fog and
the clean-up (with Undo and Redo), Reply as me from the chat, the pencil writing box, and Ask with
follow-ups. Filmed by the owner on the Pixel 10 Pro XL (Aura 2.23.0+41, unreleased debug build)
with the phone's own screen recorder, in real WhatsApp chats with a second phone. Formats: 16:9
and 9:16, muted under music, captions carry every beat.

## Shots captured

| Capture | Asset | What it shows |
|---|---|---|
| `whatsapp-dictation-cleanup.mp4` (576x1296, 17.2 s) | `dictation.mp4` (10.4 s) | Reply to "you here already? we at the corner by the store." by voice: fog, live words with a self-correction ("five minutes. Sorry. I'll be there in seven minutes exactly"), "Cleaning up...", the cleaned "I'm on my way. I'll be there in 7 minutes exactly. I'll see you soon", the Undo chip (not tapped), sent |
| `whatsapp-reply-as-me.mp4` (576x1296, 22.4 s) | `reply.mp4` (6.75 s) | Sam's three messages ("Hey are you still coming on friday?", "We are doing the Thai place on 5th at 7:30", "Can you bring ya speaker? mine died"), pencil, "Replying to Sam", drafting, the real draft "Yeah, I can bring my speaker! See you Friday", Use this, sent |

## Beat table

To write once every shot is captured.

| Time | Real screen | Caption |
|---|---|---|

## Pixel edits

| Screen | Edit | Why |
|---|---|---|
| WhatsApp header, every frame | Contact name "Abroad Tej!" redrawn as "Sam" (Roboto, size fitted to the original glyphs); profile photo kept | Owner's real contact name |
| Chat above the incoming message, every frame | Older history (a photo, a PNG file, date chips) replaced by the real screen-fixed wallpaper and an example thread of four messages with Sam (2:58 to 3:04 PM) ending 15 px above the real message; bubbles drawn in WhatsApp's measured shape and colours, Roboto at the fitted size, the real "Today" chip and the real double tick (tinted read blue) | Personal history; owner asked for a few chats above |
| WhatsApp's "Touch and hold to schedule a message" hint, 0.3 to 10.3 s | Removed: wallpaper restored from the plate, the incoming bubble from a clean frame; while the reply is 3 or 4 lines the band under the hint (the reply's first line) comes from the first clean frame, which shows the same words | WhatsApp onboarding noise, not the product |
| reply: status bar, every frame | Blanked to white (as in the dictation capture) | The recorder's red timer and the mic-in-use dot |
| reply: WhatsApp header, every frame | "Abroad Tej!" redrawn as "Sam" in both header layouts (with and without WhatsApp's "Business Account" line); photo kept | Owner's real contact name |
| reply: keyboard chip "Replying to Abroad Tej! ▾" | Redrawn "Replying to Sam ▾"; the chip's own right end slides left 55 px | The same contact name, shown by Aura |
| reply: keyboard panel title | "Heads up" shown as "Writing Tools" | After the one-time consent the panel keeps the consent title until reopened (app bug); "Writing Tools" is the panel's own title (`BuddyImeService.kt:280`) |
| reply: chat above "3 unread messages" | A screenshot, three "This message was deleted" rows and the earlier sent message replaced by the wallpaper plate and a three-message example thread (3:20 to 3:22 PM); the real "3 unread messages" divider kept | Personal history |
| reply: cuts | Opens at the field tap (1.97 s): the shade before it showed the Wi-Fi name; the one-time "Reply from this chat?" consent (3.45 to 5.53 s) and WhatsApp's own "Me" notification and the recorder's stop control after 17.3 s are cut | Personal data and one-time noise |
| reply: re-timed | Keyboard up 1.2x, drafting 2x, draft 1.3x, the filled field 5x, send 1x | Pace |
| dictation: whole clip | Re-timed: talking 1.7x, the Undo wait 2.5x, clean-up and send at 1x | Pace |
| in-app tour clips (`speak-tour.mp4`, `reply-tour.mp4`) | Own cuts of the cleaned clips (`tour_sources`): speak talking 4x then 1.75x, clean-up and send 1x, part of the Undo wait cut; reply drafting 2x, consent and most of the filled-field wait cut. The scenes add only a camera that pushes in on each moment (up to 1.8x on the pencil and Use this) and pulls back to the full screen between them, and a fade to frame 0 so the loop is seamless; no dim or shadow (owner rejected it) | Onboarding card: show where to look, loop without a jump |
| ask: `chrome-select-and-ask.mp4` (`ask-tour.mp4`) | Ask on Select in Chrome on a public NVIDIA blog post. Cut and re-timed only: selecting 3x, Chrome's menu scrolled past (Ask Gemini, Perplexity, Grok) to Ask Aura, typing 6x, reading and web search 4x, and a stray selection after the answer cut. No pixel redrawn. The scene pushes in on the selection, the menu, the question and Send to Buddy / Ask a follow-up | Onboarding Ask card, the real flow in 9 s |

Nothing Buddy Keyboard drew is changed: fog, live words, "Cleaning up...", the cleaned text and
the Undo chip are real frames.

## Decisions

- Recording happens however the owner likes; every clean-up (names, history, hints, pace) is done in `recipes/prepare.py`.
- Roboto (Apache 2.0, `shared/fonts/LICENSE-roboto.txt`) added to the shared fonts to match Android and WhatsApp text.
- In-app tour clips (2026-11-30): formats `in-app-speak` / `in-app-reply` (576x1296, `compositions/tour-*.html`), no captions because the app draws its own above the card. Flow: `prepare.py tour`, `studio.py render --format in-app-<name>`, `prepare.py in-app`, copy `assets/in-app/*.mp4` to `Aura/assets/keyboard_tour/`. Full-width text lines (the draft, the cleaned sentence, the bubbles) stay at 1.3x or less so no line clips; single targets (pencil, Use this) go to 1.8x.

## Open items

- Both captures are 576 px wide (the phone recorder's low-quality setting); a deep zoom in the 9:16 cut will look soft.
- Undo and Redo were not tapped in this take, so the video cannot show them unless a later take does.
- Observed on the device: Reply as me from the chat works on 2.23.0+41 (pencil on an empty WhatsApp field drafts from Sam's messages). The earlier code reading that it was unreachable was wrong.
- App bug seen while filming: after the one-time consent the Writing Tools panel keeps the title "Heads up" (also noted in the 11-23 video).
