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

import illus as I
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

    def sk(x, y, groups, size=2200, **kw):
        """A literal line drawing (illus.py), timed to the words; size 2200 at zoom 1 clears the text band."""
        return add(I.Sketch(x, y, size, groups, **kw))

    # ================================================================ 2 TENSION
    y = 8000                                                         # خرجت من السجن -> cell bars, door open, he walks out
    sk(0, y, I.prison(S(4) + 0.05, T2(4) - 0.1))
    hero(4, 0, y, 1.0, rot=0.8)
    y = 10600                                                        # يطبطب علي -> alone on a bench, the hand that is not there
    sk(0, y, I.alone(S(5) + 0.1, Wd(5, "يطبطب") - 0.1))
    hero(5, 0, y, 1.05, rot=-0.5, strength=0.85, radius=1500, drift=(120, 60, 1.06))

    y = 13300                                                        # أسوأ -> the line falls
    sk(0, y, I.worse(S(6) + 0.05, Wd(6, "أسوأ") - 0.2))
    hero(6, 0, y, 1.0, rot=1.0)
    y = 16000                                                        # للصفر المادي -> an empty wallet, a 0 inside
    sk(0, y, I.wallet(S(7) + 0.05))
    add(BigText("0", 0, y + 620, 900, T2(7) + 0.05, rgb=GOLD, hit=0.55))
    hero(7, 0, y, 1.0, rot=-0.6)

    y = 18700                                                        # أعيد ترتيب حياتي -> a wall rebuilt brick by brick
    sk(0, y, I.bricks(S(8) + 0.05, E(8) - 0.3))
    hero(8, 0, y, 1.0, rot=-1.0)
    y = 21400                                                        # أدور على حل -> a magnifier finds the key
    sk(0, y, I.magnifier(S(9) + 0.1, Wd(9, "حل")))
    hero(9, 0, y, 1.0, rot=0.5)

    y = 24100                                                        # 12 ساعة -> a clock spinning through the hours
    sk(1250, y - 150, I.clock(S(10) + 0.05, E(10), fast=8.0), size=1500)
    add(Counter(-650, y + 400, 900, 12, S(10) + 0.15, dur=Wd(10, "12") - S(10), suffix=" HRS", caption="A DAY · 3 MONTHS", rgb=WHITE))
    film.cue("clock", S(10), 0.35, dur=round(E(10) - S(10), 2))
    hero(10, 0, y, 1.0, rot=-0.6)
    y = 26800                                                        # أشتغل على نفسي -> at the desk, lamp on, night window
    sk(0, y, I.desk(S(11) + 0.05))
    hero(11, 0, y, 1.0, rot=0.6)

    y = 29500                                                        # الجانب الثاني من النهر -> a river, the far bank lit
    sk(0, y, I.river(S(12) + 0.05, Wd(12, "الجانب")), size=2400)
    hero(12, 0, y, 0.95, rot=-0.6)

    y = 32300                                                        # 90 يوم -> a calendar page counting to 90
    sk(0, y, I.calendar(S(13) + 0.05, "DAYS"), size=2000)
    add(Counter(0, y + 450, 820, 90, Wd(13, "90") - 0.1, dur=1.1, rgb=GOLD))
    for k in range(3):
        film.cue("heartbeat", S(13) + 0.2 + k * 0.85, 0.5)
    film.cue("riser", T2(13) - 0.9, 0.35, dur=0.9)
    hero(13, 0, y, 1.0, rot=0.4)

    # ================================================================ 3 TURN
    y = 37000                                                        # أفتح وكالة تسويق -> the agency storefront (cracks at تنهار)
    sk(0, y, I.storefront(S(14) + 0.15, "MARKETING AGENCY", t_crack=T2(25) + 0.05, t_fall=T2(25) + 0.35), size=2300)
    film.cue("impact", T2(25) + 0.05, 0.5)
    hero(14, 0, y, 1.0, rot=-0.5)

    yc = 40600                                                       # العميل الأول / الثاني -> clients walk in; عملاء -> a crowd
    t_lose1, t_lose2 = Wd(26, "عميل"), Wd(27, "عميل")
    sk(-1050, yc, I.walker(S(15) + 0.15, "CLIENT 01", frm=-420, to=0), size=1900, t_out=t_lose1 + 0.1)
    sk(1050, yc, I.walker(S(16) + 0.15, "CLIENT 02", frm=420, to=0), size=1900, t_out=t_lose2 + 0.1)
    order = [(k * 8) % 21 for k in range(21)]
    leave = [0.0] * 21
    for j, k in enumerate(order):
        leave[k] = t_lose1 + 0.15 + (E(27) - 0.5 - t_lose1) * j / 20
    sk(0, yc + 1900, I.crowd(S(17) + 0.05, T2(17) + 0.4, t_leave=leave), size=2300, sound=None)
    hero(15, -1050, yc, 1.0, rot=-1.2)
    hero(16, 1050, yc, 1.0, rot=1.0)
    hero(17, 0, yc + 1600, 0.7, rot=0.0, strength=0.35)

    y = 47200
    add(StringLine((0, yc + 2900), (0, y - 1700), t_in=S(18) + 0.1, dur=1.0, persist=True))
    add(PaperDoc(0, y, 2700, 3500, rot=1.8, t_in=S(19) + 0.05,
                 header=(("PARTNERSHIP AGREEMENT", 170, "cond"), ("RECREATION", 80, "mono")), rows=15))
    sk(-150, y + 1150, I.pen_sign(Wd(19, "عقد") - 0.1), size=1500)                # the pen signs it
    add(Stamp("SIGNED", 350, y + 500, size=380, rot=-8, t_in=T2(19) - 0.05, rgb=GOLD_D))
    hero(18, 0, y - 2400, 0.85, at=S(18) + 0.4)
    hero(19, 0, y + 200, 0.8, rot=1.0)
    y = 50900                                                        # الحياة بدأت تتحسن -> the sun comes up
    sk(0, y, I.sunrise(S(20) + 0.1))
    hero(20, 0, y, 1.0, rot=-0.4)

    y = 53800                                                        # هدف -> a target, the arrow lands on هدف
    sk(0, y, I.target(S(21) + 0.05, Wd(21, "هدف") + 0.05), size=2000)
    hero(21, 0, y, 1.0)
    sk(3800, y, I.stairs(S(22) + 0.05, T2(22) + 0.4))               # أوصل لمرحلة حلوة -> he climbs to the flag
    hero(22, 3800, y, 1.0, rot=0.6)
    sk(7600, y, I.phone(S(23) + 0.05, None, None, extra=I.hearts(Wd(23, "أفيد"), [(-330, -300), (320, -360), (-360, 80), (360, 20), (0, -520)])))
    hero(23, 7600, y, 1.0, rot=-0.4)                                 # حساب أفيد الناس -> an account, hearts rising

    hero(24, 0, 37000, 0.95, rot=1.0)                                # back to the agency
    hero(25, 0, 37000, 0.95, rot=-0.8)                               # تنهار -> it cracks and sinks
    hero(26, 0, yc + 1750, 0.95, rot=0.8, strength=0.45)            # أخسر عميل ورا الثاني -> the crowd empties
    hero(27, 0, yc + 1750, 0.9, rot=-0.4, strength=0.5)

    y = 56500                                                        # أسوي حكمة بندر -> a new account on the phone
    sk(0, y, I.phone(S(28) + 0.1, "HIKMAT BANDER", extra=[I.rays(Wd(29, "بتوفيق") - 0.1)]))   # بتوفيق الله -> light from above
    hero(28, 0, y, 1.0, rot=0.6)
    hero(29, 0, y - 100, 1.05, rot=-0.4)
    y = 60400                                                        # 10,000 متابع -> the count, and the people arriving
    add(Counter(0, y + 600, 1300, 10000, Wd(30, "10,000") - 0.15, dur=1.4, caption="FOLLOWERS · ONE WEEK", rgb=GOLD))
    sk(0, y - 1400, I.heads(Wd(30, "10,000") - 0.1, n=17), size=3000, sound=None)
    hero(30, 0, y - 200, 0.9, rot=0.5)

    # ================================================================ 4 DECISION
    y = 64200                                                        # أصعب قرار -> a crossroads with a signpost
    sk(0, y + 900, I.crossroads(S(31) + 0.05, Wd(31, "أصعب") - 0.1), size=2500)
    hero(31, 0, y + 900, 0.9)
    yf = y + 4400
    t_cut = Wd(35, "أقطع")
    add(FitCard(-2000, yf, 2600, 1300, S(32) + 0.1, title="THE AGENCY", lines=["GROW IT FIRST"], rgb=(236, 228, 210),
             accent=GOLD_D, title_size=280, body_size=140, rot=-1.5, t_out=t_cut + 1.6))
    add(FitCard(2000, yf, 2600, 1300, S(33) + 0.2, title="HIKMAT BANDER", lines=["THEN THIS"], rgb=DARK, text_rgb=WHITE,
             accent=GOLD, title_size=280, body_size=140, rot=1.5))
    add(PenMark("ellipse", 2000, yf, 3200, 1900, t_in=T2(34) + 0.2, dur=0.6, width=30, rgb=GOLD))
    sk(0, yf, I.rope(S(35) + 0.05, t_cut), size=1560, t_out=t_cut + 1.6, sound=None)     # أقطع -> scissors cut the rope
    sk(0, yf - 330, I.scissors(t_cut), size=1300, rot=90, t_out=t_cut + 1.2, sound="snip")
    hero(32, -2000, yf, 0.95, rot=-1.0)
    hero(33, 2000, yf, 0.95, rot=1.0)
    hero(34, 2000, yf, 1.1, rot=0.4)
    hero(35, 0, yf, 0.6, strength=0.3)
    sk(4400, yf - 100, I.growth(S(36) + 0.1), size=1600)            # أكبر حساب -> bars climb beside it
    hero(36, 3100, yf, 0.75, rot=0.8, strength=0.6)

    y = 73200                                                        # اعتذرت من الأشخاص -> he bows to them: SORRY
    sk(0, y, I.apology(S(37) + 0.05, S(38) + 0.05), size=2300)
    hero(37, 0, y, 1.0, rot=-0.6)
    hero(38, 0, y + 100, 0.95, rot=0.5)

    hero(39, 0, 47200, 0.78, rot=0.8)                               # back to the contract
    sk(0, 47100, I.tear(Wd(40, "عقد") - 0.05), size=2500, sound="snip")             # ألغي عقد -> torn in two
    add(Stamp("CANCELLED", 0, 46600, size=470, rot=-12, t_in=Wd(40, "عقد") + 0.1, rgb=RED))
    film.cue("boom", Wd(40, "عقد"), 0.45)
    hero(40, 0, 47000, 0.95, rot=-1.0)

    y = 78300                                                        # الالتزامات / المسؤوليات -> the load on his back grows
    sk(0, y, I.burden(Wd(41, "وطبعا") - 0.2, Wd(42, "والمسؤوليات") - 0.1), size=2200)
    hero(41, 0, y, 1.0, rot=-0.8)
    hero(42, 0, y - 150, 1.0, rot=0.6)

    y = 82500                                                        # الإيمان -> in the dark, one candle lights
    sk(0, y, I.candle(S(43) + 0.4, T2(44) - 0.05), size=2000, sound=None)
    hero(43, 0, y, 1.35, rot=-0.3, strength=0.93, radius=650, drift=(0, 60, 1.08))
    film.cam(T2(44), 0, y + HERO_OFF / 1.5, 1.5, 0.0)
    film.focus(T2(44) - 0.05, 0, y, 500, 0.95)
    film.focus(T2(44) + 0.9, 0, y, 2600, 0.35)
    film.cam(E(44), 0, y + HERO_OFF / 1.2, 1.2, 0.2)
    y = 85400                                                        # أعطيت كل الوقت -> an hourglass pouring out
    sk(0, y, I.hourglass(S(45) + 0.1, E(45)), size=1800)
    film.cue("clock", S(45), 0.3, dur=round(E(45) - S(45), 2))
    hero(45, 0, y, 1.0)

    # ================================================================ 5 PROOF
    y = 88200                                                        # ثمانية أشهر -> calendar to 8
    sk(0, y, I.calendar(S(46) + 0.05, "MONTHS"), size=2000)
    add(Counter(0, y + 450, 820, 8, Wd(46, "ثمانية") - 0.1, dur=0.8, rgb=WHITE))
    hero(46, 0, y, 1.0, rot=0.6)
    y = 91200                                                        # جائزة أفضل صانع محتوى -> the trophy
    sk(0, y, I.trophy(S(47) + 0.05, "NOMINATED · BEST CREATOR"), size=2200)
    hero(47, 0, y, 1.0, rot=-0.6)
    y = 94300                                                        # جولة في المدينة -> a stage, mic, spotlight, the skyline
    sk(0, y, I.stage(S(48) + 0.05, Wd(48, "المدينة") - 0.1), size=2300)
    hero(48, 0, y, 1.0, rot=-1.0)
    y = 97100                                                        # ثلاثة عروض -> three tickets; 12 مليون مشاهدة -> the eye, the count
    sk(0, y, I.tickets(Wd(49, "ثلاثة") - 0.15), size=2100)
    hero(49, 0, y, 1.0, at=S(49) + 0.2, until=Wd(49, "12") - 0.1)
    sk(0, y + 2000, I.eye(Wd(49, "مشاهدة") - 0.4 if Wd(49, "مشاهدة") - 0.4 > Wd(49, "12") else Wd(49, "12")), size=1400)
    add(Counter(0, y + 3200, 1050, 12000000, Wd(49, "12") - 0.1, dur=1.4, caption="VIEWS", rgb=WHITE))
    film.cam(Wd(49, "12") + 0.25, 0, y + 2400 + HERO_OFF / 0.85, 0.85, 0.4)
    film.focus(Wd(49, "12") + 0.25, 0, y + 2400, 1800, 0.6)
    film.cam(E(49) - 0.1, 0, y + 2400 + HERO_OFF / 0.87, 0.87, 0.2)
    y = 102600                                                       # 170,000 متابع -> the count over a crowd
    add(Counter(0, y + 600, 1250, 170000, S(50) + 0.2, dur=T2(50) - S(50) + 0.4, caption="FOLLOWERS", rgb=GOLD))
    sk(0, y - 1400, I.heads(S(50) + 0.2, n=17), size=3000, sound=None)
    hero(50, 0, y - 200, 0.95, rot=-0.5)

    y = 106400                                                       # رؤية ... مليون -> binoculars on 1,000,000
    add(BigText("1,000,000", 0, y + 400, 950, S(51) + 0.3, rgb=WHITE))
    sk(0, y + 1300, I.binoculars(S(51) + 0.6), size=1500, t_out=S(53))
    sk(0, y + 2750, I.tag(Wd(52, "براند") - 0.15, "BRAND"), size=1500, t_out=S(53))  # أفتح براند -> a brand tag
    add(PenMark("strike", 0, y + 50, 4300, 200, t_in=Wd(54, "يوصل"), dur=0.35, width=46, rgb=RED))
    hero(51, 0, y + 600, 0.85)
    hero(52, 0, y + 2000, 0.9, rot=0.6)
    sk(3900, y + 1000, I.gut(S(53) + 0.05, Wd(53, "صح") - 0.05))     # إحساسي صح -> a heart, then a tick
    hero(53, 3900, y + 1000, 1.0, rot=-0.6, strength=0.75)
    hero(54, 0, y + 200, 0.9, rot=0.3)                               # مو لازم أستنى -> the million struck out

    y = 112600                                                       # كلمت صديقي فارس واتفقنا -> a call, then a handshake
    add(StringLine((0, y - 3300), (-1300, y - 900), t_in=S(55) + 0.1, dur=1.0, persist=True))
    hero(55, -700, y - 2100, 0.75)
    sk(-1450, y, I.phonecall(S(56) + 0.05), size=1300)
    sk(850, y, I.handshake(T2(56) - 0.25, ("FARES", "BANDER"), T2(56)), size=2000)
    hero(56, -300, y, 0.8, rot=0.4)
    y = 115800                                                       # كلوذينغ براند -> a shirt on a hanger
    hanger = I.G(S(57) + 0.05, 0.4, [I.S(I.join(I.qd((-260, -230), (0, -330), (260, -230)), I.pl((0, -330), (0, -380)), I.arc(30, -400, 30, 90, -250)), I.GOLD, 14)])
    sk(0, y, [hanger, I.G(S(57) + 0.2, 0.7, I.tee(0, 0, 700))], size=2200)
    hero(57, 0, y, 1.0, rot=-0.6)
    y = 118800                                                       # يغزو كل العالم -> a globe, arrows out from the Middle East
    sk(0, y, I.globe(S(58) + 0.1, t_burst=T2(58)), size=2300)
    hero(58, 0, y, 0.95, strength=0.5)

    y = 121800                                                       # ناس لابسة هذه القطع -> people wearing the pieces
    sk(0, y, I.wearers(S(59) + 0.05), size=2300)
    hero(59, 0, y, 1.0, rot=0.6)
    hero(60, 0, y + 100, 1.05, rot=-0.5)
    y = 124800                                                       # التحدي الأكبر -> a mountain, the climb to the flag
    sk(0, y, I.mountain(S(61) + 0.05, T2(62)), size=2300)
    film.cue("clock", S(61), 0.35, dur=round(E(62) - S(61), 2))
    hero(61, 0, y, 1.0, strength=0.7)
    hero(62, 0, y - 150, 1.0, rot=0.5)
    y = 128200                                                       # سبعة أيام -> 7, and a week ticked off
    add(Counter(0, y + 500, 1500, 7, Wd(63, "سبعة") - 0.1, dur=0.6, rgb=GOLD))
    sk(0, y + 1100, I.week(S(63) + 0.1, [T2(63) + k * 0.12 for k in range(7)]), size=2400, sound=None)
    film.cue("tick", T2(63), 0.4)
    hero(63, 0, y + 300, 0.95, rot=-0.4)

    # ================================================================ 6 LESSON
    y = 132000                                                       # النصايح اللي تغير حياتك -> a bulb switches on
    sk(0, y, I.lightbulb(S(64) + 0.05, Wd(64, "تغير")), size=2100)
    hero(64, 0, y, 1.0)
    y = 135400                                                       # تحرق السفن اللي جابتك للجزيرة -> ships burning off an island
    sk(0, y, I.ships(S(65) + 0.05, Wd(65, "تحرق")), size=2500)
    film.cue("impact", Wd(65, "تحرق"), 0.6)
    add(DotField([(-1300 + (k * 701) % 1600, y - 1000 + (k * 337) % 800) for k in range(24)], Wd(65, "تحرق") + 0.2, T2(65) + 1.0,
                 rgb=(236, 120, 40), r=26))
    hero(65, 0, y, 0.95, rot=0.8)
    y = 139000                                                       # ما تناظر ورا وتنسحب -> he looks back; the way back is crossed out
    sk(0, y, I.look_back(S(66) + 0.05), size=2300)
    add(PenMark("arrow", -300, y - 1150, 1800, 380, t_in=S(66) + 0.6, dur=0.6, width=30, rot=180, rgb=CREAM))
    add(PenMark("strike", -300, y - 1250, 2100, 500, t_in=Wd(66, "وتنسحب") - 0.1, dur=0.25, width=44, rgb=RED))
    hero(66, 0, y - 250, 0.95, rot=-0.6)
    y = 142600                                                       # يفوزوا -> on the podium, arms up
    sk(0, y, I.victory(S(67) + 0.1), size=2300)
    add(Stamp("WIN", 1000, y - 900, size=520, rot=-8, t_in=Wd(67, "يفوزوا") - 0.05, rgb=GOLD_D))
    hero(67, 0, y, 1.0, rot=0.6)
    hero(68, 0, y - 100, 1.05, rot=-0.3)

    y = 146200                                                       # أفضل وقت -> a clock
    sk(0, y, I.clock(S(69) + 0.05, E(69), fast=2.0), size=1800)
    film.cue("clock", S(69), 0.35, dur=round(E(69) - S(69), 2))
    hero(69, 0, y, 1.0)
    for k, (i, art) in enumerate([(70, I.briefcase), (71, I.shop_open), (72, I.talk)]):   # الوظيفة / المشروع / أبو البنت
        yy = y + 2700 * (k + 1)
        sk(0, yy, art(S(i) + 0.05), size=2100)
        hero(i, 0, yy, 1.0, rot=(-0.6, 0.6, -0.4)[k])
    y2 = y + 2700 * 4                                                # مو مستقرة -> a stack of blocks wobbling
    sk(0, y2, I.tower(S(73) + 0.05, Wd(73, "تمام") - 0.1), size=2100)
    film.shake(Wd(73, "تمام"), 22, 0.4)
    film.shake(T2(73) + 0.3, 26, 0.45)
    hero(73, 0, y2, 1.0, strength=0.5, until=T2(74) - 0.1)

    y = 160600
    add(BigText("NOW", 0, y + 700, 2000, T2(74) + 0.25, rgb=WHITE, bar=GOLD, bar_h=0.42, hit=0.6))
    hero(74, 0, y, 0.95, rot=0.6, at=T2(74) + 0.45)
    sk(0, y + 3000, I.footprints(S(75) + 0.05, E(75) - 0.2), size=2200, sound="tick")    # تتحرك -> footsteps forward
    hero(75, 0, y + 3000, 1.0)
    y = 166800                                                       # يتغير كل شيء -> a door opens onto light
    sk(0, y, I.door_light(S(76) + 0.05, T2(76) - 0.1), size=2200)
    hero(76, 0, y, 1.0, strength=0.4)

    y = 170200                                                       # مؤمن إن البراند -> the shirt, a heart drawn round it
    sk(0, y, [I.G(S(77) + 0.05, 0.7, I.tee(0, 30, 600)), I.G(Wd(77, "مؤمن"), 0.6, [I.S(I.heart(0, -10, 380), I.RED, 16)])], size=2200)
    hero(77, 0, y, 1.0, rot=-0.4)
    y = 173400                                                       # يكسر كل العالم -> the globe cracks
    sk(0, y, I.globe(S(78) + 0.05, t_crack=Wd(78, "يكسر")), size=2300)
    film.cue("impact", Wd(78, "يكسر"), 0.5)
    film.cue("riser", T2(79) - 1.2, 0.45, dur=1.2)
    hero(78, 0, y, 0.95, strength=0.45, until=T2(79) - 0.5)

    y = 177000
    add(BigText("THE HEIST", 0, y + 500, 950, T2(79) + 0.05, rgb=GOLD, hit=0.8))
    film.cue("boom", T2(79) + 0.05, 0.55)
    hero(79, 0, y, 0.9, rot=0.3, strength=0.75, at=T2(79) - 0.05)
    sk(0, y + 2700, I.share_phone(S(80) + 0.05), size=2000, t_out=E(80) - 0.3)          # تشارك المقطع وتتابعنا -> share + follow on the phone
    hero(80, 0, y + 2700, 1.0)
    hero(81, 0, y + 1200, 0.75, until=E(81) - 2.2, strength=0.4, drift=(0, 0, 1.0))
    film.cam(dur, 0, y + 1300 + HERO_OFF / 0.4, 0.4, 0.0)            # final pull-back over THE HEIST
    film.focus(dur, 0, y + 1300, 6000, 0.15)
    return film
