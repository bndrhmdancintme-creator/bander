#!/usr/bin/env python3
"""Skin-safe .cube LUTs from a small grade recipe, and a before/after colour check.

  grade.py make RECIPE.json -o look.cube
  grade.py check BEFORE.mp4 AFTER.mp4 [--mono]

Recipe keys (all optional): contrast 1.0, pivot 0.42, brightness 0, saturation 1.0, temperature -1..1,
shadow_tint [r,g,b], highlight_tint [r,g,b], skin_protect 0..1 (default 0.7), mono false,
clip_limit 0.02 (share of the frame a look may push to pure black or white; raise it only for a deliberately hard look).
Apply with ffmpeg-skill: color.py IN --lut look.cube --lut-strength 1.0
"""
import argparse, json, pathlib, subprocess, sys
import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
SKIN = 123.0  # degrees on the CbCr plane: the usual vectorscope skin-tone line


def chroma(rgb):
    y = rgb @ LUMA
    cb, cr = (rgb[..., 2] - y) / 1.8556, (rgb[..., 0] - y) / 1.5748
    return y, np.hypot(cb, cr), np.degrees(np.arctan2(cr, cb)) % 360


def skin_mask(rgb):
    y, c, h = chroma(rgb)
    near = np.exp(-0.5 * (((h - SKIN + 180) % 360 - 180) / 16) ** 2)
    return near * np.clip((c - 0.015) / 0.03, 0, 1) * np.clip((0.40 - c) / 0.10, 0, 1) * np.clip(y / 0.08, 0, 1)


def make(r, n=33):
    g = np.linspace(0, 1, n)
    b, gr, rd = np.meshgrid(g, g, g, indexing="ij")
    src = np.stack([rd, gr, b], -1).reshape(-1, 3)  # red varies fastest, as .cube requires
    con, piv, bri = r.get("contrast", 1.0), r.get("pivot", 0.42), r.get("brightness", 0.0)
    if r.get("mono"):
        y = np.clip(((src @ [0.299, 0.587, 0.114]) - piv) * con + piv + bri, 0, 1)
        return n, np.repeat(y[:, None], 3, 1)
    # smooth contrast: a power curve either side of the pivot, so black and white stay put and nothing clips;
    # the darkest and brightest 4% keep their own steps, so a dark set does not turn into a black hole
    def curve(v):
        k = np.clip((np.minimum(v, 1 - v) - 0.04) / 0.12, 0, 1)
        k = k * k * (3 - 2 * k)
        return v * (1 - k) + k * np.where(v < piv, piv * (np.maximum(v, 0) / piv) ** con, 1 - (1 - piv) * ((1 - np.minimum(v, 1)) / (1 - piv)) ** con)
    y0 = src @ LUMA
    y1 = curve(y0) + bri * 4 * y0 * (1 - y0)
    toned = src * (y1 / np.maximum(y0, 1e-6))[:, None]
    look = y1[:, None] + (toned - y1[:, None]) * r.get("saturation", 1.0)
    look = look + r.get("temperature", 0.0) * 0.06 * np.array([1, 0, -1]) * (4 * y1 * (1 - y1))[:, None]
    look = look + np.array(r.get("shadow_tint", [0, 0, 0])) * ((1 - y1) ** 2 * np.minimum(1, y1 * 8))[:, None]
    look = look + np.array(r.get("highlight_tint", [0, 0, 0])) * (y1 ** 2 * np.minimum(1, (1 - y1) * 8))[:, None]
    # on skin, keep the new brightness but pull the colour shift back toward the original hue
    m = (skin_mask(src) * r.get("skin_protect", 0.7))[:, None]
    return n, np.clip(look * (1 - m) + toned * m, 0, 1)


def frames(path, count=8, w=320):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                               capture_output=True, text=True, check=True).stdout)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={count/dur:.5f},scale={w}:{w}", "-frames:v",
                          str(count), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, w, w, 3) / 255.0


def stats(px, mask):
    y, c, h = chroma(px)
    out = {"crushed": round(float((px.max(-1) <= 2 / 255).mean()), 4), "blown": round(float((px.min(-1) >= 253 / 255).mean()), 4),
           "chroma": round(float(c.mean()), 4)}
    if mask.mean() > 0.002:
        rad = np.radians(h[mask])
        out["skin_hue"] = round(float(np.degrees(np.arctan2((np.sin(rad) * c[mask]).sum(), (np.cos(rad) * c[mask]).sum())) % 360), 1)
        out["skin_luma"] = round(float(y[mask].mean()), 3)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make"); m.add_argument("recipe"); m.add_argument("-o", "--output", required=True)
    c = sub.add_parser("check"); c.add_argument("before"); c.add_argument("after"); c.add_argument("--mono", action="store_true"); c.add_argument("--clip-limit", type=float, default=0.02)
    a = ap.parse_args()
    if a.cmd == "make":
        n, t = make(json.loads(pathlib.Path(a.recipe).read_text()))
        pathlib.Path(a.output).write_text(f'TITLE "{pathlib.Path(a.recipe).stem}"\nLUT_3D_SIZE {n}\n'
                                          + "\n".join("%.6f %.6f %.6f" % tuple(v) for v in t) + "\n")
        print(json.dumps({"lut": a.output, "size": n})); return
    x, y = frames(a.before), frames(a.after)
    k = min(len(x), len(y)); mask = skin_mask(x[:k]) > 0.5  # the same pixels are compared before and after
    sb, sa = stats(x[:k], mask), stats(y[:k], mask)
    fails = [f"{key} rose {sb[key]:.3f} -> {sa[key]:.3f}" for key in ("crushed", "blown") if sa[key] - sb[key] > a.clip_limit]
    if a.mono:
        if sa["chroma"] > 0.01: fails.append("output is not monochrome")
    elif "skin_hue" in sa and "skin_hue" in sb:
        d = abs((sa["skin_hue"] - sb["skin_hue"] + 180) % 360 - 180)
        if d > 6: fails.append(f"skin hue moved {d:.1f} degrees (limit 6)")
    print(json.dumps({"before": sb, "after": sa, "fails": fails})); sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
