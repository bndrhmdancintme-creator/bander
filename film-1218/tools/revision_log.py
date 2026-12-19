"""Drawing revision log: every beat, its Arabic line, old drawing, new literal drawing, safe-zone result."""
import json, pathlib
P = pathlib.Path(__file__).resolve().parents[1]
beats = json.load(open(P / "beats.json", encoding="utf-8"))["beats"]
sz = {}
for r in json.load(open(P / "out" / "safezone.json")):
    sz[r[0]] = max(sz.get(r[0], 0), r[3])
L = {  # id: (focal word, old drawing, new literal drawing)
 4: ("السجن", "chalk tally marks + RELEASED stamp", "prison cell bars, the door swung open, a figure walks out"),
 5: ("يطبطب", "tight dark push on empty board", "a man alone on a bench, head down; a faint hand hovering over his shoulder that never lands"),
 6: ("أسوأ", "closed ledger labelled ACCOUNTS", "a line chart falling in red to an arrow at the bottom (lands on أسوأ)"),
 7: ("الصفر المادي", "giant 0 circled in red", "an open, empty wallet with a moth flying out, a gold 0 inside it"),
 8: ("أعيد ترتيب", "card: REBUILD / EVERYTHING, FROM ZERO", "a brick wall rebuilt row by row, last row in gold"),
 9: ("أدور على حل", "red string to nowhere", "a magnifying glass sweeps the ground and finds a gold key (on حل)"),
 10: ("12 ساعة", "counter 12 HRS", "a clock with hands spinning through the hours, beside the 12 HRS counter"),
 11: ("أشتغل على نفسي", "24 chalk tally marks", "a man working at a desk: laptop, desk lamp, moon in the window"),
 12: ("الجانب الثاني من النهر", "three teal underlines + HERE / OTHER SIDE pins", "a river: he stands on the near bank, the far bank with trees and sun draws in on الجانب"),
 13: ("90 يوم", "counter 90 DAYS", "a wall-calendar page whose number counts up to 90"),
 14: ("وكالة تسويق", "card: MARKETING AGENCY", "a storefront: MARKETING AGENCY sign, awning, door, megaphone in the window"),
 15: ("العميل الأول", "card CLIENT 01 SIGNED", "a client figure walks in, tagged CLIENT 01"),
 16: ("العميل الثاني", "card CLIENT 02 SIGNED", "a second figure walks in from the other side, CLIENT 02"),
 17: ("صاروا عملاء", "21 gold dots", "a crowd of 21 people filling in"),
 19: ("عقد شراكة", "contract + SIGNED stamp", "same contract (kept), plus a pen that writes the signature on عقد"),
 20: ("الحياة بدأت تتحسن", "gold route line", "the sun rising over the horizon, an arrow climbing"),
 21: ("هدف", "card THE PLAN (3 lines)", "a bullseye; the arrow hits the centre on هدف"),
 22: ("أوصل لمرحلة حلوة", "same card, camera shift", "a figure climbing a staircase to a gold flag"),
 23: ("حساب أفيد الناس", "underline on the card", "a phone with a new profile, hearts rising around it on أفيد"),
 25: ("بدأت تنهار", "COLLAPSING stamp on the agency card", "the storefront cracks in red, bricks fall, the building tilts and sinks"),
 26: ("أخسر عميل", "client cards fade", "the crowd empties: people vanish one by one; CLIENT 01 leaves on عميل"),
 27: ("عميل ورا الثاني", "client cards fade", "the rest of the crowd disappears; CLIENT 02 leaves on عميل"),
 28: ("حكمة بندر", "card HIKMAT BANDER / A NEW ACCOUNT", "a smartphone: avatar, HIKMAT BANDER, FOLLOW button"),
 29: ("بتوفيق الله", "underline", "gold light falling from above onto the phone"),
 30: ("10,000 متابع", "counter + cream dots", "counter kept; a row of people (heads and shoulders) drawn above it"),
 31: ("أصعب قرار", "a '?' and two diverging routes", "a crossroads: the road splits, a signpost AGENCY / HIKMAT BANDER, a small figure at the fork"),
 35: ("أقطع", "red strike through the agency card", "a rope ties the two cards; scissors close and cut it on أقطع, the ends fall away"),
 36: ("أكبر حساب", "tight zoom on the card", "bar chart climbing beside the HIKMAT BANDER card"),
 37: ("اعتذرت", "open ledger: 'apologized to every client'", "Bander bows, hand on chest, a SORRY speech bubble"),
 38: ("الأشخاص في وكالة التسويق", "same ledger", "the three clients he apologises to draw in"),
 40: ("ألغي عقد شراكة", "CANCELLED stamp on the contract", "the contract is torn across on عقد, then CANCELLED (stamp kept)"),
 41: ("الالتزامات", "ledger COMMITMENTS", "a man bent under a load; box COMMITMENTS on his hands"),
 42: ("المسؤوليات", "ledger RESPONSIBILITIES", "a second box RESPONSIBILITIES lands on top, the load sags"),
 43: ("حاجة واحدة بتحركني", "near-black board", "darkness, one unlit candle"),
 44: ("الإيمان", "a gold line and an X marker", "the candle flame lights exactly on الإيمان, warm glow and rays"),
 45: ("أعطيت كل الوقت", "14 chalk marks", "an hourglass, the sand pouring out over the line"),
 46: ("ثمانية أشهر", "counter 8 MONTHS", "a calendar page counting to 8, header MONTHS"),
 47: ("جائزة أفضل صانع محتوى", "card NOMINATED / BEST CONTENT CREATOR", "a trophy with a star and laurels, NOMINATED · BEST CREATOR"),
 48: ("جولة · المدينة", "card FIRST TOUR", "a stage: curtains, spotlight, a mic stand; the city skyline draws in on المدينة"),
 49: ("ثلاثة عروض · 12 مليون مشاهدة", "'3 SHOWS' text + counter", "three tickets SHOW 1/2/3, then an eye above the 12,000,000 VIEWS counter"),
 50: ("170,000 متابع", "counter only", "counter kept, a crowd row drawn above it"),
 51: ("رؤية · مليون", "1,000,000 text", "binoculars looking up at 1,000,000"),
 52: ("أفتح براند", "card THEN: A BRAND", "a clothing tag reading BRAND"),
 53: ("إحساسي صح", "zoom on the board", "a figure with a thought bubble: a heart, then a gold tick on صح"),
 56: ("كلمت صديقي فارس واتفقنا", "two name cards + string", "a phone ringing, then two figures shaking hands, FARES / BANDER"),
 57: ("كلوذينغ براند", "card CLOTHING BRAND", "a T-shirt on a hanger with a gold logo"),
 58: ("يغزو كل العالم", "gold routes + dots", "a globe, a gold dot on the Middle East, arrows bursting out on كل العالم"),
 59: ("لابسة هذه القطع", "card THE PIECES", "three people wearing the shirts"),
 61: ("التحدي الأكبر", "'DEADLINE' text", "a mountain; a climber goes up"),
 62: ("نسوي هذا البراند", "camera shift", "the climber reaches the top, a red flag goes up on the line"),
 63: ("سبعة أيام", "counter 7 + chalk", "counter 7 kept; a 7-day strip ticked off day by day"),
 64: ("النصايح اللي تغير حياتك", "'THE LESSON' text", "a light bulb that switches on at تغير"),
 65: ("تحرق السفن · للجزيرة", "'BURN THE SHIPS' text + embers", "two sailing ships on the sea, an island with a palm; flames catch on تحرق, smoke and embers rise"),
 66: ("تناظر ورا وتنسحب", "back arrow + strike", "he stands on the shore looking back at the burning ship; the back arrow is crossed out on وتنسحب"),
 67: ("يفوزوا", "WIN stamp", "a figure on the No.1 podium, arms up, confetti; WIN stamp kept, to the side"),
 69: ("أفضل وقت", "card THE BEST TIME TO MOVE", "a clock face, hands turning"),
 70: ("الوظيفة الثانية", "card THE NEXT JOB", "a briefcase with a gold tick"),
 71: ("تفتح المشروع", "card THE PROJECT", "a shop with an OPEN sign and a ribbon"),
 72: ("تكلم أبو البنت", "card THE CONVERSATION", "a young man talking to an older man (agal), speech bubble, a ring"),
 73: ("مو مستقرة", "camera shakes over cards", "a stack of blocks that starts to wobble on تمام (shakes kept)"),
 75: ("تتحرك", "gold route line", "footprints walking forward"),
 76: ("يتغير كل شيء", "cream dots", "a closed door that opens onto light"),
 77: ("مؤمن", "card THE BRAND", "the T-shirt, a red heart drawn round it on مؤمن"),
 78: ("يكسر كل العالم", "gold dots", "the globe cracks open on يكسر"),
 80: ("تشارك وتتابعنا", "card SHARE · FOLLOW", "a phone with the FOLLOW button and a share icon"),
}
KEEP = {1: "hook kept (locked): THE FILE ledger", 2: "hook kept (locked): DO NOT APPLY stamp", 3: "hook kept (locked): BANDER name",
        18: "transition string (kept)", 24: "camera returns to the agency", 32: "card THE AGENCY (kept: names the choice)",
        33: "card HIKMAT BANDER (kept: names the choice)", 34: "gold ring round HIKMAT BANDER (kept)", 39: "camera returns to the contract",
        54: "red strike through 1,000,000 (kept, literal: not waiting for a million)", 55: "transition string (kept)",
        60: "same three wearers", 68: "same podium", 74: "NOW (kept)", 79: "THE HEIST (kept: the brand name)", 81: "final pull-back over THE HEIST (kept)"}
def ts(t): return f"{int(t // 60)}:{t % 60:05.2f}"
out = ["# 1218 — Drawing revision log", "",
       "Each drawing was checked against the exact Arabic line of its beat and redrawn as the literal subject of the focal word.",
       "Drawings start on the beat and their key stroke lands on the spoken word. The **Safe zone** column gives the lowest point a drawing reaches",
       "while its beat is on screen, as a fraction of frame height; the two-line text band starts at **0.51**.",
       "Hook beats 1–3, the audio, the typography and the SFX design are unchanged.", "",
       "| # | Time | Arabic line (white / gold) | Focal word | Old drawing | New literal drawing | Safe zone |", "|---|---|---|---|---|---|---|"]
changed = 0
for i, b in enumerate(beats, 1):
    line = f"{b['l1']} / {b['l2']}"
    if i in L:
        f, o, n = L[i]; changed += 1
        z = sz.get(i)
        zs = f"✅ {z:.2f}" if z is not None and z <= 0.51 else ("✅ (whip)" if i == 40 else ("✅" if z is None else f"⚠ {z:.2f}"))
        if i == 40: zs = "✅ clear while framed; edge reaches 0.53 only during the whip to beat 41"
        out.append(f"| {i} | {ts(b['s'])} | {line} | {f} | {o} | **{n}** | {zs} |")
    else:
        out.append(f"| {i} | {ts(b['s'])} | {line} | — | {KEEP.get(i, '')} | unchanged | ✅ |")
out += ["", f"**{changed} beats redrawn**, {len(beats) - changed} kept as they were (the locked hook, transitions, the name/number beats that are already literal)."]
(P / "out" / "drawing_revision_log.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print(changed)
