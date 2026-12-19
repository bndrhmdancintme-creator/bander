"""Apply the locked "1218" two-line motion system to every spoken line.

usage:
  python3 system1218.py plan   beats.txt words.json font.ttf outdir      # storyboard.md, captions .srt, capcut_steps.md, beats.json
  python3 system1218.py frames beats.json font.ttf duration > raw_rgba   # stream 720x1280 RGBA @30fps
  python3 system1218.py sfx    beats.json duration out.wav               # one SFX stem, already levelled
"""
import sys, json, math, re
import numpy as np

W, H, FPS = 720, 1280, 30
SR = 44100
TYPES = {
    "H": ("Beat 1 · Hook/Cut", "Slide Up 0.25s + Scale 96→100%", "Sub-Bass Boom on Line 1", "Corner brackets on entry"),
    "T": ("Beat 2 · Twist/Key", "Line 1 Slide Up · Line 2 Scale Pop + Mask Reveal", "Heavy Whoosh / Metallic Sweep peaking on Line 2", "Corner brackets + Lens Light Sweep across gold line"),
    "B": ("Beat 3 · Tension/Build", "Slide Up + Micro-Zoom 100→102% on text block", "Soft riser tucked under voice, landing on Line 2", "—"),
    "C": ("Beat 4 · Climax/Hold", "Slide Up then Anchor Hold (no exit motion)", "Low atmospheric drone, clean fade-out", "Corner brackets hold"),
    "F": ("Flow", "Slide Up 0.25s + Scale 96→100%", "— (voice only)", "—"),
}
CHAPTERS = 3

def norm(t):
    return re.sub(r"[\u064B-\u0652\u0640]", "", t).strip()

# ------------------------------------------------------------------ plan
def plan(beats_path, words_path, font_path, outdir):
    data = json.load(open(words_path, encoding="utf-8"))
    words = [w for s in data["segments"] for w in s["words"] if w["word"].strip()]
    beats, chapter, wi = [], 0, 0
    for raw in open(beats_path, encoding="utf-8"):
        raw = raw.strip()
        if not raw or raw.startswith("# "): continue
        if re.fullmatch(r"#\d", raw): chapter = int(raw[1]); pending_ch = True; continue
        typ, rest = [x.strip() for x in raw.split("|", 1)]
        l1, l2 = [x.strip() for x in rest.split("||")]
        ws = []
        for part in (l1, l2):
            seq = part.split()
            got = words[wi:wi + len(seq)]
            if [norm(g["word"]) for g in got] != [norm(s) for s in seq]:
                raise SystemExit(f"mismatch at word {wi}: beat '{part}' vs '{' '.join(g['word'] for g in got)}'")
            ws.append(got); wi += len(seq)
        b = {"type": typ, "l1": l1, "l2": l2, "chapter": chapter,
             "chapter_start": bool(locals().get("pending_ch")),
             "s": ws[0][0]["start"], "t2": ws[1][0]["start"], "last": ws[1][-1]["end"]}
        pending_ch = False
        beats.append(b)
    if wi != len(words): raise SystemExit(f"beats cover {wi} of {len(words)} words")
    dur = float(sys.argv[6]) if len(sys.argv) > 6 else 219.0333
    for i, b in enumerate(beats):
        b["s"] = max(0.0, b["s"] - 0.06) if i == 0 else max(beats[i - 1]["last"], b["s"] - 0.06)
    for i, b in enumerate(beats):
        nxt = beats[i + 1]["s"] if i + 1 < len(beats) else dur
        b["e"] = nxt if nxt - b["last"] < 0.8 else b["last"] + 0.4
        if b["type"] == "C": b["e"] = min(nxt, max(b["e"], b["last"] + 1.2))
        b["e"] = min(b["e"], dur)
    json.dump(beats, open(f"{outdir}/beats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    def tc(x, srt=False):
        m, s = divmod(x, 60)
        if srt:
            ms = int(round((s - int(s)) * 1000)); ms = min(ms, 999)
            return f"00:{int(m):02d}:{int(s):02d},{ms:03d}"
        return f"{int(m):02d}:{s:05.2f}"

    with open(f"{outdir}/1218_two_line.srt", "w", encoding="utf-8") as f:
        for i, b in enumerate(beats, 1):
            f.write(f"{i}\n{tc(b['s'], True)} --> {tc(b['e'], True)}\n{b['l1']}\n{b['l2']}\n\n")

    with open(f"{outdir}/storyboard.md", "w", encoding="utf-8") as f:
        f.write("# 1218 — Beat-by-beat storyboard (two-line system)\n\n")
        f.write("Every row uses the speaker's exact words. Line 1 = matte white `#FFFFFF` + soft dark drop shadow. "
                "Line 2 = burnished gold `#E5A93B`→`#D49B28` + warm glow. Font: Tajawal Black. No third line, no bottom box.\n\n")
        f.write("Times: **In** = Line 1 appears, **L2** = gold line appears (synced to the first gold word), **Out** = block leaves.\n\n")
        f.write("Accent and SFX budget: brackets/sweeps only on H/T/C beats; SFX only on H/T/B/C beats; Flow beats are voice-only so the hits stay meaningful.\n\n")
        cur = 0
        for i, b in enumerate(beats, 1):
            if b["chapter"] != cur:
                cur = b["chapter"]
                f.write(f"\n## Chapter {cur:02d} / {CHAPTERS:02d}\n\n")
                f.write("| # | In | L2 | Out | Line 1 (white) | Line 2 (gold) | Beat | Side accents | CapCut motion / keyframes | SFX cue |\n")
                f.write("|---|---|---|---|---|---|---|---|---|---|\n")
            name, motion, sfx, acc = TYPES[b["type"]]
            if b["chapter_start"]: acc = (acc + " + " if acc != "—" else "") + f"Tag pill {b['chapter']:02d} / {CHAPTERS:02d}"
            f.write(f"| {i} | {tc(b['s'])} | {tc(b['t2'])} | {tc(b['e'])} | {b['l1']} | {b['l2']} | {name} | {acc} | {motion} | {sfx} |\n")
    print(len(beats), "beats")

# ------------------------------------------------------------------ frames
def frames(beats_path, font_path, dur):
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    beats = json.load(open(beats_path, encoding="utf-8"))
    CY = int(H * 0.66); MAXW = 640
    fonts = {}
    def F(sz):
        if sz not in fonts: fonts[sz] = ImageFont.truetype(font_path, sz, layout_engine=ImageFont.Layout.RAQM)
        return fonts[sz]
    def tw(t, sz):
        b = F(sz).getbbox(t, direction="rtl", language="ar"); return b[2] - b[0]
    def fit(t, base):
        s = base
        while s > 26 and tw(t, s) > MAXW: s -= 1
        return s

    PAD = 40
    def render(text, sz, gold):
        f = F(sz); b = f.getbbox(text, direction="rtl", language="ar")
        w, h = b[2] - b[0], b[3] - b[1]
        cw, ch = w + 2 * PAD, h + 2 * PAD
        m = Image.new("L", (cw, ch)); ImageDraw.Draw(m).text((PAD - b[0], PAD - b[1]), text, font=f, fill=255, direction="rtl", language="ar")
        a = np.asarray(m, np.float32) / 255
        if gold:
            ys = np.linspace(0, 1, ch)[:, None]
            u = np.clip((ys - PAD / ch) / max(h / ch, 1e-3), 0, 1)
            top, mid, bot = np.array([240, 186, 78.]), np.array([229, 169, 59.]), np.array([212, 155, 40.]) * 0.9
            col = np.where(u < .45, top + (mid - top) * (u / .45), mid + (bot - mid) * ((u - .45) / .55))
            face = np.broadcast_to(col[:, None, :], (ch, cw, 3)) / 255
        else:
            face = np.ones((ch, cw, 3), np.float32)
        sh = np.roll(np.roll(np.asarray(m.filter(ImageFilter.GaussianBlur(6)), np.float32) / 255, 4, 0), 1, 1) * 0.85
        dark = np.clip(1 - (1 - sh) * (1 - np.asarray(m.filter(ImageFilter.GaussianBlur(18)), np.float32) / 255 * 0.6), 0, 1)
        rgb_under = np.zeros((ch, cw, 3), np.float32); a_under = dark
        if gold:  # warm glow layered over the dark shadow
            glow = np.asarray(m.filter(ImageFilter.GaussianBlur(10)), np.float32) / 255 * 0.55
            a_g = glow + a_under * (1 - glow)
            rgb_under = (np.array([0.95, 0.62, 0.15]) * glow[..., None]) / np.maximum(a_g, 1e-6)[..., None]
            a_under = a_g
        al = a + a_under * (1 - a)
        rgb = (face * a[..., None] + rgb_under * (a_under * (1 - a))[..., None]) / np.maximum(al, 1e-6)[..., None]
        return np.dstack([rgb, al]).astype(np.float32), a, (w, h)

    def ease_out(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
    def ease_back(x, k=1.8): x = min(max(x, 0), 1) - 1; return 1 + (k + 1) * x ** 3 + k * x ** 2

    def place(canvas, img, cx, cy, sc=1.0, op=1.0, reveal=1.0):
        """img: float RGBA; reveal wipes right->left (RTL reading)."""
        if op <= 0.003: return
        h, w = img.shape[:2]
        if abs(sc - 1) > 1e-3:
            pil = Image.fromarray((img * 255).astype(np.uint8), "RGBA").resize((max(1, int(w * sc)), max(1, int(h * sc))), Image.BILINEAR)
            img = np.asarray(pil, np.float32) / 255; h, w = img.shape[:2]
        a = img[..., 3] * op
        if reveal < 1:
            x = np.arange(w)[None, :]; edge = w * (1 - reveal)
            a = a * np.clip((x - edge) / 40 + 0.5, 0, 1)
        x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
        xs, ys = max(0, x0), max(0, y0); xe, ye = min(W, x0 + w), min(H, y0 + h)
        if xe <= xs or ye <= ys: return
        sub_a = a[ys - y0:ye - y0, xs - x0:xe - x0, None]; sub = img[ys - y0:ye - y0, xs - x0:xe - x0, :3]
        dst = canvas[ys:ye, xs:xe]
        da = dst[..., 3:4]
        oa = sub_a + da * (1 - sub_a)
        dst[..., :3] = (sub * sub_a + dst[..., :3] * da * (1 - sub_a)) / np.maximum(oa, 1e-6)
        dst[..., 3:4] = oa

    def sweep(img, amask, p):
        """light band crossing the gold line, right -> left, p in 0..1"""
        h, w = img.shape[:2]; out = img.copy()
        xc = w * (1.1 - 1.2 * p)
        x = np.arange(w)[None, :]; band = np.exp(-((x - xc) / 34) ** 2)
        hl = (band * amask)[..., None] * 0.85
        out[..., :3] = np.clip(out[..., :3] + hl * (1 - out[..., :3]) * 1.2, 0, 1)
        return out

    def brackets(canvas, box, op, grow):
        x0, y0, x1, y1 = box; L = int(22 * grow); t = 3
        if op <= 0.01 or L < 2: return
        col = np.array([1, 1, 1], np.float32)
        for (cx, cy, dx, dy) in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
            for (rx, ry) in [((cx, cx + dx * L), (cy, cy + dy * t)), ((cx, cx + dx * t), (cy, cy + dy * L))]:
                xa, xb = sorted(rx); ya, yb = sorted(ry)
                xa, xb, ya, yb = max(0, xa), min(W, xb), max(0, ya), min(H, yb)
                reg = canvas[ya:yb, xa:xb]; a = op * 0.9
                da = reg[..., 3:4]; oa = a + da * (1 - a)
                reg[..., :3] = (col * a + reg[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-6)
                reg[..., 3:4] = oa

    pill_cache = {}
    def pill(ch):
        if ch in pill_cache: return pill_cache[ch]
        txt = f"{ch:02d} / {CHAPTERS:02d}"; f = F(26); b = f.getbbox(txt)
        w, h = b[2] - b[0] + 44, b[3] - b[1] + 22
        im = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=(10, 10, 12, 140), outline=(229, 169, 59, 170), width=2)
        d.text((22 - b[0], 11 - b[1]), txt, font=f, fill=(255, 255, 255, 235))
        pill_cache[ch] = np.asarray(im, np.float32) / 255
        return pill_cache[ch]

    # pre-render
    for b in beats:
        s2 = fit(b["l2"], 56); s1 = min(fit(b["l1"], 50), s2)
        b["_i1"], b["_m1"], b["_d1"] = render(b["l1"], s1, False)
        b["_i2"], b["_m2"], b["_d2"] = render(b["l2"], s2, True)
        gap = int(s2 * 0.32)
        bh = b["_d1"][1] + gap + b["_d2"][1]
        top = CY - bh // 2
        b["_y1"] = top + b["_d1"][1] // 2; b["_y2"] = top + b["_d1"][1] + gap + b["_d2"][1] // 2
        bw = max(b["_d1"][0], b["_d2"][0])
        b["_box"] = (W // 2 - bw // 2 - 18, top - 16, W // 2 + bw // 2 + 18, top + bh + 18)

    out = sys.stdout.buffer
    n = int(round(dur * FPS)); blank = bytes(W * H * 4); bi = 0
    for i in range(n):
        t = i / FPS
        while bi < len(beats) and beats[bi]["e"] <= t: bi += 1
        active = bi < len(beats) and beats[bi]["s"] <= t
        # chapter pill independent of text
        pb = next((b for b in beats if b["chapter_start"] and b["s"] <= t < b["s"] + 2.6), None)
        if not active and pb is None: out.write(blank); continue
        cv = np.zeros((H, W, 4), np.float32)
        if pb is not None:
            pt = t - pb["s"]; op = ease_out(pt / 0.3) * (1 - ease_out((pt - 2.2) / 0.4))
            place(cv, pill(pb["chapter"]), W // 2, 150 - 10 * (1 - ease_out(pt / 0.3)), op=op)
        if active:
            b = beats[bi]; typ = b["type"]
            t1 = t - b["s"]; t2 = t - b["t2"]
            exit_op = 1.0 if typ == "C" and b["e"] - t > 0.35 else min(1, max(0, (b["e"] - t) / 0.14))
            if typ == "C" and b["e"] - t <= 0.35: exit_op = max(0, (b["e"] - t) / 0.35)
            zoom = 1 + 0.02 * min(1, max(0, (t - b["s"]) / max(b["e"] - b["s"], 0.1))) if typ == "B" else 1.0
            dyz = 0
            # line 1: slide up 0.25s + scale 96->100
            p = t1 / 0.25
            place(cv, b["_i1"], W // 2, b["_y1"] + (1 - ease_out(p)) * 24 + dyz,
                  sc=(0.96 + 0.04 * ease_out(p)) * zoom, op=ease_out(p * 1.4) * exit_op)
            if t2 >= 0:
                img2 = b["_i2"]
                if typ == "T":
                    if 0.08 <= t2 <= 0.65: img2 = sweep(img2, b["_m2"], (t2 - 0.08) / 0.57)
                    p2 = t2 / 0.3
                    place(cv, img2, W // 2, b["_y2"], sc=(0.85 + 0.15 * ease_back(p2)) * zoom,
                          op=ease_out(p2 * 2) * exit_op, reveal=ease_out(p2 * 1.2))
                else:
                    p2 = t2 / 0.25
                    place(cv, img2, W // 2, b["_y2"] + (1 - ease_out(p2)) * 24, sc=(0.96 + 0.04 * ease_out(p2)) * zoom,
                          op=ease_out(p2 * 1.4) * exit_op)
            # brackets on H / T / C entries
            if typ in "HTC":
                tb = t1 if typ in "HC" else t2
                if tb >= 0:
                    if typ == "C": op = min(1, tb / 0.2) * exit_op
                    else: op = min(1, tb / 0.15) * (1 - ease_out((tb - 0.75) / 0.3))
                    brackets(cv, b["_box"], op, ease_out(tb / 0.2))
        out.write((np.clip(cv, 0, 1) * 255).astype(np.uint8).tobytes())

# ------------------------------------------------------------------ sfx
def sfx(beats_path, dur, out_path):
    from scipy.io import wavfile
    from scipy.signal import butter, sosfilt
    beats = json.load(open(beats_path, encoding="utf-8"))
    def load(p):
        sr, x = wavfile.read(p); return x.astype(np.float32)
    here = __file__.rsplit("/", 1)[0]
    boom, whoosh = load(f"{here}/sfx_boom.wav"), load(f"{here}/sfx_whoosh.wav")
    rng = np.random.default_rng(3)
    # riser 1.3s: filtered noise + rising tone, lands at t=end
    d = 1.3; t = np.arange(int(SR * d)) / SR
    nz = sosfilt(butter(2, [400, 3000], "band", fs=SR, output="sos"), rng.standard_normal(len(t)))
    tone = np.sin(2 * np.pi * np.cumsum(180 + 420 * (t / d) ** 2) / SR)
    env = (t / d) ** 2.2 * np.minimum(1, (d - t) / 0.04)
    riser = (nz / np.abs(nz).max() * 0.6 + tone * 0.4) * env
    riser = np.stack([riser, riser], 1)
    # drone 5s: detuned low saws, lowpassed, slow swell & clean fade
    d = 5.0; t = np.arange(int(SR * d)) / SR
    saw = lambda f: 2 * ((t * f) % 1) - 1
    dr = saw(55) + saw(55.4) + 0.6 * saw(82.6)
    dr = sosfilt(butter(4, 300, "low", fs=SR, output="sos"), dr)
    dr = dr / np.abs(dr).max() * np.minimum(1, t / 0.6) * np.clip((d - t) / 2.5, 0, 1)
    drone = np.stack([dr, dr * 0.95], 1)

    track = np.zeros((int(SR * (dur + 6)), 2), np.float32)
    def put(x, at, gain):
        i = int(round(at * SR))
        if i < 0: x = x[-i:]; i = 0
        track[i:i + len(x)] += x[:len(track) - i] * gain
    cues = []
    for b in beats:
        if b["type"] == "H": put(boom, b["s"] + 0.06, 0.42); cues.append(("boom", b["s"] + 0.06))
        if b["type"] == "T": put(whoosh, b["t2"] - 0.16, 0.30); cues.append(("whoosh", b["t2"]))
        if b["type"] == "B": put(riser, b["t2"] - 1.3, 0.16); cues.append(("riser→", b["t2"]))
        if b["type"] == "C": put(drone, b["s"], 0.22); cues.append(("drone", b["s"]))
    track = track[:int(SR * dur)]
    wavfile.write(out_path, SR, track)
    print(len(cues), "sfx cues; peak", float(np.abs(track).max()))

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "plan": plan(*sys.argv[2:6])
    elif mode == "frames": frames(sys.argv[2], sys.argv[3], float(sys.argv[4]))
    elif mode == "sfx": sfx(sys.argv[2], float(sys.argv[3]), sys.argv[4])
