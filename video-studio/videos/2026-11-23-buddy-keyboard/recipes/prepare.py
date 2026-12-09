"""Build this video's screen assets from the raw phone captures.

capture/  (raw, straight off the Pixel over adb, Buddy Keyboard on Aura 2.22.0)   ->   assets/screens/
  note-proofread-professional.mp4  typing sped up 4x, waits cut          proofread.mp4, professional.mp4
  web-ask-explain.mp4              waits cut, third-party rows of        web_explain.mp4
                                   Chrome's text menu blurred
  note-translate.mp4               typing sped up 4x, waits cut          translate.mp4

Run through the studio CLI:  python video-studio/tools/studio.py prepare 2026-11-23-buddy-keyboard
Every edit here is listed in this video's README "Pixel edits" table. Keep the two in sync.
No text is redrawn: every word on screen is what the keyboard and the model really produced.
"""
import shutil
import subprocess
import sys
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
CAP = VIDEO / "capture"
DST = VIDEO / "assets" / "screens"
FFMPEG = shutil.which("ffmpeg") or sys.exit("ffmpeg is not on PATH (winget install ffmpeg)")

# Chrome's "more" text-selection menu lists other assistants above and below "Ask Aura".
# These rows are blurred in every frame where the menu shows (capture pixels, 1080x2404).
MENU_BLUR = [(385, 1118, 505, 300), (385, 1528, 505, 135)]


def cut(src, out, segments):
    """segments: (start_s, end_s, speed, blur_menu). Each piece is trimmed on exact timestamps,
    re-timed, resampled to 30 fps, then all pieces are joined in order."""
    parts = []
    for i, (a, b, speed, blur) in enumerate(segments):
        chain = f"[0:v]trim=start={a}:end={b},setpts=(PTS-STARTPTS)/{speed},fps=30"
        if blur:
            chain += f"[s{i}];[s{i}]split=3[b{i}][c{i}][d{i}];"
            (x1, y1, w1, h1), (x2, y2, w2, h2) = MENU_BLUR
            chain += (f"[c{i}]crop={w1}:{h1}:{x1}:{y1},boxblur=18:3[u{i}];"
                      f"[d{i}]crop={w2}:{h2}:{x2}:{y2},boxblur=18:3[l{i}];"
                      f"[b{i}][u{i}]overlay={x1}:{y1}[m{i}];[m{i}][l{i}]overlay={x2}:{y2}")
        chain += f",format=yuv420p[p{i}]"
        parts.append(chain)
    joined = "".join(f"[p{i}]" for i in range(len(segments)))
    dur = sum((b - a) / s for a, b, s, _ in segments)
    # screenrecord is variable frame rate, so trimmed pieces can come up a few frames short;
    # hold the last real frame so the clip is exactly as long as its scene slot
    graph = (";".join(parts) + f";{joined}concat=n={len(segments)}:v=1:a=0,"
             f"tpad=stop_mode=clone:stop_duration=1[out]")
    subprocess.run([FFMPEG, "-v", "error", "-i", str(src), "-filter_complex", graph, "-map", "[out]",
                    "-t", f"{dur:.3f}", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-an", "-y", str(out)], check=True)
    print(f"{out.name}: {dur:.2f} s from {len(segments)} piece(s)")


if __name__ == "__main__":
    DST.mkdir(parents=True, exist_ok=True)
    note = CAP / "note-proofread-professional.mp4"
    cut(note, DST / "proofread.mp4", [
        (1.6, 15.6, 4.0, False),   # real key taps on the Buddy keys, 4x
        (16.6, 18.7, 1.5, False),  # toolbar, sparkle, Writing Tools opens
        (20.3, 23.6, 1.0, False),  # Proofread: drafting, then the fixed text
        (36.0, 37.2, 1.0, False),  # Use this: the note is replaced in place
    ])
    cut(note, DST / "professional.mp4", [
        (38.6, 39.5, 1.0, False),  # Writing Tools reopens
        (43.6, 47.2, 1.0, False),  # Professional: drafting, then the rewrite
        (56.7, 58.0, 1.0, False),  # Use this
    ])
    cut(CAP / "web-ask-explain.mp4", DST / "web_explain.mp4", [
        (22.6, 24.6, 1.0, False),  # long-press a word in a Wikipedia contract-law article
        (45.2, 46.6, 1.0, False),  # drag the handle to the end of the sentence
        (67.9, 69.2, 1.0, True),   # text menu: Ask Aura (other assistants blurred)
        (69.5, 70.4, 1.0, False),  # the Ask Aura sheet opens (starts after the menu has faded out at 69.46)
        (71.3, 76.2, 1.0, False),  # Explain: reading, then the plain-English answer
    ])
    cut(CAP / "note-translate.mp4", DST / "translate.mp4", [
        (1.4, 9.6, 4.0, False),    # typing, 4x
        (10.6, 12.8, 1.5, False),  # toolbar, Writing Tools
        (22.5, 23.8, 1.0, False),  # Translate: pick a language
        (32.4, 36.8, 1.0, False),  # French: drafting, then the translation
        (47.2, 48.6, 1.0, False),  # Use this
    ])
    print(f"assets written to {DST}")
