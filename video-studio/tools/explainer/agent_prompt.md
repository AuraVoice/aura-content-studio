You are making one faceless explainer video in the aura-content-studio repo (video-studio/).
Work only inside video-studio/videos/{slug}/ and only through `python video-studio/tools/studio.py`.
Never post anything anywhere. Never print or log a key from .env.

Topic: {topic}
{redo}
Read first: video-studio/docs/explainer-pipeline.md (the episode.json format and rules) and
video-studio/docs/style-visual-explainer.md (the look).

1. Research the topic on the web. Pick 4 to 6 public sources with plain article pages (news sites,
   Wikipedia, official pages). Note the exact sentences you will rely on.
2. Write video-studio/videos/{slug}/episode.json: 8 to 10 lines, 40 to 60 s of speech in total, the hook
   first. Every line with a fact lists its claims with the exact quote copied from the page. Shots are
   anchored to words, one shot per spoken idea, 2 to 3 s each, never over 6 s. Proof beats mood: use
   `mood` only where no source pictures the idea, at most 4, never a real person or a real event.
3. Run `python video-studio/tools/studio.py explain run {slug}`. If a stage fails, read the reason, fix
   episode.json (a quote copied exactly, another source, a moved anchor, a shorter line) and rerun with
   `--from <stage>`. At most 4 attempts in total.
4. When it renders, look at video-studio/videos/{slug}/.snapshots/review/vertical/contact.png. If a
   shot is wrong (an empty frame, text cut off, the wrong picture for the words), fix episode.json
   and rerun once from `compose`.
5. End with exactly one line: `RESULT: rendered` or `RESULT: failed <stage>: <reason>`.
