"""Voice-to-story mapping for 1218.

Takes the corrected script (beats.txt) and the word timestamps of the real voice recording
(src/1218_words_aligned.json, WhisperX forced alignment), maps every corrected word onto the
spoken timeline, and writes everything the film is built from:

  audio/timing.json   cinematic-film timing: one segment per beat (+ t2 and real word times)
  beats.json          the 1218 typography/SFX plan (s = line 1 in, t2 = gold line in, e = out)
  script.json         the skill's script format (takes = chapters)
  out/1218.srt        synced two-line SRT

usage: python3 tools/align.py [--project film-1218] [--words src/1218_words_aligned.json] [--duration 219.0333]
If you re-record, re-run whisperx on the new audio and point --words at its JSON: every visual re-times.
"""
import argparse, difflib, json, pathlib, re

AR_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي"})


def norm(w):
    w = re.sub(r"[\u064B-\u0652\u0640]", "", w)          # tashkeel, tatweel
    w = re.sub(r"[^\w]", "", w.translate(AR_NORM))       # punctuation, thousands commas
    w = re.sub(r"^(وال|فال|بال|ال)", "", w) if len(w) > 4 else w
    return w


def parse_beats(path):
    beats, chapter, titles, new_ch = [], 0, {}, False
    for raw in path.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("# "):
            continue
        m = re.fullmatch(r"#(\d+)\s*(.*)", raw)
        if m:
            chapter = int(m.group(1)); titles[chapter] = m.group(2).strip(); new_ch = True
            continue
        typ, rest, scene = [x.strip() for x in re.split(r"(?<!\|)\|(?!\|)", raw)]
        l1, l2 = [x.strip() for x in rest.split("||")]
        beats.append(dict(type=typ, l1=l1, l2=l2, scene=scene, chapter=chapter, chapter_start=new_ch))
        new_ch = False
    return beats, titles


def load_words(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    ws = [dict(w=w["word"], start=w.get("start"), end=w.get("end")) for w in d["word_segments"] if w["word"].strip()]
    # WhisperX leaves digits without times: interpolate between timed neighbours
    for i, w in enumerate(ws):
        if w["start"] is None:
            a = next((ws[j]["end"] for j in range(i - 1, -1, -1) if ws[j]["end"] is not None), 0.0)
            b = next((ws[j]["start"] for j in range(i + 1, len(ws)) if ws[j]["start"] is not None), a + 0.5)
            w["start"], w["end"] = a + 0.02, max(a + 0.04, b - 0.02)
    return ws


def map_times(tokens, src):
    """Corrected tokens -> (start, end) by sequence matching; unmatched runs share their gap evenly."""
    a, b = [norm(t) for t in tokens], [norm(w["w"]) for w in src]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    times = [None] * len(tokens)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = (src[j1 + k]["start"], src[j1 + k]["end"])
        elif op == "replace" and j2 > j1:
            t0, t1 = src[j1]["start"], src[j2 - 1]["end"]
            n = i2 - i1
            for k in range(n):
                times[i1 + k] = (t0 + (t1 - t0) * k / n, t0 + (t1 - t0) * (k + 1) / n)
    for i, t in enumerate(times):          # pure insertions: squeeze between neighbours
        if t is None:
            p = next((times[j][1] for j in range(i - 1, -1, -1) if times[j]), 0.0)
            q = next((times[j][0] for j in range(i + 1, len(times)) if times[j]), p + 0.3)
            run = [j for j in range(i, len(times)) if times[j] is None]
            run = run[:next((k for k, j in enumerate(run) if j != i + k), len(run))]
            for k, j in enumerate(run):
                times[j] = (p + (q - p) * k / len(run), p + (q - p) * (k + 1) / len(run))
    matched = sum(1 for op in sm.get_opcodes() if op[0] == "equal" for _ in range(op[2] - op[1]))
    return times, matched


def tc(x, srt=False):
    m, s = divmod(max(0.0, x), 60)
    if srt:
        ms = min(999, int(round((s - int(s)) * 1000)))
        return f"00:{int(m):02d}:{int(s):02d},{ms:03d}"
    return f"{int(m):02d}:{s:05.2f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=str(pathlib.Path(__file__).resolve().parents[1]))
    ap.add_argument("--words", default=None)
    ap.add_argument("--duration", type=float, default=219.0333)
    a = ap.parse_args()
    P = pathlib.Path(a.project)
    beats, titles = parse_beats(P / "beats.txt")
    src = load_words(pathlib.Path(a.words) if a.words else P / "src" / "1218_words_aligned.json")

    tokens, owner = [], []
    for bi, b in enumerate(beats):
        for part, line in ((b["l1"], 1), (b["l2"], 2)):
            for t in part.split():
                tokens.append(t); owner.append((bi, line))
    times, matched = map_times(tokens, src)
    print(f"{len(tokens)} script words, {len(src)} spoken words, {matched} matched exactly "
          f"({100 * matched / len(tokens):.0f}%), the rest interpolated")

    for bi, b in enumerate(beats):
        ws = [(tokens[k], *times[k], owner[k][1]) for k in range(len(tokens)) if owner[k][0] == bi]
        b["words"] = [dict(w=w, start=round(s, 3), end=round(e, 3), line=ln) for w, s, e, ln in ws]
        b["s0"] = ws[0][1]
        b["t2"] = round(next(s for w, s, e, ln in ws if ln == 2), 3)
        b["last"] = round(ws[-1][2], 3)
    dur = a.duration
    for i, b in enumerate(beats):
        b["s"] = round(max(0.0, b["s0"] - 0.06) if i == 0 else max(beats[i - 1]["last"], b["s0"] - 0.06), 3)
    for i, b in enumerate(beats):
        nxt = beats[i + 1]["s"] if i + 1 < len(beats) else dur
        e = nxt if nxt - b["last"] < 0.8 else b["last"] + 0.4
        if b["type"] == "C":
            e = min(nxt, max(e, b["last"] + 1.2)) if i + 1 < len(beats) else dur
        b["e"] = round(min(e, dur), 3)
        b["t2"] = max(b["t2"], b["s"] + 0.12)

    (P / "beats.json").write_text(json.dumps(dict(chapters=titles, duration=dur, beats=beats), ensure_ascii=False, indent=1), encoding="utf-8")

    segs = [dict(id=i + 1, start=b["s"], end=b["last"], vo=f'{b["l1"]} {b["l2"]}', t2=b["t2"], out=b["e"],
                 type=b["type"], scene=b["scene"], chapter=b["chapter"], words=b["words"]) for i, b in enumerate(beats)]
    (P / "audio").mkdir(exist_ok=True)
    (P / "audio" / "timing.json").write_text(json.dumps(dict(total_duration=dur, segments=segs), ensure_ascii=False, indent=1), encoding="utf-8")

    takes = {}
    for i, b in enumerate(beats):
        takes.setdefault(b["chapter"], []).append(dict(id=i + 1, text=f'{b["l1"]} {b["l2"]}', spoken=f'{b["l1"]} {b["l2"]}',
                                                       hero=b["scene"], typed=""))
    script = dict(title="1218", takes=[dict(take=f"T{c:02d}_{titles[c].lower().replace(' ', '_')}", lines=ls) for c, ls in takes.items()],
                  fact_notes=["Personal first-person story told by the narrator; every number on screen is spoken in the voice track."])
    (P / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")

    (P / "out").mkdir(exist_ok=True)
    with open(P / "out" / "1218.srt", "w", encoding="utf-8") as f:
        for i, b in enumerate(beats, 1):
            f.write(f"{i}\n{tc(b['s'], True)} --> {tc(b['e'], True)}\n{b['l1']}\n{b['l2']}\n\n")
    print(f"{len(beats)} beats in {len(titles)} chapters -> beats.json, audio/timing.json, script.json, out/1218.srt")


if __name__ == "__main__":
    main()
