#!/usr/bin/env bash
# Input: lesson.mp4, a 16 s clip drawn in code with known sound, so the answers are exact:
#   0-9 s   a voice-like tone (gliding pitch, syllables of uneven length, short pauses) over quiet music at
#           120 BPM, 12 dB under it, never ducked;
#   5.37 s  one springy cartoon-like hit (a click, then a wobbling tone), off the beat (130 ms from the nearest
#           eighth note);
#   9-16 s  no voice; the music changes to 96 BPM, another sound, 18 dB louder than before (the whole mix about
#           6 dB louder, because the voice stops).
# The picture is two flat colours, changing at 9 s. Needs Python 3 with numpy, and FFmpeg.
set -eu
python - <<'PY'
import subprocess, wave
import numpy as np
SR = 44100
rng = np.random.default_rng(7)
N = 16 * SR
t = np.arange(N) / SR
def db(x): return 10 ** (x / 20)
def place(buf, at, sig, gain=1.0):
    i = int(at * SR); n = min(len(sig), len(buf) - i)
    if n > 0: buf[i:i + n] += gain * sig[:n]
def kick(f0=55, d=0.25):
    k = np.arange(int(d * SR)) / SR
    return np.sin(2 * np.pi * (f0 + 90 * np.exp(-k * 30)) * k) * np.exp(-k * 14)
def noise_hit(d=0.06, decay=60):
    k = np.arange(int(d * SR)) / SR
    return rng.standard_normal(len(k)) * np.exp(-k * decay)
music = np.zeros(N)
# part 1: 0-9 s, 120 BPM: kick on beats, hat on eighths, soft chord pad
for b in np.arange(0, 9, 0.5):
    place(music, b, kick(), 0.8)
for e in np.arange(0, 9, 0.25):
    place(music, e, np.diff(noise_hit(), prepend=0), 0.25)
pad = sum(np.sin(2 * np.pi * f * t) for f in (220, 277.2, 329.6)) / 3 * 0.12
music[: 9 * SR] += pad[: 9 * SR]
# part 2: 9-16 s, 96 BPM: heavier kick, clap on 2 and 4, square bass
beat = 60 / 96
for k, b in enumerate(np.arange(9, 16, beat)):
    place(music, b, kick(48, 0.35), 1.0)
    if k % 2 == 1:
        place(music, b, noise_hit(0.12, 25), 0.6)
sq = np.sign(np.sin(2 * np.pi * 73.4 * t)) * 0.10
music[9 * SR:] += sq[9 * SR:]
# levels: part 1 at -28 dBFS RMS, part 2 at -10 dBFS RMS
def rms(x): return np.sqrt(np.mean(x ** 2)) + 1e-12
music[: 9 * SR] *= db(-28) / rms(music[: 9 * SR])
music[9 * SR:] *= db(-10) / rms(music[9 * SR:])
# a voice-like tone: harmonics on a gliding pitch, syllables of uneven length with smooth edges, pauses
voice = np.zeros(N)
at = 0.3
while at < 8.6:
    phrase_end = min(8.6, at + rng.uniform(1.4, 2.4))
    while at < phrase_end:
        d = rng.uniform(0.14, 0.34)
        k = np.arange(int(d * SR)) / SR
        f0 = 150 * 2 ** (rng.uniform(-4, 5) / 12) * (1 + 0.04 * np.sin(2 * np.pi * 5 * k))
        ph = 2 * np.pi * np.cumsum(f0) / SR
        syl = sum(np.sin(h * ph) / h for h in range(1, 12)) * np.sin(np.pi * k / d) ** 2
        place(voice, at, syl)
        at += d + rng.uniform(0.0, 0.05)
    at += rng.uniform(0.35, 0.6)
voice *= db(-16) / rms(voice[voice != 0])
# one off-beat springy hit at 5.37 s
k = np.arange(int(0.35 * SR)) / SR
ph = 2 * np.pi * np.cumsum(500 + 400 * np.sin(2 * np.pi * 9 * k)) / SR
boing = sum(np.sin(h * ph) / h for h in (1, 2, 3, 4)) * np.exp(-k * 9)
boing[: int(0.012 * SR)] += rng.standard_normal(int(0.012 * SR)) * 0.8  # the click that starts it
boing *= db(-12) / rms(boing[: int(0.1 * SR)])
fx = np.zeros(N)
place(fx, 5.37, boing)
mix = np.clip(music + voice + fx, -1, 1)
pcm = (mix * 32767).astype(np.int16)
with wave.open("lesson.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=0x1d2b3a:s=540x960:r=30:d=9",
                "-f", "lavfi", "-i", "color=c=0xe07b39:s=540x960:r=30:d=7",
                "-i", "lesson.wav",
                "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "lesson.mp4"],
               check=True)
PY
rm -f lesson.wav
