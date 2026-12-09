---
paths:
  - "src/**"
  - "workflows/**"
---

# Resilience profiles

Every network or model call belongs to exactly one profile. Name it in every spec, plan and PR.
Real per-subsystem behavior is in each `.context/1-docs/ARCH-*.md` section 4.

## FastFail

For live turns a person is waiting on (voice, typing assist, interactive UI round trips).
Paths: none. The user confirmed on 2026-11-23 that no path in this repo is a live turn; dashboard
chat and uploads are request/response, research is a durable background job.
`fastfail_path_regex` in `.context/tej-core.json` is empty to match.

1. **Zero retries on the live path.** No retry loop, no backoff while the user waits.
2. **Strict first-byte deadline, instant fallback** to another provider in the same turn.
3. **Fail open on capture.** Never drop the user's input because a provider is down.
4. **Degrade to the plain result.** The user always gets something correct, never a stall.

| Shape | Allowed? |
|---|---|
| Retry or backoff inside one live turn | No |
| A user-pressed "Retry" (a new turn the user asked for) | Yes |
| A durable background queue that survives restarts | Yes; mark the line `fastfail-exempt: durable queue` |
| Reopening a stalled device or socket | Yes; mark `fastfail-exempt: device recovery` |

## Resilient

For background, agent and request/response work. Paths: `src/app/api/**`, `src/lib/**`,
`workflows/**`.

1. **Bounded retries (1 to 2) with exponential backoff plus jitter** on transient failures only
   (429, 5xx, connection reset, read timeout). Honour `Retry-After`
   (Brave does: `src/lib/search/provider.ts:22`).
2. **Fail fast on deterministic errors:** 4xx, auth, validation, content policy, truncated output.
3. **Fallback chain**, and a fallback that changes price or capability logs the hop
   (Trend Scout evergreen ideas, Prompt Director rate-limit package).
4. **Cancellation propagates.** Here cancellation is `campaigns.run_version`: a late result
   fails its expected-version write and is marked stale.
5. **Agent loops stop on progress, never on a clock.** Retries never count as progress.
6. **Every failure carries its cause** to the owner (Telegram message, dashboard error,
   `workflow_runs.error`).

Exception already in the code: the durable research workflow (`workflows/research-delivery.ts`)
retries without a cap until Telegram confirms delivery, with backoff from 30 s capped at 1 h,
and stops only on a run_version change or cancellation. That is a durable queue by design
(README, Manual research runs).

## Both profiles

- Every `catch` names what it catches and keeps the cause. Silent catches are rejected by the
  Stop hook. Existing silent catches are listed in `IN-FLIGHT-AUDIT.md` Open.
- Timeouts are explicit at every boundary; no call waits unbounded.
