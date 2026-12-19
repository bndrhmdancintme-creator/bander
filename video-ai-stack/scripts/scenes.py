#!/usr/bin/env python
"""Scene/cut detection (PySceneDetect) -> JSON cut list + shot-length stats.
usage: scenes.py INPUT [--threshold 27] [--out cuts.json] [--split DIR]"""
import argparse, json, statistics
from scenedetect import detect, ContentDetector, split_video_ffmpeg
ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("--threshold", type=float, default=27.0)
ap.add_argument("--out"); ap.add_argument("--split"); a = ap.parse_args()
sc = detect(a.input, ContentDetector(threshold=a.threshold, min_scene_len=6))
shots = [{"start": round(s.get_seconds(), 3), "end": round(e.get_seconds(), 3), "len": round((e - s).get_seconds(), 3)} for s, e in sc]
lens = [s["len"] for s in shots] or [0]
res = {"shots": shots, "count": len(shots), "avg_shot_len": round(statistics.mean(lens), 3), "median_shot_len": round(statistics.median(lens), 3), "cuts": [s["start"] for s in shots[1:]]}
if a.out: json.dump(res, open(a.out, "w"), indent=1)
if a.split: split_video_ffmpeg(a.input, sc, output_dir=a.split)
print(json.dumps({k: v for k, v in res.items() if k != "shots"}))
