# Explainer pipeline: topic in, reviewed vertical video out

Spec: `.context/2-specs/SPEC-explainer-pipeline.md`. Look: `docs/style-visual-explainer.md`.
One explainer is one data file, `videos/<slug>/episode.json`. Every other file in the folder is built
from it by `studio.py explain run`; edit `episode.json` and rerun, never the generated files.

## Three ways in

| You do | What happens |
|---|---|
| Telegram: `/explain Why Japan's population is shrinking` | the PC's bot makes the folder, runs a headless Claude Code session, sends the MP4 back with Approve / Reject |
| Add a line to `video-studio/topics.txt`, then tell Claude Code "make the next explainer" | same run in your session; `studio.py explain next` prints the next untaken topic |
| By hand | `studio.py explain new <slug> --topic "..."`, write `episode.json`, `studio.py explain run <slug>` |

## The script: fine-tuned draft, then the claims gate (SPEC-scriptgen)

A Telegram `/explain` run writes the script in three steps before the build:

1. **Brief (Claude).** `tools/explainer/agent_brief.md`: research, then `videos/<slug>/brief.json` with
   8 to 14 key points `c1..`, each one fact of at most 14 words with its `source_url` and exact `quote`.
2. **Draft (RunPod).** `studio.py explain draft <slug>`: a new pod on the network volume
   (`scriptgen.json`), Gemma 3 12B + `reels-sft-v1` checkpoint-210 writes 3 samples into
   `samples.json`, the pod is terminated. If any pod step fails (no volume, no key, no GPU, SSH, timeout),
   it exits 3, the ledger row says `writer: claude` with `pod_failed`, and the agent writes `script.md`.
3. **Gate (Claude judge).** `studio.py explain gate <slug>`: a fresh, tool-less `claude -p` lists every
   claim and call to action in each sample with the brief id it comes from, or `new`. The first sample with
   nothing new becomes `script.md`. Otherwise the agent fixes the named items from brief points only, logs
   each change in `edits.json`, and `explain gate <slug> --script` judges it again. One fix for a Gemma draft,
   two tries for a Claude script; then the run stops and the ledger row is `rejected`.

The episode's spoken lines are then `script.md`, word for word: on the first build `explain run` refuses
when the `episode.json` line texts, joined, are not `script.md` word for word (case and punctuation
aside, splitting a line is fine), or a line's `tts` changes a number. A `/redo` may change the words.
`/redo` and `explain run` never wake the pod. One time, before the first draft: create a network volume in the RunPod console in a data center with
A40s, put its id in `scriptgen.json` `volume_id`, add `RUNPOD_API_KEY` to `.env`, and run
`studio.py explain pod-setup` (uploads the adapter and `gen_one.py`, downloads the base model, smoke-tests,
terminates). Counters: `video-studio/.scriptgen/events.jsonl`, the ledger row, and a line in `CATALOG.md`.

Where things land: `videos/<slug>/renders/vertical-1080x1920.mp4`, review sheets in
`videos/<slug>/.snapshots/review/vertical/`, status and numbers in `videos/<slug>/video.json`,
totals in `video-studio/CATALOG.md`.

## Commands

```powershell
python video-studio/tools/studio.py explain new 2026-12-12-japan-population --topic "Why Japan's population is shrinking"
python video-studio/tools/studio.py explain run 2026-12-12-japan-population              # all stages, render, review, score
python video-studio/tools/studio.py explain run 2026-12-12-japan-population --from words # rerun from a stage
python video-studio/tools/studio.py explain run 2026-12-12-japan-population --no-render  # stop after audio
python video-studio/tools/studio.py verdict 2026-12-12-japan-population no --reason "hook too slow"
python video-studio/tools/studio.py results 2026-12-12-japan-population --platform youtube --hold3 64 --watch 52 --views 1200
```

Stages, in order: `lint, proof, voice, mix, words, mood, compose, audio`, then the existing `check`,
`render`, `review`, then `score`. Each writes one row to `videos/<slug>/runs.jsonl` (ok, cached or
`failed:<reason>`, seconds, Fish characters, Gemini images). A failure stops the run and sets
`video.json` `status: failed`, `failed_stage`, `failed_reason`.

| Stage | Stops the build when | Cache |
|---|---|---|
| lint | a field is missing, a line has no claim and no `no_claim`, an anchor names a missing line, over 4 mood shots | none |
| proof | a source is not a public http(s) page (file://, localhost, private addresses are refused before loading), a quote is not on its page (prints the closest sentence), a bot check (never bypassed), HTTP error | per source: url + quotes |
| voice | Fish error (429/5xx retried twice, 402 = no credit) | per line: text, voice, model, speed |
| mix | ffmpeg error | line files + tempo |
| words | a line's audio does not match its text (ratio under 0.7) | transcript per voice.mp3 |
| mood | the judge says any prompt shows a real person or event (all prompts are judged before the first image), Gemini error | per prompt + model |
| compose | a shot under 0.8 s or over 6 s, an anchor word not in its line | always rebuilt (fast) |

## episode.json

```json
{
  "topic": "How Sindarov became world chess champion",
  "voice": { "provider": "Fish Audio", "reference_id": "3df6f0a0b0f349dbb0f9425e50c36a5b",
             "name": "Documentary Narrator", "model": "s2.1-pro-free", "speed": 1.2, "tempo": 0.88 },
  "sources": [ { "id": "fide", "url": "https://www.fide.com/javokhir-sindarov-crowned-2025-fide-world-cup-champion/" } ],
  "lines": [
    { "text": "Two years ago, he was ranked 46th in the world. Today, he's the world chess champion.",
      "claims": [ { "source": "chesscom", "quote": "who was world number-46" } ],
      "key": ["46th", "champion"], "punch": true },
    { "text": "So how does a player even get a shot at the world title?", "no_claim": "question" },
    { "text": "This is Javokhir Sindarov.", "tts": "This is Javokheer Sindarov.", "claims": [ ... ] }
  ],
  "shots": [
    { "at": "1:Two",    "kind": "card",   "img": "assets/photos/at-the-board.png" },
    { "at": "1:ranked", "kind": "proof",  "claim": "1.1" },
    { "at": "1:Today",  "kind": "proof",  "claim": "1.1", "view": "top" },
    { "at": "2:So",     "kind": "mood",   "prompt": "an empty tournament hall at night, one chess board lit by a single lamp" },
    { "at": "3:#4",     "kind": "number", "text": "206", "sub": "players", "img": "assets/proof/fide-top.png" }
  ],
  "stamps": [ { "at": "2:21", "text": "21", "gold": true, "top": 300, "dur": 1.2 } ]
}
```

- `text` is what the viewer reads in captions; write numbers as they should show ("46th", "206").
  `tts` (optional) is what Fish is sent, for names the voice gets wrong.
- `claims`: the exact words from the page, copied, 8 or more characters. The proof stage finds them
  across links and line breaks, ignoring case and curly quotes. A line with no fact sets `no_claim`.
- `key`: words shown in the yellow box (else the first number in a caption group). `punch`: the line's
  last caption ends in "!".
- Anchors: `"3:knockout"` (first "knockout" in line 3), `"3:#5"` (word 5), `"3:end"`; optional
  `"offset"` in seconds. Never seconds alone: a re-voiced line moves everything after it on its own.
- Shot kinds: `proof` (a claim's marked screenshot, or `"view": "top"` for the headline), `card` (an
  image file in the folder, sharp on its own blur; optional `w`), `mood` (generated, see below),
  `number` (one figure full frame, optional `sub` and blurred `img`), `gfx` (an element from an optional
  hand-written `compositions/gfx.html`, animated by `compositions/gfx.js`, which gets `tl` and an `AT`
  map of the anchors listed in `gfx_anchors`). Optional `move: [[px, py, scale], [px, py, scale]]`.
- Mood shots: at most 4, prompts for scenes, objects and ideas only. A Gemini text judge refuses any
  prompt that shows a real person or a real event before an image is made.

## Keys (`.env` at the repo root, gitignored)

```
FISH_API_KEY=...
GEMINI_API_KEY=...
GEMINI_TEXT_MODEL=gemini-3.5-flash          # the mood judge
GEMINI_IMAGE_MODEL=gemini-3-pro-image-preview  # Nano Banana Pro; optional, this is the default
EXPLAINER_BOT_TOKEN=...                       # from @BotFather, a new bot
EXPLAINER_CHAT_ID=...                         # your chat with that bot
```

To find your chat id: send the new bot any message, then open
`https://api.telegram.org/bot<token>/getUpdates` in a browser and read `message.chat.id`.

## Telegram bot

```powershell
python video-studio/tools/bot.py
```

Commands: `/explain <topic>`, `/redo <slug> <what to change>`,
`/results <slug> <youtube|instagram|tiktok> hold <pct> watch <pct> [views <n>]`, `/queue`.
Reject asks for a reason; your next message is saved as it. One run at a time; others queue. Each run
is `claude -p` with the prompt in `tools/explainer/agent_prompt.md`. It reads web pages, so it is
treated as untrusted (`bot.py` `agent_tools`): it may read, list and search only `video-studio/`
(no secrets live there; `.env` files and your home folder are also denied), search and fetch the
web, and per phase: the brief run writes only `videos/<slug>/brief.json` and runs nothing; the build
run writes only `episode.json`, `script.md` and `edits.json` and runs only `studio.py explain gate <slug>`
(bare or `--script`) and `studio.py explain run <slug>` (bare or with `--from`); a `/redo` run writes only
`episode.json` and runs only `explain run`. No edit-accept mode, so anything else is denied. `explain run`
refuses to build a pipeline-written slug whose ledger row has not passed the gate, or whose `script.md`
changed after it passed. Its output goes to `videos/<slug>/agent.log`. Bot
events: `video-studio/.bot/bot.jsonl`.

Start it at login (run once in PowerShell):

```powershell
$py = (Get-Command python).Source
$act = New-ScheduledTaskAction -Execute $py -Argument "video-studio\tools\bot.py" -WorkingDirectory "C:\Users\varun\MobileApps\aura-content-studio"
Register-ScheduledTask -TaskName "Explainer bot" -Action $act -Trigger (New-ScheduledTaskTrigger -AtLogOn)
```

## Known limits

- Words are compared in one form (`common.canon_tokens`): "206" matches "two hundred and six",
  "46th" matches "forty-sixth". Fractions ("7½") are not converted; a misheard run takes the time span
  of what was heard, and an anchor inside an unheard run of 3 or more words gets a compose warning.

- Word times come from `hyperframes transcribe` (Whisper small.en by default), which can run about
  0.3 s early on some words. Installing Parakeet (`npx hyperframes@0.9.77 models install parakeet`)
  makes `transcribe` use it automatically.
- `check` warns `outside_safe_zone` and `line_unread` on captions: the owner chose centred captions at
  y 1370 and word-by-word reveal (style rule 6).
