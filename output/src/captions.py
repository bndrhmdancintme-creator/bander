"""Render word-by-word Arabic captions from a WhisperX JSON and stream RGBA frames to stdout.

usage: python3 captions.py words.json font.ttf duration_s > raw_rgba
Writes chunks.txt (for review) next to the JSON.
"""
import sys, json, math, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 720, 1280, 30
JS, FONT, DUR = sys.argv[1], sys.argv[2], float(sys.argv[3])
SIZE = 52
MAXW = 650
MAXWORDS = 4
CY = int(H * 0.68)          # chest safe area
WHITE = (246, 244, 240)
GOLD = (229, 169, 59)

data = json.load(open(JS, encoding="utf-8"))
words = []
for seg in data["segments"]:
    for w in seg.get("words", []):
        t = w["word"].strip()
        if t:
            words.append({"w": t, "s": w.get("start"), "e": w.get("end")})
# fill missing timestamps by interpolation
for i, w in enumerate(words):
    if w["s"] is None:
        prev = next((words[j]["e"] for j in range(i - 1, -1, -1) if words[j]["e"] is not None), 0)
        nxt = next((words[j]["s"] for j in range(i + 1, len(words)) if words[j]["s"] is not None), prev + 0.4)
        w["s"], w["e"] = prev, max(prev + 0.15, nxt)

font = ImageFont.truetype(FONT, SIZE, layout_engine=ImageFont.Layout.RAQM)
def wbox(t):
    b = font.getbbox(t, direction="rtl", language="ar"); return b
SPACE = int(SIZE * 0.28)
ASC, DESC = font.getmetrics()

PAD = 26
cache = {}
def word_img(t, color):
    k = (t, color)
    if k in cache: return cache[k]
    b = wbox(t)
    tw = b[2] - b[0]
    cw, ch = tw + 2 * PAD, ASC + DESC + 2 * PAD
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).text((PAD - b[0], PAD), t, font=font, fill=255, direction="rtl", language="ar")
    a = np.array(mask, np.float32) / 255
    sh = np.array(mask.filter(ImageFilter.GaussianBlur(5)), np.float32) / 255
    sh = np.roll(np.roll(sh, 4, 0), 1, 1) * 0.9
    glow = np.array(mask.filter(ImageFilter.GaussianBlur(16)), np.float32) / 255 * 0.7
    dark = np.clip(1 - (1 - sh) * (1 - glow), 0, 1)
    alpha = a + dark * (1 - a)
    fc = np.array(color, np.float32) / 255
    rgb = (fc * a[..., None] + 0.02 * (dark * (1 - a))[..., None]) / np.maximum(alpha, 1e-6)[..., None]
    out = np.dstack([rgb, alpha])
    im = Image.fromarray((out * 255).astype(np.uint8), "RGBA")
    cache[k] = (im, tw)
    return cache[k]

# ---- chunking ----
def width_of(ws):
    return sum(wbox(w["w"])[2] - wbox(w["w"])[0] for w in ws) + SPACE * (len(ws) - 1)
GLUE = set("في من ما لا أنا انا اللي حكمة إني أني اني إنه أنه انه عشان لما على عن مو و رح كل هذا هذه ذيك أنت ولكن لأنه أكبر أفضل".split())
chunks, cur = [], []
for i, w in enumerate(words):
    glue = cur and cur[-1]["w"] in GLUE and len(cur) < MAXWORDS + 1
    if cur and ((len(cur) >= MAXWORDS and not glue) or width_of(cur + [w]) > MAXW or w["s"] - cur[-1]["e"] > 0.45):
        chunks.append(cur); cur = []
    cur.append(w)
    if re.search(r"[.،؟?!,]$", w["w"]):
        chunks.append(cur); cur = []
if cur: chunks.append(cur)
spans = []
for k, c in enumerate(chunks):
    s = c[0]["s"]; e = c[-1]["e"]
    nxt = chunks[k + 1][0]["s"] if k + 1 < len(chunks) else DUR
    e = nxt if nxt - e < 0.6 else e + 0.3
    spans.append((s, min(e, DUR)))
with open(JS.rsplit("/", 1)[0] + "/chunks.txt", "w", encoding="utf-8") as f:
    for (s, e), c in zip(spans, chunks):
        f.write(f"{s:7.2f}-{e:7.2f}  {' '.join(w['w'] for w in c)}\n")

def ease_out_back(x, k=1.7):
    x = min(max(x, 0), 1) - 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2

def chunk_frame(ci, t):
    c = chunks[ci]; s, e = spans[ci]
    active = None
    for j, w in enumerate(c):
        if w["s"] <= t + 0.02: active = j
    items = [word_img(w["w"], GOLD if j == active else WHITE) for j, w in enumerate(c)]
    total = sum(tw for _, tw in items) + SPACE * (len(items) - 1)
    lw = total + 2 * PAD; lh = ASC + DESC + 2 * PAD
    line = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    x = lw - PAD  # RTL: first word on the right
    for im, tw in items:
        line.alpha_composite(im, (x - tw - PAD, 0)); x -= tw + SPACE
    p = (t - s) / 0.16
    sc = 0.82 + 0.18 * ease_out_back(p)
    op = min(1, max(0, p * 2)) * min(1, max(0, (e - t) / 0.08))
    dy = (1 - min(1, max(0, p))) * 14
    return line, sc, op, dy

out = sys.stdout.buffer
n = int(round(DUR * FPS))
blank = bytes(W * H * 4)
ci = 0
for i in range(n):
    t = i / FPS
    while ci < len(chunks) and spans[ci][1] <= t: ci += 1
    if ci >= len(chunks) or spans[ci][0] > t:
        out.write(blank); continue
    line, sc, op, dy = chunk_frame(ci, t)
    if abs(sc - 1) > 1e-3:
        line = line.resize((max(1, int(line.width * sc)), max(1, int(line.height * sc))), Image.BILINEAR)
    if op < 1:
        a = np.array(line); a[..., 3] = (a[..., 3] * op).astype(np.uint8); line = Image.fromarray(a, "RGBA")
    fr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x = (W - line.width) // 2; y = int(CY - line.height / 2 + dy)
    fr.paste(line, (x, y), line) if x < 0 else fr.alpha_composite(line, (x, y))
    out.write(fr.tobytes())
