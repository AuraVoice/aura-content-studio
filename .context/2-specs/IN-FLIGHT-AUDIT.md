# In-flight audit

What is shipped, committed, pushed but undeployed, and open, across every repo in scope.
`/tej-core:compound` keeps this current; `/tej-core:release` reads it before any deploy. Mark a
claim **VERIFY** when git history alone cannot confirm it.

## 1. Shipped
| Work | Commit(s) | Date |
|---|---|---|
| Video studio for code-built Aura promo videos (merged PR #5) | c9d2207, e63f39d | VERIFY deploy n/a (local tooling) |
| Disable daily content cron | 9e3f476 | VERIFY Vercel deploy |
| Dashboard scroll lock fix (merged PR #4) | dec6b4f, 75b5e42 | VERIFY Vercel deploy |

## 2. Committed or pushed, not deployed
| Work | Commit(s) | Deploy target |
|---|---|---|
| none known | | |

## 3. Uncommitted
| Work | Files |
|---|---|
| None with real content changes. The session-start status listed LFS files under `video-studio/shared/` and `videos/2026-11-21-play-store-launch/` as modified with git filters off; `git status` with filters on is clean (2026-11-23). | |

## 4. Open
| Item | Since | Notes |
|---|---|---|
| Doc drift: README says `vercel.json` schedules daily research at 15:00 UTC; `vercel.json` has no `crons` and `src/app/api/cron/daily/route.ts:11` returns `daily_cron_disabled` | 2026-11-23 (cron disabled in 9e3f476) | README left as written |
| Doc drift: `CLAUDE.md` Working style names a `.db-app *::-webkit-scrollbar` rule in `dashboard.css`; neither the file nor any `webkit-scrollbar` rule exists in `src/` (`.db-app` class is in `src/app/globals.css`) | 2026-11-23 | CLAUDE.md left as written |
| Keyword match on user intent: `\bcancel\b` regex in `src/lib/workflow/orchestrator.ts:123` and `src/lib/telegram/handler.ts:97` (with `\bskip\b` exclusion) conflicts with the tej-core "no keyword matching" default | 2026-11-23 | user decides whether to keep; e.g. "don't cancel the hook" cancels the campaign |
| Silent catches: `workflows/research-delivery.ts:152`, `:183`, `:200` drop the error (attempt failure is recorded in `workflow_runs` by `research-run.ts:331` only when the throw came from there); `src/lib/agents/trend-scout.ts:143` `.catch(() => [])` discards the search failure reason | 2026-11-23 | lessons-learnt 2026-07-29 says provider errors are preserved; verify |
| Silent catches in the vendored effects skill: `.claude/skills/effects/scripts/fx.py:68` `except Exception: pass`, and `:1407` sets the emoji font to None with no message. `:1407` reads the Apple emoji font path, so on Windows `fire-word` and `comment-box` drop their emoji silently | 2026-12-13 (add-effects-skill) | left verbatim as vendored; PolyForm allows patching for a permitted purpose if wanted |
| Vendored effects skill on Windows: `.claude/skills/effects/scripts/setup.sh` calls `.venv/bin/python`, but a Windows venv puts it at `.venv\Scripts\python.exe`, so setup fails loudly on the owner's machine | 2026-12-13 (add-effects-skill) | left verbatim; untested on Windows |
| No explicit timeout on Gemini calls (`src/lib/ai/gemini.ts:31`, `:77`) | 2026-11-23 | bounded only by the function's maxDuration |
| Dormant app may still be reachable: if the Vercel deployment is live, the Telegram webhook and dashboard "Run research now" still start the orchestrator (Gemini, Brave); Supabase project still up | 2026-11-23 | user to pause Vercel project, Supabase project and Telegram webhook when sure (option B later) |
| `src/lib/database.types.ts` referenced by `npm run db:types` does not exist | 2026-11-23 | informational |
