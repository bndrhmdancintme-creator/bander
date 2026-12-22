#!/usr/bin/env python3
"""Wind-only cleanup: turn down low-frequency gusts, only while they blow. Speech above 180 Hz is not processed.

  wind.py IN.wav OUT.wav [--max-cut 24]

No denoiser, no neural model, no synthesis: this is a moving low shelf. With no wind found, samples pass through.
"""
import argparse, json
import numpy as np, soundfile as sf
from scipy.ndimage import binary_opening, maximum_filter1d, uniform_filter1d
from scipy.signal import istft, stft


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input"); ap.add_argument("output"); ap.add_argument("--max-cut", type=float, default=24)
    a = ap.parse_args()
    x, sr = sf.read(a.input, always_2d=True, dtype="float64")
    n = 4096
    f, t, Z = stft(x.T, sr, nperseg=n, noverlap=n * 3 // 4)
    p = (np.abs(Z) ** 2).mean(0)
    db = lambda v: 10 * np.log10(v + 1e-12)
    rumble = db(p[(f >= 10) & (f < 70)].sum(0))    # below any speaking voice
    voice = db(p[(f >= 180) & (f < 4000)].sum(0))
    floor = max(np.percentile(rumble, 10), -70)
    gust = (rumble > -45) & ((rumble > voice + 3) | (rumble > floor + 15))
    gust = binary_opening(gust, np.ones(max(1, round(0.3 / (t[1] - t[0])))))  # wind lasts; a plosive (p, b) does not
    share = float(gust.mean())
    if share < 0.02:
        sf.write(a.output, x, sr, subtype="PCM_24")
        print(json.dumps({"wind": False, "gust_share": round(share, 3)})); return
    # cut each gust down to 12 dB under the voice, or the clip's own calm level
    target = np.maximum(floor, np.median(voice) - 12)
    cut = np.where(gust, np.clip(rumble - target, 0, a.max_cut), 0)
    cut = uniform_filter1d(maximum_filter1d(cut, 5), 5)
    shelf = np.clip((180 - f) / (180 - 90), 0, 1)  # full cut below 90 Hz, none from 180 Hz up
    y = istft(Z * 10 ** (-(shelf[:, None] * cut[None]) / 20), sr, nperseg=n, noverlap=n * 3 // 4)[1].T
    y = np.pad(y, ((0, max(0, len(x) - len(y))), (0, 0)))[: len(x)]
    sf.write(a.output, y, sr, subtype="PCM_24")
    q = (np.abs(stft(y.T, sr, nperseg=n, noverlap=n * 3 // 4)[2]) ** 2).mean(0)
    hi = f >= 200
    print(json.dumps({"wind": True, "gust_share": round(share, 3), "max_cut_db": round(float(cut.max()), 1),
                      "rumble_change_db": round(float(db(q[(f >= 10) & (f < 70)].sum()) - db(p[(f >= 10) & (f < 70)].sum())), 1),
                      "voice_band_change_db": round(float(db(q[hi].sum()) - db(p[hi].sum())), 3)}))


if __name__ == "__main__":
    main()
