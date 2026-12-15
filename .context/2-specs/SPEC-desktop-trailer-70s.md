---
status: implementing
created: 2026-12-14
owner_approved: 2026-12-14 (chat: mock interview, unpriced tiles, no platform tag)
---

# SPEC: Aura Desktop 70 s trailer

Video: `video-studio/videos/2026-12-14-desktop-trailer/` (new slug; `2026-12-14-desktop-one-app`
stays as the 30 s cut).

## What
A 70 s, 1920x1080 trailer (pass 3 adds an original music bed; order below): hook (six unpriced "/month" app tiles collapse into the
right-edge pill), then autocomplete, Writing Assist "Fix grammar", dictation, circle to ask,
no-bot meeting notes, Desktop Operator (user-asked task, real milestone card), mock interview
practice, end card. Dark studio ground `#0B0D10` (owner brief overrides the light ground rule in
`docs/scene-authoring.md`); teal only on Aura moments.

## Pass 3 (owner-approved 2026-12-14)
Order: hook 0-6, Desktop Operator 6-20, autocomplete, Writing Assist, dictation, circle to ask, meetings (20-50),
mock interviews 50-64, end card. The right-edge lens and the dictation pill are frame-by-frame recordings of the real
components (`NotchBar` edge right, `DictationHud`), not HTML redraws. Original music bed from `recipes/music.py`
(no samples, never committed). Buttons in staged windows rounded.

## Pass 4 (owner-approved 2026-12-14)
Operator beat 1.5 s shorter with faster typing and cell filling; the whole film 1.085x faster (63.6 s total). Music
is an excerpt of the ad-kit song_570 (owner's pick; license unverified, do not publish until confirmed), cut by
`recipes/music.py` so its lift meets the Operator drop at 5.53 s. The code-synthesized bed is gone.

## Product truth (checked in Aura-Desktop source, 2026-12-14)
- Writing Assist rewrite popover with a "Fix grammar" preset: `src/lib/writing.ts:47`,
  `src/writing/WritingSurface.tsx:262-351`. Windows only (`settingsMap.ts:69`); owner chose no tag.
- Desktop Operator card and milestones: `src/overlay/ChatSlot.tsx:941-1147`. Shown only as a task
  the user typed.
- Live interview copilot hidden from screen share is NOT shown (Claude declined); mock interview
  room instead.
- No prices, no competitor names.
- End card Windows and macOS badges: owner's brief (2026-12-14) asks for them, overriding `src/lib/product.ts:18-19`
  for this cut; Mac download to be confirmed before posting (video.json open_items).

## Done when
- [x] pass 4: faster cut with ad-kit song rendered and reviewed
- [x] pass 3: real lens and pill recorded, Operator first, music, rendered and reviewed
- [x] Writing and Operator screenshots taken from the local build (harness, demo data)
- [x] film rebuilt, `studio.py check` passes, stills looked at
- [x] rendered, `studio.py review` run, critic pass, README and video.json updated
