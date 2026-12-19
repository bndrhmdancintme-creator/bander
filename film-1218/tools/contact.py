"""Self-review sheet: board probe stills + the 1218 typography band composited, labelled by time.

usage: python3 tools/contact.py out/probe out/contact.png [cols]
(probe stills from render.py --probe; the band is re-rendered at each still's time)
"""
import json, pathlib, re, sys
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import overlay1218 as ov

P = pathlib.Path(__file__).resolve().parents[1]


def main():
    probe, out = pathlib.Path(sys.argv[1]), sys.argv[2]
    cols = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    beats = json.load(open(P / "beats.json", encoding="utf-8"))["beats"]
    ov.prepare(beats, ov.Typo(str(P / "src" / "Tajawal-Black.ttf")))
    files = sorted(probe.glob("t*.png"))
    tiles = []
    for f in files:
        t = float(re.findall(r"t([\d.]+)\.png", f.name)[0])
        im = Image.open(f).convert("RGBA")
        k = im.width / ov.W
        cv = ov.frame(beats, t, {})
        if cv is not None:
            band = Image.fromarray((cv.clip(0, 1) * 255).astype("uint8"), "RGBA")
            band = band.resize((im.width, int(ov.BAND_H * k)), Image.LANCZOS)
            im.alpha_composite(band, (0, int(ov.BAND_Y * k)))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 120, 30), fill=(0, 0, 0, 160)); d.text((6, 6), f"{t:7.2f}s", fill=(255, 255, 255, 255))
        tiles.append(im.convert("RGB"))
    tw, th = tiles[0].size
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    sheet.save(out); print(out, len(tiles), "tiles")


if __name__ == "__main__":
    main()
