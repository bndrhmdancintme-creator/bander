import os
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import compose as C
PR = "/home/user/bander/output/1218_cinematic/out/probe/"
OUT = "/home/user/bander/output/1218_cinematic/"
# kind: A = A-roll frame (graded), D = documentary insert (cinematic-film engine render)
P = [
 dict(k="A", src="graded/t1.0.png", t=1.0, z=1.04, c=(540, 620), l1="مهما كانت النصائح في هذا الفيديو", l2="ممكن تغير حياتك", br=True),
 dict(k="A", src="graded/t4.1.png", t=4.1, z=1.0, l1="ما أنصحك", l2="تطبقها", br=True, sw=.62),
 dict(k="A", src="graded/t6.0.png", t=6.0, z=1.0, l1="أنا بندر وفيه ناس", l2="يسموني حكمة بندر"),
 dict(k="D", src=PR + "t0007.75.png", t=7.75, l1="من لما انخرجت", l2=None, br=True),
 dict(k="D", src=PR + "t0008.55.png", t=8.55, l1="من لما انخرجت", l2="من السجن", br=True, gobo=True),
 dict(k="A", src="graded/t10.2.png", t=10.2, z=1.03, c=(540, 600), l1="كنت أحتاج أحد", l2="يطبطب عليّ"),
 dict(k="A", src="graded/t12.6.png", t=12.6, z=1.06, c=(540, 620), l1="ولكن اللي كان يخلي الموضوع أسوأ", l2=None, tz=1.02),
 dict(k="D", src=PR + "t0014.15.png", t=14.15, l1="إني رجعت", l2=None, br=True),
 dict(k="D", src=PR + "t0015.00.png", t=15.0, l1="إني رجعت", l2="للصفر المادي", br=True, sw=.25),
]
LB = [
 ("B1", "00.00–03.29", "HOOK", "A-ROLL · Micro-Push 100 > 108% (ease-in-out)", "SUB-BASS BOOM 00.03"),
 ("B2", "03.29–04.63", "TWIST", "A-ROLL · Punch 115% on ما, Match-Scale snap 100%", "HEAVY WHOOSH peak 04.13"),
 ("B3", "04.63–07.60", "WARMTH", "A-ROLL · Anchor Hold 100% (camera cut 04.67)", "voice only"),
 ("B4", "07.60–08.34", "GRAVITY", "DOC INSERT · his frame drops as a print", "pop + paper slap, -6 dB"),
 ("B4", "08.34–09.02", "WEIGHT", "DOC · push 105 > 118% · bars shadow · underline", "SUB-BASS 08.48 — السجن"),
 ("B5", "09.02–11.20", "CONFESSION", "A-ROLL (print comes alive) · 100 > 104% slow", "LOW DRONE in, -28 LUFS"),
 ("B6", "11.20–14.10", "TENSION", "A-ROLL · Micro-Push 104 > 107%, breathing", "soft riser > 13.28"),
 ("B7", "14.10–14.86", "REALIZATION", "DOC · tight on his print 130%, Pull-Back starts", "HEAVY WHOOSH on the move"),
 ("B7", "14.86–15.82", "PAYOFF", "DOC · Pull-Back to 58% · '0' stamp · Anchor Hold", "SUB-BASS + stamp 14.86 — للصفر"),
]
def panel(p):
    im = Image.open(p["src"]).convert("RGB")
    if p["k"] == "A":
        im = C.zoom(im, p.get("z", 1), *(p.get("c") or (540, 760)))
    if p.get("gobo"): C.gobo(im)
    if p["k"] == "A":
        sc = Image.new("L", (C.W, C.H), 0); ImageDraw.Draw(sc).ellipse([40, 1150, C.W - 40, 1560], fill=120)
        from PIL import ImageFilter
        sc = sc.filter(ImageFilter.GaussianBlur(90)); im.paste(Image.new("RGB", im.size, (10, 6, 2)), (0, 0), sc)
    s = p.get("tz", 1)
    b = C.place_white(im, p["l1"], C.Y1 if p["l2"] else C.Y1 + 40, int(80 * s)); box = b
    if p["l2"]:
        b2 = C.place_gold(im, p["l2"], C.Y2, int(112 * s), p.get("sw")); box = (min(b[0], b2[0]), b[1], max(b[2], b2[2]), b2[3])
    if p.get("br"): C.brackets(im, box)
    C.tc_chip(im, f"00:{p['t']:05.2f}")
    if p["k"] == "D":
        d = ImageDraw.Draw(im); f = ImageFont.truetype(os.path.expanduser("~/video-ai-stack/fonts/IBMPlexSansArabic-Bold.ttf"), 34)
        d.rounded_rectangle([C.W - 330, 40, C.W - 36, 100], 14, fill=(176, 30, 26)); d.text((C.W - 312, 46), "DOC INSERT", font=f, fill=(255, 255, 255))
    return im
def lat(sz, w=600):
    n = {400: "Medium", 600: "SemiBold", 700: "Bold"}[min((400, 600, 700), key=lambda k: abs(k - w))]
    return ImageFont.truetype(os.path.expanduser(f"~/video-ai-stack/fonts/IBMPlexSansArabic-{n}.ttf"), sz, layout_engine=ImageFont.Layout.RAQM)
SW, SH, PW, PH, LBL, HDR = 2160, 3840, 560, 996, 124, 492
GAP = (SW - 3 * PW) // 4
S = Image.new("RGB", (SW, SH), (14, 12, 10)); d = ImageDraw.Draw(S)
d.text((GAP, 26), "1218 · CINEMATIC PROOF OF CONCEPT · 00:00 – 00:15", font=lat(60, 700), fill=(245, 240, 230))
d.text((GAP, 108), "A-roll + 2 documentary inserts (cinematic-film skill, 'wall' look) · his real footage only · ledger = recreation · approval preview, not a render", font=lat(28, 400), fill=(190, 180, 165))
# scale curve graph
gx0, gx1, gy0, gy1 = GAP + 60, SW - GAP, 190, 440
d.rounded_rectangle([GAP, 170, SW - GAP, 470], 16, outline=(60, 54, 46), width=2)
d.text((GAP + 14, 178), "SCALE %", font=lat(22, 600), fill=(150, 140, 125))
T = 15.82; X = lambda t: gx0 + (gx1 - gx0 - 20) * t / T; Y = lambda v: gy1 - (gy1 - gy0 - 30) * (v - 55) / (135 - 55)
for v in (60, 100, 130):
    d.line([(gx0, Y(v)), (gx1 - 20, Y(v))], fill=(44, 40, 34), width=1); d.text((GAP + 14, Y(v) - 14), f"{v}", font=lat(20, 400), fill=(120, 112, 100))
import math
def ease(u): return 0.5 - 0.5 * math.cos(math.pi * max(0, min(1, u)))
segs = [  # (t0, t1, v0, v1, doc)
 (0, 3.29, 100, 108, 0), (3.29, 3.35, 108, 115, 0), (3.35, 4.13, 115, 115, 0), (4.13, 4.18, 115, 100, 0), (4.18, 7.60, 100, 100, 0),
 (7.60, 9.02, 105, 118, 1), (9.02, 11.20, 100, 104, 0), (11.20, 14.10, 104, 107, 0), (14.10, 14.86, 130, 62, 1), (14.86, 15.82, 62, 58, 1)]
for t0, t1, v0, v1, doc in segs:
    if doc: d.rectangle([X(t0), gy0 + 4, X(t1), gy1], fill=(58, 22, 18))
    pts = [(X(t0 + (t1 - t0) * i / 30), Y(v0 + (v1 - v0) * ease(i / 30))) for i in range(31)]
    d.line(pts, fill=(229, 169, 59), width=5)
for b, t in [("B1", 0), ("B2", 3.29), ("B3", 4.63), ("B4", 7.6), ("B5", 9.02), ("B6", 11.2), ("B7", 14.1)]:
    d.line([(X(t), gy0), (X(t), gy1)], fill=(80, 72, 60), width=1); d.text((X(t) + 6, gy1 + 2), b, font=lat(20, 700), fill=(200, 190, 175))
d.text((X(7.7), gy0 + 6), "DOC", font=lat(20, 700), fill=(230, 120, 100)); d.text((X(14.15), gy0 + 6), "DOC", font=lat(20, 700), fill=(230, 120, 100))
for i, p in enumerate(P):
    r, c = divmod(i, 3); x = GAP + c * (PW + GAP); y = HDR + r * (PH + LBL)
    S.paste(panel(p).resize((PW, PH), Image.LANCZOS), (x, y))
    b, t, emo, cut, sfx = LB[i]
    col = (176, 30, 26) if P[i]["k"] == "D" else (229, 169, 59)
    d.rounded_rectangle([x, y + PH + 10, x + 64, y + PH + 46], 8, fill=col)
    d.text((x + 11, y + PH + 10), b, font=lat(26, 700), fill=(14, 12, 10) if P[i]["k"] == "A" else (255, 255, 255))
    d.text((x + 76, y + PH + 10), f"{t}  ·  {emo}", font=lat(25, 700), fill=(245, 240, 230))
    d.text((x, y + PH + 52), cut, font=lat(21, 400), fill=(200, 192, 178))
    d.text((x, y + PH + 82), "SFX  " + sfx, font=lat(21, 600), fill=(229, 169, 59))
S.save(OUT + "1218_Cinematic_POC_Storyboard.png", optimize=True); print("ok")
