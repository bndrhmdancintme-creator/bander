"""Draw frames of a video so you can look closely: around one time, at chosen times, or a part of the frame.

  frames.py VIDEO --at 3.2 --out work/look                    # 12 frames, 0.1 s apart, centred on 3.2 s
  frames.py VIDEO --at 3.2 --span 0.5 --step 0.04 --out work/look   # every frame of a fast join (25 fps)
  frames.py VIDEO --times 1.0,4.5,9.2 --out work/look         # just these times
  frames.py VIDEO --at 7.4 --crop 0,60,100,40 --out work/look # bottom 40 % only, larger: read captions
  frames.py VIDEO --find-preview --out work/look              # a screen recording: where is the video inside it?

--crop takes x,y,w,h in percent of the frame. Open the PNG with the Read tool.

--find-preview is for screen-recorded tutorials (an editing app on screen, the video playing in its preview). It
samples 48 frames, finds the app's still lines (bars and strips that never change) and ranks the areas between them
by how often they change, their size and how much they look like a picture. It prints each as a --crop value, an
FFmpeg line that cuts the first out as its own video, and preview.png to check it, so analyze.py and elements.py
measure the effect and not the app.
"""
import argparse
from pathlib import Path

import numpy as np

from common import die, frame_size, grab, iter_frames, probe, sheet, utf8_stdout


def still_runs(profile, min_len):
    """Runs of indices where the profile is above the still level, at least min_len long: (start, end) inclusive."""
    still = profile < max(0.06, 0.3 * float(np.median(profile)))
    out, start = [], None
    for i, s in enumerate(list(still) + [True]):
        if not s and start is None:
            start = i
        elif s and start is not None:
            if i - start >= min_len:
                out.append((start, i - 1))
            start = None
    return out


def find_preview(video, info, out):
    """Where a screen recording's preview sits. An editing app keeps still lines (menu bars, the strip between
    the preview and the timeline) in every frame; the areas between them are candidates. Each is scored by how
    often it changes, its size, and how much it looks like a picture (detail and colour in its median frame),
    because a timeline also changes but is flat grey."""
    dur = info["duration"] or 0
    if dur < 2:
        die("the video is under 2 s: too short to tell the moving preview from the still app around it")
    w, h = frame_size(info, 96)
    rgb = np.stack(list(iter_frames(video, 48 / dur, w, h, dur))).astype(np.float32) if dur else None
    if rgb is None or len(rgb) < 8:
        die("FFmpeg returned too few frames; check that it can read the video")
    g = rgb.mean(axis=3)
    diff = np.abs(np.diff(g, axis=0)) > 10
    share = diff.mean(axis=(1, 2))
    keep = share < 0.6  # pairs where nearly everything changes are full-frame shots, not the app: leave them out
    changed = diff[keep].mean(axis=0) if keep.sum() >= 4 else diff.mean(axis=0)
    med = np.median(g, axis=0)
    sat = np.median((rgb.max(axis=3) - rgb.min(axis=3)) / 255, axis=0)
    cands = []
    for y0, y1 in still_runs(changed.mean(axis=1), int(0.08 * h)):
        cols = still_runs(changed[y0:y1 + 1].mean(axis=0), int(0.2 * w))
        for x0, x1 in cols or [(0, w - 1)]:
            box = (slice(y0, y1 + 1), slice(x0, x1 + 1))
            area = (y1 - y0 + 1) * (x1 - x0 + 1) / (w * h)
            act = float(changed[box].mean())
            detail = float(np.abs(np.diff(med[box], axis=1)).mean())
            colour = float(sat[box].mean())
            cands.append({"crop": [round(100 * x0 / w, 1), round(100 * y0 / h, 1), round(100 * (x1 - x0 + 1) / w, 1),
                                   round(100 * (y1 - y0 + 1) / h, 1)],
                          "changes": round(act, 2), "area": round(area, 2), "detail": round(detail, 1),
                          "colour": round(colour, 2), "score": act * area ** 0.5 * (detail + 20 * colour),
                          "px": (x0, y0, x1, y1)})
    cands.sort(key=lambda c: -c["score"])
    whole = len(cands) == 1 and cands[0]["area"] > 0.9
    if not cands or whole:
        print("no still app around a moving area: probably not a screen recording. Measure the full frame.")
    else:
        print("areas between the app's still lines, most likely preview first (x,y,w,h in % of the frame):")
        for k, c in enumerate(cands, 1):
            print(f"  {k}. --crop {','.join(str(v) for v in c['crop'])}  changes in {c['changes']:.0%} of samples, "
                  f"{c['area']:.0%} of the frame, detail {c['detail']}, colour {c['colour']}")
        c = cands[0]["crop"]
        fw, fh = info["width"] or w, info["height"] or h
        px = [int(round(v / 100 * f)) // 2 * 2 for v, f in zip(c, (fw, fh, fw, fh))]
        print(f"cut out area 1:  ffmpeg -i VIDEO -vf crop={px[2]}:{px[3]}:{px[0]}:{px[1]} -c:a copy work/preview.mp4")
        print("Open preview.png and check that area 1 holds the video and nothing of the app; if another area does, "
              "use its numbers.")
    tile = grab(video, [dur / 2], 320, info)[0]
    if tile is not None:
        th, tw = tile.shape[:2]
        t = tile.copy()
        for k, c in enumerate(cands[:4]):
            x0, y0, x1, y1 = c["px"]
            X0, X1 = int(x0 / w * tw), min(tw - 1, int((x1 + 1) / w * tw) - 1)
            Y0, Y1 = int(y0 / h * th), min(th - 1, int((y1 + 1) / h * th) - 1)
            colour = (0, 120, 255) if k == 0 else (255, 170, 0)
            for x in (X0, X1):
                t[Y0:Y1 + 1, max(0, x - 1):x + 2] = colour
            for y in (Y0, Y1):
                t[max(0, y - 1):y + 2, X0:X1 + 1] = colour
        cm = (np.kron(changed, np.ones((-(-th // h), -(-tw // w)))) * 255).astype(np.uint8)[:th, :tw]
        path = sheet([t, np.stack([cm] * 3, axis=2)], ["area 1 blue, others orange", "how often each pixel changes"],
                     Path(out) / "preview.png", 2)
        if path:
            print("->", path)
    return cands


def main():
    utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video")
    p.add_argument("--out", required=True, help="folder")
    p.add_argument("--at", type=float, help="centre time in seconds")
    p.add_argument("--span", type=float, default=1.2, help="seconds around --at (default 1.2)")
    p.add_argument("--step", type=float, default=0.1, help="seconds between frames (default 0.1)")
    p.add_argument("--times", help="comma-separated times in seconds, instead of --at")
    p.add_argument("--crop", help="x,y,w,h in percent of the frame")
    p.add_argument("--width", type=int, default=0, help="tile width in pixels (default: 200 portrait, 320 landscape)")
    p.add_argument("--cols", type=int, default=6)
    p.add_argument("--find-preview", action="store_true",
                   help="find the video's preview inside a screen recording and print it as a --crop value")
    a = p.parse_args()
    info = probe(a.video)
    if a.find_preview:
        find_preview(a.video, info, a.out)
        return
    if a.times:
        try:
            ts = [float(x) for x in a.times.split(",") if x.strip()]
        except ValueError:
            die("--times takes numbers separated by commas, such as 1.0,4.5")
    elif a.at is not None:
        ts = [float(t) for t in np.arange(a.at - a.span / 2, a.at + a.span / 2 + 1e-6, a.step)]
    else:
        die("give --at SECONDS or --times T1,T2,...")
    ts = [t for t in ts if 0 <= t <= info["duration"] + 1e-3]
    if not ts:
        die(f"no times inside the video (it is {info['duration']:.2f} s long)")
    if len(ts) > 48:
        die(f"{len(ts)} frames is too many for one sheet; use a larger --step or a shorter --span")
    portrait = (info["height"] or 0) > (info["width"] or 1)
    width = a.width or (200 if portrait else 320)
    crop = None
    if a.crop:
        try:
            crop = [float(x) / 100 for x in a.crop.split(",")]
            assert len(crop) == 4 and crop[2] > 0 and crop[3] > 0
        except (ValueError, AssertionError):
            die("--crop takes x,y,w,h in percent, such as 0,60,100,40")
        width = int(width / max(crop[2], 0.2))  # grab larger, then cut, so the crop stays sharp
    tiles = grab(a.video, ts, width, info)
    if crop:
        w, h = frame_size(info, width)
        x0, y0 = int(crop[0] * w), int(crop[1] * h)
        x1, y1 = min(w, x0 + int(crop[2] * w)), min(h, y0 + int(crop[3] * h))
        tiles = [t[y0:y1, x0:x1] if t is not None else None for t in tiles]
    out = Path(a.out)
    name = f"at_{a.at:.2f}" if a.at is not None and not a.times else "times"
    if crop:
        name += "_crop"
    path = sheet(tiles, [f"{t:.2f}s" for t in ts], out / f"{name}.png", a.cols)
    if not path:
        die("could not draw the sheet: pip install pillow, and check that FFmpeg can read the video")
    print("->", path)


if __name__ == "__main__":
    main()
