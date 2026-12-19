"""1218 proof-of-concept (00:00-00:15) at 1080x1920, following the 4-stage reference board.

usage: python3 test1218_15s.py beats.json font.ttf frames  > raw_rgba    (stream RGBA @30fps)
       python3 test1218_15s.py beats.json font.ttf cues                   (print SFX cue list as JSON)
"""
import sys, json, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
DUR = float(os.environ.get("DUR", "15.0"))
CY = int(H * 0.645)          # upper-middle / chest band, under the chin, above the hands
MAXW = 940
GOLD = np.array([229, 169, 59.]) / 255
GOLD_D = np.array([212, 155, 40.]) / 255
BEATS = [b for b in json.load(open(sys.argv[1], encoding="utf-8")) if b["s"] < DUR]
FONT = sys.argv[2]

def bez(x, p1=(0.215, 0.61), p2=(0.355, 1.0)):
    """cubic-bezier(0.215,0.61,0.355,1) ease-out (easeOutCubic curve) evaluated by bisection"""
    x = min(max(x, 0.0), 1.0)
    lo, hi = 0.0, 1.0
    for _ in range(24):
        u = (lo + hi) / 2
        bx = 3 * (1 - u) ** 2 * u * p1[0] + 3 * (1 - u) * u ** 2 * p2[0] + u ** 3
        lo, hi = (u, hi) if bx < x else (lo, u)
    u = (lo + hi) / 2
    return 3 * (1 - u) ** 2 * u * p1[1] + 3 * (1 - u) * u ** 2 * p2[1] + u ** 3

def pop(x):  # 95% -> 103% -> 100% over the normalised 0..1
    x = min(max(x, 0), 1)
    return 0.95 + 0.08 * bez(x / 0.6) if x < 0.6 else 1.03 - 0.03 * bez((x - 0.6) / 0.4)

fonts = {}
def F(sz):
    if sz not in fonts: fonts[sz] = ImageFont.truetype(FONT, sz, layout_engine=ImageFont.Layout.RAQM)
    return fonts[sz]
def bbox(t, sz): return F(sz).getbbox(t, direction="rtl", language="ar")
def fit(t, base):
    s = base
    while bbox(t, s)[2] - bbox(t, s)[0] > MAXW and s > 40: s -= 1
    return s

PAD = 60
def render(text, sz, gold):
    b = bbox(text, sz); w, h = b[2] - b[0], b[3] - b[1]
    cw, ch = w + 2 * PAD, h + 2 * PAD
    m = Image.new("L", (cw, ch)); ImageDraw.Draw(m).text((PAD - b[0], PAD - b[1]), text, font=F(sz), fill=255, direction="rtl", language="ar")
    a = np.asarray(m, np.float32) / 255
    if gold:
        ys = np.linspace(0, 1, ch)[:, None]; u = np.clip((ys - PAD / ch) / (h / ch), 0, 1)
        top = np.array([240, 186, 78.]) / 255
        col = np.where(u < .45, top + (GOLD - top) * (u / .45), GOLD + (GOLD_D * 0.92 - GOLD) * ((u - .45) / .55))
        face = np.broadcast_to(col[:, None, :], (ch, cw, 3))
    else:
        face = np.ones((ch, cw, 3), np.float32)            # pure matte #FFFFFF
    blur = lambda r: np.asarray(m.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255
    shadow = np.clip(np.roll(blur(10), 5, 0) * 0.5 + blur(26) * 0.35, 0, 0.7)   # soft ambient drop shadow, no box
    under_rgb = np.zeros((ch, cw, 3), np.float32); under_a = shadow
    if gold:                                               # subtle warm outer glow over the shadow
        g = blur(16) * 0.42
        a2 = g + under_a * (1 - g)
        under_rgb = (np.array([0.96, 0.66, 0.2]) * g[..., None]) / np.maximum(a2, 1e-6)[..., None]; under_a = a2
    al = a + under_a * (1 - a)
    rgb = (face * a[..., None] + under_rgb * (under_a * (1 - a))[..., None]) / np.maximum(al, 1e-6)[..., None]
    return np.dstack([rgb, al]).astype(np.float32), a, (w, h)

def comp(cv, img, x0, y0, op=1.0, add=False):
    if op <= 0.003: return
    h, w = img.shape[:2]
    xs, ys, xe, ye = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xe <= xs or ye <= ys: return
    s = img[ys - y0:ye - y0, xs - x0:xe - x0]; d = cv[ys:ye, xs:xe]
    sa = s[..., 3:4] * op
    if add:   # screen blend for light
        d[..., :3] = 1 - (1 - d[..., :3]) * (1 - s[..., :3] * sa)
        d[..., 3:4] = np.maximum(d[..., 3:4], sa)
        return
    da = d[..., 3:4]; oa = sa + da * (1 - sa)
    d[..., :3] = (s[..., :3] * sa + d[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6); d[..., 3:4] = oa

def place(cv, img, cx, cy, sc=1.0, op=1.0):
    h, w = img.shape[:2]
    if abs(sc - 1) > 1e-4:
        img = np.asarray(Image.fromarray((img * 255).astype(np.uint8), "RGBA").resize((max(1, round(w * sc)), max(1, round(h * sc))), Image.BICUBIC), np.float32) / 255
        h, w = img.shape[:2]
    comp(cv, img, int(round(cx - w / 2)), int(round(cy - h / 2)), op)

def layer():
    im = Image.new("RGBA", (W, H)); return im, ImageDraw.Draw(im)
def to_np(im): return np.asarray(im, np.float32) / 255

# ---------- accents ----------
def flare_line(cv, y, p, op):
    """Stage 1: thin gold lens-flare wipe line; hot core travels left->right."""
    if op <= 0: return
    x = np.arange(W, dtype=np.float32); core = -80 + (W + 160) * bez(p)
    line_a = np.clip(0.45 + 0.55 * np.exp(-((x - core) / 300) ** 2), 0, 1) * np.clip(1 - np.abs(x - W / 2) / (W * 0.5), 0, 1) ** 0.6
    band = np.zeros((40, W, 4), np.float32)
    yy = np.arange(40, dtype=np.float32)[:, None] - 20
    thin = np.exp(-(yy / 1.6) ** 2) * line_a[None] + np.exp(-(yy / 5) ** 2) * line_a[None] * 0.25
    glow = np.exp(-((x[None] - core) / 110) ** 2 - (yy / 9) ** 2)
    a = np.clip(thin + glow * 0.9, 0, 1)
    band[..., 0] = 1.0; band[..., 1] = 0.72 + 0.28 * glow; band[..., 2] = 0.25 + 0.7 * glow; band[..., 3] = a
    comp(cv, band, 0, int(y - 20), op)

def frame_corners(cv, op, grow):
    """Stage 1: thin white L brackets near the frame corners."""
    if op <= 0: return
    im, d = layer(); L = int(70 * grow); m = 70; t = 3
    for cx, cy, dx, dy in [(m, 300, 1, 1), (W - m, 300, -1, 1), (m, H - 420, 1, -1), (W - m, H - 420, -1, -1)]:
        d.line([(cx, cy), (cx + dx * L, cy)], fill=(255, 255, 255, 220), width=t)
        d.line([(cx, cy), (cx, cy + dy * L)], fill=(255, 255, 255, 220), width=t)
    comp(cv, to_np(im), 0, 0, op)

def gold_brackets(cv, box, p, op):
    """Stage 2: gold [ ] around line 2 sliding inward, with arrow ticks outside."""
    if op <= 0: return
    x0, y0, x1, y1 = box; off = (1 - bez(p)) * 60
    im, d = layer(); c = (229, 169, 59, 255); t = 4; arm = 18
    lx, rx = x0 - off, x1 + off
    d.line([(lx + arm, y0), (lx, y0), (lx, y1), (lx + arm, y1)], fill=c, width=t, joint="curve")
    d.line([(rx - arm, y0), (rx, y0), (rx, y1), (rx - arm, y1)], fill=c, width=t, joint="curve")
    ym = (y0 + y1) / 2; al = 70 * bez(p)
    for sgn, bx in ((1, lx - 18), (-1, rx + 18)):
        tip = bx; tail = bx - sgn * al
        d.line([(tail, ym), (tip, ym)], fill=(229, 169, 59, 200), width=3)
        d.polygon([(tip, ym), (tip - sgn * 12, ym - 7), (tip - sgn * 12, ym + 7)], fill=(229, 169, 59, 220))
    comp(cv, to_np(im), 0, 0, op)

def underline(cv, cx, y, half, p, op, thick=3, glow=False):
    """Gold underline drawing out from centre (stage 3 thin / stage 4 glowing)."""
    if op <= 0: return
    hw = half * bez(p)
    if hw < 2: return
    x = np.arange(W, dtype=np.float32)
    taper = np.clip(1 - np.abs(x - cx) / hw, 0, 1) ** 0.35 * (np.abs(x - cx) <= hw)
    hgt = 30; yy = np.arange(hgt, dtype=np.float32)[:, None] - hgt / 2
    a = np.exp(-(yy / (thick * 0.6)) ** 2) * taper[None]
    if glow: a = np.clip(a + np.exp(-(yy / 7) ** 2) * taper[None] * 0.35, 0, 1)
    band = np.zeros((hgt, W, 4), np.float32); band[..., :3] = GOLD; band[..., 3] = a
    comp(cv, band, 0, int(y - hgt / 2), op)

def crosshairs(cv, op):
    """Stage 3: small gold + marks at the frame corners."""
    if op <= 0: return
    im, d = layer(); s = 16
    for cx, cy in [(90, 320), (W - 90, 320), (90, H - 440), (W - 90, H - 440)]:
        d.line([(cx - s, cy), (cx + s, cy)], fill=(229, 169, 59, 230), width=3)
        d.line([(cx, cy - s), (cx, cy + s)], fill=(229, 169, 59, 230), width=3)
    comp(cv, to_np(im), 0, 0, op)

pills = {}
def pill(label, dots):
    k = (label, dots)
    if k in pills: return pills[k]
    f = ImageFont.truetype(FONT, 30); b = f.getbbox(label)
    tw, th = b[2] - b[0], b[3] - b[1]; w, h = tw + 96, th + 30
    im = Image.new("RGBA", (w + 4, h + (40 if dots else 4))); d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, w + 1, h + 1), radius=h // 2, fill=(12, 12, 14, 150), outline=(229, 169, 59, 120), width=2)
    for x in (24, w - 22): d.ellipse((x - 5, h // 2 - 3, x + 5, h // 2 + 7), fill=(229, 169, 59, 255))
    d.text((48 - b[0], 17 - b[1]), label, font=f, fill=(255, 255, 255, 235))
    if dots:   # stage 2 progress rail
        yl = h + 22; d.line([(12, yl), (w - 8, yl)], fill=(229, 169, 59, 130), width=2)
        for i, x in enumerate(np.linspace(20, w - 16, 7)):
            r = 6 if i in (2, 4) else 3
            d.ellipse((x - r, yl - r, x + r, yl + r), fill=(229, 169, 59, 255 if i in (2, 4) else 170))
    pills[k] = np.asarray(im, np.float32) / 255
    return pills[k]

def light_sweep(img, amask, p):
    """Stage 2: angled gold gradient bar wiping left->right across the gold line (screen blend)."""
    h, w = img.shape[:2]; out = img.copy()
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xc = -0.2 * w + 1.4 * w * p
    band = np.exp(-(((xx - 0.35 * (yy - h / 2)) - xc) / 46) ** 2) * amask * 0.75
    light = np.array([1.0, 0.93, 0.7])
    out[..., :3] = 1 - (1 - out[..., :3]) * (1 - light * band[..., None])
    return out

# ---------- prepare beats ----------
for b in BEATS:
    s2 = fit(b["l2"], 92); s1 = min(fit(b["l1"], 84), s2)
    b["i1"], b["m1"], b["d1"] = render(b["l1"], s1, False)
    b["i2"], b["m2"], b["d2"] = render(b["l2"], s2, True)
    gap = int(s2 * 0.22); bh = b["d1"][1] + gap + b["d2"][1]; top = CY - bh // 2
    b["y1"] = top + b["d1"][1] / 2; b["y2"] = top + b["d1"][1] + gap + b["d2"][1] / 2
    hw2 = b["d2"][0] / 2
    b["box2"] = (W / 2 - hw2 - 34, b["y2"] - b["d2"][1] / 2 - 18, W / 2 + hw2 + 34, b["y2"] + b["d2"][1] / 2 + 22)
    b["e"] = min(b["e"], DUR + 1)

def frame(t):
    cv = np.zeros((H, W, 4), np.float32)
    b = next((x for x in BEATS if x["s"] <= t < x["e"]), None)
    if b is None: return cv
    typ = b["type"]; t1 = t - b["s"]; t2 = t - b["t2"]
    ex = min(1, max(0, (b["e"] - t) / 0.20))                     # 0.20s exit
    exy = (1 - ex) * -14                                         # slide-out up
    hold0 = b["s"] + 0.25; zoom = 1 + 0.015 * min(1, max(0, (t - hold0) / max(b["e"] - hold0, 0.3)))
    # --- stage 1 accents (hook): flare wipe across line 1 + frame corners + pill
    if typ == "H":
        acc = min(1, t1 / 0.12) * (1 - bez((t1 - 0.55) / 0.25))  # gone by 0.8s
        flare_line(cv, b["y1"] + b["d1"][1] * 0.08, t1 / 0.35, acc)
        frame_corners(cv, acc, bez(t1 / 0.25))
    if typ in "HT":
        lbl, dots = ("01 / setup", False) if typ == "H" else ("02 / key moment", True)
        pp = pill(lbl, dots); po = bez(t1 / 0.25) * ex
        comp(cv, pp, W - pp.shape[1] - 56, 210, po)
    if typ == "B":
        crosshairs(cv, min(1, t1 / 0.2) * (1 - bez((t1 - 0.55) / 0.25)))
    # --- line 1: slide up 30px + scale 96->100 over 0.25s, cubic-bezier ease-out
    p = t1 / 0.25
    place(cv, b["i1"], W / 2, b["y1"] + (1 - bez(p)) * 30 + exy, sc=(0.96 + 0.04 * bez(p)) * zoom, op=bez(p) * ex)
    # --- line 2
    if t2 >= 0:
        if typ == "T":
            img = light_sweep(b["i2"], b["m2"], t2 / 0.35) if t2 <= 0.35 else b["i2"]
            place(cv, img, W / 2, b["y2"] + exy, sc=pop(t2 / 0.30) * zoom, op=bez(t2 / 0.12) * ex)
            acc = min(1, t2 / 0.1) * (1 - bez((t2 - 0.55) / 0.25))
            gold_brackets(cv, b["box2"], t2 / 0.3, acc)
        else:
            p2 = t2 / 0.25
            place(cv, b["i2"], W / 2, b["y2"] + (1 - bez(p2)) * 30 + exy, sc=(0.96 + 0.04 * bez(p2)) * zoom, op=bez(p2) * ex)
        if typ in "TB":   # stage 3 underline under the gold line during the hold
            underline(cv, W / 2, b["box2"][3] + 6 + exy, b["d2"][0] * 0.55, (t2 - 0.15) / 0.4, ex * 0.95)
        if typ == "C":
            underline(cv, W / 2, b["box2"][3] + 6 + exy, b["d2"][0] * 0.6, (t2 - 0.1) / 0.5, ex, thick=6, glow=True)
    return cv

if __name__ == "__main__":
    if sys.argv[3] == "cues":
        cues = []
        for b in BEATS:
            if b["type"] == "H": cues.append({"sfx": "sub_boom", "t": round(b["s"], 3), "on": "Line 1 entry", "beat": b["l1"]})
            if b["type"] == "T": cues.append({"sfx": "metal_whoosh", "t": round(b["t2"], 3), "on": "Line 2 light sweep (peak)", "beat": b["l2"]})
            if b["type"] == "B": cues.append({"sfx": "riser", "t": round(b["t2"], 3), "on": "lands on Line 2", "beat": b["l2"]})
            if b["type"] == "F": cues.append({"sfx": "texture_swell", "t": round(b["s"], 3), "on": "beat change", "beat": b["l1"]})
        print(json.dumps(cues, ensure_ascii=False))
    else:
        out = sys.stdout.buffer
        for i in range(int(DUR * FPS)):
            out.write((np.clip(frame(i / FPS), 0, 1) * 255).astype(np.uint8).tobytes())
