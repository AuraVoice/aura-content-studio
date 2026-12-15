"""Music bed: an excerpt of song_570.mp3 from the Aura ad kit (owner's pick, 2026-12-14), cut to the film.

The song's lift at 116.15 s lands on "It does the busywork." at 3.0 s (frame 90), so the excerpt starts at 113.15 s
and runs the film's 43 s, with a short fade in and a 2 s fade out over the end card. Loudness -14 LUFS.
License: UNVERIFIED (same track as 2026-11-21-play-store-launch); do not publish until the owner confirms it.
Music is never committed (video-studio README); this recipe rebuilds assets/music/bed.mp3.
"""
import shutil
import subprocess
import sys
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
SRC = VIDEO.parent / "2026-11-21-play-store-launch" / "assets" / "music" / "song-570.mp3"
OUT = VIDEO / "assets" / "music" / "bed.mp3"
START = 113.15   # song time that plays at film 0.0 s; its lift at 116.15 s lands at 3.0 s
LENGTH = 43.0    # film length (video.json duration_s)
FADE_OUT = 2.0


def main():
    if not SRC.exists():
        sys.exit(f"missing {SRC}: the ad-kit song is local only (music is never committed)")
    ffmpeg = shutil.which("ffmpeg") or sys.exit("ffmpeg is not on PATH")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    af = (f"afade=t=in:st=0:d=0.3,afade=t=out:st={LENGTH - FADE_OUT}:d={FADE_OUT},"
          "loudnorm=I=-14:TP=-1.5:LRA=9")
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-ss", str(START), "-t", str(LENGTH), "-i", str(SRC),
                    "-af", af, "-ar", "48000", "-c:a", "libmp3lame", "-b:a", "256k", str(OUT)], check=True)
    print(f"music: {OUT} (song_570 from {START} s, {LENGTH} s)")


if __name__ == "__main__":
    main()
