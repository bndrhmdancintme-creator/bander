"""Check a finished video before anyone sees it: file spec, picture faults, sound levels, and review sheets.

  check.py VIDEO --out work/check [--type reel] [--expect 1080x1920] [--fps 30] [--duration 30] [--loudness -14]
                 [--audio required|none|any] [--loop] [--holds 4-6,12.5-14] [--flashes 3.2,9.8]
                 [--before work/check-round1/check.json] [--voice voice.wav --music music.wav]
                 [--text project.json|captions.srt|captions.vtt|captions.ass] [--strips 16] [--region X,Y,W,H]

Writes OUT/check.json, OUT/overview_NN.png (frames at phone size, with the caption safe area marked on vertical
video), OUT/cuts_NN.png (six frames around each cut, so a one-frame pop or a wrong frame at a join shows) and
OUT/findings.png (the frames around each finding). With --before, also OUT/before_after.png and a list of findings
gone, still there and new. With --voice and --music (the two tracks as they sit in the mix, from 0 s), also how far
the music sits under the voice while someone speaks. With --text (the edit's text layers), text too small for a
phone or on screen too briefly to read. With --type, findings are graded for that kind of video
(references/video-types.md). With --region, the picture checks look only inside that box: for a split screen or a
picture in picture whose other part barely moves, which would hide its cuts and read as a still picture.

The numbers find faults a viewer would notice; they cannot tell whether the edit is good. Open the sheets with
the Read tool, and read references/reading-the-checks.md for what each check misses.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))  # also under python -I

VERSION = "0.4.0"
STILL = 0.0015      # mean absolute change (0..1) under which two frames count as the same picture
DUPE = 0.0006       # an exact repeat, after compression noise
MOVING = 0.004      # change per frame above which the picture is moving
SAFE_TOP, SAFE_BOTTOM = 0.15, 0.25   # caption-safe area on vertical video: stay out of the top 15% and bottom 25%
# Music under speech, in LU below the voice. Beds under a voice are usually mixed 10 to 16 LU down; past 18 a phone
# speaker loses them (a user said "the music is still too quiet", 2026-11-14), under 6 they cover the words.
BED_BURIED, BED_MASKS = 18.0, 6.0
# Text on a phone, after take-one's text-audit (MIT): a font size under about 6.7 px on a phone 360 px wide fails, under
# 8.7 px is a warning. As a share of the frame: font size under 1.86% of the frame width (2.4%), which is 1.05% (1.36%)
# of the height on 9:16 video and 3.3% (4.3%) on 16:9. Capital letters are about 0.7 of the font size.
PHONE_W, TEXT_FAIL_PX, TEXT_WARN_PX = 360, 6.7, 8.7
READ_BASE, READ_PER_WORD = 0.4, 0.2     # seconds a text must stay on screen: 0.4 s + 0.2 s a word (take-one)
# Levels by kind of video (references/video-types.md). Only codes whose weight changes with the kind are listed.
TYPES = {
    "tutorial": {"still": "P2", "still_long": "P2", "still_end": "P2", "black_first_frame": "P2",
                 "white_first_frame": "P2", "flash_shot": "P2"},
    "talk": {"music_masks_voice": "P0", "dead_air": "P1", "black_first_frame": "P2", "white_first_frame": "P2"},
    "promo": {"black_first_frame": "P0", "white_first_frame": "P0", "slow_open": "P1", "text_small": "P0",
              "text_unsafe": "P0", "abrupt_end": "P1"},
    "reel": {"black_first_frame": "P0", "white_first_frame": "P0", "slow_open": "P1", "silent_start": "P1",
             "text_small": "P0", "text_unsafe": "P0"},
    "film": {"black_frames": "P2", "white_frames": "P2", "still": "P2", "still_long": "P2", "still_end": "P2",
             "black_first_frame": "P2", "black_end": "P2", "dead_air": "P2", "silent_start": "P2"},
}


def die(msg):
    sys.exit("video-check: " + msg)


def need(tool):
    if not shutil.which(tool):
        die(f"{tool} not found in PATH. Install FFmpeg (it ships ffprobe) and open a new terminal.")


def run(cmd):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")


_SYNC = []


def passthrough():
    """Keep every decoded frame: -fps_mode on FFmpeg 5.1 and later, -vsync before."""
    if not _SYNC:
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=s=16x16:d=0.1",
                            "-fps_mode", "passthrough", "-f", "null", "-"], capture_output=True)
        _SYNC.append(["-fps_mode", "passthrough"] if r.returncode == 0 else ["-vsync", "0"])
    return _SYNC[0]


def rate(val):
    try:
        n, m = (val or "0/0").split("/")
        return float(n) / float(m) if float(m) else 0.0
    except ValueError:
        return 0.0


# ------------------------------------------------------------------ file spec
def probe(path):
    need("ffprobe")
    if not Path(path).is_file():
        die(f"no file at {path}. Give the path of the rendered video on this machine.")
    r = run(["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=index,codec_type,codec_name,width,height,pix_fmt,sample_aspect_ratio,"
             "r_frame_rate,avg_frame_rate,nb_frames,duration,sample_rate,channels:stream_side_data=rotation",
             "-of", "json", path])
    if r.returncode:
        die(f"cannot read {path}: {r.stderr.strip()[:300]}")
    d = json.loads(r.stdout)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v:
        die(f"{path} has no video stream.")
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    fps_r, fps_avg = rate(v.get("r_frame_rate")), rate(v.get("avg_frame_rate"))
    return {
        "duration": float(d.get("format", {}).get("duration") or v.get("duration") or 0),
        "width": v.get("width"), "height": v.get("height"), "codec": v.get("codec_name"),
        "pix_fmt": v.get("pix_fmt"), "sar": v.get("sample_aspect_ratio") or "1:1", "rotation": rot,
        "fps": round(fps_avg or fps_r or 30.0, 3), "fps_declared": round(fps_r, 3),
        "audio": None if not a else {
            "codec": a.get("codec_name"), "sample_rate": int(a.get("sample_rate") or 0),
            "channels": a.get("channels"), "duration": float(a.get("duration") or 0)},
    }


# ------------------------------------------------------------------ picture
def shown_size(info):
    w0, h0 = info["width"] or 16, info["height"] or 9
    return (h0, w0) if abs(info["rotation"]) in (90, 270) else (w0, h0)


def parse_region(text, info):
    """--region X,Y,W,H in pixels of the picture as it plays (after any rotation), checked against the frame."""
    m = re.match(r"^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*$", text or "")
    if not m:
        die("write --region as X,Y,W,H in pixels from the top left, like 0,292,1080,608.")
    x, y, w, h = map(int, m.groups())
    fw, fh = shown_size(info)
    if w < 16 or h < 16 or x + w > fw or y + h > fh:
        die(f"--region {x},{y},{w},{h} does not fit the {fw}x{fh} picture (or is under 16 px).")
    return x, y, w, h


def gray_frames(video, info, region=None):
    """Every decoded frame as a small grey image (long side 128 px), in one ffmpeg pass; only the region if given."""
    need("ffmpeg")
    w0, h0 = shown_size(info)
    crop = ""
    if region:
        x, y, w0, h0 = region
        crop = f"crop={w0}:{h0}:{x}:{y},"
    s = 128 / max(w0, h0)
    w, h = max(2, int(round(w0 * s / 2) * 2)), max(2, int(round(h0 * s / 2) * 2))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-an", *passthrough(),
                          "-vf", f"{crop}scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out = []
    try:
        while True:
            buf = p.stdout.read(w * h)
            if len(buf) < w * h:
                break
            out.append(np.frombuffer(buf, np.uint8).reshape(h, w))
    finally:
        p.stdout.close()
        p.wait()
    if len(out) < 3:
        die("FFmpeg decoded fewer than 3 frames. Check that the file plays.")
    return np.stack(out).astype(np.float32) / 255


def runs(mask):
    """(start, end) index pairs of True runs, end exclusive."""
    out, start = [], None
    for i, m in enumerate(list(mask) + [False]):
        if m and start is None:
            start = i
        elif not m and start is not None:
            out.append((start, i))
            start = None
    return out


def parse_ranges(text):
    out = []
    for part in (text or "").split(","):
        part = part.strip()
        if not part:
            continue
        a, _, b = part.partition("-")
        try:
            out.append((float(a), float(b or a)))
        except ValueError:
            die(f"cannot read the time range '{part}'. Write seconds, like 4-6,12.5-14.")
    return out


def inside(t0, t1, ranges, slack):
    return any(t0 >= a - slack and t1 <= b + slack for a, b in ranges)


def cadence(d, fps):
    """Describe where single repeated frames fall: a steady one-in-N, and stretches where they come closer."""
    rep = [i for i in range(2, len(d)) if d[i] < DUPE and d[i - 1] >= STILL]
    if len(rep) < 3:
        return "too few to tell"
    gaps = np.diff(rep)
    vals, counts = np.unique(gaps, return_counts=True)
    m = int(vals[counts.argmax()])
    words = [f"one every {m} frames from {rep[0] / fps:.1f} s ({int(counts.max())} of {len(gaps)} gaps)"]
    dense = [rep[k + 1] for k, gp in enumerate(gaps) if gp < m / 1.5]
    if len(dense) >= 3:
        words.append(f"closer together (every {int(gaps[gaps < m / 1.5].min())}-{int(gaps[gaps < m / 1.5].max())} frames) "
                     f"from {dense[0] / fps:.1f} to {dense[-1] / fps:.1f} s")
    return "; ".join(words)


# ------------------------------------------------------------------ soft cuts (the same pass as video-breakdown 0.8.0)
def _phase(a, b, win):
    A = np.fft.fft2((a - a.mean()) * win)
    B = np.fft.fft2((b - b.mean()) * win)
    R = B * np.conj(A)
    R /= np.abs(R) + 1e-9
    r = np.fft.ifft2(R).real
    iy, ix = np.unravel_index(int(r.argmax()), r.shape)
    h, w = r.shape
    dy = iy - h if iy > h / 2 else iy
    dx = ix - w if ix > w / 2 else ix
    return dx, dy


def _zoom(img, s):
    h, w = img.shape
    yy = ((np.arange(h) - h / 2) / s + h / 2).clip(0, h - 1).astype(int)
    xx = ((np.arange(w) - w / 2) / s + w / 2).clip(0, w - 1).astype(int)
    return img[yy][:, xx]


def same_picture_moved(A, B):
    """B is A panned, shaken or zoomed (brightness and contrast aside)."""
    A = (A - A.mean()) / (A.std() + 0.02) * 0.2
    B = (B - B.mean()) / (B.std() + 0.02) * 0.2
    base = float(np.abs(A - B).mean())
    h, w = A.shape
    m = (slice(h // 6, h - h // 6), slice(w // 6, w - w // 6))
    win = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
    best = base
    for sc in (1.0, 1.06, 1.12, 1.2, 1.35, 1.5, 1.75, 2.0):
        for X, Y in ((A, B), (B, A)):
            Z = _zoom(X, sc) if sc != 1.0 else X
            dx, dy = _phase(Z, Y, win)
            best = min(best, float(np.abs(np.roll(np.roll(Z, int(dy), 0), int(dx), 1) - Y)[m].mean()))
    return best < 0.035 or best < 0.35 * base


def znorm(g, gy=24, gx=18):
    """each frame on a coarse grid with its own brightness and contrast taken out: a dim-in is the same picture"""
    n, h, w = g.shape
    gy, gx = min(gy, h), min(gx, w)
    c = g[:, : h - h % gy, : w - w % gx].reshape(n, gy, h // gy, gx, w // gx).mean(axis=(2, 4))
    return (c - c.mean(axis=(1, 2), keepdims=True)) / (c.std(axis=(1, 2), keepdims=True) + 0.03)


def soft_cuts(g, fps, hard):
    """Cuts a frame difference misses: in a fast photo montage each new photo slides in small or starts dim over
    black (卡点, swipe and dark flash), so the change is spread over 3-4 frames and inside the montage every frame
    changes. On a 'swipe and dark flash' reel the frame difference found 1 of 17 cuts. Frames 2/15 s apart are
    compared with brightness and contrast taken out; a change well above its own 0.6 s that leaves another picture
    (not the same one moved, not a title over it, not from or to a flat frame) is a soft cut, kept only inside a run of
    four or more cuts at most 1.2 s apart. Returns the first frame of each new picture."""
    n = len(g)
    if n < 12:
        return []
    z = znorm(g)
    k = max(1, int(round(fps / 15)))
    sd = np.zeros(n)
    for t in range(k, n - k):
        sd[t] = float(np.abs(z[t + k] - z[t - k]).mean())
    w, near = int(round(fps * 0.3)), max(3, int(round(fps * 0.17)))
    taken = np.zeros(n + 8, bool)
    for c in hard:
        taken[max(0, c - 3): c + 4] = True
    cand = []
    for t in range(k, n - k):
        if sd[t] < sd[max(0, t - 3): t + 4].max():
            continue
        if sd[t] < max(0.25, 2.2 * float(np.percentile(sd[max(0, t - w): t + w + 1], 25))):
            continue
        s0, s1 = max(0, t - k - 2), min(n - 1, t + k + 3)
        if g[s0].std() < 0.03 or g[s1].std() < 0.03:
            continue
        diff = np.abs(z[s1] - z[s0])
        if float(diff.mean()) < 0.5 or float((diff > 0.8).mean()) < 0.2 or same_picture_moved(g[s0], g[s1]):
            continue
        if holds_incoming(g[s1], g[s0]) >= 0.8:
            continue                                # the old picture shrunk into a card, or reframed: not a new one
        on = t
        while on > t - 4 and on > k and sd[on - 1] >= 0.5 * sd[t]:
            on -= 1
        cand.append((float(sd[t]), min(n - 1, on + k)))
    kept = []
    for _, c in sorted(cand, reverse=True):
        if not taken[c] and all(abs(c - o) > near for o in kept):
            kept.append(c)
    marks = sorted([(c, False) for c in hard] + [(c, True) for c in kept])
    out, cur = [], []
    for f, soft in marks + [(10 ** 9, False)]:
        if cur and f - cur[-1][0] > fps * 1.2:
            if len(cur) >= 4:
                out += [c for c, sft in cur if sft]
            cur = []
        cur.append((f, soft))
    return sorted(out)


def _shrink(Y, s):
    h, w = Y.shape
    yy = (np.arange(max(4, int(h * s))) / s).astype(int).clip(0, h - 1)
    xx = (np.arange(max(4, int(w * s))) / s).astype(int).clip(0, w - 1)
    return Y[yy][:, xx]


def holds_incoming(X, Y):
    """How well the picture Y, at 50-100 % of its size and anywhere (partly outside too), matches a part of X that is
    at least a fifth of the frame: the best correlation (brightness and contrast aside). A frame of a slide-in or a
    grow-in holds the incoming picture (0.87-0.92 on a swipe reel); a frame from elsewhere does not (0.62 at most)."""
    h, w = X.shape
    best = -1.0
    for sc in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        Ys = _shrink(Y, sc)
        hh, ww = Ys.shape
        for oy in range(-hh // 2, h - hh // 2 + 1, max(2, h // 24)):
            for ox in range(-ww // 2, w - ww // 2 + 1, max(2, w // 24)):
                y0, x0, y1, x1 = max(0, oy), max(0, ox), min(h, oy + hh), min(w, ox + ww)
                if (y1 - y0) * (x1 - x0) < 0.2 * h * w:
                    continue
                a = X[y0:y1, x0:x1].ravel()
                b = Ys[y0 - oy:y1 - oy, x0 - ox:x1 - ox].ravel()
                if a.std() < 0.01 or b.std() < 0.01:
                    continue
                best = max(best, float(np.corrcoef(a, b)[0, 1]))
    return best


def join_faults(g, d, cuts, merged, mean, fps, flashes, holds, findings, soft=()):
    """Frames at a cut that belong to neither shot: a one-frame flash on the join, or a stray frame from elsewhere.

    Two kinds: two cut-sized changes within two frames (the frames between them are a shot of one or two frames),
    and a cut where the frame just before or just after it jumps far more than the rest of its own shot moves (a
    frame from the wrong place in the clip). Returns the indices of the odd frames.
    """
    n = len(d)
    t = lambda i: round(i / fps, 3)
    slack = 2 / fps
    raw = set(cuts)
    odd = []
    for c in merged:
        close = sorted(i for i in raw if c <= i <= c + 2)
        frames = []
        if len(close) >= 2:
            frames = list(range(close[0], close[-1]))
        else:
            after = d[c + 2:c + 9]
            before = d[max(1, c - 8):max(1, c - 1)]
            if len(after) < 3 or len(before) < 3:
                continue
            # Both shots' own motion: a jump has to stand out from each (a dissolve or a wipe into the cut moves a lot)
            calm = max(0.03, 4 * float(np.median(after)) + 0.005, 4 * float(np.median(before)) + 0.005)
            calm_a = max(0.03, 4 * float(np.median(before)) + 0.005)
            calm_b = max(0.03, 4 * float(np.median(after)) + 0.005)
            # ... and the step on the other side of the cut is ordinary: a transition moves on both sides of it
            if c + 1 < n and d[c + 1] > calm and d[c - 1] <= calm_a:
                # the first frame after the cut is not like the rest of its shot
                if float(np.abs(g[c] - g[min(n - 1, c + 2)]).mean()) > 0.6 * d[c + 1]:
                    frames = [c]
            if not frames and c - 2 >= 1 and d[c - 1] > calm and (c + 1 >= n or d[c + 1] <= calm_b):
                if float(np.abs(g[c - 1] - g[c - 3 if c >= 3 else 0]).mean()) > 0.6 * d[c - 1]:
                    frames = [c - 1]
        if not frames:
            continue
        # A frame that is a mix of the frames around it is a dissolve or a dip (planned, or at worst soft), not a
        # stray frame: on 139 real edits every dissolve and dip came within 0.11 of a mix, every planted fault 0.42 off.
        A, B = g[max(0, frames[0] - 1)], g[min(n - 1, frames[-1] + 1)]
        D = (A - B).ravel()
        ab = float(np.abs(D).mean())
        if ab > 0:
            mixes = []
            for x in frames:
                X = g[x]
                w = float(np.clip(np.dot((X - B).ravel(), D) / (np.dot(D, D) + 1e-9), 0, 1))
                mixes.append(float(np.abs(X - (w * A + (1 - w) * B)).mean()) / ab)
            if max(mixes) < 0.2:
                continue
        # A frame of a slide-in or a grow-in holds the incoming picture, moved or smaller: planned, not a stray frame
        settled = min(n - 1, frames[-1] + 6)
        if all(holds_incoming(g[x], g[settled]) >= 0.8 for x in frames):
            continue
        a = frames[0]
        if any(abs(t(a) - f) <= slack for f in flashes) or inside(t(a), t(frames[-1]), holds, slack):
            continue
        odd.extend(frames)
        m = float(mean[frames].mean())
        kind = "white" if m > 0.85 else "black" if m < 0.08 else "different"
        what = (f"{len(frames)} {kind} frame(s) on the cut at {t(c)} s that belong to neither shot" if len(close) >= 2
                else f"frame {a} at the cut at {t(c)} s does not match the shot it sits in (a stray frame from another "
                     f"part of the clip, or a frame left over from the last shot)")
        findings.append(dict(level="P1", code="join_frame", t=t(a), t_end=t(frames[-1]), what=what,
                             fix=f"trim frame(s) {', '.join(map(str, frames))} from the join, or pass --flashes {t(a)} if "
                                 "it is a planned flash; look at the strip for this cut in cuts_NN.png"))
    return odd


def moving_part(g, frame_size):
    """The box, in frame pixels, that holds almost all the change from frame to frame, when it is clearly smaller
    than the frame (a split screen, a picture in picture); None when the movement is spread over the frame."""
    act = np.abs(np.diff(g, axis=0)).mean(axis=0)            # per pixel: mean change per frame
    if act.mean() < 1e-4:
        return None
    box = []
    for prof in (act.mean(axis=0), act.mean(axis=1)):        # columns, then rows
        on = np.flatnonzero(prof > 0.25 * prof.max())
        box.append((int(on[0]), int(on[-1]) + 1, len(prof)))
    (x0, x1, gw), (y0, y1, gh) = box
    # a split screen: the moving part runs across the whole width or height, and covers at most three quarters
    full = (x1 - x0) >= 0.95 * gw or (y1 - y0) >= 0.95 * gh
    if not full or (x1 - x0) * (y1 - y0) > 0.75 * gw * gh:
        return None
    inside_ = act[y0:y1, x0:x1].mean()
    rest = (act.sum() - act[y0:y1, x0:x1].sum()) / max(1, act.size - (x1 - x0) * (y1 - y0))
    if rest > 0.2 * inside_:
        return None
    # ...and the still part shows something (text, a chat, a face), not bars or a plain background
    mask = np.ones(act.shape, bool)
    mask[y0:y1, x0:x1] = False
    if g.mean(axis=0)[mask].std() < 0.06:
        return None
    fw, fh = frame_size
    sx, sy = fw / gw, fh / gh
    x, y = int(x0 * sx) // 2 * 2, int(y0 * sy) // 2 * 2
    return x, y, min(fw - x, int(math.ceil(x1 * sx)) - x), min(fh - y, int(math.ceil(y1 * sy)) - y)


def picture(g, fps, args, findings):
    n = len(g)
    t = lambda i: round(i / fps, 3)
    mean = g.mean(axis=(1, 2))
    std = g.std(axis=(1, 2))
    d = np.r_[0.0, np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))]   # d[i]: change from frame i-1 to i
    holds, flashes = parse_ranges(args.holds), [a for a, _ in parse_ranges(args.flashes)]
    slack = 2 / fps

    med = np.array([np.median(d[max(1, i - 6): i + 7]) for i in range(n)])
    pops = []
    for i in range(1, n - 1):
        a_, b_ = d[i], d[i + 1]
        c = float(np.abs(g[i + 1] - g[i - 1]).mean())
        if min(a_, b_) > max(0.03, 3 * med[i]) and c < 0.4 * min(a_, b_):
            if any(abs(t(i) - f) <= slack for f in flashes):
                continue
            pops.append(i)
            kind = "white" if mean[i] > 0.85 else "black" if mean[i] < 0.08 else "different"
            findings.append(dict(level="P1", code="one_frame_flash", t=t(i), t_end=t(i),
                                 what=f"one {kind} frame between two similar ones (a glitch or a stray frame)",
                                 fix=f"remove frame {i}, or pass --flashes {t(i)} if it is a planned flash"))

    cut_thr = np.maximum(0.08, 5 * med)
    cuts = [i for i in range(1, n) if d[i] > cut_thr[i] and i not in pops and i - 1 not in pops]
    merged = []
    for i in cuts:
        if not merged or i - merged[-1] > 2:
            merged.append(i)
    soft = soft_cuts(g, fps, merged)
    joins = join_faults(g, d, cuts, merged, mean, fps, flashes, holds, findings, soft)
    merged = sorted(merged + soft)

    black = (mean < 0.06) & (std < 0.03)
    white = (mean > 0.94) & (std < 0.03)
    for name, mask, word in (("black", black, "black"), ("white", white, "white")):
        for a, b in runs(mask):
            t0, t1 = t(a), t((b - 1))
            if any(abs(t0 - f) <= slack for f in flashes) or inside(t0, t1, holds, slack):
                continue
            if b - a == 1 and a in pops:
                continue
            if b - a <= 2 and any(a <= j < b for j in joins):
                continue    # reported as a frame at a join
            if a == 0:
                findings.append(dict(level="P1", code=f"{name}_first_frame", t=t0, t_end=t1,
                                     what=f"the video opens on {b} {word} frame(s): the thumbnail and the first look are {word}",
                                     fix="start on a picture; fade up from it, not from " + word))
            elif b == n and name == "black":
                if (b - a) / fps > 1.5:
                    findings.append(dict(level="P2", code="black_end", t=t0, t_end=t1,
                                         what=f"{(b - a) / fps:.1f} s of black at the end",
                                         fix="shorten the tail to under 1 s unless it is wanted"))
            else:
                lvl = "P1" if b - a >= 2 or name == "black" else "P2"
                findings.append(dict(level=lvl, code=f"{name}_frames", t=t0, t_end=t1,
                                     what=f"{b - a} {word} frame(s) in the middle",
                                     fix=(f"if not planned, cut them; if planned (a dip, an iris), pass --holds {t0}-{t1}" if b - a > 1
                                          else f"if not a planned flash, cut it or pass --flashes {t0}")))

    still = d < STILL
    still[0] = still[1] if n > 1 else False
    for a, b in runs(still):
        a0 = max(a - 1, 0)
        sec = (b - a0) / fps
        t0, t1 = t(a0), t(b - 1)
        if sec < 1.0 or inside(t0, t1, holds, 0.3):
            continue
        if b == n and sec >= 2.0:
            findings.append(dict(level="P1", code="still_end", t=t0, t_end=t1,
                                 what=f"the picture stops moving for the last {sec:.1f} s",
                                 fix="end the video sooner, or hold an end card on purpose and pass --holds"))
        elif sec >= 3.0:
            findings.append(dict(level="P1", code="still_long", t=t0, t_end=t1,
                                 what=f"nothing on screen changes for {sec:.1f} s",
                                 fix="add movement or cut it shorter; if it is a designed hold, pass --holds"))
        elif sec >= 1.5 and b < n:
            findings.append(dict(level="P2", code="still", t=t0, t_end=t1,
                                 what=f"a still stretch of {sec:.1f} s",
                                 fix="fine for a title or logo hold; check it is wanted"))

    moving = np.zeros(n, bool)
    moving[1:-1] = (d[:-2] > MOVING) & (d[2:] > MOVING)
    dupes = [i for i in range(1, n - 1) if moving[i] and d[i] < DUPE]
    n_moving = int(moving.sum())
    if len(dupes) >= 3 and n_moving and len(dupes) / n_moving > 0.05:
        findings.append(dict(level="P2", code="repeated_frames", t=t(dupes[0]), t_end=t(dupes[-1]),
                             what=f"{len(dupes)} repeated frames while the picture moves ({100 * len(dupes) / n_moving:.0f}% of moving frames): "
                                  f"motion steps or stutters; pattern: {cadence(d, fps)}",
                             fix="a steady one-in-N pattern through a whole clip comes from a frame-rate change, in the source "
                                 "(old film, animation on twos: leave it) or in the render (deliver at the source rate); "
                                 "a pattern that changes partway marks where another clip, a speed change or a dropped-frame stretch starts: look there"))

    bounds = [0] + merged + [n]
    shots = [(bounds[k + 1] - bounds[k]) / fps for k in range(len(bounds) - 1)]
    blank = black | white
    short = [round(bounds[k] / fps, 2) for k, s in enumerate(shots)
             if s < 0.25 and 0 < k < len(shots) - 1 and not blank[bounds[k]:bounds[k + 1]].all()
             and not any(abs(bounds[k] / fps - f) <= slack for f in flashes)
             and not inside(bounds[k] / fps, bounds[k + 1] / fps, holds, slack)]
    if short:
        findings.append(dict(level="P2", code="flash_shot", t=short[0], t_end=short[-1],
                             what=f"{len(short)} shot(s) under 0.25 s, at {', '.join(map(str, short[:6]))} s",
                             fix="check each is a planned flash cut and not a leftover frame"))

    if args.type in ("reel", "promo"):
        first = int(round(fps))
        head = slice(0, min(first, n))
        if (d[1:first + 1] < STILL).all() or (mean[head] < 0.06).all() or (mean[head] > 0.94).all():
            findings.append(dict(level="P1", code="slow_open", t=0.0, t_end=t(min(first, n - 1)),
                                 what="nothing moves in the first second (or it is blank): on a feed this is where people "
                                      "decide to stay",
                                 fix="open on the strongest moving picture; put any title over it"))

    loop = None
    if args.loop:
        seam = float(np.abs(g[0] - g[-1]).mean())
        steps = [float(d[-1]), float(d[1])]
        ref = max(steps)
        # The first frame is a key frame and the last is not, so the same picture twice differs by the encoder's noise
        # (0.0012 on a striped scroll at CRF 18): a seam under a quarter of a normal step is the same picture.
        if ref > MOVING and seam < max(DUPE, 0.25 * ref):
            state = "first frame shows twice"
            findings.append(dict(level="P1", code="loop_repeat", t=t(n - 1), t_end=t(n - 1),
                                 what="the last frame equals the first, so one picture shows twice on every loop (a stutter)",
                                 fix="render up to one frame before the full length: the picture at the full length is the first frame"))
        elif seam > 2.5 * ref + 0.01:
            state = "visible jump"
            findings.append(dict(level="P1", code="loop_jump", t=t(n - 1), t_end=t(n - 1),
                                 what=f"the loop jumps at the seam (change {seam:.3f} against {ref:.3f} for a normal step)",
                                 fix="make the picture at the full length equal the first frame"))
        else:
            state = "seamless"
        loop = {"seam_change": round(seam, 4), "normal_steps": [round(s, 4) for s in steps], "state": state}

    part = None if args.region else moving_part(g, args.frame_size)
    if part:
        x, y, w, h = part
        findings.append(dict(level="P2", code="motion_in_part", t=0.0, t_end=t(n - 1),
                             what=f"almost all the movement is inside {w}x{h} at {x},{y}; the rest of the frame barely moves "
                                  "(a split screen or a picture in picture?), so cuts and still stretches in that part are "
                                  "under-counted",
                             fix=f"if that part is the edit, run again with --region {x},{y},{w},{h}"))

    longest_still = max([(b - max(a - 1, 0)) / fps for a, b in runs(still)] or [0])
    return {
        "frames": n,
        "cuts": [t(i) for i in merged],
        "soft_cuts": [t(i) for i in soft],
        "cuts_per_minute": round(len(merged) / (n / fps) * 60, 1) if n else 0,
        "shot_seconds": {"shortest": round(min(shots), 2), "median": round(float(np.median(shots)), 2),
                         "longest": round(max(shots), 2)},
        "still_share": round(float(still.mean()), 3),
        "longest_still_seconds": round(longest_still, 2),
        "black_frames": int(black.sum()), "white_frames": int(white.sum()),
        "one_frame_flashes": [t(i) for i in pops],
        "join_faults": [t(i) for i in joins],
        "_cut_idx": merged, "_odd_idx": joins,
        "repeated_frames_in_motion": len(dupes),
        "loop": loop,
    }


# ------------------------------------------------------------------ sound
def sound(video, info, args, findings):
    a = info["audio"]
    if not a:
        if args.audio == "required":
            findings.append(dict(level="P0", code="no_audio", t=0, t_end=0, what="the file has no audio track",
                                 fix="mux the mix into the file; check -map and -an in the render command"))
        elif args.audio == "any":
            findings.append(dict(level="P1", code="no_audio", t=0, t_end=0, what="the file has no audio track",
                                 fix="if silence is not intended, mux the mix in; pass --audio none if it is"))
        return None
    r = run(["ffmpeg", "-v", "info", "-nostdin", "-i", video, "-map", "0:a:0", "-af",
             "silencedetect=noise=-50dB:d=0.5,loudnorm=print_format=json", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[0-9.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[0-9.]+)", r.stderr)]
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    ln = json.loads(m.group(0)) if m else {}
    num = lambda k: float(ln[k]) if k in ln and ln[k] not in ("-inf", "inf") else None
    lufs, tp, lra = num("input_i"), num("input_tp"), num("input_lra")
    dur = info["duration"]
    silences = []
    for k, s in enumerate(starts):
        e = ends[k] if k < len(ends) else dur
        silences.append((round(max(s, 0), 2), round(min(e, dur), 2)))

    if lufs is None or lufs < -60:
        findings.append(dict(level="P1", code="silent_track", t=0, t_end=round(dur, 2),
                             what="the audio track is there but silent", fix="check the mix was written to the file"))
    else:
        if abs(lufs - args.loudness) > 2:
            findings.append(dict(level="P1", code="loudness", t=0, t_end=round(dur, 2),
                                 what=f"loudness {lufs:.1f} LUFS against a target of {args.loudness:g}",
                                 fix=f"normalize the final mix once to {args.loudness:g} LUFS (EditAtlas: audio-loudness-normalization)"))
        if tp is not None and tp > 0:
            findings.append(dict(level="P0" if tp > 1 else "P1", code="clipping", t=0, t_end=round(dur, 2),
                                 what=f"true peak {tp:+.1f} dBTP: the sound clips",
                                 fix="lower the gain or add a limiter with a ceiling of -1 dBTP"))
        elif tp is not None and tp > -1:
            findings.append(dict(level="P1", code="true_peak", t=0, t_end=round(dur, 2),
                                 what=f"true peak {tp:+.1f} dBTP: platforms that re-encode will clip it",
                                 fix="limit to -1 dBTP"))
        for s, e in silences:
            if e - s >= 2 and s > 0.3 and e < dur - 0.3:
                findings.append(dict(level="P1", code="dead_air", t=s, t_end=e,
                                     what=f"{e - s:.1f} s of silence in the middle",
                                     fix="fill it with music or room tone, or cut it"))
            elif s <= 0.05 and e >= 1.0 and e < dur - 0.3:
                findings.append(dict(level="P2", code="silent_start", t=s, t_end=e,
                                     what=f"the sound starts only at {e:.1f} s",
                                     fix="start sound on the first frame unless the silence is meant"))
    if a["duration"] and dur - a["duration"] > 0.5:
        findings.append(dict(level="P1", code="audio_short", t=round(a["duration"], 2), t_end=round(dur, 2),
                             what=f"the audio ends {dur - a['duration']:.1f} s before the picture",
                             fix="extend or loop the music, or pad with silence on purpose (apad)"))

    tail = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-sseof", "-0.6", "-i", video, "-vn", "-ac", "1",
                           "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(tail, np.float32)
    end_db = None
    if len(x) > 2000:
        last = x[-480:]
        rms = lambda y: 20 * math.log10(float(np.sqrt(np.mean(y.astype(np.float64) ** 2))) + 1e-9)
        end_db = round(rms(last), 1)
        if end_db > -30 and end_db > rms(x) - 6:
            findings.append(dict(level="P2", code="abrupt_end", t=round(dur - 0.03, 2), t_end=round(dur, 2),
                                 what=f"the sound is still at {end_db} dBFS in the last 30 ms: it stops abruptly",
                                 fix="fade the music out over 1 to 2 s, ending on a phrase"))
    return {"lufs": lufs, "true_peak_dbtp": tp, "loudness_range": lra, "target_lufs": args.loudness,
            "silences": silences, "last_30ms_dbfs": end_db, **a}


def momentary(path):
    """Momentary loudness (LUFS, 400 ms window) every 100 ms from 0 s, from FFmpeg's ebur128 filter."""
    r = run(["ffmpeg", "-v", "info", "-nostdin", "-i", path, "-map", "0:a:0", "-af", "ebur128", "-f", "null", "-"])
    if r.returncode != 0:
        die(f"cannot read the audio in {path}: " + (r.stderr.strip().splitlines() or ["no output"])[-1])
    values = [float(m) for m in re.findall(r"t:\s*[0-9.]+\s+TARGET:.*?M:\s*(-?[0-9.]+|-?inf)", r.stderr)
              if m not in ("inf", "-inf")]
    return np.array(values, dtype=np.float64)


def balance(voice_path, music_path, info, findings):
    """How far the music sits under the voice while someone speaks, from the two tracks as placed in the mix."""
    voice, music = momentary(voice_path), momentary(music_path)
    for name, x in (("voice", voice), ("music", music)):
        if abs(len(x) / 10 - info["duration"]) > 0.5:
            findings.append(dict(level="P2", code="stem_length", t=0, t_end=round(info["duration"], 2),
                                 what=f"the {name} track lasts {len(x) / 10:.1f} s, the video {info['duration']:.1f} s",
                                 fix="pass each track as it sits in the mix, starting at 0 s, so times line up"))
    n = min(len(voice), len(music))
    voice, music = voice[:n], music[:n]
    heard = voice[voice > -70]
    if len(heard) < 20:
        return {"speech_seconds": 0, "note": "too little voice to measure"}
    ref = float(np.percentile(heard, 90))
    speech = voice > max(-60.0, ref - 10)
    seconds = round(float(speech.sum()) / 10, 1)
    if seconds < 2:
        return {"speech_seconds": seconds, "note": "under 2 s of speech: not measured"}
    voice_level = float(np.median(voice[speech]))
    under = music[speech]
    played = under[under > -70]
    times = np.flatnonzero(speech) / 10
    t0, t1 = round(float(times[0]), 1), round(float(times[-1]) + 0.1, 1)
    result = {"speech_seconds": seconds, "voice_lufs": round(voice_level, 1),
              "music_under_speech_share": round(len(played) / len(under), 2)}
    between = music[~speech]
    between = between[between > -70]
    if len(between):
        result["music_between_speech_lufs"] = round(float(np.median(between)), 1)
    if len(played) < len(under) / 2:
        result["note"] = "the music is off for most of the speech"
        return result
    gap = voice_level - float(np.median(played))
    result.update(music_under_speech_lufs=round(voice_level - gap, 1), gap_lu=round(gap, 1))
    if gap > BED_BURIED:
        findings.append(dict(level="P1", code="music_buried", t=t0, t_end=t1,
                             what=f"the music sits {gap:.0f} LU under the voice while someone speaks: on a phone it is gone",
                             fix="raise the music bed to 10-16 LU under the voice; set it once, not a low gain, then "
                                 "ducking, then a loudness pass on top"))
    elif gap < BED_MASKS:
        findings.append(dict(level="P1", code="music_masks_voice", t=t0, t_end=t1,
                             what=(f"the music is only {gap:.0f} LU under the voice" if gap >= 0.5 else
                                   f"the music is {-gap:.0f} LU louder than the voice" if gap <= -0.5 else
                                   "the music is as loud as the voice") + ": it covers the words",
                             fix="lower or duck the music to 10-16 LU under the voice"))
    return result


# ------------------------------------------------------------------ text
def count_words(text):
    return len([w for w in re.split(r"\s+", text or "") if re.search(r"\w", w)])


def _clock(x):
    m = re.match(r"(?:(\d+):)?(\d+):(\d+(?:[.,]\d+)?)", x.strip())
    if not m:
        die(f"cannot read the time '{x}' in the captions file.")
    h, mi, sec = m.groups()
    return int(h or 0) * 3600 + int(mi) * 60 + float(sec.replace(",", "."))


def read_text_layers(path, info):
    """Text items: text, at, dur, size (font size in pixels of a frame `width` wide, or None), y (centre, 0..1, or
    None), track. From an EditAtlas project.json (editatlas-project/1), an .srt or .vtt file (timing only) or an .ass
    file (timing and font size). Returns (items, width the sizes are measured against, source kind)."""
    p = Path(path)
    if not p.is_file():
        die(f"no such file: {path}. --text takes the edit's project.json or a captions file (.srt, .vtt, .ass).")
    raw = p.read_text(encoding="utf-8-sig", errors="replace").replace("\r", "")
    width = info["width"] or 1080
    items = []
    suffix = p.suffix.lower()
    if suffix == ".json":
        try:
            pj = json.loads(raw)
        except ValueError:
            die(f"{path} is not JSON. --text takes an EditAtlas project.json or a captions file.")
        if isinstance(pj, dict) and isinstance(pj.get("project"), dict):
            pj = pj["project"]          # a versions/vN.json file
        canvas = pj.get("canvas") or {}
        width = canvas.get("width") or width
        styles = pj.get("styles") or {}
        for tr in pj.get("tracks") or []:
            if tr.get("kind") != "text" or tr.get("hidden"):
                continue
            for it in tr.get("items") or []:
                st = dict(styles.get(it.get("style"), {}) or {})
                st.update(it)
                if float(st.get("opacity", 1) or 0) == 0:
                    continue
                items.append({"text": str(st.get("text", "")), "at": float(st.get("at", 0)),
                              "dur": float(st.get("dur", 0)), "size": float(st.get("size", 64)),
                              "y": None if it.get("parent") else float(st.get("y", 0.75)),
                              "track": tr.get("id", "T"), "synced": bool(it.get("words"))})
        return items, float(width), "project"
    if suffix in (".srt", ".vtt"):
        for block in re.split(r"\n\s*\n", raw):
            m = re.search(r"([\d:.,]+)\s*-->\s*([\d:.,]+)", block)
            if not m:
                continue
            text = re.sub(r"<[^>]+>", "", " ".join(l.strip() for l in block[m.end():].strip().splitlines()))
            a, b = _clock(m.group(1)), _clock(m.group(2))
            items.append({"text": text, "at": a, "dur": b - a, "size": None, "y": None, "track": "captions",
                          "synced": False})
        return items, float(width), "captions"
    if suffix == ".ass":
        play = {k: float(v) for k, v in re.findall(r"^PlayRes([XY]):\s*([\d.]+)", raw, re.M)}
        sizes, sfmt, efmt = {}, None, None
        section = ""
        for line in raw.splitlines():
            if line.startswith("["):
                section = line.strip().lower()
            elif line.startswith("Format:"):
                cols = [x.strip() for x in line[7:].split(",")]
                if "styles" in section:
                    sfmt = cols
                elif "events" in section:
                    efmt = cols
            elif line.startswith("Style:") and sfmt and "Fontsize" in sfmt:
                vals = [x.strip() for x in line[6:].split(",")]
                sizes[vals[sfmt.index("Name")]] = float(vals[sfmt.index("Fontsize")])
            elif line.startswith("Dialogue:") and efmt:
                rec = dict(zip(efmt, [v.strip() for v in line[9:].split(",", len(efmt) - 1)]))
                body = rec.get("Text", "")
                fs = sizes.get(rec.get("Style"))
                m = re.search(r"\\fs(\d+(?:\.\d+)?)", body)
                if m:
                    fs = float(m.group(1))
                text = re.sub(r"\{[^}]*\}", "", body).replace("\\N", " ").replace("\\n", " ")
                a, b = _clock(rec["Start"]), _clock(rec["End"])
                items.append({"text": text, "at": a, "dur": b - a, "size": fs, "y": None, "track": "captions",
                              "synced": False})
        # Font sizes in an .ass file are in script pixels: PlayResY tall, PlayResX (or the same shape as the video) wide.
        resx = play.get("X") or (play.get("Y", 288) * (info["width"] or 16) / (info["height"] or 9))
        return items, float(resx), "captions"
    die(f"cannot read text layers from {path}: give a project.json, .srt, .vtt or .ass file.")


def text_census(path, info, findings, portrait):
    """Text too small for a phone, on screen too briefly to read, or under the platform buttons."""
    items, width, kind = read_text_layers(path, info)
    dur = info["duration"]
    fail_px, warn_px = TEXT_FAIL_PX * width / PHONE_W, TEXT_WARN_PX * width / PHONE_W
    by_track = {}
    for it in items:
        by_track.setdefault(it["track"], []).append(it)
    for lst in by_track.values():
        lst.sort(key=lambda x: x["at"])
        for k, it in enumerate(lst):
            prev_end = lst[k - 1]["at"] + lst[k - 1]["dur"] if k else -9.0
            nxt = lst[k + 1]["at"] if k + 1 < len(lst) else 9e9
            # A running caption follows the speech, one short cue straight after another: it is heard as it is read,
            # so the reading-time rule does not apply to each cue.
            # A text that overlaps another on its track is a separate card, not a running caption.
            butt = lambda gap: -0.05 <= gap <= 0.1
            it["running"] = it["synced"] or (count_words(it["text"]) <= 3 and
                                              (butt(it["at"] - prev_end) or butt(nxt - (it["at"] + it["dur"]))))
    rows, flagged = [], {"text_small": [], "text_brief": [], "text_unsafe": []}
    for it in items:
        words = count_words(it["text"])
        if not words or it["at"] >= dur:
            continue
        held = max(0.0, min(it["at"] + it["dur"], dur) - it["at"])
        need = READ_BASE + READ_PER_WORD * words
        row = {"text": it["text"][:80], "at": round(it["at"], 2), "dur": round(held, 2), "words": words,
               "needs": round(need, 2), "running_caption": it["running"]}
        if it["size"]:
            row["size_px"] = round(it["size"], 1)
            row["phone_px"] = round(it["size"] * PHONE_W / width, 1)
            if held >= 0.6 and it["size"] < warn_px:
                flagged["text_small"].append((it, "P1" if it["size"] < fail_px else "P2", row))
        near_end = it["at"] + it["dur"] >= dur - 0.3
        if held < need and not it["running"] and not near_end:
            flagged["text_brief"].append((it, "P1" if held < 0.6 * need else "P2", row))
        if portrait and it["y"] is not None and (it["y"] > 1 - SAFE_BOTTOM or it["y"] < SAFE_TOP):
            flagged["text_unsafe"].append((it, "P1", row))
        rows.append(row)
    for code, lst in flagged.items():
        lst.sort(key=lambda x: x[0]["at"])
        shown = lst if len(lst) <= 5 else lst[:4]
        for it, lvl, row in shown:
            q = f"'{row['text'][:40]}'"
            if code == "text_small":
                what = (f"{q} is {row['size_px']:g} px on a {width:g} px wide frame, {row['phone_px']} px on a phone 360 px "
                        f"wide (under {TEXT_FAIL_PX if lvl == 'P1' else TEXT_WARN_PX} px is hard to read)")
                fix = f"make it at least {math.ceil(warn_px)} px (font size), or crop in so it reads"
            elif code == "text_brief":
                what = f"{q} ({row['words']} words) is on screen {row['dur']:.2f} s; reading it needs about {row['needs']:.1f} s"
                fix = f"hold it to {row['needs']:.1f} s or cut words"
            else:
                what = f"{q} sits at {100 * it['y']:.0f}% of the height, under the platform buttons and captions"
                fix = "move it inside the dashed lines (15% from the top, 25% from the bottom)"
            findings.append(dict(level=lvl, code=code, t=round(it["at"], 2), t_end=round(it["at"] + row["dur"], 2),
                                 what=what, fix=fix))
        if len(lst) > len(shown):
            rest = lst[len(shown):]
            findings.append(dict(level=min(x[1] for x in rest), code=code,
                                 t=round(rest[0][0]["at"], 2), t_end=round(rest[-1][0]["at"], 2),
                                 what=f"{len(rest)} more texts like this, at "
                                      + ", ".join(f"{x[0]['at']:.1f}" for x in rest[:10])
                                      + (" ..." if len(rest) > 10 else "") + " s",
                                 fix="the same change for each; check.json lists every text under text.items"))
    return {"source": kind, "frame_width": width, "items": rows,
            "min_font_px": {"fail": round(fail_px, 1), "warn": round(warn_px, 1)},
            "running_captions": sum(1 for r in rows if r["running_caption"]),
            "counts": {k: len(v) for k, v in flagged.items()}}


# ------------------------------------------------------------------ sheets
def frames_at(video, idx, w, h):
    """RGB frames by decoded index, in one ffmpeg pass."""
    idx = sorted(set(int(i) for i in idx))
    if not idx:
        return {}
    def tree(terms):
        # FFmpeg's expression parser nests a chain of + one level per term and fails past about 100 frames ("Cannot
        # allocate memory"), which left long videos without sheets; a balanced sum stays a few levels deep.
        if len(terms) == 1:
            return terms[0]
        mid = len(terms) // 2
        return f"({tree(terms[:mid])}+{tree(terms[mid:])})"
    expr = tree([f"eq(n\\,{i})" for i in idx])
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-an", *passthrough(), "-vf",
                        f"select='{expr}',scale={w}:{h}:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                       capture_output=True)
    size = w * h * 3
    got = [np.frombuffer(r.stdout[k * size:(k + 1) * size], np.uint8).reshape(h, w, 3)
           for k in range(len(r.stdout) // size)]
    return dict(zip(idx, got))


def draw_sheet(tiles, out, cols, guides):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    tiles = [(img, lab) for img, lab in tiles if img is not None]
    if not tiles:
        return None
    h, w = tiles[0][0].shape[:2]
    rows = (len(tiles) + cols - 1) // cols
    s = Image.new("RGB", (w * min(cols, len(tiles)) + 4 * (min(cols, len(tiles)) - 1), (h + 4) * rows), (24, 24, 24))
    for k, (img, lab) in enumerate(tiles):
        im = Image.fromarray(img)
        dr = ImageDraw.Draw(im, "RGBA")
        if guides:
            for y in (int(h * SAFE_TOP), int(h * (1 - SAFE_BOTTOM))):
                for x in range(0, w, 8):
                    dr.line([(x, y), (x + 4, y)], fill=(255, 0, 200, 200))
        dr.rectangle([0, 0, 8 + 6 * len(lab), 13], fill=(0, 0, 0, 200))
        dr.text((3, 1), lab, fill=(255, 255, 255))
        s.paste(im, ((k % cols) * (w + 4), (k // cols) * (h + 4)))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    s.save(out)
    return str(out)


def tile_size(info, width):
    w0, h0 = info["width"] or 16, info["height"] or 9
    if abs(info["rotation"]) in (90, 270):
        w0, h0 = h0, w0
    return width, max(2, int(round(width * h0 / w0 / 2) * 2))


def strip_picks(cuts, odd, n, cap):
    """Which cuts get a strip: those with a fault at the join first, then evenly spread over the rest, at most cap."""
    if cap <= 0 or not cuts:
        return []
    bad = [c for c in cuts if any(c - 2 <= j <= c + 1 for j in odd)]
    rest = [c for c in cuts if c not in bad]
    room = max(0, cap - len(bad))
    if len(rest) > room:
        rest = [rest[int(k * len(rest) / room)] for k in range(room)] if room else []
    return sorted(bad[:cap] + rest)


def strip_frames(c, fps, n):
    """Six frames around the cut whose first new frame is c: the two last frames before the join, the two first after
    it, and one about 1/12 s further out on each side. At 24-30 fps that is six frames in a row, which is what it takes
    to see a one-frame fault; plain 1/12 s steps would skip the frame it sits on."""
    s = max(2, int(round(fps / 12)))
    return [i for i in (c - 2 - (s - 1), c - 2, c - 1, c, c + 1, c + 1 + (s - 1)) if 0 <= i < n]


def sheets(video, info, n, fps, findings, out, every, before=None, cuts=(), odd=(), strips=16):
    portrait = (tile_size(info, 100)[1] > 100)
    w, h = tile_size(info, 360 if portrait else 480)
    dur = n / fps
    step = every or max(0.5, round(dur / 36 * 2) / 2)
    idx = sorted(set([0] + [min(n - 1, int(round(k * step * fps))) for k in range(1, int(dur / step) + 1)] + [n - 1]))
    near, tag = [], {}
    for f in findings:
        a = int(round(f["t"] * fps))
        b = int(round(f.get("t_end", f["t"]) * fps))
        if b - a > 0.8 * n or f["code"] in ("size", "fps", "pix_fmt", "pixel_aspect", "rotation", "variable_fps",
                                            "no_audio", "duration"):
            continue   # about the whole file: frames show nothing
        for i in sorted({a - 1, a, a + 1, (a + b) // 2, b}):
            if 0 <= i < n:
                near.append(i)
        tag.setdefault(a, f["code"])
    picks = strip_picks(list(cuts), list(odd), n, strips)
    sw, shh = tile_size(info, 150 if portrait else 200)
    strip_idx = sorted({i for c in picks for i in strip_frames(c, fps, n)})
    got = frames_at(video, idx + near, w, h)
    sgot = frames_at(video, strip_idx, sw, shh) if strip_idx else {}
    lab = lambda i: f"{i / fps:.2f}s f{i}"
    paths = []
    per = 12 if portrait else 9
    cols = 6 if portrait else 3
    for k in range(0, len(idx), per):
        p = draw_sheet([(got.get(i), lab(i)) for i in idx[k:k + per]], Path(out) / f"overview_{k // per + 1:02d}.png",
                       cols, portrait)
        if p:
            paths.append(p)
    cut_paths = []
    per_sheet = 4 if portrait else 8
    for k in range(0, len(picks), per_sheet):
        tiles = []
        for c in picks[k:k + per_sheet]:
            row = strip_frames(c, fps, n)
            row = row + [None] * (6 - len(row))
            for i in row:
                if i is None:
                    tiles.append((np.full((shh, sw, 3), 24, np.uint8), ""))
                else:
                    mark = " CUT" if i == c else (" odd" if i in odd else "")
                    tiles.append((sgot.get(i), f"{i / fps:.2f}s f{i}{mark}"))
        cp = draw_sheet(tiles, Path(out) / f"cuts_{k // per_sheet + 1:02d}.png", 6, False)
        if cp:
            cut_paths.append(cp)
    fp = None
    if near:
        fp = draw_sheet([(got.get(i), lab(i) + (" " + tag[i] if i in tag else "")) for i in sorted(set(near))[:60]],
                        Path(out) / "findings.png",
                        6 if portrait else 4, portrait)
    ba = None
    if before:
        bv = before.get("video")
        if bv and Path(bv).is_file():
            binfo = probe(bv)
            bfps = binfo["fps"]
            times = [i / fps for i in idx][:12]
            bgot = frames_at(bv, [min(int(round(x * bfps)), int(binfo["duration"] * bfps) - 1) for x in times], w, h)
            tiles = []
            for x in times:
                tiles.append((bgot.get(min(int(round(x * bfps)), int(binfo["duration"] * bfps) - 1)), f"before {x:.2f}s"))
                tiles.append((got.get(min(n - 1, int(round(x * fps)))), f"now {x:.2f}s"))
            ba = draw_sheet(tiles, Path(out) / "before_after.png", 6 if portrait else 4, portrait)
    return {"overview": paths, "findings": fp, "before_after": ba, "cuts": cut_paths, "every_seconds": step,
            "tile": [w, h], "safe_area_marked": portrait,
            "cut_strips": {"cuts": len(cuts), "shown": len(picks), "times": [round(c / fps, 3) for c in picks],
                           "sampled": len(picks) < len(cuts)}}


# ------------------------------------------------------------------ main
def compare(before, findings):
    old = before.get("findings", [])
    same = lambda f, o: f["code"] == o["code"] and abs(f["t"] - o["t"]) <= 0.5
    gone = [o for o in old if not any(same(f, o) for f in findings)]
    still = [f for f in findings if any(same(f, o) for o in old)]
    new = [f for f in findings if not any(same(f, o) for o in old)]
    return {"gone": gone, "still": still, "new": new}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video")
    ap.add_argument("--out", default="work/check")
    ap.add_argument("--expect", help="output size, like 1080x1920")
    ap.add_argument("--fps", type=float, help="output frame rate the edit was planned at")
    ap.add_argument("--duration", type=float, help="planned length in seconds")
    ap.add_argument("--loudness", type=float, default=-14.0, help="target LUFS (online video -14)")
    ap.add_argument("--audio", choices=["required", "none", "any"], default="any")
    ap.add_argument("--loop", action="store_true", help="the video is made to loop")
    ap.add_argument("--holds", help="planned still stretches, seconds: 4-6,12.5-14")
    ap.add_argument("--flashes", help="planned one-frame flashes or black/white frames, seconds: 3.2,9.8")
    ap.add_argument("--every", type=float, help="seconds between overview frames (default: about 36 frames)")
    ap.add_argument("--before", help="check.json of an earlier round, to list what changed")
    ap.add_argument("--voice", help="the voice track as it sits in the mix (from 0 s), with --music")
    ap.add_argument("--music", help="the music track as it sits in the mix (from 0 s), with --voice")
    ap.add_argument("--type", choices=sorted(TYPES), help="the kind of video, which sets what blocks delivery: "
                    "tutorial (or screen recording), talk (talking head), promo (or ad), reel (short-form), film (or story)")
    ap.add_argument("--text", help="the edit's text layers: an EditAtlas project.json, or captions as .srt, .vtt or .ass")
    ap.add_argument("--strips", type=int, default=16, help="most cuts to draw a six-frame strip for (0: none)")
    ap.add_argument("--region", help="measure the picture only inside this box, X,Y,W,H in pixels from the top left: "
                    "the moving part of a split screen or a picture in picture")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    if bool(args.voice) != bool(args.music):
        die("pass --voice and --music together: the voice track and the music track, as they sit in the mix.")
    for stem in (args.voice, args.music):
        if stem and not Path(stem).is_file():
            die(f"no such file: {stem}")
    video = str(Path(args.video).resolve())
    info = probe(video)
    findings = []
    w, h = info["width"], info["height"]
    if abs(info["rotation"]) in (90, 270):
        findings.append(dict(level="P1", code="rotation", t=0, t_end=0,
                             what=f"the picture is stored {w}x{h} with a {info['rotation']} degree rotation flag; some players ignore it",
                             fix="render the rotation into the pixels and drop the flag"))
    if args.expect:
        m = re.match(r"^(\d+)x(\d+)$", args.expect)
        if not m:
            die("write --expect as WIDTHxHEIGHT, like 1080x1920.")
        if (w, h) != (int(m.group(1)), int(m.group(2))):
            findings.append(dict(level="P0", code="size", t=0, t_end=0, what=f"size {w}x{h}, planned {args.expect}",
                                 fix="scale and pad to the planned size in the final render"))
    if info["sar"] not in ("1:1", "0:1", "N/A"):
        findings.append(dict(level="P1", code="pixel_aspect", t=0, t_end=0,
                             what=f"pixel aspect {info['sar']}: players may stretch it",
                             fix="add scale=iw*sar:ih,setsar=1"))
    if info["codec"] == "h264" and info["pix_fmt"] not in ("yuv420p", "yuvj420p"):
        findings.append(dict(level="P1", code="pix_fmt", t=0, t_end=0,
                             what=f"H.264 in {info['pix_fmt']}: many phones and browsers will not play it",
                             fix="add -pix_fmt yuv420p"))
    if args.fps and abs(info["fps"] - args.fps) > 0.05:
        findings.append(dict(level="P0", code="fps", t=0, t_end=0, what=f"{info['fps']} fps, planned {args.fps:g}",
                             fix=f"conform with fps={args.fps:g} before the final encode"))
    if info["fps_declared"] and abs(info["fps_declared"] - info["fps"]) > 0.5:
        findings.append(dict(level="P2", code="variable_fps", t=0, t_end=0,
                             what=f"variable frame rate ({info['fps_declared']} declared, {info['fps']} average)",
                             fix="add -r or fps= to make it constant; editors and some platforms drift with VFR"))
    fps = info["fps"]
    if args.duration and abs(info["duration"] - args.duration) > 1.5 / fps:
        findings.append(dict(level="P0", code="duration", t=0, t_end=round(info["duration"], 2),
                             what=f"{info['duration']:.2f} s long, planned {args.duration:g} s",
                             fix="check the cut list and the last transition: a join can end the output early"))

    args.frame_size = shown_size(info)
    region = parse_region(args.region, info) if args.region else None
    g = gray_frames(video, info, region)
    pic = picture(g, fps, args, findings)
    if region:
        pic["region"] = list(region)
    snd = sound(video, info, args, findings)
    if args.voice and snd:
        snd["music_under_voice"] = balance(args.voice, args.music, info, findings)
    portrait = tile_size(info, 100)[1] > 100
    txt = text_census(args.text, info, findings, portrait) if args.text else None
    if args.type:
        for f in findings:
            lvl = TYPES[args.type].get(f["code"])
            if lvl and lvl != f["level"]:
                f["level_default"], f["level"] = f["level"], lvl
    findings.sort(key=lambda f: ({"P0": 0, "P1": 1, "P2": 2}[f["level"]], f["t"]))
    before = None
    if args.before:
        try:
            before = json.loads(Path(args.before).read_text(encoding="utf-8"))
        except OSError as e:
            die(f"cannot read --before {args.before}: {e}")
        except ValueError:
            # A video or other binary file gives UnicodeDecodeError, a wrong text file JSONDecodeError.
            die(f"--before takes the check.json an earlier round wrote, such as work/check1/check.json, "
                f"not a video or another file: {args.before}")
        if not isinstance(before, dict) or "findings" not in before:
            die(f"--before {args.before} is not a check.json from check.py: it has no findings")
    cut_idx, odd_idx = pic.pop("_cut_idx"), pic.pop("_odd_idx")
    sh = sheets(video, info, len(g), fps, findings, args.out, args.every, before, cut_idx, odd_idx, args.strips)
    result = {"version": VERSION, "video": video, "type": args.type, "spec": info, "picture": pic, "sound": snd,
              "text": txt, "findings": findings, "sheets": sh,
              "planned": {k: getattr(args, k) for k in ("type", "expect", "fps", "duration", "loudness", "audio", "loop",
                                                         "holds", "flashes", "voice", "music", "text", "region")},
              "not_checked": ["whether it is good: story, pacing, taste", "spelling and meaning of on-screen text",
                              ("text size and timing of text not in --text (burned in, inside pictures): look at the sheets"
                               if txt else "text size, timing and position (no --text given): look at the sheets"),
                              "what the sound is: nobody listened",
                              "lip sync and sound against picture", "colour and grade"]
                             + (["cuts, flashes and still stretches outside --region: look at the sheets"] if region else [])}
    if before:
        result["compared_with_before"] = compare(before, findings)
    Path(args.out).mkdir(parents=True, exist_ok=True)
    Path(args.out, "check.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")

    s = info
    print(f"{Path(video).name}: {s['width']}x{s['height']} {s['fps']} fps {s['duration']:.2f} s {s['codec']} {s['pix_fmt']}"
          + (f", audio {s['audio']['codec']} {s['audio']['sample_rate']} Hz" if s["audio"] else ", no audio"))
    print(f"picture{' inside ' + ','.join(map(str, region)) if region else ''}: {pic['frames']} frames, {len(pic['cuts'])} cuts ({pic['cuts_per_minute']}/min), shots "
          f"{pic['shot_seconds']['shortest']}-{pic['shot_seconds']['longest']} s, still {100 * pic['still_share']:.0f}%"
          + (f", loop {pic['loop']['state']}" if pic["loop"] else ""))
    print(f"type: {args.type}" if args.type else
          "type: not given; findings use default levels (pass --type, see references/video-types.md)")
    if txt:
        print(f"text: {len(txt['items'])} texts from {Path(args.text).name}, {txt['running_captions']} running captions; "
              f"font under {txt['min_font_px']['fail']} px fails on this frame")
    if snd:
        print(f"sound: {snd['lufs']} LUFS (target {args.loudness:g}), true peak {snd['true_peak_dbtp']} dBTP, "
              f"{len(snd['silences'])} silence(s) over 0.5 s")
        mv = snd.get("music_under_voice")
        if mv:
            print("music under voice: " + (f"{mv['gap_lu']} LU under the voice over {mv['speech_seconds']} s of speech "
                                           f"(aim 10-16; below 0 means louder)" if "gap_lu" in mv else mv.get("note", "")))
    for f in findings:
        span = f"{f['t']:.2f}s" + (f"-{f['t_end']:.2f}s" if f.get("t_end", f["t"]) != f["t"] else "")
        print(f"  {f['level']} t={span} {f['code']}: {f['what']} -> {f['fix']}")
    if not findings:
        print("  no machine findings. That says nothing about whether the edit is good: look at the sheets.")
    if before:
        c = result["compared_with_before"]
        print(f"against the earlier round: {len(c['gone'])} gone (fixed, or now declared as planned), "
              f"{len(c['still'])} still there, {len(c['new'])} new")
    cs = sh["cut_strips"]
    if cs["cuts"]:
        print(f"cut strips: {cs['shown']} of {cs['cuts']} cuts" + (" (sampled: cuts with a fault first, then spread out)"
                                                                    if cs["sampled"] else ""))
    print("sheets: " + ", ".join(sh["overview"] + sh["cuts"] + [p for p in (sh["findings"], sh["before_after"]) if p]))


if __name__ == "__main__":
    try:  # the run signal, editatlas_signal.py next to this script; the skill never depends on it
        from editatlas_signal import run as editatlas_run  # not `run`, which would replace a run() of the script's own
    except ImportError:
        editatlas_run = None
    # main() outside the except, so an error in the skill is not shown as happening during the ImportError
    if editatlas_run is None:
        main()
    else:
        editatlas_run(main)
