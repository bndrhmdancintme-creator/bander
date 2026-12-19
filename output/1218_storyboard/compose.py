"""1218 storyboard compositor: graded A-roll frames -> 9 annotated 9:16 panels -> one sheet."""
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops, ImageEnhance

FD = os.path.expanduser("~/video-ai-stack/fonts")
AR = os.path.join(FD, "Tajawal-Black.ttf")
LAT = os.path.join(FD, "Rubik[wght].ttf")
LATB = os.path.join(FD, "IBMPlexSansArabic-Bold.ttf")
W, H = 1080, 1920
GOLD_T, GOLD_B = (229, 169, 59), (212, 155, 40)

def font(p, s):
    return ImageFont.truetype(p, s, layout_engine=ImageFont.Layout.RAQM)

def zoom(im, z, cx=540, cy=760):
    if z == 1: return im
    w, h = W / z, H / z
    x0 = min(max(cx - w / 2, 0), W - w); y0 = min(max(cy - h / 2, 0), H - h)
    return im.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((W, H), Image.LANCZOS)

def text_mask(txt, size, maxw=900):
    while True:
        f = font(AR, size)
        l, t, r, b = f.getbbox(txt, direction="rtl", language="ar")
        if r - l <= maxw or size < 40: break
        size -= 4
    m = Image.new("L", (r - l + 40, b - t + 40), 0)
    ImageDraw.Draw(m).text((20 - l, 20 - t), txt, font=f, fill=255, direction="rtl", language="ar")
    return m

def place_white(im, txt, cy, size=74):
    m = text_mask(txt, size); x = (W - m.width) // 2; y = cy - m.height // 2
    sh = Image.new("L", im.size, 0); sh.paste(m, (x + 4, y + 7)); sh = sh.filter(ImageFilter.GaussianBlur(10))
    im.paste(Image.new("RGB", im.size, (8, 6, 4)), (0, 0), sh.point(lambda v: int(v * .9)))
    im.paste(Image.new("RGB", m.size, (255, 255, 255)), (x, y), m)
    return (x, y, x + m.width, y + m.height)

def place_gold(im, txt, cy, size=100, sweep=None):
    m = text_mask(txt, size); x = (W - m.width) // 2; y = cy - m.height // 2
    sh = Image.new("L", im.size, 0); sh.paste(m, (x + 3, y + 6)); sh = sh.filter(ImageFilter.GaussianBlur(9))
    im.paste(Image.new("RGB", im.size, (10, 6, 0)), (0, 0), sh.point(lambda v: int(v * .85)))
    gl = Image.new("L", im.size, 0); gl.paste(m, (x, y)); gl = gl.filter(ImageFilter.GaussianBlur(16))
    glow = Image.new("RGB", im.size, (240, 170, 50))
    im.paste(glow, (0, 0), gl.point(lambda v: int(v * .55)))
    grad = Image.new("RGB", m.size)
    d = ImageDraw.Draw(grad)
    for j in range(m.height):
        k = j / max(1, m.height - 1)
        d.line([(0, j), (m.width, j)], fill=tuple(int(GOLD_T[i] * (1 - k) + GOLD_B[i] * k) for i in range(3)))
    if sweep is not None:  # light band clipped to glyphs
        band = Image.new("L", m.size, 0); bd = ImageDraw.Draw(band)
        bx = int(sweep * m.width)
        bd.polygon([(bx - 40, 0), (bx + 30, 0), (bx - 10, m.height), (bx - 80, m.height)], fill=235)
        band = band.filter(ImageFilter.GaussianBlur(14))
        grad.paste(Image.new("RGB", m.size, (255, 246, 222)), (0, 0), band)
    im.paste(grad, (x, y), m)
    if sweep is not None:  # horizontal lens flare line across the frame
        fl = Image.new("L", im.size, 0); fd = ImageDraw.Draw(fl)
        ly = y + m.height // 2; fx = x + int(sweep * m.width)
        for i in range(0, W, 4):
            a = max(0, 1 - abs(i - fx) / 640) ** 1.2
            fd.line([(i, ly - 1), (i + 4, ly - 1)], fill=int(255 * a), width=5)
        fd.ellipse([fx - 40, ly - 40, fx + 40, ly + 40], fill=230)
        fl = fl.filter(ImageFilter.GaussianBlur(3))
        im.paste(Image.new("RGB", im.size, (255, 226, 160)), (0, 0), fl)
    return (x, y, x + m.width, y + m.height)

def brackets(im, box, pad=34, L=64, t=7, col=(245, 232, 205)):
    d = ImageDraw.Draw(im); x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    for (cx, cy, sx, sy) in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
        d.rectangle(sorted([cx, cx + sx * L]) and [min(cx, cx + sx * L), min(cy, cy + sy * t), max(cx, cx + sx * L), max(cy, cy + sy * t)], fill=col)
        d.rectangle([min(cx, cx + sx * t), min(cy, cy + sy * L), max(cx, cx + sx * t), max(cy, cy + sy * L)], fill=col)

def gobo(im):  # prison-bar shadow, soft, slightly angled
    m = Image.new("L", (W + 400, H), 0); d = ImageDraw.Draw(m)
    for i in range(0, W + 400, 150): d.rectangle([i, 0, i + 46, H], fill=205)
    m = m.rotate(7, resample=Image.BICUBIC).crop((200, 0, 200 + W, H)).filter(ImageFilter.GaussianBlur(14))
    im.paste(Image.new("RGB", im.size, (6, 4, 2)), (0, 0), m)

def vignette(im, s=.45):
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).ellipse([-260, -200, W + 260, H + 200], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(220)); dark = ImageEnhance.Brightness(im).enhance(1 - s)
    return Image.composite(im, dark, m)

def tc_chip(im, txt):
    d = ImageDraw.Draw(im); f = font(LAT, 40); f.set_variation_by_axes([600])
    l, t, r, b = d.textbbox((0, 0), txt, font=f)
    d.rounded_rectangle([36, 40, 36 + r - l + 40, 40 + b - t + 26], 14, fill=(0, 0, 0, 0), outline=(255, 255, 255), width=3)
    d.text((56 - l, 53 - t), txt, font=f, fill=(255, 255, 255))

Y1, Y2 = 1295, 1412
P = [  # t, beat, zoom, center, l1, l2, opts
 dict(t="1.0", z=1.04, c=(540, 620), l1="مهما كانت النصائح في هذا الفيديو", l2="ممكن تغير حياتك", br=True),
 dict(t="3.6", z=1.15, c=(540, 560), l1="ما أنصحك", l2=None, br=True),
 dict(t="4.1", z=1.0, l1="ما أنصحك", l2="تطبقها", br=True, sw=.62),
 dict(t="6.0", z=1.0, l1="أنا بندر وفيه ناس", l2="يسموني حكمة بندر"),
 dict(t="8.5", z=1.10, c=(540, 640), l1="من لما انخرجت", l2="من السجن", br=True, gobo=True, dip=.82),
 dict(t="10.2", z=1.03, c=(540, 600), l1="كنت أحتاج أحد", l2="يطبطب عليّ", warm=True),
 dict(t="12.6", z=1.06, c=(540, 620), l1="ولكن اللي كان يخلي الموضوع أسوأ", l2=None, tz=1.02),
 dict(t="14.9", z=1.0, l1="إني رجعت", l2="للصفر المادي", br=True, sw=.35, vig=.35),
 dict(t="15.6", z=1.0, l1="إني رجعت", l2="للصفر المادي", br=True, vig=.45, desat=.88),
]

def panel(p):
    im = Image.open(f"graded/t{p['t']}.png").convert("RGB")
    im = zoom(im, p["z"], *(p.get("c") or (540, 760)))
    if p.get("gobo"): gobo(im)
    if p.get("dip"): im = ImageEnhance.Brightness(im).enhance(p["dip"])
    if p.get("desat"): im = ImageEnhance.Color(im).enhance(p["desat"])
    if p.get("vig"): im = vignette(im, p["vig"])
    sc = Image.new("L", (W, H), 0); ImageDraw.Draw(sc).ellipse([40, 1150, W - 40, 1560], fill=120)
    sc = sc.filter(ImageFilter.GaussianBlur(90)); im.paste(Image.new("RGB", im.size, (10, 6, 2)), (0, 0), sc)
    s = p.get("tz", 1)
    b1 = place_white(im, p["l1"], Y1 if p["l2"] else Y1 + 40, int(80 * s))
    box = b1
    if p["l2"]:
        b2 = place_gold(im, p["l2"], Y2, int(112 * s), p.get("sw"))
        box = (min(b1[0], b2[0]), b1[1], max(b1[2], b2[2]), b2[3])
    if p.get("br"): brackets(im, box)
    tc_chip(im, "00:" + f"{float(p['t']):05.2f}")
    return im

if __name__ == "__main__":
    os.makedirs("panels", exist_ok=True)
    for i, p in enumerate(P):
        panel(p).save(f"panels/p{i+1}.png")
    print("panels ok")
