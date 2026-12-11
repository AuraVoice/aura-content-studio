# Project workflow (read by every tej-core skill and the evaluator)

Everything specific to this repo lives here, so the skills never guess. Sources: `package.json`,
`AGENTS.md` (Commands), `README.md`, `video-studio/README.md`, read 2026-11-23.

## Evidence sources (bugfix step 1)
- Primary (video-studio): `video-studio/videos/<slug>/video.json`, its README (beats, pixel
  edits, open items), `capture/` raw files, `.snapshots/` stills, and the rendered MP4s sampled
  with an ffmpeg contact sheet. The phone over adb for what the real app shows.
- Dormant Next.js app:
- Supabase tables (`supabase/schema.sql`): `workflow_runs` (every claimed cron, Telegram,
  dashboard, upload and research attempt with status and error), `campaigns` (`status`,
  `current_step`, `error`, `run_version`), `studio_messages` (every inbound and outbound message),
  `media_uploads`, `evaluations`. Read with the Supabase SQL editor; never write from a diagnosis.
- LangGraph checkpoints: Postgres schema `langgraph`, keyed by `thread_id`
  (`campaign:<date>...`).
- Vercel function logs and Vercel Workflow runs (durable research retries). The user has access;
  ask for the run id or log excerpt.
- Telegram chat with the bot (owner only).

## Suites (feature step 11, bugfix step 6, evaluator check 9)
| Area | Fast command the evaluator may run | Baseline (known failures) |
|---|---|---|
| video-studio video (primary) | `python video-studio/tools/studio.py check <slug>` | per video |
| video-studio stills | `python video-studio/tools/studio.py snapshot <slug> --format <f> --at <times>` | per video |
| Next.js app (dormant; only if `src/` changes) | `npm run lint`, `npm run typecheck`, `npm test` | unrecorded |

Slow, paid or user-run commands (the evaluator never runs these; it asks for recorded output):
`npm run build`, `npm run dev`, `studio.py preview <slug>`, any adb capture session.

Renders: the building agent (not the evaluator, not the user) runs
`python video-studio/tools/studio.py render <slug>` and `studio.py review <slug>` itself, logs the
output, and opens the MP4 for the owner. A video is not done until it is rendered and reviewed.
While a slug renders, never run `check`, `snapshot` or `preview` on it: they reset the same
`.build/<slug>-<format>/` folder the render reads (`tools/studio.py` `build`). The evaluator asks
before running them.

## Evals
| Subsystem | Eval command | Paid? |
|---|---|---|
| Agents (Trend Scout, Prompt Director, Gemini Critic) | none; unit tests use mocks | n/a |

## Contract doc and in-flight audit
Contract doc for cross-repo shapes: none. The shared contract is product truth:
`src/lib/product.ts` must match what Aura Desktop (`MobileApps/Aura-Desktop`) really does, and
video-studio captures must come from the real mobile app (`MobileApps/Aura`).
In-flight audit: `.context/2-specs/IN-FLIGHT-AUDIT.md`. Lessons-learnt file: `lessons-learnt.txt`.

## UI rules (feature step 6)
`DESIGN.md` is the visual source of truth for the dashboard; read it before any UI decision. No
default OS scrollbars (CLAUDE.md; the named `.db-app` scrollbar rule is not in `src/` today). A clickable mockup is not
required before approval unless the change is a new screen.

## Release (release skill)
- Next.js app: the user pushes to GitHub (`AuraVoice/aura-content-studio`) and Vercel deploys.
  Never push; advise the user to push.
- Schema changes: the user reruns `supabase/schema.sql` in the Supabase SQL editor.
- Telegram webhook re-registration after a URL change (README, Telegram setup).
- video-studio: renders are produced by `studio.py render`, then `studio.py catalog`; renders,
  captures and fonts go through Git LFS, music never goes to git.
- Version file: `package.json` `version`. No changelog. Known issues: `IN-FLIGHT-AUDIT.md` Open.

## Sync (compound step 5)
Shared harness files to keep identical across `repos`: none yet (sibling repos are not set up
with tej-core). Per-repo: everything under `.claude/rules/` and `.context/`.

## Evaluator: extra checks
- No em dash character anywhere in a diff (copy, code, comments, docs).
- No code calls Higgsfield or starts a paid generation.
- Product copy or prompts changed without reading `src/lib/product.ts` first is a reject.
- No claim of autonomous clicking, computer control, or permanent screen-frame storage.
- Every long-running agent write passes the expected `run_version`.
- Every new scroll container hides its scrollbar or styles a slim one; no portal outside `.db-app`.
- video-studio: any pixel edit is logged in the video README and `video.json` `pixel_edits`.
