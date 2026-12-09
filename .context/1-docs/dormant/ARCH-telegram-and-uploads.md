# ARCH: Telegram bot, video uploads and media serving


> **Dormant.** Not running since the daily cron was removed (9e3f476). Kept for reference only; do not extend this subsystem unless the user revives it. If the Vercel deployment is still live, the Telegram webhook and "Run research now" can still start it.

Scope: the owner's Telegram channel (instructions, approvals, video uploads), dashboard browser
uploads, the Gemini Critic review they trigger, and the authenticated media route that streams
stored videos back. Resilience profile: **Resilient**. Sources: live code read on 2026-11-23.

## 1. ASCII Block Diagram
```
[Telegram owner] --webhook + secret header--> /api/telegram/webhook
                                                   |
                                                   v
                                    src/lib/telegram/handler.ts handleTelegramUpdate
                     chat allowlist -> saveMessage(update_id unique) -> claim telegram:<update_id>
                       | cancel text            | video                     | text
                       v                        v                           v
                 cancelCampaign       getTelegramFile + download      invokeWorkflow(instruction)
                                      saveUpload (file_unique_id + sha256)
                                                 v
                                      invokeWorkflow(video_uploaded) -> run_gemini_critic
                                                 v
                                      sendAndStore -> Telegram

[Dashboard upload] --prepare--> /api/uploads --signed storage upload URL--> Supabase Storage
                   --complete (signed intent)--> /api/uploads -> saveBrowserUpload -> claim key
                                                 -> invokeWorkflow(video_uploaded)

[Dashboard <video>] --GET /api/media/<id> (session cookie, Range)--> downloadUpload -> bytes
```

## 2. End-to-End User Data Flow
1. `src/app/api/telegram/webhook/route.ts:8`: rejects a wrong
   `x-telegram-bot-api-secret-token` with 401, then `handleTelegramUpdate`.
2. `src/lib/telegram/handler.ts:62`: drops chats other than `TELEGRAM_ALLOWED_CHAT_ID` (`:66`);
   gets or claims the active campaign; `saveMessage` with `telegramUpdateId` returns falsy on a
   redelivered update (`:73-82`); claims `telegram:<update_id>` (`:86`).
3. Cancel text (`\bcancel\b` and not `\bskip\b`, `:97`) calls `cancelCampaign` and replies.
4. Video (`videoFrom`, `:39`): requires a latest prompt (`:107`), downloads via Bot API
   (`client.ts:54`, `:61`, 120 s timeout), `saveUpload` stores bytes privately with Telegram
   unique id and SHA-256 (`repository.ts:320`).
5. `invokeWorkflow` (`workflow/service.ts:21`) runs the orchestrator; `run_gemini_critic`
   (`orchestrator.ts:249`) downloads the upload and calls `runGeminiCritic`
   (`agents/gemini-critic.ts:43`, `ai/gemini.ts:77`), stores a timestamped verdict, and may
   interrupt for regeneration approval.
6. Replies go out through `sendAndStore` (`handler.ts:47`), split at 3,900 chars
   (`client.ts:25`). Any thrown error completes the run as failed, tells the owner no
   Higgsfield credits were spent, and rethrows (`handler.ts:143`).
7. Dashboard upload: `src/app/api/uploads/route.ts:61`. `prepare` validates type and size
   (250 MB, `:23`), dedupes by SHA-256 (`:82`), returns a Storage signed upload URL plus a signed
   30 minute intent (`upload-intent.ts`). `complete` verifies the intent (`:136`), rejects if
   run_version changed (`:141`), saves the row, claims `nextUploadReviewKey` (`:170`), runs the
   critic and stores outbound messages.
8. `src/app/api/media/[id]/route.ts:14`: `requireSession`, `downloadUpload`, serves full body or
   a byte range with `Cache-Control: private, no-store`.

## 3. Latency & DB/Storage Read-Write Budget
| Stage | Budget ms | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| Webhook function total | 300,000 (`vercel.json` maxDuration) | unmeasured | campaign, prompt | studio_messages, workflow_runs | none |
| Telegram API call | 30,000 | unmeasured | | | |
| Telegram file download | 120,000 | unmeasured | | Storage object, media_uploads | |
| Gemini video critique | no timeout in code | unmeasured | Storage object | evaluations, checkpoint | |
| Upload route | 300,000 (`maxDuration`) | unmeasured | campaign, prompt, uploads | media_uploads, workflow_runs | |
| Media GET | unset | unmeasured | session, full object download per request | none | none (no-store) |

## 4. Resilience Profile
| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| Telegram webhook processing | Resilient | 300 s function | Telegram redelivery, deduped by update_id and claim | none | run_version | "I hit a workflow error and did not spend any Higgsfield credits..." (`handler.ts:147`) |
| Bot API (`client.ts:12`) | Resilient | 30 s | none | none | none | Bot API `description` |
| Gemini Critic | Resilient | none set in code | per `gemini.ts` | none | run_version | upload route "the critic could not finish" (`uploads/route.ts:220`) |
| Dashboard upload complete | Resilient | 300 s | owner retries; claim key dedupes | reuse existing upload by SHA | run_version check (`:141`) | 409 "The campaign changed while this video was uploading" |

## 5. Non-Negotiable Invariants, Micro-Rules & Must-Not-Fire Edge Cases
- Only the allowlisted chat is processed (`handler.ts:66`); any other chat is ignored silently
  by design.
- Every upload keeps Telegram file uniqueness and SHA-256 dedup.
- A redelivered Telegram update must NOT run the workflow twice (`saveMessage` unique update id,
  then the claim).
- A re-uploaded identical video that already has an evaluation must NOT re-run the critic
  (`uploads/route.ts:84`, `:166`).
- Never put a signed media URL in dashboard state; the dashboard uses `/api/media/<id>`. The
  signed URL in `prepare` is an upload URL handed to the browser for one PUT only.
- Media responses always validate the session and send `private, no-store`.
- `media/[id]` downloads the whole object even for a Range request (`:25`); acceptable at
  current clip sizes, noted for scale.
