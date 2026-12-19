"""Literal line drawings for 1218: every Arabic noun/action drawn as a clean chalk-and-gold sketch on the wall.

A Sketch is one drawing made of timed groups. Each group draws on stroke by stroke (like a hand drawing it),
starting on the spoken word that names it. Art is designed in a 1000 x 1000 unit box centred on (0, 0) and
scaled to `size` world px, so a size-2300 drawing at zoom 1 fills the top half of a 9:16 frame and clears
the two-line typography band (51-80% of frame height).

Group: G(t, dur, strokes, move=None, out=None)
  strokes: S(path, rgb, w) stroke · F(path, rgb, a) fill · T(text, x, y, size, rgb) caps text
  move(t) -> (dx, dy, rot_deg, scale, alpha) in unit coords, for things that walk, spin, burn or wobble.
"""
import math

import numpy as np
import skia

from engine import CREAM, RED, Item, clamp, draw_text, ease_out_cubic, paint, partial_path, ramp

INK = CREAM
GOLD = (229, 169, 59)
FIRE = (240, 118, 36)
FLAME = (255, 196, 70)
TEAL = (86, 160, 170)
DARKF = (24, 19, 15)
GREY = (150, 140, 128)
W0 = 15                                     # default line width in units


# ------------------------------------------------------------------ strokes and groups
class S:
    def __init__(self, path, rgb=INK, w=W0, glow=False):
        self.path, self.rgb, self.w, self.glow = path, rgb, w, glow
        pm = skia.PathMeasure(path, False); L = 0.0
        while True:
            L += pm.getLength()
            if not pm.nextContour():
                break
        self.L = max(L, 1.0)


class F:
    def __init__(self, path, rgb=DARKF, a=1.0):
        self.path, self.rgb, self.a = path, rgb, a


class T:
    def __init__(self, text, x, y, size, rgb=INK, align="center", font="cond"):
        self.text, self.x, self.y, self.size, self.rgb, self.align, self.font = text, x, y, size, rgb, align, font


class G:
    def __init__(self, t, dur, strokes, move=None, out=None):
        self.t, self.dur, self.strokes, self.move, self.out = t, dur, strokes, move, out
        self.total = sum(s.L for s in strokes if isinstance(s, S)) or 1.0


class Sketch(Item):
    z = 14

    def __init__(self, x, y, size, groups, rot=0.0, t_out=None, z=None, sfx=True, sound="pencil"):
        groups = [g for g in groups if g is not None]
        super().__init__(min(g.t for g in groups), t_out, z, sfx)
        self.x, self.y, self.size, self.groups, self.rot, self.sound = x, y, size, groups, rot, sound
        r = skia.Rect.MakeEmpty()
        for g in groups:
            for s in g.strokes:
                if isinstance(s, (S, F)):
                    b = s.path.computeTightBounds(); r.join(b)
                else:
                    r.join(skia.Rect.MakeXYWH(s.x - s.size * 3, s.y - s.size, s.size * 6, s.size * 1.2))
        self.ext = r                                    # unit-space extents (for the safe-zone check)

    def world_ext(self):
        k = self.size / 1000
        return (self.x + self.ext.left() * k, self.y + self.ext.top() * k, self.x + self.ext.right() * k, self.y + self.ext.bottom() * k)

    def bounds(self, res):
        r = self.size * 0.9 + 400
        return skia.Rect.MakeLTRB(self.x - r, self.y - r, self.x + r, self.y + r)

    def cues(self):
        if self.sound is None:
            return []
        return [(self.sound, g.t, 0.45, {"dur": round(max(0.3, min(g.dur, 1.2)), 2)}) for g in self.groups[:3] if g.dur >= 0.25]

    def draw(self, c, res, t):
        a0 = self.fade(t)
        if a0 <= 0:
            return
        k = self.size / 1000
        c.save(); c.translate(self.x, self.y); c.rotate(self.rot); c.scale(k, k)
        for g in self.groups:
            if t < g.t - 0.01:
                continue
            u = ease_out_cubic(ramp(t, g.t, g.dur)) if g.dur > 0 else 1.0
            ga = a0 * ramp(t, g.t, 0.1)
            if g.out is not None:
                ga *= 1 - ramp(t, g.out, 0.45)
            if ga <= 0:
                continue
            c.save()
            if g.move:
                dx, dy, rr, sc, ma = g.move(t)
                c.translate(dx, dy); c.rotate(rr); c.scale(sc, sc); ga *= ma
            done = 0.0
            for s in g.strokes:
                if isinstance(s, F):
                    c.drawPath(s.path, paint(s.rgb, s.a * ga * clamp(u * 1.6)))
                elif isinstance(s, T):
                    ta = ga * ramp(u, 0.35, 0.5) if g.dur > 0 else ga
                    c.save(); c.scale(1, 1)
                    draw_text(c, res, s.text, s.x + 6, s.y + 8, s.size, s.font, (0, 0, 0), ta * 0.45, 0.04, s.align)
                    draw_text(c, res, s.text, s.x, s.y, s.size, s.font, s.rgb, ta, 0.04, s.align)
                    c.restore()
                else:
                    p0, p1 = done / g.total, (done + s.L) / g.total
                    done += s.L
                    q = clamp((u - p0) / max(1e-6, p1 - p0))
                    if q <= 0:
                        continue
                    seg = partial_path(s.path, q)
                    c.drawPath(seg, paint((0, 0, 0), 0.42 * ga, stroke=s.w * 1.9, blur=s.w * 0.9))
                    if s.glow:
                        c.drawPath(seg, paint(s.rgb, 0.45 * ga, stroke=s.w * 2.6, blur=s.w * 2.2))
                    c.drawPath(seg, paint(s.rgb, 0.96 * ga, stroke=s.w))
            c.restore()
        c.restore()


# ------------------------------------------------------------------ path helpers
def pl(*pts, close=False):
    p = skia.Path(); p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    return p


def cv(a, b, c_, d):
    p = skia.Path(); p.moveTo(*a); p.cubicTo(*b, *c_, *d); return p


def qd(a, b, c_):
    p = skia.Path(); p.moveTo(*a); p.quadTo(*b, *c_); return p


def circ(x, y, r):
    p = skia.Path(); p.addCircle(x, y, r); return p


def ell(x, y, rx, ry):
    p = skia.Path(); p.addOval(skia.Rect.MakeLTRB(x - rx, y - ry, x + rx, y + ry)); return p


def arc(x, y, r, a0, sweep, ry=None):
    p = skia.Path(); p.addArc(skia.Rect.MakeLTRB(x - r, y - (ry or r), x + r, y + (ry or r)), a0, sweep); return p


def rect(x, y, w, h, r=0):
    p = skia.Path()
    rr = skia.Rect.MakeXYWH(x, y, w, h)
    if r:
        p.addRRect(skia.RRect.MakeRectXY(rr, r, r))
    else:
        p.addRect(rr)
    return p


def join(*paths):
    p = skia.Path()
    for q in paths:
        p.addPath(q)
    return p


def wave(x0, x1, y, amp, n, phase=0.0):
    p = skia.Path(); steps = int(n * 12)
    for i in range(steps + 1):
        x = x0 + (x1 - x0) * i / steps
        yy = y + amp * math.sin(2 * math.pi * n * i / steps + phase)
        (p.moveTo if i == 0 else p.lineTo)(x, yy)
    return p


def star(x, y, r, n=5, inner=0.45):
    pts = []
    for i in range(n * 2):
        rr = r if i % 2 == 0 else r * inner
        a = -math.pi / 2 + math.pi * i / n
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    return pl(*pts, close=True)


def heart(x, y, s):
    p = skia.Path(); p.moveTo(x, y + s * 0.9)
    p.cubicTo(x - s * 1.3, y + s * 0.1, x - s * 0.9, y - s * 0.9, x, y - s * 0.35)
    p.cubicTo(x + s * 0.9, y - s * 0.9, x + s * 1.3, y + s * 0.1, x, y + s * 0.9)
    return p


def check(x, y, s):
    return pl((x - s, y), (x - s * 0.3, y + s * 0.7), (x + s, y - s * 0.8))


def arrow(a, b, head=40):
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    h1 = (b[0] - head * math.cos(ang - 0.5), b[1] - head * math.sin(ang - 0.5))
    h2 = (b[0] - head * math.cos(ang + 0.5), b[1] - head * math.sin(ang + 0.5))
    return join(pl(a, b), pl(h1, b, h2))


# ------------------------------------------------------------------ the human figure
def person(x, y, h=420, pose="stand", face=1, w=None):
    """Chalk figure, feet at (x, y). face=1 looks right, -1 left. Returns [S, S...] parts."""
    r = h * 0.1; f = face
    hx, hy = x, y - h + r
    neck = (x, y - h + 2 * r + h * 0.02)
    hip = (x, y - h * 0.45)
    sh = (x, neck[1] + h * 0.06)
    lw = w or max(10, h * 0.035)
    legs = [pl(hip, (x - h * 0.08, y)), pl(hip, (x + h * 0.08, y))]
    arms = [pl(sh, (x - h * 0.16, sh[1] + h * 0.28)), pl(sh, (x + h * 0.16, sh[1] + h * 0.28))]
    torso = pl(neck, hip)
    if pose == "walk":
        legs = [pl(hip, (x - f * h * 0.04, y - h * 0.22), (x - f * h * 0.17, y)), pl(hip, (x + f * h * 0.16, y))]
        arms = [pl(sh, (x + f * h * 0.17, sh[1] + h * 0.24)), pl(sh, (x - f * h * 0.15, sh[1] + h * 0.25))]
    elif pose == "arms_up":
        arms = [pl(sh, (x - h * 0.13, sh[1] - h * 0.12), (x - h * 0.2, sh[1] - h * 0.3)),
                pl(sh, (x + h * 0.13, sh[1] - h * 0.12), (x + h * 0.2, sh[1] - h * 0.3))]
    elif pose == "sit":                                # sitting on a bench, head bowed, arms on knees
        hip = (x, y - h * 0.28)
        knee = (x + f * h * 0.24, y - h * 0.3)
        neck = (x + f * h * 0.08, y - h * 0.62)
        hx, hy = x + f * h * 0.19, y - h * 0.66
        torso = cv(neck, (x - f * h * 0.02, y - h * 0.5), (x - f * h * 0.02, y - h * 0.38), hip)
        legs = [pl(hip, knee, (knee[0] + f * h * 0.02, y)), pl((hip[0] + f * 10, hip[1] + 6), (knee[0] - f * 20, knee[1] + 18), (knee[0] - f * 14, y))]
        arms = [pl((neck[0] - f * h * 0.02, neck[1] + h * 0.05), (knee[0] - f * h * 0.04, knee[1] - h * 0.02), (knee[0] + f * h * 0.08, knee[1] + h * 0.06))]
    elif pose == "bow":                                # bowing, hand on chest
        hip = (x, y - h * 0.45)
        neck = (x + f * h * 0.26, y - h * 0.78)
        hx, hy = x + f * h * 0.36, y - h * 0.82
        torso = pl(neck, hip)
        sh = (x + f * h * 0.21, y - h * 0.72)
        arms = [pl(sh, (x + f * h * 0.13, y - h * 0.58), (x + f * h * 0.22, y - h * 0.66)), pl(sh, (x + f * h * 0.2, y - h * 0.47))]
    elif pose == "carry":                              # bent under a load held above the head
        hip = (x, y - h * 0.42)
        neck = (x + f * h * 0.1, y - h * 0.76)
        hx, hy = x + f * h * 0.17, y - h * 0.84
        torso = cv(neck, (x + f * h * 0.04, y - h * 0.62), (x, y - h * 0.5), hip)
        legs = [pl(hip, (x - f * h * 0.05, y - h * 0.2), (x - f * h * 0.14, y)), pl(hip, (x + f * h * 0.12, y - h * 0.22), (x + f * h * 0.14, y))]
        sh = (x + f * h * 0.08, y - h * 0.72)
        arms = [pl(sh, (x - f * h * 0.08, y - h * 0.9), (x - f * h * 0.06, y - h * 1.02)),
                pl(sh, (x + f * h * 0.2, y - h * 0.9), (x + f * h * 0.2, y - h * 1.02))]
    elif pose == "look_back":                          # walking away (face), head turned back
        legs = [pl(hip, (x + f * h * 0.15, y)), pl(hip, (x - f * h * 0.1, y))]
        arms = [pl(sh, (x + f * h * 0.15, sh[1] + h * 0.26)), pl(sh, (x - f * h * 0.12, sh[1] + h * 0.27))]
    elif pose == "talk":                               # one hand open, gesturing
        arms = [pl(sh, (x + f * h * 0.14, sh[1] + h * 0.14), (x + f * h * 0.27, sh[1] + h * 0.05)),
                pl(sh, (x - f * h * 0.12, sh[1] + h * 0.28))]
    elif pose == "phone":                              # hand at ear
        arms = [pl(sh, (x + f * h * 0.13, sh[1] + h * 0.15), (x + f * h * 0.1, hy + r * 0.2)),
                pl(sh, (x - f * h * 0.12, sh[1] + h * 0.28))]
    elif pose == "shake":                              # arm reaching forward for a handshake
        arms = [pl(sh, (x + f * h * 0.15, sh[1] + h * 0.17), (x + f * h * 0.3, sh[1] + h * 0.16)),
                pl(sh, (x - f * h * 0.1, sh[1] + h * 0.28))]
    elif pose == "climb":
        legs = [pl(hip, (x + f * h * 0.12, y - h * 0.2), (x + f * h * 0.1, y - h * 0.05)), pl(hip, (x - f * h * 0.1, y))]
        arms = [pl(sh, (x + f * h * 0.2, sh[1] - h * 0.1)), pl(sh, (x - f * h * 0.05, sh[1] + h * 0.27))]
    head = circ(hx, hy, r)
    if pose == "look_back":
        head = join(circ(hx, hy, r), pl((hx - f * r * 0.2, hy), (hx - f * r * 1.5, hy + r * 0.15)))   # nose points back
    out = [S(head, w=lw), S(torso, w=lw)] + [S(p, w=lw) for p in legs + arms]
    return out


def tee(x, y, s, rgb=INK, logo=True):
    """T-shirt outline centred at (x, y), width ~ s."""
    k = s / 400
    P = lambda a, b: (x + a * k, y + b * k)
    body = pl(P(-70, -170), P(-200, -120), P(-260, 0), P(-180, 40), P(-140, -20), P(-140, 190), P(140, 190), P(140, -20),
              P(180, 40), P(260, 0), P(200, -120), P(70, -170), close=False)
    collar = cv(P(70, -170), P(40, -110), P(-40, -110), P(-70, -170))
    out = [F(join(body, collar), DARKF, 0.85), S(body, rgb, W0 * 1.1), S(collar, rgb, W0 * 1.1)]
    if logo:
        out += [S(rect(x - 45 * k, y - 50 * k, 90 * k, 90 * k, 8 * k), GOLD, W0 * 0.9)]
    return out


# ------------------------------------------------------------------ the drawings (one per idea)
def prison(t_bars, t_out_walk):
    bars = [pl((-420, -380), (-420, 330)), pl((-30, -380), (-30, 330))]
    frame = [S(pl((-470, -400), (20, -400)), w=22), S(pl((-470, 330), (20, 330)), w=22)]
    inner = [S(pl((x, -400), (x, 330)), GREY, 14) for x in (-340, -260, -180, -100)]
    door = lambda t: (0, 0, 0, 1, 1)
    # the door: hinged at x=-30, swung open toward the viewer (drawn as a narrower panel)
    door_s = [S(pl((-30, -390), (190, -340), (190, 280), (-30, 320), close=True), INK, 16)] + \
             [S(pl((x, -390 + (x + 30) * 0.23), (x, 320 - (x + 30) * 0.18)), GREY, 12) for x in (30, 90, 150)]
    walk = lambda t: (min(1, max(0, (t - t_out_walk) / 1.4)) * 140, 0, 0, 1, 1)
    ground = S(pl((-490, 330), (490, 330)), GREY, 10)
    return [G(t_bars, 0.7, [ground] + frame + [S(b, w=20) for b in bars] + inner),
            G(t_bars + 0.45, 0.5, door_s),
            G(t_out_walk - 0.1, 0.5, person(300, 330, 470, "walk", 1), move=walk)]


def alone(t0, t_hand):
    bench = [S(pl((-380, 180), (260, 180)), w=20), S(pl((-340, 180), (-340, 330)), w=16), S(pl((220, 180), (220, 330)), w=16),
             S(pl((-480, 330), (480, 330)), GREY, 10)]
    fig = person(-40, 330, 560, "sit", 1)
    # the hand that is not there: a dashed hand hovering above his shoulder
    hand = skia.Path(); hand.moveTo(-250, -260); hand.cubicTo(-160, -300, -80, -280, 20, -240)
    fingers = join(hand, pl((20, -240), (60, -205)), pl((10, -255), (62, -232)), pl((-10, -270), (45, -262)))
    dash = skia.Paint()
    hs = S(fingers, GREY, 12)
    lamp = [S(pl((380, 330), (380, -320)), GREY, 12), S(arc(380, -300, 90, 180, 180), GREY, 12)]
    return [G(t0, 0.8, bench + lamp + fig), G(t_hand, 0.6, [hs], move=lambda t: (0, 6 * math.sin(t * 2.2), 0, 1, 0.55))]


def worse(t0, t_drop):
    axes = [S(pl((-430, -380), (-430, 300), (450, 300)), GREY, 12)]
    line = pl((-400, -300), (-260, -230), (-160, -260), (-40, -100), (60, -150), (170, 40), (280, 0), (420, 250))
    return [G(t0, 0.5, axes), G(t_drop, 0.9, [S(line, RED, 22), S(arrow((330, 120), (430, 262), 70), RED, 22)])]


def wallet(t0):
    body = rect(-380, -150, 760, 460, 40)
    flap = pl((-380, -150), (-300, -330), (300, -330), (380, -150))
    pocket = pl((-380, 10), (380, 10))
    clasp = circ(330, 80, 22)
    moth = join(ell(-80, -420, 36, 22), ell(-20, -420, 36, 22), pl((-50, -440), (-70, -480)), pl((-50, -440), (-30, -480)))
    flyout = lambda t: (40 * math.sin(t * 3), -60 * min(1, max(0, t - t0 - 0.9)), 0, 1, 1)
    return [G(t0, 0.7, [F(body), S(body, w=20), S(flap, w=18), S(pocket, GREY, 12), S(clasp, GOLD, 12)]),
            G(t0 + 0.8, 0.4, [S(moth, GREY, 10)], move=flyout)]


def bricks(t0, t_end):
    rows = 5; groups = []
    span = max(0.3, (t_end - t0) / rows)
    for r in range(rows):
        y = 300 - r * 130
        off = 0 if r % 2 == 0 else 90
        st = []
        for i in range(-3, 3):
            x = -360 + off + i * 0 + (i + 3) * 180 - 180
            if -460 <= x <= 300:
                st.append(S(rect(x, y - 115, 170, 115, 10), INK if r < rows - 1 else GOLD, 14))
        groups.append(G(t0 + r * span, span * 0.9, st))
    groups.insert(0, G(t0, 0.3, [S(pl((-490, 310), (490, 310)), GREY, 10)]))
    return groups


def magnifier(t0, t_find):
    sweep = lambda t: (-260 + 420 * clamp((t - t0) / max(0.4, t_find - t0)) + 30 * math.sin(t * 4), 40 * math.sin(t * 2.5), 0, 1, 1)
    glass = [S(circ(0, -60, 170), w=24), S(pl((120, 60), (300, 260)), w=40), S(arc(0, -60, 120, 200, 60), GREY, 10)]
    key = [S(circ(160, 260, 52), GOLD, 16, True), S(pl((210, 260), (420, 260), (420, 300)), GOLD, 16, True), S(pl((370, 260), (370, 295)), GOLD, 16, True)]
    marks = [S(pl((x, 300), (x + 40, 300)), GREY, 10) for x in (-460, -330, -180, 0)]
    return [G(t0, 0.3, marks), G(t_find - 0.05, 0.5, key), G(t0, 0.6, glass, move=sweep)]


def clock(t0, spin_until, fast=6.0, label=None):
    face = [F(circ(0, 0, 400)), S(circ(0, 0, 400), w=24)]
    ticks = [S(pl((330 * math.cos(a), 330 * math.sin(a)), (380 * math.cos(a), 380 * math.sin(a))), INK if i % 3 == 0 else GREY, 16 if i % 3 == 0 else 10)
             for i, a in enumerate([k * math.pi / 6 for k in range(12)])]
    spin = lambda rate: (lambda t: (0, 0, (min(t, spin_until) - t0) * rate * 360, 1, 1))
    out = [G(t0, 0.6, face + ticks),
           G(t0 + 0.3, 0.3, [S(pl((0, 0), (0, -220)), w=24)], move=spin(fast / 12)),
           G(t0 + 0.3, 0.3, [S(pl((0, 0), (0, -320)), GOLD, 14)], move=spin(fast)),
           G(t0 + 0.4, 0.1, [S(circ(0, 0, 18), GOLD, 14)])]
    if label:
        out.append(G(t0 + 0.4, 0.4, [T(label, 0, 520, 120, GOLD)]))
    return out


def desk(t0):
    table = [S(pl((-470, 120), (380, 120)), w=22), S(pl((-430, 120), (-430, 330)), w=16), S(pl((340, 120), (340, 330)), w=16)]
    laptop = [S(pl((-80, 115), (160, 115)), w=16), S(pl((-50, 112), (-10, -60), (190, -60), (150, 112)), w=16)]
    glow = [F(pl((-10, -50), (180, -50), (300, 115), (-120, 115), close=True), (120, 110, 90), 0.12)]
    fig = person(-260, 330, 520, "sit", 1)
    lampp = [S(pl((300, 115), (250, -60), (330, -170)), GREY, 14), S(pl((290, -200), (400, -140), (350, -100), close=True), GOLD, 14)]
    win = [S(rect(-450, -470, 300, 260, 6), GREY, 10), S(arc(-300, -340, 60, 120, 240), GOLD, 12)]   # night window with moon
    return [G(t0, 0.9, table + laptop + fig), G(t0 + 0.5, 0.6, glow + lampp + win)]


def river(t0, t_far):
    near = [S(cv((-490, 170), (-200, 130), (150, 200), (490, 150)), w=16), S(pl((-490, 330), (490, 330)), GREY, 8)]
    farb = [S(cv((-490, -170), (-150, -220), (200, -140), (490, -200)), w=16)]
    water = [S(wave(-470 + 40 * k, 430 - 30 * k, -110 + k * 60, 16, 3.5, k), TEAL, 13) for k in range(3)]
    fig = person(-330, 320, 210, "stand", 1)
    trees = []
    for tx in (90, 220, 360):
        trees += [S(pl((tx, -190), (tx, -290)), w=12), S(circ(tx, -340, 60), GOLD, 13)]
    sun = [S(circ(-120, -390, 70), GOLD, 13, True)]
    look = [S(pl((-200, 0), (60, -180)), GOLD, 8)]
    return [G(t0, 0.8, near + water + fig), G(t_far - 0.15, 0.7, farb + trees + sun)]


def calendar(t0, label="DAYS", rings=True):
    pg = rect(-360, -330, 720, 660, 30)
    top = rect(-360, -330, 720, 150, 30)
    st = [F(pg), S(pg, w=20), F(top, (110, 30, 24), 0.9), S(pl((-360, -180), (360, -180)), w=14)]
    if rings:
        st += [S(pl((x, -380), (x, -290)), GREY, 18) for x in (-200, 200)]
    st.append(T(label, 0, -220, 105, INK))
    return [G(t0, 0.5, st)]


def week(t0, times):
    out = [G(t0, 0.4, [S(rect(-470 + i * 134, -80, 124, 160, 12), GREY, 10) for i in range(7)] +
                       [T(str(i + 1), -408 + i * 134, -100, 60, GREY) for i in range(7)])]
    for i, tt in enumerate(times[:7]):
        out.append(G(tt, 0.25, [S(check(-408 + i * 134, 0, 44), GOLD, 16)]))
    return out


def storefront(t0, sign, t_crack=None, t_fall=None):
    wall = rect(-430, -250, 860, 580, 6)
    roof = pl((-470, -250), (470, -250))
    board = rect(-380, -420, 760, 150, 14)
    awning = join(pl((-430, -110), (430, -110)), *[qd((-430 + i * 107.5, -110), (-376 + i * 107.5, -40), (-322.5 + i * 107.5, -110)) for i in range(8)])
    door = rect(110, 20, 200, 310, 8)
    win = rect(-350, 0, 380, 220, 8)
    mega = join(pl((-290, 110), (-180, 60), (-180, 180), (-290, 130), close=True), rect(-320, 105, 30, 30))
    base = [F(wall), S(wall, w=20), S(roof, w=22), F(board, (60, 46, 34), 1), S(board, GOLD, 14), S(awning, GOLD, 13),
            S(door, w=14), S(circ(275, 180, 10), GOLD, 10), S(win, w=14), S(mega, GOLD, 12), S(pl((-490, 330), (490, 330)), GREY, 10),
            T(sign, 0, -310, 100, INK)]
    tilt = None
    if t_fall is not None:
        tilt = lambda t: (0, 60 * ease_out_cubic(ramp(t, t_fall, 1.6)), -5 * ease_out_cubic(ramp(t, t_fall, 1.6)), 1, 1)
    out = [G(t0, 0.9, base, move=tilt)]
    if t_crack is not None:
        cracks = [pl((-120, -250), (-80, -150), (-140, -60), (-90, 40), (-130, 120)), pl((300, -250), (260, -170), (320, -90)),
                  pl((-430, 80), (-330, 60), (-300, -20))]
        out.append(G(t_crack, 0.5, [S(p, RED, 14) for p in cracks], move=tilt))
        fall = lambda t: (0, 600 * max(0, t - t_crack - 0.3) ** 2 * 1.2, 40 * max(0, t - t_crack), 1, 1)
        out.append(G(t_crack + 0.3, 0.1, [S(rect(-160, -270, 70, 40, 6), INK, 10), S(rect(240, -270, 60, 36, 6), INK, 10),
                                          S(rect(20, -280, 50, 30, 6), INK, 10)], move=fall, out=t_crack + 1.2))
    return out


def walker(t0, label, frm=-380, to=0, h=520):
    mv = lambda t: (frm + (to - frm) * ease_out_cubic(ramp(t, t0, 1.1)), 0, 0, 1, 1)
    out = [G(t0, 0.4, person(0, 300, h, "walk", 1 if to > frm else -1), move=mv)]
    if label:
        out.append(G(t0 + 0.6, 0.4, [S(rect(-170, -400, 340, 120, 14), GOLD, 12), T(label, 0, -310, 90, GOLD)]))
    return out


def crowd(t0, t1, n=21, cols=7, t_leave=None):
    out = []
    for i in range(n):
        cx = -420 + (i % cols) * 140 + ((i // cols) % 2) * 50
        cy = -120 + (i // cols) * 210
        tt = t0 + (t1 - t0) * i / max(1, n - 1)
        out.append(G(tt, 0.3, person(cx, cy + 150, 170, "stand", 1, w=10), out=None if t_leave is None else t_leave[i]))
    return out


def handshake(t0, labels=None, t_lab=None):
    a = person(-170, 320, 560, "shake", 1); b = person(170, 320, 560, "shake", -1)
    clasp = [S(ell(0, -127, 40, 30), GOLD, 14, True)]
    out = [G(t0, 0.8, a + b), G(t0 + 0.6, 0.3, clasp)]
    if labels:
        out.append(G(t_lab or t0 + 0.6, 0.4, [T(labels[0], -230, -350, 90, GOLD), T(labels[1], 230, -350, 90, GOLD)]))
    return out


def pen_sign(t0):
    sig = cv((-300, 0), (-200, -120), (-120, 120), (-40, -20))
    sig.cubicTo(40, -140, 80, 100, 160, -30); sig.cubicTo(220, -110, 260, 40, 320, -10)
    pen = join(pl((330, -20), (470, -200), (500, -175), (360, 5), close=True))
    mv = lambda t: (-620 + 620 * ease_out_cubic(ramp(t, t0, 0.9)), 0, 0, 1, 1)
    return [G(t0, 0.9, [S(sig, INK, 12)]), G(t0, 0.3, [S(pen, GOLD, 12)], move=mv)]


def sunrise(t0):
    rise = lambda t: (0, 160 * (1 - ease_out_cubic(ramp(t, t0, 1.6))), 0, 1, 1)
    sun = [S(arc(0, 120, 230, 180, 180), GOLD, 22, True)] + \
          [S(pl((300 * math.cos(a), 120 - 300 * math.sin(a)), (400 * math.cos(a), 120 - 400 * math.sin(a))), GOLD, 14, True)
           for a in [math.pi * k / 8 for k in range(1, 8)]]
    hz = [S(pl((-490, 120), (490, 120)), w=18), S(wave(-420, 420, 200, 10, 4), GREY, 10), S(wave(-300, 300, 270, 8, 3), GREY, 10)]
    up = [S(arrow((-420, -80), (-200, -330), 50), INK, 16)]
    return [G(t0, 0.5, hz), G(t0 + 0.1, 0.9, sun, move=rise), G(t0 + 0.7, 0.5, up)]


def target(t0, t_hit):
    rings = [S(circ(0, 0, r), RED if i % 2 == 0 else INK, 18) for i, r in enumerate((380, 270, 160))] + [F(circ(0, 0, 60), RED, 0.95)]
    fly = lambda t: (520 * (1 - ease_out_cubic(ramp(t, t_hit - 0.35, 0.35))), -380 * (1 - ease_out_cubic(ramp(t, t_hit - 0.35, 0.35))), 0, 1, 1)
    arr = [S(pl((0, 0), (300, -220)), GOLD, 18), S(pl((240, -250), (330, -240), (300, -170)), GOLD, 16), S(pl((0, 0), (40, -45)), INK, 14)]
    return [G(t0, 0.6, rings), G(t_hit - 0.35, 0.1, arr, move=fly)]


def stairs(t0, t_top):
    st = pl((-460, 320), (-460, 200), (-300, 200), (-300, 80), (-140, 80), (-140, -40), (20, -40), (20, -160), (180, -160), (180, -280), (340, -280))
    flag = [S(pl((300, -280), (300, -480)), w=14), S(pl((300, -480), (440, -440), (300, -400)), GOLD, 14, True)]
    climb = lambda t: (480 * ease_out_cubic(ramp(t, t0 + 0.4, max(0.6, t_top - t0 - 0.4))), -360 * ease_out_cubic(ramp(t, t0 + 0.4, max(0.6, t_top - t0 - 0.4))), 0, 1, 1)
    return [G(t0, 0.6, [S(st, w=18)]), G(t0 + 0.3, 0.4, person(-380, 200, 300, "climb", 1, w=11), move=climb), G(t_top, 0.5, flag)]


def phone(t0, name=None, button="FOLLOW", extra=()):
    body = rect(-230, -440, 460, 880, 60)
    scr = rect(-195, -370, 390, 730, 20)
    st = [F(body, (18, 15, 12)), S(body, w=22), S(scr, GREY, 8), S(pl((-50, -405), (50, -405)), GREY, 10),
          S(circ(0, -220, 85), GOLD, 14), S(circ(0, -240, 32), GOLD, 10), S(arc(0, -175, 50, 200, 140), GOLD, 10)]
    if name:
        st.append(T(name, 0, -70, 62, INK))
    if button:
        st += [F(rect(-130, -20, 260, 80, 40), GOLD, 0.95), T(button, 0, 38, 56, (30, 22, 14))]
    st += [S(rect(-160 + i * 115, 110 + j * 115, 95, 95, 10), GREY, 8) for i in range(3) for j in range(2)]
    return [G(t0, 0.7, st)] + list(extra)


def rays(t0, x=0, y=-500, n=7, spread=70, length=380):
    st = [S(pl((x + 40 * math.sin(math.radians(a)), y), (x + length * math.sin(math.radians(a)), y - length * math.cos(math.radians(a)) * -1)), GOLD, 10, True)
          for a in np.linspace(-spread, spread, n)]
    return G(t0, 0.6, st, move=lambda t: (0, 0, 0, 1, 0.75 + 0.25 * math.sin(t * 3)))


def hearts(t0, pts):
    return [G(t0 + i * 0.15, 0.35, [S(heart(x, y, 40), RED, 12)], move=(lambda i: lambda t: (0, -40 * max(0, t - t0 - i * 0.15), 0, 1, 1))(i)) for i, (x, y) in enumerate(pts)]


def crossroads(t0, t_split, left="AGENCY", right="HIKMAT BANDER"):
    road = [S(pl((-60, 330), (-30, 40)), w=16), S(pl((60, 330), (30, 40)), w=16)]
    lft = [S(cv((-30, 40), (-60, -100), (-260, -180), (-470, -260)), w=16), S(cv((0, -20), (-60, -140), (-220, -230), (-420, -330)), w=12)]
    rgt = [S(cv((30, 40), (60, -100), (260, -180), (470, -260)), w=16), S(cv((0, -20), (60, -140), (220, -230), (420, -330)), w=12)]
    post = [S(pl((0, 60), (0, -420)), w=18),
            S(pl((-20, -400), (-320, -400), (-370, -360), (-320, -320), (-20, -320), close=True), w=13),
            S(pl((20, -300), (330, -300), (380, -260), (330, -220), (20, -220), close=True), GOLD, 13),
            T(left, -190, -340, 64, INK), T(right, 195, -240, 54, GOLD)]
    fig = person(-110, 330, 260, "stand", 1, w=10)
    return [G(t0, 0.6, road + fig), G(t_split, 0.8, lft + rgt), G(t_split + 0.4, 0.6, post)]


def scissors(t_cut):
    close = lambda t: ease_out_cubic(ramp(t, t_cut - 0.15, 0.2))
    blade1 = lambda t: (0, 0, -22 + 22 * close(t), 1, 1)
    blade2 = lambda t: (0, 0, 22 - 22 * close(t), 1, 1)
    b1 = [S(pl((0, 0), (380, -20), (0, 30)), w=16), S(circ(-120, 70, 60), GOLD, 14), S(pl((0, 0), (-80, 40)), w=14)]
    b2 = [S(pl((0, 0), (380, 20), (0, -30)), w=16), S(circ(-120, -70, 60), GOLD, 14), S(pl((0, 0), (-80, -40)), w=14)]
    return [G(t_cut - 0.7, 0.4, b1, move=blade1), G(t_cut - 0.7, 0.4, b2, move=blade2)]


def rope(t0, t_cut, span=900):
    left = lambda t: (-120 * ease_out_cubic(ramp(t, t_cut, 0.5)), 80 * ease_out_cubic(ramp(t, t_cut, 0.5)), 0, 1, 1)
    right = lambda t: (120 * ease_out_cubic(ramp(t, t_cut, 0.5)), 80 * ease_out_cubic(ramp(t, t_cut, 0.5)), 0, 1, 1)
    return [G(t0, 0.5, [S(qd((-span, 0), (-span / 2, 30), (-10, 0)), (196, 170, 120), 14)], move=left),
            G(t0, 0.5, [S(qd((10, 0), (span / 2, 30), (span, 0)), (196, 170, 120), 14)], move=right)]


def growth(t0):
    bars = [G(t0 + i * 0.2, 0.4, [S(rect(-330 + i * 170, 300 - hgt, 120, hgt, 8), GOLD if i == 3 else INK, 14)]) for i, hgt in enumerate((140, 250, 380, 560))]
    return [G(t0, 0.3, [S(pl((-420, 310), (420, 310)), GREY, 10)])] + bars + [G(t0 + 0.8, 0.4, [S(arrow((-380, 60), (300, -380), 60), GOLD, 16, True)])]


def apology(t0, t_more):
    me = person(-300, 320, 520, "bow", 1)
    them = person(140, 320, 430, "stand", -1, w=13) + person(300, 320, 450, "stand", -1, w=13) + person(450, 320, 410, "stand", -1, w=13)
    bub = join(rect(-420, -470, 330, 150, 60), pl((-300, -322), (-280, -270), (-230, -322)))
    return [G(t0, 0.8, me), G(t0 + 0.3, 0.8, [S(bub, GOLD, 13), T("SORRY", -255, -370, 78, GOLD)]), G(t_more, 0.8, them)]


def tear(t0):
    zig = pl(*[(-560 + i * 70, (-1) ** i * 45) for i in range(17)])
    return [G(t0, 0.35, [S(zig, (20, 16, 12), 42), S(zig, INK, 10)])]


def burden(t0, t1, labels=("COMMITMENTS", "RESPONSIBILITIES")):
    fig = person(0, 330, 520, "carry", 1)
    box1 = [F(rect(-200, -420, 420, 150, 10)), S(rect(-200, -420, 420, 150, 10), w=16), T(labels[0], 10, -325, 66, INK)]
    box2 = [F(rect(-240, -580, 480, 150, 10)), S(rect(-240, -580, 480, 150, 10), GOLD, 16), T(labels[1], 0, -485, 62, GOLD)]
    sag = lambda t: (0, 14 * ramp(t, t1, 0.4), 0, 1, 1)
    return [G(t0, 0.8, fig + [S(pl((-480, 330), (480, 330)), GREY, 10)], move=sag), G(t0 + 0.3, 0.4, box1, move=sag), G(t1, 0.4, box2)]


def candle(t0, t_light):
    stick = [F(rect(-70, -60, 140, 380, 10), (60, 50, 40)), S(rect(-70, -60, 140, 380, 10), w=16), S(pl((0, -60), (0, -110)), w=10),
             S(ell(0, 340, 230, 34), GREY, 12)]
    fl = skia.Path(); fl.moveTo(0, -330); fl.cubicTo(70, -230, 60, -140, 0, -110); fl.cubicTo(-60, -140, -70, -230, 0, -330)
    flick = lambda t: (4 * math.sin(t * 13), 0, 3 * math.sin(t * 7), 1 + 0.05 * math.sin(t * 11), 1)
    glow = [F(circ(0, -190, 330), (255, 190, 90), 0.08), F(circ(0, -190, 170), (255, 200, 110), 0.12)]
    raysg = [S(pl((240 * math.cos(a), -190 + 240 * math.sin(a)), (420 * math.cos(a), -190 + 420 * math.sin(a))), GOLD, 8, True)
             for a in [math.pi * k / 6 for k in range(12)]]
    return [G(t0, 0.7, stick), G(t_light, 0.25, glow + [S(fl, FLAME, 16, True), F(fl, (255, 220, 140), 0.6)], move=flick),
            G(t_light + 0.15, 0.7, raysg)]


def hourglass(t0, t1):
    frame = [S(pl((-260, -400), (260, -400)), w=24), S(pl((-260, 400), (260, 400)), w=24),
             S(join(pl((-210, -400), (-30, -20), (-210, 400)), pl((210, -400), (30, -20), (210, 400))), w=16)]
    def top_sand(t):
        k = 1 - clamp((t - t0) / max(0.5, t1 - t0))
        return k
    st = [G(t0, 0.6, frame)]
    # sand: drawn as two groups that scale (top shrinks, bottom grows)
    st.append(G(t0 + 0.3, 0.2, [F(pl((-160, -300), (160, -300), (0, -60), close=True), GOLD, 0.9)],
                move=lambda t: (0, -60 * (1 - top_sand(t)), 0, max(0.05, top_sand(t)), 1)))
    st.append(G(t0 + 0.3, 0.2, [F(pl((-180, 380), (180, 380), (0, 160), close=True), GOLD, 0.9)],
                move=lambda t: (0, 380 * (1 - max(0.1, 1 - top_sand(t))), 0, max(0.1, 1 - top_sand(t)), 1)))
    st.append(G(t0 + 0.4, 0.2, [S(pl((0, -40), (0, 360)), GOLD, 6)]))
    return st


def trophy(t0, caption="NOMINATED"):
    cup = pl((-220, -380), (220, -380), (200, -200), (120, -80), (40, -40), (40, 120), (150, 180), (-150, 180), (-40, 120), (-40, -40),
             (-120, -80), (-200, -200), close=True)
    handles = join(arc(-235, -280, 90, 90, 180), arc(235, -280, 90, -90, 180))
    base = rect(-200, 180, 400, 120, 10)
    st = [F(cup, (70, 52, 24)), S(cup, GOLD, 20, True), S(handles, GOLD, 16), F(base), S(base, w=16), S(star(0, -240, 75), INK, 12)]
    lau = [S(cv((-330, 260), (-450, 100), (-430, -150), (-330, -330)), GOLD, 12), S(cv((330, 260), (450, 100), (430, -150), (330, -330)), GOLD, 12)]
    lau += [S(ell(-400 + 25 * k * 0, -260 + k * 110, 40, 18), GOLD, 9) for k in range(5)]
    lau += [S(ell(400, -260 + k * 110, 40, 18), GOLD, 9) for k in range(5)]
    return [G(t0, 0.8, st), G(t0 + 0.4, 0.6, lau + [T(caption, 0, 410, 90, GOLD)])]


def stage(t0, t_city=None):
    floor = [S(pl((-480, 230), (480, 230)), w=20), S(pl((-420, 330), (420, 330)), GREY, 10), S(pl((-480, 230), (-420, 330)), GREY, 10), S(pl((480, 230), (420, 330)), GREY, 10)]
    curtains = [S(cv((-480, -440), (-360, -200), (-460, 0), (-400, 230)), (170, 40, 34), 22), S(cv((480, -440), (360, -200), (460, 0), (400, 230)), (170, 40, 34), 22),
                S(pl((-490, -440), (490, -440)), (170, 40, 34), 26)]
    spot = [F(pl((-60, -440), (60, -440), (230, 230), (-230, 230), close=True), (255, 220, 150), 0.10)]
    mic = [S(pl((0, 230), (0, -40)), w=12), S(pl((-70, 230), (70, 230)), w=12), S(ell(0, -80, 32, 48), GOLD, 12)]
    city = [S(pl((-340, -80), (-340, -260), (-260, -260), (-260, -160), (-200, -160), (-200, -320), (-120, -320), (-120, -120)), GREY, 9),
            S(pl((120, -120), (120, -300), (180, -360), (240, -300), (240, -180), (320, -180), (320, -80)), GREY, 9)]
    return [G(t0, 0.7, floor + curtains), G(t0 + 0.3, 0.6, spot + mic), G(t_city or t0 + 0.8, 0.7, city)]


def tickets(t0):
    out = []
    for i in range(3):
        rot = (-14, 0, 14)[i]
        tk = rect(-200, -110, 400, 220, 16)
        st = [F(tk, (70, 30, 26), 1), S(tk, GOLD, 14), S(pl((80, -110), (80, 110)), GOLD, 6), T(f"SHOW {i + 1}", -50, 25, 80, INK)]
        out.append(G(t0 + i * 0.25, 0.35, st, move=(lambda r, k: lambda t: (-330 + k * 330, -40 * (k == 1), r, 1, 1))(rot, i)))
    return out


def eye(t0):
    lid = join(qd((-330, 0), (0, -260), (330, 0)), qd((-330, 0), (0, 260), (330, 0)))
    return [G(t0, 0.6, [S(lid, w=20), S(circ(0, 0, 105), GOLD, 18, True), F(circ(0, 0, 50), INK, 0.95)])]


def heads(t0, n=17):
    out = []
    for i in range(n):
        x = -470 + i * 59; y = 300 - (i % 3) * 22
        out.append(G(t0 + i * 0.04, 0.25, [S(circ(x, y - 70, 26), INK, 9), S(arc(x, y, 48, 180, 180), INK, 9)]))
    return out


def binoculars(t0):
    st = [S(circ(-150, 120, 120), w=22), S(circ(150, 120, 120), w=22), S(rect(-230, -160, 150, 220, 30), w=18), S(rect(80, -160, 150, 220, 30), w=18),
          S(pl((-80, -60), (80, -60)), w=16), S(circ(-150, 120, 60), GOLD, 10), S(circ(150, 120, 60), GOLD, 10)]
    sight = [S(pl((-150, -180), (-300, -460)), GOLD, 7), S(pl((150, -180), (300, -460)), GOLD, 7)]
    return [G(t0, 0.7, st), G(t0 + 0.5, 0.4, sight)]


def tag(t0, text="BRAND"):
    tg = pl((-300, -150), (220, -150), (380, 0), (220, 150), (-300, 150), close=True)
    st = [F(tg, (60, 46, 34)), S(tg, GOLD, 18), S(circ(240, 0, 30), INK, 12), S(cv((270, 0), (360, -120), (430, -40), (470, -180)), INK, 9),
          T(text, -50, 40, 120, INK)]
    return [G(t0, 0.6, st, move=lambda t: (0, 0, 4 * math.sin(t * 1.8), 1, 1))]


def gut(t0, t_check):
    fig = person(-200, 330, 560, "stand", 1)
    bub = [S(ell(150, -290, 230, 160), w=14), S(circ(-30, -110, 22), w=10), S(circ(-80, -60, 14), w=8)]
    return [G(t0, 0.7, fig + bub), G(t0 + 0.4, 0.4, [S(heart(150, -300, 85), RED, 16)]), G(t_check, 0.3, [S(check(330, -380, 70), GOLD, 22, True)])]


def phonecall(t0):
    hs = skia.Path(); hs.moveTo(-180, -140); hs.cubicTo(-260, -40, -200, 120, -60, 200); hs.lineTo(10, 140); hs.lineTo(-60, 60)
    hs.lineTo(-110, 90); hs.cubicTo(-150, 40, -160, -20, -140, -60); hs.lineTo(-90, -90); hs.lineTo(-120, -190); hs.close()
    waves = [S(arc(-60, -50, r, -80, 70), GOLD, 12, True) for r in (130, 200, 270)]
    return [G(t0, 0.5, [S(hs, w=18)]), G(t0 + 0.3, 0.6, waves, move=lambda t: (0, 0, 0, 1, 0.6 + 0.4 * math.sin(t * 8)))]


def globe(t0, t_burst=None, t_crack=None):
    gl = [F(circ(0, 0, 360)), S(circ(0, 0, 360), w=22), S(ell(0, 0, 150, 360), GREY, 10), S(ell(0, 0, 280, 360), GREY, 9),
          S(pl((-360, 0), (360, 0)), GREY, 10), S(ell(0, -180, 310, 40), GREY, 8), S(ell(0, 180, 310, 40), GREY, 8)]
    me = [F(circ(70, -60, 26), GOLD, 1)]
    out = [G(t0, 0.7, gl + me)]
    if t_burst is not None:
        tips = [(-470, -300), (-470, 250), (470, -320), (470, 260), (0, -470), (-260, 460), (300, 460)]
        out.append(G(t_burst, 0.7, [S(arrow((70, -60), tp, 46), GOLD, 13, True) for tp in tips]))
    if t_crack is not None:
        cr = [pl((-40, -360), (20, -200), (-60, -60), (40, 60), (-20, 200), (30, 360)), pl((20, -200), (200, -150), (300, -230)),
              pl((-60, -60), (-240, -20), (-330, 80)), pl((40, 60), (230, 140))]
        out.append(G(t_crack, 0.35, [S(p, (20, 16, 12), 30) for p in cr] + [S(p, GOLD, 9, True) for p in cr]))
    return out


def wearers(t0, step=0.25):
    out = []
    for i, x in enumerate((-330, 0, 330)):
        h = (500, 560, 520)[i]
        body = person(x, 330, h, "stand", 1, w=13)
        top = 330 - h * 0.78
        shirt = pl((x - h * 0.13, top), (x + h * 0.13, top), (x + h * 0.11, top + h * 0.36), (x - h * 0.11, top + h * 0.36), close=True)
        out.append(G(t0 + i * step, 0.6, body + [F(shirt, DARKF, 1), S(shirt, INK, 13), S(rect(x - 20, top + h * 0.08, 40, 40, 4), GOLD, 9)]))
    return out


def mountain(t0, t_flag):
    m = pl((-490, 330), (-180, -150), (-60, -30), (90, -380), (490, 330))
    snow = pl((30, -280), (90, -380), (150, -280), (110, -300), (90, -270), (60, -300), close=True)
    climb = lambda t: (180 * ease_out_cubic(ramp(t, t0 + 0.5, max(0.8, t_flag - t0 - 0.5))), -360 * ease_out_cubic(ramp(t, t0 + 0.5, max(0.8, t_flag - t0 - 0.5))), 0, 1, 1)
    return [G(t0, 0.8, [S(m, w=20), S(snow, INK, 12), S(pl((-180, -150), (-140, 60), (-220, 200)), GREY, 9)]),
            G(t0 + 0.4, 0.3, person(-100, 200, 220, "climb", 1, w=10), move=climb),
            G(t_flag, 0.5, [S(pl((90, -380), (90, -520)), w=12), S(pl((90, -520), (200, -490), (90, -460)), RED, 12)])]


def lightbulb(t0, t_on):
    bulb = skia.Path(); bulb.moveTo(-90, 120); bulb.cubicTo(-90, 20, -230, -40, -230, -200); bulb.cubicTo(-230, -330, -120, -420, 0, -420)
    bulb.cubicTo(120, -420, 230, -330, 230, -200); bulb.cubicTo(230, -40, 90, 20, 90, 120); bulb.close()
    base = [S(pl((-90, 160), (90, 160)), w=16), S(pl((-80, 210), (80, 210)), w=16), S(pl((-50, 260), (50, 260)), w=16)]
    fil = cv((-60, 110), (-40, -100), (40, -100), (60, 110))
    raysb = [S(pl((300 * math.cos(a), -200 + 300 * math.sin(a)), (420 * math.cos(a), -200 + 420 * math.sin(a))), GOLD, 12, True)
             for a in [-math.pi * k / 8 for k in range(0, 9)]]
    return [G(t0, 0.7, [S(bulb, w=18)] + base + [S(fil, GREY, 10)]),
            G(t_on, 0.3, [F(bulb, (255, 210, 120), 0.18), S(fil, FLAME, 12, True)]), G(t_on + 0.1, 0.5, raysb)]


def ships(t0, t_fire):
    sea = [S(wave(-490, 490, 230 + k * 55, 14, 5 + k, k), TEAL, 12) for k in range(3)]
    island = [S(cv((140, 220), (220, 120), (420, 110), (490, 200)), w=18), S(cv((330, 140), (320, 0), (300, -100), (330, -200)), w=14),
              S(qd((330, -200), (250, -230), (200, -170)), GOLD, 12), S(qd((330, -200), (420, -240), (470, -170)), GOLD, 12),
              S(qd((330, -200), (300, -280), (240, -290)), GOLD, 12), S(qd((330, -200), (380, -290), (450, -280)), GOLD, 12)]

    def ship(x, y, s):
        hull = pl((x - 170 * s, y - 40 * s), (x + 170 * s, y - 40 * s), (x + 120 * s, y + 40 * s), (x - 120 * s, y + 40 * s), close=True)
        mast = pl((x, y - 40 * s), (x, y - 330 * s))
        sail = pl((x + 8 * s, y - 310 * s), (x + 150 * s, y - 90 * s), (x + 8 * s, y - 80 * s), close=True)
        sail2 = pl((x - 8 * s, y - 280 * s), (x - 130 * s, y - 90 * s), (x - 8 * s, y - 80 * s), close=True)
        return [F(hull), S(hull, w=16), S(mast, w=14), F(sail, DARKF), S(sail, w=13), F(sail2, DARKF), S(sail2, w=13)]

    fleet = ship(-300, 200, 1.0) + ship(-20, 190, 0.85)

    def flames(x, y, s, ph):
        out = []
        for j, (dx, hh) in enumerate(((-60, 250), (0, 340), (60, 230), (-120, 150), (120, 170))):
            p = skia.Path(); bx = x + dx * s; by = y
            p.moveTo(bx - 40 * s, by); p.cubicTo(bx - 50 * s, by - hh * 0.5 * s, bx + 10 * s, by - hh * 0.7 * s, bx, by - hh * s)
            p.cubicTo(bx + 30 * s, by - hh * 0.6 * s, bx + 50 * s, by - hh * 0.4 * s, bx + 40 * s, by)
            out += [F(p, FIRE, 0.75), S(p, FLAME, 9, True)]
        return out
    fl = flames(-300, 150, 0.5, 0) + flames(-20, 148, 0.42, 1) + flames(-250, -60, 0.32, 2) + flames(10, -50, 0.26, 3)
    flick = lambda t: (5 * math.sin(t * 17), 4 * math.sin(t * 11), 1.5 * math.sin(t * 9), 1 + 0.06 * math.sin(t * 13), 1)
    smoke = [S(cv((-300 + dx, -150), (-340 + dx, -280), (-240 + dx, -360), (-280 + dx, -470)), GREY, 12) for dx in (0, 280)]
    rise = lambda t: (0, -30 * max(0, t - t_fire), 0, 1, 0.8)
    return [G(t0, 0.8, sea + fleet), G(t0 + 0.4, 0.6, island), G(t_fire, 0.35, fl, move=flick), G(t_fire + 0.4, 0.8, smoke, move=rise)]


def look_back(t0):
    shore = [S(cv((-490, 300), (-100, 260), (200, 320), (490, 280)), w=16)]
    sea = [S(wave(-490, 40, 120 + k * 50, 10, 3, k), TEAL, 10) for k in range(2)]
    far = [S(pl((-430, 60), (-330, 60)), GREY, 10), F(pl((-400, 55), (-360, 55), (-380, 0), close=True), FIRE, 0.8),
           S(cv((-380, 0), (-400, -60), (-350, -100), (-370, -160)), GREY, 9)]
    fig = person(250, 300, 560, "look_back", 1)
    return [G(t0, 0.7, shore + sea + far + fig)]


def victory(t0):
    pod = [F(rect(-200, 130, 400, 200, 8)), S(rect(-200, 130, 400, 200, 8), GOLD, 18), T("1", 0, 280, 130, GOLD)]
    fig = person(0, 130, 520, "arms_up", 1)
    conf = [S(pl((x, y), (x + 20, y + 30)), (GOLD, INK, RED)[i % 3], 10) for i, (x, y) in enumerate(((-360, -350), (-250, -460), (260, -420), (380, -300), (-420, -180), (420, -150), (150, -500), (-150, -520)))]
    return [G(t0, 0.7, pod + fig), G(t0 + 0.5, 0.4, conf)]


def briefcase(t0):
    body = rect(-330, -170, 660, 420, 30)
    st = [F(body, (70, 50, 32)), S(body, w=20), S(rect(-120, -260, 240, 90, 24), w=16), S(pl((-330, 0), (330, 0)), GREY, 10), F(rect(-40, -25, 80, 50, 8), GOLD, 1)]
    return [G(t0, 0.6, st), G(t0 + 0.4, 0.3, [S(check(390, -260, 60), GOLD, 18, True)])]


def shop_open(t0):
    wall = rect(-380, -180, 760, 500, 6)
    awning = join(pl((-420, -180), (420, -180)), *[qd((-420 + i * 105, -180), (-367.5 + i * 105, -100), (-315 + i * 105, -180)) for i in range(8)])
    sign = [S(rect(-120, -40, 240, 110, 12), GOLD, 12), T("OPEN", 0, 45, 90, GOLD)]
    ribbon = [S(pl((-380, 160), (380, 160)), RED, 18)]
    return [G(t0, 0.7, [F(wall), S(wall, w=18), S(awning, w=14), S(rect(-300, 110, 180, 210, 8), w=12), S(rect(120, 110, 180, 210, 8), w=12)] + sign),
            G(t0 + 0.5, 0.4, ribbon)]


def talk(t0):
    a = person(-230, 330, 560, "talk", 1)
    b = person(250, 330, 600, "stand", -1)
    b += [S(pl((250 - 60, 330 - 600 + 120), (250 + 60, 330 - 600 + 120)), GREY, 10)]          # the father's agal line
    bub = [S(join(rect(-400, -560, 300, 130, 55), pl((-300, -432), (-280, -380), (-240, -432))), w=12), T("...", -250, -470, 80, INK)]
    ring = [S(circ(20, -380, 52), GOLD, 14, True), S(star(20, -445, 24, 4, 0.4), INK, 8)]
    return [G(t0, 0.8, a + b), G(t0 + 0.4, 0.4, bub), G(t0 + 0.7, 0.4, ring)]


def tower(t0, t_wob):
    blocks = []
    for i in range(6):
        w_ = 300 - i * 18
        blocks.append(S(rect(-w_ / 2 + (i % 2) * 22 - 11, 300 - (i + 1) * 115, w_, 110, 8), GOLD if i == 5 else INK, 15))
    wob = lambda t: (0, 0, (0 if t < t_wob else 6 * math.sin((t - t_wob) * 5.5) * math.exp(-(t - t_wob) * 0.15)), 1, 1)
    return [G(t0, 0.3, [S(pl((-300, 310), (300, 310)), GREY, 10)]), G(t0, 0.8, blocks, move=wob)]


def footprints(t0, t1, n=8):
    out = []
    for i in range(n):
        side = -1 if i % 2 == 0 else 1
        x = side * 70; y = 330 - i * 95
        fp = join(ell(x, y, 32, 46), circ(x - 12, y - 66, 10), circ(x + 4, y - 72, 10), circ(x + 20, y - 64, 9))
        out.append(G(t0 + (t1 - t0) * i / n, 0.2, [F(fp, INK, 0.9)]))
    return out


def door_light(t0, t_open):
    frame = [S(rect(-200, -420, 400, 750, 8), w=20), S(pl((-480, 330), (480, 330)), GREY, 10)]
    light = [F(pl((-190, -410), (190, -410), (190, 330), (480, 330), (-480, 330), (-190, 330), close=True), (255, 215, 140), 0.10),
             F(rect(-190, -410, 380, 740), (255, 220, 150), 0.32)]
    rays_ = [S(pl((x, 330), (x * 2.4, 330)), GOLD, 8, True) for x in (-150, -60, 60, 150)]
    leaf = lambda t: (0, 0, 0, 1, 1)
    dleaf = [F(pl((-190, -410), (-30, -370), (-30, 300), (-190, 330), close=True), (50, 38, 28), 1), S(pl((-190, -410), (-30, -370), (-30, 300), (-190, 330), close=True), w=14)]
    closed = [F(rect(-190, -410, 380, 740), (50, 38, 28), 1), S(circ(130, -40, 16), GOLD, 10)]
    return [G(t0, 0.5, frame), G(t0 + 0.2, 0.3, closed, out=t_open - 0.2), G(t_open, 0.4, light + rays_), G(t_open, 0.2, dleaf)]


def share_phone(t0):
    share = [S(circ(330, -250, 40), GOLD, 12), S(circ(450, -340, 34), GOLD, 12), S(circ(450, -160, 34), GOLD, 12),
             S(pl((365, -270), (418, -320)), GOLD, 10), S(pl((365, -230), (418, -180)), GOLD, 10)]
    return phone(t0, name="HIKMAT BANDER", button="FOLLOW", extra=[G(t0 + 0.5, 0.5, share)])
