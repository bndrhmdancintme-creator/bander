#!/usr/bin/env python
"""Match the grade of SOURCE footage to a REFERENCE frame/video: builds a 33^3 .cube LUT from
LAB mean/std transfer + per-channel luma-curve histogram matching, then (optionally) applies it via ffmpeg lut3d.
usage: color_match.py SOURCE REFERENCE out.cube [--apply in.mp4 out.mp4] [--strength 0.8]"""
import argparse, subprocess, numpy as np, cv2
ap = argparse.ArgumentParser(); ap.add_argument("source"); ap.add_argument("reference"); ap.add_argument("cube")
ap.add_argument("--apply", nargs=2); ap.add_argument("--strength", type=float, default=0.8); ap.add_argument("--size", type=int, default=33)
a = ap.parse_args()
def frames(p, n=12):
    img = cv2.imread(p)
    if img is not None: return [img]
    cap = cv2.VideoCapture(p); N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1; out = []
    for i in np.linspace(0, N - 1, n).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i)); ok, f = cap.read()
        if ok: out.append(cv2.resize(f, (320, int(320 * f.shape[0] / f.shape[1]))))
    return out
def lab_px(fs): return np.vstack([cv2.cvtColor(f, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32) for f in fs])
S, R = lab_px(frames(a.source)), lab_px(frames(a.reference))
ms, ss, mr, sr_ = S.mean(0), S.std(0) + 1e-6, R.mean(0), R.std(0) + 1e-6
# luma tone curve via quantile matching
q = np.linspace(0, 100, 257); qs, qr = np.percentile(S[:, 0], q), np.percentile(R[:, 0], q)
qs = np.maximum.accumulate(qs + np.arange(len(qs)) * 1e-4)
N = a.size; g = np.linspace(0, 1, N)
b, gg, r = np.meshgrid(g, g, g, indexing="ij")  # cube order: R fastest
rgb = np.stack([r, gg, b], -1).reshape(-1, 3)
bgr8 = (rgb[:, ::-1] * 255).astype(np.uint8).reshape(-1, 1, 3)
lab = cv2.cvtColor(bgr8, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
new = lab.copy()
new[:, 0] = np.interp(lab[:, 0], qs, qr)
new[:, 1:] = (lab[:, 1:] - ms[1:]) / ss[1:] * sr_[1:] + mr[1:]
new = lab + (new - lab) * a.strength
out = cv2.cvtColor(np.clip(new, 0, 255).astype(np.uint8).reshape(-1, 1, 3), cv2.COLOR_LAB2BGR).reshape(-1, 3)[:, ::-1] / 255.0
with open(a.cube, "w") as fh:
    fh.write(f'TITLE "vas color_match"\nLUT_3D_SIZE {N}\n')
    for p in out: fh.write(f"{p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n")
print(f"{a.cube}: src L/a/b mean {ms.round(1)} -> ref {mr.round(1)}")
if a.apply:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.apply[0], "-vf", f"lut3d={a.cube}:interp=tetrahedral", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "copy", a.apply[1]], check=True)
    print(a.apply[1])
