import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 720, 1280, 30
HOOK_END = 4.667
FONT = sys.argv[1]
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)

L1 = "الإطــلالــة تــلــفــت الــنــظــر.."
L2 = "بــس الــحــضــور يــفــرض نــفــســه"

def measure(text, size):
    f = ImageFont.truetype(FONT, size, layout_engine=ImageFont.Layout.RAQM)
    b = f.getbbox(text, direction="rtl", language="ar")
    return f, b

# Fit line 2 (larger) to ~640px; line 1 ~ 88% of its size
s2 = 80
while measure(L2, s2)[1][2] - measure(L2, s2)[1][0] > 664: s2 -= 1
s1 = int(round(s2 * 0.9))
print("sizes", s1, s2)

PAD = 60
def render_line(text, size, fill):
    f, b = measure(text, size)
    tw, th = b[2] - b[0], b[3] - b[1]
    cw, ch = tw + 2 * PAD, th + 2 * PAD
    ox, oy = PAD - b[0], PAD - b[1]
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).text((ox, oy), text, font=f, fill=255, direction="rtl", language="ar")
    # face colour
    if fill == "white":
        face = Image.new("RGBA", (cw, ch), (246, 244, 240, 255))  # matte, not pure blue-white
    else:
        # burnished gold vertical gradient E5A93B -> D49B28 -> deeper amber
        g = np.zeros((ch, cw, 4), np.uint8)
        top, mid, bot = np.array([0xF0, 0xBA, 0x4E]), np.array([0xE5, 0xA9, 0x3B]), np.array([0xB9, 0x7C, 0x1C])
        ys = np.linspace(0, 1, ch)[:, None]
        y0, y1 = oy / ch, (oy + th) / ch
        u = np.clip((ys - y0) / max(y1 - y0, 1e-3), 0, 1)
        col = np.where(u < 0.45, top + (mid - top) * (u / 0.45), mid + (bot - mid) * ((u - 0.45) / 0.55))
        g[..., :3] = np.repeat(col[:, None, :], cw, axis=1).reshape(ch, cw, 3).astype(np.uint8) if col.ndim == 2 else col
        g[..., 3] = 255
        face = Image.fromarray(g, "RGBA")
    a = np.array(mask, np.float32) / 255
    # deep soft drop shadow (offset) + wide ambient dark glow
    sh = np.array(mask.filter(ImageFilter.GaussianBlur(7)), np.float32) / 255
    sh = np.roll(np.roll(sh, 5, 0), 2, 1) * 0.85
    glow = np.array(mask.filter(ImageFilter.GaussianBlur(22)), np.float32) / 255 * 0.75
    dark_a = np.clip(1 - (1 - sh) * (1 - glow), 0, 1)
    out = np.zeros((ch, cw, 4), np.float32)
    fc = np.array(face, np.float32)[..., :3] / 255
    # composite face over dark
    alpha = a + dark_a * (1 - a)
    rgb = (fc * a[..., None] + np.array([0.02, 0.02, 0.03]) * (dark_a * (1 - a))[..., None]) / np.maximum(alpha, 1e-6)[..., None]
    out[..., :3] = rgb; out[..., 3] = alpha
    return Image.fromarray((out * 255).astype(np.uint8), "RGBA"), (tw, th)

img1, (w1, h1) = render_line(L1, s1, "white")
img2, (w2, h2) = render_line(L2, s2, "gold")

# Layout: chest safe area, block centred ~66% height
GAP = int(s2 * 0.38)
block_h = h1 + GAP + h2
cy = int(H * 0.665)
top = cy - block_h // 2
pos1 = (W // 2, top + h1 // 2)
pos2 = (W // 2, top + h1 + GAP + h2 // 2)

# Ambient dark vignette behind block (subtle, helps legibility)
amb = np.zeros((H, W), np.float32)
yy, xx = np.mgrid[0:H, 0:W]
amb = np.exp(-(((xx - W / 2) / 330) ** 2 + ((yy - cy) / (block_h * 0.95)) ** 2)) * 0.38

def ease_out_back(x, k=1.9):
    x = min(max(x, 0), 1); x -= 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2
def ease_out_cubic(x):
    x = min(max(x, 0), 1); return 1 - (1 - x) ** 3

ENTER = 0.42
def state(t, t0):
    """returns opacity, dy, scale"""
    p = (t - t0) / ENTER
    if p <= 0: return 0, 0, 1
    op = ease_out_cubic(min(p * 1.6, 1))
    dy = (1 - ease_out_cubic(p)) * 46
    sc = 0.86 + 0.14 * ease_out_back(p)
    # exit
    e = (t - (HOOK_END - 0.28)) / 0.28
    if e > 0:
        op *= 1 - ease_out_cubic(e); dy -= 18 * ease_out_cubic(e)
    return op, dy, sc

def paste(canvas, img, center, op, dy, sc):
    if op <= 0.003: return
    w, h = img.size
    im = img.resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.LANCZOS) if abs(sc - 1) > 1e-3 else img.copy()
    if op < 1:
        a = np.array(im); a[..., 3] = (a[..., 3] * op).astype(np.uint8); im = Image.fromarray(a, "RGBA")
    x = int(round(center[0] - im.size[0] / 2)); y = int(round(center[1] - im.size[1] / 2 + dy))
    canvas.alpha_composite(im, (x, y)) if x >= 0 and y >= 0 else canvas.paste(im, (x, y), im)

n = int(math.ceil(HOOK_END * FPS))
for i in range(n):
    t = i / FPS
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    o1 = state(t, 0.0); o2 = state(t, 0.5)
    ao = max(o1[0], o2[0])
    if ao > 0:
        a = np.zeros((H, W, 4), np.uint8); a[..., 3] = (amb * ao * 255).astype(np.uint8)
        c.alpha_composite(Image.fromarray(a, "RGBA"))
    paste(c, img1, pos1, *o1)
    paste(c, img2, pos2, *o2)
    c.save(f"{OUT}/f_{i:04d}.png", compress_level=1)
print("frames", n, "block", top, top + block_h)
