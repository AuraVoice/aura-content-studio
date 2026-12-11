# Aura mobile short: word rebus

Status: v2 rendered with synthesized drums (2026-12-10). 9:16 only, 13.0 s. App: Aura for Android
2.24.0+42, home screen captured on the owner's Pixel 10 Pro XL; the Memory switch is from the 2.21.0
demo account captures of `2026-11-21-play-store-launch`.

## Brief

A Reels/Shorts/TikTok short modeled on the Muse ad (`Video-Inspirations/Muse-short.mp4`): on a pale
ground with soft fog rising from the bottom, big words land one at a time. Then a gap opens between
two words and a small object pops into it, so the sentence reads like a rebus. The whole thing loops.
In Muse the objects are 3D emoji. Here every object is real Aura: the app icon, the call button and
the "Wake me up with my day" card from the 2.24 home screen, and the Aura Memory switch. The card
opens out into the full real home screen. The end is the wordmark and URL, never "Download".

v1 (orb, Voice / Text switch, reminder bell, 7:00 AM alarm card, all from 2.21) was replaced at the
owner's request: no orb, and the app's UI has changed since 2.21.

## Beat table (30 fps)

| # | Time (s) | Frames | Builds on screen (`[real piece]` pops into the gap) | Source |
|---|---|---|---|---|
| 1 | 0.00 to 2.30 | 0 to 68 | **Aura** (on frame 0, so the thumbnail is never blank) `[app icon]` / **remembers you** | brand icon |
| gap | 2.30 to 2.35 | 69 to 70 | empty | |
| 2 | 2.35 to 4.55 | 71 to 136 | **Talk** `[call button]` / **or type** | 2.24 home screen |
| gap | 4.55 to 4.60 | 137 to 138 | empty | |
| 3 | 4.60 to 8.00 | 139 to 239 | **Your day,** / `[Wake me up with my day card]` (pops at 1.32x) / **handled**. The words fade 6.45 to 6.60 s (f194 to f198); the card opens out into the whole home screen at true size 6.50 to 7.10 s (f195 to f213), held to 7.85 s (f235) | 2.24 home screen |
| gap | 8.00 to 8.05 | 240 to 241 | empty | |
| 4 | 8.05 to 10.15 | 242 to 304 | **Your memory,** / **your rules**, then `[Aura Memory switch]` opens between "your" and "rules" | 2.21 Your Aura screen |
| gap | 10.15 to 10.20 | 305 to 306 | empty | |
| 5 | 10.20 to 13.00 | 307 to 390 | **Aura**, **auravoiceapp.com**, held 2.3 s | |

Type: Outfit Bold 92 px, ink `#1a1a1a`. Ground `#f3f5f5` fading to a light teal fog. Each beat fades
out over 150 ms; the next starts 50 ms after the fade ends (at 30 fps that renders as two blank
frames, about 67 ms: the frame the fade ends on and the next one; the gap rows). Music: drums synthesized in code (see Sound).

## Sound

`recipes/drums.py` (run by `prepare`) synthesizes the whole track with numpy and scipy: no samples, no
third-party audio, so the license is ours. A swung boom-bap groove at 100 BPM (kick, snare, ghost
kick, closed and open hats) runs 0 to 10.2 s. On top: a pop on each chip as it opens (0.43, 2.73,
5.10, 9.03 s), a soft crash at each beat change (2.35, 4.60, 8.05 s), a whoosh into the card opening
(6.05 to 6.5 s), and at the end card (10.2 s) a big kick, crash, snare and sub hit that rings out and
fades by 13.0 s, so the loop back to frame 0 is clean. Output `assets/music/drums.mp3` is gitignored
like all music and rebuilt by `prepare`.

## Pixel edits

All made by `recipes/prepare.py` from `capture/home-2.24.png` (raw adb screencap) and the launch
video's `aura_profile.png`.

| Screen | Edit | Why |
|---|---|---|
| 2.24 home screen | Status bar rows 30 to 130 blanked with a per-column blend of the rows above and below | Owner's notification icons (personal) |
| 2.24 home screen | "Ask Buddy anything…" to "Ask Aura anything…" in the composer (Plus Jakarta Sans, fitted) | Brand rename; the shipping app still says Buddy |
| 2.24 home screen | Cropped to the call button (120 px) | Inline object, beat 2 |
| 2.24 home screen | The scene clips the "Wake me up with my day" card out of the patched screen, then opens to the whole screen | Inline object and the unfold, beat 3 |
| 2.21 Your Aura screen | Cropped to the Aura Memory switch (on) | Inline object, beat 4 |

## Decisions

- No orb (owner, 2026-12-10). Beat 1 uses the app icon, so the end card drops the icon and keeps the wordmark and URL.
- The owner's phone runs 2.24 on the owner's own account, so only the launch home screen was captured (owner's choice). The new-chat screen shows suggestions drawn from the owner's own work and was not used.
- The Aura Memory switch still exists in 2.24 (`auraMemory` in `Aura/lib/l10n/app_en.arb:218`), but its crop is from 2.21.
- Muse's character, calendar and notebook are not copied. Every inline object is real Aura UI.
- No "Download" line (store rules).
- Words land first and the gap opens afterwards (beat 4), which is Muse's insertion move. Wide chips get a softer overshoot.
- Lines sit 35 px left of centre to keep clear of the right-side action rail on TikTok and Shorts.
- Ground is `#f3f5f5` with teal fog from the bottom, not the house `#f5f8f7` with teal and amber haze: it copies the Muse look the owner asked for.
- The card unfold is clip-path plus transform only, never left/top, so it does not stutter under frame capture. The clip reads CSS variables that GSAP tweens one by one: tweening the clip-path string itself lost the corners for 6 frames, because the browser shortens equal left and right insets.

## Open items

- `capture/home-2.24.png` (raw, LFS) still shows the owner's status bar: clock and app notification icons (WhatsApp, Messages and others; no names or content). They are blanked in every frame of the film. Owner to decide: accept them in the committed raw file, or recapture with notifications cleared.
- The Memory switch crop is from 2.21; recapture it from 2.24 on a demo account if its look changed.
- `check` warns that "you" (beat 1) and "memory," / "rules" (beat 4) reach into TikTok's right-edge zone (x over about 780). It passes.
- `check` lint warns `nested_structure_needs_subcomposition` on `#bg` / `#fog-a` in `vertical.html`. Harmless for the render.
- The composer says "Aura" in the video but "Buddy" in the shipping app. Publish once the app ships the rename.

## Review passes

| Pass | Sheets | Critic listed | Fixed | Rejected (why) | Owner found, critic missed |
|---|---|---|---|---|---|
| v1 | contact.png, phone.png | not run | | | Orb unwanted; 2.21 UI out of date |
| v2 | contact.png, phone.png, frames 6.5 to 6.8 s | evaluator (not the critic pass) | Card window lost its rounded corners f196 to f202 (clip-path string tween); now tweened through CSS variables | | Wanted drums; added |

## Reproduce

```powershell
python video-studio/tools/studio.py prepare  2026-12-10-aura-mobile-short
python video-studio/tools/studio.py check    2026-12-10-aura-mobile-short
python video-studio/tools/studio.py render   2026-12-10-aura-mobile-short
python video-studio/tools/studio.py review   2026-12-10-aura-mobile-short
```
