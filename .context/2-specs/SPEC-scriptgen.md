---
spec: SPEC-scriptgen
status: in_progress      # Varun approved 2026-12-13 with the recommended pick on all four decisions:
                         # new pod per run on a network volume, gate on claude -p, EXPLAINER_BOT_TOKEN, 3 samples
owner_repos: [aura-content-studio (video-studio/), PraxisMOE (read only, code lifted from it)]
arch_docs: [ARCH-video-studio.md]
profile: Resilient
created: 2026-12-13
---

# SPEC: scriptgen, the fine-tuned model writes the draft, Claude checks it, the ledger keeps it

Request (Varun, 2026-12-13): one repo for the daily video automation. Wake RunPod when scripts are
needed, let the PraxisMOE model write them, have Claude correct and verify them and save them to the
ledger, then build the video with the existing tools and send it over the "content-studio" Telegram
bot. Pick one repo and map everything from MotionLab, UGC - Content Creation and PraxisMOE into it.
Repo picked: aura-content-studio (`video-studio/`), the only one that already runs topic to Telegram.

## 0. The story and the class it belongs to

You want to type a topic into Telegram and get a finished video back, written by your own model.
Right now half of that is automatic and half is by hand. The bot (`video-studio/tools/bot.py`) takes
`/explain <topic>`, starts a headless `claude -p` that researches and writes `episode.json`, and
`studio.py explain run` builds and renders it. Claude writes those scripts, not your Gemma model.
Your model's scripts come from a different path: you create a RunPod pod by hand, SSH in, run
`reels_gen_pod.py` from PraxisMOE's gitignored scratch folder, and paste the output into
`video-studio/scripts-ledger.jsonl`. The ledger shows why the check matters: in the 2026-12-12 batch
Claude fixed 9 of 63 facts (14%) in the drafts. The music-chills draft says "They asked 400 people"
and no brief point says that.

What I want to do is split the agent's single step into three: Claude researches and writes the
**brief** (the facts with their sources), the pod writes three **drafts** from that brief and is
terminated, then Claude **gates** the drafts: every claim must match a brief point, anything new is
cut or rewritten from the brief, and the fixed script is checked again. Every step writes to the
ledger row the moment it happens. After that, nothing changes: `episode.json`, `explain run`, the
render, and the MP4 back in Telegram with Approve and Reject.

Why it should work: each piece already ran once. The pod create and terminate code is
in PraxisMOE's `runpod/budget.py`, generation took 47 s for 15 prompts on an A40 (ledger,
2026-12-13), the claims judge is written (`data/reel_claims.py`), and the ledger already has every
field this needs.

| Shape | Example input | Wanted output | Fires? |
|---|---|---|---|
| Core | `/explain why songs give you chills` | brief, 3 Gemma drafts, gate picks or fixes one, episode.json, render, MP4 in Telegram; ledger row `rendered`, `writer: gemma` | yes |
| Core: draft invents a fact | sample says "400 people", brief has no such point | claim matched `new`, cut or rewritten from the brief, one `edits` line with why, `facts_fixed` +1, fixed script re-gated | yes |
| Core: `studio.py explain draft <slug>` from a terminal | slug with a brief.json | same as the bot path, without Telegram | yes |
| Near miss: pod cannot start (no A40, API error, budget) | RunPod returns 5xx or no GPU | Claude writes the script as today, ledger `writer: claude`, `pod_failed: <reason>`, Telegram caption says so | MUST NOT stop the day's video silently, MUST NOT hide the hop |
| Near miss: every draft fails the gate twice | 3 samples, each still has a `new` claim after one fix | ledger `rejected` with each reason, Telegram message, no render | MUST NOT render |
| Near miss: truncated draft | `ended: false` (ran out of tokens) | skipped by the gate, counted as `truncated` | MUST NOT be picked |
| Near miss: `/redo <slug> <note>` | "shorter hook" | Claude edits episode.json as today | MUST NOT wake the pod |
| Near miss: `explain run <slug>` on an existing episode | rerun from `compose` | unchanged | MUST NOT wake the pod |
| Near miss: Aura promo video | `aura-promo-video` skill | unchanged, real-app rules | MUST NOT go through scriptgen |
| Near miss: anything after Approve | owner taps Approve | unchanged: "Post it, then send /results" | MUST NOT post anywhere |
| Near miss: the fix step adds a fact | Claude "improves" a line with a new number | re-gate finds `new`, sample rejected | MUST NOT pass |

## 1. ASCII block diagram

`*` marks new or changed. Everything else exists today.

```
 Telegram /explain <topic>                     studio.py explain draft <slug>*  (terminal)
        |                                                 |
        v                                                 |
 bot.py run_job*  --explain new-->  videos/<slug>/ (episode.json skeleton)
        |                                                 |
        v                                                 v
 claude -p  agent_prompt.md*  step A: research --> videos/<slug>/brief.json*
        |   (sources + key points c1..cN, each with its quote and URL)
        v
 tools/scriptgen/ *  -------------------------------------------------------------+
   runpod.py*  create pod (A40, network volume, stopAt now+30 min, cap $0.25)      |
        |      wait for SSH                                                        |
        v                                                                          |
   ssh: python /workspace/scriptgen/gen_one.py  <  brief (stdin)                   |
        |      Gemma 3 12B + reels-sft-v1 checkpoint-210, 3 samples (stdout JSONL) |
        v                                                                          |
   runpod.py*  terminate (always, in finally; retries from budget.py)              |
        |                                                                          |
        |   pod failed at any step --> writer: claude (reason kept) ---------------+--> step B as today
        v
 ledger.py*  scripts-ledger.jsonl row: briefed -> generated (samples verbatim)
        |
        v
 claude -p  agent_prompt.md*  step B: gate                       (judge prompt from reel_claims.py)
        |   claims per sample -> brief id or `new`; code picks the first clean, ended sample;
        |   else fix the best one from brief points only, log each edit, re-gate once
        v
 ledger.py*  picked_sample, edits, facts_total, facts_fixed, final_script -> in_build
        |
        v
 episode.json lines (step C, as today) --> studio.py explain run --> check > render > review
        |
        v
 MP4 to Telegram (caption adds writer and facts fixed*) --> verdict --> /results --> ledger posted/results*
```

## 2. End-to-end data flow

1. **Trigger.** `bot.py handle_text` `/explain <topic>` enqueues as today (`bot.py:243`).
   `run_job` (`bot.py:145`) runs `explain new` unchanged.
2. **Step A, brief (Claude).** `agent_prompt.md` gets a step A: research as today, then write
   `videos/<slug>/brief.json`: `{topic, category, length_s, hook_type, key_points: [{id: "c1", text,
   source_url, quote}], ctas: []}`. Key points at most 14 words, one fact each, every one with an exact
   quote (the proof stage checks quotes later, as today). The agent's tool list (`bot.py:47`) adds
   `Write` and `Edit` for its own `brief.json` only.
3. **Draft (pod).** `run_job` then calls `studio.py explain draft <slug>` (new subcommand in
   `tools/explainer/pipeline.py`, code in new `tools/scriptgen/`):
   1. `ledger.py` appends the row with `status: briefed` and `brief` in the chat shape the model was
      trained on: system `category: explainer | performance: high | length: <n>s`, user the topic,
      key point texts and hook type (the same shape as the 2026-12-12 rows).
   2. `runpod.py create_pod()`: REST `POST /pods` (from PraxisMOE `train_pod.py:create` and
      `budget.py:rp`), GPU list `scriptgen.json` `gpus` tried in order, network volume
      `scriptgen.json` `volume_id` mounted at `/workspace` holding the base model cache, the adapter
      and `gen_one.py`, `stopAt` now + 30 min, `startSsh`. Key `RUNPOD_API_KEY` from the repo `.env`.
   3. `wait_ssh()` polls `GET /v2/pods/{id}` until `status` is RUNNING with `ssh.direct` host and port
      (v1's `publicIp`/`portMappings` are gone; BUG-scriptgen-runpod-v2-shape). The host is pluggable via
      `scriptgen.json` `provider` (`scriptgen/remote.py`).
   4. `ssh -i ~/.ssh/runpod-ssh root@<ip> -p <port> python /workspace/scriptgen/gen_one.py` with
      the brief on stdin; `gen_one.py` (lifted from `reels_gen_pod.py` + `train/sft.py load_model`)
      loads base + adapter once, writes 3 samples as JSONL to stdout: `{n, seed, text, new_tokens,
      ended}`, sampling `temperature 0.7, top_p 0.9, max_new_tokens 900` as recorded.
   5. `terminate()` in a `finally` (from `budget.py:terminate`, its retry and confirm loop). An
      unconfirmed terminate goes to Telegram with the pod id.
   6. `ledger.py` writes `model` (base, adapter, checkpoint, sampling, seed, pod id, GPU, seconds,
      cost from the pod's `cost` per hour) and `samples` verbatim, `status: generated`.
   On any failure in 2 to 5 the command exits 3, writes `writer: claude`, `pod_failed: <step>:
   <reason>` to the row, and the bot runs step B with no samples, which tells the agent to write the
   script itself as today.
4. **Step B, gate (Claude).** Second `claude -p` with `agent_prompt.md` step 1 runs
   `studio.py explain gate <slug>`. The judge is not that agent: `tools/scriptgen/gate.py` makes one
   fresh, tool-less `claude -p --tools "" --output-format json --json-schema` call per ended sample
   (checked 2026-12-13: the answer arrives in `structured_output`), with the brief and the sample as
   data blocks (untrusted-text notice from PraxisMOE `engine/untrusted.py`) and the `reel_claims.py`
   SYSTEM and SCHEMA. It writes `videos/<slug>/gate.json` and decides in code (set membership on
   ids, no text matching): first sample with zero `new` claims and zero `new` CTAs wins (exit 0).
   Else exit 4 names the sample with the fewest and its claims; the agent copies it to `script.md`,
   cuts or rewrites only those claims from brief points, writes `edits.json`, and runs
   `explain gate <slug> --script`, judged fresh again. Gemma drafts get one fix, a Claude-written
   script (pod failed) two tries. Any `new` left: row `rejected` with the claims, exit 5, stop.
   A changed script with no `edits.json` is refused, so every change is logged.
5. **Ledger.** `gate` writes `picked_sample`, `edits` (one line per change with why),
   `facts_total`, `facts_fixed`, `final_script: videos/<slug>/script.md`, `status: in_build`.
6. **Step C, build (as today).** The agent turns `script.md` into `episode.json` lines, claims and
   shots, then `studio.py explain run <slug>`, unchanged.
7. **Back to Telegram.** `run_job` caption adds `writer gemma|claude, facts fixed n/m`. Verdict and
   `/results` also update the ledger row (`posted`, `results`), so the ledger stops being hand-filled.

## 3. Latency and storage budget

| Stage | Budget | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| Step A brief (Claude) | 5 min | unmeasured (today's agent research is part of a 15 to 30 min run) | web pages | brief.json ~5 KB | none |
| Pod create to SSH | 4 min | unmeasured | RunPod API | none | image cached by RunPod |
| Model load from volume | 3 min | unmeasured | ~24 GB base + 262 MB adapter on the volume | none | network volume |
| Generate 3 samples | 30 s | 47 s for 15 prompts, A40, 2026-12-13 ledger | brief | 3 samples ~3 KB | none |
| Terminate confirm | 1 min | unmeasured | RunPod API | ledger event | none |
| Step B gate (Claude) | 3 min | unmeasured | brief, samples | gate.json, script.md, ledger row | none |
| Build and render | as today | about 30 s render per 13 s of 9:16 | as today | as today | as today |

Topic to MP4, before vs after: today's run plus about 10 to 15 min. Pod money per video: about 10 min
of A40 time; the cap is $0.25 per run, enforced by `stopAt` and the terminate in `finally`. Storage: one
network volume of about 30 GB, billed monthly whether used or not (price to be read from RunPod's
pricing page at approval, not assumed here). Nothing large enters git: `brief.json`, `gate.json` and
`script.md` are small text; weights stay on the volume and in `aura-training-data`.

## 4. Resilience matrix

| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| RunPod create pod | Resilient | 60 s | next GPU in `gpus` on a 4xx; after a 5xx or lost reply, look the pod up by name first (adopt it), then 1 retry; 401/403 stop at once | writer: claude, reason logged | Ctrl+C runs terminate | `create: no GPU could be created: <gpu>: HTTP <code> ...` |
| wait for SSH | Resilient | 6 min | poll every 10 s | terminate, writer: claude | Ctrl+C runs terminate | `ssh: no SSH address after 360 s (last: <status>)` |
| ssh generate | Resilient | 8 min | 3 on a connect failure only (exit 255 within 25 s); a drop mid-run is not retried | terminate, writer: claude | Ctrl+C runs terminate | `generate: exited <code>: <stderr tail>` |
| terminate | Resilient (budget.py loop, bounded) | 15 s per call (DELETE, then action terminate), 60 s confirm per try | 3 tries (budget.py retries forever, which would freeze the bot) | `stopAt` stops it at 30 min; pod id stays in `.scriptgen/pod.json` and is terminated on the next draft or bot start | none: must finish | `scriptgen: terminate unconfirmed for pod <id>; check the <provider> console` to Telegram |
| judge (`claude -p`, gate) | Resilient | 300 s per sample | 1 on non-zero exit or `is_error` | none | Ctrl+C | `gate: judge failed on sample <n>: <reason>` |
| one-time `explain pod-setup` (owner asks) | Resilient | 45 min `stopAt` | 0 | none | Ctrl+C runs terminate | each step's stderr tail |
| missing RUNPOD_API_KEY or volume id | FastFail | n/a | 0 | writer: claude | | `scriptgen: RUNPOD_API_KEY is not set (.env at the repo root)` |
| claude -p step A / B | Resilient (existing) | none, one run at a time | 0 | none | Ctrl+C on the bot | stage, reason and agent.log tail to Telegram (existing) |
| gate decision (code) | FastFail | n/a | 0 | none | | `gate: sample <n>: new claim "<text>"` per claim |
| ledger write | FastFail | n/a | 0 | none | | `ledger: <path>: <error>`; the run stops, never continues unlogged |

## 5. Non-obvious edge cases

1. **The pod outlives the run.** The bot is killed (PC sleeps, Ctrl+C) between create and terminate.
   The `finally` never runs. `stopAt` (now + 30 min) makes RunPod stop it, and the next bot start or draft
   reads `video-studio/.scriptgen/pod.json` and terminates the pod id left there; while that terminate is
   unconfirmed, no new pod is created. Cost: at most
   30 min of A40 time, one extra API call per bot start.
2. **The fix adds a fact.** Asked to remove "400 people", the agent may write "hundreds of listeners".
   That is a new magnitude, so the re-gate matches it `new` and the sample is rejected, not passed.
   Only one fix round, so a stubborn draft costs one extra gate call (about 1 min), never a loop.
3. **Brief and proof disagree.** The gate checks drafts against `brief.json`, and the proof stage later
   checks `episode.json` claims against live pages. A key point with a wrong quote passes the gate and
   fails proof. On the first build the spoken words are locked to `script.md` (`gate.build_blocked`), so
   the agent may only give the claim a correct quote or another source and rerun `--from proof`. If the
   spoken fact itself is wrong, the run fails with that reason and nothing goes to `edits`; `facts_fixed`
   counts only gate fixes. A `/redo` may change the words.

## 6. Cross-repo impact

- **PraxisMOE:** read only. Code is copied, not imported (PraxisMOE has no commits and no remote, so
  importing across repos would pin to nothing). Training and the 12 GB of data stay there. Its
  `SPEC-reel-scripts` "generate" step is replaced by this spec; say so there at compound.
- **SPEC-script-finetune.md** said "nothing new is built in aura-content-studio except scripts and
  the video". This spec moves inference here; that line is updated at compound.
- **Contracts:** `scripts-ledger.jsonl` gets three fields (`writer`, `pod_failed`, `gate`);
  `docs/scripts-ledger.md` documents them. Old rows stay valid.
- **Deploy order:** upload adapter and `gen_one.py` to the network volume once (owner, PowerShell
  commands in the build), then the code. No app, schema or web deploy.

### Mapping: what moves into this repo

Phase 1 is this spec. Phases 2 to 4 are mapped here so nothing is lost; each gets its own spec when
you want it, and nothing in them is built now.

| From | What | To | Phase |
|---|---|---|---|
| PraxisMOE `runpod/budget.py` | `runpod_key`, `rp`, `get_pod`, `pod_is_gone`, `terminate`, `record_terminate` (~120 of 949 lines) | `video-studio/tools/scriptgen/runpod.py` | 1 |
| PraxisMOE `.context/4-scratchpad/train_pod.py` | `create`, `ssh` | `scriptgen/runpod.py` `create_pod`, `wait_ssh` | 1 |
| PraxisMOE `.context/4-scratchpad/reels_gen_pod.py` + `train/sft.py load_model, TEMPLATE_KWARGS` | one-brief generation | `scriptgen/pod/gen_one.py` (also uploaded to the volume) | 1 |
| PraxisMOE `data/reel_claims.py` | judge SYSTEM and SCHEMA | `agent_prompt.md` step B + `scriptgen/gate.py` decision | 1 |
| PraxisMOE `engine/untrusted.py` | data-block notice | step B prompt | 1 |
| `aura-training-data/reels/runs/reels-sft-v1` checkpoint-210 | adapter, 262 MB | RunPod network volume only, never git | 1 |
| PraxisMOE `runpod/pod_guard.py`, `profiles.json` | spend guard | stays; phase 1 uses `stopAt` + cap | 2 if runs get longer |
| MotionLab `tools/mlab/doctor.py` | machine check (Node, ffmpeg, LFS, Chrome) | `studio.py doctor` | 2 |
| MotionLab `.claude/skills/learn-reference`, `ref` commands | study reference Reels | `video-studio/references/` + skill | 3 |
| MotionLab `tools/mlab/cues.py` | word-timed cue resolver | compare with `explainer/words.py`, keep the better one | 3 |
| UGC `Ads with HTML/aura-ad/beatgrid.py`, `audio.py` | beat-synced music cuts | `video-studio/tools/audio/` | 3 |
| UGC `UGC-Animations/lib/render.ts`, `visual-events.ts` | transparent overlay clips | `video-studio/tools/overlays/` (Node) | 4 |
| UGC `AD_PROMPT.md` + `ad-kit.zip` | ad prompt kit | fold anything missing into `aura-promo-video` skill | 4 |
| UGC finished renders, songs, `ffmpeg.exe` | binaries | stay on OneDrive; never git | none |
| MotionLab repo | after phases 2 and 3 | archive on GitHub | after 3 |
| Posting to YouTube, Instagram, TikTok | does not exist anywhere | own spec, after 14 days of ledger results | later |

## 7. UI

None. Telegram caption gains two fields.

## 8. Verification plan

- Suites (`project-workflow.md`): `python video-studio/tools/studio.py check <slug>` on the
  generated video; `studio.py render` and `review` run by me, MP4 opened and looked at.
- Test policy normal (`working-style.md`). Failure injection by inspection, output recorded in
  `.context/4-scratchpad/runs/`: missing key, bad GPU id, SSH timeout forced to 5 s, gate on the real
  music-chills sample 0 (must flag "400 people"), a fix that adds a number (must reject), `/redo` and
  `explain run` on an existing slug (must not call RunPod: zero `runpod` events in `bot.jsonl`).
- Paid: each real pod run costs money. I ask before the first one, then one full `/explain` from your
  phone with you watching.

## 9. The five lines

1. **Pain + evidence.** Model scripts reach the ledger by hand and unchecked. Evidence from
   `scripts-ledger.jsonl`: 6 rows, all hand-filled; the 5 Gemma rows of 2026-12-12 needed 9 of 63
   facts fixed (14%); the Sindarov row has no raw output saved. On reach: 1 posted video, 145 views
   and 10 likes in the first hours, then flat. One data point; this spec fills `results` so the next
   14 can say why.
2. **Smallest test.** Phase 1 only: `scriptgen/` plus two prompt steps. No moves from other repos.
3. **Kill metric (read 2026-12-27).** Over the runs in 14 days: if fewer than 5 of the first 7
   reach Telegram without you fixing anything by hand, or Gemma drafts need more than 25% of facts
   fixed, or your Approve rate on `writer: gemma` is lower than on `writer: claude`, delete
   `tools/scriptgen/` and step A/B, and Claude keeps writing.
4. **Undo cost.** Delete `tools/scriptgen/`, revert `agent_prompt.md` and `run_job`, terminate the
   volume. Ledger rows keep their extra fields harmlessly. No schema, no service, no deploy.
5. **Outcome counters.** Written to the ledger row and `.bot/bot.jsonl` per run: `pod_started`,
   `pod_failed:<step>`, `terminate_confirmed|unconfirmed`, `samples`, `truncated`, `gate_clean`,
   `gate_fixed`, `gate_rejected:<reason>`, `facts_total`, `facts_fixed`, `writer`, `rendered`,
   `approved|rejected:<reason>`, `posted:<platform>`, `results` (views, 3 s hold, average viewed).
   `studio.py catalog` adds a line: runs by writer, facts fixed rate, approve rate by writer.

## 10. Decisions needed at approval

1. **Pod model.** (a) New pod per run on a network volume holding the model (recommended:
   reliable, no idle GPU billing, volume billed monthly) or (b) one stopped pod resumed each time
   (faster start, but RunPod may have no free GPU on that machine).
2. **Gate runs on** (a) `claude -p` like the rest of the bot (recommended: no new key, same tool
   limits) or (b) the Anthropic API with a schema call (needs `ANTHROPIC_API_KEY`, per-call cost).
3. **Telegram token.** The bot reads `EXPLAINER_BOT_TOKEN` and `EXPLAINER_CHAT_ID`. Confirm your
   "content-studio" bot's token is that one (I have not read `.env`).
4. **Samples per run:** 3 (recommended, same as the 2026-12-12 rows) or more.

## 11. Acceptance criteria

- [ ] `/explain` from the phone returns an MP4 built from a Gemma draft, ledger row complete with no
      hand edit, observed.
- [x] Gate flags "400 people" on the real music-chills sample 0; a fix adding a number is rejected.
- [ ] Pod is terminated on success, on each injected failure, and on bot restart with a stale pod id.
- [x] Pod failure falls back to `writer: claude` with the reason in the ledger and the caption.
- [x] `/redo`, `explain run` and promo videos never call RunPod (zero runpod events).
- [x] Every MUST NOT row in section 0 shown with a recorded case.
- [ ] Section 3 unmeasured rows replaced with measured numbers.
- [x] `docs/scripts-ledger.md`, `docs/explainer-pipeline.md` and ARCH-video-studio.md updated.
- [x] `tej-core:evaluator` PASSED.
