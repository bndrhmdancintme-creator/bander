"""1218 typography layer: two-line heavy Arabic text in the safe zone, thin L-bracket side accents,
horizontal lens light sweep on key turns. Streams a transparent band (RGBA) for ffmpeg to overlay.

Line 1  matte white #FFFFFF, soft dark drop shadow
Line 2  burnished gold #E5A93B -> #D49B28, subtle warm glow
No bottom box, no third line. The band sits at BAND_Y..BAND_Y+BAND_H of a 1080x1920 frame,
centred on 66% of frame height (above the platform UI, below the board's hero).

usage: python3 overlay1218.py beats.json font.ttf [t0 t1] | ffmpeg -f rawvideo -pix_fmt rgba -s 1080xBAND_H -r 30 -i - ...
       python3 overlay1218.py --still beats.json font.ttf t out.png      # one frame, for review
"""
import json, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, FH, FPS = 1080, 1920, 30
CY_FRAME = int(FH * 0.655)
BAND_H = 560
BAND_Y = CY_FRAME - BAND_H // 2
CY = BAND_H // 2
MAXW = 880          # keeps clear of the right-hand action buttons on Reels/TikTok/Shorts
S = 1.5             # scale from the 720-wide 1218 system


def ease_out(x):
    x = min(max(x, 0.0), 1.0); return 1 - (1 - x) ** 3


def ease_back(x, k=1.8):
    x = min(max(x, 0.0), 1.0) - 1; return 1 + (k + 1) * x ** 3 + k * x ** 2


class Typo:
    def __init__(self, font_path):
        self.path, self.fonts = font_path, {}

    def F(self, sz):
        if sz not in self.fonts:
            self.fonts[sz] = ImageFont.truetype(self.path, sz, layout_engine=ImageFont.Layout.RAQM)
        return self.fonts[sz]

    def tw(self, t, sz):
        b = self.F(sz).getbbox(t, direction="rtl", language="ar"); return b[2] - b[0]

    def fit(self, t, base):
        s = base
        while s > 40 and self.tw(t, s) > MAXW:
            s -= 2
        return s

    def render(self, text, sz, gold):
        pad = int(40 * S)
        f = self.F(sz); b = f.getbbox(text, direction="rtl", language="ar")
        w, h = b[2] - b[0], b[3] - b[1]
        cw, ch = w + 2 * pad, h + 2 * pad
        m = Image.new("L", (cw, ch))
        ImageDraw.Draw(m).text((pad - b[0], pad - b[1]), text, font=f, fill=255, direction="rtl", language="ar")
        a = np.asarray(m, np.float32) / 255
        if gold:
            ys = np.linspace(0, 1, ch)[:, None]
            u = np.clip((ys - pad / ch) / max(h / ch, 1e-3), 0, 1)
            top, mid, bot = np.array([240, 186, 78.]), np.array([229, 169, 59.]), np.array([212, 155, 40.]) * 0.92
            col = np.where(u < .45, top + (mid - top) * (u / .45), mid + (bot - mid) * ((u - .45) / .55))
            face = np.broadcast_to(col[:, None, :], (ch, cw, 3)) / 255
        else:
            face = np.ones((ch, cw, 3), np.float32)
        sh = np.roll(np.roll(np.asarray(m.filter(ImageFilter.GaussianBlur(6 * S)), np.float32) / 255, int(4 * S), 0), 1, 1) * 0.85
        dark = np.clip(1 - (1 - sh) * (1 - np.asarray(m.filter(ImageFilter.GaussianBlur(18 * S)), np.float32) / 255 * 0.6), 0, 1)
        rgb_u = np.zeros((ch, cw, 3), np.float32); a_u = dark
        if gold:
            glow = np.asarray(m.filter(ImageFilter.GaussianBlur(10 * S)), np.float32) / 255 * 0.5
            a_g = glow + a_u * (1 - glow)
            rgb_u = (np.array([0.95, 0.62, 0.15]) * glow[..., None]) / np.maximum(a_g, 1e-6)[..., None]
            a_u = a_g
        al = a + a_u * (1 - a)
        rgb = (face * a[..., None] + rgb_u * (a_u * (1 - a))[..., None]) / np.maximum(al, 1e-6)[..., None]
        return np.dstack([rgb, al]).astype(np.float32), a, (w, h)


def place(cv, img, cx, cy, sc=1.0, op=1.0, reveal=1.0):
    if op <= 0.003:
        return
    h, w = img.shape[:2]
    if abs(sc - 1) > 1e-3:
        pil = Image.fromarray((img * 255).astype(np.uint8), "RGBA").resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.BILINEAR)
        img = np.asarray(pil, np.float32) / 255; h, w = img.shape[:2]
    a = img[..., 3] * op
    if reveal < 1:                      # right -> left wipe (RTL reading)
        x = np.arange(w)[None, :]; edge = w * (1 - reveal)
        a = a * np.clip((x - edge) / 60 + 0.5, 0, 1)
    H = cv.shape[0]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    xs, ys, xe, ye = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xe <= xs or ye <= ys:
        return
    sa = a[ys - y0:ye - y0, xs - x0:xe - x0, None]; sub = img[ys - y0:ye - y0, xs - x0:xe - x0, :3]
    d = cv[ys:ye, xs:xe]; da = d[..., 3:4]
    oa = sa + da * (1 - sa)
    d[..., :3] = (sub * sa + d[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    d[..., 3:4] = oa


def gold_sweep(img, amask, p):
    h, w = img.shape[:2]; out = img.copy()
    xc = w * (1.1 - 1.2 * p)
    band = np.exp(-((np.arange(w)[None, :] - xc) / (34 * S)) ** 2)
    hl = (band * amask)[..., None] * 0.85
    out[..., :3] = np.clip(out[..., :3] + hl * (1 - out[..., :3]) * 1.2, 0, 1)
    return out


def lens_streak(cv, y, p, strength=0.55):
    """Horizontal anamorphic light streak crossing the band right -> left (p 0..1)."""
    H = cv.shape[0]
    ys = np.arange(H)[:, None]; xs = np.arange(W)[None, :]
    xc = W * (1.15 - 1.3 * p)
    core = np.exp(-((ys - y) / 2.2) ** 2) * np.exp(-((xs - xc) / 420) ** 2)
    halo = np.exp(-((ys - y) / 26) ** 2) * np.exp(-((xs - xc) / 260) ** 2) * 0.35
    env = np.sin(np.pi * min(max(p, 0), 1))
    a = np.clip((core + halo) * strength * env, 0, 1)[..., None]
    col = np.array([1.0, 0.86, 0.6], np.float32)
    da = cv[..., 3:4]; oa = a + da * (1 - a)
    cv[..., :3] = (col * a + cv[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-6)
    cv[..., 3:4] = oa


def l_brackets(cv, box, op, grow):
    """Thin L-brackets on the two outer corners (top-right, bottom-left) — minimal side accents."""
    x0, y0, x1, y1 = box; L = int(34 * grow); t = 3
    if op <= 0.01 or L < 2:
        return
    H = cv.shape[0]
    for (cx, cy, dx, dy) in [(x1, y0, -1, 1), (x0, y1, 1, -1)]:
        for (rx, ry) in [((cx, cx + dx * L), (cy, cy + dy * t)), ((cx, cx + dx * t), (cy, cy + dy * L))]:
            xa, xb = sorted(rx); ya, yb = sorted(ry)
            xa, xb, ya, yb = max(0, xa), min(W, xb), max(0, ya), min(H, yb)
            reg = cv[ya:yb, xa:xb]; a = op * 0.85
            da = reg[..., 3:4]; oa = a + da * (1 - a)
            reg[..., :3] = (np.array([1, 0.93, 0.8]) * a + reg[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-6)
            reg[..., 3:4] = oa


def prepare(beats, typo):
    for b in beats:
        s2 = typo.fit(b["l2"], int(56 * S)); s1 = min(typo.fit(b["l1"], int(50 * S)), s2)
        b["_i1"], b["_m1"], b["_d1"] = typo.render(b["l1"], s1, False)
        b["_i2"], b["_m2"], b["_d2"] = typo.render(b["l2"], s2, True)
        gap = int(s2 * 0.30)
        bh = b["_d1"][1] + gap + b["_d2"][1]
        top = CY - bh // 2
        b["_y1"] = top + b["_d1"][1] // 2
        b["_y2"] = top + b["_d1"][1] + gap + b["_d2"][1] // 2
        bw = max(b["_d1"][0], b["_d2"][0])
        b["_box"] = (W // 2 - bw // 2 - 30, top - 24, W // 2 + bw // 2 + 30, top + bh + 28)


def frame(beats, t, cache):
    bi = cache.get("bi", 0)
    while bi < len(beats) and beats[bi]["e"] <= t:
        bi += 1
    cache["bi"] = bi
    if not (bi < len(beats) and beats[bi]["s"] <= t):
        return None
    cv = np.zeros((BAND_H, W, 4), np.float32)
    b = beats[bi]; typ = b["type"]
    t1, t2 = t - b["s"], t - b["t2"]
    if typ == "C":
        exit_op = 1.0 if b["e"] - t > 0.35 else max(0.0, (b["e"] - t) / 0.35)
    else:
        exit_op = min(1.0, max(0.0, (b["e"] - t) / 0.14))
    zoom = 1 + 0.02 * min(1, max(0, t1 / max(b["e"] - b["s"], 0.1))) if typ == "B" else 1.0
    p = t1 / 0.25
    place(cv, b["_i1"], W // 2, b["_y1"] + (1 - ease_out(p)) * 36, sc=(0.96 + 0.04 * ease_out(p)) * zoom, op=ease_out(p * 1.4) * exit_op)
    if t2 >= 0:
        img2 = b["_i2"]
        if typ == "T":
            if 0.08 <= t2 <= 0.65:
                img2 = gold_sweep(img2, b["_m2"], (t2 - 0.08) / 0.57)
            p2 = t2 / 0.3
            place(cv, img2, W // 2, b["_y2"], sc=(0.85 + 0.15 * ease_back(p2)) * zoom, op=ease_out(p2 * 2) * exit_op, reveal=ease_out(p2 * 1.2))
        else:
            p2 = t2 / 0.25
            place(cv, img2, W // 2, b["_y2"] + (1 - ease_out(p2)) * 36, sc=(0.96 + 0.04 * ease_out(p2)) * zoom, op=ease_out(p2 * 1.4) * exit_op)
    if typ in "HTC":
        tb = t1 if typ in "HC" else t2
        if tb >= 0:
            op = min(1, tb / 0.2) * exit_op if typ == "C" else min(1, tb / 0.15) * (1 - ease_out((tb - 0.75) / 0.3))
            l_brackets(cv, b["_box"], op, ease_out(tb / 0.2))
    if typ == "T" and 0 <= t2 <= 0.7:
        lens_streak(cv, b["_y2"], t2 / 0.7)
    return cv


def main():
    if sys.argv[1] == "--still":
        _, _, bp, fp, t, out = sys.argv
        beats = json.load(open(bp, encoding="utf-8"))["beats"]; prepare(beats, Typo(fp))
        cv = frame(beats, float(t), {})
        img = np.zeros((BAND_H, W, 4), np.uint8) if cv is None else (np.clip(cv, 0, 1) * 255).astype(np.uint8)
        Image.fromarray(img, "RGBA").save(out); return
    bp, fp = sys.argv[1], sys.argv[2]
    d = json.load(open(bp, encoding="utf-8")); beats = d["beats"]
    t0 = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    t1 = float(sys.argv[4]) if len(sys.argv) > 4 else d["duration"]
    prepare(beats, Typo(fp))
    out = sys.stdout.buffer; blank = bytes(W * BAND_H * 4); cache = {}
    for n in range(int(round(t0 * FPS)), int(round(t1 * FPS))):
        cv = frame(beats, n / FPS, cache)
        out.write(blank if cv is None else (np.clip(cv, 0, 1) * 255).astype(np.uint8).tobytes())


if __name__ == "__main__":
    main()
