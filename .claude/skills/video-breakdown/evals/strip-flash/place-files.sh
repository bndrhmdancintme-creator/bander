#!/usr/bin/env bash
# Input: strips.mp4, a 12 s clip drawn in code with known answers (a 钢琴卡点闪白-style photo strip effect):
#   a band across the middle of a 540x960 frame split into 7 columns by 6 px black gaps;
#   4 pictures, each mostly one colour (green, pink, yellow, blue), come in one column at a time; every change
#   turns that column white for 1 frame, then shows the new picture;
#   column order per picture: 3,5,7,2,4,6,1 / 2,4,6,7,5,3,1 / 4,6,2,7,5,3,1 / 7,1,6,2,5,3,4;
#   each change sits on a piano-like note; the notes come 0.2-0.45 s apart, off a steady kick at 100 BPM;
#   at 11.0 s all 7 columns cut to black together.
# Needs Python 3 with numpy, and FFmpeg.
set -eu
python - <<'PY'
import subprocess, wave
import numpy as np
W, H, FPS, SR, DUR = 540, 960, 30, 44100, 12.0
rng = np.random.default_rng(11)
# note times: irregular, 0.2-0.45 s apart, from 0.6 s; 28 changes, one per note
gaps = rng.choice([0.2, 0.27, 0.33, 0.4, 0.45], size=27)
notes = list(np.round(0.6 + np.concatenate([[0], np.cumsum(gaps)]), 3))
orders = [[3, 5, 7, 2, 4, 6, 1], [2, 4, 6, 7, 5, 3, 1], [4, 6, 2, 7, 5, 3, 1], [7, 1, 6, 2, 5, 3, 4]]
hues = [(60, 170, 70), (235, 110, 170), (240, 200, 50), (60, 120, 230)]
END = 11.0
BAND = (300, 660)
GAP = 6
cw = (W - 6 * GAP) // 7
cols = [(k * (cw + GAP), k * (cw + GAP) + cw) for k in range(7)]
yy, xx = np.mgrid[0:BAND[1] - BAND[0], 0:W]
pics = []
for k, c in enumerate(hues):
    img = np.zeros((BAND[1] - BAND[0], W, 3), np.float32) + np.array(c, np.float32)
    shade = 0.75 + 0.25 * np.sin(xx / 37 + k) * np.cos(yy / 29 - k)
    img *= shade[..., None]
    for _ in range(14):  # soft blobs, so it reads as a picture, not a flat card
        cx, cy, r = rng.uniform(0, W), rng.uniform(0, BAND[1] - BAND[0]), rng.uniform(15, 45)
        m = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))[..., None]
        img = img * (1 - 0.5 * m) + 255 * 0.5 * m
    pics.append(np.clip(img, 0, 255))
events = {}
i = 0
for p, order in enumerate(orders):
    for c in order:
        events.setdefault(c - 1, []).append((int(round(notes[i] * FPS)), p))
        i += 1
cut = int(END * FPS)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                        "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "v.mp4"], stdin=subprocess.PIPE)
for f in range(int(DUR * FPS)):
    frame = np.full((H, W, 3), 18, np.float32)
    band = np.zeros((BAND[1] - BAND[0], W, 3), np.float32)
    if f < cut:
        for c, (a, b) in enumerate(cols):
            cur, flash = -1, False
            for f0, p in events.get(c, []):
                if f >= f0:
                    cur, flash = p, (f == f0)
            if flash:
                band[:, a:b] = 255
            elif cur >= 0:
                band[:, a:b] = pics[cur][:, a:b]
    frame[BAND[0]:BAND[1]] = band
    enc.stdin.write(frame.astype(np.uint8).tobytes())
enc.stdin.close(); enc.wait()
# sound: a quiet steady kick at 100 BPM, and a piano-like pluck on every note (a few extra notes too)
N = int(DUR * SR)
t = np.arange(N) / SR
mix = np.zeros(N)
def place(at, sig, g):
    i = int(at * SR); n = min(len(sig), N - i)
    if n > 0: mix[i:i + n] += g * sig[:n]
for b in np.arange(0.3, DUR, 0.6):
    k = np.arange(int(0.2 * SR)) / SR
    place(b, np.sin(2 * np.pi * (50 + 80 * np.exp(-k * 30)) * k) * np.exp(-k * 16), 0.25)
scale = [261.6, 293.7, 329.6, 392.0, 440.0, 523.3, 587.3]
for n, at in enumerate(notes + [0.35, 4.9, 8.8]):
    k = np.arange(int(0.6 * SR)) / SR
    f0 = scale[n % len(scale)]
    pl = sum(np.sin(2 * np.pi * f0 * h * k) / h ** 1.5 for h in (1, 2, 3, 4)) * np.exp(-k * 7)
    pl[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    place(at, pl, 0.35)
mix = np.clip(mix / np.abs(mix).max() * 0.7, -1, 1)
with wave.open("a.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "v.mp4", "-i", "a.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                "-shortest", "strips.mp4"], check=True)
PY
rm -f v.mp4 a.wav
