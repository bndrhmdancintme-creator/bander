#!/usr/bin/env python3
"""Face track -> smooth crop path for ffmpeg-skill `fit.py --fit crop --crop-path`.

  track.py INPUT -o path.json [--aspect 9:16] [--sample-fps 6]

Detection only: no pixel is generated or altered. The camera holds still inside a dead zone, eases when the
subject leaves it, and cuts (never pans) across a shot change. `motion_inside` is the share of movement the
crop keeps; a low value usually means gesturing hands or a held mic fall outside it.
"""
import argparse, json, os, pathlib
import cv2, numpy as np

CACHE = pathlib.Path(os.environ.get("EDIT_SQUAD_CACHE", pathlib.Path.home() / ".cache/edit-squad"))


def smooth(xs, dt, dead, tau):
    """Dead-zone follow, then a zero-phase ease so the move does not lag the subject."""
    hold, cur = [], float(np.median(xs[:5]))
    for x in xs:
        if abs(x - cur) > dead:
            cur = x - np.sign(x - cur) * dead
        hold.append(cur)
    k = max(1, int(round(3 * tau / dt)))
    g = np.exp(-0.5 * (np.arange(-k, k + 1) * dt / tau) ** 2)
    return np.convolve(np.pad(hold, k, mode="edge"), g / g.sum(), mode="valid")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input"); ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--aspect", default="9:16"); ap.add_argument("--sample-fps", type=float, default=6)
    a = ap.parse_args()
    cap = cv2.VideoCapture(a.input)
    if not cap.isOpened():
        raise SystemExit(f"cannot open {a.input}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, round(fps / a.sample_fps))
    rows, n, det, prev, W, H = [], 0, None, None, 0, 0
    while cap.grab():
        if n % step == 0:
            ok, f = cap.retrieve()
            if not ok:
                break
            if det is None:
                H, W = f.shape[:2]
                s = 640 / max(W, H)
                size = (round(W * s), round(H * s))
                det = cv2.FaceDetectorYN.create(str(CACHE / "models/yunet.onnx"), "", size, 0.6)
            small = cv2.resize(f, size)
            faces = det.detect(small)[1]
            hist = cv2.calcHist([small], [0, 1, 2], None, [8] * 3, [0, 256] * 3).ravel()
            hist /= hist.sum()
            gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(np.int16)
            cut = prev is not None and float(np.minimum(hist, prev[0]).sum()) < 0.5
            mot = None if prev is None or cut else (np.abs(gray - prev[1]) > 12).sum(0)
            face = max(faces, key=lambda r: r[2] * r[3]) if faces is not None else None
            box = None if face is None else (face[:4] / s).tolist()
            rows.append({"t": n / fps, "cut": cut, "box": box, "mot": mot})
            prev = (hist, gray)
        n += 1
    if not rows:
        raise SystemExit("no frames decoded")
    aw, ah = map(int, a.aspect.split(":"))
    # the largest even-sized window that is the asked shape to within a pixel
    cw, ch = next((w, h) for h in range(min(H, W * ah // aw) // 2 * 2, 0, -2) for w in [2 * round(h * aw / ah / 2)]
                  if w <= W and abs(w * ah - h * aw) <= ah // 2)

    shots, cur = [], []
    for r in rows:
        if r["cut"] and cur:
            shots.append(cur); cur = []
        cur.append(r)
    shots.append(cur)
    dt, points, inside, total, face_ok, face_n = step / fps, [], 0.0, 0.0, 0, 0
    for si, shot in enumerate(shots):
        ts = np.array([r["t"] for r in shot])
        seen = [i for i, r in enumerate(shot) if r["box"]]
        if seen:
            xs = np.interp(ts, ts[seen], [shot[i]["box"][0] + shot[i]["box"][2] / 2 for i in seen])
            ys = np.interp(ts, ts[seen], [shot[i]["box"][1] + shot[i]["box"][3] / 2 for i in seen])
        else:  # no face: centre on where the movement is, else the frame centre; one fixed framing
            m = sum((r["mot"] for r in shot if r["mot"] is not None), np.zeros(size[0]))
            c = (np.arange(len(m)) @ m / m.sum()) / s if m.sum() else W / 2
            xs, ys = np.full(len(ts), c), np.full(len(ts), H / 2)
        cx = smooth(xs, dt, cw * 0.06, 0.35)
        cy = smooth(ys, dt, ch * 0.06, 0.35)
        x = np.clip(cx - cw / 2, 0, W - cw)
        y = np.clip(cy - ch * 0.38, 0, H - ch)  # face sits in the upper-middle, clear of the app UI at the bottom
        if si and points:
            points.append({**points[-1], "t": round(float(ts[0]), 4)})  # hold, then cut on this frame
        for i, r in enumerate(shot):
            px, py = int(x[i]) // 2 * 2, int(y[i]) // 2 * 2
            points.append({"t": round(float(ts[i]), 4), "x": px, "y": py})
            if r["mot"] is not None:
                total += r["mot"].sum(); inside += r["mot"][int(px * s):int((px + cw) * s)].sum()
            if r["box"]:
                bx, by, bw, bh = r["box"]; face_n += 1
                face_ok += bx >= px and bx + bw <= px + cw and by >= py and by + bh <= py + ch
    pathlib.Path(a.output).write_text(json.dumps({"width": cw, "height": ch, "points": points}))
    rep = {"source": [W, H], "window": [cw, ch], "shots": len(shots), "samples": len(rows),
           "face_seen": round(face_n / len(rows), 3), "face_inside": round(face_ok / face_n, 3) if face_n else None,
           "motion_inside": round(float(inside / total), 3) if total else None, "upscale_to_1080": round(1080 / cw, 2)}
    rep["warnings"] = [w for c, w in [
        (rep["face_seen"] < 0.6, "face seen in under 60% of samples: look at the frames"),
        (face_n and face_ok < face_n, "the face leaves the window at some point"),
        (total and rep["motion_inside"] < 0.9, "movement outside the crop (hands/mic?): consider fit=blur, or a wider aspect"),
        (cw < 1080, f"crop is only {cw}px wide, so a 1080 export upscales it")] if c]
    print(json.dumps(rep))


if __name__ == "__main__":
    main()
