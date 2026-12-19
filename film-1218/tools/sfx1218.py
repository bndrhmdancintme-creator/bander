"""1218 SFX stem from beats.json, synthesised (nothing to license).

  H beats  Sub-Bass Boom on line 1          T beats  Heavy Whoosh peaking on the gold line
  B beats  soft riser landing on line 2     C beats  Low Atmospheric Drone swell, clean fade
  plus a very low atmospheric drone bed under the whole film, swelling into each chapter start and
  dipping to silence for one beat before the faith line (deliberate silence).

usage: python3 tools/sfx1218.py [--project film-1218] [--out audio/sfx1218.wav]
"""
import argparse, json, pathlib
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, resample_poly

SR = 48000


def load(p):
    sr, x = wavfile.read(p)
    x = x.astype(np.float32)
    if x.dtype != np.float32 or np.abs(x).max() > 1.5:
        x = x / 32768.0
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    if sr != SR:
        x = resample_poly(x, SR, sr, axis=0).astype(np.float32)
    return x


def synth_boom(d=2.4):
    t = np.arange(int(SR * d)) / SR
    f = 34 + 70 * np.exp(-t * 9)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.6)
    x += 0.25 * sosfilt(butter(2, 180, "low", fs=SR, output="sos"), np.random.default_rng(1).standard_normal(len(t))) * np.exp(-t * 14)
    return np.stack([x, x], 1).astype(np.float32) / np.abs(x).max()


def riser(d=1.3, rng=np.random.default_rng(3)):
    t = np.arange(int(SR * d)) / SR
    nz = sosfilt(butter(2, [400, 3000], "band", fs=SR, output="sos"), rng.standard_normal(len(t)))
    tone = np.sin(2 * np.pi * np.cumsum(180 + 420 * (t / d) ** 2) / SR)
    env = (t / d) ** 2.2 * np.minimum(1, (d - t) / 0.04)
    x = (nz / np.abs(nz).max() * 0.6 + tone * 0.4) * env
    return np.stack([x, x], 1).astype(np.float32)


def drone(d, swell=0.8, fade=2.5, base=55.0):
    t = np.arange(int(SR * d)) / SR
    saw = lambda f: 2 * ((t * f) % 1) - 1
    x = saw(base) + saw(base * 1.007) + 0.6 * saw(base * 1.5) + 0.3 * np.sin(2 * np.pi * base / 2 * t)
    x = sosfilt(butter(4, 260, "low", fs=SR, output="sos"), x)
    x *= 1 + 0.15 * np.sin(2 * np.pi * 0.23 * t)
    x = x / (np.abs(x).max() + 1e-9) * np.minimum(1, t / swell) * np.clip((d - t) / fade, 0, 1)
    return np.stack([x, x * 0.96], 1).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=str(pathlib.Path(__file__).resolve().parents[1]))
    ap.add_argument("--out", default="audio/sfx1218.wav")
    a = ap.parse_args()
    P = pathlib.Path(a.project)
    d = json.load(open(P / "beats.json", encoding="utf-8"))
    beats, dur = d["beats"], d["duration"]
    boom = load(P / "src" / "sfx_boom.wav") if (P / "src" / "sfx_boom.wav").exists() else synth_boom()
    whoosh = load(P / "src" / "sfx_whoosh.wav")
    rs = riser()
    track = np.zeros((int(SR * (dur + 8)), 2), np.float32)

    def put(x, at, gain):
        i = int(round(at * SR))
        if i < 0:
            x = x[-i:]; i = 0
        n = min(len(x), len(track) - i)
        track[i:i + n] += x[:n] * gain

    cues = []
    for b in beats:
        if b["type"] == "H":
            put(boom, b["s"] + 0.06, 0.50); cues.append(("sub-bass boom", b["s"] + 0.06))
        elif b["type"] == "T":
            put(whoosh, b["t2"] - 0.16, 0.34); cues.append(("heavy whoosh", b["t2"]))
        elif b["type"] == "B":
            put(rs, b["t2"] - 1.3, 0.16); cues.append(("riser", b["t2"]))
        elif b["type"] == "C":
            L = max(4.0, b["e"] - b["s"] + 3.0)
            put(drone(L, 0.5, 2.5, 49.0), b["s"], 0.30); cues.append(("atmospheric drone", b["s"]))

    # bed: continuous low drone, swelling into chapter starts, silent for the beat before faith
    bed = drone(dur, 3.0, 4.0, 41.2)[:, :] * 0.07
    env = np.ones(len(bed), np.float32)
    tt = np.arange(len(bed)) / SR
    for b in beats:
        if b["chapter_start"]:
            env += 0.9 * np.exp(-((tt - b["s"]) / 0.9) ** 2)
    faith = next((b for b in beats if b["type"] == "C"), None)
    if faith:
        prev = beats[beats.index(faith) - 1]
        env *= 1 - 0.95 * np.clip(np.minimum((tt - prev["s"]) / 0.6, (faith["t2"] - tt) / 0.3), 0, 1)
    put(bed * env[:, None], 0.0, 1.0)

    track = track[:int(SR * dur)]
    peak = float(np.abs(track).max())
    if peak > 0.95:
        track *= 0.95 / peak
    (P / "audio").mkdir(exist_ok=True)
    wavfile.write(P / a.out, SR, track.astype(np.float32))
    json.dump([dict(type=k, t=round(t, 3)) for k, t in cues], open(P / "out" / "sfx1218_cues.json", "w"), indent=1)
    print(f"{len(cues)} 1218 cues + drone bed -> {a.out} (peak {peak:.2f})")


if __name__ == "__main__":
    main()
