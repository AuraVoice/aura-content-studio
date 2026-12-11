---
spec: SPEC-script-finetune
status: approved         # Varun 2026-12-09: words only (Part 1); visuals are a separate scene-menu spec
owner_repos: [PraxisMOE (code), aura-content-studio (spec, scripts out, video build)]
arch_docs: [ARCH-video-studio.md (read only); PraxisMOE CLAUDE.md "Repo layout", SPEC-youtube-collection.md, SPEC-cpt-trainer.md]
profile: Resilient
created: 2026-12-09
revised: 2026-12-09 (rebuilt on PraxisMOE after Varun pointed to it)
---

# SPEC: Reel script model from creator Shorts, built on PraxisMOE

Request (Varun, 2026-12-09), a decision already made, not reopened here: collect the explainer reels
of AI creators (vaibhavsisinty, thevarunmayya, 100xengineers and others like them), transcribe them,
tag a category, back-label each transcript with the input that would have produced it, LoRA fine-tune
an open model, generate a few Aura Desktop scripts and measure them, then lean toward the most viewed
reels. The video built from a script must look polished: it goes through `video-studio/` and
HyperFrames, never a plain screen recording.

**Scope decision (Varun, 2026-12-09): words only.** The creators' Shorts are camera footage (face cam,
screen recordings, CapCut cuts). Aura videos are HTML and CSS animation built with HyperFrames. So their
words match our job (hook, fast explaining, punchline, CTA) and their visuals do not. This spec trains
only the words. No video or audio is downloaded, and no creator video is reverse-engineered for
training. Visuals come from a fixed menu of 6 to 8 reusable HyperFrames scenes in `video-studio/`
(text slam, real Aura screen with zoom, before/after split, feature pop list, end card), built once in a
separate spec. That spec may reverse-engineer 10 to 20 hand-picked motion-graphic app ads as
references, never as training data.

Data check done before collecting (the podcast lesson): the wanted output is "spoken lines plus
on-screen text, in 2 to 3 second beats, about one topic". Creator Shorts transcripts contain the spoken
lines and the beat timing. They do not contain the on-screen text, so on-screen text is not a training
target; `reel_script.py` writes it at generation and the claims judge checks it.

Revision: PraxisMOE (`C:\Users\varun\OneDrive\Desktop\Freelance\Aura\PraxisMOE`) already has most of
the pipeline. The code goes there. Nothing new is built in `aura-content-studio` except the generated
scripts and the video. The `ad-intel/` folder from the first draft is dropped.

## 0. The story and the class it belongs to

You want to type a topic and get back a script that sounds like the AI explainer creators who already
hold attention every day. PraxisMOE already collects YouTube transcripts, trains LoRAs with smoke gates,
guards RunPod spend and runs blind review pages. What it lacks is Shorts, a labeller that turns a reel
into its plan, a supervised trainer, and an Aura script command.

What I want to do is add those four small pieces next to the existing code. The one move that matters:
the training input is the reel's **plan** (topic, the key points it makes, category, hook type, length),
not just the topic. At generation I hand it Aura's real facts from `src/lib/product.ts` as the key
points, so the model writes in the creators' style about things Aura really does.

Leaning toward the most viewed reels later needs no new dataset: every row carries a `performance` tag
(high, mid, low) from its views compared with that creator's other Shorts, and asking for
`performance: high` steers toward what worked.

Why it should work: Shorts are short and very consistent in shape, which a LoRA learns well from a few
hundred rows, and the collector that feeds it already ran live on 2,500 videos.

| Shape | Example input | Wanted output | Fires? |
|---|---|---|---|
| Core: collect | `python -m dataprep.collect.youtube run --channels shorts --channel @thevarunmayya` | manifest rows with captions json3, `view_count`, duration | yes |
| Core: label | one collected Short | `{topic, key_points[], category, hook_type, length_s}` + `performance` | yes |
| Core: generate | `python data/reel_script.py --product aura-desktop --topic "talk to your PC instead of typing" --length 30` | script + beat list, every claim traced to a product fact | yes |
| Near miss: Hinglish declared `hi` with an `en-orig` track | 100xengineers Hindi Short | `non_english_audio`, final (existing rule) | MUST NOT be collected |
| Near miss: creator with under 20 eligible Shorts | small creator | kept, `performance` empty | MUST NOT get a performance tag |
| Near miss: Short under 14 days old | posted yesterday | kept, `performance` empty until a later run | MUST NOT be tagged from early views |
| Near miss: generated line copies a creator | 8+ words matching a training transcript | rejected with the line shown, one rewrite | MUST NOT be returned |
| Near miss: script claims clicking, control or stored screenshots | "Aura clicks it for you" | rejected with the guardrail named | MUST NOT be returned |
| Near miss: podcast collection run | existing `run` without `--channels shorts` | unchanged: `/videos` tab, 900 s floor, podcast manifest | MUST NOT change |
| Near miss: bot check or HTTP 429 | YouTube throttles | run stops (existing rule) | MUST NOT retry in a loop |

## 1. ASCII block diagram

`*` marks new or changed. Everything else exists today.

```
 dataprep/collect/youtube_shorts_channels.json*   (creator handles, group "ai_explainer")
          |
          v
 dataprep/collect/youtube.py   list_channel(handle, tab*)  /shorts* instead of /videos
   --channels shorts* --min-duration 0* --out corpora\youtube-shorts*
   existing: manifest dedup, English-audio rule, caption track choice, bot_check/429 stop, run lock
          |  raw/<channel>/<video>/info.json (has view_count, upload_date) + captions json3
          v
 data/reel_labels.py*   one model call per Short (common.anthropic_api or common.teacher_client):
                        topic, key_points[], category, hook_type
                        + performance = views percentile inside the creator, Shorts older than 14 d
          |  aura-training-data\reels\labels.jsonl
          v
 data/reel_pairs.py*    filters (explainer, >= 40 words, key-point leak), split via common.split
          |  reels\pairs\train.jsonl, eval.jsonl   in chat shape: system / user(plan) / assistant(transcript)
          v
 train/sft.py*          prompt-masked LoRA SFT; reuses train/cpt.py HARDWARE table, smoke gate
                        (64-row overfit, lora_B moved), report.json;  runpod/budget.py + pod_guard.py
          |  adapter, kept local, never released
          v
 data/reel_script.py*   product facts (read-only from aura-content-studio/src/lib/product.ts)
                        --> model --> 8-gram overlap check + claims judge --> one rewrite
          |  aura-content-studio/scripts/<date>-<slug>.md
          v
 data/build_review.py + review_server.py   blind picks between arms (existing)
          |
          v
 you pick one --> aura-promo-video skill --> video-studio/ --> render --> post
```

## 2. End-to-end data flow

1. **Channels.** New `dataprep/collect/youtube_shorts_channels.json`, same shape as
   `youtube_channels.json` plus `"tab": "shorts"`. A new `--channels <name>` flag picks the file
   (default stays the podcast list).
2. **Collect.** `YtDlpClient.list_channel` takes the tab from the channel entry instead of the fixed
   `/videos` (`dataprep/collect/youtube.py:100`). Shorts flat entries often carry no duration, so the
   duration check runs on full info, which the collector already does (`:349`). Run with
   `--min-duration 0 --out C:\Users\varun\aura-training-data\corpora\youtube-shorts`. Everything else
   (manifest, dedup by caption hash, English rule, json3 captions with word timing, stop on bot check)
   is unchanged. `view_count` and `upload_date` are already in the kept `info.json`.
3. **Label.** `data/reel_labels.py` reads the latest manifest row per video (never walks `raw/`, as
   SPEC-youtube-collection says), takes the caption text, and makes one schema call that returns
   `topic`, `key_points` (facts the reel states, at most 8 words each), `category` (explainer,
   tutorial, news, opinion, story, listicle) and `hook_type`. `performance` is computed in code from
   `view_count` among the same creator's Shorts older than 14 days: top 25% high, bottom 25% low.
   Untrusted transcript text goes in data blocks (`engine/untrusted.py` rule).
4. **Pairs.** `data/reel_pairs.py` keeps explainers with at least 40 words; drops a row when a key
   point shares an 8-gram with its transcript (`dropped:keypoint_leak`); splits by `common.split`
   hash, per creator. Row:
   `system: "category: explainer | performance: high | length: 32s"`,
   `user: {topic, key_points, hook_type}`,
   `assistant: transcript, with a line break at pauses over 0.6 s (from json3 word timing)`.
5. **Train.** `train/sft.py`: the same HF backend and `HARDWARE["cuda-1"]` as `train/cpt.py`, but
   per-row sequences with the prompt tokens masked out of the loss. Smoke gate first (overfit 64 rows,
   `lora_B` nonzero), then full. Base model is a decision (section 10). Pod under `runpod/budget.py`
   and `pod_guard.py`. The known-good A40 trainer in `Dictation-Formatter/train/train_gpu.py` is the
   reference if `cpt.py`'s HF path has a gap.
6. **Generate.** `data/reel_script.py` reads `AURA_DESKTOP_FACTS` and `AURA_DESKTOP_GUARDRAILS` from
   `aura-content-studio/src/lib/product.ts` (read only), picks the facts that fit the topic as
   `key_points`, asks with `performance: high`, then:
   - 8-gram overlap against every training transcript (code); a hit is rejected with the line;
   - claims judge (model): each claim maps to a fact, guardrails hold;
   - one rewrite with the reasons, then report.
   Writes `aura-content-studio/scripts/<date>-<slug>.md` (our own text): script, beat list in
   seconds, facts used.
7. **Pick.** `data/build_review.py` builds a blind page per arm pair; `data/review_server.py` records
   picks (existing, SPEC-blind-review-axes).
8. **Video (out of scope here).** The picked script goes to the `aura-promo-video` skill in
   `video-studio/`, where each beat is matched to one scene from the scene menu. The scene menu and the
   Aura Desktop capture step (all existing captures are phone captures over adb) are their own spec.

Creator list for `youtube_shorts_channels.json` (handles unverified; the collector's dry run resolves
them and reports `failed:channel_unresolved`). Group `ai_explainer`: @VarunMayya, @VaibhavSisinty,
@100xEngineers, @Fireship, @JeffSu, @mreflow, @CleoAbram, @Mrwhosetheboss, @TinaHuang1, @rileybrownai.
Group `hook_craft`: @AlexHormozi, @aliabdaal. Hindi-first channels are dropped by the existing
English-audio rule. Fixed 2026-12-10 from the PraxisMOE smoke run: @thevarunmayya and @rileybrown_ai
did not resolve; @kallawaymarketing has no Shorts tab and is dropped. Live copy of this spec:
PraxisMOE `.context/2-specs/SPEC-reel-scripts.md`.

## 3. Latency and storage budget

Offline batch, no live turn.

| Stage | Budget | Measured or "unmeasured" | Reads | Writes |
|---|---|---|---|---|
| Collect | about 2 to 4 s per Short plus the 2 s polite sleep | podcasts measured; Shorts unmeasured | YouTube | info.json about 10 KB, json3 about 20 KB |
| Label | about 3 s per Short | unmeasured | json3 | one labels row |
| Train | about 600 rows x 3 epochs, 9B LoRA: 15 to 30 min on A40 | estimate | pairs | adapter about 100 MB |
| Script | under 60 s with checks | unmeasured | product.ts, transcripts | one .md |

Storage: about 1,000 Shorts take about 30 MB. No video or audio is downloaded.

## 4. Resilience matrix

| Call | Profile | Timeout | Retries | Fallback | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| yt-dlp list / info / captions | Resilient (existing) | yt-dlp socket timeout | 0 in run; a failed video is retried next run | none | run lock, Ctrl+C | `failed:<reason>`; bot check or 429 stops the run |
| Label model call | Resilient | 60 s | 1-2, backoff + jitter, 429/5xx only | none | Ctrl+C, resumes by video_id | HTTP status + body excerpt on the row |
| Training | Resilient (existing guard) | budget cap | 0, a rerun is a new job | none | `budget.py` stop | guard log, report.json |
| Script model + judge | Resilient | 120 s | 1 on 5xx | frontier model with 10 retrieved transcripts if the adapter host is down (hop logged) | Ctrl+C | judge reasons |

## 5. Non-obvious edge cases

1. **Views depend on age and creator size.** Raw views would mark every old Varun Mayya Short "high"
   and every 100xengineers Short "low". So the percentile is inside one creator, over Shorts older than
   14 days.
2. **Shorts tab flat entries have no duration.** The podcast path skips short videos before the full
   info request; on Shorts that check never fires, so every Short costs one full info request. At about
   300 Shorts per creator that is fine; `--max-per-channel` already caps it.
3. **Key points that copy the creator's sentences** teach the model to read key points out verbatim,
   which would make Aura's facts sound stiff. Hence the 8-word limit and the `keypoint_leak` drop.

## 6. Cross-repo impact

- PraxisMOE: one changed file (`dataprep/collect/youtube.py`), one new channels file, three new
  `data/` scripts, one new `train/sft.py`, tests under `tests/dataprep/` and `tests/train/`.
- aura-content-studio: reads `src/lib/product.ts`; new `scripts/` folder for generated scripts.
- No contract, no deploy. PraxisMOE is not in `.context/tej-core.json` `repos`; adding it is your call.

## 7. UI

None new. The existing blind review page is reused.

## 8. Verification plan

- PraxisMOE: `python -m pytest tests\dataprep -q` (31 passed today) and `tests\engine` (160) stay
  green; new tests for the tab switch, the percentile, the leak filter, the overlap check and SFT
  masking; `train/sft.py --smoke` on CPU.
- Live: `run --channels shorts --channel @thevarunmayya --limit 5` twice (second run collects none of
  the first five again).
- E1 blind picks on 10 Aura topics: (a) base model, (b) Claude with 10 retrieved creator transcripts,
  (c) the fine-tuned model.
- Real surface: one script built in `video-studio/`, rendered and looked at.

## 9. The five lines

1. **Pain + evidence.** Scripts are written by hand and there is no data on what holds attention.
   Today: 0 Aura Desktop reels posted; hours per script not recorded. The first numbers come from the
   creators' own view counts in step 3. You chose to build anyway.
2. **Smallest test.** E1 arm (b), Claude plus 10 retrieved transcripts, no training. It needs only
   collect and label, which training needs anyway.
3. **Kill metric (check 2026-12-23).** The fine-tuned model wins at least 6 of 10 blind picks against
   arm (b). If not, delete `train/sft.py` and `reel_*` training rows; keep retrieval as the generator.
4. **Undo cost.** Revert one collector change, delete the channels file, three scripts, `sft.py` and
   `aura-training-data\reels\`. No app, schema or deploy change; weights never released.
5. **Outcome counters.** Collector `runs.jsonl` per channel (existing: `listed`, `collected`,
   `rejected:<reason>`, `failed:<reason>`, `duplicate`); labels: `labelled`, `failed:<reason>`, per
   category and per performance bucket; pairs: `kept`, `dropped:<reason>`; trainer `report.json`;
   scripts: `generated`, `verified`, `rewritten`, `rejected:<check>`; per posted video in its
   `video.json`: views, 3 s hold, average watch time.

## 10. Decisions needed at approval

1. **Labeller:** Claude Haiku 5.5 through `common.anthropic_api` (Anthropic terms D.4 question, the
   same one PraxisMOE already has open) or an open model through `common.teacher_client`.
2. **Base model:** Qwen3-4B-Instruct-2507 (PraxisMOE's base, cheapest, can later become an E5 writer
   expert) or an 8B to 9B model (better writing).
3. **Creators:** decided, the list under section 2 step 8.

Decisions 1 and 2 are asked before the first paid label batch and before training; collection and
the free steps go ahead without them.

## 11. Cost (estimates)

| Item | Cost |
|---|---|
| Collection (captions only) | $0 |
| Labels, about 1,000 x 1.5k in / 300 out, Haiku 5.5 | about $2 to $4 |
| Training, two runs on A40 | about $2 to $5 |
| **Total** | **under $10** |

Time: collector change and first Shorts today; labels and pairs tomorrow; first adapter and E1 picks
by day 3.

## 12. Acceptance criteria

- [ ] Shorts collected for the chosen creators; podcast collection unchanged (tests green).
- [ ] At least 300 explainer pairs after filters, drop counts recorded.
- [ ] E1 arms (a) and (b) picked blind before training.
- [ ] Adapter trained with smoke gates passed; arm (c) picked; kill metric read 2026-12-23 and the
      keep or delete decision written here.
- [ ] Every MUST NOT row in section 0 shown with a recorded case.
- [ ] One generated script built in `video-studio/`, rendered and looked at.
- [ ] `tej-core:evaluator` PASSED.
