# ARCH: Video studio (code-built promo videos)

Scope: `video-studio/`, the pipeline that turns real phone or desktop captures into Play Store,
Reels/Shorts/TikTok videos and the Play feature graphic, rendered with HyperFrames. Independent
of the Next.js app. Resilience profile: **Resilient** (offline local tooling; the building agent renders).
Sources: `video-studio/README.md`, `video-studio/studio.json`, `video-studio/tools/studio.py`,
`.claude/skills/aura-promo-video/SKILL.md`, read 2026-11-23; `.claude/skills/aura-explainer-video/SKILL.md`, 2026-12-13.

## 1. ASCII Block Diagram
```
[Phone over adb]  screenrecord / screencap
        |
        v
 videos/<slug>/capture/        (raw, LFS)
        |  recipes/prepare.py  (ffmpeg trims, tools/patchlib.py text patches)
        v                      studio.py prepare <slug>
 videos/<slug>/assets/screens/ (LFS)
        |
        v
 videos/<slug>/compositions/*  one scene set, `layout` variable picks 16:9 or 9:16
        |  studio.py check | snapshot | preview | render
        v
 video-studio/.build/<format>/  (throwaway HyperFrames project per format, pinned 0.9.77)
        v
 videos/<slug>/renders/  landscape-1920x1080.mp4, vertical-1080x1920.mp4, feature-graphic (LFS)
        |
        v
 studio.py review  -> videos/<slug>/.snapshots/review/<format>/{contact,phone}.png
        |              + ffprobe size/fps/duration vs video.json (exit 1 on mismatch)
        |              -> critic pass (fresh agent) -> WHERE/PROBLEM/CHANGE/KEEP fixes
        v
 studio.py catalog -> video-studio/CATALOG.md
```

## 2. End-to-End User Data Flow
1. `studio.py new <slug> --from <slug>` (`tools/studio.py:cmd_new`): copies scenes, roots, feature
   graphic and recipe, never captures, screens, renders or music.
2. Capture per `video-studio/docs/capture.md` (demo account, Do Not Disturb, no personal data).
3. `studio.py prepare` (`cmd_prepare`) runs the video's `recipes/prepare.py`.
4. `studio.py check` (`cmd_check`), `snapshot` (`cmd_snapshot`), `preview` (`cmd_preview`): contrast, layout and
   vertical safe area (top 270 px, bottom 384 px, type floor 28 px, `studio.json`).
5. `studio.py render` (`cmd_render`) assembles `.build/` per format and runs the pinned CLI;
   `catalog` rewrites `CATALOG.md`.
6. `studio.py review` (`cmd_review`): ffprobe each rendered MP4 against `formats.<f>.size`,
   `studio.json` `fps` and `duration_s` (per format if set, else the video's), then ffmpeg tiles a
   contact sheet (1 frame/s) and a phone sheet (1 frame/3 s, 360 px) into gitignored `.snapshots/`.
   Stills are skipped; an unrendered format is reported, and fails only when named with `--format`.
   It also prints a pace line (`pace()`: ffmpeg scene cuts above 0.25, average shot, longest hold),
   print only; on ffmpeg failure it prints `pace: unavailable (...)` and review continues.
   The critic pass and fix format are in `docs/scene-authoring.md` (Review after render).
6b. Sound synced to picture (first used in `videos/2026-12-15-desktop-launch-film`, SPEC-desktop-launch-film): the
   film pushes cues (`window.__cues`) as it builds its timeline; the video's `recipes/cues.js` runs the composition in
   Playwright with gsap and writes `recipes/cues.json`; `recipes/sfx.py` synthesizes each cue on its frame into
   gitignored `assets/music/sfx.mp3`, played as a second `<audio id="sfx">` beside `id="music"` (`--silent` drops only
   the song). A single world canvas (`#w`) with one `shot()` camera replaces per-beat fades in that film; `check`
   reports its windows as `escaped_container` by design.
7. Faceless explainers (no app screens) follow `docs/style-visual-explainer.md`: source-page proof
   screenshots, photo cards and full-frame graphics, cut on word timings from
   `hyperframes transcribe`, small captions. Reference: `videos/2026-12-11-sindarov-visual`.
8. Explainer pipeline (`docs/explainer-pipeline.md`, SPEC-explainer-pipeline): one data file per video,
   `episode.json`; `studio.py explain run <slug>` (`tools/explainer/pipeline.py:cmd_run`) builds the
   rest: lint, proof (Playwright, quote found or STOP), voice (Fish, cached per line), mix (atempo
   0.88), words (transcribe, then aligned to the script: script spelling, transcript time; ratio
   under 0.7 STOP), mood (Gemini judge, then Nano Banana Pro, cached per prompt), compose
   (`shared/explainer/story.html` + resolved SHOTS/STAMPS/CAPS), audio (synth bed + cut whooshes),
   then check, render, review, score. Each stage logs to `videos/<slug>/runs.jsonl`.
   `studio.py verdict` and `results` record the owner's yes/no and platform numbers in `video.json`;
   `catalog` adds an Explainers summary. Inputs: `video-studio/topics.txt`, or Telegram through
   `tools/bot.py` on the owner's PC (long poll, one `claude -p` run at a time, MP4 back with
   Approve/Reject; state and events in gitignored `video-studio/.bot/`). Interactive sessions follow
   `.claude/skills/aura-explainer-video/SKILL.md`, which reads `tools/explainer/agent_prompt.md` and
   the two docs for the steps and limits and adds only slug choice, `--from` reruns, reporting and
   bookkeeping; CLAUDE.md routes explainer requests there, not to `aura-promo-video`.

9. Script step (SPEC-scriptgen, `tools/scriptgen/`): for a new Telegram run, `bot.py prepare_script` runs
   `claude -p` with `agent_brief.md` (writes only `brief.json`), then `studio.py explain draft`
   (`scriptgen/draft.py`: new pod on the network volume in `scriptgen.json`, `pod/gen_one.py` over
   SSH, 3 samples, terminate in `finally`; exit 3 = pod failed, writer claude). The pod host is
   `scriptgen.json` `provider`: `scriptgen/remote.py` holds SSH, scp, `pod.json`, events and cost and
   loads the host module, which only has `create_pod`, `wait_ssh`, `terminate`. Today that is
   `scriptgen/runpod.py`, on RunPod REST v2 (`mounts.network`, `dataCenterIds` from the volume,
   `ssh.direct`, `cost`, `DELETE /v2/pods/{id}`; v1 is retired, BUG-scriptgen-runpod-v2-shape). The build run's
   `agent_prompt.md` step 1 runs `studio.py explain gate` (`scriptgen/gate.py`: one fresh tool-less
   `claude -p --json-schema` judge per sample, decision by brief-id set membership), then writes episode.json
   from `script.md`. Every step updates its row in `scripts-ledger.jsonl` (`scriptgen/ledger.py`).
   A live pod id sits in gitignored `video-studio/.scriptgen/pod.json` until confirmed gone; the next draft
   or bot start terminates a stale one. `/redo` and `explain run` never create a RunPod pod; `explain run`
   does call `scriptgen.gate.build_blocked`, which refuses a pipeline slug whose gate did not pass, whose
   `script.md` changed after it passed, or, on the first build (ledger `in_build`), whose `episode.json` line
   texts are not `script.md` word for word, whose `tts` changes a number, or that has no `episode.json`.

```
 Telegram /explain --> bot.py --> claude -p (agent_brief.md) --> brief.json
   --> explain draft: RunPod pod (Gemma + adapter, 3 samples) --> terminate  [pod failed: writer claude]
   --> claude -p (agent_prompt.md): explain gate (fresh judge per sample) --> script.md --> episode.json
 topics.txt / Telegram /explain --> bot.py --> claude -p (agent_prompt.md) --> episode.json
   --> studio.py explain run: lint > proof > voice > mix > words > mood > compose > audio
   --> check > render > review > score --> MP4 to Telegram --> verdict --> results --> CATALOG.md
```

## 3. Latency & DB/Storage Read-Write Budget
| Stage | Budget ms | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| render per format | agent-run | about 30 s for 13 s of 9:16 (aura-mobile-short, 2026-12-10) | compositions, screens, fonts | renders/ | `.build/` (gitignored) |
| review per 40 s format | 15000 | about 10 s (buddy-keyboard, 2026-12-08) | 1 MP4 | 2 PNGs in `.snapshots/review/` (gitignored) | none |

## 4. Resilience Profile
| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| HyperFrames CLI via studio.py | Resilient (local) | none | none | none | Ctrl+C | CLI output |
| prepare recipe | Resilient (local) | none | none | none | | recipe fails if any frame matches no patch state |
| ffprobe / ffmpeg in `review` | Resilient (local) | none | none | none | Ctrl+C | `studio: <format>: ffmpeg failed making <sheet> (<code>)`, ffprobe stderr kept |
| ffmpeg scene filter in `review` (pace) | Resilient (local) | none | none | prints `pace: unavailable (<code>: <stderr tail>)` | Ctrl+C | review continues |
| ffmpeg or ffprobe not on PATH | FastFail | n/a | none | none | | `studio: <tool> not on PATH; install ffmpeg` |
| explainer proof page (Playwright) | Resilient | 30 s goto | 1 on timeout | none: claim needs another source | Ctrl+C | `proof: L<n>C<m> (<source>): <reason>`, closest sentence; non-public URLs (file://, loopback, private) refused before the browser starts |
| Fish TTS | Resilient | 120 s | 2 on 429/5xx | none | Ctrl+C, per-line cache | `voice: Fish HTTP <code> on line N` |
| Gemini judge / image | Resilient | 30 s / 120 s | 1 on 429/5xx | no judge, no image | Ctrl+C, per-prompt cache | `mood: Gemini HTTP <code> on ...` |
| Telegram Bot API (bot.py) | Resilient | 30 s long poll, 40 s socket | 2: 429 (retry_after), 5xx, connect errors; read timeout retried for getUpdates only, never for send* | none | Ctrl+C; queue resumes from `.bot/state.json` | stage, reason and agent.log tail sent to the chat |
| headless agent run (`claude -p`) | Resilient | none, one at a time | 0 | none | Ctrl+C on the bot | tools limited per phase (`bot.py agent_tools`): read/list/search only `video-studio/` (`.env` and home folder denied); brief: write brief.json, run nothing; build: write episode.json, script.md, edits.json, run its `explain gate` and `explain run`; redo: write episode.json, run its `explain run`. `explain run` refuses a pipeline slug whose gate did not pass or whose script.md changed after it (`scriptgen/gate.py build_blocked`) |
| missing key | FastFail | n/a | none | none | | `<stage>: <KEY> is not set (.env at the repo root or the environment)` |
| RunPod create / SSH / generate (`explain draft`) | Resilient | 60 s / 6 min / 8 min | next GPU on 400/403; 401, 402, 409, 413, 422 stop at once; 429 waits Retry-After (60 s cap), same GPU once; 5xx lists pods by name, then 1 retry; SSH wait ends early on ERROR, TERMINATED or 404; ssh connect 3 | writer claude, `pod_failed` in the ledger and Telegram | terminate in `finally`, `stopAt` 30 min (stops, does not terminate) | `explain: draft: pod failed, the agent writes the script (<step>: <reason>)` |
| RunPod network volume read (before create) | Resilient | 15 s | 0 | writer claude, no pod created | Ctrl+C | `config: network volume '<id>' could not be read: HTTP <code> ...` |
| RunPod terminate | Resilient | 60 s confirm per try | 3 tries (DELETE, then action terminate; a 429 is not waited out, so 3 tries stay under 5 min) | pod id kept in `.scriptgen/pod.json` with its provider, terminated at next start; `stopAt` stops it meanwhile | none | `scriptgen: terminate unconfirmed for pod <id>; check the runpod console` |
| gate judge (`claude -p --tools "" --json-schema`) | Resilient | 300 s | 1 | none | Ctrl+C | `gate: judge failed on <sample>: <reason>` |

## 5. Non-Negotiable Invariants, Micro-Rules & Must-Not-Fire Edge Cases
- Real app only: rename, re-time or remove real UI, never invent it; log every pixel edit in the
  video README and `video.json` `pixel_edits`.
- `check`, `snapshot`, `preview` and `render` all rebuild `.build/<slug>-<format>/` with `reset_dir`: never run one while another runs on the same slug, or the running one loses its files.
- Scene roots carry no `data-width`/`data-height` (lessons-learnt 2026-11-21); one root per
  HyperFrames project, so `studio.py` builds per format.
- Patches cover descenders and the union of text rows across every frame (`docs/pixel-patching.md`).
- Never show a desktop-only feature in a phone video, and vice versa.
- Music is never committed (`.gitignore` `videos/*/assets/music/`); unverified license means do
  not publish. Renders, captures and fonts go through Git LFS (`.gitattributes`).
- Promo video: real app within 10 s, captions on every beat, no "Download/Try now" text, end card
  2 s or more. Feature graphic: no device frames, badges or superlatives, no pure white/black
  ground, 24-bit no alpha (`docs/store-rules.md`).
- Effects (`.claude/skills/effects/`, PolyForm Noncommercial, vendored from Vibha-Ramprakash/claude-video-effects 0d0b3aa, 2026-12-13) are an optional step after `studio.py render`, explainers only, never promo videos or store art. Output goes to the video's `renders/` beside the deliverable, never over it, and each effect is logged in `pixel_edits`; `studio.py review` does not check it.
