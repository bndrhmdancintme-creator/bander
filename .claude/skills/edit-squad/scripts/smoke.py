#!/usr/bin/env python3
"""Smoke tests for every installed skill on a 3 s clip, in parallel. Under a minute. Includes tests that must FAIL.

  smoke.py            prints one line per test; exit 1 if any test fails
"""
import json, os, pathlib, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
SK = HERE.parent.parent
FF, CLIP = SK / "ffmpeg-skill/scripts", HERE.parent / "fixture/talk3s.mp4"
CACHE = pathlib.Path(os.environ.get("EDIT_SQUAD_CACHE", pathlib.Path.home() / ".cache/edit-squad"))
PY = str(CACHE / "venv/bin/python")
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
if "numpy" not in sys.modules and not sys.executable.startswith(str(CACHE)):
    subprocess.run(["bash", str(HERE / "setup.sh")], check=True)
    os.execve(PY, [PY, *sys.argv], ENV)
import numpy as np, soundfile as sf
sys.path.insert(0, str(HERE))
import grade as G, words as WD


def sh(*c, code=0):
    r = subprocess.run([str(x) for x in c], capture_output=True, text=True, env=ENV)
    assert r.returncode == code, f"exit {r.returncode}: {(r.stderr or r.stdout)[-400:]}"
    return r.stdout


def dur(p):
    return float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p))


def ffskill_cut(d):
    sh(sys.executable, FF / "cut.py", CLIP, "--start", 0.5, "--end", 2, "--accurate", "-o", d / "o.mp4")
    assert abs(dur(d / "o.mp4") - 1.5) < 0.06


def ffskill_jcut(d):
    sh(sys.executable, FF / "join.py", CLIP, CLIP, "--transition", "none", "--audio-lead", 0.3, "-o", d / "o.mp4")
    assert 5 < dur(d / "o.mp4") < 6.1


def ffskill_beats(d):
    sr = 48000; x = np.zeros(sr * 6)
    for i in range(12):
        n = i * sr // 2; x[n:n + 2400] += np.sin(np.arange(2400) * 0.05) * np.exp(-np.arange(2400) / 400)
    sf.write(d / "beat.wav", x * 0.8, sr)
    assert "beat" in sh(sys.executable, FF / "scenes.py", d / "beat.wav", "--beats", "--json").lower()


def ffskill_duck(d):
    sf.write(d / "m.wav", 0.2 * np.sin(np.arange(48000 * 4) * 0.03), 48000)
    sh(sys.executable, FF / "audio.py", CLIP, "--music", d / "m.wav", "--duck", "-o", d / "o.mp4")
    assert abs(dur(d / "o.mp4") - dur(CLIP)) < 0.1


def ffskill_caption_mux(d):
    (d / "c.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nمرحبا\n", encoding="utf-8")
    sh(sys.executable, FF / "caption.py", CLIP, "--srt", d / "c.srt", "--mode", "mux", "--language", "ar", "-o", d / "o.mp4")
    assert "subtitle" in sh("ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", d / "o.mp4")


def ffskill_no_overwrite(d):
    (d / "o.mp4").write_bytes(CLIP.read_bytes())
    r = subprocess.run([sys.executable, FF / "cut.py", CLIP, "--start", "0", "--end", "1", "-o", d / "o.mp4"], capture_output=True, env=ENV)
    assert r.returncode != 0 and (d / "o.mp4").read_bytes() == CLIP.read_bytes()


def procedural_sfx(d):
    p = SK / "procedural-sfx/scripts"
    (d / "e.json").write_text(json.dumps({"dur": 3, "events": [{"t": 0.5, "type": "whoosh", "gain": 0.4}, {"t": 1.2, "type": "thump", "gain": 0.6}]}))
    sh(PY, p / "mix.py", d / "e.json", "-o", d / "o.wav")
    x, sr = sf.read(d / "o.wav"); assert abs(len(x) / sr - 3) < 0.05 and np.abs(x).max() > 0.05


def sfx_library(d):
    (d / "c.json").write_text(json.dumps({"duration": 3, "cues": [{"t": 1.0, "sound": "whoosh-medium-soft"}, {"t": 2.0, "sound": "impact-light-firm"}]}))
    sh("node", SK / "sfx/scripts/mix.mjs", d / "c.json", d / "o.wav", "--voice", CLIP)
    r = json.loads((d / "o.wav.report.json").read_text()); assert len(r["cues"]) == 2 and not r["missing"]


def track(d):
    r = json.loads(sh(PY, HERE / "track.py", CLIP, "-o", d / "p.json").strip().splitlines()[-1])
    assert r["face_seen"] > 0.9 and r["face_inside"] == 1.0, r
    sh(sys.executable, FF / "fit.py", CLIP, "--aspect", "9:16", "--width", 540, "--fit", "crop", "--crop-path", d / "p.json", "--fast", "-o", d / "o.mp4")


def track_cuts_not_pans(d):
    """A shot change must be a jump in the crop path (two points at one time), never a pan."""
    sh("ffmpeg", "-v", "error", "-i", CLIP, "-filter_complex",
       "[0:v]split[a][b];[a]trim=0:1.5,setpts=PTS-STARTPTS,crop=700:394:240:0,scale=960:540[x];[b]trim=1.5:3,setpts=PTS-STARTPTS,pad=1600:900:0:360:white,scale=960:540[y];[x][y]concat", "-an", d / "s.mp4")
    r = json.loads(sh(PY, HERE / "track.py", d / "s.mp4", "-o", d / "p.json").strip().splitlines()[-1])
    ts = [p["t"] for p in json.loads((d / "p.json").read_text())["points"]]
    assert r["shots"] == 2 and len(ts) - len(set(ts)) == 1, r


def lut_skin_safe(d):
    look = d / "l.cube"; sh(PY, HERE / "grade.py", "make", HERE.parent / "luts/clean-warm.json", "-o", look)
    sh(sys.executable, FF / "color.py", CLIP, "--lut", look, "-o", d / "o.mp4", "--fast")
    sh(PY, HERE / "grade.py", "check", CLIP, d / "o.mp4")


def lut_check_rejects_bad_grade(d):
    sh("ffmpeg", "-v", "error", "-i", CLIP, "-vf", "hue=h=40", d / "o.mp4")
    sh(PY, HERE / "grade.py", "check", CLIP, d / "o.mp4", code=1)


def lut_matches_style_engine(d):
    """bw-master must look like style-engine's own "bw" wash (its grain aside), within 2 code values on average."""
    sh(PY, HERE / "grade.py", "make", HERE.parent / "luts/bw-master.json", "-o", d / "l.cube")
    raw = lambda vf: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", str(CLIP), "-frames:v", "1", "-vf", vf + ",format=gray", "-f", "rawvideo", "-"],
                                                  capture_output=True, check=True).stdout, np.uint8).astype(int)
    a, b = raw("format=gray,eq=contrast=1.25:brightness=0.02"), raw(f"format=gbrp,lut3d={d / 'l.cube'}")
    assert np.abs(a - b).mean() < 2, np.abs(a - b).mean()


def lut_neutral(d):
    n, t = G.make({}); g = np.linspace(0, 1, n); b, gr, r = np.meshgrid(g, g, g, indexing="ij")
    assert np.abs(t - np.stack([r, gr, b], -1).reshape(-1, 3)).max() < 1e-6


def wind_only(d):
    sh("ffmpeg", "-v", "error", "-i", CLIP, "-ac", 1, "-ar", 48000, "-c:a", "pcm_f32le", d / "v.wav")
    x, sr = sf.read(d / "v.wav"); rng = np.random.default_rng(1)
    w = np.fft.irfft(np.fft.rfft(rng.normal(size=len(x))) * (np.fft.rfftfreq(len(x), 1 / sr) < 60)); w[: sr] = 0
    sf.write(d / "n.wav", x + w / np.abs(w).max() * 0.4, sr, subtype="FLOAT")
    r = json.loads(sh(PY, HERE / "wind.py", d / "n.wav", d / "o.wav"))
    assert r["wind"] and r["rumble_change_db"] < -8 and abs(r["voice_band_change_db"]) < 0.1, r


def wind_leaves_clean_alone(d):
    sh("ffmpeg", "-v", "error", "-i", CLIP, "-c:a", "pcm_s24le", "-ar", 48000, d / "v.wav")
    r = json.loads(sh(PY, HERE / "wind.py", d / "v.wav", d / "o.wav"))
    assert not r["wind"] and np.array_equal(sf.read(d / "v.wav")[0], sf.read(d / "o.wav")[0]), r


def word_guard(d):
    w = [{"word": "هلا", "start": 0.2, "end": 0.6}, {"word": "هامس", "start": 2.0, "end": 2.4}, {"word": "طيب", "start": 5.0, "end": 7.4}]
    sil = {"input_duration": 8.0, "keep": [[0.0, 0.8], [4.9, 5.5]], "silences": [[0.8, 4.9], [5.4, 8.0]]}
    p = WD.plan(w, sil, 30)
    moved, lost = WD.retime(w, p)
    assert not lost and p["kept_duration"] < 2.4, (lost, p)             # the whisper is rescued, the stretched pause is still cut
    assert all(a["end"] <= b["start"] + 0.01 for a, b in zip(moved, moved[1:])), moved
    assert len(WD.retime(w, {**p, "keep": [[0.0, 0.8], [4.9, 5.5]]})[1]) == 1  # plain silence cutting loses the whisper: caught
    assert len(WD.retime(w, {**p, "keep": [[0.0, 0.4], [1.9, 2.5], [4.9, 5.5]]})[1]) == 1  # a clipped word: caught


def transcribe(d):
    sh(PY, HERE / "words.py", CLIP, "--out", d, "--language", "en", "--model", "base")
    assert len(WD.flat(json.loads((d / "words.json").read_text()))) >= 3 and "-->" in (d / "captions.srt").read_text()


def ownership(d):
    (d / "job.d").mkdir(); (d / "j.json").write_text(json.dumps({"input": str(CLIP), "output": "o.mp4"}))
    (d / "job.d/framer.json").write_text('{"grade": {"recipe": "clean-warm"}}')
    sh(sys.executable, HERE / "squad.py", "run", d / "j.json", code=1)
    assert not (d / "o.mp4").exists()


def full_run(d):
    (d / "j.json").write_text(json.dumps({"input": str(CLIP), "output": "o.mp4", "language": "en", "asr_model": "base", "frame": {"width": 540},
        "grade": {"recipe": "bw-master"}, "sfx": [{"t": 1.0, "sound": "whoosh-medium-soft"}], "platform": None}))
    before = CLIP.read_bytes()
    r = subprocess.run([sys.executable, HERE / "squad.py", "run", d / "j.json"], capture_output=True, text=True, env=ENV)
    assert r.returncode in (0, 2), r.stderr[-500:]
    q = json.loads((d / "o.run.json").read_text())["qa"]
    assert all(q[k]["pass"] for k in ("words_kept", "color", "delivery", "loudness")) and CLIP.read_bytes() == before, q
    assert "subtitle" not in sh("ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", d / "o.mp4") and (d / "o.srt").exists()


TESTS = [ffskill_cut, ffskill_jcut, ffskill_beats, ffskill_duck, ffskill_caption_mux, ffskill_no_overwrite, procedural_sfx, sfx_library,
         track, track_cuts_not_pans, lut_skin_safe, lut_check_rejects_bad_grade, lut_neutral, lut_matches_style_engine, wind_only, wind_leaves_clean_alone, word_guard, transcribe, ownership, full_run]


def one(t):
    t0 = time.time()
    with tempfile.TemporaryDirectory() as d:
        try:
            t(pathlib.Path(d)); return t.__name__, None, time.time() - t0
        except Exception as e:
            return t.__name__, f"{type(e).__name__}: {e}", time.time() - t0


if __name__ == "__main__":
    t0 = time.time()
    with ThreadPoolExecutor(min(4, os.cpu_count() or 2)) as ex:
        res = list(ex.map(one, TESTS))
    for n, e, s in res:
        print(f"{'FAIL' if e else 'ok  '} {n:<30} {s:5.1f}s {e or ''}")
    bad = sum(bool(e) for _, e, _ in res)
    print(f"{len(res) - bad}/{len(res)} passed in {time.time() - t0:.0f}s"); sys.exit(bool(bad))
