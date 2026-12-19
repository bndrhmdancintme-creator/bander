"""Gallery of every illus.py drawing, fully drawn, on the wall texture (for checking readability)."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / ".agents/skills/cinematic-film/scripts"))
import skia, numpy as np
from PIL import Image
from engine import Res, tile_image, draw_text
import illus as I
P = pathlib.Path(__file__).resolve().parents[1]
res = Res(0.5, P / "assets" / "prep", P / "fonts")
T = 0.0
arts = {
 "prison": I.prison(0, 0.5), "alone": I.alone(0, 0.5), "worse": I.worse(0, 0.2), "wallet": I.wallet(0), "bricks": I.bricks(0, 1),
 "magnifier": I.magnifier(0, 1), "clock": I.clock(0, 1, label="12 HRS"), "desk": I.desk(0), "river": I.river(0, 0.5), "calendar": I.calendar(0, "90 DAYS"),
 "week": I.week(0, [0.1 * k for k in range(7)]), "store": I.storefront(0, "MARKETING AGENCY"), "store_collapse": I.storefront(0, "MARKETING AGENCY", 0.5, 0.5),
 "walker": I.walker(0, "CLIENT 01"), "crowd": I.crowd(0, 1), "handshake": I.handshake(0, ("FARES", "BANDER")), "pen": I.pen_sign(0),
 "sunrise": I.sunrise(0), "target": I.target(0, 0.5), "stairs": I.stairs(0, 1), "phone": I.phone(0, "HIKMAT BANDER") + [I.rays(0)],
 "crossroads": I.crossroads(0, 0.3), "scissors": I.rope(0, 9) + I.scissors(0.8), "growth": I.growth(0), "apology": I.apology(0, 0.3),
 "burden": I.burden(0, 0.5), "candle": I.candle(0, 0.3), "hourglass": I.hourglass(0, 4), "trophy": I.trophy(0), "stage": I.stage(0),
 "tickets": I.tickets(0), "eye": I.eye(0), "heads": I.heads(0), "binoculars": I.binoculars(0), "tag": I.tag(0), "gut": I.gut(0, 0.5),
 "phonecall": I.phonecall(0), "tee": [I.G(0, 0.1, I.tee(0, 0, 700))], "globe": I.globe(0, 0.2, 0.4), "wearers": I.wearers(0),
 "mountain": I.mountain(0, 1), "bulb": I.lightbulb(0, 0.4), "ships": I.ships(0, 0.5), "look_back": I.look_back(0), "victory": I.victory(0),
 "briefcase": I.briefcase(0), "shop_open": I.shop_open(0), "talk": I.talk(0), "tower": I.tower(0, 9), "footprints": I.footprints(0, 1),
 "door": I.door_light(0, 0.6), "share": I.share_phone(0),
}
cell = 360; cols = 9
names = list(arts); rows = (len(names) + cols - 1) // cols
surf = skia.Surface(cols * cell, rows * cell)
with surf as c:
    c.clear(skia.Color(12, 9, 7))
    tile_image(c, res.image("cork_dark.png", 1024), skia.Rect.MakeWH(cols * cell, rows * cell), 600, clip=False)
    for k, n in enumerate(names):
        cx = (k % cols) * cell + cell / 2; cy = (k // cols) * cell + cell / 2
        sk = I.Sketch(cx, cy, cell * 0.8, arts[n])
        sk.draw(c, res, 3.0)
        draw_text(c, res, n, cx - cell / 2 + 8, cy - cell / 2 + 22, 20, "cond", (255, 255, 255), 0.8)
surf.makeImageSnapshot().save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/g.png", skia.kPNG)
print("ok", len(names))
