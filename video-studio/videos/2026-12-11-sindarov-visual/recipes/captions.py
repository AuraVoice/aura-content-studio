"""Caption groups from assets/voice/words.json (HyperFrames transcribe of the slowed voice.mp3, film
time, converted here to story.html's authored time by voice_tempo).

Writes recipes/captions.json, [start, end, [[word, spoken at], ...], emphasized word index] per
group, and the same array into the `const CAPS = ...;` line of compositions/story.html, which shows
each word at the moment it is spoken.
The transcriber misspells the names and splits some numbers; FIX maps its words to what the
voice says (recipes/script.json). Groups break at a sentence end, at a comma after 3 or more words,
after MAX_WORDS (5) words, or at a gap over 0.6 s. A group that would show for less than PER_WORD
seconds a word is merged into the next one, up to 7 words, but never across a sentence end.
Questions keep "?"; a group that ends a sentence (".") on a punch word (EXCLAIM) ends in "!".
Run: python recipes/captions.py
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
words = json.loads((HERE / "assets/voice/words.json").read_text(encoding="utf-8"))
words = words.get("words", words) if isinstance(words, dict) else words
# words.json is a transcript of the slowed mix (film time); story.html is authored in v3 time and
# played at voice_tempo, so convert film time back to authored time
TEMPO = json.loads((HERE / "recipes/timing.json").read_text(encoding="utf-8")).get("voice_tempo", 1.0)
words = [{**w, "start": w["start"] * TEMPO, "end": w["end"] * TEMPO} for w in words]

FIX = {"Javakir": "Javokhir", "Cinderov": "Sindarov", "Cinderov.": "Sindarov.", "Cinderov,": "Sindarov,",
       "point-and-a-half": "1½ points", "seven-and-a-half": "7½", "five-and-a-half.": "5½.",
       "candidates": "Candidates", "back-to-back.": "back to back.",
       "6-2,": "6 too,", "7.5": "7½", "5.5.": "5½."}
EMPH = re.compile(r"\d|\$|^(Sindarov|Gukesh|Javokhir|Uzbekistan|Cyprus|World|Candidates|champion|knockout|youngest|draws|first|birthday|spare)\W*$")

# "28, 31." is one number said in two parts
toks = []
for w in words:
    t = FIX.get(w["text"], w["text"])
    if toks and toks[-1][0] == "28," and t == "31.":
        toks[-1] = ["2831.", toks[-1][1], w["end"]]
        continue
    toks.append([t, w["start"], w["end"]])

END = 85.0          # authored length (story.html END); the film is END / voice_tempo
MAX_WORDS = 5       # one or two short lines
PER_WORD = 0.37     # the HyperFrames check reads a line at about 0.35 s a word

groups, cur = [], []
for t, s, e in toks:
    if cur and (s - cur[-1][2] > 0.6 or len(cur) == MAX_WORDS):
        groups.append(cur); cur = []
    cur.append((t, s, e))
    if re.search(r"[.?]$", t) or (re.search(r",$", t) and len(cur) >= 3):
        groups.append(cur); cur = []
if cur:
    groups.append(cur)

# merge a group that would show too briefly into the next one, while the result stays short
i = 0
while i < len(groups) - 1:
    g, nxt = groups[i], groups[i + 1]
    shown = nxt[0][1] - g[0][1]
    ends_sentence = re.search(r"[.?]$", g[-1][0])
    if not ends_sentence and shown < PER_WORD * len(g) + 0.1 and len(g) + len(nxt) <= MAX_WORDS + 2:
        groups[i] = g + nxt
        del groups[i + 1]
    else:
        i += 1

# punch lines end in "!" (owner, 2026-12-11: captions with exclamations); questions keep "?"
EXCLAIM = {"champion", "out", "ever", "none", "$200,000", "back to back", "spare", "2831", "birthday"}

out = []
for k, g in enumerate(groups):
    text = [t.rstrip(",.?") for t, _, _ in g]
    last_raw = g[-1][0]
    if last_raw.endswith("?"):
        text[-1] += "?"
    elif text[-1].lower() in EXCLAIM and last_raw.endswith("."):
        text[-1] += "!"
    emph = next((j for j, t in enumerate(text) if EMPH.search(t)), -1)
    # hold until the next group starts; after a long pause, 0.8 s past the last word; the last line holds to the end
    if k + 1 < len(groups):
        nxt = groups[k + 1][0][1]
        end = nxt if nxt - g[-1][2] <= 1.0 else g[-1][2] + 0.8
    else:
        end = END
    # each word appears when it is spoken, so the caption never runs ahead of the voice
    words_at = [[w, round(s, 2)] for w, (_, s, _) in zip(text, g)]
    out.append([round(g[0][1], 2), round(end, 2), words_at, emph])
js = json.dumps(out, ensure_ascii=False)
(HERE / "recipes/captions.json").write_text(js, encoding="utf-8")
story = HERE / "compositions/story.html"
src = story.read_text(encoding="utf-8")
new, n = re.subn(r"const CAPS = .*?;\n", lambda _: f"const CAPS = {js};\n", src, count=1)
if n != 1:
    raise SystemExit("captions: no `const CAPS = ...;` line in compositions/story.html")
story.write_text(new, encoding="utf-8")
print(f"captions: {len(out)} groups -> recipes/captions.json and story.html CAPS")
