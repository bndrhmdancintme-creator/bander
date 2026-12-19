#!/usr/bin/env python
"""Render crisp Arabic (RTL, shaped, ligatures) text to a transparent PNG.
Uses Pillow+libraqm (HarfBuzz/FriBidi) when available, else arabic-reshaper + python-bidi.
usage: arabic_text.py "النص" out.png [--font PATH] [--size 140] [--color #fff] [--stroke 0] [--width 1080]"""
import argparse, pathlib
from PIL import Image, ImageDraw, ImageFont, features
import os
FONTS = pathlib.Path(os.environ.get("VAS_HOME", pathlib.Path.home() / "video-ai-stack")) / "fonts"
ap = argparse.ArgumentParser()
ap.add_argument("text"); ap.add_argument("out"); ap.add_argument("--font", default=str(FONTS / "Tajawal-Black.ttf"))
ap.add_argument("--size", type=int, default=140); ap.add_argument("--color", default="#ffffff")
ap.add_argument("--stroke", type=int, default=0); ap.add_argument("--stroke-color", default="#000000")
ap.add_argument("--width", type=int, default=1080); ap.add_argument("--pad", type=int, default=40)
a = ap.parse_args()
raqm = features.check("raqm")
font = ImageFont.truetype(a.font, a.size, layout_engine=ImageFont.Layout.RAQM if raqm else ImageFont.Layout.BASIC)
lines = a.text.split("\\n")
if not raqm:
    import arabic_reshaper
    from bidi.algorithm import get_display
    lines = [get_display(arabic_reshaper.reshape(l)) for l in lines]
kw = {"direction": "rtl", "language": "ar"} if raqm else {}
d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
boxes = [d0.textbbox((0, 0), l, font=font, stroke_width=a.stroke, **kw) for l in lines]
lh = int(a.size * 1.35); H = lh * len(lines) + 2 * a.pad
W = max(a.width, max(b[2] - b[0] for b in boxes) + 2 * a.pad)
img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
for i, (l, b) in enumerate(zip(lines, boxes)):
    x = (W - (b[2] - b[0])) // 2 - b[0]; y = a.pad + i * lh
    d.text((x, y), l, font=font, fill=a.color, stroke_width=a.stroke, stroke_fill=a.stroke_color, **kw)
img.save(a.out); print(f"{a.out} {W}x{H} engine={'raqm' if raqm else 'reshaper+bidi'}")
