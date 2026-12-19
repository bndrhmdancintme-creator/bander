#!/usr/bin/env python
"""Analyze a reference video so an edit can match it: pacing (shot lengths, cuts/min, cut-on-beat ratio),
color/grade per shot (palette, luma, contrast, saturation, warmth), motion energy, loudness/tempo,
aspect/fps, and a contact sheet of one frame per shot.
usage: ref_analyze.py REF.mp4 [--out DIR]"""
import argparse, json, pathlib, subprocess, statistics
import numpy as np, cv2
from scenedetect import detect, ContentDetector
ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("--out"); a = ap.parse_args()
inp = pathlib.Path(a.input); out = pathlib.Path(a.out or inp.parent / f"{inp.stem}_ref"); out.mkdir(parents=True, exist_ok=True)
probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(inp)], capture_output=True, text=True).stdout)
v = next(s for s in probe["streams"] if s["codec_type"] == "video")
num, den = map(int, v["r_frame_rate"].split("/")); fps = num / den; dur = float(probe["format"]["duration"])
sc = detect(str(inp), ContentDetector(threshold=27, min_scene_len=4)) or []
shots = [(s.get_seconds(), e.get_seconds()) for s, e in sc] or [(0.0, dur)]
cap = cv2.VideoCapture(str(inp))
def frame_at(t):
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000); ok, f = cap.read(); return f if ok else None
def grade(f):
    small = cv2.resize(f, (180, int(180 * f.shape[0] / f.shape[1])))
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32); hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
    L = lab[..., 0] * 100 / 255
    px = small.reshape(-1, 3).astype(np.float32)
    _, lbl, cen = cv2.kmeans(px, 5, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3, cv2.KMEANS_PP_CENTERS)
    cnt = np.bincount(lbl.ravel(), minlength=5); order = np.argsort(-cnt)
    pal = ["#%02x%02x%02x" % tuple(int(c) for c in cen[i][::-1]) for i in order]
    return {"luma_mean": round(float(L.mean()), 1), "contrast": round(float(np.percentile(L, 95) - np.percentile(L, 5)), 1),
            "black_pt": round(float(np.percentile(L, 1)), 1), "white_pt": round(float(np.percentile(L, 99)), 1),
            "saturation": round(float(hsv[..., 1].mean() / 255), 3),
            "warmth_b": round(float(lab[..., 2].mean() - 128), 2), "tint_a": round(float(lab[..., 1].mean() - 128), 2), "palette": pal}
rows, thumbs = [], []
for i, (s, e) in enumerate(shots):
    f = frame_at((s + e) / 2)
    if f is None: continue
    g = grade(f); f2 = frame_at(min(e - 0.05, s + 0.25)); f1 = frame_at(s + 0.05)
    motion = float(np.mean(cv2.absdiff(cv2.cvtColor(f1, cv2.COLOR_BGR2GRAY), cv2.cvtColor(f2, cv2.COLOR_BGR2GRAY)))) if f1 is not None and f2 is not None else 0
    rows.append({"shot": i, "start": round(s, 3), "end": round(e, 3), "len": round(e - s, 3), "motion": round(motion, 2), **g})
    th = cv2.resize(f, (216, int(216 * f.shape[0] / f.shape[1]))); cv2.putText(th, f"{i}:{e-s:.1f}s", (6, 22), 0, 0.6, (0, 255, 255), 2); thumbs.append(th)
if thumbs:
    cols = 6; h, w = thumbs[0].shape[:2]; blank = np.zeros_like(thumbs[0])
    grid = [np.hstack(thumbs[r:r + cols] + [blank] * (cols - len(thumbs[r:r + cols]))) for r in range(0, len(thumbs), cols)]
    cv2.imwrite(str(out / "contact_sheet.jpg"), np.vstack(grid))
audio = {}
if any(s["codec_type"] == "audio" for s in probe["streams"]):
    r = subprocess.run(["python", str(pathlib.Path(__file__).parent / "audio_analyze.py"), str(inp), "--out", str(out / "audio.json")], capture_output=True, text=True)
    if r.returncode == 0:
        audio = json.load(open(out / "audio.json"))
cuts = [s for s, _ in shots[1:]]
beats = np.array(audio.get("beats", []))
on_beat = sum(1 for c in cuts if beats.size and np.min(np.abs(beats - c)) < 0.08) / len(cuts) if cuts and beats.size else None
lens = [r["len"] for r in rows]
summary = {"file": str(inp), "width": v["width"], "height": v["height"], "fps": round(fps, 3), "duration": round(dur, 2),
    "shots": len(rows), "cuts_per_min": round(len(cuts) / dur * 60, 1), "avg_shot_len": round(statistics.mean(lens), 2), "median_shot_len": round(statistics.median(lens), 2),
    "cut_on_beat_ratio": None if on_beat is None else round(on_beat, 2), "tempo_bpm": audio.get("tempo_bpm"), "integrated_lufs": audio.get("integrated_lufs"),
    "grade_avg": {k: round(float(np.mean([r[k] for r in rows])), 2) for k in ["luma_mean", "contrast", "black_pt", "white_pt", "saturation", "warmth_b", "tint_a"]},
    "avg_motion": round(float(np.mean([r["motion"] for r in rows])), 2)}
json.dump({"summary": summary, "shots": rows}, open(out / "reference.json", "w"), indent=1)
print(json.dumps(summary, indent=1)); print(f"-> {out}/reference.json, contact_sheet.jpg")
