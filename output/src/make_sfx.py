import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, stft, istft

SR = 44100
rng = np.random.default_rng(7)

def norm(x, peak=0.89):
    return x / np.max(np.abs(x)) * peak

# ---- 1. Deep cinematic sub hit / boom ----
d = 2.6; t = np.arange(int(SR * d)) / SR
f = 38 + 72 * np.exp(-t / 0.07)                     # pitch drop 110 -> 38 Hz
ph = 2 * np.pi * np.cumsum(f) / SR
body = np.sin(ph) * np.exp(-t / 0.75)
body += 0.35 * np.sin(2 * ph) * np.exp(-t / 0.25)   # harmonic for small speakers
body = np.tanh(1.6 * body)
click = rng.standard_normal(len(t)) * np.exp(-t / 0.012)
click = sosfilt(butter(2, 3500, 'low', fs=SR, output='sos'), click)
rumble = sosfilt(butter(4, 160, 'low', fs=SR, output='sos'), rng.standard_normal(len(t))) * np.exp(-t / 0.9)
rumble = rumble / np.max(np.abs(rumble))
boom = body + 0.45 * click / np.max(np.abs(click)) + 0.28 * rumble
boom *= np.minimum(1, t / 0.002)
boom = norm(boom)
wavfile.write("sfx_boom.wav", SR, np.stack([boom, boom], 1).astype(np.float32))

# ---- 2. Deep metallic whoosh / sweep ----
d = 1.5; n = int(SR * d); t = np.arange(n) / SR
noise = rng.standard_normal(n)
fr, tt, Z = stft(noise, SR, nperseg=1024)
PEAK = 0.16                                          # loudest point (s) after onset
centre = np.interp(tt, [0, PEAK, 0.55, d], [250, 2200, 900, 400])
width = np.interp(tt, [0, PEAK, d], [0.6, 1.0, 0.7])
lf = np.log2(np.maximum(fr, 20))[:, None]
mask = np.exp(-((lf - np.log2(centre)[None]) / width[None]) ** 2)
mask += 0.5 * np.exp(-((lf - np.log2(90)) / 0.8) ** 2)   # low body
_, sw = istft(Z * mask, SR, nperseg=1024); sw = sw[:n]
env = np.where(t < PEAK, (t / PEAK) ** 1.6, np.exp(-(t - PEAK) / 0.32))
sw = sw / np.max(np.abs(sw)) * env
# metallic shimmer: inharmonic partials, fast decay
met = sum(a * np.sin(2 * np.pi * fq * t + p) for fq, a, p in [(1187, 1, 0), (1871, .7, 1), (2733, .5, 2), (3519, .3, .5)])
met *= np.where(t < PEAK, (t / PEAK) ** 2, np.exp(-(t - PEAK) / 0.22)) * 0.12
sub = np.sin(2 * np.pi * (55 * t + 0)) * np.where(t < PEAK, t / PEAK, np.exp(-(t - PEAK) / 0.35)) * 0.35
mono = norm(sw + met + sub)
pan = np.interp(t, [0, PEAK, d], [0.15, 0.5, 0.85])       # right -> left sweep
L = mono * np.cos(pan * np.pi / 2) * 1.41; R = mono * np.sin(pan * np.pi / 2) * 1.41
st = np.stack([L, R], 1); st = st / np.max(np.abs(st)) * 0.89
wavfile.write("sfx_whoosh.wav", SR, st.astype(np.float32))
print("whoosh peak at", PEAK)
