"""Listen to a video or audio file: the voice, the music and the sound effects over time, measured.

  listen.py VIDEO --out work/listen                                  # separates stems itself when demucs is installed
  listen.py VIDEO --out work/listen --stems work/stems/htdemucs/source --transcript work/t/transcript.json
  listen.py VIDEO --out work/listen --visual "freeze=52.65,text in=53.00,cut=54.83"   # visual moments vs the beat
  listen.py VIDEO --out work/listen --breakdown work/bd/breakdown.json                 # every join vs the beat
  listen.py VIDEO --out work/listen --numpy-only                     # no librosa, CLAP or demucs, even if installed

Writes listen.json and listen.md (the summary it prints). What it measures:

- voice: seconds of voice, pauses, speaking rate (Han characters a second for Chinese and Japanese, words a second
  otherwise, from a `transcribe` transcript), pitch median and spread (librosa), its level;
- music: sections where the music changes (a new track, a lift, a drop), each with its own tempo and beat grid, its
  level, and whether it ducks under the voice or sits low and fixed;
- sound events: sudden sounds in the music stem that are off its beat grid, or much stronger than its beats;
- with --visual or --breakdown: where each picture moment falls on that section's beat grid, and whether a sound
  of its own sits on it.

Optional, and skipped with a line saying so when missing: demucs (stems), librosa (pitch), torch + transformers
(CLAP names for events and music: suggestions with a confidence, never a fact). Only numpy and FFmpeg are needed.
Numbers are hints: references/reading-the-numbers.md ("Listening") says where they go wrong.
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4")  # before numpy and torch load: one heavy job, a few threads
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also under python -I
from analyze import ONSET_LEAD, beat_grid
from common import die, lufs, need, read_json, run, utf8_stdout, write_json

VERSION = "0.2.0"
SR = 22050
STEP = 0.1          # level grid, seconds
OHOP = 256          # onset envelope hop (11.6 ms), as analyze.py
BLOCK = 0.5         # section features, seconds
ON_BEAT = 0.06      # a sound within 60 ms of a beat is on it
ON_BEAT_VISUAL = 0.07  # a picture moment within 70 ms (about two frames), as analyze.py does for cuts
STEMS = ("vocals", "drums", "bass", "other")
CLAP_MODEL = "laion/clap-htsat-unfused"
EVENT_LABELS = [
    "a whoosh swoosh transition", "a camera shutter click", "typewriter typing keys", "a keyboard typing",
    "a mouse click", "a cartoon pop bubble", "a ding bell chime", "a notification sound", "a cartoon boing spring",
    "a record scratch", "a deep cinematic boom impact", "a drum kick and snare beat", "a glitch digital noise",
    "a rising riser sweep", "a cash register cha-ching", "a crowd laughing", "applause", "a magic sparkle shimmer",
    "a whistle", "a slide whistle", "a funny cartoon sound effect", "a camera flash pop", "a page turn paper",
    "a person talking", "pop music with singing"]
MUSIC_LABELS = [
    "upbeat pop music", "cute playful ukulele", "electronic dance music", "hip hop beat", "lofi chill beat", "piano",
    "epic cinematic orchestra", "funny cartoon music", "english pop song with female vocals",
    "english pop song with male vocals", "chinese pop song", "acoustic guitar", "rock music", "ambient pad drone",
    "silence"]
MUSIC_LIKE = {"a drum kick and snare beat", "pop music with singing"}
CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿豈-﫿가-힯]")
LATIN_WORD = re.compile(r"[A-Za-zÀ-ɏḀ-ỿ0-9]+(?:['’][A-Za-z]+)?")


def decode(path, sr=SR):
    """Mono float32 as the mean of the two channels. FFmpeg's own -ac 1 adds them at 0.707 each, which reads a
    centred voice 3 dB louder than its true dBFS."""
    need("ffmpeg")
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-vn", "-ac", "2", "-ar", str(sr),
                        "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)
    return x[: len(x) // 2 * 2].reshape(-1, 2).mean(axis=1).astype(np.float32)


class Log:
    """What ran and what was skipped, said once each, for the summary and listen.json."""

    def __init__(self):
        self.used, self.skipped = [], []

    def skip(self, what, why):
        self.skipped.append(f"{what}: {why}")


def has_module(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


# ------------------------------------------------------------------ signals
def frames(x, win, hop):
    if len(x) < win:
        x = np.pad(x, (0, win - len(x)))
    k = 1 + (len(x) - win) // hop
    return x[np.arange(win)[None, :] + hop * np.arange(k)[:, None]]


def level_db(x):
    """dBFS every 0.1 s, each over 0.2 s."""
    f = frames(x, int(0.2 * SR), int(STEP * SR))
    return 20 * np.log10(np.sqrt((f.astype(np.float64) ** 2).mean(axis=1)) + 1e-5)


def onset_env(x):
    """Spectral flux above its local mean, as analyze.py: high where something new starts. Padded at the front as
    analyze.stft is, so index i * OHOP is the time of the attack, not 36 ms before it."""
    x = np.concatenate([np.zeros(int(round(ONSET_LEAD * SR)), np.float32), np.asarray(x, np.float32)])
    S = np.abs(np.fft.rfft(frames(x, 1024, OHOP) * np.hanning(1024).astype(np.float32), axis=1)).astype(np.float32)
    flux = np.maximum(0, np.diff(np.log1p(S * 10), axis=0)).sum(axis=1)
    flux = np.concatenate([[0], flux])
    return np.maximum(flux - np.convolve(flux, np.ones(9) / 9, mode="same"), 0), S


def autocorr(e):
    e = e - e.mean()
    n = 1 << int(np.ceil(np.log2(2 * len(e) + 1)))
    f = np.fft.rfft(e, n)
    ac = np.fft.irfft(f * np.conj(f), n)[:len(e)]
    return ac / (ac[0] + 1e-9)


def tempo_of(env, ft):
    """(bpm, strength, beat times) for one stretch of onset envelope, or None. Autocorrelation peaks between 60 and
    200 BPM folded into 70-180, the strongest refined to 0.1 BPM with its phase by analyze.beat_grid."""
    if len(env) * ft < 4 or env.max() <= 0:
        return None
    ac = autocorr(env)
    lo, hi = int(60 / 200 / ft), int(60 / 60 / ft) + 1
    peaks = [L for L in range(max(2, lo), min(hi, len(ac) - 1))
             if ac[L] >= ac[L - 1] and ac[L] >= ac[L + 1] and ac[L] > 0.05]
    if not peaks:
        return None
    # the strongest lag, weighed toward 120 BPM (one octave either side costs about a quarter): a pop track at 144
    # BPM has a lag at 72 BPM almost as strong, and an editor counts the faster pulse
    L = max(peaks, key=lambda L: ac[L] * np.exp(-0.5 * np.log2(60 / (L * ft) / 120) ** 2))
    bpm = 60 / (L * ft)
    while bpm < 70:
        bpm *= 2
    while bpm > 180:
        bpm /= 2
    bpm, beats = beat_grid(env, bpm, ft)
    return bpm, float(ac[L]), beats


# ------------------------------------------------------------------ inputs
def find_stems(folder):
    folder = Path(folder)
    if not folder.is_dir():
        die(f"--stems {folder} is not a folder. Give the folder that holds vocals.wav, drums.wav, bass.wav, other.wav.")
    if not (folder / "vocals.wav").is_file():
        found = sorted(folder.rglob("vocals.wav"))
        if len(found) != 1:
            die(f"no vocals.wav in {folder}" + (f" (found {len(found)} below it; give one folder)" if found else
                                                 ". Separate with demucs first, or leave out --stems."))
        folder = found[0].parent
    missing = [s for s in STEMS if not (folder / f"{s}.wav").is_file()]
    if missing:
        die(f"{folder} has no {', '.join(m + '.wav' for m in missing)}; listen.py needs the four htdemucs stems.")
    return folder


def separate(media, out, py, threads, log):
    """Run demucs htdemucs (4 stems) on a WAV copy of the sound. Returns the stems folder or None."""
    wav = out / "mix.wav"
    need("ffmpeg")
    r = run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", media, "-vn", "-ac", "2", "-ar", "44100", wav])
    if r.returncode:
        die(f"FFmpeg could not take the sound out of {media}: {r.stderr.strip()[:300]}")
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS=str(threads))
    print(f"separating voice, drums, bass and other with demucs htdemucs (about 1-3 min a minute of sound on a CPU) ...",
          flush=True)
    t0 = time.time()
    p = subprocess.run([py, "-m", "demucs", "-n", "htdemucs", "-j", "1", "-o", str(out / "stems"), str(wav)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    folder = out / "stems" / "htdemucs" / "mix"
    if p.returncode or not (folder / "vocals.wav").is_file():
        log.skip("stems", "demucs failed: " + (p.stderr.strip().splitlines() or ["no message"])[-1][:200])
        return None
    log.used.append(f"demucs htdemucs ({time.time() - t0:.0f} s)")
    return folder


def demucs_available(py):
    if py == sys.executable:
        return has_module("demucs")
    try:
        return subprocess.run([py, "-c", "import demucs"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def venv_python(folder):
    folder = Path(folder)
    for rel in ("Scripts/python.exe", "bin/python", "bin/python3", "python.exe"):
        if (folder / rel).is_file():
            return str(folder / rel)
    return None


def demucs_candidates():
    """Pythons that may have demucs, most likely first: this one, EDITATLAS_DEMUCS_PYTHON, the one behind a demucs
    command on PATH, and venvs named demucs in the usual places (pipx, ~/.venvs, conda)."""
    out = [sys.executable]
    env = os.environ.get("EDITATLAS_DEMUCS_PYTHON")
    if env:
        out.append(env)
    exe = shutil.which("demucs")
    if exe:
        out.append(venv_python(Path(exe).resolve().parent.parent) or venv_python(Path(exe).resolve().parent))
    home = Path.home()
    for base in (home / ".local/pipx/venvs", home / "pipx/venvs", home / ".venvs", home / "venvs", home / ".virtualenvs",
                 home / "miniconda3/envs", home / "anaconda3/envs", home / "miniforge3/envs", Path.cwd(), Path.cwd().parent):
        out.append(venv_python(base / "demucs"))
    seen, res = set(), []
    for py in out:
        if py and py not in seen:
            seen.add(py)
            res.append(py)
    return res


def find_demucs(given):
    """(python with demucs, how it was found) or (None, the places tried)."""
    if given:
        return (given, "given") if demucs_available(given) else (None, given)
    tried = demucs_candidates()
    for py in tried:
        if demucs_available(py):
            return py, ("this python" if py == sys.executable else "found at " + py)
    return None, ", ".join(tried)


def clap_cache():
    """A Hugging Face cache folder that already holds the CLAP model, or None. Looks where transformers looks, then
    in EDITATLAS_HF_HOME and the usual cache folders, so a model downloaded under another HF_HOME is found."""
    name = "models--" + CLAP_MODEL.replace("/", "--")
    homes = [os.environ.get("HF_HUB_CACHE"), os.environ.get("HF_HOME"), os.environ.get("EDITATLAS_HF_HOME"),
             str(Path.home() / ".cache/huggingface")]
    for h in homes:
        if not h:
            continue
        for hub in (Path(h), Path(h) / "hub"):
            if (hub / name / "snapshots").is_dir():
                return hub
    return None


def transcript_words(path):
    """Words with start, end and text from a transcribe transcript.json (`words[].w`), or from Whisper-style
    `segments[].words[].word`, plus the segments (sentences) with their text."""
    t = read_json(path)
    words = t.get("words")
    if not words:
        words = [w for s in t.get("segments", []) for w in s.get("words", [])]
    out = []
    for w in words or []:
        text = w.get("w", w.get("word", w.get("text", "")))
        if isinstance(text, str) and text.strip() and w.get("start") is not None and w.get("end") is not None:
            out.append({"w": text.strip(), "start": float(w["start"]), "end": float(w["end"])})
    if not out:
        die(f"{path} has no words with times. Give the transcript.json that transcribe.py wrote.")
    segs = [{"start": float(s["start"]), "end": float(s["end"]), "text": s.get("text", "")}
            for s in t.get("segments", []) if s.get("start") is not None and s.get("end") is not None]
    return out, segs, t.get("language")


def units(text):
    """(Han or kana or hangul characters, other words)."""
    return len(CJK.findall(text)), len(LATIN_WORD.findall(CJK.sub(" ", text)))


# ------------------------------------------------------------------ voice
def runs(mask):
    out, start = [], None
    for i, v in enumerate(list(mask) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i))
            start = None
    return out


def voice_stats(vdb, voiced, words, segs, lang, vocals, log, use_librosa):
    n = len(vdb)
    speech_s = float(voiced.sum() * STEP)
    v = {"speech_seconds": round(speech_s, 1), "of_seconds": round(n * STEP, 1),
         "level_db": round(float(np.median(vdb[voiced])), 1) if voiced.any() else None}
    # pauses inside the speaking stretch, from the level of the voice stem (or from word gaps without stems)
    r = runs(voiced)
    if len(r) > 1:
        gaps = [((b0 - a1) * STEP, a1 * STEP) for (_, a1), (b0, _) in zip(r, r[1:]) if (b0 - a1) * STEP >= 0.3]
        v["pauses_over_0_3s"] = len(gaps)
        v["longest_pause_s"] = round(max((g for g, _ in gaps), default=0.0), 2)
        v["pauses_at"] = [round(t, 1) for g, t in sorted(gaps, key=lambda g: -g[0])[:10]]
    if words:
        cjk = sum(units(w["w"])[0] for w in words)
        lat = sum(units(w["w"])[1] for w in words)
        script = "cjk" if cjk >= lat else "words"
        count = cjk if script == "cjk" else lat
        unit = "Han characters" if script == "cjk" and (lang or "").startswith(("zh", "yue")) else (
            "characters" if script == "cjk" else "words")
        span_s = sum(w["end"] - w["start"] for w in words)
        v["transcript"] = {"language": lang, "words": len(words), "unit": unit, "count": count}
        v["rate_per_second"] = round(count / max(speech_s, 1e-6), 2) if speech_s > 1 else None
        v["rate_per_second_of_words"] = round(count / max(span_s, 1e-6), 2)
        v["rate_unit"] = unit + " a second"
        wg = [(round(b["start"] - a["end"], 2), round(a["end"], 2)) for a, b in zip(words, words[1:])
              if b["start"] - a["end"] >= 0.25]
        v["word_gaps_over_0_25s"] = len(wg)
        v["longest_word_gap_s"] = max((g for g, _ in wg), default=0.0)
        # sentences: one line each, with its own rate; a line in another script may be lyrics or another voice
        sent = []
        for s in segs:
            c, l = units(s["text"])
            d = s["end"] - s["start"]
            k = c if script == "cjk" else l
            other = (l > c) if script == "cjk" else (c > l)
            item = {"start": round(s["start"], 2), "end": round(s["end"], 2), "seconds": round(d, 2),
                    "count": k, "rate": round(k / d, 1) if d > 0.2 else None, "text": s["text"].strip()}
            if other:
                item["note"] = "another script: maybe lyrics in the music or a second voice"
            sent.append(item)
        if sent:
            main = [s for s in sent if "note" not in s and s["rate"]]
            v["sentences"] = {"count": len(sent), "median_seconds": round(float(np.median([s["seconds"] for s in sent])), 1),
                              "median_rate": round(float(np.median([s["rate"] for s in main])), 1) if main else None,
                              "list": sent}
    else:
        log.skip("speaking rate and sentences", "no --transcript (run the transcribe skill on the vocals stem or the video)")
    if vocals is not None and use_librosa:
        t0 = time.time()
        try:
            import librosa
            y = librosa.resample(vocals[: int(SR * 300)], orig_sr=SR, target_sr=16000)
            f0, flag, _ = librosa.pyin(y, fmin=65, fmax=500, sr=16000, frame_length=1024, hop_length=320)
            ok = flag & ~np.isnan(f0)
            # keep pitch only where the voice stem is loud enough to be the voice, not music bleeding into it
            tt = np.arange(len(f0)) * 0.02
            idx = np.minimum((tt / STEP).astype(int), n - 1)
            ok &= voiced[idx]
            f = f0[ok]
            if len(f) >= 20:
                med = float(np.median(f))
                semi = 12 * np.log2(f / med)
                lo, hi = float(np.percentile(semi, 10)), float(np.percentile(semi, 90))
                spread = hi - lo
                v["pitch"] = {"median_hz": round(med, 1), "p10_p90_semitones": [round(lo, 1), round(hi, 1)],
                              "spread_semitones": round(spread, 1),
                              "words": ("narrow: close to a monotone" if spread < 5 else
                                        "wide: a lively, rising and falling voice" if spread > 9 else "normal range"),
                              "frames": int(len(f))}
            log.used.append(f"librosa pyin ({time.time() - t0:.0f} s)")
        except Exception as e:  # librosa missing parts, numba errors: the rest still stands
            log.skip("pitch", f"librosa failed: {type(e).__name__}: {str(e)[:120]}")
    elif vocals is None:
        log.skip("pitch", "no voice stem (needs --stems or demucs)")
    else:
        log.skip("pitch", "needs librosa (pip install librosa)" if not has_module("librosa") else "off (--numpy-only)")
    return v


# ------------------------------------------------------------------ music
def block_features(x):
    """Per 0.5 s block: the shape of the spectrum in 16 bands and a 12-note chroma. Block b starts at b * 0.5 s."""
    hop = int(0.05 * SR)
    S = np.abs(np.fft.rfft(frames(x, 2048, hop) * np.hanning(2048).astype(np.float32), axis=1)) ** 2
    fr = np.fft.rfftfreq(2048, 1 / SR)
    edges = np.geomspace(60, 8000, 17)
    bands = np.stack([S[:, (fr >= a) & (fr < b)].sum(axis=1) for a, b in zip(edges, edges[1:])], axis=1)
    shape = 10 * np.log10(bands + 1e-10) - 10 * np.log10(bands.sum(axis=1) + 1e-10)[:, None]
    sel = (fr >= 55) & (fr <= 2000)
    pc = ((np.round(12 * np.log2(fr[sel] / 440)) + 9) % 12).astype(int)
    ch = np.stack([np.sqrt(S[:, sel][:, pc == c]).sum(axis=1) for c in range(12)], axis=1)
    ch /= ch.sum(axis=1, keepdims=True) + 1e-9
    per = int(round(BLOCK / 0.05))
    nb = len(shape) // per

    def bl(a):
        return a[: nb * per].reshape(nb, per, *a.shape[1:]).mean(axis=1)

    return bl(shape), bl(ch)


def find_sections(x, mdb):
    """Times where the music changes for good: its level, its sound (spectrum shape) or its harmony (chroma).
    The median of 3 s before each moment is compared with the median of 3 s after; peaks well above the usual
    difference, at least 4 s apart, are changes. Each is then moved to the biggest level step within 1 s, because
    a lift is heard where the level jumps, while the sound can change a beat or two later.
    Tuned on one tutorial (pop under the voice, a song, a hip-hop payoff) and on synthetic clips."""
    shape, ch = block_features(x)
    per = int(round(BLOCK / STEP))
    nb = min(len(shape), len(mdb) // per)
    lv = np.array([np.median(mdb[i * per:(i + 1) * per]) for i in range(nb)])
    F = np.concatenate([lv[:, None], shape[:nb], ch[:nb] * 12], axis=1)
    F = (F - F.mean(axis=0)) / (F.std(axis=0) + 1e-6)
    F *= np.array([3.0] + [0.5] * (F.shape[1] - 1))  # level first: a lift or a drop is what an editor hears first
    W = int(3 / BLOCK)
    d = np.zeros(nb)
    if nb < 2 * W + 2:
        return [], d
    for i in range(W, nb - W + 1):
        d[i] = np.linalg.norm(np.median(F[i - W:i], axis=0) - np.median(F[i:i + W], axis=0)) / np.sqrt(F.shape[1])
    inner = d[W:nb - W + 1]
    base = float(np.median(inner))
    # well above the usual difference; in a short clip one change fills most of the windows and lifts the usual
    # difference with it, so a peak above 0.6 of the largest also counts
    thr = max(0.6, min(base + 3 * float(np.median(np.abs(inner - base))), 0.6 * float(inner.max())))
    picked = []
    for i in sorted(range(W, nb - W + 1), key=lambda i: -d[i]):
        if d[i] < thr:
            break
        if all(abs(i - j) * BLOCK >= 4 for j in picked):
            picked.append(i)
    out = []
    for i in sorted(picked):
        t = i * BLOCK
        lo, hi = max(10, int((t - 1) / STEP)), min(len(mdb) - 10, int((t + 1) / STEP))
        if hi > lo:
            steps = [float(np.median(mdb[k:k + 10]) - np.median(mdb[k - 10:k])) for k in range(lo, hi)]
            k = int(np.argmax(np.abs(steps)))
            if abs(steps[k]) >= 4:
                t = (lo + k) * STEP
        if all(abs(t - u) >= 2 for u in out) and 2 <= t <= len(mdb) * STEP - 2:
            out.append(round(t, 1))
    return sorted(out), d


def music_stats(mus, mdb, vdb, voiced, env, ft, dur, log, what="music"):
    bounds, nov = find_sections(mus, mdb)
    edges = [0.0] + bounds + [round(dur, 2)]
    sections = []
    for k, (a, b) in enumerate(zip(edges, edges[1:])):
        i0, i1 = int(a / STEP), max(int(a / STEP) + 1, int(b / STEP))
        s = {"n": k + 1, "from": round(a, 1), "to": round(b, 1), "level_db": round(float(np.median(mdb[i0:i1])), 1)}
        tm = tempo_of(env[int(a / ft):int(b / ft)], ft)
        if tm and tm[1] >= 0.12:
            bpm, strength, beats = tm
            s.update({"bpm": round(bpm, 1), "beat_strength": round(strength, 2),
                      "beats": [round(a + t, 3) for t in beats]})
        elif tm:
            s.update({"bpm": None, "note": f"no steady beat (best {tm[0]:.0f} BPM at strength {tm[1]:.2f})"})
        else:
            s.update({"bpm": None, "note": "too short or too quiet for a tempo"})
        if vdb is not None:
            vv = voiced[i0:i1]
            s["voice_share"] = round(float(vv.mean()), 2)
            if vv.mean() >= 0.3:
                under = mdb[i0:i1][vv]
                s["voice_level_db"] = round(float(np.median(vdb[i0:i1][vv])), 1)
                s["music_under_voice_db"] = round(float(np.median(under)), 1)
                s["voice_over_music_db"] = round(s["voice_level_db"] - s["music_under_voice_db"], 1)
                sm = np.convolve(mdb[i0:i1], np.ones(10) / 10, mode="same")[vv]  # 1 s mean: the bed, not the drums
                s["music_spread_db"] = round(float(np.percentile(sm, 90) - np.percentile(sm, 10)), 1)
                if (~vv).sum() * STEP >= 1.5:
                    s["music_in_pauses_db"] = round(float(np.median(mdb[i0:i1][~vv])), 1)
                    s["ducks_db"] = round(s["music_in_pauses_db"] - s["music_under_voice_db"], 1)
        sections.append(s)
    changes = []
    for k, t in enumerate(bounds):
        i = int(t / STEP)
        before = float(np.median(mdb[max(0, i - 20):i])) if i > 0 else None
        after = float(np.median(mdb[i:i + 20]))
        jump = round(after - before, 1) if before is not None else 0.0
        a, b = sections[k], sections[k + 1]
        words = [f"{what} lifts" if jump >= 4 else f"{what} drops" if jump <= -4 else f"{what} changes"]
        if a.get("bpm") and b.get("bpm") and abs(a["bpm"] - b["bpm"]) / a["bpm"] > 0.04:
            words.append(f"tempo {a['bpm']:.0f} -> {b['bpm']:.0f} BPM")
        elif bool(a.get("bpm")) != bool(b.get("bpm")):
            words.append("a steady beat " + ("starts" if b.get("bpm") else "stops"))
        if vdb is not None:
            va, vb = a.get("voice_share", 0), b.get("voice_share", 0)
            if va >= 0.3 > vb:
                words.append("the voice stops")
            elif vb >= 0.3 > va:
                words.append("the voice starts")
        changes.append({"at": t, "jump_db": jump, "strength": round(float(nov[min(int(t / BLOCK), len(nov) - 1)]), 2), "words": words})
    out = {"sections": sections, "changes": changes}
    if vdb is not None and voiced.any():
        out["level_under_voice_db"] = round(float(np.median(mdb[voiced])), 1)
        out["level_without_voice_db"] = round(float(np.median(mdb[~voiced])), 1) if (~voiced).sum() >= 10 else None
        talk = [s for s in sections if s.get("voice_share", 0) >= 0.3]
        verdict = "the voice barely talks over music"
        if talk:
            main = max(talk, key=lambda s: s["to"] - s["from"])
            i0, i1 = int(main["from"] / STEP), int(main["to"] / STEP)
            # sidechain ducking makes the music lower whenever the voice is louder: 1 s means, correlated
            k = (i1 - i0) // 10
            r = None
            if k >= 8:
                vm = vdb[i0:i0 + 10 * k].reshape(k, 10).mean(axis=1)
                mm = mdb[i0:i0 + 10 * k].reshape(k, 10).mean(axis=1)
                if vm.std() > 0.5 and mm.std() > 0.5:
                    r = float(np.corrcoef(vm, mm)[0, 1])
            main["voice_music_correlation"] = round(r, 2) if r is not None else None
            gap = main["voice_over_music_db"]
            if main.get("ducks_db", 0) >= 3:
                verdict = (f"ducks: in {main['from']}-{main['to']} s the music rises about {main['ducks_db']:.0f} dB "
                           "in the voice's pauses")
            elif r is not None and r <= -0.5:
                verdict = (f"maybe ducks: in {main['from']}-{main['to']} s the music is lower when the voice is louder "
                           f"(correlation {r:.2f}), but voice left in the music stem by demucs looks the same; "
                           "check the level in a pause of the voice")
            elif main["music_spread_db"] <= 6:
                verdict = (f"held low and steady under the voice in {main['from']}-{main['to']} s: about {gap:.0f} dB under "
                           f"it, moving {main['music_spread_db']} dB; no ducking measured"
                           + ("" if "ducks_db" in main else " (the voice hardly pauses, so it rests on the correlation, "
                              + (f"{r:.2f})" if r is not None else "which could not be measured)")))
            else:
                verdict = (f"the music level moves {main['music_spread_db']} dB under the voice in {main['from']}-{main['to']} s "
                           "without following it: changes in the music itself; ducking unclear")
        out["under_voice"] = verdict
    return out


# ------------------------------------------------------------------ sound events
def event_curve(tracks):
    """Onsets of each track divided by that track's own 99th percentile, then the largest at each moment: 1.0 is
    as sudden as the track's top 1 %. A cartoon sound in the bass or other stem stands out even when the drums are
    louder. Returns (curve, index of the track that made each value)."""
    zs = []
    for x in tracks:
        e, _ = onset_env(x)
        zs.append(e / (np.percentile(e, 99) + 1e-9))
    n = min(len(z) for z in zs)
    Z = np.stack([z[:n] for z in zs])
    return Z.max(axis=0), Z.argmax(axis=0)


def sound_events(tracks, names, S, ft, sections, voiced):
    """Sudden sounds in the music stems (or the mix), placed on their section's beat grid. Kept: off the grid, or
    1.8 times the section's usual beat or more. Music notes come through too; CLAP and the picture tell them apart."""
    e, who = event_curve(tracks)
    peaks = []
    for i in range(1, len(e) - 1):
        if e[i] >= e[i - 1] and e[i] > e[i + 1] and e[i] >= 1.3:
            if peaks and (i - peaks[-1]) * ft < 0.12:
                if e[i] > e[peaks[-1]]:
                    peaks[-1] = i
                continue
            peaks.append(i)
    freqs = np.fft.rfftfreq(1024, 1 / SR)
    usual = {}
    for sec in sections:  # how sudden this section's beats usually are
        beats = np.array(sec.get("beats", []))
        if len(beats):
            bi = np.clip(np.round(beats / ft).astype(int), 0, len(e) - 1)
            usual[sec["n"]] = float(np.median(np.maximum.reduce([e[np.clip(bi + d, 0, len(e) - 1)] for d in (-2, -1, 0, 1, 2)])))
    out = []
    for i in peaks:
        t = i * ft
        sec = next((s for s in sections if s["from"] <= t < s["to"]), sections[-1])
        ev = {"t": round(t, 2), "section": sec["n"], "strength": round(float(e[i]), 2), "track": names[int(who[i])]}
        beats = np.array(sec.get("beats", []))
        if len(beats):
            k = int(np.argmin(np.abs(beats - t)))
            off = t - beats[k]
            ev["from_beat_ms"] = int(round(off * 1000))
            ev["on_beat"] = bool(abs(off) <= ON_BEAT)
            ev["vs_beats"] = round(float(e[i]) / (usual[sec["n"]] + 1e-9), 1)
            if ev["on_beat"] and ev["vs_beats"] < 1.8:
                continue
        else:
            ev["on_beat"] = None  # no grid to be on
        fr = S[i: i + 6]
        cen = float((fr.sum(axis=0) * freqs).sum() / (fr.sum() + 1e-9))
        lvl = np.log1p(S[i: i + int(0.6 / ft)] * 10).sum(axis=1)
        tail = int(np.argmax(lvl < lvl[0] * 0.35)) * ft if len(lvl) and (lvl < lvl[0] * 0.35).any() else 0.6
        ev["kind"] = ("low hit or boom" if cen < 350 else "click, tick or pop" if cen > 3500 and tail < 0.15 else
                      "bright hit or whoosh" if cen > 2500 else "hit")
        ev["centroid_hz"] = int(cen)
        ev["tail_s"] = round(tail, 2)
        if voiced is not None:
            ev["during_voice"] = bool(voiced[min(int(t / STEP), len(voiced) - 1)])
        out.append(ev)
    out.sort(key=lambda x: -x["strength"])
    return out[:60]


# ------------------------------------------------------------------ CLAP
def clap_names(media, stems, events, sections, mode, threads, log):
    """Zero-shot names from LAION CLAP. Suggestions only: CLAP picks the closest words of a fixed list, even when none
    fits, and its softmax is sure of itself (one 70 ms shift moved a hit from "a funny cartoon sound effect" 0.82 to
    "a record scratch" 0.66 on the tutorial this was tuned on).

    An event is scored on three 0.6 s windows around it and four of the music 1 to 1.6 s before and after; the
    suggestion is the words whose score rises most at the event: what is new there, not the music under it. The
    confidence is a softmax over that rise, so it says how far one word beats the others in the list, not that it
    is right. Sections get the plain softmax over 10 s from their middle."""
    if mode == "off":
        log.skip("CLAP names", "off")
        return
    if not (has_module("torch") and has_module("transformers")):
        log.skip("CLAP names", "needs torch and transformers (pip install torch transformers)")
        return
    t0 = time.time()
    try:
        os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        import torch
        from transformers import ClapModel, ClapProcessor
        try:
            from transformers.utils import logging as hf_logging
            hf_logging.disable_progress_bar()
            hf_logging.set_verbosity_error()
        except Exception:
            pass
        torch.set_num_threads(threads)
        hub = clap_cache()
        kw = {"cache_dir": str(hub)} if hub else {}
        try:
            model = ClapModel.from_pretrained(CLAP_MODEL, local_files_only=(mode == "auto"), **kw)
            proc = ClapProcessor.from_pretrained(CLAP_MODEL, local_files_only=(mode == "auto"), **kw)
        except OSError:
            log.skip("CLAP names", f"{CLAP_MODEL} is not downloaded (looked in HF_HOME, HF_HUB_CACHE, EDITATLAS_HF_HOME "
                                   "and ~/.cache/huggingface); --clap on downloads it once (about 600 MB), or set "
                                   "EDITATLAS_HF_HOME to the folder that holds it")
            return
        if hub:
            log.used.append(f"CLAP model from {hub}")
        model.eval()
        x = decode(media, 48000)
        if stems:  # everything but the voice: the mix minus the vocals stem keeps what demucs left out of the others
            v = decode(stems / "vocals.wav", 48000)
            m = min(len(x), len(v))
            x = x[:m] - v[:m]
        sr = 48000

        def pooled(o):  # transformers 5 returns BaseModelOutputWithPooling from get_*_features
            return o if torch.is_tensor(o) else o.pooler_output

        def unit(e):
            return e / e.norm(dim=-1, keepdim=True)

        def cut(start, seconds):
            seg = x[int(max(0.0, start) * sr): int(max(0.0, start) * sr) + int(seconds * sr)]
            return seg if len(seg) >= int(0.3 * sr) else None

        def logits(segs, text_emb):  # CLAP's logit scale is about 100; without it every word scores the same
            a = unit(pooled(model.get_audio_features(**proc(audio=segs, sampling_rate=sr, return_tensors="pt"))))
            return (a @ text_emb.T) * 100

        def top(p, labels, k=3):
            t = p.topk(k)
            return [[labels[int(i)], round(float(v), 2)] for v, i in zip(t.values, t.indices)]

        with torch.no_grad():
            te = unit(pooled(model.get_text_features(**proc(text=EVENT_LABELS, return_tensors="pt", padding=True))))
            tm = unit(pooled(model.get_text_features(**proc(text=MUSIC_LABELS, return_tensors="pt", padding=True))))
            for ev in events[:30]:
                own = [s for s in (cut(ev["t"] + o, 0.6) for o in (-0.15, -0.05, 0.05)) if s is not None]
                ref = [s for s in (cut(ev["t"] + o, 0.6) for o in (-1.6, -1.2, 1.0, 1.4)) if s is not None]
                if not own:
                    continue
                lo = logits(own, te).mean(dim=0)
                ev["clap_whole_window"] = top(lo.softmax(-1), EVENT_LABELS, 2)
                if len(ref) >= 2:
                    rise = lo - logits(ref, te).mean(dim=0)
                    ev["suggested_by_clap"] = top(rise.softmax(-1), EVENT_LABELS)
                    if ev["suggested_by_clap"][0][0] in MUSIC_LIKE:
                        ev["clap_note"] = "the top word is the music itself: probably one of its own hits"
                else:
                    ev["suggested_by_clap"] = ev["clap_whole_window"]
                    ev["clap_note"] = "no music around it to compare: plain scores"
            for sec in sections:
                a, b = sec["from"], sec["to"]
                if b - a < 2:
                    continue
                seg = cut(max(a, (a + b) / 2 - 5), min(10, b - a))
                if seg is not None:
                    sec["suggested_by_clap"] = top(logits([seg], tm)[0].softmax(-1), MUSIC_LABELS)
        log.used.append(f"CLAP {CLAP_MODEL} ({time.time() - t0:.0f} s)")
    except Exception as e:
        log.skip("CLAP names", f"failed: {type(e).__name__}: {str(e)[:160]}")


# ------------------------------------------------------------------ picture moments against the beat
def parse_visual(text):
    out = []
    for part in [p.strip() for p in (text or "").split(",") if p.strip()]:
        name, _, t = part.rpartition("=")
        try:
            out.append({"name": name.strip() or "moment", "t": float(t)})
        except ValueError:
            die(f"--visual takes name=seconds pairs separated by commas, such as \"freeze=52.65,text in=53.00\"; "
                f"could not read {part!r}")
    return out


def place_visual(moments, sections, events, changes=()):
    """Each picture moment on its section's grid: nearest beat, signed offset (+ = after the beat), beats since the
    previous moment, and whether a sound event of its own sits on it."""
    out, prev, last_on = [], None, None
    ev_t = np.array([e["t"] for e in events]) if events else np.array([])
    for m in sorted(moments, key=lambda m: m["t"]):
        t = m["t"]
        sec = next((s for s in sections if s["from"] <= t < s["to"]), sections[-1])
        item = {"name": m["name"], "t": round(t, 3), "section": sec["n"]}
        beats = np.array(sec.get("beats", []))
        if len(beats) >= 2:
            k = int(np.argmin(np.abs(beats - t)))
            period = 60 / sec["bpm"]
            off = t - beats[k]
            item.update({"bpm": sec["bpm"], "nearest_beat": round(float(beats[k]), 3),
                         "from_beat_ms": int(round(off * 1000)), "on_beat": bool(abs(off) <= ON_BEAT_VISUAL),
                         "beat_of_section": k + 1})
            if prev is not None and prev["section"] == sec["n"]:
                item["beats_since_previous"] = round((t - prev["t"]) / period, 1)
            if last_on is not None and last_on["section"] == sec["n"] and last_on is not prev:
                item["beats_since_last_on_beat"] = [last_on["name"], round((t - last_on["t"]) / period, 1)]
        else:
            item["note"] = "no steady beat in this section"
        if len(ev_t):
            j = int(np.argmin(np.abs(ev_t - t)))
            if abs(ev_t[j] - t) <= 0.1:
                item["sound_event"] = events[j]["t"]
        item.setdefault("sound_event", None)
        near = [c for c in changes if abs(c["at"] - t) <= 0.15]
        if near:
            item["with_music_change"] = near[0]["at"]  # the music switches or lifts on this moment
        out.append(item)
        prev = item
        if item.get("on_beat"):
            last_on = item
    return out


def joins_from_breakdown(path):
    bd = read_json(path)
    return [{"name": f"join ({j.get('kind', 'cut')})", "t": j["start"] if j.get("seconds", 0) < 0.25 else j["at"]}
            for j in bd.get("joins", [])]


# ------------------------------------------------------------------ summary
def fmt_names(names):
    return ", ".join(f"{n} ({p:.2f})" for n, p in names[:2])


def summary(r):
    L = [f"listen.py {VERSION}: {r['source_name']}, {r['duration']} s; stems: {r['inputs']['stems']}; "
         f"transcript: {r['inputs']['transcript']}"]
    v = r.get("voice")
    if v:
        line = f"voice: {v['speech_seconds']} s of {v['of_seconds']} s"
        if v.get("rate_per_second") is not None:
            line += f"; {v['rate_per_second']} {v['rate_unit']} over the voice ({v['rate_per_second_of_words']} over the words alone)"
        if "pauses_over_0_3s" in v:
            line += f"; {v['pauses_over_0_3s']} pauses of 0.3 s or more (longest {v['longest_pause_s']} s)"
        if v.get("pitch"):
            p = v["pitch"]
            line += (f"; pitch median {p['median_hz']} Hz, {p['p10_p90_semitones'][0]:+.1f} to "
                     f"{p['p10_p90_semitones'][1]:+.1f} semitones ({p['words']})")
        L.append(line)
        if v.get("sentences"):
            s = v["sentences"]
            L.append(f"  {s['count']} sentences, median {s['median_seconds']} s each, median rate {s['median_rate']}; "
                     f"{sum(1 for x in s['list'] if x.get('note'))} in another script (lyrics or another voice?)")
    m = r["music"]
    if m.get("under_voice"):
        L.append(f"music under the voice: {m['under_voice']} (median {m['level_under_voice_db']} dB under voice, "
                 f"{m['level_without_voice_db']} dB without)")
    L.append("music sections:" if r["inputs"]["stems"] != "none" else
             "sections of the whole sound (no stems: voice and music are measured together, so a level here is not the music's):")
    for s in m["sections"]:
        line = f"  {s['from']:6.1f}-{s['to']:6.1f} s  " + (f"{s['bpm']:.1f} BPM" if s.get("bpm") else s.get("note", "-"))
        line += f", {'music' if r['inputs']['stems'] != 'none' else 'sound'} {s['level_db']} dB"
        if s.get("voice_level_db") is not None:
            line += f", voice {s['voice_level_db']} dB ({s['voice_over_music_db']} dB over the music, spread {s['music_spread_db']} dB)"
        if s.get("suggested_by_clap"):
            line += f"; suggested by CLAP: {fmt_names(s['suggested_by_clap'])}"
        L.append(line)
    for c in m["changes"]:
        L.append(f"  change at {c['at']} s: {', '.join(c['words'])} ({c['jump_db']:+.1f} dB)")
    ev = r["sound_events"]
    off = sum(1 for e in ev if e.get("on_beat") is False)
    on = sum(1 for e in ev if e.get("on_beat"))
    L.append(f"sound events: {len(ev)} kept ({off} off the beat grid, {on} on it but much stronger, "
             f"{len(ev) - off - on} where there is no grid); the most sudden:")
    for e in ev[:8]:
        line = f"  {e['t']:6.2f} s  {e['kind']} in {e['track']}, strength {e['strength']}"
        if "from_beat_ms" in e:
            line += f", {'on' if e['on_beat'] else 'off'} the beat ({e['from_beat_ms']:+d} ms, {e['vs_beats']}x its beats)"
        if e.get("during_voice"):
            line += ", while the voice talks"
        if e.get("suggested_by_clap"):
            line += f"; suggested by CLAP: {fmt_names(e['suggested_by_clap'])}"
            if e.get("clap_note"):
                line += f" ({e['clap_note']})"
        L.append(line)
    if r.get("visual"):
        L.append("picture moments on the beat grid:")
        for x in r["visual"]:
            if "from_beat_ms" in x:
                line = (f"  {x['t']:6.2f} s  {x['name']}: {'ON' if x['on_beat'] else 'off'} the beat "
                        f"({x['from_beat_ms']:+d} ms, {x['bpm']:.0f} BPM, beat {x['beat_of_section']} of section {x['section']})")
                if x.get("beats_since_previous") is not None:
                    line += f", {x['beats_since_previous']} beats after the previous"
                if x.get("beats_since_last_on_beat"):
                    line += f", {x['beats_since_last_on_beat'][1]} after {x['beats_since_last_on_beat'][0]}"
            else:
                line = f"  {x['t']:6.2f} s  {x['name']}: {x['note']}"
            line += "; sound event on it at " + str(x["sound_event"]) + " s" if x.get("sound_event") is not None else "; no sound event of its own"
            if x.get("with_music_change") is not None:
                line += f"; the music changes on it ({x['with_music_change']} s)"
            L.append(line)
    if r["skipped"]:
        L.append("skipped: " + "; ".join(r["skipped"]))
    L.append("These are measurements, not listening: CLAP names are suggestions, and nobody has heard the file.")
    return "\n".join(L)


# ------------------------------------------------------------------ main
def main():
    utf8_stdout()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("media", help="the video or audio file")
    p.add_argument("--out", required=True, help="folder for listen.json and listen.md")
    p.add_argument("--stems", help="folder with the htdemucs stems vocals.wav, drums.wav, bass.wav, other.wav")
    p.add_argument("--transcript", help="transcript.json from the transcribe skill (of the video or the vocals stem)")
    p.add_argument("--visual", help='picture moments to place on the beat: "freeze=52.65,text in=53.00"')
    p.add_argument("--breakdown", help="breakdown.json from analyze.py: places every join on the beat grid")
    p.add_argument("--separate", choices=["auto", "on", "off"], default="auto",
                   help="run demucs when no --stems are given: auto = when it is installed (default)")
    p.add_argument("--demucs-python",
                   help="the python that has demucs installed; by default this one, EDITATLAS_DEMUCS_PYTHON, the one "
                        "behind a demucs command on PATH, or a venv named demucs in the usual places")
    p.add_argument("--clap", choices=["auto", "on", "off"], default="auto",
                   help="CLAP names: auto = when torch, transformers and the model are on this machine; on = may download it")
    p.add_argument("--numpy-only", action="store_true", help="use none of librosa, torch, transformers or demucs")
    p.add_argument("--threads", type=int, default=4, help="threads for demucs and CLAP (default 4)")
    p.add_argument("--max-seconds", type=float, default=300, help="listen to the first N seconds only (default 300)")
    a = p.parse_args()
    t_start = time.time()
    media = Path(a.media)
    if not media.is_file():
        die(f"no file at {media}. Give the path of a video or audio file on this machine.")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    log = Log()
    use_librosa = not a.numpy_only and has_module("librosa")
    if a.numpy_only:
        log.used.append("numpy only (--numpy-only)")

    mix = decode(media, SR)
    if len(mix) < SR:
        die(f"{media} has no sound, or under one second of it.")
    mix = mix[: int(a.max_seconds * SR)]

    stems = None
    if a.stems:
        stems = find_stems(a.stems)
        stems_note = "given"
    elif a.numpy_only or a.separate == "off":
        stems_note = "none"
        log.skip("stems", "off (--numpy-only)" if a.numpy_only else "off (--separate off)")
    else:
        py, how = find_demucs(a.demucs_python)
        if py:
            if how != "this python":
                log.used.append(f"demucs {how}")
            stems = separate(media, out, py, a.threads, log)
            stems_note = "made by demucs" if stems else "none"
        else:
            if a.separate == "on":
                die("demucs is not installed in " + how + ". Install it with `pip install demucs` (it brings torch, "
                    "about 2 GB; the htdemucs model, 80 MB, downloads on first use), or pass --demucs-python, or set "
                    "EDITATLAS_DEMUCS_PYTHON.")
            stems_note = "none"
            log.skip("stems", "demucs not found (tried " + how + "; pip install demucs, or --demucs-python PATH, or "
                              "EDITATLAS_DEMUCS_PYTHON); voice and music are measured together")

    if stems:
        tracks = {s: decode(stems / f"{s}.wav", SR)[: len(mix)] for s in STEMS}
        n = min(len(t) for t in tracks.values())
        vocals = tracks["vocals"][:n]
        mus = (tracks["drums"] + tracks["bass"] + tracks["other"])[:n]
    else:
        n, vocals, mus = len(mix), None, mix
    dur = n / SR

    words, segs, lang = transcript_words(a.transcript) if a.transcript else ([], [], None)
    mdb = level_db(mus)
    vdb = level_db(vocals) if vocals is not None else None
    if vdb is not None:
        m = min(len(mdb), len(vdb))
        mdb, vdb = mdb[:m], vdb[:m]
        voiced = vdb > max(np.percentile(vdb, 95) - 25, -50)
    elif words:
        voiced = np.zeros(len(mdb), bool)
        for w in words:
            voiced[int(w["start"] / STEP): int(np.ceil(w["end"] / STEP)) + 1] = True
        log.skip("voice level and ducking", "no stems: voice time comes from the transcript's words only")
    else:
        voiced = None
        log.skip("voice", "no stems and no transcript: speech cannot be told apart from music")

    env, S = onset_env(mus)
    ft = OHOP / SR
    voice = None
    if voiced is not None:
        voice = voice_stats(vdb if vdb is not None else mdb, voiced, words, segs, lang, vocals, log, use_librosa)
        if vdb is None:
            voice.pop("level_db", None)
    music = music_stats(mus, mdb, vdb, voiced if vdb is not None else None, env, ft, dur, log,
                        "music" if stems else "the sound")
    music["measured_on"] = "the music stems (drums, bass, other)" if stems else "the whole mix: voice and music together"
    if stems:
        events = sound_events([tracks[k][:n] for k in ("drums", "bass", "other")], ["drums", "bass", "other"],
                              S, ft, music["sections"], voiced)
    else:
        events = sound_events([mus], ["mix"], S, ft, music["sections"], voiced)
    if not stems:
        for e in events:
            e["note"] = "measured on the mix: may be the voice or the music itself"
    if a.numpy_only:
        log.skip("CLAP names", "off (--numpy-only)")
    else:
        clap_names(media, stems, events, music["sections"], a.clap, a.threads, log)
    moments = parse_visual(a.visual) + (joins_from_breakdown(a.breakdown) if a.breakdown else [])
    visual = place_visual(moments, music["sections"], events, music["changes"]) if moments else []

    r = {"tool": f"video-breakdown listen.py {VERSION}", "source": str(media.resolve()), "source_name": media.name,
         "duration": round(dur, 2), "lufs": lufs(str(media)),
         "inputs": {"stems": stems_note, "transcript": (f"given ({lang or '?'}, {len(words)} words)" if words else "none")},
         "used": log.used, "skipped": log.skipped,
         "voice": voice, "music": music, "sound_events": events, "visual": visual,
         "timeline_db": {"step_s": 0.5, "music": [round(float(x), 1) for x in mdb[::5]],
                         "voice": [round(float(x), 1) for x in vdb[::5]] if vdb is not None else None},
         "seconds_taken": round(time.time() - t_start, 1)}
    text = summary(r)
    write_json(out / "listen.json", r)
    (out / "listen.md").write_text(text + "\n", encoding="utf-8")
    print(text)
    print("->", out / "listen.json")


if __name__ == "__main__":
    main()
