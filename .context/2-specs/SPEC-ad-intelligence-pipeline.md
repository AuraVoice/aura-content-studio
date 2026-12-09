---
spec: SPEC-ad-intelligence-pipeline
status: draft            # draft | approved | in_progress | closing | done
owner_repos: [aura-content-studio]
arch_docs: [ARCH-ad-intel.md (new), ARCH-video-studio.md (unchanged, read only)]
profile: Resilient
created: 2026-12-08
---

# SPEC: Ad intelligence pipeline (collect, understand, train, generate)

Request (Varun, 2026-12-08): an end-to-end, mostly automated pipeline in aura-content-studio with
four parts: (1) discover and collect high-quality video ads with a computer-use agent on his signed-in
browser sessions, (2) turn each ad into structured technique data with no hand annotation, (3) build
training pairs and fine-tune an open model on RunPod that learns creative direction, not specific ads,
(4) product URL plus objective in, a timestamped HyperFrames production prompt out, to paste into
Claude Code or Codex. No reference videos or data exist yet. Spec only; nothing is built before
approval.

Research behind this spec (2026-12-08, sources inline): three web research passes (ad sources and terms,
video understanding models, fine-tuning and RunPod), the HyperFrames repo at
`~/.claude/plugins/marketplaces/hyperframes` (0.9.77, the version `video-studio/studio.json` pins), and
Anthropic's pricing page.

## 0. The story and the class it belongs to

You want to give a product URL and a goal ("installs, 20 s Reels") and get back a production prompt
good enough that Claude Code turns it into a professional ad on the first try. Today every Aura ad is
handmade: three videos in `video-studio/`, each with a hand-written beat table and scenes copied from
the previous video. The craft knowledge (how long a hook lasts, how many words fit a beat, which
transitions and type sizes work at what pace) is in your head and in the HyperFrames skill docs, not
in any data.

What I want to do is build that knowledge as data first and train second. A collector pulls ads from
the places built to show ads (TikTok Top Ads, the Meta Ad Library), where performance hints come
attached, and from Instagram and X at low volume on a separate account. An analyzer measures each ad
with precise tools (cuts, words, beats, text boxes, motion) and uses a video model only for the
judgment parts (hook, story, CTA). A dataset builder turns each ad into a "technique card" with the
product removed, then a teacher model writes new production prompts that apply that technique to
*other* real products. The fine-tuned model sees one technique under many products, so the only thing
it can learn is the technique. The same URL-reading code that builds training inputs also serves the
final `campaign --url` command.

Why it should work: every hard fact is measured, and each extractor's accuracy is checked against
ads we render ourselves with known ground truth before any of its output is trusted. Training targets
never contain a source ad's own copy, so memorizing an ad has nothing to latch onto.

| Shape | Example input | Wanted output | Fires? |
|---|---|---|---|
| Core: campaign | `campaign --url https://example.app --objective installs --platform reels --length 20` | `campaigns/<slug>/PROMPT.md` with beat table, copy, type, motion, transitions, music cues, asset list; passes the verifier | yes |
| Core: collection | run on TikTok Top Ads, category "apps", US, last 30 days | new accepted ads in the corpus, with dedup and score recorded | yes |
| Core: analysis | one accepted ad | `analysis/<ad_id>.json` with every field marked measured or model and given a confidence | yes |
| Near miss: same ad re-uploaded in 1:1 with new captions | vPDQ or SigLIP match to an existing ad | added to its variant group, not a new ad; the group's variant count goes up | MUST NOT create a second ad |
| Near miss: sign-in wall, captcha or "unusual activity" on a platform | collector hits a challenge page | the source pauses, the owner is told, nothing is retried | MUST NOT solve captchas, use stealth plugins or rotate accounts |
| Near miss: user's main Instagram or X account is the only session | collector would run on it | refuses until a separate collection profile exists | MUST NOT automate the main account |
| Near miss: training target repeats a source ad's copy | MinHash or 8-gram overlap with the source transcript or OCR text | row dropped, counted `memorization_overlap` | MUST NOT enter training |
| Near miss: product page claims a feature with no source on the page | production prompt line with no ProductBrief fact behind it | verifier rejects the prompt with the line named | MUST NOT ship an invented claim |
| Near miss: Aura itself as the product | `--url https://auravoiceapp.com` | prompt references the real adb captures in `video-studio/`, and video-studio rules apply | MUST NOT ask for UI that the app does not show |
| Near miss: a request to render or publish | any command | the pipeline stops at `PROMPT.md`; rendering is the user's agent run | MUST NOT render, post or spend Higgsfield credits |

## 1. ASCII block diagram

New boxes are marked `*`. Nothing in `src/`, `supabase/`, `workflows/` or `video-studio/` changes.

```
                     sources.yaml* (capability as data: kind api|script|agent, caps, signals)
                                  |
   +------------------------------+-------------------------------+
   |                              |                               |
 [api adapters]*            [script adapters]*              [agent explorer]*
 Meta ads_archive (EU),      gstack browse fallback          Claude browser_toolset:
 TikTok Commercial Content   (Playwright, cookies from a     explores a new source once,
 API (EU), Foreplay API      dedicated Chrome profile),      writes/repairs a script via
                             /skillify scripts per source     /skillify, never bulk-collects
   +------------------------------+-------------------------------+
                                  |  Candidate rows (metadata only)
                                  v
 [collect/ planner]*  query grid x Thompson sampling --> prior score --> top-K per cell
                                  |
                                  v
 [collect/ fetch]*  yt-dlp (facebook:ads, tiktok, twitter, instagram, youtube) or API video URL
                                  |
                                  v
 [collect/ dedup]*  id --> sha256 --> vPDQ --> Chromaprint --> SigLIP cosine --> variant groups
                                  |
                                  v
 [collect/ gates]*  tech quality (DOVER) + type (UI-led / motion / UGC / live) + relevance --> accept
                                  |
                                  v   corpus root: C:\Users\varun\aura-ad-corpus\ (never in git)
 [understand/]*  on a RunPod A40 (or local GPU)
   ffmpeg proxy -> Demucs stems -> Parakeet/WhisperX words -> beat_this beats
   -> AutoShot/TransNetV2 cuts + flow-based transition type -> PP-OCRv5 text tracks
   -> font top-5 + measured weight/size/case/colour -> SEA-RAFT + CoTracker3 motion, easing fit
   -> Qwen3-VL-8B (or Gemini Flash batch) given all of the above: hook, story, CTA, hierarchy
                                  |   AdAnalysis json
                                  v
 [understand/calibrate]*  200+ synthetic HyperFrames clips with known ground truth
   per-field accuracy --> fields below their bar are dropped or coarsened before training
                                  |
                                  v
 [dataset/]*  AdAnalysis --> TechniqueCard (product and copy slotted out)
   + product pool (500 real product sites, via the same reader as campaign/)
   --> teacher writes ProductionPrompt(technique T, product P), k products per technique
   --> verifier + slop/memorization filters --> SFT pairs; corruptions + failures --> DPO pairs
                                  |
                                  v
 [train/ on RunPod]*  Unsloth + TRL: LoRA SFT, then DPO; budget guard (copied from PraxisMOE)
                                  |
                                  v
 [campaign/]*  URL --> hyperframes capture (tokens, fonts, screens) + Crawl4AI pages
   --> ProductBrief (facts with source URL) + objective --> fine-tuned model (vLLM or Ollama)
   --> verifier --> campaigns/<slug>/PROMPT.md + assets/ --> user pastes into Claude Code
                                  |
                                  v
 [eval/]*  E0 extractor calibration, E1 prompt validity, E2 pairwise judge,
           E3 end to end: prompt -> agent -> hyperframes check + render -> video judge + blind picks
```

## 2. End-to-end data flow

Code lives in a new top-level `ad-intel/` folder (Python 3.11, like `video-studio/tools/`). One entry
point, `python ad-intel/adintel.py <command>`, mirrors `studio.py`. All data goes under
`C:\Users\varun\aura-ad-corpus\` (`ADINTEL_ROOT`), never in git: third-party ads are copyrighted, and
the repo is already 289 MB of LFS.

### 2.1 Collection (the first problem)

1. **Sources as data.** `ad-intel/sources.yaml` holds one entry per source: `kind` (api, script or
   agent), the signals it offers, per-day caps, the session profile it needs, and its terms note. A
   new platform is a new entry plus, at most, one adapter file. It is never a new pipeline.

   | Rank | Source | Kind | Signals | Video | Cap (start) |
   |---|---|---|---|---|---|
   | 1 | TikTok Creative Center Top Ads | script (signed-in, dedicated profile) | CTR percentile, likes, budget level, industry, objective; every ad passed TikTok's performance bar | page video URL | 150 ads/day |
   | 2 | Meta Ad Library web UI (`media_type=video`) | script (logged out first) | start date, so days active; variant count | yt-dlp `facebook:ads` | 300 ads/day |
   | 3 | Meta `ads_archive` API | api | EU-served commercial ads only: `eu_total_reach`, delivery dates | via `ad_snapshot_url` | API limits (error 613) |
   | 4 | Foreplay Discovery API (optional, $99/mo for 100k credits; 10k free trial) | api | active status, transcripts, brand | yes | credits |
   | 5 | TikTok Commercial Content API | api (application, about 2 working days) | EU reach, first/last shown | video URL in ad details | API limits |
   | 6 | Google Ads Transparency Center (format=video) | script | first/last shown | YouTube via yt-dlp | 200/day |
   | 7 | Instagram (Reels, Explore, sponsored), X (promoted video) | script + agent, separate account | likes/views only, no performance labels | yt-dlp with cookies from the dedicated profile | 50 views/day each, then stop |

   Why this order: the ad libraries are built to show ads, and they carry the only performance
   signals available without an advertiser account. Instagram and X terms forbid automated collection
   while logged in, Meta ran automated ban waves in July 2026, and X's terms set liquidated damages
   above 1M posts a day. So those two run last, at low volume, on a separate account. Sources:
   ads.tiktok.com/help/article/top-ads, developers.facebook.com/docs/graph-api/reference/ads_archive,
   help.instagram.com/581066165581870, and the Meta v. Bright Data ruling (protects only logged-off
   scraping).

2. **Sessions.** Aside (gstack's signed-in browser) is macOS only, so on this Windows machine the
   script adapters run on gstack's browse fallback (Playwright).
   - Cookies come from a **dedicated, non-default Chrome profile**, signed in by hand once per
     platform with collection-only accounts. Since Chrome 136 the default profile cannot be driven.
   - Credentials never pass through the agent. A sign-in wall pauses the source and messages the
     owner.
3. **Explore once, then script.** A source with no script gets an agent explore task: Claude with the
   browser toolset (`browser_toolset_20260801`, or `computer_toolset_20260801` where a desktop is
   needed) learns the page flow. `/skillify` then turns that flow into a deterministic Playwright
   script under `~/.gstack/browser-skills/<source>/` with fixture tests.
   - Scheduled runs use only the scripts: about 200 ms per page and no model tokens.
   - When a script fails (selector error, or 0 candidates on two runs in a row), the source flips to
     `needs_repair` and one agent repair task runs. A human is needed only for sign-ins.
4. **Query planner** (`collect/planner.py`).
   - **Cells.** A cell is `source x category x region x recency`.
     - Categories come from a fixed taxonomy in `sources.yaml`: consumer apps, AI assistants,
       productivity and SaaS, fintech, health and fitness, DTC ecommerce, education, games (games are
       capped at 5% of the corpus).
     - Regions: US, UK, EU, IN. Recency: 7, 30 or 90 days.
   - **Budget per cell.** Thompson sampling. Each cell keeps `Beta(accepted + 1, rejected + 1)`; each
     run samples the cells and gives the page budget to the highest draws. Cells that yield accepted
     ads get more pages, and dead cells fade without being dropped.
   - **Expansion moves**, each a cell of its own:
     - advertiser expansion: an advertiser with an accepted ad above the 80th percentile gets its other
       ads queried;
     - landing-domain expansion.
5. **Prior score before download** (`collect/score.py`). Every signal is a percentile within its own
   source and month, so sources stay comparable:
   `prior = 0.40*perf + 0.30*longevity + 0.20*variants + 0.10*format_fit`
   - Weights are renormalised over the signals a source actually has.
   - `perf` is the CTR percentile or likes percentile.
   - `longevity`:
     - days active, treated as a lower bound while the ad is still running;
     - stopped US Meta ads ran a median of 51 days (shortsintel, vendor data), so the percentile is
       taken against that distribution and not used raw.
   - `variants` is `log(1 + count)` of the advertiser's near-identical creatives. Heavy iteration
     signals a winning concept; this is a heuristic, not a published result.
   - `format_fit` is 1 for 6 to 60 s at 9:16, 0.6 for other ratios.
   - Download the top-K per cell, with `K = clamp(10, 50, 0.3 * candidates)`.
6. **Fetch** (`collect/fetch.py`). Use yt-dlp with cookies from the dedicated profile (pinned to a
   tested version, 2026.08.19 or later), or the API video URL. Store
   `ads/<ad_id>/source.mp4` and `meta.json`, plus raw page JSON for provenance. `ad_id` is
   `h(source, source_ad_id)`.
7. **Dedup cascade** (`collect/dedup.py`). Cheapest first, stopping at the first match:
   1. same `(source, source_ad_id)`;
   2. file sha256;
   3. vPDQ: frame Hamming distance of 31 or less, quality above 50, at least 80% of frames matched
      (Meta ThreatExchange defaults). This catches re-uploads and re-cuts.
   4. Chromaprint on the audio, for the same voiceover under new visuals;
   5. SigLIP mean-frame cosine of 0.90 or more, plus the same advertiser or an OCR text Jaccard of 0.6
      or more. This catches new aspect ratios and new captions.

   A match joins an existing **variant group**. One group is one "ad concept": it trains once, and its
   variant count feeds `variants`. The 0.90 is a starting point and is recalibrated on the first 300
   ads by checking 30 matched pairs.
8. **Post-download gates** (`collect/gates.py`):
   - technical: DOVER technical score at the 20th percentile or above, and a short side of 720 px or
     more;
   - type: a cheap VLM pass on 8 frames labels UI-led, motion graphics, UGC talking head, live action
     or mixed. The corpus target is at least 60% UI-led or motion graphics, because HyperFrames
     rebuilds those best;
   - relevance: SigLIP plus transcript-embedding similarity to the taxonomy category centroids;
   - craft (aesthetic V2.5 over 8 frames).

   `quality = 0.5*prior + 0.2*craft + 0.2*relevance + 0.1*tech`. Accept when `quality` reaches the
   running 60th percentile of the cell. A rejected ad keeps its reason (`low_quality`, `wrong_type`,
   `off_topic`, `too_long`, `no_video`).
9. **Ledger** (`collect/ledger.py`). SQLite in `ADINTEL_ROOT/ledger.db`, WAL, with compare-and-set state
   changes. This copies the idea of PraxisMOE `engine/ledger.py`, not its code.
   - Candidate states run `discovered -> scored -> fetched -> deduped -> accepted | rejected(reason) |
     failed(reason)`.
   - A rerun resumes and never downloads a known `ad_id` again.

### 2.2 Understanding (no hand annotation)

10. `understand/run.py <ad_id>|--all` on a RunPod A40 Community pod ($0.35/h), or on a local GPU if
    there is one. Steps per ad, with estimated wall clock for a 30 s ad:
    1. ffmpeg 540p proxy, about 2 s;
    2. htdemucs stems, 3 to 5 s;
    3. Parakeet TDT 0.6B v2 word timestamps (English; CC-BY-4.0) on the vocal stem. WhisperX turbo
       for other languages. Under 1 to 6 s;
    4. beat_this beats and downbeats on the music stem, about 1 s;
    5. AutoShot or TransNetV2 boundaries plus gradual spans, then transition type from measured rules
       inside each span, 3 to 5 s:
       - fade: frame brightness goes to black or white;
       - crossfade: each frame is a linear blend of the frames on either side;
       - wipe or slide: a moving straight edge, or uniform partial flow;
       - zoom: flow spreading out from a centre;
       - whip: very large uniform flow plus blur;
       - mask reveal: a growing region that matches the next shot.
    6. PP-OCRv5 at 4 fps, then linking each text across frames by box IoU plus string similarity into
       text tracks with on and off times, 8 to 15 s;
    7. typography per text track:
       - size as a share of frame height;
       - case from the OCR string;
       - colour by k-means on the text mask;
       - weight from stroke width over x-height;
       - family as top-5 Google Fonts from `storia/font-classify-onnx` plus a coarse class.

       VLMs score only 15 to 30% on naming fonts (FRB, COLM 2025), so they are not asked. 1 to 2 s.
    8. motion: SEA-RAFT flow on the proxy at 15 fps for camera moves (pan, tilt, zoom, whip), and
       CoTracker3 on text and element boxes for entrances and exits. Easing is fitted by least squares
       to linear, power2/3/4 in/out/inOut, expo, back (with overshoot), elastic and spring curves,
       with duration, overshoot and stagger recorded. 15 to 25 s.
    9. judgment fields: Qwen3-VL-8B through vLLM, shot by shot at 4 to 8 fps, given all the measured
       JSON as context. It returns the hook (type and mechanism), story structure (problem-agitate-solve,
       demo, testimonial, before/after, listicle, UGC reaction), CTA, visual hierarchy per beat,
       technique names, and a plain motion description. 30 to 60 s.
       - The alternative is Gemini 3.8 Flash Batch at about $0.01 per ad, subject to Google's terms
         on training with its outputs.
    10. derived arithmetic:
        - cuts per second and words per second;
        - beat-sync rate: the share of cuts and text entrances within 2 frames of a beat;
        - hook timing;
        - time to first product shot.

    Total is about 1.5 to 2.5 minutes per ad on one A40, so roughly 100 GPU hours for 3,000 ads.
11. **Calibration with our own ground truth** (`understand/calibrate.py`). Render 200 to 400 short
    clips with HyperFrames, where every label is known because we wrote it: registry transitions, GSAP
    eases, Google Fonts at known sizes and weights, text timings, camera moves, at 9:16 and 1:1, with
    grain and recompression added. Run the analyzer on them and score each field. A field enters
    training data only if it meets its bar:

    | Field | Bar |
    |---|---|
    | Cut time | within 2 frames, recall at least 95% |
    | Transition type | at least 80% accuracy |
    | OCR text | CER at most 5% |
    | Text on/off times | within 3 frames, at least 90% |
    | Size bucket | at least 90% |
    | Weight bucket | at least 80% |
    | Font class | at least 85% |
    | Easing family | at least 70% |
    | Camera move | at least 80% |

    A field below its bar is coarsened (for example easing family becomes "snappy vs smooth") or
    dropped. The judgment fields cannot be calibrated this way; a judge-agreement check covers them in
    E2. This replaces hand annotation.

### 2.3 Training data

12. **TechniqueCard** (`dataset/abstract.py`). From each AdAnalysis:
    - Strip the brand, product names, logos and every copy string into slots (`{PRODUCT}`, `{BENEFIT_1}`,
      `{HEADLINE_1}`).
    - Keep the technique concrete: beat list with durations, roles (hook, problem, demo, proof, CTA),
      words-per-beat budget, type scale, weight and case, palette roles (not hex values), transitions,
      easings, camera moves, pacing, beat sync, hook mechanism.
13. **Product pool** (`dataset/products.py`). Read about 500 real product sites (Product Hunt launches,
    app store top charts, SaaS directories) with the same reader that `campaign/` uses (step 18). The
    output is ProductBriefs, so training inputs look exactly like production inputs. Aura is held out
    of training and kept as an eval product.
14. **Pairs** (`dataset/pairs.py`):
    - **Type A, technique transfer (about 80% of rows).** For each TechniqueCard T, pick k=3 products P
      whose category and objective are compatible.
      - The teacher writes `ProductionPrompt(T, P, objective, platform, length)` in the fixed format
        below.
      - The training row is `input = ProductBrief(P) + objective + platform + length`,
        `output = ProductionPrompt`.
      - The model never sees T. It has to learn to choose a fitting technique.
    - **Type B, backtranslation (about 20%, capped).** The teacher writes the brief that a ProductionPrompt
      describing ad A would answer (Humpback-style), with A's product replaced by an invented-safe slot
      description. This teaches mapping a brief to a structure on real distributions.
    - **ProductionPrompt format.** It follows HyperFrames' own prompt outline (`docs/prompting/overview.mdx`)
      with a few extras:
      - sections: route, spec (every adjective turned into a number), banned list, assets needed (real
        screens, logo, fonts from `capture`), music (BPM, mood, licence note);
      - a beat table: start, end, role, on-screen copy, type spec, layout, motion with easing,
        transition out, VO line, SFX;
      - end card;
      - safe zones per platform.
    - **Teacher.** This is a decision for you at approval:
      1. Claude Sonnet 5.5 batch;
      2. Opus 5.5 batch;
      3. open Qwen3.8-27B on a RunPod H100. No terms question, lower quality.

      Anthropic's Commercial Terms D.4 (training a competing model on Claude output needs written
      approval) is the same open question as in PraxisMOE, so settle it before a large batch.
15. **Filters** (`dataset/filters.py`). Every row must pass, and every drop is counted with its reason:
    - the verifier (step 20);
    - an 8-gram and MinHash (Jaccard above 0.5) overlap check against the source ad's transcript and OCR
      text, so no verbatim copy (`memorization_overlap`);
    - MinHash dedup at 0.8 across all outputs;
    - per-advertiser cap of 5 variant groups;
    - per technique cluster cap of 2% of rows;
    - slop check with the pairwise judge against human-made reference prompts.
16. **Preference pairs** (`dataset/preference.py`). Rejected samples are built automatically:
    - structural corruptions: shuffled beats, flat pacing, beats too long to read, missing CTA, hook
      after 3 s, durations that don't sum;
    - SFT-model outputs that fail the verifier;
    - the weaker of two teacher drafts under the pairwise judge.

    Target about 1,500 DPO pairs.

### 2.4 Fine-tuning

17. `train/` on RunPod:
    - **Trainer.** Unsloth 2026.12 on TRL 1.19 (SFT, then DPO), LoRA rank 16 to 32, 2 to 3 epochs,
      goldfish loss (k=4) against verbatim memorization.
    - **Small arm.** Gemma-4-12B-it on an A40 (bf16 LoRA at 4k to 8k tokens fits in 48 GB), compared
      against Qwen3.5-9B.
    - **Large arm**, only if the small one passes E3. Qwen3.8-27B (best open model at 32B or under on
      EQ-Bench Creative Writing v3, Elo 1670) with QLoRA on an H100.
    - **Spend guard.** `runpod/budget.py` and `pod_guard.py` are copied from PraxisMOE and adapted, not
      imported.
    - **Smoke gates before any full run:** overfit 64 rows; LoRA B weights moved (the PraxisMOE `lora_B`
      lesson); a 100-step timing run to replace the FLOP-based time estimates.
    - **Serving.** vLLM with the LoRA on a RunPod pod or serverless 4090, or a GGUF in Ollama on this
      machine.

### 2.5 Campaign generation

18. `adintel.py campaign --url <u> --objective <installs|signups|awareness|launch|retarget> --platform <reels|tiktok|shorts|youtube|x> --length <s> [--audience "..."]`
    1. `npx hyperframes@0.9.77 capture <url> -o campaigns/<slug>/capture --skip-vision` writes
       `extracted/tokens.json`, `design-styles.json`, fonts, SVGs and screenshots (confirmed in
       `packages/cli/src/capture/coreExtractionPhase.ts`).
    2. Crawl4AI (Apache-2.0, self-hosted) reads up to 12 same-domain pages: features, pricing, about,
       FAQ, app store links.
    3. ProductBrief extraction. A model call returns, with a schema:
       - features, each with `source_url` and an exact supporting quote;
       - audience guesses, marked as inferred;
       - brand tokens;
       - tone, proof points (only quoted ones), the real screens available.
19. The fine-tuned model writes the ProductionPrompt from `ProductBrief + objective + platform + length`.
    Before fine-tuning exists, the same command runs with a frontier model, so the command works from
    week 1 and serves as the baseline.
20. **Verifier** (`campaign/verify.py`). Structural checks plus a model judge, with no regex over model
    text (the repo invariant):
    - beat times start at 0, are contiguous, and sum to `--length` within 0.1 s;
    - the hook is at or before 1.5 s;
    - words per beat stay under the reading budget (about 3 words per second on screen);
    - type sizes are at least 28 px at 1080 width, and the safe zones match `studio.json`;
    - every referenced asset exists in `capture/`;
    - every product claim maps to a ProductBrief fact, checked by a model judge that returns the
      unsupported lines.

    A failure is rewritten once with the reasons, then reported. Output: `campaigns/<slug>/PROMPT.md`,
    `brief.json`, `capture/`. You paste PROMPT.md into Claude Code or Codex inside a HyperFrames project
    (or `video-studio/` for Aura).

### 2.6 Evaluation

21. `eval/`:
    - **E0 extractor calibration.** The step 11 table, rerun on every analyzer change.
    - **E1 prompt validity.** Verifier pass rate on 100 held-out products. Free.
    - **E2 pairwise text judge.** Opus 5.5, judging both orders, ties on split verdicts, length-controlled.
      Calibrated once against 50 of your blind picks, and trusted only at 80% agreement or more.
    - **E3 end to end, the real test.**
      - 20 held-out products, including Aura, in 4 arms:
        1. base model;
        2. fine-tuned model;
        3. Opus 5.5 writing the prompt directly;
        4. Opus 5.5 with the 5 nearest TechniqueCards retrieved, a no-training baseline that could make
           fine-tuning unnecessary.
      - Each prompt goes to Claude Code with the HyperFrames skills, then `hyperframes check --json` and
        a render.
      - Scoring:
        - check pass rate;
        - a Gemini 3.8 Flash pairwise video judge on HeyGen Code2Video's five axes (engagement,
          prompt intent, composition, temporal, craft), about $0.015 per comparison;
        - your blind picks on 10 pairs.
    - **Memorization gate.** Extraction test (training brief plus the first 50 output tokens leads to an
      exact 50-token continuation in under 1% of cases), and the nearest-training-output Jaccard stays
      under 0.5 for 99% of outputs.

## 3. Latency and storage budget

This is an offline batch pipeline. No live user turn is involved, so latency here means wall clock per unit.

| Stage | Budget | Measured or "unmeasured" | Reads | Writes | Cache |
|---|---|---|---|---|---|
| Collect: script page | 1 to 3 s per page plus polite delay (4 to 10 s, per-source cap) | unmeasured | page | ledger rows | none |
| Collect: fetch + dedup | about 10 s per ad | unmeasured | video URL | `ads/<id>/` about 8 to 15 MB | vPDQ and SigLIP index |
| Understand | 1.5 to 2.5 min per 30 s ad on A40 | unmeasured (research estimate) | source.mp4 | `analysis/<id>.json` about 50 KB, stems deleted after the run | model weights on network volume |
| Teacher pairs | batch, under 24 h per batch | unmeasured | cards, briefs | `pairs/*.jsonl` | prompt cache on the shared system prompt |
| Train | 8B-12B SFT about 8 h on A40 | estimate | pairs | adapter about 100 to 300 MB | none |
| Campaign | under 3 min (capture about 60 s, crawl about 30 s, model about 40 s, verify about 20 s) | unmeasured | site | `campaigns/<slug>/` about 20 to 80 MB | none |

Storage: 3,000 ads take 30 to 45 GB of source video plus about 150 MB of analysis JSON, local, outside
OneDrive and git. A RunPod network volume of 150 GB costs about $10.50 a month while training runs.

User-perceived total before vs after: a handmade ad takes days today (unmeasured; start logging hours in
`video.json`). After: about 3 minutes to PROMPT.md, plus your agent's build time.

## 4. Resilience matrix

Every call is Resilient (background or offline). No FastFail path exists in this repo.

| Call | Profile | Timeout | Retries | Fallback chain | Cancellation | Failure copy |
|---|---|---|---|---|---|---|
| Script adapter page | Resilient | 30 s nav, 15 s selector | 1 on timeout or 5xx; 0 on challenge pages | none; source goes `needs_repair` or `paused_signin` | Ctrl+C; ledger leases expire | "source <id> paused: sign-in wall at <url>" to stdout and `runs.jsonl` |
| Agent explore or repair | Resilient | 40 steps max, stops on no progress | 0 (a repair is one task) | human | Ctrl+C | step log path + last screenshot |
| Meta / TikTok API | Resilient | 30 s | 2, backoff + jitter, 429/5xx only, honour Retry-After | Foreplay if configured | run cancel | HTTP status + body excerpt |
| yt-dlp fetch | Resilient | 120 s | 1 | API video URL | run cancel | yt-dlp error line, `failed:fetch_<reason>` |
| GPU analyzer steps | Resilient | per step 5 min | 0 for deterministic errors, 1 for OOM at lower fps | VLM step: Gemini batch if selected | pod guard terminates at cap | step name + exception, ad marked `failed:<step>` |
| Teacher batch | Resilient | batch API 24 h | resubmit failed items once | open teacher | batch cancel | per-item error type |
| Training | Resilient | budget guard cap | 0 (rerun is a new job) | none | `budget.py stop-now` | guard log + final_report |
| Campaign capture / crawl | Resilient | capture 120 s, crawl 60 s | 1 | crawl-only if capture fails (no tokens, marked) | Ctrl+C | which step failed and why |
| Campaign model call | Resilient | 120 s | 1 on 5xx | frontier model if the local model is down (logged hop) | Ctrl+C | verifier reasons |

## 5. Non-obvious edge cases

1. **A still-running ad has no stop date.** Treating "running" as the longest-lived would push every new
   ad to the top. So days active is a right-censored lower bound and gets a percentile only against ads
   that were already older at their first sighting. This costs one extra ledger read per candidate.
2. **The same concept appears on TikTok and Meta with different captions and ratios.** vPDQ misses it
   (different crop), and Chromaprint catches it only if the audio is unchanged. The SigLIP step plus the
   advertiser or OCR-overlap condition groups them. Without that condition, two different apps using the
   same stock UGC creator could merge wrongly. That is why the threshold is checked on 30 matched pairs
   from the first 300 ads before the cascade is trusted.
3. **The "no verbatim copy" filter and kinetic-type ads.** In kinetic-type ads the copy *is* the
   technique. Removing it loses the words-per-beat rhythm, so the TechniqueCard keeps the copy's shape
   (word counts, line breaks, emphasis position, case) while the words are slotted out. The teacher writes
   new words to that shape.

## 6. Cross-repo impact

- **Aura repos:** none touched. For Aura campaigns, the product facts come from `src/lib/product.ts`
  (desktop) and from the mobile repo through the existing video-studio rule (real captures only). These
  are reads only.
- **PraxisMOE:** read only. The RunPod budget guard and the ledger pattern are copied, not imported.
- **Contracts:** none. Deploy order: none (local tooling; nothing deploys to Vercel; `ad-intel/` is
  added to `.vercelignore`).
- **New repo docs:**
  - `.context/1-docs/ARCH-ad-intel.md`;
  - a CLAUDE.md router line;
  - an `architecture-invariants.md` entry for the collection rules (separate account, no captcha
    solving or stealth, corpus outside git).

## 7. UI (if any)

None. CLI and files only. A review page for the 10 blind picks per E3 round reuses the PraxisMOE
review-page pattern (local HTML, no server).

## 8. Verification plan

- Existing suites from `.claude/rules/project-workflow.md`: `studio.py check` only if `video-studio/` is
  touched (it is not). The Next.js suites don't apply.
- New, at build time: fixture-replay tests for each skillified script (gstack generates them), unit tests
  for scoring, dedup thresholds and the verifier on recorded fixtures, and E0 on the synthetic clips.
- Paid or long steps run only after you approve them: RunPod pods, teacher batches, E3 builds.

## 9. The five lines

1. **Pain + evidence.** Every ad is hand-built: 3 videos from 2026-11-21 to 2026-12-08, each with a
   hand-written beat table. Hours per video are not recorded, so the first build step adds `hours` to each
   `video.json` and to every campaign run. No other evidence exists yet.
2. **Smallest test.** Phase P0 below: collect 300 accepted ads from the two best sources and run
   `campaign` with a frontier model plus retrieved TechniqueCards on 10 products, before any training.
3. **Kill metric (proposed, check 2027-02-28).** On E3:
   - The fine-tuned model must win at least 60% of blind picks against the base model.
   - It must reach at least 45% against Opus 5.5 with retrieval.
   - It must pass the memorization gate.

   If it misses, delete `train/` and keep collection, analysis and retrieval as the product. Separately,
   at the P0 gate (2026-12-23), if retrieval does not beat plain Opus in at least 6 of 10 picks, stop
   collecting past 300 ads.
4. **Undo cost.** Delete `ad-intel/`, the router line and the invariant entry, plus
   `C:\Users\varun\aura-ad-corpus\`. No app, schema or deploy change. Not releasing the weights keeps this
   reversible, and the ad-rights question makes a public release a no.
5. **Outcome counters.** All in `ADINTEL_ROOT/runs.jsonl`, plus `adintel.py status`:
   - **collection,** per source and cell: `pages`, `discovered`, `scored`, `fetched`, `duplicate:<layer>`,
     `accepted`, `rejected:<reason>`, `failed:<reason>`, `paused:<reason>`, `repair_runs`;
   - **understanding,** per field: `extracted`, `failed:<step>`, calibration accuracy;
   - **dataset:** `rows_written`, `dropped:<filter>`;
   - **campaign:** `runs`, `verified`, `rewritten`, `rejected:<check>`;
   - **E3,** per arm: `built`, `check_failed:<rule>`, `rendered`, `picked`, `rejected:<reason>`.

## 10. Phases with dates and gates

| Phase | Dates | Delivers | Gate |
|---|---|---|---|
| P0 collect + baseline | 2026-12-09 to 12-23 | sources.yaml, TikTok Top Ads + Meta Ad Library scripts, planner, dedup, gates, 300 accepted ads, campaign command on a frontier model with retrieval | 300 accepted; dedup threshold checked on 30 pairs; retrieval beats plain Opus in at least 6 of 10 blind picks |
| P1 understand | 12-24 to 2027-01-10 | analyzer, 300 synthetic calibration clips, E0 table | each field meets its bar or is coarsened |
| P2 scale + data | 01-11 to 01-31 | 3,000 ads, product pool of 500, about 6,000 SFT rows, 1,500 DPO pairs | filters' drop rates recorded; memorization overlap under 1% |
| P3 train | 02-01 to 02-14 | 12B SFT + DPO, 9B comparison | smoke gates; E1 at least 95% |
| P4 eval | 02-15 to 02-28 | E2 calibration, E3 four arms | kill metric (section 9) |

Overlap note: PraxisMOE's E1 check (2027-01-15) and voice kill metric (2027-02-15) fall inside P1 to P4.
RunPod spend here gets its own budget line, separate from PraxisMOE's.

## 11. Cost estimate (USD; estimates unless marked as a list price)

| Item | Assumption | Cost |
|---|---|---|
| Collection | local browser, yt-dlp, free API tiers | $0 (Foreplay optional $99/mo list) |
| Agent explore and repair | about 10 tasks x 40 steps x about 6k tokens on Sonnet 5.5 ($2 in / $10 out, list) | about $5 to $10 |
| Understanding 3,000 ads | about 100 h A40 Community at $0.35/h (list) + volume | about $35 to $50 |
| Calibration clips | local HyperFrames renders | $0 |
| Product pool reading | Crawl4AI self-hosted, capture `--skip-vision` | $0 |
| ProductBrief extraction | 500 x about 20k in, 2k out, Sonnet 5.5 batch ($1 / $5, list) | about $15 |
| Teacher ProductionPrompts | 6,000 x about 8k in, 3k out. Sonnet 5.5 batch: 48M x $1 + 18M x $5 | about $140 (Opus 5.5 batch about $280; open Qwen3.8-27B on H100 about $15) |
| Backtranslated briefs + DPO drafts | about 4,500 calls, small | about $25 |
| Training | 12B LoRA SFT + DPO on A40, x3 for sweeps | about $15 to $50 |
| Large arm (only if P3 passes) | 27B QLoRA on H100 SXM $2.69/h (list) | about $15 to $45 |
| E2 judge | 1,000 pairwise judgments both orders, Opus 5.5 batch | about $20 |
| E3 builds | 80 agent builds; on your Claude Code subscription, or about $2 to $4 each via API | $0 to $320 |
| E3 video judge | 120 comparisons x about $0.015 | about $2 |
| **Total** | | **about $300 to $600 on the Sonnet-teacher path; about $150 with an open teacher and subscription builds** |

Per campaign after training: under $0.02 with the fine-tuned model on serverless, or about $0.10 to $0.30
with a frontier model for the reading and verify calls.

## 12. Acceptance criteria

- [ ] P0: 300 accepted ads with ledger, variant groups and counters; no source automated on a main account.
- [ ] `campaign --url` produces a verified PROMPT.md for 10 products; one is built and rendered by you in
      Claude Code as the observed end-to-end proof.
- [ ] E0 table recorded; every field used in training meets its bar.
- [ ] Every MUST NOT row in section 0 verified with a recorded case.
- [ ] Memorization gate passed before any E3 claim.
- [ ] E3 run, kill metric read and the keep or delete decision written here.
- [ ] ARCH-ad-intel.md, router line and invariant entry written.
- [ ] `tej-core:evaluator` PASSED.

## 13. Decisions needed at approval

1. Teacher: Sonnet 5.5, Opus 5.5 or open Qwen3.8-27B, and the Anthropic D.4 question.
2. Instagram and X: keep them as rank-7 sources on a separate account, or drop them and use the ad
   libraries only.
3. VLM for judgment fields: Qwen3-VL-8B on the pod (no terms question) or Gemini Flash batch (cheaper, a
   terms check is needed).
4. Kill metric numbers and dates in sections 9 and 10.
