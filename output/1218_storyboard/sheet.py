import os
from PIL import Image, ImageDraw, ImageFont
from compose import font, AR, LAT
SW, SH = 2160, 3840; PW, PH = 600, 1067; GAP = 90; HDR = 240; LBL = 133
L = [  # beat, time, emotion, cut, sfx
 ("B1", "00:00.00–03.29", "HOOK · CURIOSITY", "Slow push 100 > 108% · L-brackets in", "SUB-BASS BOOM 00.03"),
 ("B2", "00:03.29–04.13", "TWIST · JOLT", "Hard punch-in 115% at 03.35 — ما", "riser start (tucked)"),
 ("B2", "00:04.13–04.63", "TWIST · LAND", "Snap back 100% · Lens Light Sweep", "HEAVY WHOOSH peak 04.13"),
 ("B3", "00:04.63–07.60", "IDENTITY · WARMTH", "Camera cut 04.67 · wide, no accents", "voice only"),
 ("B4", "00:07.60–09.02", "GRAVITY · WEIGHT", "Push 100 > 112% · bar shadow · -18% exp", "SUB-BASS 08.48 — السجن"),
 ("B5", "00:09.02–11.20", "VULNERABLE · CLOSE", "Slow push 100 > 104% · warm lift", "LOW DRONE in, -28 LUFS"),
 ("B6", "00:11.20–14.10", "TENSION · BUILD", "Creep 100 > 106% · text micro-zoom 102%", "soft riser  >  13.28"),
 ("B7", "00:14.10–14.86", "THE FLOOR DROPS", "Snap to wide 100% · vignette · sweep", "WHOOSH + SUB 14.86 — للصفر"),
 ("B7", "00:14.86–15.82", "SMALL · STRIPPED", "Hold · desat 12% · brackets out 15.82", "drone tail  >  duck out"),
]
S = Image.new("RGB", (SW, SH), (14, 12, 10)); d = ImageDraw.Draw(S)
PLEX = {400:'IBMPlexSansArabic-Medium.ttf',600:'IBMPlexSansArabic-SemiBold.ttf',700:'IBMPlexSansArabic-Bold.ttf',800:'IBMPlexSansArabic-Bold.ttf'}
def lat(sz, w=500):
    return ImageFont.truetype(os.path.expanduser('~/video-ai-stack/fonts/')+PLEX[min(PLEX, key=lambda k: abs(k-w))], sz, layout_engine=ImageFont.Layout.RAQM)
d.text((GAP, 40), "1218  —  STORYBOARD PREVIEW  ·  00:00 – 00:15", font=lat(66, 800), fill=(245, 240, 230))
d.text((GAP, 138), "9:16 · 30 fps · Tajawal Black · L1 #FFFFFF + shadow · L2 #E5A93B > #D49B28 + glow · warm golden grade · approval preview, not a render",
       font=lat(30, 400), fill=(190, 180, 165))
for i, c in enumerate([(255, 255, 255), (229, 169, 59), (212, 155, 40)]):
    d.rounded_rectangle([SW - GAP - 3 * 70 + i * 70, 60, SW - GAP - 3 * 70 + i * 70 + 54, 114], 10, fill=c)
d.line([(GAP, 205), (SW - GAP, 205)], fill=(229, 169, 59), width=3)
for i in range(9):
    r, c = divmod(i, 3); x = GAP + c * (PW + GAP); y = HDR + r * (PH + LBL)
    p = Image.open(f"panels/p{i+1}.png").resize((PW, PH), Image.LANCZOS); S.paste(p, (x, y))
    b, t, emo, cut, sfx = L[i]
    d.rounded_rectangle([x, y + PH + 14, x + 70, y + PH + 54], 8, fill=(229, 169, 59))
    d.text((x + 13, y + PH + 17), b, font=lat(28, 800), fill=(14, 12, 10))
    d.text((x + 84, y + PH + 16), f"{t}  ·  {emo}", font=lat(26, 700), fill=(245, 240, 230))
    d.text((x, y + PH + 64), cut, font=lat(24, 400), fill=(200, 192, 178))
    d.text((x, y + PH + 96), "SFX  " + sfx, font=lat(24, 600), fill=(229, 169, 59))
os.makedirs("/home/user/bander/output/1218_storyboard", exist_ok=True)
S.save("/home/user/bander/output/1218_storyboard/1218_Storyboard_Preview.png", optimize=True)
print("sheet ok")
