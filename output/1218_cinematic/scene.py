"""1218 · 00:00-00:15 documentary inserts (cinematic-film skill, 'wall' look, 9:16).

The edit shows Bander's A-roll everywhere except two windows where the film cuts to the board:
  B4 07.60-09.02  "من لما انخرجت / من السجن"  -> his own frame drops onto the wall as an evidence print
  B7 14.10-15.82  "إني رجعت / للصفر المادي"   -> pull back off his print to a ledger; a "0" stamp lands on «للصفر»
Nothing here invents a record: the prints are his own footage, the ledger is a labelled recreation with grey
rows only, and the only mark on it is the "0" he says out loud. Arabic two-line text is composited afterwards
(Pillow + raqm), because Skia does not shape Arabic.
"""
from engine import Film, Print, Stamp, OpenLedger, PenMark

RED = (176, 30, 26)


def build_film(doc):
    L, E = doc.L, doc.E
    film = Film(doc.duration, fps=30, look="wall")
    film.fade_in = film.fade_out = 0.0

    # cluster 1: the past (B4)
    film.add(Print("HOOK", -2500, -2900, 1700, rot=-7, t_in=0.0))
    film.add(Print("WIDE", 2600, 2700, 1900, rot=5, t_in=0.0))
    prison = film.add(Print("PRISON", 0, 0, 2500, rot=-2.5, t_in=L(4) - 0.05))
    film.shake(8.48, 16, 0.35)                                        # the boom on «السجن»
    film.add(PenMark("underline", 0, 1480, 1700, 60, t_in=8.42, dur=0.35, width=30, rgb=RED))

    # cluster 2: zero (B7), off to the right, travelled to while the A-roll is on screen
    X = 9000
    film.add(Print("ZERO", X, -700, 2300, rot=2, t_in=0.0))
    film.add(OpenLedger(X, 2500, 4400, rot=-1.5, t_in=0.0, entry=""))
    film.add(Stamp("0", X + 1150, 2450, size=1400, rot=-9, t_in=14.86))
    film.shake(14.92, 14, 0.3)

    # camera: B4 slow push on the print (100 -> 112%), hidden travel, B7 pull-back (130 -> 60%) then anchor hold
    film.shot(0.0, 0, 700, 1.05)
    film.shot(L(4), 0, 700, 1.05)
    film.shot(E(4), 0, 520, 1.18)
    film.shot(L(7), X, -100, 1.30)
    film.shot(14.86, X, 2700, 0.62)
    film.shot(E(7), X, 2950, 0.58)
    film.shot(doc.duration, X, 2950, 0.58)
    return film
