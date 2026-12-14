# Scripts ledger

`video-studio/scripts-ledger.jsonl` holds one row per explainer topic sent to the fine-tuned script
model, from the brief to the posted numbers. It answers two questions: which model drafts became
videos, and how much we had to fix them. Those counts are the evidence for retraining
(PraxisMOE `SPEC-reel-claims-v2`).

Append a row when a topic goes to the model, then update that row as it moves along. Never delete a
row: a rejected topic keeps its reason.

| Field | What goes in it |
|---|---|
| `id` | `YYYY-MM-DD-kebab-topic`, the day the brief was sent |
| `date`, `genre`, `topic` | plain text |
| `brief` | the exact input sent to the model (system line plus user plan), verbatim |
| `model` | `base`, `adapter`, `checkpoint`, `sampling` (temperature, top_p, max tokens), `seed`, `pod` |
| `samples` | every raw output, word for word: `{n, seed, text, new_tokens, ended}` |
| `picked_sample` | the `n` the owner picked, or null with the reason in `edits` |
| `edits` | every change from the raw sample to the final script, one line each, with why |
| `facts_total`, `facts_fixed` | factual claims in the final script, and how many the model got wrong or invented |
| `final_script` | repo path of the script the voice was made from |
| `videos` | `{slug, duration_s}` for every video built from it |
| `posted` | `{platform, slug, date, note}` |
| `results` | 48 h numbers, the same ones `studio.py results` writes to `video.json` |
| `sources`, `left_out` | pages every brief fact was read on, and facts dropped because sources disagree |
| `status` | `briefed`, `generated`, `rejected`, `in_build`, `rendered`, `posted` |
| `writer` | `gemma` (pod drafts) or `claude` (pod failed, the agent wrote it); pipeline rows only |
| `pod_failed` | `<step>: <reason>` when the pod could not draft, else null |
| `gate` | `{version, result: pass / needs_fix / rejected: <claims>, tries, script_sha}` from `explain gate`; `script_sha` (sha256 of `script.md`, 16 hex) is what `explain run` checks before building |
| `pod_terminate` | `confirmed`, or `unconfirmed <pod id>` (a pod may still bill: the bot says it in Telegram) |
| `verdict` | `{owner: yes/no, reason, date}`, written by `studio.py verdict` |

Since SPEC-scriptgen (2026-12-13) the pipeline writes its rows itself: `explain draft` (briefed,
generated, model, samples), `explain gate` (picked_sample, edits, facts, final_script, in_build or
rejected), `verdict`, and `results` (posted, results). `model` then also carries `pod`, `gpu`,
`ssh_ready_s`, `generate_s`, `pod_seconds`, `cost_usd` and `terminate_confirmed`. Row ids are the slug.

Counters anyone can read off it: scripts generated, picked, rejected (with reason), facts fixed per
script, posted, and their results.
