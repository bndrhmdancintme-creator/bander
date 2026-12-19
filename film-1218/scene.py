"""1218 — one camera travelling down one warm evidence wall, 9:16.

Built with the cinematic-film engine (Skia). Every hit is timed to Bander's real spoken words
(audio/timing.json, from tools/align.py), never to fixed seconds: re-align and the film re-times.

Framing grammar for 9:16 with the 1218 typography: the two-line Arabic text owns 51-80% of frame
height, so every hero is framed at 33% of frame height (camera sits HERO_OFF/zoom below the hero).
At zoom z the frame shows 3840/z x 6827/z world px.

Chapters run top to bottom: 1 Hook (y 0) · 2 Tension · 3 Turn · 4 Decision · 5 Proof · 6 Lesson.
Board type is English caps/numbers only (the engine draws Latin type); every Arabic phrase is in the
typography layer, so no phrase is shown twice in the same language (rule 3).
"""
import re

from engine import (BigText, Card, Chalk, Counter, DotField, Film, Ledger, OpenLedger, PaperDoc, PenMark,
                    Route, Stamp, StringLine, XMarker, CREAM, RED, WHITE, text_width)

GOLD = (229, 169, 59)
GOLD_D = (212, 155, 40)
TEAL_D = (40, 104, 112)
DARK = (26, 21, 17)
HERO_OFF = (0.5 - 0.33) * 6827          # world px at zoom 1 between frame centre and hero line

_AR = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})


def _n(w):
    return re.sub(r"[^\w]", "", re.sub(r"[\u064B-\u0652\u0640]", "", w).translate(_AR))


def build_film(doc):
    seg = doc.seg
    dur = doc.duration
    S = lambda i: seg[i]["start"]
    T2 = lambda i: seg[i]["t2"]
    E = lambda i: seg[i]["out"]

    def Wd(i, word, nth=0):
        """Real start time of `word` inside beat i (from the forced alignment)."""
        q = _n(word); k = 0
        for w in seg[i]["words"]:
            if _n(w["w"]).startswith(q):
                if k == nth:
                    return w["start"]
                k += 1
        raise ValueError(f"{word!r} not in beat {i}: {seg[i]['vo']}")

    res = doc.res()

    class FitCard(Card):
        """Card whose title and lines are measured with the real fonts and shrunk to fit inside the card."""
        def __init__(self, x, y, w, h, t_in, title="", lines=(), title_size=None, body_size=None, **kw):
            room = w * (1 - 0.08 - 0.07)                    # left pad 8%, right margin 7%
            ts = title_size or h * 0.16
            if title:
                ts = min(ts, ts * room / max(1.0, text_width(res, title, ts, "label")))
            bs = body_size or h * 0.085
            for ln in lines:
                bs = min(bs, bs * room / max(1.0, text_width(res, ln, bs, "labelm")))
            super().__init__(x, y, w, h, t_in, title=title, lines=lines, title_size=ts, body_size=bs, **kw)

    film = Film(dur, fps=30, look="wall")
    film.look["grade"] = (1.04, 1.0, 0.93)          # warmer than stock wall: documentary amber
    film.look["grain"] = 0.03
    film.look["glow"] = 0.28
    film.fade_in, film.fade_out = 0.6, 2.4
    add = film.add

    def hero(i, x, y, z=1.0, rot=0.0, at=None, until=None, strength=0.6, radius=None, drift=(0, 0, 1.035)):
        """Camera lands on (x, y) at 33% frame height ~0.3 s after the beat starts, then drifts."""
        t0 = S(i) + 0.3 if at is None else at
        t1 = E(i) - 0.12 if until is None else until
        r = radius or 1500 / z
        film.cam(t0, x, y + HERO_OFF / z, z, rot)
        film.focus(t0, x, y, r, strength)
        if t1 - t0 > 0.5:
            dx, dy, dz = drift
            z2 = z * dz
            film.cam(t1, x + dx, y + dy + HERO_OFF / z2, z2, rot * 0.6)
            film.focus(t1, x + dx, y + dy, r, strength)

    # ================================================================ 1 HOOK
    add(Ledger(0, 0, 2300, rot=-2.5, t_in=S(1) + 0.05, label="THE FILE"))
    add(Stamp("DO NOT APPLY", 120, 160, size=330, rot=-9, t_in=T2(2) + 0.05, rgb=RED))
    add(BigText("BANDER", 0, 2700, 980, S(3) + 0.15, bar=GOLD, bar_h=0.40, type_on=0.5))
    film.cam(0.0, 0, 0 + HERO_OFF / 0.5, 0.5, -1.5)                  # cold open: wide, then push in
    film.focus(0.0, 0, 0, 3000, 0.4)
    hero(1, 0, 0, 1.05, rot=-1.0, at=T2(1))
    hero(2, 80, 120, 1.25, rot=0.6)
    hero(3, 0, 2400, 0.95, rot=-0.4)

    # ================================================================ 2 TENSION
    y = 8000
    add(Chalk(-1300, y - 300, [S(4) + 0.1 + k * 0.09 for k in range(16)], height=600, gap=170, rgb=CREAM, width=34,
              strike_t=T2(4) - 0.1))
    add(Stamp("RELEASED", 0, y + 150, size=360, rot=7, t_in=T2(4) + 0.1, rgb=RED))
    hero(4, 0, y, 1.0, rot=0.8)
    hero(5, 900, y + 600, 1.45, rot=-0.5, strength=0.85, radius=900, drift=(250, 120, 1.08))   # alone: tight, dark

    y = 11800
    add(Ledger(0, y, 2200, rot=3, t_in=Wd(6, "أسوأ") - 0.25, label="ACCOUNTS", cloth=(70, 40, 30)))
    hero(6, 0, y, 1.05, rot=1.2)
    y = 14800
    add(BigText("0", 0, y + 700, 2300, T2(7) + 0.05, hit=0.55))
    add(PenMark("ellipse", 0, y - 100, 2000, 2300, t_in=T2(7) + 0.35, dur=0.55, width=34, rgb=RED))
    hero(7, 0, 13300, 0.62, rot=0.4, until=T2(7) - 0.05, strength=0.4)
    film.cam(T2(7) + 0.3, 0, y + HERO_OFF / 0.95, 0.95, -0.8)
    film.focus(T2(7) + 0.3, 0, y, 1600, 0.6)
    film.cam(E(7) - 0.1, 0, y + HERO_OFF / 1.0, 1.0, -0.4)

    y = 18200
    add(FitCard(0, y, 2900, 1500, S(8) + 0.05, title="REBUILD", lines=["EVERYTHING, FROM ZERO"], rgb=(241, 233, 216),
             accent=GOLD_D, title_size=330, body_size=150, rot=-1.5))
    hero(8, 0, y, 1.0, rot=-1.0)
    add(StringLine((0, y + 800), (-1200, y + 3300), t_in=T2(9) - 0.3, dur=1.1, persist=True))
    hero(9, -500, y + 1900, 0.8, rot=0.5, at=T2(9))

    y = 22200
    add(Counter(-1200, y + 600, 1500, 12, S(10) + 0.15, dur=Wd(10, "12") - S(10), suffix=" HRS", caption="A DAY · THREE MONTHS", rgb=WHITE))
    film.cue("clock", S(10), 0.35, dur=round(E(10) - S(10), 2))
    hero(10, -1200, y, 1.0, rot=-0.6)
    y = 26400
    add(Chalk(-2000, y - 300, [S(11) + 0.15 + k * 0.11 for k in range(24)], height=520, gap=170, rgb=CREAM, width=30))
    hero(11, -100, y, 0.9, rot=0.6)

    y = 28800
    for k, dy in enumerate((-260, 0, 260)):
        add(PenMark("underline", 0, y + dy, 5400, 120, t_in=S(12) + k * 0.12, dur=0.7, width=34 - k * 6, seed=4 + k,
                    rgb=(70, 150, 160), sfx=k == 0))
    add(XMarker(-1500, y + 900, "HERE", t_in=S(12) + 0.1, side="right", size=1.6, label_size=190))
    add(XMarker(1500, y - 900, "THE OTHER SIDE", t_in=T2(12), side="left", size=1.6, label_size=190))
    add(Route((-1500, y + 900), (1500, y - 900), t_in=T2(12) - 0.25, dur=0.7, bend=0.25, width=26, rgb=GOLD))
    hero(12, 0, y, 0.85, rot=-0.6)

    y = 32200
    add(Counter(0, y + 700, 2000, 90, Wd(13, "90") - 0.1, dur=1.1, caption="DAYS", rgb=GOLD))
    for k in range(3):
        film.cue("heartbeat", S(13) + 0.2 + k * 0.85, 0.5)
    film.cue("riser", T2(13) - 0.9, 0.35, dur=0.9)
    hero(13, 0, y, 0.95, rot=0.4)

    # ================================================================ 3 TURN
    y = 37000
    add(FitCard(0, y, 3000, 1700, S(14) + 0.2, title="MARKETING AGENCY", lines=["OPENED ON DAY 90"], rgb=(241, 233, 216),
             accent=GOLD_D, title_size=300, body_size=150))
    hero(14, 0, y, 1.0, rot=-0.5)

    yc = 40200
    t_lose1, t_lose2 = Wd(26, "عميل"), Wd(27, "عميل")
    add(FitCard(-1400, yc, 2300, 1150, S(15) + 0.2, title="CLIENT 01", lines=["SIGNED"], rgb=(236, 228, 210), accent=GOLD_D,
             title_size=260, body_size=130, rot=-2, t_out=t_lose1 + 0.2))
    add(FitCard(1400, yc + 150, 2300, 1150, S(16) + 0.2, title="CLIENT 02", lines=["SIGNED"], rgb=(236, 228, 210), accent=GOLD_D,
             title_size=260, body_size=130, rot=2, t_out=t_lose2 + 0.2))
    pts = [(-2600 + (k % 7) * 870 + ((k // 7) % 2) * 300, yc + 1300 + (k // 7) * 380) for k in range(21)]
    add(DotField(pts, S(17), T2(17) + 0.5, rgb=GOLD, r=70, t_out=T2(26)))
    hero(15, -1300, yc, 0.95, rot=-1.2)
    hero(16, 1300, yc + 100, 0.95, rot=1.0)
    hero(17, 0, yc + 700, 0.62, rot=0.0, strength=0.35)

    y = 45800
    add(StringLine((0, yc + 2200), (0, y - 1700), t_in=S(18) + 0.1, dur=1.0, persist=True))
    add(PaperDoc(0, y, 2700, 3500, rot=1.8, t_in=S(19) + 0.05,
                 header=(("PARTNERSHIP AGREEMENT", 170, "cond"), ("RECREATION", 80, "mono")), rows=15))
    add(Stamp("SIGNED", 250, y + 900, size=380, rot=-8, t_in=T2(19) - 0.05, rgb=GOLD_D))
    hero(18, 0, y - 2400, 0.85, at=S(18) + 0.4)
    hero(19, 0, y + 200, 0.8, rot=1.0)
    add(Route((-1700, y + 3500), (1700, y + 2300), t_in=S(20) + 0.1, dur=1.0, bend=-0.3, width=30, rgb=GOLD))
    hero(20, 0, y + 1200, 0.5, rot=-0.4, strength=0.3, radius=4000)

    y = 51800
    add(FitCard(0, y, 3100, 2100, S(21) + 0.05, title="THE PLAN", rgb=(241, 233, 216), accent=GOLD_D, title_size=280, body_size=165,
             lines=["1  BUILD THE AGENCY", "2  OPEN AN ACCOUNT", "3  HELP PEOPLE"]))
    add(PenMark("underline", 0, y + 640, 1900, 40, t_in=Wd(23, "أفيد"), dur=0.5, width=26, rgb=GOLD_D))
    hero(21, 0, y, 0.95)
    hero(22, 0, y + 100, 1.0, rot=0.6)
    hero(23, 0, y + 350, 1.05, rot=-0.4)

    hero(24, 0, 37000, 0.9, rot=1.0)                                 # back to the agency
    add(Stamp("COLLAPSING", 0, 37150, size=360, rot=-7, t_in=T2(25) + 0.05, rgb=RED))
    hero(25, 0, 37000, 0.95, rot=-0.8)
    hero(26, 0, yc + 400, 0.6, rot=0.8, strength=0.45)
    hero(27, 0, yc + 600, 0.55, rot=-0.4, strength=0.5)

    y = 56500
    add(FitCard(0, y, 3000, 1600, S(28) + 0.2, title="HIKMAT BANDER", lines=["A NEW ACCOUNT"], rgb=DARK, text_rgb=WHITE,
             accent=GOLD, title_size=320, body_size=150))
    hero(28, 0, y, 1.0, rot=0.6)
    add(PenMark("underline", 0, y + 950, 2600, 40, t_in=T2(29), dur=0.5, width=28, rgb=GOLD))
    hero(29, 0, y + 200, 1.1, rot=-0.4)
    y = 59800
    add(Counter(0, y + 600, 1300, 10000, Wd(30, "10,000") - 0.15, dur=1.4, caption="FOLLOWERS · ONE WEEK", rgb=GOLD))
    add(DotField([(-2200 + (k % 9) * 550, y + 1100 + (k // 9) * 320) for k in range(27)], Wd(30, "10,000"), T2(30) + 0.6, rgb=CREAM, r=46))
    hero(30, 0, y, 0.9, rot=0.5)

    # ================================================================ 4 DECISION
    y = 64200
    add(BigText("?", 0, y + 500, 1300, S(31) + 0.1))
    add(Route((0, y + 900), (-2000, y + 3300), t_in=Wd(31, "أصعب") - 0.1, dur=0.8, bend=0.2, width=26, rgb=WHITE))
    add(Route((0, y + 900), (2000, y + 3300), t_in=Wd(31, "أصعب") + 0.1, dur=0.8, bend=-0.2, width=26, rgb=GOLD))
    hero(31, 0, y + 900, 0.62, strength=0.35)
    yf = y + 4400
    t_cut = Wd(35, "أقطع")
    add(FitCard(-2000, yf, 2600, 1300, S(32) + 0.1, title="THE AGENCY", lines=["GROW IT FIRST"], rgb=(236, 228, 210),
             accent=GOLD_D, title_size=280, body_size=140, rot=-1.5, t_out=t_cut + 1.6))
    add(FitCard(2000, yf, 2600, 1300, S(33) + 0.2, title="HIKMAT BANDER", lines=["THEN THIS"], rgb=DARK, text_rgb=WHITE,
             accent=GOLD, title_size=280, body_size=140, rot=1.5))
    add(PenMark("ellipse", 2000, yf, 3200, 1900, t_in=T2(34) + 0.2, dur=0.6, width=30, rgb=GOLD))
    add(PenMark("strike", -2000, yf, 2900, 300, t_in=t_cut, dur=0.25, width=40, rgb=RED))
    hero(32, -2000, yf, 0.95, rot=-1.0)
    hero(33, 2000, yf, 0.95, rot=1.0)
    hero(34, 2000, yf, 1.1, rot=0.4)
    hero(35, 0, yf, 0.6, strength=0.3)
    hero(36, 2000, yf, 1.35, rot=0.8, strength=0.85, radius=1300)

    y = 73200
    add(OpenLedger(0, y, 3000, rot=-1.5, t_in=S(37) + 0.05, entry="apologized to every client"))
    hero(37, 0, y, 0.85, rot=-0.6)
    hero(38, 0, y + 200, 0.95, rot=0.5)

    hero(39, 0, 45800, 0.78, rot=0.8)                               # back to the contract
    add(Stamp("CANCELLED", 0, 45700, size=470, rot=-12, t_in=Wd(40, "عقد") - 0.05, rgb=RED))
    film.cue("boom", Wd(40, "عقد"), 0.45)
    hero(40, 0, 45600, 0.95, rot=-1.0)

    y = 78000
    add(Ledger(-1100, y, 1900, rot=-4, t_in=Wd(41, "وطبعا") - 0.1, label="COMMITMENTS", cloth=(60, 44, 30)))
    add(Ledger(1100, y + 700, 1900, rot=5, t_in=Wd(42, "والمسؤوليات") - 0.1, label="RESPONSIBILITIES", cloth=(44, 40, 52)))
    hero(41, -500, y + 200, 0.75, rot=-0.8)
    hero(42, 200, y + 450, 0.7, rot=0.6)

    y = 82500                                                       # faith: darkness, then the light opens
    hero(43, 0, y, 1.5, rot=-0.3, strength=0.93, radius=500, drift=(0, 80, 1.1))
    film.cam(T2(44), 0, y + HERO_OFF / 1.7, 1.7, 0.0)
    film.focus(T2(44) - 0.05, 0, y, 300, 0.95)
    add(Route((1900, y), (-1900, y), t_in=T2(44) - 0.05, dur=0.7, bend=0.0, width=14, rgb=GOLD, sfx=False))
    add(XMarker(0, y, None, t_in=T2(44) + 0.1, size=1.4, sfx=False))
    film.focus(T2(44) + 0.9, 0, y, 2600, 0.35)
    film.cam(E(44), 0, y + HERO_OFF / 1.2, 1.2, 0.2)
    add(Chalk(-1500, y + 1900, [S(45) + 0.2 + k * 0.14 for k in range(14)], height=500, gap=230, rgb=CREAM, width=30))
    film.cue("clock", S(45), 0.3, dur=round(E(45) - S(45), 2))
    hero(45, 0, y + 2100, 0.85)

    # ================================================================ 5 PROOF
    y = 87500
    add(Counter(0, y + 600, 1600, 8, Wd(46, "ثمانية") - 0.1, dur=0.8, caption="MONTHS", rgb=WHITE))
    hero(46, 0, y, 1.0, rot=0.6)
    y = 90800
    add(FitCard(0, y, 3100, 1800, S(47) + 0.05, title="NOMINATED", lines=["BEST CONTENT CREATOR", "IN THE WORLD"], rgb=DARK,
             text_rgb=WHITE, accent=GOLD, title_size=330, body_size=165))
    add(PenMark("underline", 0, y + 720, 2500, 40, t_in=T2(47) + 0.1, dur=0.45, width=28, rgb=GOLD))
    hero(47, 0, y, 1.0, rot=-0.6)
    y = 94600
    add(FitCard(-1300, y, 2500, 1300, S(48) + 0.05, title="FIRST TOUR", lines=["ROUND ONE · DONE"], rgb=(236, 228, 210),
             accent=GOLD_D, title_size=280, body_size=140, rot=-2))
    add(BigText("3 SHOWS", 1400, y + 1300, 520, Wd(49, "ثلاثة") - 0.1, bar=GOLD, bar_h=0.4))
    hero(48, -1300, y, 0.95, rot=-1.0)
    hero(49, 300, y + 1100, 0.7, at=S(49) + 0.2, until=Wd(49, "12") - 0.1)
    add(Counter(0, y + 3400, 1050, 12000000, Wd(49, "12") - 0.1, dur=1.4, caption="VIEWS", rgb=WHITE))
    film.cam(Wd(49, "12") + 0.25, 0, y + 2900 + HERO_OFF / 0.85, 0.85, 0.4)
    film.focus(Wd(49, "12") + 0.25, 0, y + 2900, 1800, 0.6)
    y = 101000
    add(Counter(0, y + 600, 1250, 170000, S(50) + 0.2, dur=T2(50) - S(50) + 0.4, caption="FOLLOWERS", rgb=GOLD))
    hero(50, 0, y, 0.95, rot=-0.5)

    y = 104800
    add(BigText("1,000,000", 0, y + 400, 950, S(51) + 0.3, rgb=WHITE))
    add(FitCard(0, y + 1600, 2600, 900, Wd(52, "براند") - 0.1, title="THEN: A BRAND", rgb=(236, 228, 210), accent=GOLD_D,
             title_size=300, rot=1.0))
    add(PenMark("strike", 0, y + 50, 4300, 200, t_in=Wd(54, "يوصل"), dur=0.35, width=46, rgb=RED))
    hero(51, 0, y, 0.85)
    hero(52, 0, y + 800, 0.8, rot=0.6)
    hero(53, 0, y + 100, 1.15, rot=-0.6, strength=0.75, drift=(0, 0, 1.08))
    hero(54, 0, y + 200, 0.9, rot=0.3)

    y = 110600
    add(StringLine((0, y - 3600), (-1500, y - 700), t_in=S(55) + 0.1, dur=1.0, persist=True))
    hero(55, -700, y - 2000, 0.75)
    add(FitCard(-1500, y, 2200, 1100, S(56) + 0.15, title="FARES", lines=["FRIEND"], rgb=(236, 228, 210), accent=GOLD_D,
             title_size=300, body_size=140, rot=-2))
    add(FitCard(1500, y + 120, 2200, 1100, T2(56), title="BANDER", lines=["PARTNER"], rgb=(236, 228, 210), accent=GOLD_D,
             title_size=300, body_size=140, rot=2))
    add(StringLine((-400, y), (400, y + 120), t_in=T2(56) + 0.2, dur=0.4, persist=True))
    hero(56, 0, y + 60, 0.7, rot=0.4)
    y = 114000
    add(FitCard(0, y, 3200, 1500, S(57) + 0.15, title="CLOTHING BRAND", lines=["DAY ONE"], rgb=DARK, text_rgb=WHITE,
             accent=GOLD, title_size=330, body_size=150))
    hero(57, 0, y, 0.95, rot=-0.6)
    for k, (dx, dy) in enumerate([(-2600, 2600), (-900, 3300), (900, 3300), (2600, 2600)]):
        add(Route((0, y + 800), (dx, y + dy), t_in=T2(58) + k * 0.12, dur=0.8, bend=0.18 if dx < 0 else -0.18, width=20, rgb=GOLD))
    add(DotField([(-3000 + (k * 997) % 6000, y + 2400 + (k * 613) % 1700) for k in range(40)], S(58) + 0.4, T2(58) + 1.2, rgb=GOLD, r=50))
    hero(58, 0, y + 1500, 0.55, strength=0.3)

    y = 119600
    add(FitCard(0, y, 3000, 1500, S(59) + 0.05, title="THE PIECES", lines=["IF YOU SEE THEM, IT WAS US"], rgb=(241, 233, 216),
             accent=GOLD_D, title_size=320, body_size=140, rot=1.2))
    hero(59, 0, y, 0.95, rot=0.6)
    hero(60, 0, y + 150, 1.05, rot=-0.5)
    y = 123400
    add(BigText("DEADLINE", 0, y + 300, 700, S(61) + 0.2, rgb=WHITE))
    film.cue("clock", S(61), 0.35, dur=round(E(62) - S(61), 2))
    hero(61, 0, y, 0.95, strength=0.7)
    hero(62, 0, y + 900, 0.8, rot=0.5)
    y = 127000
    add(Counter(0, y + 700, 2100, 7, Wd(63, "سبعة") - 0.1, dur=0.6, caption="DAYS", rgb=GOLD))
    add(Chalk(-900, y + 1500, [T2(63) + k * 0.1 for k in range(7)], height=460, gap=300, rgb=CREAM, width=34))
    hero(63, 0, y + 300, 0.9, rot=-0.4)

    # ================================================================ 6 LESSON
    y = 132400
    add(BigText("THE LESSON", 0, y + 300, 820, S(64) + 0.2, bar=GOLD, bar_h=0.4))
    hero(64, 0, y, 0.95)
    y = 136000
    add(BigText("BURN THE SHIPS", 0, y + 300, 640, S(65) + 0.1, rgb=WHITE, bar=RED, bar_h=0.92, type_on=max(0.3, Wd(65, "تحرق") - S(65) - 0.1)))
    film.cue("impact", Wd(65, "تحرق"), 0.6)
    add(DotField([(-2200 + (k * 701) % 4400, y + 700 + (k * 337) % 1400) for k in range(36)], T2(65), T2(65) + 1.2,
                 rgb=(236, 120, 40), r=34))
    hero(65, 0, y, 0.95, rot=0.8)
    y = 139800
    add(PenMark("arrow", 0, y, 2600, 500, t_in=S(66) + 0.2, dur=0.6, width=34, rot=180, rgb=CREAM))
    add(PenMark("strike", 0, y - 200, 3000, 600, t_in=Wd(66, "وتنسحب") - 0.1, dur=0.25, width=46, rgb=RED))
    hero(66, 0, y, 1.0, rot=-0.6)
    y = 143200
    add(Stamp("WIN", 0, y, size=820, rot=-6, t_in=Wd(67, "يفوزوا") - 0.05, rgb=GOLD_D))
    hero(67, 0, y, 1.0, rot=0.6)
    hero(68, 0, y + 100, 1.15, rot=-0.3)

    y = 147000
    add(FitCard(0, y, 2900, 1100, S(69) + 0.05, title="THE BEST TIME TO MOVE", rgb=DARK, text_rgb=WHITE, accent=GOLD, title_size=250))
    film.cue("clock", S(69), 0.35, dur=round(E(69) - S(69), 2))
    hero(69, 0, y, 1.0)
    for k, (i, title) in enumerate([(70, "THE NEXT JOB"), (71, "THE PROJECT"), (72, "THE CONVERSATION")]):
        add(FitCard(0, y + 1700 + k * 1350, 2900, 1050, S(i) + 0.05, title=title, rgb=(236, 228, 210), accent=GOLD_D,
                 title_size=270, rot=(-1.2, 1.0, -0.8)[k]))
        hero(i, 0, y + 1700 + k * 1350, 1.0, rot=(-0.6, 0.6, -0.4)[k])
    film.shake(Wd(73, "تمام"), 22, 0.4)
    film.shake(T2(73) + 0.3, 26, 0.45)
    hero(73, 0, y + 3000, 0.5, strength=0.3, radius=4000, until=T2(74) - 0.1)

    y = 155200
    add(BigText("NOW", 0, y + 700, 2000, T2(74) + 0.25, rgb=WHITE, bar=GOLD, bar_h=0.42, hit=0.6))
    hero(74, 0, y, 0.95, rot=0.6, at=T2(74) + 0.45)
    add(Route((0, y + 1300), (0, y + 3900), t_in=S(75) + 0.1, dur=1.0, bend=0.2, width=34, rgb=GOLD))
    hero(75, 0, y + 2600, 0.8)
    y = 160800
    add(DotField([(-2600 + (k * 811) % 5200, y - 600 + (k * 523) % 1600) for k in range(48)], T2(76) - 0.1, T2(76) + 1.0,
                 rgb=CREAM, r=44))
    hero(76, 0, y, 0.6, strength=0.3)

    y = 164600
    add(FitCard(0, y, 3100, 1500, S(77) + 0.05, title="THE BRAND", lines=["BUILT TO BREAK THE WORLD"], rgb=DARK, text_rgb=WHITE,
             accent=GOLD, title_size=320, body_size=150))
    hero(77, 0, y, 0.95, rot=-0.4)
    add(DotField([(-3000 + (k * 997) % 6000, y + 1300 + (k * 431) % 1600) for k in range(56)], T2(78), T2(78) + 1.2, rgb=GOLD, r=48))
    film.cue("riser", T2(79) - 1.2, 0.45, dur=1.2)
    hero(78, 0, y + 1500, 0.6, strength=0.35, until=T2(79) - 0.5)

    y = 169800
    add(BigText("THE HEIST", 0, y + 500, 950, T2(79) + 0.05, rgb=GOLD, hit=0.8))
    film.cue("boom", T2(79) + 0.05, 0.55)
    hero(79, 0, y, 0.9, rot=0.3, strength=0.75, at=T2(79) - 0.05)
    add(FitCard(0, y + 2200, 2700, 900, S(80) + 0.05, title="SHARE  ·  FOLLOW", rgb=(236, 228, 210), accent=GOLD_D, title_size=300))
    hero(80, 0, y + 2200, 1.0)
    hero(81, 0, y + 1000, 0.75, until=E(81) - 2.2, strength=0.4, drift=(0, 0, 1.0))
    film.cam(dur, 0, y + 1100 + HERO_OFF / 0.4, 0.4, 0.0)            # final pull-back over THE HEIST
    film.focus(dur, 0, y + 1100, 6000, 0.15)
    return film
