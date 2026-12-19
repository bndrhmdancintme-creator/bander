"""Thin the skill's automatic camera whooshes so the 1218 hits stay meaningful.
Drops any whoosh within 1.0 s of a 1218 boom/whoosh, keeps at most one per 2.5 s, and lowers the rest.
usage: python3 tools/thin_cues.py   (rewrites sfx_cues.json in place; run after render.py --cues)"""
import json, pathlib
P = pathlib.Path(__file__).resolve().parents[1]
doc = json.load(open(P / "sfx_cues.json")); cues = doc["cues"]
hits = [c["t"] for c in json.load(open(P / "out" / "sfx1218_cues.json")) if c["type"] in ("sub-bass boom", "heavy whoosh")]
out, last = [], -9.0
for c in sorted(cues, key=lambda c: c["t"]):
    if c["type"] == "whoosh":
        if any(abs(c["t"] - h) < 1.0 for h in hits) or c["t"] - last < 2.5:
            continue
        last = c["t"]; c["gain"] = round(min(c.get("gain", 0.5), 0.45), 2)
    out.append(c)
doc["cues"] = out
json.dump(doc, open(P / "sfx_cues.json", "w"), indent=1)
print(f"{len(cues)} -> {len(out)} cues ({sum(c['type']=='whoosh' for c in out)} whooshes)")
