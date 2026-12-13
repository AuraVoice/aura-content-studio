# Zimbabwe's 100 trillion dollar note

Explainer built by `studio.py explain` from `episode.json` (docs/explainer-pipeline.md). Every other file here is generated; edit `episode.json` and rerun.

## Pixel edits

| Asset | Edit | Why |
|---|---|---|
| `assets/proof/*-L*C*.png` | the quoted sentence wrapped in a yellow highlight before the screenshot | point at the line the claim rests on |
| `assets/proof/*.png` | fixed and sticky overlays removed (cookie banners, app prompts, donation banners) | they are not the source and covered it |
| `assets/mood/*.png` | generated (Nano Banana Pro), mood shots only, no real person or event | no source photo shows the idea |
| `assets/photos/note-obverse.png` | cropped (x 290 to 789, y 1627 to 1875) from `assets/proof/note-L1C2.png`, the infobox photo of the note's front on the Wikipedia note page; no other change | the note itself for the hook and the last shot |
| `assets/photos/notes-fan.png` | cropped (x 227 to 853, y 1295 to 1795) from `assets/proof/hyper-top.png`, the lead photo on "Hyperinflation in Zimbabwe" (banknotes from 10 dollars to 100 billion dollars); no other change | shows "bigger and bigger notes" with real notes |

No mood shots were used: the Gemini judge returned HTTP 429 (quota) on 2026-12-12, so the three planned mood shots were replaced by longer proof shots.

## Review

| Date | Verdict | Reason |
|---|---|---|
