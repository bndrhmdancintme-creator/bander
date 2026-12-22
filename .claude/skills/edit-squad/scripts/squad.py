#!/usr/bin/env python3
"""Run one edit from a job file. No LLM calls: agents edit job.json, this does the rest.

  squad.py run job.json          render; unchanged stages come from the cache; job.d/<agent>.json overrides job.json
  squad.py init INPUT -o job.json
  squad.py memo [--log FILE]     Efficiency & Upgrade Memo for the last run
  squad.py tokens [--hours 24]   tokens this project's Claude Code sessions used, per agent

Exit code of `run`: 0 = every QA gate passed (stop, do not polish further), 2 = rendered, a gate failed, 1 = error.
"""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
KIT, SKILLS = HERE.parent, HERE.parent.parent
FF = SKILLS / "ffmpeg-skill/scripts"
CACHE = pathlib.Path(os.environ.get("EDIT_SQUAD_CACHE", pathlib.Path.home() / ".cache/edit-squad"))
PY = str(CACHE / "venv/bin/python")
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
DEFAULTS = {
    "language": "ar", "asr_model": "turbo",
    "cut": {"enabled": True, "threshold": -35, "min_silence": 0.6, "margin": 0.15},
    "frame": {"mode": "track", "aspect": "9:16", "width": 1080},
    "grade": {"recipe": None, "strength": 1.0},
    "wind": "auto", "voice": None, "music": None, "sfx": [],
    "loudness": {"lufs": -14, "tp": -1},
    "captions": {"burn": False},
    "platform": "reels", "quality": 16,
}

# job.d/<agent>.json beside the job file overrides it; an agent may only set the keys it owns
OWNERS = {"cutter": {"language", "asr_model", "cut"}, "framer": {"frame"}, "colorist": {"grade"}, "sfx": {"sfx"},
          "sound-design": {"wind", "voice", "music", "loudness"}}


def sh(cmd, ok=(0,)):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, env=ENV)
    if r.returncode not in ok:
        raise RuntimeError(f"{' '.join(map(str, cmd))[:400]}\n{(r.stderr or r.stdout)[-1500:]}")
    return r


def last_json(text):
    """The JSON document at the end of a tool's stdout (some print a summary line first)."""
    for m in re.finditer(r"^\{", text, re.M):
        try:
            return json.loads(text[m.start():])
        except ValueError:
            continue
    raise RuntimeError("no JSON in: " + text[-300:])


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def tools_version():
    h = hashlib.sha256()
    for d in (HERE, FF, SKILLS / "sfx"):
        for p in sorted(d.rglob("*")):
            if p.suffix in (".py", ".mjs", ".json") and p != HERE / "squad.py":
                h.update(p.read_bytes())
    return h.hexdigest()[:16]


class Run:
    def __init__(self):
        self.stages, self.lock, self.hashes, self.ver = [], threading.Lock(), {}, tools_version()

    def hash(self, p):
        p = str(p)
        if p not in self.hashes:
            self.hashes[p] = digest(p)
        return self.hashes[p]

    def stage(self, name, inputs, params, out, fn):
        """fn(path) writes `out` into the cache and may return a report; keyed by input content + params + tool version."""
        key = hashlib.sha256(json.dumps([name, self.ver, [self.hash(i) for i in inputs], params, out], sort_keys=True).encode()).hexdigest()[:24]
        d = CACHE / "stages" / key
        t0, hit = time.time(), (d / "stage.json").exists()
        if hit:
            meta = json.loads((d / "stage.json").read_text()); os.utime(d)
        else:
            tmp = d.with_name(f"{key}.{os.getpid()}.part"); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
            try:
                report = fn(tmp / out)
                meta = {"report": report, "seconds": round(time.time() - t0, 2)}
                (tmp / "stage.json").write_text(json.dumps(meta, ensure_ascii=False))
                shutil.rmtree(d, ignore_errors=True); tmp.rename(d)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        with self.lock:
            self.stages.append({"stage": name, "cached": hit, "seconds": round(time.time() - t0, 2), "full_seconds": meta["seconds"]})
        print(f"  {'cache' if hit else 'done '} {name:<12} {time.time()-t0:6.1f}s", file=sys.stderr)
        return d / out, meta["report"]


def ebur(path):
    s = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.split("Summary:")[-1]
    return float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", s)[1]), float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", s)[1])


def probe(path):
    d = json.loads(sh(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    if not v:
        raise RuntimeError("no video stream in the input")
    n, m = map(int, v["avg_frame_rate"].split("/"))
    rot = next((abs(int(x["rotation"])) for x in v.get("side_data_list", []) if "rotation" in x), 0)
    w, h = (v["height"], v["width"]) if rot % 180 == 90 else (v["width"], v["height"])
    return {"w": w, "h": h, "fps": n / m, "duration": float(d["format"]["duration"]),
            "audio": any(s["codec_type"] == "audio" for s in d["streams"]), "hdr": v.get("color_transfer") in ("smpte2084", "arib-std-b67")}


def load(path):
    path = pathlib.Path(path).resolve()
    raw = json.loads(path.read_text(encoding="utf-8"))
    for f in sorted((path.parent / "job.d").glob("*.json")):
        part = json.loads(f.read_text(encoding="utf-8"))
        if extra := set(part) - OWNERS.get(f.stem, set()):
            raise RuntimeError(f"job.d/{f.name}: {f.stem} does not own {sorted(extra)}")
        for k, v in part.items():
            raw[k] = {**raw[k], **v} if isinstance(raw.get(k), dict) and isinstance(v, dict) else v
    if bad := set(raw) - set(DEFAULTS) - {"input", "output"}:
        raise RuntimeError(f"unknown job keys: {sorted(bad)}")
    job = {**DEFAULTS, **{k: {**DEFAULTS[k], **v} if isinstance(DEFAULTS.get(k), dict) and isinstance(v, dict) else v for k, v in raw.items()}}
    fix = lambda p: str((path.parent / p).resolve())
    job["input"], job["output"] = fix(job["input"]), fix(job.get("output", "out/final.mp4"))
    if job["output"] == job["input"]:
        raise RuntimeError("output would overwrite the source")
    if job["grade"]["recipe"]:
        r = job["grade"]["recipe"]; built_in = KIT / "luts" / f"{r}.json"
        job["grade"]["recipe"] = str(built_in) if built_in.exists() else fix(r)
    if job["music"]:
        job["music"]["file"] = fix(job["music"]["file"])
    return job


def execute(job):
    run, src, t0 = Run(), job["input"], time.time()
    if not pathlib.Path(PY).exists():
        sh(["bash", HERE / "setup.sh"])
    info, qa = probe(src), {}
    words = plan = None
    video, dialog, segments = pathlib.Path(src), None, None

    if info["audio"]:
        wav, _ = run.stage("extract", [src], {}, "a.wav", lambda o: sh(["ffmpeg", "-v", "error", "-i", src, "-map", "0:a:0", "-ar", 48000, "-c:a", "pcm_s24le", o]) and None)
        d, rep = run.stage("transcribe", [wav], [job["language"], job["asr_model"]], "w", lambda o: last_json(
            sh([PY, HERE / "words.py", wav, "--out", o, "--language", job["language"], "--model", job["asr_model"]]).stdout))
        words, qa["transcript"] = d / "words.json", rep
        dialog = wav
        if job["cut"]["enabled"]:
            c = job["cut"]
            def mkplan(o):
                sil = last_json(sh([sys.executable, FF / "silence.py", wav, "--list", "--json", "--threshold", c["threshold"],
                                    "--min-silence", c["min_silence"], "--margin", c["margin"]]).stdout)
                (o.parent / "silence.json").write_text(json.dumps(sil))
                return last_json(sh([PY, HERE / "words.py", "--plan", words, o.parent / "silence.json", "--fps", info["fps"], "-o", o]).stdout)
            plan, rep = run.stage("cut-plan", [wav, words], [c, info["fps"]], "plan.json", mkplan)
            g = sh([PY, HERE / "words.py", "--guard", words, plan], ok=(0, 1))
            qa["words_kept"] = {**last_json(g.stdout), "pass": g.returncode == 0, "removed_seconds": round(rep["input_duration"] - rep["kept_duration"], 2),
                                "rescued_seconds": rep["rescued_seconds"]}
            if g.returncode:
                raise RuntimeError("cut plan would drop words: " + g.stdout)
            if rep["input_duration"] - rep["kept_duration"] > 0.2:
                segments = ",".join(f"{a}-{b}" for a, b in rep["keep"])

    recipe = job["grade"]["recipe"]
    reframe = job["frame"]["mode"] != "none" and abs(info["w"] / info["h"] - eval_aspect(job["frame"]["aspect"])) > 0.01
    todo = [n for n, on in [("sdr", info["hdr"]), ("cut", segments), ("frame", reframe), ("grade", recipe), ("burn", job["captions"]["burn"])] if on]
    enc = lambda n: ["--quality", job["quality"]] if n == todo[-1] else ["--quality", 10, "--fast"]  # near-lossless until the last encode

    captions = None
    if words:
        captions = words.parent
        if segments:
            captions, _ = run.stage("retime", [words, plan], {}, "w", lambda o: last_json(sh([PY, HERE / "words.py", "--retime", words, plan, "--out", o]).stdout))

    def picture():
        v = video
        if "sdr" in todo:
            v, _ = run.stage("sdr", [v], enc("sdr"), "v.mp4", lambda o, v=v: sh([sys.executable, FF / "color.py", v, "--to-sdr", "-o", o, *enc("sdr")]) and None)
        if "cut" in todo:
            v, _ = run.stage("cut", [v], [segments, enc("cut")], "v.mp4", lambda o, v=v: sh([sys.executable, FF / "cut.py", v, "--segments", segments, "--accurate", "-o", o, *enc("cut")]) and None)
        if "frame" in todo:
            f = job["frame"]; args = ["--aspect", f["aspect"], "--width", f["width"], "--fit", "blur" if f["mode"] == "blur" else "crop"]
            if f["mode"] == "track":
                path, rep = run.stage("track", [v], f["aspect"], "path.json", lambda o, v=v: last_json(sh([PY, HERE / "track.py", v, "-o", o, "--aspect", f["aspect"]]).stdout))
                qa["framing"] = {**rep, "pass": (rep["face_inside"] is None or rep["face_inside"] >= 0.98) and (rep["motion_inside"] is None or rep["motion_inside"] >= 0.9)}
                args += ["--crop-path", path]
            deps = [v] + ([path] if f["mode"] == "track" else [])
            v, _ = run.stage("frame", deps, [f, enc("frame")], "v.mp4", lambda o, v=v: sh([sys.executable, FF / "fit.py", v, *args, "-o", o, *enc("frame")]) and None)
        if "grade" in todo:
            look = json.loads(pathlib.Path(recipe).read_text())
            lut, _ = run.stage("lut", [recipe], {}, "look.cube", lambda o: sh([PY, HERE / "grade.py", "make", recipe, "-o", o]) and None)
            def grade(o, v=v):
                sh([sys.executable, FF / "color.py", v, "--lut", lut, "--lut-strength", job["grade"]["strength"], "-o", o, *enc("grade")])
                r = sh([PY, HERE / "grade.py", "check", v, o] + ["--clip-limit", look.get("clip_limit", 0.02)] + (["--mono"] if look.get("mono") else []), ok=(0, 1))
                return {**last_json(r.stdout), "pass": r.returncode == 0}
            v, qa["color"] = run.stage("grade", [v, lut], [job["grade"]["strength"], enc("grade")], "v.mp4", grade)
        if "burn" in todo:
            srt = captions / "captions.srt"
            v, _ = run.stage("burn", [v, srt], [job["language"], enc("burn")], "v.mp4", lambda o, v=v: sh([sys.executable, FF / "caption.py", v, "--srt", srt, "--language", job["language"], "--max-lines", 2, "-o", o, *enc("burn")]) and None)
        return v

    def sound():
        if not dialog:
            return None
        a = dialog
        if segments:
            a, _ = run.stage("cut-audio", [a], segments, "a.wav", lambda o, a=a: sh([sys.executable, FF / "cut.py", a, "--segments", segments, "--accurate", "-o", o]) and None)
        if job["wind"]:
            a, qa["wind"] = run.stage("wind", [a], {}, "a.wav", lambda o, a=a: last_json(sh([PY, HERE / "wind.py", a, o]).stdout))
        if job["voice"]:
            a, _ = run.stage("voice", [a], job["voice"], "a.wav", lambda o, a=a: sh([sys.executable, FF / "audio.py", a, "--voice", job["voice"], "-o", o]) and None)
        def level(o, a=a):  # one linear gain, leaving headroom for effects
            i, tp = ebur(a); g = min(-18 - i, -3 - tp) if i > -69 else 0
            sh(["ffmpeg", "-v", "error", "-i", a, "-af", f"volume={g:.2f}dB", "-c:a", "pcm_s24le", o]); return {"gain_db": round(g, 2)}
        a, _ = run.stage("level", [a], {}, "a.wav", level)
        if m := job["music"]:
            opts = [x for k, x in (("volume", ["--music-volume", m.get("volume")]), ("fade_out", ["--music-fade-out", m.get("fade_out")])) if m.get(k) is not None]
            a, _ = run.stage("music", [a, m["file"]], m, "a.wav", lambda o, a=a: sh([sys.executable, FF / "audio.py", a, "--music", m["file"], "--music-loop", "--duck", *sum(opts, []), "-o", o]) and None)
        if job["sfx"]:
            def sfx(o, a=a):
                cues = o.parent / "cues.json"; cues.write_text(json.dumps(job["sfx"]))
                sh(["node", SKILLS / "sfx/scripts/mix.mjs", cues, o, "--voice", a])
                r = json.loads(pathlib.Path(f"{o}.report.json").read_text())
                return {"placed": len(r["cues"]), "missing": r["missing"], "warnings": [f"{c['sound']}@{c['t']}: {w}" for c in r["cues"] for w in c["warn"]]}
            a, rep = run.stage("sfx", [a], job["sfx"], "a.wav", sfx)
            qa["sfx"] = {**rep, "pass": not rep["missing"]}
        L = job["loudness"]
        def master(o, a=a):
            ceil = L["tp"] - 0.7  # AAC adds small overs
            i, tp = ebur(a)
            if i <= -69:
                shutil.copy(a, o); return {"silent": True}
            g, limited = L["lufs"] - i, tp + L["lufs"] - i > ceil
            for _ in range(4):
                o.unlink(missing_ok=True)
                sh(["ffmpeg", "-v", "error", "-i", a, "-af", f"volume={g:.2f}dB", "-c:a", "pcm_f32le", o.parent / "g.wav", "-y"])
                if limited:
                    sh([sys.executable, FF / "audio.py", o.parent / "g.wav", "--limit", "--limit-mode", "true-peak", "--limit-ceiling", round(ceil, 2), "-o", o])
                else:
                    shutil.copy(o.parent / "g.wav", o)
                err = L["lufs"] - ebur(o)[0]
                if abs(err) <= 0.2:
                    break
                g += err
            (o.parent / "g.wav").unlink()
            return {"gain_db": round(g, 2), "limited": limited, "peak_reduction_db": round(max(0, tp + g - ceil), 1)}
        a, qa["master"] = run.stage("master", [a], L, "a.wav", master)
        return a

    with ThreadPoolExecutor(2) as ex:  # picture and sound never touch each other's files
        fv, fa = ex.submit(picture), ex.submit(sound)
        v, a = fv.result(), fa.result()

    out = pathlib.Path(job["output"]); out.parent.mkdir(parents=True, exist_ok=True)
    t = time.time(); part = out.with_name(out.stem + ".part.mp4")
    sh(["ffmpeg", "-v", "error", "-y", "-i", v, *(["-i", a, "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "256k", "-ar", 48000] if a else ["-map", "0:v:0"]),
        "-c:v", "copy", "-map_metadata", "-1", "-movflags", "+faststart", part])
    os.replace(part, out)
    if captions:
        shutil.copy(captions / "captions.srt", out.with_suffix(".srt")); shutil.copy(captions / "words.json", out.with_suffix(".words.json"))
    p = probe(out); want = rep_duration(plan, segments, info)
    qa["delivery"] = {"size": [p["w"], p["h"]], "duration": round(p["duration"], 3), "pass": abs(p["duration"] - want) <= 0.1}
    if a and not qa["master"].get("silent"):
        i, tp = ebur(out); L = job["loudness"]
        qa["loudness"] = {"lufs": i, "true_peak": tp, "pass": abs(i - L["lufs"]) <= 0.5 and tp <= L["tp"] + 0.1}
    if job["platform"]:
        r = last_json(sh([sys.executable, FF / "check.py", out, "--platform", job["platform"], "--json"], ok=range(256)).stdout)
        bad = [f"{x['check']} {x['status']}: {x['value']} (wants {x['expected']})" for x in r["checks"] if x["status"] in ("FAIL", "WARN")]
        qa["platform"] = {"name": job["platform"], "notes": bad, "pass": not any(" FAIL: " in x for x in bad)}
    run.stages.append({"stage": "mux+qa", "cached": False, "seconds": round(time.time() - t, 2), "full_seconds": round(time.time() - t, 2)})
    clean = all(x.get("pass", True) for x in qa.values() if isinstance(x, dict))
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "input": src, "output": str(out), "media_seconds": round(info["duration"], 2),
           "wall_seconds": round(time.time() - t0, 2), "clean": clean, "stages": run.stages, "qa": qa}
    out.with_suffix(".run.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    (CACHE / "runs.jsonl").open("a").write(json.dumps(rec, ensure_ascii=False) + "\n")
    prune()
    return rec


def eval_aspect(s):
    a, b = s.split(":"); return float(a) / float(b)


def rep_duration(plan, segments, info):
    return json.loads(pathlib.Path(plan).read_text())["kept_duration"] if segments else info["duration"]


def prune(limit=10 * 2**30):
    """Oldest-used stages go first once the cache passes 10 GB."""
    ds = [(d.stat().st_mtime, sum(f.stat().st_size for f in d.rglob("*") if f.is_file()), d) for d in (CACHE / "stages").iterdir() if d.is_dir() and not d.name.endswith(".part")]
    total = sum(x[1] for x in ds)
    for _, size, d in sorted(ds, key=lambda x: x[0]):
        if total <= limit:
            break
        shutil.rmtree(d, ignore_errors=True); total -= size


def memo(rec):
    full, wall = sum(s["full_seconds"] for s in rec["stages"]), rec["wall_seconds"]
    slow = sorted((s for s in rec["stages"] if not s["cached"]), key=lambda s: -s["seconds"])[:3]
    qa, tips = rec["qa"], []
    names = {s["stage"]: s for s in rec["stages"]}
    if len([n for n in ("sdr", "cut", "frame", "grade", "burn") if n in names and not names[n]["cached"]]) >= 3:
        tips.append("Fold cut + crop + LUT into one ffmpeg graph: one encode instead of three.")
    if slow and slow[0]["stage"] == "transcribe":
        tips.append("Transcription leads: use asr_model=base for draft cuts, and the larger model once for final captions.")
    if qa.get("transcript", {}).get("low_confidence"):
        tips.append("Low-confidence words: have a person check the SRT before it is published.")
    if (qa.get("framing") or {}).get("motion_inside") and qa["framing"]["motion_inside"] < 0.9:
        tips.append("Movement falls outside the crop: try frame.mode=blur, or add a hand detector to track.py.")
    if qa.get("master", {}).get("peak_reduction_db", 0) > 6:
        tips.append("The limiter is working hard: a lower LUFS target would leave the voice more natural.")
    tips.append("No urgent upgrade; keep re-running from cache.") if not tips else None
    return "\n".join([
        "## Efficiency & Upgrade Memo",
        f"- Result: {'all gates passed, stop here' if rec['clean'] else 'gate failed: ' + ', '.join(k for k, x in qa.items() if isinstance(x, dict) and not x.get('pass', True))}",
        f"- Time: {wall:.1f}s for {rec['media_seconds']:.0f}s of footage. Same stages one by one and uncached: {full:.1f}s, so {max(0, full - wall):.1f}s saved ({sum(s['cached'] for s in rec['stages'])}/{len(rec['stages'])} stages from cache).",
        "- LLM calls inside the render: 0. Session tokens: `squad.py tokens`.",
        "- Slowest: " + ", ".join(f"{s['stage']} {s['seconds']:.1f}s" for s in slow),
        *[f"- Next: {x}" for x in tips[:2]]])


def tokens(hours):
    root = pathlib.Path.home() / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(SKILLS.parent.parent))
    since, tot, seen = time.time() - hours * 3600, {}, set()
    for f in root.rglob("*.jsonl"):
        if f.stat().st_mtime < since:
            continue
        who = "main" if f.parent == root else f.stem
        for line in f.open(encoding="utf-8", errors="replace"):
            try:
                m = json.loads(line).get("message") or {}
            except (ValueError, AttributeError):
                continue
            u = m.get("usage") if isinstance(m, dict) else None
            if not u or m.get("id") in seen:
                continue
            seen.add(m.get("id")); t = tot.setdefault(who, {"calls": 0, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0})
            for k, v in (("calls", 1), ("input", u.get("input_tokens")), ("cache_write", u.get("cache_creation_input_tokens")), ("cache_read", u.get("cache_read_input_tokens")), ("output", u.get("output_tokens"))):
                t[k] += v or 0
    return tot


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("job")
    i = sub.add_parser("init"); i.add_argument("input"); i.add_argument("-o", "--output", default="job.json")
    m = sub.add_parser("memo"); m.add_argument("--log")
    t = sub.add_parser("tokens"); t.add_argument("--hours", type=float, default=24)
    a = ap.parse_args()
    if a.cmd == "init":
        p = pathlib.Path(a.output)
        if p.exists():
            ap.error(f"{p} exists")
        p.write_text(json.dumps({"input": str(pathlib.Path(a.input).resolve()), "output": "out/final.mp4", **DEFAULTS}, indent=1)); print(p); return
    if a.cmd == "tokens":
        print(json.dumps(tokens(a.hours), indent=1)); return
    if a.cmd == "memo":
        print(memo(json.loads(pathlib.Path(a.log or CACHE / "runs.jsonl").read_text().strip().splitlines()[-1] if not a.log else pathlib.Path(a.log).read_text()))); return
    try:
        rec = execute(load(a.job))
    except (RuntimeError, OSError, KeyError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); sys.exit(1)
    print(json.dumps({"output": rec["output"], "clean": rec["clean"], "qa": rec["qa"]}, ensure_ascii=False, indent=1)); print(memo(rec))
    sys.exit(0 if rec["clean"] else 2)


if __name__ == "__main__":
    main()
