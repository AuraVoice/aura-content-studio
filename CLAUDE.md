## Working style

- Never use em-dashes anywhere, in UI copy or in code/comments. Use plain human phrasing, not AI-sounding wording.
- Never ship the default OS scrollbar. The dashboard hides scrollbars app-wide via `.db-app *::-webkit-scrollbar` (`dashboard.css`); any new scroll container must either hide its scrollbar or use a slim custom-styled one. Watch portaled elements: anything rendered outside `.db-app` (e.g. a `createPortal` to `document.body`) loses both that scrollbar rule and the `--db-*` tokens, so it falls back to raw chrome and a transparent background. Portal into `.db-app` instead.
- Ask before running long-running or launching commands (`npm run tauri dev`, etc.) - the user runs those themselves and reports back, since they iterate faster than a tool-call round trip and Claude can't visually verify a GUI window anyway. Fast, silent checks (`cargo check`, `tsc --noEmit`) are fine to run directly.
- Only change what was asked. Don't refactor, rename, reorganize, or reformat anything else in the same pass; mention other issues noticed at the end instead of touching them.
- Before deleting a file, dropping generated assets, or removing a dependency, say what will be affected before doing it.
- End a task with a brief status update: what changed, what was left untouched, what needs the user's attention next.
- Log in [`lessons-learnt.txt`](./lessons-learnt.txt) at the repo root ONLY when a real problem was overcome: a bug, a silent failure, a non-obvious constraint that broke (or would have broken) something, or a review finding - with problem, issue, solution, justification, date. Do NOT log routine feature work, additive changes, or design decisions that shipped without a problem being solved; a task producing working code is not a lesson. If nothing failed or surprised you, add nothing.
- when explaining a plan: potray in examples and user data flow rather than lengthy text.
- Ask for approval in direct, short English: a numbered list of what will change, then one yes/no question.
- NEVER Push code to github without me explicitly saying, this doesn't include a plan where you propose to push commits to git. Always advice me to push. 

## Skill routing

When the user's request matches an available skill, ALWAYS invoke it using the Skill
tool as your FIRST action. Do NOT answer directly, do NOT use other tools first.
The skill has specialized workflows that produce better results than ad-hoc answers.

Key routing rules:
- Product ideas, "is this worth building", brainstorming -> invoke office-hours
- Bugs, errors, "why is this broken", 500 errors -> invoke investigate
- Ship, deploy, push, create PR -> invoke ship
- QA, test the site, find bugs -> invoke qa
- Code review, check my diff -> invoke review
- Update docs after shipping -> invoke document-release
- Weekly retro -> invoke retro
- Design system, brand -> invoke design-consultation
- Visual audit, design polish -> invoke design-review
- Architecture review -> invoke plan-eng-review
- Save progress, checkpoint, resume -> invoke checkpoint
- Code quality, health check -> invoke health

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

## Aura Content Studio

- The Next.js app (`src/`, `supabase/`, `workflows/`) is only for Aura Desktop marketing on Windows. The rules in this section apply to it.
- Aura Desktop is a Windows AI voice companion. Read `src/lib/product.ts` before changing product claims.
- Never claim autonomous clicking, computer control, or permanent screen-frame storage.
- Higgsfield generation is manual. No implementation may spend a Higgsfield credit.
- The LangGraph orchestrator is the only conversational agent. Specialist agents return structured state.
- Human approval uses LangGraph `interrupt()` and resumes from Telegram.
- Preserve prompt locked attributes during surgical revisions.
- Use Supabase application records and LangGraph checkpoints as the durable source of truth.

## Video studio (`video-studio/`)

- Code-built promo videos and store art for Aura (mobile and desktop) from real captured screens, rendered with HyperFrames. Independent of the Next.js app.
- For any promo video, app ad, Reels/Shorts/TikTok cut, Play Store video or feature graphic, invoke the `aura-promo-video` skill (`.claude/skills/aura-promo-video/SKILL.md`) first, and read `video-studio/README.md`.
- For a faceless explainer ("make the next explainer", a topic or news short, redoing one, or its verdict or results), invoke the `aura-explainer-video` skill (`.claude/skills/aura-explainer-video/SKILL.md`) first, not `aura-promo-video`.
- Follow the strict folder structure in `video-studio/README.md`; `video-studio/tools/studio.py` is the only entry point (new, prepare, check, snapshot, preview, render, catalog).
- Real app only: patches may rename, re-time or remove UI the app really shows, never invent it. Log every pixel edit in the video's README and `video.json`.
- Music is never committed. Renders, captures and fonts go through Git LFS.
- The `effects` skill (`.claude/skills/effects/`, 56 effects added to a finished MP4) is Vibha Ramprakash's work under PolyForm Noncommercial 1.0.0. Its `LICENSE` governs and must stay with it; the licence section of its README is out of date.
  - Use it only on an explainer, only when the user names an effect or asks for effects, and only while the explainers are not monetized, sponsored or promoting Aura. Never use it on a promo video, app ad or store art, even for a zoom, grade or effect: those stay in `aura-promo-video`. Redoing or fixing an explainer goes to `aura-explainer-video` first.
  - This repo's rules beat the skill's own steps: ask before `scripts/setup.sh` or any install, give the user commands in PowerShell, take word times from the video's `assets/voice/words.json` and never run `scripts/words.py` (it installs faster-whisper on its own), and put check stills in the video's `.snapshots/`, not `renders/`.
  - Set every text, name, handle, title and number option yourself and never leave one at its default: the defaults are the author's name, handle, reel titles, view counts and lines that promote her pack. SKILL.md's options column is incomplete, so read each effect's options from its `e.o.get(...)` calls in `scripts/fx.py` before use; `comment-box` `handle`, `check-pills` `handle` and `profile-wall` `name` print her handle and are not in that column. Ask the user which handle to show. Never use `headline-wall`, which prints her handle on every card whatever you pass. `glass-widgets` always draws a pill: the default look hard-codes "Edited by Claude", and `look=simple` takes a `pill` option.
  - Effects run only on a finished render. Write the plan JSON and `<deliverable>_effects.mp4` into that video's `renders/`, never over the deliverable, and log each effect in that video's README and `video.json` `pixel_edits`. `studio.py review` does not check this file, so look at the skill's still frames before calling it done. A rerun of the explainer leaves that file out of date, so redo the effects after one.

## Design System

Always read DESIGN.md before making visual or UI decisions.
All font choices, colors, spacing, and aesthetic direction are defined there.
Do not deviate without explicit user approval.
In QA mode, flag any code that does not match DESIGN.md.

## tej-core router

This section only routes; detail lives in `.claude/rules/` and `.context/1-docs/`. The live part
of this repo is `video-studio/`. The Next.js campaign app (`src/`, `supabase/`, `workflows/`) is
dormant since the daily cron was removed (9e3f476): keep it, do not extend it unless asked.

| Repo | Path | Role |
|---|---|---|
| aura-content-studio (this) | `C:/Users/varun/MobileApps/aura-content-studio` | Live: video-studio. Remote `AuraVoice/aura-content-studio` |
| Aura (mobile) | `C:/Users/varun/MobileApps/Aura` | What phone videos film; read its code only to know what is real |
| Aura Desktop | `C:/Users/varun/MobileApps/Aura-Desktop` | What desktop videos film |
| Aura Web | `C:/Users/varun/MobileApps/Aura-Web` | Marketing site, URLs on end cards |

### STOP: before planning or editing any file, read its ARCH doc (`.context/1-docs/`)

| Paths | Read first |
|---|---|
| `video-studio/` | `ARCH-video-studio.md` (primary) |
| `src/app/api/research/`, `src/app/api/cron/`, `workflows/`, `src/lib/workflow/`, `src/lib/agents/`, `src/lib/ai/`, `src/lib/search/` | `dormant/ARCH-research-workflow.md` |
| `src/app/api/telegram/`, `src/lib/telegram/`, `src/app/api/uploads/`, `src/app/api/media/`, `src/lib/upload-intent.ts` | `dormant/ARCH-telegram-and-uploads.md` |
| `src/proxy.ts`, `src/lib/auth*.ts`, `src/app/api/auth/`, `src/app/api/chat/`, `src/app/dashboard/`, `src/app/login/`, `src/components/` | `dormant/ARCH-dashboard-auth.md` |
| `src/lib/repository.ts`, `src/lib/supabase.ts`, `supabase/` | `dormant/ARCH-data.md` |

Always-on rules: `.claude/rules/` (`architecture-invariants.md` hard constraints,
`project-workflow.md` suites, evidence sources, release steps).

### Core micro-invariants
- Done means the symptom is observed gone on the real surface; otherwise say "unverified". For a
  video that means rendered and looked at, not "check passed".
- Real app only in every frame; every pixel edit logged in the video README and `video.json`.
- Trace the path, never trust a comment. Failures keep their cause.

### tej-core skills
| Skill | Does |
|---|---|
| `/tej-core:feature` | ARCH read, `SPEC-<slug>.md`, approval stop, build, evaluator loop, compound |
| `/tej-core:bugfix` | Taxonomy incl. must-not-fire cases, explain first, root-cause fix, evaluator, compound |
| `/tej-core:search` | Read-only call graph + latency/resilience audit to `.context/4-scratchpad/` |
| `/tej-core:pr` | Evaluator + duplication review, commit hygiene, PR draft to scratchpad |
| `/tej-core:release` | Multi-repo preflight scorecard; asks before any build, tag, push or deploy |
| `/tej-core:compound` | Updates ARCH docs, rules, in-flight audit, archives specs |
