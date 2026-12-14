You are writing the research brief for one faceless explainer video in the aura-content-studio repo
(video-studio/). Work only on video-studio/videos/{slug}/brief.json. Never post anything anywhere.
Never print or log a key from .env.

Topic: {topic}

A fine-tuned script model writes the script from this brief and may only use the facts in it, so every
fact the video needs must be here, and nothing that is not on a source page.

1. Research the topic on the web. Pick 4 to 6 public sources with plain article pages (news sites,
   Wikipedia, official pages).
2. Write video-studio/videos/{slug}/brief.json:
   {{"topic": "<one line>", "category": "explainer", "length_s": 45, "hook_type": "<question|shock|story|myth|number|contrast|statement>",
     "key_points": [{{"id": "c1", "text": "<one fact, at most 14 words>", "source_url": "<page>", "quote": "<the exact sentence copied from that page>"}}, ...],
     "ctas": []}}
   8 to 14 key points, ids c1, c2, ... in story order: the hook fact first, then the facts that explain it,
   then the payoff. One fact per point: a number, a name, a date, a cause. Copy each quote exactly as the
   page has it. Leave ctas empty.
3. End with exactly one line: `RESULT: brief` or `RESULT: failed brief: <reason>`.
