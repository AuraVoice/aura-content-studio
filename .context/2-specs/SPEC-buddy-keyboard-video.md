---
spec: SPEC-buddy-keyboard-video
status: done
owner_repos: [aura-content-studio]
arch_docs: [ARCH-video-studio.md]
profile: Resilient
created: 2026-11-23
---

# SPEC: Buddy Keyboard promo video from real phone captures

## 0. The story and the class it belongs to
The old keyboard video only hinted at the keyboard. I want a promo that films the real Buddy
Keyboard on the owner's Pixel over adb: real key taps, the real toolbar and Writing Tools, and Ask
Aura on a real web page, with real model output, zoomed so every result is readable. The owner
chose web pages and notes only (no DMs), 9:16 and 16:9.

| Shape | Example | Wanted | Fires? |
|---|---|---|---|
| core | Keep note typed on Buddy keys, Proofread, Professional, Translate; Ask Aura Explain on Wikipedia | real screens, re-timed only | yes |
| near miss 1 | Chrome text menu shows other assistants' names | blurred, logged as pixel edit | MUST NOT show names |
| near miss 2 | Owner's personal Keep notes, SSN note | never filmed, test notes deleted | MUST NOT appear |
| near miss 3 | Earlier video `2026-11-21-play-store-launch` | unchanged | MUST NOT change |

## 1. ASCII block diagram
```
Pixel (adb screenrecord) -> capture/*.mp4 -> *recipes/prepare.py (trim, re-time, blur menu)
  -> assets/screens/*.mp4 -> *compositions/{phone,copy,endcard}.html + *index.html/*vertical.html
  -> studio.py check/snapshot/render -> renders/{landscape,vertical}.mp4 -> CATALOG.md
```

## 2. End-to-end data flow
1. `video-studio/videos/2026-11-23-buddy-keyboard/recipes/prepare.py:cut`: trims exact source
   timestamps, re-times, blurs `MENU_BLUR` rows for the menu piece, concatenates at 30 fps.
2. `compositions/phone.html`: four clips, camera punches per beat; `copy.html`: five beats;
   `endcard.html`: Buddy Keyboard line.
3. `studio.py render` writes both MP4s; `video.json` and README record pixel edits and open items.

## 3. Latency and storage budget
Offline tooling. Renders 40.15 s per format, committed through Git LFS by the owner. Music not committed.

## 4. Resilience matrix
Local ffmpeg and HyperFrames runs; no network calls, no retries. Failures exit non-zero (`check=True`).

## 5. Non-obvious edge cases
1. adb screenrecord is VFR; contact sheets without `trim` drift about 7 s (lessons-learnt 2026-11-23).
2. Chrome's overflow menu lists ChatGPT, Gemini, Grok and others next to Ask Aura; blurred.
3. 9:16 headlines crossed Shorts/TikTok safe edges; copy column narrowed until `check` passed clean.

## 6. Cross-repo impact
None. Reads the Aura app behaviour (`MobileApps/Aura`, build 2.22.0+40) only by filming it.

## 8. Verification plan
`studio.py check` both formats (passed, 0 safe-area warnings), `studio.py snapshot` at every beat
and gap (looked at), rendered MP4s sampled at 1 fps (looked at).

## 9. Acceptance criteria
- [x] Every beat shows a real screen captured today, no invented UI or text.
- [x] Third-party assistant names blurred; logged in README and `video.json`.
- [x] No personal data in any committed capture or render.
- [x] `check` passes for landscape and vertical; renders sampled and inspected.
- [x] `tej-core:evaluator` PASSED (round 3, 2026-11-23).
