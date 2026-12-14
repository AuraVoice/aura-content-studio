---
name: aura-explainer-video
description: Make a faceless vertical explainer video (news or topic short, no presenter) with the explainer pipeline in video-studio/ (episode.json, studio.py explain). Use when asked for an explainer, to "make the next explainer", to explain a topic as a short, to redo or fix an existing explainer, or to record a verdict or platform results for one. Not for Aura promo videos, app ads or store art (use aura-promo-video).
---

# Aura explainer video

One explainer is one data file, `video-studio/videos/<slug>/episode.json`. Everything else in that
folder is generated from it by `studio.py explain run`; edit `episode.json` and rerun, never the
generated files.

The steps and limits live in their own files. Read all three before writing anything, and follow
them; this skill only adds what an interactive session needs on top:
- `video-studio/tools/explainer/agent_brief.md` and `agent_prompt.md`: the steps the Telegram bot
  runs headless (brief, draft, gate, episode.json, run, look). In a session, for a new topic:
  1. Follow `agent_brief.md` to write `videos/<slug>/brief.json`.
  2. Run `python video-studio/tools/studio.py explain draft <slug>`. This creates a paid RunPod pod
     for a few minutes, so ask the user first unless they asked for the fine-tuned model. Exit 0:
     use the bot's `SCRIPT_STEP_GEMMA` text from `video-studio/tools/bot.py` as `{script_step}`.
     Exit 3 (pod failed, ledger says writer claude): use `SCRIPT_STEP_CLAUDE`. If the user does not
     want a pod, skip `explain draft` and use `SCRIPT_STEP_CLAUDE` too; the gate still checks the
     script against the brief.
  3. Fill `{lines_rule}` with the bot's `LINES_RULE`. For a redo, use `SCRIPT_STEP_REDO` and an
     empty `{lines_rule}`. Fill `{slug}`, `{topic}` and `{redo}` as before.
  `explain run` refuses a slug whose ledger row did not pass `explain gate`; never edit
  `script.md`, `gate.json` or the ledger by hand to get past it.
- `video-studio/docs/explainer-pipeline.md`: the episode.json format, stages, caches, keys, limits.
- `video-studio/docs/style-visual-explainer.md`: the look.

Every command runs from the repo root. Give the user every command in PowerShell syntax.

## Before the steps: pick the slug

- "Make the next explainer": `python video-studio/tools/studio.py explain next` prints the next
  untaken topic from `video-studio/topics.txt`.
- New: `python video-studio/tools/studio.py explain new <YYYY-MM-DD-kebab-name> --topic "..."`.
  The slug never changes once made.
- Redo or fix: work in the existing `video-studio/videos/<slug>/`. Read its `README.md`,
  `video.json` (`failed_stage`, `failed_reason`, `review`) and `runs.jsonl` first.

## Rerunning after a failure

A failure sets `failed_stage` and `failed_reason` in `video.json` and prints the stage and reason
(the line, shot or call where it can). `--from` takes only the build stages: `lint, proof, voice,
mix, words, mood, compose, audio`. A failure at `check`, `render`, `review` or `score` has no
`--from` of its own: read that command's output (for `check`, run
`python video-studio/tools/studio.py check <slug>` and read its findings), fix the cause (usually
in `episode.json`; a render or review failure can also come from HyperFrames or ffmpeg), and rerun.

`--from` runs `lint` and then only the stages from the one named onward, so rerun from the earliest
stage whose input you changed: a line's `text` or `tts` from `voice`, a quote or source from
`proof`, a mood prompt from `mood`, anchors, shots or stamps from `compose`. Rerunning from a later
stage keeps the old audio and word timings. Adding, removing, splitting or reordering lines reruns
from `proof`, because claim screenshots are numbered by line and claim position
(`<source>-L<line>C<claim>.png`). So does adding or removing a claim that is not a line's last.
First update every reference that carries a line or claim number: shot and stamp anchors
(`"<line>:<word>"`), `gfx_anchors` and their keys in `compositions/gfx.js`, and shot `claim` refs
(`"<line>.<claim>"`). Lint only checks that a ref exists, not that it still points at the same words. `voice` (Fish Audio) and `mood` (Gemini images) are paid
but cached per input, so unchanged lines and prompts cost nothing on a rerun.

## After the render

Report the exact path of `video-studio/videos/<slug>/renders/vertical-1080x1920.mp4`, the `score`
from `video.json`, and what you saw on the review sheets. `explain run` already regenerates
`CATALOG.md`. Commit only when asked; renders go through Git LFS.

## Bookkeeping the owner may ask for

- Verdict: `python video-studio/tools/studio.py verdict <slug> yes|no --reason "..."`.
- Posted numbers: `python video-studio/tools/studio.py results <slug> --platform youtube|instagram|tiktok --hold3 <pct> --watch <pct> --views <n>`.
- If the script came from the fine-tuned script model, keep its row in
  `video-studio/scripts-ledger.jsonl` current (`video-studio/docs/scripts-ledger.md`).
