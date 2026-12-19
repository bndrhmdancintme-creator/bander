#!/usr/bin/env python
"""Place SFX at timestamps over a video, duck the music bed under dialogue, two-pass loudness normalize.
usage: sfx_mix.py VIDEO OUT --sfx whoosh.wav@1.20 pop.wav@3.5:-6 [--music bed.mp3:-18] [--lufs -14]"""
import argparse, subprocess, json, re
ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("out")
ap.add_argument("--sfx", nargs="*", default=[]); ap.add_argument("--music"); ap.add_argument("--lufs", type=float, default=-14)
a = ap.parse_args()
inputs = ["-i", a.video]; f = []; mix = ["[0:a]"]; n = 1
for s in a.sfx:
    path, rest = s.rsplit("@", 1); t, _, g = rest.partition(":"); ms = int(float(t) * 1000)
    inputs += ["-i", path]; f.append(f"[{n}:a]adelay={ms}|{ms},volume={g or 0}dB[s{n}]"); mix.append(f"[s{n}]"); n += 1
if a.music:
    path, _, g = a.music.partition(":"); inputs += ["-stream_loop", "-1", "-i", path]
    f.append("[0:a]asplit=2[dia][sc]")
    f.append(f"[{n}:a]volume={g or -18}dB[mus]")
    f.append("[mus][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck]")
    mix[0] = "[dia]"; mix.append("[duck]"); n += 1
f.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0[pre]")
graph = ";".join(f)
ln = f"loudnorm=I={a.lufs}:TP=-1.0:LRA=11"
r = subprocess.run(["ffmpeg", "-hide_banner", "-y", *inputs, "-filter_complex", graph + f";[pre]{ln}:print_format=json[a]", "-map", "[a]", "-f", "null", "-"], capture_output=True, text=True)
if r.returncode != 0:
    raise SystemExit("ffmpeg failed:\n" + r.stderr[-1500:])
m = json.loads(re.findall(r"\{[^{}]*\}", r.stderr)[-1])
final = (f"[pre]{ln}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
         f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000[a]")
cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph + ";" + final, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", a.out]
subprocess.run(cmd, check=True); print(a.out, "measured_in", m["input_i"], "LUFS")
