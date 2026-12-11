---
spec: SPEC-explainer-pipeline
status: in_progress      # approved by owner 2026-12-11 with the Telegram trigger (section 13)
owner_repos: [aura-content-studio]
arch_docs: [ARCH-video-studio.md]
profile: Resilient
created: 2026-12-11
kill_date: 2026-12-31
---

# SPEC: Explainer pipeline: topic in, reviewed vertical render out

Request (owner, 2026-12-11): 5 faceless explainers a day, later 10 auto-posted, each judged on
3-second hold and watch %. Base: `video-studio/docs/style-visual-explainer.md` and
`videos/2026-12-11-sindarov-visual`. Steps: topic, sourced script, Fish voice at 0.88 tempo, proof
screenshots, shot list, word-synced captions, render, review. Nano Banana Pro only for mood shots,
key from `.env`. The owner approves each video before posting. One topic end to end first.

## The five lines

1. **Pain + evidence.** One explainer costs about two days and seven renders today, because nearly
   every file is hand-written per video. Evidence: `2026-12-10-sindarov-explainer` (v1 to v3) and
   `2026-12-11-sindarov-visual` (re-cut + revisions 1 to 3) in their READMEs; the re-cut alone has 40
   hand-timed shots, a hand name-fix map (`captions.py` FIX), 50 hand-timed sound effects
   (`prepare.py` build_sfx). At that cost 5 a day is impossible.
   **The retention half has no evidence.** 0 explainers posted, no hold or watch % anywhere in the
   repo, so nobody knows yet whether this format holds anyone. Per the rule, that part is measured
   first: the results counter (line 5) ships in the first build, and scaling past the first 10
   posts waits on its numbers.
2. **Smallest test.** One topic end to end through the pipeline, every stage timed, then the owner
   posts the first 5 approved videos by hand and enters each platform's 3 s hold and average % viewed
   after 48 h. No auto-posting, no scheduler, no second template.
3. **Kill metric (chosen now, check 2026-12-31).** Pipeline: hands-on time from topic to approved
   render over 60 min on the median of the first 5 videos, or the owner rejects 3 of the first 5,
   means the automation is not paying; strip it back to the style doc. Format: across the first 10
   posted, median 3 s hold under 60% (Shorts "stayed to watch") or median average % viewed under 50%
   means the format does not hold; no move to 10 a day, rework or drop it. Numbers proposed, owner to
   confirm at approval.
4. **Undo cost.** Delete `video-studio/tools/explainer/`, `video-studio/shared/explainer/` and the
   `explain` and `results` subparsers in `studio.py`. No service, no database, no scheduler, no new
   contract; each video stays a normal folder that the existing `check/render/review` still read. The
   only stored data is per-video files and two keys in the local `.env`.
5. **Outcome counters.** Per video `runs.jsonl` (one row per stage run: stage, `ok` or
   `failed:<reason>`, seconds, units spent: Fish characters, Gemini images). In `video.json`:
   `claims` (sourced, `unsourced:<reason>` by kind: not_found, bot_check, http), `proof` (shot,
   dropped:<reason>), `mood` (generated, cached, refused:<reason>), `score` (pre-post numbers, section
   2 step 9), `review.owner_verdict` yes/no with reason, `results[]` per platform (views, 3 s hold,
   average % viewed, read at 48 h). `studio.py catalog` adds the totals per video to `CATALOG.md`:
   made, approved, rejected by reason, posted, median hold, median watch %.

## 0. The story and the class it belongs to

You want five explainers a day and you want to know which ones people actually watch. Right now
every explainer is hand-built. I write the script, render the Fish lines, transcribe, then type 40
shot times into `story.html` by reading `words.json`, write a name-fix map because Whisper hears
"Cinderov", hand-time 50 sound effects, and re-render each time something is off. The Sindarov film
took two days. And nothing records how a posted video performed, so there is no way to tell good from
bad.

What I want to do is turn one explainer into **one data file the agent writes** (`episode.json`:
sources, lines with the quote each claim rests on, and a shot list anchored to words, not seconds),
and make every other file a build output of `studio.py explain <slug>`. The one move that changes
things: shots and captions point at **words of the script**, and the pipeline lines the transcript
up against the script text it already knows. So times, name spellings and captions come out right
without any per-video fix map, and the proof screenshot step doubles as the fact check: a claim
whose quote is not on its source page stops the build.

Why it should work: the Sindarov re-cut already proved the look; what it lacked is that each step was
done by hand. Every hand step there has a mechanical rule behind it in the style doc, so code can do it.

| Shape | Example input | Wanted output | Fires? |
|---|---|---|---|
| Core | `episode.json` with 8 lines, 6 sources, 22 shots, 2 mood shots | `renders/vertical-1080x1920.mp4`, `score` in `video.json`, review sheets | yes |
| Rerun after editing one line | line 4 text changed | only line 4 re-voiced; transcribe, captions, compose, render re-run; proofs and mood images reused | yes, partial |
| Claim quote not on the page | quote "youngest ever" but page says "youngest-ever" | stop at `proof`: `line 4 claim 1: quote not found on fide.com (closest: "youngest-ever World Cup")` | MUST NOT render |
| Source behind a bot check | Cloudflare "Just a moment" | page dropped (never bypassed), claim `unsourced:bot_check`, build stops naming the line | MUST NOT render |
| Fish misreads a line | voice says something else, alignment under 0.7 | stop at `words`: line shown with what the transcriber heard | MUST NOT render |
| Mood prompt of a real person or event | "Gukesh crying at the board" | `refused:real_subject`, no image call, build stops | MUST NOT generate |
| Rerun with an unchanged mood prompt | same prompt and model | cached file reused | MUST NOT spend a credit |
| Existing videos and commands | `studio.py new/check/render/review 2026-12-11-sindarov-visual` | unchanged | MUST NOT change |
| Aura promo videos | `aura-promo-video` skill, real app screens | untouched; pipeline is explainers only | MUST NOT fire |
| Posting | an approved video | nothing; owner posts by hand | MUST NOT post |

## 1. ASCII block diagram

`*` marks new. Everything else exists today.

```
 owner: topic
      |
      v
 agent (this session): web research, writes                 videos/<slug>/episode.json *
   sources[{id,url}], lines[{text, tts?, claims[{source,quote}], key?, punch?}],
   shots[{at:"<line>:<word>", kind: proof|card|mood|number, ...}], stamps[]
      |
      v
 studio.py explain <slug> [--from <stage>] *   (tools/explainer/, one module per stage,
      |                                        each stage skipped when its inputs' hash is unchanged)
      |
      +--1 lint *      schema, every line has >= 1 claim, shot anchors exist, mood <= 4
      +--2 proof *     Playwright (proof_shots.py generalised): page top + quote marked yellow
      |                -> assets/proof/<source>-<n>-{top,mark}.png      quote not found = STOP
      +--3 voice *     Fish TTS per line (speed 1.2), cached by text hash -> assets/voice/line-N.mp3
      +--4 mix *       ffmpeg atempo 0.88 + gaps -> assets/voice/voice.mp3 (film time)
      +--5 words *     hyperframes transcribe voice.mp3, then align to script words
      |                -> assets/voice/words.json (script spelling, spoken time)  ratio < 0.7 = STOP
      +--6 mood *      Gemini text judge (real person/event?) -> Nano Banana Pro 9:16
      |                -> assets/mood/<hash>.png, cached                  refused = STOP
      +--7 compose *   shared/explainer/story.html + SHOTS/STAMPS/CAPS resolved to seconds
      |                -> compositions/story.html, vertical.html (duration from voice)
      +--8 audio *     synthesized bed + a soft whoosh on each cut -> assets/music/bed.mp3
      v
 studio.py check / render / review        (existing, unchanged)
      |
      +--9 score *     time to first cut, first word, avg shot, longest hold, duration,
      |                claims sourced, mood share -> video.json score
      v
 owner watches -> verdict in video.json -> posts by hand
      |
      v
 studio.py results <slug> --platform yt --views N --hold3 0.64 --watch 0.52 *  -> video.json results[]
      |
      v
 studio.py catalog -> CATALOG.md (+ approved, posted, median hold, median watch %) *
```

## 2. End-to-end data flow

1. **New.** `studio.py explain new <slug> --topic "..."` (new `cmd_explain_new`) makes the folder
   from `shared/explainer/` (vertical.html, empty `episode.json`, README with the beat table header),
   and `video.json` with `style: docs/style-visual-explainer.md`, format `vertical` only.
2. **Research and script (agent).** I search, read sources, and write `episode.json`. Rules carried
   from the style doc: 40 to 60 s of voice (decision 2), hook line first, each line lists the claims
   it makes with the exact sentence from a source, `tts` spelling only where the voice needs it,
   `key` (yellow caption word) and `punch` ("!" ending). Shots name a word, e.g. `"at": "3:knockout"`
   (line 3, first "knockout"); `"3:5"` (line 3, word 5) also works. Kinds: `proof` (a claim's marked
   or top screenshot), `card` (any image file, sharp on its own blur, as now), `mood` (a prompt),
   `number` (one big number full frame on a blurred image, the generic form of Sindarov's `7½`).
   One-off code graphics (Sindarov's flag, tiles, podium) stay possible through an optional
   `compositions/gfx.html` in the video folder, inserted into the template; the first topic uses none.
3. **Lint** (`tools/explainer/lint.py`): JSON schema, ids resolve, every shot anchor names a real word,
   no shot under 0.8 s or over 6 s once timed (checked again after step 5), at most 4 mood shots.
4. **Proof** (`proof.py`, from `recipes/proof_shots.py`): one phone-width context, overlays removed as
   now; the quote is searched in each block element's whole `textContent` with whitespace and
   quote marks normalised (today it searches single text nodes, so a quote across a link fails).
   Not found: stop, print the closest sentence. Bot check: drop, `unsourced:bot_check`, stop.
5. **Voice** (`voice.py`, from `recipes/voice.py`): Fish `s2.1-pro-free`, the Documentary Narrator
   voice, speed 1.2; file name keyed by a hash of (tts text, voice, model, speed), so an unchanged
   line is never re-sent. `FISH_API_KEY` from the environment or `.env`.
6. **Mix** (`mix.py`, from `prepare.py` build_voice): lines placed back to back with a 0.25 s gap
   (0.5 s after a `punch` line), `atempo=0.88`, loudnorm. Film length = mix length + 1.5 s tail. No
   outer tempo timeline: everything downstream is in film time.
7. **Words** (`words.py`): `npx hyperframes@0.9.77 transcribe voice.mp3`, then align transcript
   tokens to script tokens per line (difflib on lowercased, punctuation-free, number-normalised
   tokens). Matched words take the transcript time; an unmatched run takes the times of the
   transcript run it sits against, spread evenly. Output words carry the script spelling, so
   "Cinderov" is never shown. Per-line match ratio under 0.7 stops the build.
8. **Mood** (`mood.py`): for each mood shot, one Gemini text call (`GEMINI_TEXT_MODEL`) judges
   whether the prompt depicts an identifiable real person or a specific real event (a model judge,
   not a word list, per the invariants); yes is `refused:real_subject`. Then Nano Banana Pro
   (`gemini-3-pro-image-preview`, model id and price checked on Google's pages before the first
   call) at 9:16, saved as `assets/mood/<sha1(prompt, model)>.png`; an existing file is reused.
9. **Compose** (`compose.py`): resolves each shot's anchor to its word's start time, writes
   `compositions/story.html` from `shared/explainer/story.html` (Sindarov's shot engine, caption and
   stamp CSS and code, its bespoke graphics removed) with `SHOTS`, `STAMPS`, `CAPS` as JSON, and
   sets every `data-duration` in `vertical.html`. Captions use the grouping rules from
   `recipes/captions.py` with `key` and `punch` from the episode in place of its EMPH and EXCLAIM lists.
10. **Audio** (`audio.py`): the A-minor bed from `prepare.py` build_bed, plus one quiet whoosh 60 ms
    before each cut, computed from the resolved shot times. No hand-timed effects.
11. **Render and review**: existing `studio.py check`, `render`, `review`, run by me in the background
    per `working-style.md`. Then `score.py` writes `video.json` `score` from the review's ffprobe and
    pace numbers plus the episode: time to first cut, time to first caption word, average shot,
    longest hold, duration, claims sourced of total, mood shots of total. These are facts about the
    cut, not a prediction of hold.
12. **Owner review**: I open the MP4; the owner's yes or no with a reason goes into `video.json`
    `review` and the README. Posting stays manual.
13. **Results** (`studio.py results`): after 48 h the owner reads each platform's numbers (YouTube
    Shorts "stayed to watch" and average % viewed; Instagram 3 s hold; TikTok average watch time and
    full-watch %) and I record them in `results[]`. `catalog` shows them per video.

## 3. Latency and storage budget

Offline, agent-run. "Hands-on" is owner plus agent attention, the kill metric's number.

| Stage | Budget | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| research + script (agent) | 25 min | unmeasured | 4 to 8 web pages | episode.json | none |
| proof | 90 s for 6 pages | unmeasured; Sindarov's 8 pages ran in about 1 min by hand | pages | 2 PNG per claim, about 1.5 MB each | skipped if quotes unchanged |
| voice | 60 s for 10 lines | unmeasured | Fish API | 10 MP3, about 50 KB each | per-line text hash |
| mix + words | 40 s | unmeasured | MP3s | voice.mp3, words.json | input hash |
| mood | 30 s per image | unmeasured | Gemini | PNG about 2 MB | prompt hash |
| compose + audio | 10 s | unmeasured | episode, words | story.html, bed.mp3 | input hash |
| render 60 s vertical | 3 min | about 2.3x real time (30 s for 13 s, aura-mobile-short) | build | MP4 about 40 MB (LFS) | none |
| review + score | 15 s | about 10 s per 40 s (buddy-keyboard) | MP4 | sheets (gitignored), video.json | none |
| owner watch + verdict | 3 min | unmeasured | | video.json | |

Hands-on total before vs after: about two days vs a 45 min target (60 min is the kill line).
Repo growth per video: about 60 MB (proof PNGs, mood PNGs, render) under LFS. At 5 a day that is
about 9 GB a month. GitHub LFS free storage is 1 GB, so decision 5 below is needed before volume.

## 4. Resilience matrix

| Call | Profile | Timeout | Retries | Fallback chain | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| Playwright page load (proof) | Resilient | 30 s goto + 3.5 s settle | 1 on timeout | none: the claim needs another source | Ctrl+C | `proof: line 4 claim 1: <reason> (<url>)` |
| Fish TTS per line | Resilient | 120 s | 2, backoff + jitter, 429/5xx only; 402 (no credit) stops at once | none | Ctrl+C; done lines are cached | `voice: Fish HTTP <code> on line N: <body excerpt>` |
| hyperframes transcribe | Resilient (local) | none | 0 | none | Ctrl+C | CLI stderr tail |
| Gemini judge (mood) | Resilient | 30 s | 1 on 429/5xx | none: no judge, no image | Ctrl+C | `mood: judge failed (<code>), shot N not generated` |
| Nano Banana Pro image | Resilient | 120 s | 1 on 429/5xx, never on 4xx | none | Ctrl+C | `mood: Gemini HTTP <code> on shot N: <excerpt>` |
| ffmpeg mix / audio | Resilient (local) | none | 0 | none | Ctrl+C | `<stage>: ffmpeg failed (<code>): <stderr tail>` |
| Missing key | FastFail | n/a | 0 | none | | `voice: FISH_API_KEY is not set (.env or environment)` |

Every stage writes its `runs.jsonl` row on success and on failure, with the reason. No silent skip:
a cached stage logs `cached`.

## 5. Non-obvious edge cases

1. **The transcriber's numbers do not match the script's.** The script says "206", Whisper writes
   "two hundred and six" (four tokens) or the reverse. The aligner normalises digits and number words
   to one form before matching; a run that still differs is an unmatched run whose times spread over
   the transcript span, so the caption shows "206" at the time all four words were spoken. Cost: one
   pass over about 150 words, under 10 ms.
2. **A shot anchored on a word the alignment could not match.** It still has a time (the spread
   time), but that time can be off by a word or two. `lint` re-runs after `words` and warns with the
   line when an anchor falls inside an unmatched run longer than 2 words; the shot list is fixed by
   moving the anchor, not by typing seconds.
3. **Changing one line moves every later shot.** Times are never stored in `episode.json`, only
   anchors, so a re-voiced line 4 shifts lines 5 onward automatically; the cached proofs and mood
   images are untouched because their hash does not include timing. Only voice for line 4, mix,
   words, compose, audio and render re-run.

## 6. Cross-repo impact

- Contracts touched: none. Only `aura-content-studio/video-studio/`.
- Deploy order: none; local tooling.
- `studio.py` gains two subcommands (`explain`, `results`) and `catalog` gains columns; existing
  subcommands and every existing video are unchanged.
- `.env` at the repo root gains `FISH_API_KEY` and is read by the new stages (no new dependency: a
  10-line parser). `GEMINI_API_KEY` and `GEMINI_TEXT_MODEL` already exist in `.env.example`. `.env`
  is already gitignored (to confirm at build).

## 7. UI

None. The output is a video file; review is the existing contact and phone sheets.

## 8. Verification plan

- Suites from `project-workflow.md`: `python video-studio/tools/studio.py check <slug>` on the new
  video; stills with `snapshot --at`; render and `review` run by me; the Sindarov video's `check`
  still passes (MUST NOT row).
- Test policy is "normal" but the video-studio has no unit test suite; failure cases are injected by
  inspection with a throwaway script against the real stages and the output recorded in
  `.context/4-scratchpad/runs/`: a wrong quote, a bot-check page (a local HTML file with the
  Cloudflare title), a script line that does not match its audio, a mood prompt naming a real
  person, an unchanged rerun (must log `cached` and spend 0 units).
- Real surface: the first topic rendered, looked at frame by frame on the contact sheet, and watched
  by the owner.

## 8b. Build evidence (2026-12-11)

- `.context/4-scratchpad/runs/explainer-dryrun.log`: keyless stages on Sindarov lines 1 to 3 (recorded
  audio standing in for Fish): lint, voice cached, mix, words, compose, audio all ok; captions read
  "Javokhir Sindarov" though the transcriber heard "Javakir Cinderov".
- Bug found and fixed in the run: Whisper puts the silence before a word into its start, so a window
  filter dropped line 2's first words and shifted the line about 0.7 s late. Fix: assign each heard
  word to the line holding its midpoint, clamp to the line's start. silencedetect confirmed speech
  resumes at 5.69 s, where the line now starts.
- Stills of the composed scene (proof page with mark, card, stamp, number shot, word captions)
  looked at; `check` passed with the caption warnings the owner accepted on Sindarov.
- `.context/4-scratchpad/runs/explainer-inject.log`: unchanged rerun = voice, mix, words `cached`, 0
  Fish characters; lint, words mismatch (0.20), compose timing, missing Gemini key, quote not on
  Wikipedia (closest sentence shown), bot check on a local "Just a moment..." page: each stopped with
  the reason; claims counted `{sourced 1, unsourced:not_found 1, unsourced:bot_check 1}`.
- `.context/4-scratchpad/runs/explainer-commands.log`: explain next/new/run, verdict, results, catalog
  summary, bot slug and /queue text.
- `.context/4-scratchpad/runs/sindarov-check.log`: existing video's `check` still passes.
- Not run (no keys in `.env` yet): Fish, Gemini judge and image, Telegram, `claude -p`, a full render.

Evaluator round 1 (REJECTED, 2026-12-11) and what changed:
1. Headless agent could be steered by a fetched page into editing code or reading `.env`: tools are
   now per run (`bot.py` `agent_tools`): Write/Edit only `videos/<slug>/episode.json`, Bash only
   `studio.py explain run <slug>`, Read denied on `.env`, no acceptEdits mode.
2. Non-StageError failures skipped runs.jsonl: `common.timed` logs any exception as
   `failed:<stage>: <Type>: <msg>`; read timeouts are transient in Fish and Gemini calls; ffmpeg and
   ffprobe resolved through `common.tool` (StageError when missing); score failures mark the video.
3. Number normalisation added (`common.canon_tokens`), checked on "206"/"two hundred and six",
   "46th"/"forty-sixth", "$200,000"/"two hundred thousand dollars".
4. words.json carries `matched`; compose warns on an anchor inside an unheard run over 2 words.
6. Telegram retries capped at 2; send* never resent after a read timeout.
7. `video.json` `proof` counter written (screenshots, cached, dropped:<reason>).
8. A `/redo` resets the status first and only sends an MP4 newer than the run's start.
Round 2 (REJECTED): reads were still unlimited (another repo's `.env`, `~/.claude` credentials):
now Read/Glob/Grep only `./video-studio/**`, with `.env` and home denied; the run command is exact
(bare or `--from`), so another slug's run is not allowed. Spend before a mid-stage failure is now on
the failed row (`StageError.units`) and mood.json/`video.json mood` are written in a `finally`.
Round 3 (REJECTED): the proof stage would open any URL, so a steered run could point a source at
`file://` or a local host and read it back through screenshots or the "closest sentence". Now
`proof.check_url` refuses non-http(s) and any host resolving to a loopback, private, link-local or
reserved address before the browser starts, and `cmd_run` always runs lint, also with `--from`.
Recorded in `runs/explainer-inject-r3.log` (file, 127.0.0.1, 192.168.1.1, localhost: refused, no files
written). Also: episode text cannot close the composition's `<script>` (`</` escaped); card and
number images must sit inside the video folder; mood judges every prompt before the first paid image
(one refusal = 0 images, shown with a fake Gemini); a timed-out paid image call is never retried.
5. Owner sent the Nano Banana key (2026-12-11): read as keep mood images. The exception line for
   project-workflow.md's evaluator check (at most 4 per video, judged first, cached, no timeout retry)
   is waiting on the owner's approval of that rule edit; until then the check stays FAIL. Keys checked live with free calls: Gemini lists `gemini-3.5-flash` and
   `gemini-3-pro-image-preview`; Fish accepts the key. Price checked on Google's pages: $0.134 per
   1K to 2K image (ai.google.dev/gemini-api/docs/models/gemini-3-pro-image); one forum report sees
   about $0.23 with thinking tokens. So mood costs at most about $0.55 to $0.95 a video.

Deviations from sections 1 and 2, recorded: lines with no fact set `no_claim` instead of a claim;
lint, compose and audio always rebuild (under a second each) instead of hashing; the score step lives in
`pipeline.py` `score()`; the Telegram long poll is 30 s (40 s socket), not 35 s.

## 9. Acceptance criteria

- [ ] One topic run end to end with `studio.py explain`, rendered and watched by the owner; time per stage in `runs.jsonl`.
- [ ] Captions show the script's spelling at the spoken time, with no per-video fix map.
- [ ] Every MUST NOT row in section 0 shown with a recorded case.
- [x] An unchanged rerun spends 0 Fish characters and 0 Gemini images (Fish shown; Gemini cache by file, unverified live).
- [x] `studio.py results` records platform numbers; `catalog` shows them.
- [ ] Telegram: `/explain` from the phone starts a run, the MP4 comes back with buttons, a tap is recorded.
- [x] Sindarov video's `check` unchanged.
- [x] ARCH-video-studio.md and style-visual-explainer.md updated.
- [ ] `tej-core:evaluator` PASSED.

## 10. Decisions needed at approval

1. **First topic.** Yours to pick. A good test has 4 to 6 public sources with plain-text pages (news
   or Wikipedia) and at least one number to stamp.
2. **Length.** I recommend 40 to 60 s of voice (Sindarov is 96.6 s; average % viewed drops with
   length). Sets the line count, about 8 to 10.
3. **Kill numbers in line 3.** Confirm or change: 60 min hands-on, 3 of 5 rejected, 60% hold, 50%
   average viewed.
4. **Keys.** Create `.env` at the repo root with `FISH_API_KEY` and `GEMINI_API_KEY`. I never print
   or log them.
5. **Storage at volume.** Proof and mood PNGs per video are about 20 MB. Before going past the
   first 10, decide: keep only the render in LFS and the rest local, or buy LFS data packs.

## 11. Publishing blockers (not built here, raised now)

- **Image rights.** Proof shots are screenshots of news pages, now the main visuals; reuse rights are
  unchecked (carried from the Sindarov README). Auto-posting at 10 a day multiplies that risk.
- **Fish voice license.** Free model `s2.1-pro-free` and a community library voice; commercial terms
  unchecked, and the account has no API credit (s3-pro returned 402).
- **Mood images** carry Google's SynthID watermark; some platforms ask for an AI-content label.
- Auto-posting itself (platform APIs, scheduling, auto-pulling results) is a separate spec, opened
  only after the format metric in line 3 passes.

Defaults taken at approval (owner said "proceed" without answering 2 and 3): length 40 to 60 s of
voice; kill numbers as in line 3. Owner may change either at any time; the kill date stays 2026-12-31.
Owner on rights (2026-12-11): news pages are public, grab them. Recorded; photos stay the higher risk.

## 13. Input, trigger and Telegram (added at approval, 2026-12-11)

Input: `video-studio/topics.txt`, one topic per line, optional `| note or URL`. A taken line is
rewritten as `[taken <slug>] <topic>`. Triggers: (a) in a Claude Code session, "make the next
explainer"; (b) Telegram, through a local listener on the owner's PC.

```
 phone: /explain <topic>  --> Telegram Bot API (getUpdates long poll, no public URL)
                                  |
                                  v
 PC: video-studio/tools/bot.py *  (owner chat id only; other chats ignored and counted)
      - appends to topics.txt, replies "Started: <topic>"
      - runs  claude -p "<prompt from tools/explainer/agent_prompt.md>" in the repo, one at a time
      - on exit: reads videos/<slug>/video.json; sends the MP4 (sendVideo, <= 50 MB) with
        [Approve] [Reject] buttons, or the failed stage and reason
 phone: tap Approve / Reject + reason  --> video.json review + CATALOG.md
 phone: /results <slug> <platform> hold <pct> watch <pct> [views <n>] --> studio.py results
 phone: /queue  --> waiting / running / approved / rejected
 phone: /redo <slug> <what to change>  --> same as /explain on the existing folder
```

Five lines for the bot: (1) convenience, no measured pain; (2) smallest test: `/explain`, buttons,
`/results`, `/queue`, `/redo` only; (3) kill 2026-12-31: under half of the first 10 videos started from
Telegram, delete the bot; (4) undo: delete `bot.py` and the bot in BotFather, it stores nothing of its
own besides its log; (5) counters: `video-studio/.bot/bot.jsonl` (gitignored, local) one row per event (`received`, `started`,
`failed:<reason>`, `sent`, `approved`, `rejected`, `results`, `ignored:other_chat`), `video.json`
`trigger: telegram|session`, `CATALOG.md` shows the trigger.

Resilience: Telegram calls Resilient, 35 s long poll, retry with backoff on network errors and 5xx,
429 honours `retry_after`; `claude -p` run with no timeout but one at a time; a crash of the run is
reported to the chat with the exit code and the last 20 lines of its log
(`video-studio/videos/<slug>/agent.log`, or `video-studio/.bot/run-<n>.log` before a slug exists).
Keys: `EXPLAINER_BOT_TOKEN`, `EXPLAINER_CHAT_ID` in `.env`. A new bot, not the dormant app's.
Edge case: a message while a run is going is queued (`Queued, 1 ahead`), never run in parallel,
because two renders on one PC fight over Chrome and the `.build/` folder.

## 12. Cost per video (estimates)

| Item | Cost |
|---|---|
| Fish, about 900 characters on the free model | $0 (license above) |
| Nano Banana Pro, up to 4 images | $0.134 each listed (up to about $0.23 with thinking tokens), at most about $0.95 |
| Gemini text judge | under $0.01 |
| Agent session time | your plan |
