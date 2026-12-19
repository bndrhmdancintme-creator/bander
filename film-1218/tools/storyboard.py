"""Write out/storyboard.md: the full-video documentary storyboard & beat sheet, from beats.json.
usage: python3 tools/storyboard.py"""
import json, pathlib

P = pathlib.Path(__file__).resolve().parents[1]

# scene-id -> (emotion, cinematic-film shot, board hero / visual source)
SC = {
    "file": ("Intrigue", "Cold open wide 0.5x -> push-in 1.05x on hero", "Ledger 'THE FILE' slams down (code-drawn)"),
    "warning": ("Provocation", "Push-in 1.25x, roll lean", "Stamp 'DO NOT APPLY' slams on the file, camera shake"),
    "name": ("Identity", "Tilt down to new hero, hold", "BigText 'BANDER' types on over a gold marker bar"),
    "prison": ("Weight", "Whip down to Tension cluster, land 1.0x", "Chalk tally marks (16) + red strike + Stamp 'RELEASED'"),
    "alone": ("Loneliness", "Slow creep-in 1.45x on empty cork, spotlight 85%", "Negative space: nothing on the wall (deliberate)"),
    "worse": ("Dread", "Push to hero 1.05x", "Ledger 'ACCOUNTS' slams down on 'أسوأ'"),
    "zero": ("Shock", "Wide 0.62x holds, snap-in 0.95x on gold word", "BigText '0' + impact, red pen ellipse"),
    "rebuild": ("Resolve", "Land 1.0x", "Card 'REBUILD / EVERYTHING, FROM ZERO'"),
    "search": ("Searching", "Follow the red string as it draws", "StringLine pulls camera to the next cluster"),
    "hours": ("Grind", "Land 1.0x, drift", "Counter rolls to '12 HRS' landing on spoken 12 + clock ticks"),
    "tally": ("Endurance", "Track along tally 0.9x", "24 chalk tally marks tick on (days)"),
    "river": ("Hope", "Land 0.85x", "Teal river banks, XMarkers HERE -> THE OTHER SIDE, gold route crosses"),
    "day90": ("Anticipation", "Push-in 0.95x", "Counter 90 DAYS + heartbeat x3 + riser"),
    "agency": ("Turn", "Whip to Turn cluster", "Card 'MARKETING AGENCY / OPENED ON DAY 90'"),
    "client1": ("Surprise", "Land left 0.95x", "Card 'CLIENT 01'"),
    "client2": ("Momentum", "Pan right 0.95x", "Card 'CLIENT 02'"),
    "clients": ("Growth", "Pull back 0.62x", "Gold DotField: clients multiply"),
    "toContract": ("Build", "Follow red string down", "StringLine to the contract"),
    "contract": ("Peak", "Land 0.8x", "PaperDoc 'PARTNERSHIP AGREEMENT (RECREATION)' + gold Stamp 'SIGNED'"),
    "rise": ("Relief", "Pull back 0.5x, wide spotlight", "Gold rising route across the cluster"),
    "goal": ("Ambition", "Slow push across three beats", "Card 'THE PLAN' 1-2-3, underline on 'help people'"),
    "backAgency": ("Unease", "Whip back up to the agency card", "Same agency card (time keeps moving, place revisited)"),
    "collapse": ("Collapse", "Push 0.95x", "Red Stamp 'COLLAPSING'"),
    "losing": ("Loss", "Pull back 0.6x", "Client cards fade off one by one, dots vanish"),
    "losing2": ("Loss", "Wide hold 0.55x", "Empty slots where clients were"),
    "account": ("Rebirth", "Whip to new cluster, land 1.0x", "Dark card 'HIKMAT BANDER / A NEW ACCOUNT' with gold accent"),
    "account2": ("Gratitude", "Push 1.1x", "Gold underline draws on the gold word"),
    "k10": ("Proof", "Land 0.9x", "Counter rolls to 10,000 'FOLLOWERS · ONE WEEK' + dots"),
    "fork": ("Dilemma", "Pull back 0.62x", "'?' + two routes split: white (agency) / gold (account)"),
    "forkAgency": ("Memory", "Land left 0.95x", "Card 'THE AGENCY / GROW IT FIRST'"),
    "forkAccount": ("Realisation", "Pan right 0.95x", "Dark card 'HIKMAT BANDER / THEN THIS'"),
    "forkAccount2": ("Conviction", "Push 1.1x", "Gold ellipse circles the account card"),
    "cut": ("Sacrifice", "Pull back 0.6x", "Red strike slashes the agency card on 'أقطع'"),
    "focus": ("Focus", "Tight 1.35x, spotlight 85%", "Only the account card stays lit"),
    "apology": ("Humility", "Land 0.85x", "OpenLedger, handwritten 'apologized to every client'"),
    "apology2": ("Humility", "Drift 0.95x", "Same ledger"),
    "toCancel": ("Tension", "Whip back to the contract", "The signed contract again"),
    "cancel": ("Sacrifice (climax)", "Push 0.95x + shake", "Red Stamp 'CANCELLED' over 'SIGNED' + boom on 'عقد'"),
    "weight": ("Pressure", "Land 0.75x", "Ledger 'COMMITMENTS' slams"),
    "weight2": ("Pressure", "Drift 0.7x", "Ledger 'RESPONSIBILITIES' slams"),
    "dark": ("Doubt / stillness", "Creep-in 1.5x into near-darkness (93% dim)", "Empty wall, drone bed drops to silence"),
    "faith": ("Faith (hold)", "Light blooms 300 -> 2600 px on the gold word, hold", "Gold line of light draws across, single marker"),
    "alltime": ("Devotion", "Land 0.85x", "Chalk tallies + clock ticks"),
    "months8": ("Proof", "Whip to Proof cluster", "Counter 8 MONTHS"),
    "award": ("Pride", "Land 1.0x", "Dark card 'NOMINATED / BEST CONTENT CREATOR IN THE WORLD'"),
    "tour": ("Joy", "Land left 0.95x", "Card 'FIRST TOUR / ROUND ONE · DONE'"),
    "views": ("Scale", "Pull 0.7x then push to counter", "BigText '3 SHOWS' + Counter 12,000,000 VIEWS"),
    "k170": ("Scale", "Land 0.95x", "Counter rolls to 170,000 FOLLOWERS, lands on the gold line"),
    "million": ("Vision", "Land 0.85x", "BigText '1,000,000'"),
    "million2": ("Vision", "Drift 0.8x", "Card 'THEN: A BRAND' on 'براند'"),
    "doubt": ("Intuition", "Push 1.15x, spotlight 75%", "The 1,000,000 under the light"),
    "strike": ("Defiance", "Land 0.9x", "Red strike through 1,000,000 on 'يوصل'"),
    "toFares": ("Connection", "Follow red string", "StringLine to the partners"),
    "fares": ("Partnership", "Land 0.7x", "Cards 'FARES' + 'BANDER' tied by string"),
    "brand": ("Birth", "Land 0.95x", "Dark card 'CLOTHING BRAND / DAY ONE'"),
    "world": ("Ambition", "Pull back 0.55x", "Four gold routes radiate + gold DotField (the world)"),
    "pieces": ("Pride", "Land 0.95x", "Card 'THE PIECES / IF YOU SEE THEM, IT WAS US'"),
    "pieces2": ("Pride", "Push 1.05x", "Same card"),
    "challenge": ("Pressure", "Land 0.95x, spotlight 70%", "BigText 'DEADLINE' + clock ticks"),
    "challenge2": ("Pressure", "Drift 0.8x", "Clock keeps ticking"),
    "days7": ("Audacity", "Push 0.9x", "Counter 7 DAYS + seven chalk marks"),
    "lesson": ("Wisdom", "Whip to Lesson cluster", "BigText 'THE LESSON' on gold bar"),
    "ships": ("Climax of the lesson", "Land 0.95x", "'BURN THE SHIPS' types on (red block), impact on 'تحرق', ember dots"),
    "noBack": ("No retreat", "Land 1.0x", "Arrow pointing back, slashed red on 'وتنسحب'"),
    "win": ("Victory", "Land 1.0x", "Gold Stamp 'WIN' on 'يفوزوا'"),
    "win2": ("Faith", "Push 1.15x", "Same stamp"),
    "clock": ("Urgency", "Land 1.0x", "Dark card 'THE BEST TIME TO MOVE' + clock"),
    "job": ("Possibility", "Step down 1.0x", "Card 'THE NEXT JOB'"),
    "project": ("Possibility", "Step down 1.0x", "Card 'THE PROJECT'"),
    "talk": ("Possibility (smile)", "Step down 1.0x", "Card 'THE CONVERSATION'"),
    "unstable": ("Instability", "Pull back 0.5x + two shakes", "The whole stack trembles"),
    "now": ("Realisation", "Snap to NOW 0.95x", "BigText 'NOW' on gold bar + impact"),
    "move": ("Momentum", "Follow gold route down", "Route draws forward"),
    "change": ("Transformation", "Pull back 0.6x", "Cream DotField bursts open"),
    "believe": ("Belief", "Land 0.95x", "Dark card 'THE BRAND / BUILT TO BREAK THE WORLD'"),
    "believe2": ("Build", "Pull back 0.6x, riser", "Gold DotField fills the wall"),
    "heist": ("Reveal (hold)", "Hold on brand, whip to the name on the gold word", "BigText 'THE HEIST' in gold + boom + drone"),
    "cta": ("Invitation", "Land 1.0x", "Card 'SHARE · FOLLOW'"),
    "end": ("Resolution (hold)", "Final pull-back to 0.4x, composed, fade", "THE HEIST + CTA on the wall, drone fades out"),
}
TYPE = {
    "H": ("Hook/Cut", "L1 slide-up 0.25s + scale 96->100% (ease-out cubic); L-brackets grow 0.2s, fade by 1.05s", "Sub-Bass Boom on line 1"),
    "T": ("Twist/Key", "L1 slide-up; L2 scale-pop 85->100% (ease-out-back 1.8) + RTL mask reveal; gold glint + horizontal lens light sweep 0.7s", "Heavy Whoosh peaking on line 2"),
    "B": ("Tension/Build", "Slide-up + micro-zoom 100->102% across the beat", "Soft riser landing on line 2"),
    "C": ("Climax/Hold", "Slide-up then anchor hold, L-brackets hold, 0.35s fade", "Low Atmospheric Drone swell, clean fade"),
    "F": ("Flow", "Slide-up 0.25s + scale 96->100%", "voice only (board foley only)"),
}


def tc(x):
    m, s = divmod(x, 60); return f"{int(m):02d}:{s:05.2f}"


def main():
    d = json.load(open(P / "beats.json", encoding="utf-8"))
    beats, ch = d["beats"], d["chapters"]
    o = ["# 1218 — Documentary storyboard & beat sheet (9:16, 1080x1920)", "",
         "Built with the `cinematic-film` skill: one continuous camera over one warm evidence wall (look `wall`, amber grade "
         "1.04/1.00/0.93, grain 0.03, glow 0.28, vignette 0.75). Every board hit is timed to the real spoken word "
         "(WhisperX word timestamps of the 1218 recording, re-mapped onto the corrected script by `tools/align.py`).", "",
         "Typography (1218): Tajawal Black, two lines only, centred at 65.5% frame height, max 880 px wide. "
         "Line 1 matte white #FFFFFF + soft dark shadow; Line 2 burnished gold #E5A93B -> #D49B28 + subtle warm glow. "
         "No bottom box, no third line. Thin L-brackets on H/T/C beats; lens light sweep on T beats.", "",
         "Framing grammar: heroes sit at 33% frame height so they never collide with the text block (51-80%). "
         "Zoom 1.0 = 3840 world px across the frame.", "",
         "Columns: **In** line 1 appears · **L2** gold line appears (on its first spoken word) · **Out** block leaves.", ""]
    cur = 0
    for i, b in enumerate(beats, 1):
        if b["chapter"] != cur:
            cur = b["chapter"]
            o += ["", f"## Chapter {cur} — {ch[str(cur)] if str(cur) in ch else ch[cur]}", "",
                  "| # | In | L2 | Out | Emotion | Beat type | Shot (cinematic-film) | Visual / source | Line 1 (white) | Line 2 (gold) | Motion / scale curve | SFX |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        emo, shot, vis = SC[b["scene"]]
        name, motion, sfx = TYPE[b["type"]]
        o.append(f"| {i} | {tc(b['s'])} | {tc(b['t2'])} | {tc(b['e'])} | {emo} | {name} | {shot} | {vis} — *code-drawn* | "
                 f"{b['l1']} | {b['l2']} | {motion} | {sfx} |")
    o += ["", "Visual source for every row: synthesised in code by the cinematic-film engine (no stock, no AI stills, "
          "no archive photos). The contract is labelled RECREATION on screen (rule 7)."]
    (P / "out" / "storyboard.md").write_text("\n".join(o) + "\n", encoding="utf-8")
    print("out/storyboard.md", len(beats), "beats")


if __name__ == "__main__":
    main()
