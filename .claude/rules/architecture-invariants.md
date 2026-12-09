# Architecture invariants

Hard constraints for this codebase. Treat them as constraints, not defaults to re-litigate.

## Defaults tej-core starts every repo with

- **No feature flags.** Shipping the code is turning it on. No `*_ENABLED` booleans or kill
  switches; if cost or risk needs bounding, say so and let the user decide.
- **No keyword matching on user intent.** Never decide what a user meant with a word list,
  substring or regex over their text. Gate on a structural fact or let a model judge it.
  (Existing violations, kept as is until the user decides: `\bcancel\b` in
  `src/lib/workflow/orchestrator.ts:123` and `src/lib/telegram/handler.ts:97`. See
  `IN-FLIGHT-AUDIT.md`.)
- **Secrets stay server-side.** No feature may need a provider key in a client.
- **One choke point per side** for outbound HTTP and for model calls: Gemini through
  `src/lib/ai/gemini.ts`, search through `src/lib/search/provider.ts`, Telegram through
  `src/lib/telegram/client.ts`, database through `src/lib/repository.ts`.

## This repo (carried from `CLAUDE.md` and `AGENTS.md`)

The video-studio rule at the end is the live one. The rest govern the dormant Next.js app and
apply only if it is changed or revived.

- **The Next.js app markets only Aura Desktop on Windows.** Every concept, script, visual and
  claim stays on the desktop product. Read `src/lib/product.ts` before changing prompts or copy.
- **Never claim autonomous clicking, computer control, or permanent screen-frame storage.**
  Describe screen understanding only when screen access is enabled, and frames as ephemeral.
- **Higgsfield is manual.** No code may call Higgsfield or spend a credit.
- **The LangGraph orchestrator is the only conversational agent.** Trend Scout, Prompt Director
  and Gemini Critic are specialist subgraphs (`src/lib/workflow/specialists.ts`) that return
  structured state.
- **Human approval uses `interrupt()` and resumes from Telegram** via `Command({ resume })`
  (`src/lib/workflow/service.ts:32`). A recommended paid regeneration must pass through it.
- **Preserve prompt locked attributes during surgical revisions**, enforced in code after model
  output (`applyLocks`, `src/lib/agents/prompt-director.ts:206`), not trusted to prompting
  (lessons-learnt 2026-07-28).
- **Every long-running agent write compares `campaigns.run_version`.** Cancellation increments
  it so in-flight results go stale.
- **Every cron and Telegram event claims an idempotency key before provider calls**
  (`claim_workflow_run`, `supabase/schema.sql:194`).
- **Every upload keeps both Telegram file uniqueness and SHA-256 deduplication.**
- **Supabase records and LangGraph checkpoints are the durable source of truth.**
- **Never put a Supabase signed media URL into dashboard state or markup.** Media goes through
  `/api/media/<id>`, which validates the opaque Postgres session and sends `private, no-store`
  (lessons-learnt 2026-07-28).
- **Anonymous and authenticated Supabase roles never execute application RPC functions.**
- **video-studio is real app only.** Patches may rename, re-time or remove UI the app really
  shows, never invent it; every pixel edit is logged. `video-studio/tools/studio.py` is the only
  entry point. Scene roots carry no fixed size (lessons-learnt 2026-11-21).
