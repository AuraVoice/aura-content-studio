---
spec: BUG-proof-collapsed-sections
status: draft
owner_repos: [aura-content-studio]
arch_docs: [ARCH-video-studio.md]
created: 2026-12-13
---

# BUG: proof shots show the page top when the quote sits in a collapsed section

## Symptom
2026-12-12-point-nemo rendered with 5 proof shots (about 14.5 s of 52.8 s) showing the top of
en.wikipedia.org/wiki/Pole_of_inaccessibility, no yellow highlight, while the words talk about a
sentence further down (agent report, `assets/proof/poi-L4C1.png`). The proof stage passed.

## Root cause
`video-studio/tools/explainer/proof.py:127` loads pages as a phone (`is_mobile`, mobile UA), so
Wikipedia serves its mobile site, where every section after the lead is collapsed (hidden).
`MARK_JS` (`proof.py:34-74`) finds the quote in the text nodes, hidden or not, wraps it in `<mark>`
and calls `scrollIntoView` (`:71`). A hidden element cannot scroll into view and has a zero rect, so
the screenshot is the page top. The stage only checks that the quote exists, not that it is visible.

## Taxonomy
| Shape | Example | Wanted | Fires? |
|---|---|---|---|
| Quote in a collapsed mobile Wikipedia section | Point Nemo L4, L5, L6, L7, L10 | section opened, mark centred and highlighted | MUST fire |
| Quote inside a closed `<details>` or `hidden` ancestor on any site | FAQ accordions | ancestor opened, mark visible | MUST fire |
| Quote in the Wikipedia lead | Sindarov chess.com / Wikipedia lead quotes | unchanged | MUST NOT change |
| Quote on a plain article page | AWS message/41926, NOAA | unchanged | MUST NOT change |
| Quote found but still not visible after opening ancestors | text in a display:none widget | stage fails with the source and claim named, not a silent top shot | MUST fail loudly |

## Fix
In `MARK_JS`, before `scrollIntoView`: walk up from each mark; open closed `<details>`, remove
`hidden`, and for ancestors whose computed `display` is `none` set an inline display, then re-check.
If the mark still has a zero-size rect, return a `hidden` result and fail the stage for that claim
with its source and key. Generic DOM rule, no site or keyword list.

## Verify
- [ ] `studio.py explain run 2026-12-12-point-nemo --from proof`; poi-L4C1..L10C2 show the marked sentence
- [ ] Sindarov proof shots unchanged (rerun proof on a copy or diff images)
- [ ] Emu War and Zimbabwe reruns from proof show their Wikipedia marks
- [ ] contact sheets looked at; evaluator PASSED
