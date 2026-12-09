# ARCH: Research workflow and LangGraph orchestrator


> **Dormant.** Not running since the daily cron was removed (9e3f476). Kept for reference only; do not extend this subsystem unless the user revives it. If the Vercel deployment is still live, the Telegram webhook and "Run research now" can still start it.

Scope: how a research request (manual button, or the disabled daily cron) becomes three ranked
ideas in Telegram, and how the orchestrator routes every event (research, instruction, upload,
cancel) through the specialist subgraphs. Resilience profile: **Resilient** (durable queue for
research delivery). Sources: live code read on 2026-11-23; paths relative to the repo root.

## 1. ASCII Block Diagram
```
[Dashboard "Run research now"]            [Vercel Cron] (disabled: returns daily_cron_disabled)
        | POST {requestId}                       |
        v                                         v
 /api/research/run  --start()-->  workflows/research-delivery.ts  (Vercel Workflow, durable)
                                   initializeResearch (step) -> claim request key
                                   loop: runResearchAttempt (step), sleep(30s..1h backoff)
                                          |
                                          v
                           src/lib/workflow/research-run.ts executeResearchRun
                           claim attempt key -> invokeWorkflow -> send Telegram -> complete run
                                          |
                                          v
                  src/lib/workflow/service.ts invokeWorkflow (resume or fresh input)
                                          |
                                          v
              src/lib/workflow/orchestrator.ts  StateGraph + PostgresSaver("langgraph")
   route_event --> run_trend_scout --> request_idea_approval [interrupt] --> resolve_idea
       |                |  error -> handle_research_failure      |-> load_direction_context
       |                                                          |    -> run_prompt_director
       |--> run_gemini_critic -> request_regeneration_approval [interrupt] -> resolve_regeneration
       |--> cancel_campaign (run_version + 1)          |--> mark_skipped / finish_without_regeneration
       '--> noop
                                          |
                        specialists.ts subgraphs -> agents/* -> ai/gemini.ts, search/provider.ts
                                          |
                                          v
                         src/lib/repository.ts -> Supabase RPC + tables
```

## 2. End-to-End User Data Flow
1. `src/components/manual-research-button.tsx`: owner clicks; the browser sends a `requestId`
   (reused on browser retries of the same click).
2. `src/app/api/research/run/route.ts:20` POST: `requireSession`, validates `requestId`
   (`:33`), builds thread `campaign:<date>:manual:<requestId>` (`:38`), `start()`s
   `deliverResearchUntilTelegram` with base key `manual-research:<date>:<requestId>` (`:41`).
   Returns `{queued, runId}` immediately.
3. `workflows/research-delivery.ts:36` `initializeResearch` ("use step"): `claimDailyCampaign`,
   claims `<base>:request` (`:48`); a different execution or superseded thread ends the run with a
   `terminalReason` (`:60`). Manual runs call `beginManualResearch` (repository.ts:71) to take a
   fresh thread and run_version.
4. `research-delivery.ts:92` `runResearchAttempt`: checks run_version and `cancelled_at`
   (`:105`), sets status `researching` with the expected version (`:115`), calls
   `executeResearchRun` with key `<base>:attempt:<n>` (`:140`).
5. `src/lib/workflow/research-run.ts:248` `executeResearchRun`: `claimWorkflowRun` (`:257`);
   duplicate returns early (`:263`). Otherwise `invokeWorkflow` with eventType `daily` (`:275`),
   sends every message to Telegram and stores it (`:288`), completes the run row.
6. `src/lib/workflow/service.ts:21` `invokeWorkflow`: loads graph state by thread; an
   `instruction` with a pending interrupt resumes with `Command({ resume })` (`:32`), anything
   else starts fresh input. Collects `outboundMessages` plus interrupt messages.
7. `orchestrator.ts:122` `route_event`: `\bcancel\b` regex on owner text first (`:123`), then
   eventType. `run_trend_scout` (`:131`) calls `trendScoutSubgraph`, saves ideas with expected
   version (`saveTrendIdeas`, RPC `save_trend_ideas_if_current`), sets `awaiting_idea`.
8. `src/lib/agents/trend-scout.ts:140` `runTrendScout`: `dailyTrendResearch` (Brave, paced and
   retried on 429, `search/provider.ts:72-80`); empty research falls back to evergreen ideas
   (`:149`); Gemini structured output via `generateStructured` (`ai/gemini.ts:21`, up to 2
   attempts with validation feedback).
9. `request_idea_approval` (`orchestrator.ts:175`) `interrupt()`s with the idea list. The
   checkpoint persists in Postgres schema `langgraph` (`orchestrator.ts:28`).
10. A later Telegram or dashboard instruction resumes (step 6), `resolve_idea` (`:183`) selects
    or skips, `load_direction_context` (`:192`) and `run_prompt_director` (`:207`) store a
    versioned prompt with locked attributes (`prompt-director.ts:314`, `applyLocks` `:206`).
11. Back in step 4: `telegramDelivered` returns `{delivered:true}` and the workflow ends
    (`research-delivery.ts:203`); otherwise it sleeps `researchRetryDelayMs` (30 s doubling, cap
    1 h, `:24`) and tries attempt n+1.

## 3. Latency & DB/Storage Read-Write Budget
| Stage | Budget ms | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| POST /api/research/run to queued | unset | unmeasured | session row | workflow start | none |
| initializeResearch | unset | unmeasured | campaign | claim rows, campaign update | none |
| Brave research (5 topic groups, paced) | 25,000 per request timeout | unmeasured | none | none | none |
| Trend Scout Gemini call | no timeout in code | unmeasured | none | none | none |
| save ideas + Telegram send | Telegram 30,000 timeout | unmeasured | campaign | trend_ideas, studio_messages, workflow_runs, checkpoint | none |
| Retry wait | 30,000 to 3,600,000 | by design | | | |

## 4. Resilience Profile
| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| Durable research loop | Resilient (durable queue) | per step, platform | unbounded until Telegram delivery, 30 s to 1 h backoff | none | run_version change or `cancelled_at` ends it | dashboard `current_step` "Research retry n scheduled" |
| Brave Search | Resilient | 25 s (`provider.ts:77`) | on 429, honours Retry-After (`:22`) | evergreen ideas | none | errors collected per topic |
| Gemini structured (`gemini.ts:21`) | Resilient | none set in code | 2 attempts with validation feedback | Trend Scout evergreen, Prompt Director rate-limit package (`prompt-director.ts:76`) | none | `StructuredOutputError` |
| Telegram send (`telegram/client.ts:12`) | Resilient | 30 s | none in client; durable loop retries | none | none | throws `description` |
| Trend Scout failure in graph | Resilient | | | `handle_research_failure` (`orchestrator.ts:157`) | | Telegram "Aura research failed before any ideas were saved" (suppressed inside durable attempts, `research-run.ts:283`) |

## 5. Non-Negotiable Invariants, Micro-Rules & Must-Not-Fire Edge Cases
- The orchestrator is the only conversational agent; specialists return structured state
  (`specialists.ts`).
- Every write after an agent call passes the expected `run_version` (`updateCampaign`,
  `repository.ts:109`); a mismatch returns null and the node marks `stale`
  (`orchestrator.ts:137`, `:143`).
- Every event claims an idempotency key before any provider call (`research-run.ts:257`,
  `research-delivery.ts:48`).
- A same-click browser retry must NOT start a second run (same `requestId` reuses the request
  claim). A new click MUST start a new run (new `requestId`).
- A daily run whose thread was replaced by a manual run must NOT proceed
  (`research-delivery.ts:70`).
- Higgsfield is never called; regeneration only after `request_regeneration_approval`
  interrupt (`orchestrator.ts:294`).
- The daily cron is disabled in code (`src/app/api/cron/daily/route.ts:11`) and `vercel.json`
  has no `crons` entry, while README still describes a 15:00 UTC schedule (drift, see audit).
