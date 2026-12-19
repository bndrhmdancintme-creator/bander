#!/usr/bin/env python
"""Local ASR with word-level timestamps (faster-whisper). Outputs JSON, SRT and an RTL-ready ASS.
usage: transcribe.py INPUT [--model large-v3-turbo|large-v3|medium|small] [--lang ar|en|auto] [--out DIR]"""
import argparse, json, os, pathlib
from faster_whisper import WhisperModel
import pysubs2, subprocess, numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("input"); ap.add_argument("--model", default=os.environ.get("VAS_WHISPER", "large-v3-turbo"))
ap.add_argument("--lang", default="auto"); ap.add_argument("--out", default=None)
ap.add_argument("--no-vad", action="store_true"); ap.add_argument("--font", default="Tajawal"); ap.add_argument("--max-words", type=int, default=4)
a = ap.parse_args()
inp = pathlib.Path(a.input); out = pathlib.Path(a.out or inp.parent); out.mkdir(parents=True, exist_ok=True)
m = WhisperModel(a.model, device="cpu", compute_type="int8")
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(inp), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout
audio = np.frombuffer(pcm, np.float32)
segs, info = m.transcribe(audio, language=None if a.lang == "auto" else a.lang, word_timestamps=True, vad_filter=not a.no_vad, condition_on_previous_text=False)
data = {"language": info.language, "prob": info.language_probability, "segments": []}
# Phrases Whisper is known to hallucinate on silence/noise (subtitle credits, outros)
HALLU = ["ترجمة نانسي", "نانسي قنقر", "اشتركوا في القناة", "شكرا للمشاهدة", "Subtitles by", "Thanks for watching", "Amara.org"]
words = []
for s in segs:
    if any(h in s.text for h in HALLU) or s.no_speech_prob > 0.8 or s.compression_ratio > 2.6:
        continue
    ws = [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "p": round(w.probability, 3)} for w in (s.words or [])]
    words += ws
    data["segments"].append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(), "words": ws})
stem = out / inp.stem
json.dump(data, open(f"{stem}.words.json", "w"), ensure_ascii=False, indent=1)
subs = pysubs2.SSAFile()
for s in data["segments"]:
    subs.append(pysubs2.SSAEvent(start=int(s["start"] * 1000), end=int(s["end"] * 1000), text=s["text"]))
subs.save(f"{stem}.srt")
# ASS: short word-grouped captions for 9:16 (libass shapes Arabic via HarfBuzz/FriBidi)
ass = pysubs2.SSAFile(); ass.info.update({"PlayResX": "1080", "PlayResY": "1920"})
ass.styles["Default"] = pysubs2.SSAStyle(fontname=a.font, fontsize=88, bold=True, primarycolor=pysubs2.Color(255, 255, 255),
    outlinecolor=pysubs2.Color(0, 0, 0), outline=6, shadow=0, alignment=pysubs2.Alignment.BOTTOM_CENTER, marginv=420)
for i in range(0, len(words), a.max_words):
    g = words[i:i + a.max_words]
    ass.append(pysubs2.SSAEvent(start=int(g[0]["start"] * 1000), end=int(g[-1]["end"] * 1000), text=" ".join(w["w"] for w in g)))
ass.save(f"{stem}.ass")
print(json.dumps({"language": info.language, "words": len(words), "json": f"{stem}.words.json", "srt": f"{stem}.srt", "ass": f"{stem}.ass"}, ensure_ascii=False))
