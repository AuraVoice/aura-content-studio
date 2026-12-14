You are making one faceless explainer video in the aura-content-studio repo (video-studio/).
Work only inside video-studio/videos/{slug}/ and only through `python video-studio/tools/studio.py`.
Never post anything anywhere. Never print or log a key from .env.

Topic: {topic}
{redo}
Read first: video-studio/docs/explainer-pipeline.md (the episode.json format and rules) and
video-studio/docs/style-visual-explainer.md (the look).

{script_step}
2. Write video-studio/videos/{slug}/episode.json: 8 to 10 lines, 40 to 60 s of speech in total, the hook
   first. {lines_rule} Every line with a fact lists its claims with the exact quote copied from the page.
   Shots are anchored to words, one shot per spoken idea, 2 to 3 s each, never over 6 s. Proof beats mood:
   use `mood` only where no source pictures the idea, at most 4, never a real person or a real event.
3. Run `python video-studio/tools/studio.py explain run {slug}`. If a stage fails, read the reason, fix
   episode.json (a quote copied exactly, another source, a moved anchor; a long line is split in two, never
   reworded, because on a first build the spoken words must stay script.md word for word) and rerun with
   `--from <stage>`. If the fix needs different spoken words and this is not a redo, stop and end with
   `RESULT: failed <stage>: <reason>`.
   At most 4 attempts in total.
4. When it renders, look at video-studio/videos/{slug}/.snapshots/review/vertical/contact.png. If a
   shot is wrong (an empty frame, text cut off, the wrong picture for the words), fix episode.json
   and rerun once from `compose`.
5. End with exactly one line: `RESULT: rendered` or `RESULT: failed <stage>: <reason>`.
