"""Build this video's screen assets from the raw phone captures.

capture/  (raw, recorded on the Pixel by the owner, Buddy Keyboard on Aura 2.23.0+41)  ->  assets/screens/
  whatsapp-dictation-cleanup.mp4   contact renamed, old chat history replaced with a short       dictation.mp4
                                   example thread, WhatsApp's "schedule a message" hint removed,
                                   then re-timed (talking 1.7x, Undo wait 2.5x)
  whatsapp-reply-as-me.mp4         status bar blanked, contact renamed (header and the keyboard's     reply.mp4
                                   "Replying to" chip), old history replaced, the panel's stale
                                   "Heads up" title shown as "Writing Tools", the one-time consent
                                   and WhatsApp's own notification cut, re-timed
  chrome-select-and-ask.mp4        Ask on Select in Chrome; cut and re-timed only, for the in-app     ask-tour.mp4
                                   tour (the stray selection after the answer is cut)

Run through the studio CLI:  python video-studio/tools/studio.py prepare 2026-11-30-keyboard-2-23
Every edit here is listed in this video's README "Pixel edits" table. Keep the two in sync.
Nothing the keyboard produced is touched: the fog, the live words, "Cleaning up...", the cleaned
sentence and the Undo chip are the real frames.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

VIDEO = Path(__file__).resolve().parent.parent
CAP = VIDEO / "capture"
DST = VIDEO / "assets" / "screens"
sys.path.insert(0, str(VIDEO.parent.parent / "tools"))
from patchlib import FONTS, erase, fit, ink_bbox, ink_color  # noqa: E402

FFMPEG = shutil.which("ffmpeg") or sys.exit("ffmpeg is not on PATH (winget install ffmpeg)")
ROBOTO = FONTS + "Roboto-Regular.ttf"
ROBOTO_MED = FONTS + "Roboto-Medium.ttf"
ROBOTO_BOLD = FONTS + "Roboto-Bold.ttf"

# The capture: 576x1296, the phone recorder's own frame. Coordinates below are capture pixels.
W, H = 576, 1296
CHAT_TOP = 159                      # first row under WhatsApp's header
REF = 360                           # a frame (12.0 s) with the incoming bubble clean and unobstructed
SENT = 460                          # a frame (15.3 s) with the sent green bubble (rows 696..762)
BUBBLE_REF_TOP = 692                # the incoming bubble in REF, rows 692..756, x 12..484
BUBBLE_H = 65
GREEN = (218, 253, 214)             # sent bubble fill, measured in SENT
NAME = "Sam"

# The example thread drawn above the real incoming message, oldest first: (from_me, text, time).
THREAD = [
    (False, "yo you still coming tonight?", "2:58 PM"),
    (True, "yeah! where are you guys?", "3:01 PM"),
    (False, "heading to the taco spot on 5th", "3:02 PM"),
    (True, "nice, leaving now", "3:04 PM"),
]
# The thread above "3 unread messages" in the reply shot (its real messages arrive at 3:34 PM).
THREAD_REPLY = [
    (True, "that was so fun last night", "3:20 PM"),
    (False, "right?? we need a rematch", "3:21 PM"),
    (True, "anytime", "3:22 PM"),
]


def read_frames(src, start=None, end=None):
    window = ["-ss", str(start), "-to", str(end)] if start is not None else []
    raw = subprocess.run([FFMPEG, "-v", "error", *window, "-i", str(src), "-vf", "fps=30", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).copy()


def write_frames(frames, out):
    p = subprocess.Popen([FFMPEG, "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", "30", "-i", "-", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p",
                          "-y", str(out)], stdin=subprocess.PIPE)
    p.stdin.write(frames.tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit(f"ffmpeg failed writing {out}")


def track_bubble(frames):
    """Top row of the real incoming bubble in every frame. The chat scrolls as the composer grows,
    so match the bubble's left part (x 12..190, never under the hint) against the clean frame."""
    tpl = frames[REF, BUBBLE_REF_TOP:BUBBLE_REF_TOP + BUBBLE_H, 12:190].astype(np.int16)
    tops = []
    for f in frames:
        strip = f[:, 12:190].astype(np.int16)
        scores = [np.abs(strip[y:y + BUBBLE_H] - tpl).mean() for y in range(380, 800)]
        best = int(np.argmin(scores))
        if scores[best] > 8:
            sys.exit(f"incoming bubble not found in a frame (score {scores[best]:.1f}); recheck the capture")
        tops.append(380 + best)
    return tops


def wallpaper_plate(frames):
    """WhatsApp's chat wallpaper is fixed to the screen while bubbles scroll over it, so every
    pixel the chat ever uncovers shows the real wallpaper. Average those, then fill the few spots
    nothing ever uncovered from the same wallpaper a fixed offset away."""
    y1 = 850
    acc = np.zeros((y1 - CHAT_TOP, W, 3))
    cnt = np.zeros((y1 - CHAT_TOP, W))
    for f in frames[::2]:
        a = f[CHAT_TOP:y1].astype(int)
        s, rb, gr = a.sum(2), a[..., 0] - a[..., 2], a[..., 1] - a[..., 0]
        m = (s >= 640) & (s <= 748) & (rb >= 5) & (rb <= 22) & (gr <= 0)   # beige paper, not bubble or ink
        core = m.copy()
        for dy in (-3, 0, 3):
            for dx in (-3, 0, 3):
                core &= np.roll(np.roll(m, dy, 0), dx, 1)
        acc[core] += a[core]
        cnt[core] += 1
    ok = cnt >= 2
    plate = np.zeros_like(acc)
    plate[ok] = acc[ok] / cnt[ok][:, None]
    for axis, shifts in ((1, (300, -300, 150, -150, 450, -450, 80, -80, 220, -220)), (0, (120, -120, 240, -240))):
        for sh in shifts:
            fill = ~ok & np.roll(ok, sh, axis)
            plate[fill] = np.roll(plate, sh, axis)[fill]
            ok |= fill
    full = np.zeros((H, W, 3), np.uint8)
    full[CHAT_TOP:y1] = plate.clip(0, 255).astype(np.uint8)
    return full


def patched_header(ref, log):
    """Contact name only; the profile photo stays."""
    img = Image.fromarray(ref)
    bb = ink_bbox(img, (120, 100, 400, 150))
    color = ink_color(img, bb)
    _, path, size, _ = fit("Abroad Tej!", bb, [ROBOTO_MED, ROBOTO])
    font = ImageFont.truetype(path, size)
    g = font.getbbox("Abroad Tej!")
    img = erase(img, bb, pad=3)
    ImageDraw.Draw(img).text((bb[0] - g[0], bb[1] - g[1]), NAME, font=font, fill=color)
    log.append(f"header name -> {NAME!r}: {Path(path).name} {size}px bb={bb}")
    return np.asarray(img)[95:CHAT_TOP].copy()


def tick_sprite(frames):
    """The double tick from the real sent bubble, tinted WhatsApp's read blue (Sam answered every
    earlier message)."""
    crop = frames[SENT, 740:758, 522:548].astype(int)
    ink = np.clip((np.array(GREEN) - crop).max(2) / 120, 0, 1)
    rgba = np.zeros((*ink.shape, 4), np.uint8)
    rgba[..., :3] = (83, 189, 235)
    rgba[..., 3] = (ink * 255).astype(np.uint8)
    return Image.fromarray(rgba)


def thread_layer(frames, log, thread=THREAD):
    """The example thread as an RGBA layer whose bottom edge sits 15 px above the real bubble.
    Bubble shape, colours, text size, the Today chip and the tick are measured from this capture."""
    ref = frames[REF]
    img = Image.fromarray(ref)
    tb = ink_bbox(img, (20, 694, 484, 724))
    _, _, text_size, _ = fit("you here already? we at the corner by the store.", tb, [ROBOTO])
    ib = ink_bbox(img, (300, 726, 484, 756), thr=200)
    _, _, time_size, _ = fit("3:13 PM", ib, [ROBOTO])
    text_color, time_color = ink_color(img, tb), ink_color(img, ib)
    tf, mf = ImageFont.truetype(ROBOTO, text_size), ImageFont.truetype(ROBOTO, time_size)
    log.append(f"thread text Roboto {text_size}px {text_color}, time {time_size}px {time_color}")

    tick_w = 26
    rows = []
    for from_me, text, time in thread:
        body_w = int(13 + tf.getlength(text) + 10 + mf.getlength(time) + (tick_w if from_me else 0) + 9)
        rows.append((from_me, text, time, body_w, 42))
    gap, chip_h = 12, 37
    total = chip_h + 15 + sum(r[4] for r in rows) + gap * (len(rows) - 1)
    S = 4                                           # supersample for smooth corners and tails
    big = Image.new("RGBA", (W * S, total * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    y = chip_h + 15
    boxes = []
    for from_me, text, time, bw, bh in rows:
        x0 = 557 - bw if from_me else 20
        x1 = x0 + bw
        r = 9
        fill = (GREEN if from_me else (255, 255, 255)) + (255,)
        d.rounded_rectangle([x0 * S, (y + 1) * S, x1 * S, (y + bh + 1) * S], r * S, fill=(190, 184, 176, 110))
        d.rounded_rectangle([x0 * S, y * S, x1 * S, (y + bh) * S], r * S, fill=fill)
        if from_me:                                 # square top corner plus the tail, like the real bubbles
            d.rectangle([(x1 - r) * S, y * S, x1 * S, (y + r) * S], fill=fill)
            d.polygon([((x1 - 2) * S, y * S), ((x1 + 8) * S, y * S), (x1 * S, (y + 15) * S)], fill=fill)
        else:
            d.rectangle([x0 * S, y * S, (x0 + r) * S, (y + r) * S], fill=fill)
            d.polygon([((x0 + 2) * S, y * S), ((x0 - 8) * S, y * S), (x0 * S, (y + 15) * S)], fill=fill)
        boxes.append((from_me, text, time, x0, x1, y, bh))
        y += bh + gap
    layer = big.resize((W, total), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(layer)
    ticks = tick_sprite(frames)
    for from_me, text, time, x0, x1, top, bh in boxes:
        d.text((x0 + 13, top + 12 - tf.getbbox("you")[1]), text, font=tf, fill=text_color + (255,))
        tx = x1 - 9 - (tick_w if from_me else 0) - mf.getlength(time)
        d.text((tx, top + bh - 7 - mf.getbbox(time)[3]), time, font=mf, fill=time_color + (255,))
        if from_me:
            layer.alpha_composite(ticks, (int(x1 - 9 - 24), top + bh - 7 - 14))
    chip = Image.fromarray(ref[643:680, 248:328]).convert("RGBA")   # the real "Today" chip
    layer.alpha_composite(chip, (248, 0))
    return layer


def bubble_mask(ref):
    """Pixels of the clean reference bubble that belong to it (white body, text, time)."""
    a = ref[BUBBLE_REF_TOP:BUBBLE_REF_TOP + BUBBLE_H].astype(int)
    m = np.zeros(a.shape[:2], bool)
    white = a.sum(2) >= 762
    for y in range(BUBBLE_H):
        xs = np.where(white[y, :490])[0]
        if len(xs):
            m[y, xs.min():xs.max() + 1] = True
    return m


def clean_dictation(src, out):
    frames = read_frames(src)
    log = []
    tops = track_bubble(frames)
    plate = wallpaper_plate(frames)
    ref = frames[REF].copy()
    header = patched_header(ref, log)
    layer = np.asarray(thread_layer(frames, log)).astype(float)
    reply_layer = thread_layer(frames, log, THREAD_REPLY)     # before the loop edits the source frames
    alpha, rgb, lh = layer[..., 3:] / 255, layer[..., :3], layer.shape[0]
    bub = ref[BUBBLE_REF_TOP:BUBBLE_REF_TOP + BUBBLE_H]
    bmask = bubble_mask(ref)
    # The hint pill is fixed to the screen (rows 711..759 plus its arrow, anchored to the send button)
    # while the chat scrolls under it. Find the frames it shows in, and the first clean frame after it.
    hint = [((f[700:790, 190:].max(2) < 90).sum(1) > 200).sum() >= 10 for f in frames]
    last = max(i for i, h in enumerate(hint) if h)
    clean_i = last + 3
    clean, clean_top = frames[clean_i].copy(), tops[clean_i]
    hinted = 0
    for i, f in enumerate(frames):
        f[95:CHAT_TOP] = header
        top = tops[i]
        # 1. history: real wallpaper, then the example thread ending 15 px above the real bubble
        f[CHAT_TOP:top] = plate[CHAT_TOP:top]
        lt = top - 15 - lh
        y0 = max(CHAT_TOP, lt)
        if y0 < top - 15:
            seg = slice(y0 - lt, top - 15 - lt)
            base = f[y0:top - 15].astype(float)
            f[y0:top - 15] = (rgb[seg] * alpha[seg] + base * (1 - alpha[seg])).astype(np.uint8)
        # 2. the "Touch and hold to schedule a message" hint: a dark pill over the bubble's right half
        if hint[i]:
            hinted += 1
            y_a, y_b, x_a = 703, 781, 188
            if top >= 692:
                # composer is 1 or 2 lines: only the bubble and wallpaper sit under the hint
                block = plate[y_a:y_b, x_a:].copy()
                keep = np.zeros(block.shape[:2], bool)
                keep[max(0, top + 76 - y_a):, :495 - x_a] = True     # the composer's top edge stays real
                block[keep] = f[y_a:y_b, x_a:][keep]
                f[y_a:y_b, x_a:] = block
                region = f[top:top + BUBBLE_H]
                region[bmask] = bub[bmask]
            else:
                # composer is 3 or 4 lines and the hint covers its first line: take that band from
                # the first clean frame, which shows the same words, shifted to this frame's scroll,
                # then put the screen-fixed wallpaper back wherever the band shows paper
                sh = top - clean_top
                src = clean[y_a - sh:y_b - sh, x_a:].astype(int)
                s, rb, gr = src.sum(2), src[..., 0] - src[..., 2], src[..., 1] - src[..., 0]
                paper = (s >= 640) & (s <= 748) & (rb >= 5) & (rb <= 22) & (gr <= 0)
                f[y_a:y_b, x_a:] = np.where(paper[..., None], plate[y_a:y_b, x_a:], src).astype(np.uint8)
    log.append(f"hint removed in {hinted} frames (clean source frame {clean_i}); "
               f"bubble tracked {min(tops)}..{max(tops)}")
    write_frames(frames, out)
    print("\n".join(log))
    return plate, reply_layer


REPLY_START, REPLY_END = 1.97, 17.3     # field tap .. just before WhatsApp's own "Me" notification


def at(t):
    """Frame index in the trimmed reply clip for a time in the raw reply capture."""
    return int(round((t - REPLY_START) * 30))


def renamed_name(frame, box, log, label):
    img = Image.fromarray(frame.copy())
    bb = ink_bbox(img, box)
    color = ink_color(img, bb)
    _, path, size, _ = fit("Abroad Tej!", bb, [ROBOTO_MED, ROBOTO])
    font = ImageFont.truetype(path, size)
    g = font.getbbox("Abroad Tej!")
    d = ImageDraw.Draw(img)
    d.rectangle([bb[0] - 4, bb[1] - 4, bb[2] + 6, bb[3] + 3], fill=(255, 255, 255))   # header is flat white
    d.text((bb[0] - g[0], bb[1] - g[1]), NAME, font=font, fill=color)
    log.append(f"{label} name -> {NAME!r}: {Path(path).name} {size}px bb={bb}")
    return np.asarray(img)


def panel_title(frame, log):
    """The keyboard panel keeps its consent title ("Heads up") after the one-time consent; the
    panel's own title, which every later open shows, is "Writing Tools" (BuddyImeService.kt:280)."""
    img = Image.fromarray(frame.copy())
    bb = ink_bbox(img, (150, 862, 430, 905))
    color = ink_color(img, bb)
    _, path, size, _ = fit("Heads up", bb, [ROBOTO_BOLD, ROBOTO_MED])
    font = ImageFont.truetype(path, size)
    g, gn = font.getbbox("Heads up"), font.getbbox("Writing Tools")
    img = erase(img, bb, pad=3)
    cx = (bb[0] + bb[2]) / 2
    ImageDraw.Draw(img).text((cx - (gn[2] - gn[0]) / 2 - gn[0], bb[1] - g[1]), "Writing Tools",
                             font=font, fill=color)
    log.append(f"panel title 'Heads up' -> 'Writing Tools': {Path(path).name} {size}px bb={bb}")
    return np.asarray(img)[862:905, 150:430].copy()


def reply_chip(frame, log):
    """"Replying to Abroad Tej!" -> "Replying to Sam": the chip's real right end (arrow and cap)
    slides left by the width saved; the straight border between is the chip's own column."""
    region = frame[1078:1137, 0:300].copy()
    img = Image.fromarray(frame.copy())
    bb = ink_bbox(img, (156, 1090, 252, 1125))
    color = ink_color(img, bb)
    _, path, size, _ = fit("Abroad Tej!", bb, [ROBOTO])
    font = ImageFont.truetype(path, size)
    delta = int(round(font.getlength("Abroad Tej!") - font.getlength(NAME)))
    right = region[:, 252:300].copy()
    bg = region[30, 298].copy()
    region[:, 156:300] = bg
    region[:, 156:252 - delta] = region[:, 58:59]
    region[:, 252 - delta:300 - delta] = right
    out = Image.fromarray(region)
    g = font.getbbox("Abroad Tej!")
    ImageDraw.Draw(out).text((bb[0] - g[0], bb[1] - 1078 - g[1]), NAME, font=font, fill=color)
    log.append(f"reply chip name -> {NAME!r}: {Path(path).name} {size}px, chip {delta}px shorter")
    return np.asarray(out)


def clean_reply(src, out, plate, layer_img):
    frames = read_frames(src, REPLY_START, REPLY_END)
    log = []
    lay = np.asarray(layer_img).astype(float)
    alpha, rgb, lh = lay[..., 3:] / 255, lay[..., :3], lay.shape[0]
    calm = frames[at(3.0)].copy()                         # keyboard open, toolbar, before the tap
    draft = frames[at(8.3)].copy()                        # panel with the draft and the chip
    hey_tpl = calm[598:640, 14:190].astype(np.int16)      # "Hey are you still coming on friday?"
    unread_tpl = calm[538:578, 191:385].astype(np.int16)  # "3 unread messages"
    head_sub = renamed_name(calm, (120, 100, 400, 127), log, "header (with Business Account)")[95:CHAT_TOP]
    head_plain = renamed_name(draft, (120, 108, 400, 140), log, "header")[95:CHAT_TOP]
    title_tpl = draft[862:905, 150:430].astype(np.int16)
    chip_tpl = draft[1078:1137, 0:300].astype(np.int16)
    title_new, chip_new = panel_title(draft, log), reply_chip(draft, log)
    panels = 0
    for f in frames:
        sub = (f[103:109, 129:240].max(2) < 140).sum() > 15   # name sits higher above the subtitle
        f[95:CHAT_TOP] = head_sub if sub else head_plain
        f[:92] = 255                                      # status bar: the recorder's timer and mic dot
        if np.abs(f[862:905, 150:430].astype(np.int16) - title_tpl).mean() < 8:
            f[862:905, 150:430] = title_new
            panels += 1
        if np.abs(f[1078:1137, 0:300].astype(np.int16) - chip_tpl).mean() < 8:
            f[1078:1137, 0:300] = chip_new
        strip = f[:, 14:190].astype(np.int16)
        scores = [np.abs(strip[y:y + 42] - hey_tpl).mean() for y in range(300, 1100)]
        top = 300 + int(np.argmin(scores))
        if min(scores) > 10:
            sys.exit(f"reply: first incoming bubble lost (score {min(scores):.1f})")
        u = [np.abs(f[y:y + 40, 191:385].astype(np.int16) - unread_tpl).mean()
             for y in range(top - 75, top - 45)]
        if min(u) < 8:
            floor, gap = top - 75 + int(np.argmin(u)), 15
        else:
            floor, gap = top, 12
        f[CHAT_TOP:floor - 2] = plate[CHAT_TOP:floor - 2]
        lt = floor - gap - lh
        y0 = max(CHAT_TOP, lt)
        if y0 < floor - gap:
            seg = slice(y0 - lt, floor - gap - lt)
            base = f[y0:floor - gap].astype(float)
            f[y0:floor - gap] = (rgb[seg] * alpha[seg] + base * (1 - alpha[seg])).astype(np.uint8)
    log.append(f"reply: panel title and chip patched in {panels} frames")
    write_frames(frames, out)
    print("\n".join(log))


def cut(src, out, segments, tail=0.0):
    """segments: (start_s, end_s, speed). Trim, re-time, join, hold the last frame to exact length;
    tail adds that many seconds of the last frame held still."""
    parts = [f"[0:v]trim=start={a}:end={b},setpts=(PTS-STARTPTS)/{s},fps=30,format=yuv420p[p{i}]"
             for i, (a, b, s) in enumerate(segments)]
    joined = "".join(f"[p{i}]" for i in range(len(segments)))
    dur = sum((b - a) / s for a, b, s in segments) + tail
    graph = ";".join(parts) + (f";{joined}concat=n={len(segments)}:v=1:a=0,"
                               f"tpad=stop_mode=clone:stop_duration={max(1.0, tail + 1.0)}[out]")
    subprocess.run([FFMPEG, "-v", "error", "-i", str(src), "-filter_complex", graph, "-map", "[out]",
                    "-t", f"{dur:.3f}", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-an", "-y", str(out)], check=True)
    print(f"{out.name}: {dur:.2f} s from {len(segments)} piece(s)")


def in_app(src, out):
    """The copy Aura's Android keyboard tour bundles (SPEC-keyboard-tour-real-clips): H.264 Main, no
    audio, a keyframe every second, header first, small enough to ship inside the app."""
    subprocess.run([FFMPEG, "-v", "error", "-i", str(src), "-an", "-c:v", "libx264", "-profile:v", "main",
                    "-crf", "31", "-preset", "slow", "-g", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    "-y", str(out)], check=True)
    print(f"in-app {out.name}: {out.stat().st_size // 1024} KB")


def first_frame(src, out):
    """Frame 0 as a still: the in-app scenes fade it in at the end so the loop seam is invisible."""
    subprocess.run([FFMPEG, "-v", "error", "-i", str(src), "-frames:v", "1", "-y", str(out)], check=True)


def tour_sources(work):
    """Sources for the in-app tour scenes (in-app-speak.html, in-app-reply.html, in-app-ask.html). Cut
    and re-timed here; the scenes add only the camera (push-ins and pull-backs) and the loop fade.
    Times are cleaned-clip seconds (reply-clean starts at raw 1.97)."""
    cut(work / "dictation-clean.mp4", DST / "speak-tour.mp4", [
        (0.0, 0.5, 1.0),      # mic on, "I'm on"
        (0.5, 9.0, 4.0),      # words pour in: "five minutes. Sorry. I'll be there in seven minutes exactly"
        (9.0, 10.75, 1.75),   # the whole messy sentence, readable
        (10.75, 11.5, 1.0),   # "Cleaning up..." at real speed
        (11.5, 13.2, 1.0),    # cleaned: "I'll be there in 7 minutes exactly", Undo chip
        (13.95, 14.8, 1.0),   # send, the bubble lands
    ], tail=0.55)
    cut(work / "reply-clean.mp4", DST / "reply-tour.mp4", [
        (0.3, 1.45, 1.0),     # Sam's three messages, pencil tapped
        (3.6, 5.75, 2.0),     # (one-time consent cut) "Replying to Sam", drafting
        (5.75, 7.3, 1.0),     # the draft: "Yeah, I can bring my speaker! See you Friday", Use this
        (7.9, 9.0, 1.0),      # Use this tapped, the reply drops into the field
        (13.9, 15.33, 1.0),   # send, the bubble lands
    ], tail=0.5)
    cut(CAP / "chrome-select-and-ask.mp4", DST / "ask-tour.mp4", [
        (0.3, 3.4, 3.0),      # long-press, drag the selection over "Train Nemotron 3.5 Super VL"
        (3.6, 4.45, 1.0),     # Chrome's selection bar, its overflow tapped
        (5.05, 5.95, 1.0),    # (menu scroll cut) Ask Aura tapped
        (5.95, 7.6, 2.5),     # the Ask sheet rises with Explain, Translate, Search the web, Summarize
        (8.0, 17.45, 6.0),    # "How many parameters in this model?" typed
        (17.45, 17.95, 1.0),  # sent
        (17.95, 21.75, 4.0),  # "Reading the selection...", "Searching the web..."
        (21.75, 23.85, 1.0),  # the answer with its sources, Send to Buddy, Ask a follow-up
    ], tail=0.6)
    first_frame(DST / "speak-tour.mp4", DST / "speak-tour-first.png")
    first_frame(DST / "reply-tour.mp4", DST / "reply-tour-first.png")
    first_frame(DST / "ask-tour.mp4", DST / "ask-tour-first.png")


def in_app_from_renders():
    """Re-encode the rendered in-app scenes into the copies Aura bundles (assets/keyboard_tour/)."""
    renders, in_app_dir = VIDEO / "renders", VIDEO / "assets" / "in-app"
    in_app_dir.mkdir(exist_ok=True)
    for name in ("speak", "reply", "ask"):
        src = renders / f"in-app-{name}-576x1296.mp4"
        if not src.exists():
            sys.exit(f"{src} is missing: run `studio.py render 2026-11-30-keyboard-2-23 --format in-app-{name}`")
        in_app(src, in_app_dir / f"{name}.mp4")      # copy to Aura/assets/keyboard_tour/


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode == "tour":
        DST.mkdir(parents=True, exist_ok=True)
        tour_sources(VIDEO / ".work")
        sys.exit(0)
    if mode == "in-app":
        in_app_from_renders()
        sys.exit(0)
    DST.mkdir(parents=True, exist_ok=True)
    work = VIDEO / ".work"
    work.mkdir(exist_ok=True)
    cleaned = work / "dictation-clean.mp4"
    plate, reply_layer = clean_dictation(CAP / "whatsapp-dictation-cleanup.mp4", cleaned)
    cut(cleaned, DST / "dictation.mp4", [
        (0.0, 10.2, 1.7),    # mic on, teal fog, live words: "five minutes. Sorry... seven minutes exactly"
        (10.2, 12.3, 1.0),   # "Cleaning up...", then the cleaned sentence and the Undo chip
        (12.3, 14.0, 2.5),   # Undo chip waiting
        (14.0, 15.6, 1.0),   # sent: "I'm on my way. I'll be there in 7 minutes exactly."
    ])
    reply_clean = work / "reply-clean.mp4"
    clean_reply(CAP / "whatsapp-reply-as-me.mp4", reply_clean, plate, reply_layer)
    o = REPLY_START                                       # cut times below are raw capture times
    cut(reply_clean, DST / "reply.mp4", [
        (1.97 - o, 3.45 - o, 1.2),    # field tapped, keyboard up under Sam's three messages, pencil tapped
        (5.53 - o, 7.7 - o, 2.0),    # (one-time consent cut) "Replying to Sam", drafting
        (7.7 - o, 10.5 - o, 1.3),    # the draft: "Yeah, I can bring my speaker! See you Friday", Use this
        (10.7 - o, 16.1 - o, 5.0),   # the reply sits in the field
        (16.1 - o, 17.3 - o, 1.0),   # sent
    ])
    tour_sources(work)
    print(f"assets written to {DST}; after rendering the in-app formats run `prepare.py in-app`")
