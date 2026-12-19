# 1218 — Merge & Lock Report (found files only)

**Output:** `1218_merged_0_28s.mp4`: 1080×1920, 30 fps, H.264 + AAC, 31.27 s · `1218_merged.srt` (11 two-line cues).
**Scope:** 00:00–00:28.77 of the 12:18 timeline. Only the first 30.07 s of the 12:18 A-roll exists in the workspace (the `1218_Final_first30s.mp4` render on branch `adoring-faraday`). The cut ends on the last complete sentence, «حتى أن أقدر أغير حياتي» at 28.77.

## 1. What I found vs. what was asked

| Source asked for | Used | Notes |
|---|---|---|
| "12:18" master A-roll | `1218_Final_first30s.mp4` (first 30.07 s only) | The approved 1218 render with the two-line text already burned in. The raw full-length video is not in the workspace |
| Graphics Video #1 | `film-1218` (branch `loving-ritchie`), re-rendered 0–29 s at 1080×1920 | Only a 540p preview was committed, so I re-rendered from its own `scene.py` with the **same engine code** (byte-identical `engine.py`) and its own `overlay1218.py` typography. Nothing in the scene was edited |
| Graphics Video #2 (literal drawings, ships for «سفن») | **Not available, 0%** | Not on any branch or in uploads. Graphics #1 only has "BURN THE SHIPS" as type, at about 2:50, outside this window |

## 2. Lock confirmation

- **Graphics #1, untouched:** the wall, camera moves, every item (THE FILE / DO NOT APPLY stamp, BANDER label, RELEASED stamp, "0", ACCOUNTS, REBUILD card, 12 HRS counter), its timing, and its two-line typography band (position, size, colours, brackets, sweep). The only changes are where it is cut in and out.
- **Master audio:** the 12:18 audio (voice and its approved 1218 SFX) is used everywhere except the break. No time-stretch and no re-timing: after the break, voice and picture are the original 4.633–28.767 s, shifted by exactly +2.500 s.
- **Hook break («سكتة»):** **04.633 → 07.133** (2.50 s), inserted between «تطبقها» and «أنا بندر» (the next word starts at 4.675 in the original).
  - Picture: a tight cutaway from Graphics #1's own clean board frame at 4.60 s (THE FILE + DO NOT APPLY stamp, the literal image for «ما أنصحك تطبقها»), with no text. It opens from a 20% cinema dip, does a slow pull 106→100% (ease-in-out) that lands exactly on Graphics #1's next real frame so the exit is seamless, and a horizontal lens light sweep (right to left) at 0.4–1.4 s.
  - Sound: a low atmospheric drone (55 Hz + 82 Hz + filtered brown noise), max −27 dBFS, fading in 0.25 s and out 0.8 s. The voice is cut with a 40 ms fade out and 20 ms fade in (no clicks).
- **Seam trims:** no frames removed from either source. 0.2 s (6-frame) smoothstep dissolves at 11.52, 16.60, 20.88, 24.14 and 28.05. A hard cut into the break at 4.63 (masked by the dip). End: 0.5 s audio fade.
- **Loudness:** −14.3 LUFS integrated, true peak −1.5 dBFS (two-pass loudnorm, linear). No clipping.

## 3. Three-way balance audit

| # | Out time | Original 12:18 time | Source | Emotion | Content / literal-drawing check |
|---|---|---|---|---|---|
| 1 | 00.00–04.63 | 00.00–04.63 | **12:18 A-roll** | Hook, authority | His face on «مهما كانت النصائح… / ما أنصحك تطبقها» |
| 2 | 04.63–07.13 | (inserted) | **Graphics #1** | Break / سكتة | THE FILE + **DO NOT APPLY** = «ما أنصحك تطبقها» ✓ · sweep + drone |
| 3 | 07.13–11.52 | 04.63–09.02 | **Graphics #1** | Identity, then weight | **BANDER** label on «أنا بندر» ✓ · bars + **RELEASED** stamp on «من السجن» ✓ |
| 4 | 11.52–16.60 | 09.02–14.10 | **12:18 A-roll** | Confession, tension | Face on «كنت أحتاج أحد يطبطب عليّ / …أسوأ بالنسبة لي» |
| 5 | 16.60–20.88 | 14.10–18.38 | **Graphics #1** | Floor drops, then rebuild | **0** on «للصفر المادي» ✓ · **REBUILD, everything from zero** on «خليني أرجع يعيد ترتيب حياتي» ✓ |
| 6 | 20.88–24.14 | 18.38–21.64 | **12:18 A-roll** | Searching | Face on «بكل ما تعنيه الكلمة / وكنت أحاول أدور على حل» |
| 7 | 24.14–28.05 | 21.64–25.55 | **Graphics #1** | Grind | **12 HRS · A DAY · THREE MONTHS** counter on «ثلاثة أشهر… 12 ساعة» ✓ |
| 8 | 28.05–31.27 | 25.55–28.77 | **12:18 A-roll** | Resolve | Face on «حاول أشتغل فيها على نفسي / حتى أن أقدر أغير حياتي» |

**Screen time (frame-counted, 938 frames):**

| Source | Frames | Seconds | Share |
|---|---|---|---|
| 12:18 A-roll | 485 | 16.17 | **51.7%** |
| Graphics #1 | 453 (378 + 75 break) | 15.10 | **48.3%** |
| Graphics #2 | 0 | 0 | **0%: not available** |

Strict alternation A → G → A → G → A → G → A. Longest streaks: A-roll 5.08 s, Graphics #1 6.89 s (the break flows straight into segment 3).

## 4. Typography & font verification

- **Graphics #1 segments:** rendered here by `film-1218/tools/overlay1218.py` (Pillow) with `film-1218/src/Tajawal-Black.ttf`.
- **A-roll segments:** the text is burned into the 12:18 render; its own spec (`storyboard.md`) names Tajawal Black. I did not re-render it.
- I'm not claiming any font name from the reference image.
- **Two lines max, no box:** checked on 14 review frames (`review_frames.png`), and all 11 SRT cues are two lines. No third line or bottom box seen.
- **Small mismatch:** the A-roll text sits about 30 px higher than the Graphics #1 band. On the 0.2 s dissolves it reads as one system, but it isn't pixel-identical.
- **Not done:** I didn't re-grade the A-roll to the warm golden LUT. Its white text is burned in, and a LUT would tint the #FFFFFF line. Both sources are already warm.
