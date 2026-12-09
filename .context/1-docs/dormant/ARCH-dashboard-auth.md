# ARCH: Private dashboard and owner auth


> **Dormant.** Not running since the daily cron was removed (9e3f476). Kept for reference only; do not extend this subsystem unless the user revives it. If the Vercel deployment is still live, the Telegram webhook and "Run research now" can still start it.

Scope: the one-owner login, opaque Postgres sessions, the route proxy, the dashboard page and
its chat box. Resilience profile: **Resilient** (request/response; the user confirmed no
FastFail paths on 2026-11-23). Sources: live code read on 2026-11-23.

## 1. ASCII Block Diagram
```
[Browser] --any path--> src/proxy.ts (cookie present or public path?) --no--> /login
    |
    | POST /api/auth/login (form)
    v
 login/route.ts -> loginThrottleKey(ip|account) -> login_is_allowed RPC x2
                -> credentialsAreValid -> 350 ms delay -> record_login_attempt x2
                -> createSession (random token, SHA-256 stored, 12 h expiry) -> 303 /dashboard
    |
    v
 dashboard/page.tsx -> verifySession -> getDashboardSnapshot (repository.ts:527) -> <Dashboard>
    |
    | dashboard-chat.tsx POST /api/chat {message, requestId}
    v
 chat/route.ts -> requireSession -> claim dashboard-chat:<requestId> -> saveMessage
              -> invokeWorkflow (daily if no ideas, else instruction) -> Telegram mirror
```

## 2. End-to-End User Data Flow
1. `src/proxy.ts:4`: public paths are `/login`, `/api/auth/*`, `/.well-known/workflow/*`, the
   Telegram webhook and the cron route (`:6-11`); everything else needs the session cookie to
   exist (presence only; validation happens in the route).
2. `src/app/api/auth/login/route.ts:10`: IP from `x-forwarded-for` (`:11`), two throttle keys
   (`:16`), both checked (`:18`), fixed 350 ms delay (`:25`), attempts recorded with limits 5
   (IP) and 25 (account) (`:28`), `createSession` (`auth.ts:74`).
3. `src/lib/auth.ts:115` `verifySession` / `:136` `requireSession`: hash the cookie token, find
   an unrevoked, unexpired `studio_sessions` row.
4. `src/app/dashboard/page.tsx:8`: redirects to `/login` when invalid, else renders the
   snapshot from `getDashboardSnapshot` (`repository.ts:527`), which falls back to
   `src/lib/demo.ts` without Supabase credentials (README, Local setup).
5. `src/app/api/chat/route.ts:27`: validates message (4,000 chars) and `requestId`, claims
   `dashboard-chat:<requestId>` (`:51`), stores the inbound message, runs `invokeWorkflow`
   (`:71`), mirrors every outbound message to Telegram (`:79`), returns messages or the failure
   code and `retryable` flag (`:92`).

## 3. Latency & DB/Storage Read-Write Budget
| Stage | Budget ms | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| Login | 350 fixed delay + 4 RPCs | unmeasured | rate-limit rows | rate-limit rows, session | none |
| Dashboard render | unset | unmeasured | session + snapshot queries | none | `force-dynamic`, no cache |
| Chat turn | Vercel default function limit | unmeasured | campaign, ideas | claim, messages, checkpoint | none |

## 4. Resilience Profile
| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| Login RPCs | Resilient | Supabase client default | none | none | n/a | redirect `/login?error=1` |
| Chat workflow | Resilient | function limit | owner resends; same `requestId` dedupes | none | run_version | `describeWorkflowFailure` message + code (`chat/route.ts:108`) |

## 5. Non-Negotiable Invariants, Micro-Rules & Must-Not-Fire Edge Cases
- Sessions are random 256-bit tokens; only SHA-256 hashes are stored; cookie is HTTP-only,
  secure in production, same-site strict, browser-session scoped; DB expiry 12 h.
- Lockout after 5 IP or 25 account failures for 15 minutes (`supabase/schema.sql:304`, `:319`).
- A failed attempt while already locked must NOT be recorded (`login/route.ts:26`).
- The proxy only checks cookie presence; every data route must still call `requireSession`.
- Dashboard UI follows `DESIGN.md`; no default OS scrollbar (`.db-app` rule in
  `src/app/globals.css`); never portal outside `.db-app`.
