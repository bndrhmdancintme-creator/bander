#!/usr/bin/env python3
"""Local transcription -> words.json (ffmpeg-skill format) and captions.srt, and word-safe cut plans.

  words.py INPUT --out DIR [--language ar] [--model turbo|medium|small|base]
  words.py --plan words.json silence.json --fps 30 -o plan.json   # silence.py --list --json, widened so no word is cut
  words.py --guard words.json plan.json                           # exit 1 if a spoken word falls outside the cut
  words.py --retime words.json plan.json --out DIR                # words + SRT on the edited timeline

The SRT is a sidecar file. Nothing here burns text into a picture.
"""
import argparse, json, math, pathlib, sys

# pinned model revisions (weights are ctranslate2 .bin files, not pickles)
MODELS = {
    "base": ("Systran/faster-whisper-base", "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120"),
    "medium": ("Systran/faster-whisper-medium", "08e178d48790749d25932bbc082711ddcfdfbc4f"),
    "turbo": ("dropbox-dash/faster-whisper-large-v3-turbo", "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"),
}
PAD = 0.06  # seconds protected on each side of a word: ASR word edges are approximate


def flat(doc):
    return [w for s in doc["segments"] for w in s["words"]]


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def ts(t):
    ms = max(0, round(t * 1000))
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def srt(words, max_chars=32, max_words=6, gap=0.45):
    """Cues break at pauses, sentence ends and length; every cue starts and ends on its own words."""
    cues, cur = [], []
    for w in words:
        text = " ".join(x["word"].strip() for x in cur)
        if cur and (w["start"] - cur[-1]["end"] > gap or len(cur) >= max_words
                    or len(text) + len(w["word"]) > max_chars
                    or w["end"] - cur[0]["start"] > 3.5 or text[-1:] in ".!?؟"):
            cues.append(cur); cur = []
        cur.append(w)
    if cur:
        cues.append(cur)
    return "\n".join(f"{i}\n{ts(c[0]['start'])} --> {ts(max(c[-1]['end'], c[0]['start'] + 0.2))}\n"
                     + " ".join(x["word"].strip() for x in c) + "\n" for i, c in enumerate(cues, 1))


def merge(ranges):
    out = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1] + 1e-6:
            out[-1][1] = max(b, out[-1][1])
        else:
            out.append([a, b])
    return out


def overlap(a, b, ranges):
    return sum(max(0, min(b, y) - max(a, x)) for x, y in ranges)


def stretched(w):
    """ASR often runs a word's end across the pause after it; such a word is longer than anyone says it."""
    return w["end"] - w["start"] > 0.35 + 0.08 * len(w["word"])


def plan(words, sil, fps):
    """Kept ranges = what silence detection keeps + every word, snapped outward to whole frames (so audio cannot drift).

    A stretched word is protected only where it is audible; a word that is quiet all through is protected whole."""
    dur = sil["input_duration"]
    need = [w for w in words if not (stretched(w) and overlap(w["start"], w["end"], sil["keep"]) >= 0.15)]
    keep = merge([*sil["keep"], *([max(0, w["start"] - PAD), min(dur, w["end"] + PAD)] for w in need)])
    keep = merge([[math.floor(a * fps + 1e-6) / fps, min(math.ceil(b * fps - 1e-6), math.floor(dur * fps + 1e-6)) / fps] for a, b in keep])
    keep = merge([[a, b + (0.2 if b + 0.2 >= c else 0)] for (a, b), c in zip(keep, [k[0] for k in keep[1:]] + [1e9])])  # no sub-0.2 s cuts
    detected = sum(b - a for a, b in sil["keep"]); total = sum(b - a for a, b in keep)
    return {"fps": fps, "input_duration": dur, "keep": [[round(a, 6), round(b, 6)] for a, b in keep], "silences": sil["silences"],
            "kept_duration": round(total, 3), "rescued_seconds": round(max(0, total - detected), 3)}


def retime(words, p):
    """(words on the edited timeline, words the cut damages)."""
    keep, lost, moved = p["keep"], [], []
    def at(t):  # a time inside a removed range lands on the join
        return round(sum(min(max(t - a, 0), b - a) for a, b in keep), 3)
    for w in words:
        gone = w["end"] - w["start"] - overlap(w["start"], w["end"], keep)
        silent = sum(overlap(max(w["start"], a), min(w["end"], b), [(0, 1e9)]) - overlap(max(w["start"], a), min(w["end"], b), keep)
                     for a, b in p["silences"] if min(w["end"], b) > max(w["start"], a))
        ok = gone <= 0.02 or (stretched(w) and gone - silent <= 0.02 and w["end"] - w["start"] - gone >= 0.12)
        (moved if ok else lost).append({**w, "start": at(w["start"]), "end": at(w["end"])} if ok else w)
    return moved, lost


def write_all(out, doc):
    out.mkdir(parents=True, exist_ok=True)
    dump(out / "words.json", doc)
    (out / "captions.srt").write_text(srt(flat(doc)), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?")
    ap.add_argument("--out", type=pathlib.Path)
    ap.add_argument("--language", default="ar")
    ap.add_argument("--model", default="turbo", choices=MODELS)
    ap.add_argument("--guard", nargs=2, metavar=("WORDS", "PLAN"))
    ap.add_argument("--retime", nargs=2, metavar=("WORDS", "PLAN"))
    ap.add_argument("--plan", nargs=2, metavar=("WORDS", "SILENCE"))
    ap.add_argument("--fps", type=float); ap.add_argument("-o", "--output")
    a = ap.parse_args()

    if a.plan:
        if not a.fps or not a.output:
            ap.error("--plan needs --fps and -o")
        doc, sil = (json.loads(pathlib.Path(p).read_text(encoding="utf-8")) for p in a.plan)
        res = plan(flat(doc), sil, a.fps)
        dump(pathlib.Path(a.output), res)
        print(json.dumps(res)); return

    if a.guard or a.retime:
        doc, tm = (json.loads(pathlib.Path(p).read_text(encoding="utf-8")) for p in (a.guard or a.retime))
        words = flat(doc)
        moved, lost = retime(words, tm)
        if a.retime:
            if not a.out:
                ap.error("--retime needs --out")
            write_all(a.out, {**doc, "segments": [{"words": moved}]})
        print(json.dumps({"words": len(words), "cut": len(lost), "lost": lost[:10]}, ensure_ascii=False))
        sys.exit(1 if lost else 0)

    if not a.input or not a.out:
        ap.error("INPUT and --out are required")
    from faster_whisper import WhisperModel
    repo, rev = MODELS[a.model]
    model = WhisperModel(repo, device="cpu", compute_type="int8", revision=rev)
    segs, info = model.transcribe(a.input, language=None if a.language == "auto" else a.language,
                                  word_timestamps=True, vad_filter=True, condition_on_previous_text=False)
    doc = {"language": info.language, "engine": f"faster-whisper {a.model}", "segments": [
        {"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(),
         "words": [{"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3),
                    "probability": round(w.probability, 3)} for w in s.words]} for s in segs]}
    write_all(a.out, doc)
    ws = flat(doc)
    low = [w["word"] for w in ws if w["probability"] < 0.5]
    print(json.dumps({"language": info.language, "words": len(ws), "low_confidence": low[:20]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
