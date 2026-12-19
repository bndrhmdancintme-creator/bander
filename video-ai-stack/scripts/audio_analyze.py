#!/usr/bin/env python
"""Beat / onset / energy-peak / loudness analysis for SFX and cut sync. Writes JSON.
usage: audio_analyze.py INPUT [--out file.json]"""
import argparse, json, subprocess, tempfile, os
import numpy as np, librosa, soundfile as sf, pyloudnorm as pyln
ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("--out"); a = ap.parse_args()
tmp = tempfile.mktemp(suffix=".wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-ac", "1", "-ar", "22050", tmp], check=True)
y, sr = librosa.load(tmp, sr=None)
tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
onsets = librosa.onset.onset_detect(y=y, sr=sr, units="time", backtrack=True)
rms = librosa.feature.rms(y=y)[0]; t = librosa.times_like(rms, sr=sr)
pk = librosa.util.peak_pick(rms, pre_max=20, post_max=20, pre_avg=40, post_avg=40, delta=float(np.std(rms)) * 0.5, wait=20)
silent = librosa.effects.split(y, top_db=35)
d, srf = sf.read(tmp); lufs = pyln.Meter(srf).integrated_loudness(d)
os.remove(tmp)
res = {"duration": round(len(y) / sr, 3), "tempo_bpm": round(float(np.atleast_1d(tempo)[0]), 2),
       "beats": [round(float(b), 3) for b in beats], "onsets": [round(float(o), 3) for o in onsets],
       "energy_peaks": [round(float(t[i]), 3) for i in pk], "integrated_lufs": round(float(lufs), 2),
       "non_silent": [[round(s / sr, 3), round(e / sr, 3)] for s, e in silent]}
s = json.dumps(res, indent=1)
if a.out: open(a.out, "w").write(s)
print(json.dumps({k: (v if not isinstance(v, list) else f"{len(v)} items") for k, v in res.items()}))
