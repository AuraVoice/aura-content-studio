"""Build this video's screens: the real Aura 2.24.0 home screen and the pieces cut from it.

  capture/home-2.24.png  (adb screencap, Aura 2.24.0+42, 2026-12-10, owner's phone, launch screen)
      status bar blanked (owner's notification icons)
      "Ask Buddy anything..." -> "Ask Aura anything..."   ->  assets/screens/home.png
      call button                                         ->  assets/screens/chips/call.png
      the scene clips the "Wake me up with my day" card out of home.png itself

  ../2026-11-21-play-store-launch/assets/screens/aura_profile.png  (Aura 2.21.0 demo account)
      the Aura Memory switch, on                          ->  assets/screens/chips/memory.png
      (the 2.24.0 profile was not captured: the phone is on the owner's own account)

The drum track is synthesized by recipes/drums.py (run from here).

Run through the studio CLI:  python video-studio/tools/studio.py prepare 2026-12-10-aura-mobile-short
Every edit here is listed in this video's README "Pixel edits" table. Keep the two in sync.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

VIDEO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(VIDEO.parent.parent / "tools"))
from patchlib import PJS, erase, replace_line  # noqa: E402

CAP = VIDEO / "capture"
LAUNCH = VIDEO.parent / "2026-11-21-play-store-launch" / "assets" / "screens"
SCREENS = VIDEO / "assets" / "screens"
DST = SCREENS / "chips"
log: list[str] = []

# (left, top, right, bottom) in the 1080x2404 screens
STATUS_ROWS = (30, 130)               # clock, notification icons, signal, battery
COMPOSER_TEXT = (70, 2140, 720, 2236)  # the placeholder line inside the composer
CALL = (918, 183, 1038, 303)          # call button, top right of the home screen
MEMORY = (830, 384, 975, 468)         # the Aura Memory switch, on (2.21.0 profile)


def blank_status_bar(im: Image.Image) -> Image.Image:
    """Fill the status bar rows with a per-column blend of the rows just above and below it,
    so the app's own background (white with the soft teal haze) carries through."""
    a = np.asarray(im).astype(float)
    y0, y1 = STATUS_ROWS
    top, bot = a[y0 - 1], a[y1 + 1]
    for i, y in enumerate(range(y0, y1 + 1)):
        t = (i + 1) / (y1 - y0 + 2)
        a[y] = top * (1 - t) + bot * t
    return Image.fromarray(a.round().astype(np.uint8))


def home() -> Image.Image:
    im = Image.open(CAP / "home-2.24.png").convert("RGB")
    im = blank_status_bar(im)
    im, bb, *_ = replace_line(im, COMPOSER_TEXT, "Ask Buddy anything…", "Ask Aura anything…",
                              [PJS["Regular"]], thr=140, log=log)
    # the old ellipsis' last dots are lighter than the ink threshold: clear past the old edge
    im = erase(im, (bb[2] + 2, bb[1], bb[2] + 30, bb[3]), pad=3)
    im.save(SCREENS / "home.png")
    return im


if __name__ == "__main__":
    DST.mkdir(parents=True, exist_ok=True)
    h = home()
    h.crop(CALL).save(DST / "call.png")
    Image.open(LAUNCH / "aura_profile.png").convert("RGB").crop(MEMORY).save(DST / "memory.png")
    print("\n".join(log))
    print(f"screens written to {SCREENS}")
    import drums  # same folder; synthesizes assets/music/drums.mp3
    drums.main()
