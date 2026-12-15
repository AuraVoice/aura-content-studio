"""Copy this video's real component screenshots into assets/screens/, unchanged.

capture/components/*.png are 2x screenshots of real Aura Desktop components rendered from
Aura-Desktop source with demo data (harness: Aura-Desktop/.context/4-scratchpad/promo-shots,
gitignored). Nothing is redrawn here; every film-side edit is in README "Pixel edits".

Run through the studio CLI:  python video-studio/tools/studio.py prepare <slug>
"""
import shutil
import subprocess
import sys
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
SRC = VIDEO / "capture" / "components"
DST = VIDEO / "assets" / "screens"

SHOTS = ["writing", "operator-0", "operator-1", "operator-2", "operator-check",
         "meetings", "interview-setup", "interview"]


def main():
    DST.mkdir(parents=True, exist_ok=True)
    missing = [s for s in SHOTS if not (SRC / f"{s}.png").exists()]
    if missing:
        sys.exit(f"missing captures in {SRC}: {', '.join(missing)} (run the promo-shots harness)")
    for s in SHOTS:
        shutil.copy2(SRC / f"{s}.png", DST / f"{s}.png")
    print(f"prepare: {len(SHOTS)} screens copied to {DST}")
    # live components recorded frame by frame (harness shoot_live.py): the call lens and the dictation pill
    live_src, live_dst = VIDEO / "capture" / "live", VIDEO / "assets" / "live"
    live_dst.mkdir(parents=True, exist_ok=True)
    for name in ("lens", "dict"):
        if not (live_src / f"{name}.mp4").exists():
            sys.exit(f"missing {live_src / name}.mp4 (run shoot_live.py in the harness)")
        shutil.copy2(live_src / f"{name}.mp4", live_dst / f"{name}.mp4")
    # sound: the synthesized effects always; the song only where it exists (local only, never committed)
    subprocess.run([sys.executable, str(VIDEO / "recipes" / "sfx.py")], check=True)
    if subprocess.run([sys.executable, str(VIDEO / "recipes" / "music.py")]).returncode:
        print("prepare: no song here, so render with --silent (effects only) until assets/music/bed.mp3 exists")


if __name__ == "__main__":
    main()
