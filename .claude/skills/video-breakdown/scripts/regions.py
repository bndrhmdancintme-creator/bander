"""Measure an effect that changes the frame one part at a time: strips, a grid, split screens.

  regions.py VIDEO --out work/regions                                  # finds the strips or tiles itself
  regions.py VIDEO --out work/regions --start 69 --end 81.3 --crop 0,4,100,48   # one part of a screen recording
  regions.py VIDEO --out work/regions --cols 7                         # say how many columns when the gaps are not found
  regions.py VIDEO --out work/regions --grid 3x2 --listen work/listen/listen.json

analyze.py measures the whole frame, so a strip that changes on its own reads as a stray wipe or a jump cut. This
script splits the frame into its parts and follows each one frame by frame:

- regions: the still lines between the parts (gaps of any colour that never change) give the columns and rows,
  or --cols / --rows / --grid set them evenly; map.png shows them numbered, check it first;
- changes: in which part, when, and how: a white flash (and for how many frames), a cut to a new picture, a
  reveal from black, a cut to black; every part changing in the same frame is listed once as "all together";
- rounds: the k-th change of each part makes round k; its order says, for example, 3,5,7,2,4,6,1;
- timing: the spacing of changes, and with sound, how far each change sits from the nearest sound onset (a note,
  a hit) and from the beat grid, against the share a random time would get, so "follows the notes" is measured;
- colour: the main hue of the picture each round brings, and how far the rounds differ (spread 0 = one colour,
  1 = evenly round the wheel). An effect that puts two pictures side by side only shows when they differ.

Writes regions.json, regions.md (the summary it prints), map.png and rounds.png. --crop takes x,y,w,h in percent of
the frame, as frames.py --find-preview prints it. It fits still pictures and graphics best: inside moving footage a
part changes every frame, and only the larger jumps count (the threshold is in regions.json).
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also under python -I
from common import die, need, probe, run, utf8_stdout, write_json
from frames import still_runs

WIDTH = 540          # analysis width; parts are measured on a 4 x 8 grid of means each
WHITE, BLACK = 222, 22
SETTLE = 3           # frames after a change in which a part is still fading in


def read_frames(video, info, crop, start, end, fps):
    """RGB frames (n, h, w, 3) of the cropped area, WIDTH wide."""
    need("ffmpeg")
    vw, vh = info["width"], info["height"]
    x, y, w, h = crop
    cw, ch = int(vw * w / 100) // 2 * 2, int(vh * h / 100) // 2 * 2
    cx, cy = int(vw * x / 100), int(vh * y / 100)
    ow = WIDTH
    oh = max(2, int(round(ow * ch / cw / 2)) * 2)
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    if end:
        cmd += ["-t", f"{end - (start or 0):.3f}"]
    cmd += ["-i", str(video), "-an", "-vf", f"crop={cw}:{ch}:{cx}:{cy},fps={fps},scale={ow}:{oh}:flags=area,format=rgb24",
            "-f", "rawvideo", "-"]
    import subprocess
    raw = subprocess.run([str(c) for c in cmd], capture_output=True).stdout
    n = len(raw) // (ow * oh * 3)
    if n < 3:
        die(f"under 3 frames read from {video} (check --start, --end and --crop).")
    return np.frombuffer(raw[: n * ow * oh * 3], np.uint8).reshape(n, oh, ow, 3), (cx, cy, cw, ch)


def find_parts(frames, axis, min_share=0.04):
    """Spans along x (axis=1) or y (axis=0) that change, between still lines: (start, end) inclusive."""
    f = frames.astype(np.int16)
    d = np.abs(np.diff(f, axis=0)).mean(axis=3)              # (n-1, h, w)
    profile = d.mean(axis=(0, 1)) if axis == 1 else d.mean(axis=(0, 2))
    n = len(profile)
    # one run: no split, but the still margins around it (titles, bars, a black frame) are trimmed off
    return still_runs(profile, max(3, int(n * min_share)))


def even_parts(n, size):
    edges = np.linspace(0, size, n + 1).round().astype(int)
    return [(int(edges[i]), int(edges[i + 1]) - 1) for i in range(n)]


def thumbs(frames, cols, rows):
    """Per frame and part: a 4 x 8 grid of mean colours from the inner area (an eighth trimmed off each side)."""
    out = np.zeros((len(frames), len(rows) * len(cols), 32, 3), np.float32)
    k = 0
    for (y0, y1) in rows:
        for (x0, x1) in cols:
            iw, ih = x1 - x0 + 1, y1 - y0 + 1
            a, b = x0 + iw // 8, x1 + 1 - iw // 8
            c, e = y0 + ih // 8, y1 + 1 - ih // 8
            part = frames[:, c:e, a:b].astype(np.float32)
            gh, gw = 8, 4
            ys = np.linspace(0, part.shape[1], gh + 1).astype(int)
            xs = np.linspace(0, part.shape[2], gw + 1).astype(int)
            cells = [part[:, ys[i]:ys[i + 1], xs[j]:xs[j + 1]].mean(axis=(1, 2)) for i in range(gh) for j in range(gw)]
            out[:, k] = np.stack(cells, axis=1)
            k += 1
    return out


def hue_of(cells):
    """Saturation-weighted circular mean hue (degrees) and its purity (0-1) of a set of RGB means."""
    rgb = np.asarray(cells, np.float32).reshape(-1, 3) / 255
    mx, mn = rgb.max(1), rgb.min(1)
    s = np.where(mx > 0, (mx - mn) / (mx + 1e-6), 0)
    r, g, b = rgb.T
    d = mx - mn + 1e-6
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    w = s * (mx > 0.15)
    if w.sum() < 1e-6:
        return None, 0.0
    a = np.deg2rad(h)
    c, si = (w * np.cos(a)).sum() / w.sum(), (w * np.sin(a)).sum() / w.sum()
    return round(float(np.rad2deg(np.arctan2(si, c)) % 360)), round(float(np.hypot(c, si)), 2)


def spread(hues):
    a = np.deg2rad([h for h in hues if h is not None])
    if len(a) < 2:
        return None
    return round(1 - float(np.hypot(np.cos(a).mean(), np.sin(a).mean())), 2)


HUE_NAMES = [(15, "red"), (45, "orange"), (70, "yellow"), (165, "green"), (200, "teal"), (255, "blue"),
             (290, "purple"), (345, "pink"), (361, "red")]


def hue_name(h):
    return next(n for lim, n in HUE_NAMES if h < lim) if h is not None else "grey"


def state(cells):
    lum = float((cells @ np.array([0.299, 0.587, 0.114], np.float32)).mean())
    chroma = float((cells.max(1) - cells.min(1)).mean())
    if lum >= WHITE and chroma < 30:
        return "white"
    if lum <= BLACK:
        return "black"
    return "picture"


def part_changes(th, fps, t0, thr):
    """Changes of one part: list of dicts with frame, t, kind, flash_frames."""
    n = len(th)
    st = [state(th[i]) for i in range(n)]
    ev, i, quiet = [], 1, 0
    while i < n:
        if st[i] == "white" and st[i - 1] != "white":
            j = i
            while j < n and st[j] == "white":
                j += 1
            # the picture after the flash, once it has settled, against the one before it
            after = min(n - 1, j + SETTLE)
            same = float(np.abs(th[after] - th[i - 1]).mean()) < thr
            ev.append({"frame": i, "kind": "flash, same picture" if same else "flash", "flash_frames": j - i,
                       "new_at": after})
            i, quiet = j, SETTLE
            continue
        if quiet:
            quiet -= 1
            i += 1
            continue
        diff = float(np.abs(th[i] - th[i - 1]).mean())
        if diff > thr and st[i] != "white":
            ahead = [j for j in range(i + 1, min(n, i + 3)) if st[j] == "white"]
            if ahead:  # the first frame of a flash that has not reached white yet: one change, timed from here
                j = ahead[0]
                while j < n and st[j] == "white":
                    j += 1
                after = min(n - 1, j + SETTLE)
                same = float(np.abs(th[after] - th[i - 1]).mean()) < thr
                ev.append({"frame": i, "kind": "flash, same picture" if same else "flash",
                           "flash_frames": j - ahead[0], "new_at": after})
                i, quiet = j, SETTLE
                continue
            kind = "to black" if st[i] == "black" else ("reveal" if st[i - 1] == "black" else "cut")
            ev.append({"frame": i, "kind": kind, "flash_frames": 0, "new_at": min(n - 1, i + SETTLE)})
            quiet = SETTLE
        i += 1
    for e in ev:
        e["t"] = round(t0 + e["frame"] / fps, 3)
    return ev


def onsets(video, start, end):
    """Sound onset times (s) and the onset envelope's coverage helper, from the video's own sound."""
    from listen import SR, OHOP, decode, onset_env, tempo_of
    x = decode(video)
    a = int((start or 0) * SR)
    b = int(end * SR) if end else len(x)
    x = x[a:b]
    if len(x) < SR:
        return None
    env, _ = onset_env(x)
    ft = OHOP / SR
    if env.max() <= 0:
        return None
    pos = env[env > 0]
    thr = float(np.median(pos) + 2 * np.median(np.abs(pos - np.median(pos))))
    k = 3
    peaks = [i for i in range(k, len(env) - k) if env[i] >= thr and env[i] == env[i - k:i + k + 1].max()]
    times = [(start or 0) + i * ft for i in peaks]
    strength = [float(env[i] / env.max()) for i in peaks]
    tb = tempo_of(env, ft)
    beats = [(start or 0) + t for t in tb[2]] if tb else []
    return {"onsets": times, "strength": strength, "bpm": round(tb[0], 1) if tb else None, "beats": beats}


def nearest(t, xs):
    if not xs:
        return None
    xs = np.asarray(xs)
    return float(xs[np.argmin(np.abs(xs - t))] - t)


def chance(xs, lo, hi, win):
    """Share of random times in [lo, hi] within ±win of one of xs: what a change would score by luck."""
    if not xs or hi <= lo:
        return None
    grid = np.arange(lo, hi, 0.005)
    xs = np.asarray(xs)
    near = np.abs(grid[:, None] - xs[None, :]).min(axis=1) <= win
    return round(float(near.mean()), 2)


def timing_stats(times, xs, lo, hi, frame):
    offs = [nearest(t, xs) for t in times]
    offs = [o for o in offs if o is not None]
    if not offs:
        return None
    o = np.asarray(offs)
    # positive: the sound comes after the picture (the picture leads)
    m = float(np.median(o))
    # an editor often leads the sound by a frame or two on purpose: count changes that keep the same lead, too
    return {"median_s": round(m, 3), "within_50ms": int((np.abs(o) <= 0.05).sum()),
            "within_one_frame": int((np.abs(o) <= frame + 1e-6).sum()), "of": len(o),
            "same_lead_within_50ms": int((np.abs(o - m) <= 0.05).sum()),
            "spread_s": round(float(np.percentile(o, 75) - np.percentile(o, 25)), 3),
            "chance_within_50ms": chance(xs, lo, hi, 0.05)}


def main():
    utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video")
    p.add_argument("--out", required=True)
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--end", type=float)
    p.add_argument("--crop", default="0,0,100,100", help="x,y,w,h in percent, as frames.py --find-preview prints")
    p.add_argument("--cols", type=int, help="this many even columns instead of finding them")
    p.add_argument("--rows", type=int, help="this many even rows instead of finding them")
    p.add_argument("--grid", help="CxR even columns and rows, such as 3x2")
    p.add_argument("--fps", type=float, help="frames a second to measure at (default: the video's own)")
    p.add_argument("--threshold", type=float, help="mean colour step (0-255) that counts as a change (default: found)")
    p.add_argument("--no-sound", action="store_true", help="skip the timing against the sound")
    a = p.parse_args()

    info = probe(a.video)
    fps = a.fps or info["fps"]
    try:
        crop = [float(v) for v in a.crop.split(",")]
        assert len(crop) == 4 and crop[2] > 0 and crop[3] > 0
    except (ValueError, AssertionError):
        die("--crop takes x,y,w,h in percent, such as 0,4,100,48.")
    end = a.end or info["duration"]
    frames, box = read_frames(a.video, info, crop, a.start, end, fps)
    n, h, w = frames.shape[:3]
    scale = box[2] / w

    if a.grid:
        try:
            c, r = (int(v) for v in a.grid.lower().split("x"))
        except ValueError:
            die("--grid takes columns x rows, such as 3x2.")
        cols, rows, how = even_parts(c, w), even_parts(r, h), "even (--grid)"
    else:
        cols = even_parts(a.cols, w) if a.cols else find_parts(frames, 1)
        rows = even_parts(a.rows, h) if a.rows else find_parts(frames, 0)
        how = "found from the still lines" if not (a.cols or a.rows) else "even (--cols/--rows)"
        if not a.cols and not a.rows and len(cols) <= 1 and len(rows) > 1:
            # a screen recording: the app's bars split the frame into rows; look for columns in the busiest one
            d = np.abs(np.diff(frames.astype(np.int16), axis=0)).mean(axis=(0, 2, 3))
            busy = max(rows, key=lambda r: float(d[r[0]:r[1] + 1].sum()))
            inner = find_parts(frames[:, busy[0]:busy[1] + 1], 1)
            if len(inner) >= 2:
                cols, rows = inner, [busy]
                how = ("found from the still lines, columns inside the busiest band; on a screen recording, check it "
                       "against frames.py --find-preview and pass --crop")
        if not cols:
            cols = [(0, w - 1)]
        if not rows:
            rows = [(0, h - 1)]
        if len(cols) * len(rows) < 2:
            die("found no still lines that split the frame into parts. Look at the frames (frames.py) and give "
                "--cols, --rows or --grid; check --crop and --start/--end cover the effect only.")
    parts = [(x0, y0, x1, y1) for (y0, y1) in rows for (x0, x1) in cols]

    th = thumbs(frames, cols, rows)
    steps = np.abs(np.diff(th, axis=0)).mean(axis=(2, 3))          # (n-1, parts)
    thr = a.threshold or max(14.0, float(np.median(steps)) * 6)
    t0 = a.start or 0.0
    events = []
    for k in range(len(parts)):
        for e in part_changes(th[:, k], fps, t0, thr):
            hue, purity = hue_of(th[e["new_at"], k])
            e.update(part=k + 1, hue=hue, purity=purity)
            events.append(e)
    events.sort(key=lambda e: (e["frame"], e["part"]))

    # every part in the same frame (or one frame apart): one change of the whole frame
    together, single = [], []
    by_frame = {}
    for e in events:
        by_frame.setdefault(e["frame"], []).append(e)
    used = set()
    for f in sorted(by_frame):
        if f in used:
            continue
        group = by_frame[f] + by_frame.get(f + 1, [])
        if len({e["part"] for e in group}) == len(parts) and len(parts) > 1:
            together.append({"t": by_frame[f][0]["t"], "kind": max(set(e["kind"] for e in group), key=[e["kind"] for e in group].count)})
            used.update({f, f + 1})
        else:
            single += by_frame[f]
    single = [e for e in single if e["frame"] not in used]

    # rounds: the k-th change of each part
    counts, rounds = {}, {}
    for e in single:
        if e["kind"] == "to black":
            continue
        k = counts.get(e["part"], 0)
        counts[e["part"]] = k + 1
        rounds.setdefault(k, []).append(e)
    round_list = []
    for k in sorted(rounds):
        rs = sorted(rounds[k], key=lambda e: e["t"])
        hues = [e["hue"] for e in rs if e["hue"] is not None and e["purity"] >= 0.1]
        hue = None
        if hues:
            ang = np.deg2rad(hues)
            hue = round(float(np.rad2deg(np.arctan2(np.sin(ang).mean(), np.cos(ang).mean())) % 360))
        round_list.append({"round": k + 1, "from": rs[0]["t"], "to": rs[-1]["t"], "order": [e["part"] for e in rs],
                           "complete": len(rs) == len(parts), "hue": hue, "colour": hue_name(hue),
                           "kinds": sorted(set(e["kind"] for e in rs))})

    times = [e["t"] for e in single if e["kind"] != "to black"]
    gaps = np.diff(times) if len(times) > 1 else np.array([])
    flashes = [e["flash_frames"] for e in single if e["kind"].startswith("flash")]

    sound = None
    if not a.no_sound and info["has_audio"]:
        s = onsets(a.video, a.start, end)
        if s:
            lo, hi = (min(times), max(times)) if times else (t0, end)
            frame = 1 / fps
            sound = {"onsets_found": len(s["onsets"]), "bpm": s["bpm"],
                     "to_onsets": timing_stats(times, s["onsets"], lo, hi, frame),
                     "to_beats": timing_stats(times, s["beats"], lo, hi, frame),
                     "note": "median_s > 0: the sound comes after the picture change (the picture leads)."}

    round_hues = [r["hue"] for r in round_list]
    steps_deg = []
    for r1, r2 in zip(round_list, round_list[1:]):
        if r1["hue"] is not None and r2["hue"] is not None:
            d = abs(r1["hue"] - r2["hue"]) % 360
            steps_deg.append(min(d, 360 - d))

    result = {
        "tool": "video-breakdown regions.py", "source": str(a.video), "window_s": [round(t0, 3), round(end, 3)],
        "crop_percent": crop, "fps": fps, "frames": n,
        "parts": {"how": how, "columns": len(cols), "rows": len(rows),
                  "boxes_px": [[round(x0 * scale), round(y0 * scale), round((x1 + 1) * scale), round((y1 + 1) * scale)]
                               for x0, y0, x1, y1 in parts],
                  "gaps_px": [round((cols[i + 1][0] - cols[i][1] - 1) * scale) for i in range(len(cols) - 1)]},
        "threshold": round(thr, 1),
        "changes": single, "all_together": together, "rounds": round_list,
        "spacing_s": ({"median": round(float(np.median(gaps)), 3), "min": round(float(gaps.min()), 3),
                       "max": round(float(gaps.max()), 3)} if len(gaps) else None),
        "flash_frames": ({"median": float(np.median(flashes)), "min": int(min(flashes)), "max": int(max(flashes))}
                         if flashes else None),
        "colour": {"round_hues": round_hues, "spread": spread(round_hues),
                   "median_step_deg": round(float(np.median(steps_deg))) if steps_deg else None,
                   "note": "spread 0 = every round the same colour, 1 = evenly round the wheel. On the tutorial this was "
                           "tuned on the rounds measured 0.68; photo sets from one shoot measured 0.01-0.16 and the "
                           "strips barely showed."},
        "sound": sound,
    }

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pictures(frames, parts, round_list, t0, fps, out)
    write_json(out / "regions.json", result)
    text = summary(result)
    (out / "regions.md").write_text(text + "\n", encoding="utf-8")
    print(text)


def pictures(frames, parts, rounds, t0, fps, out):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    mid = frames[len(frames) // 2]
    im = Image.fromarray(mid.copy())
    d = ImageDraw.Draw(im)
    for k, (x0, y0, x1, y1) in enumerate(parts):
        d.rectangle([x0, y0, x1, y1], outline=(255, 40, 40), width=2)
        d.rectangle([x0 + 2, y0 + 2, x0 + 22, y0 + 16], fill=(0, 0, 0))
        d.text((x0 + 5, y0 + 3), str(k + 1), fill=(255, 255, 255))
    im.save(out / "map.png")
    # one tile per round, at the change halfway through it: two pictures side by side
    tiles = []
    for r in rounds:
        t = (r["from"] + r["to"]) / 2
        i = min(len(frames) - 1, max(0, int(round((t - t0) * fps))))
        tiles.append((frames[i], f"round {r['round']} {t:.2f}s"))
    if tiles:
        th, tw = tiles[0][0].shape[:2]
        cols = min(4, len(tiles))
        rows = (len(tiles) + cols - 1) // cols
        s = Image.new("RGB", (tw * cols, th * rows), (40, 40, 40))
        for k, (f, lab) in enumerate(tiles):
            img = Image.fromarray(f.copy())
            dd = ImageDraw.Draw(img)
            dd.rectangle([0, 0, 8 + 6 * len(lab), 13], fill=(0, 0, 0))
            dd.text((3, 1), lab, fill=(255, 255, 255))
            s.paste(img, ((k % cols) * tw, (k // cols) * th))
        s.save(out / "rounds.png")


def summary(r):
    p = r["parts"]
    L = [f"# Regions: {Path(r['source']).name}, {r['window_s'][0]}-{r['window_s'][1]} s", ""]
    L.append(f"- Parts: {p['columns']} columns x {p['rows']} rows ({p['how']})"
             + (f", gaps {', '.join(str(g) for g in p['gaps_px'])} px" if p["gaps_px"] else "") + ". Check map.png.")
    kinds = {}
    for e in r["changes"]:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    L.append(f"- Changes: {len(r['changes'])} ({', '.join(f'{v} {k}' for k, v in kinds.items()) or 'none'}), "
             f"threshold {r['threshold']}.")
    if r["flash_frames"]:
        f = r["flash_frames"]
        L.append(f"- White flash inside the part: median {f['median']:g} frames ({f['min']}-{f['max']}).")
    if r["spacing_s"]:
        s = r["spacing_s"]
        L.append(f"- Spacing between changes: median {s['median']} s ({s['min']}-{s['max']}).")
    for t in r["all_together"]:
        L.append(f"- All parts together at {t['t']} s: {t['kind']}.")
    for x in r["rounds"]:
        L.append(f"- Round {x['round']} ({x['from']}-{x['to']} s): order {','.join(map(str, x['order']))}"
                 + ("" if x["complete"] else " (not every part)") + f", {x['colour']}"
                 + (f" {x['hue']}°" if x["hue"] is not None else "") + f", {'/'.join(x['kinds'])}.")
    c = r["colour"]
    if c["spread"] is not None:
        L.append(f"- Colour of the rounds: spread {c['spread']}, neighbouring rounds {c['median_step_deg']}° apart (median).")
    s = r["sound"]
    if s:
        for key, name in (("to_onsets", "sound onsets (notes, hits)"), ("to_beats", f"the beat grid ({s['bpm']} BPM)")):
            x = s.get(key)
            if x:
                lead = round(x["median_s"] * 1000)
                L.append(f"- Against {name}: median {abs(lead)} ms {'picture first' if lead > 0 else 'sound first'}, "
                         f"middle half within {round(x['spread_s'] * 1000)} ms; {x['same_lead_within_50ms']}/{x['of']} changes "
                         f"within 50 ms of that lead, {x['within_50ms']}/{x['of']} within 50 ms of the sound itself, "
                         f"{x['within_one_frame']} within one frame (a random time: {round((x['chance_within_50ms'] or 0) * 100)} %).")
    L.append("")
    L.append("Numbers are hints: open map.png and rounds.png, and frames around the changes (frames.py), before naming the effect.")
    return "\n".join(L)


if __name__ == "__main__":
    main()
