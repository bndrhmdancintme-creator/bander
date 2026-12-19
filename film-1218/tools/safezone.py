"""Safe-zone check: for every Sketch, find the beats where the camera frames it and report how far its drawn
extents reach in frame height. The 1218 typography band starts at 51% of frame height: a drawing must stay above."""
import json, pathlib, sys
P = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P)); sys.path.insert(0, str(P.parent / ".agents/skills/cinematic-film/scripts"))
from engine import Doc
import scene, illus
doc = Doc(P); film = scene.build_film(doc)
segs = doc.timing["segments"]
rows = []
for it in film.items:
    if not isinstance(it, illus.Sketch):
        continue
    x0, y0, x1, y1 = it.world_ext()
    worst = None
    for s in segs:
        a, b = max(s["start"] + 0.4, it.t_in + 0.3), s["out"] - 0.1
        if b <= a:
            continue
        for k in range(9):
            t = a + (b - a) * k / 8
            if it.t_out is not None and t > it.t_out + 0.6:
                continue
            cx, cy, z, r = film.camera(t)
            fy0 = 0.5 + (y0 - cy) * z / 6827; fy1 = 0.5 + (y1 - cy) * z / 6827
            fx0 = 0.5 + (x0 - cx) * z / 3840; fx1 = 0.5 + (x1 - cx) * z / 3840
            on = fx1 > 0.05 and fx0 < 0.95 and fy1 > 0 and fy0 < 1
            if not on:
                continue
            hero = abs((x0 + x1) / 2 - cx) * z < 1200 and fy0 < 0.5      # the framed subject
            if hero and (worst is None or fy1 > worst[0]):
                worst = (fy1, s["id"], t, fy0, fx0, fx1)
    if worst:
        rows.append((worst[1], round(worst[2], 2), round(worst[3], 3), round(worst[0], 3), round(worst[4], 2), round(worst[5], 2)))
bad = 0
for r in sorted(rows):
    flag = "OK" if r[3] <= 0.51 else "CLASH"
    bad += flag != "OK"
    print(f"beat {r[0]:>2}  t={r[1]:7.2f}  top {r[2]:.3f}  bottom {r[3]:.3f}  x {r[4]:+.2f}..{r[5]:+.2f}  {flag}")
print("clashes:", bad, "of", len(rows))
json.dump(rows, open(P / "out" / "safezone.json", "w"))
