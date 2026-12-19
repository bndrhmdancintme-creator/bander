# CapCut timeline instructions — project "1218"

For a person or a computer-use agent working in CapCut desktop. Exact times and wording for all 79 beats are in `storyboard.md` (and `1218_two_line.srt`).

## Ground rules (do not break)
- **Do not** move, trim, split, re-speed or re-frame any existing video clip. **Do not** change the volume of the main clip.
- Everything below goes on **new tracks above/below** the main track: Text track(s) and Audio (SFX) tracks.
- Lock the main video track first (track lock icon) so nothing can shift it.

## 0. Setup (once)
1. Open CapCut → Projects → **1218** → open the timeline.
2. Lock the main video track.
3. Delete nothing. If any earlier test text from this session exists, ignore it.

## 1. Build the two text styles once and save them as presets
**Line 1 – White (setup)**
- Text → Default text → type any placeholder.
- Font: *Tajawal Black* (or the heaviest geometric Arabic font available: GE SS Two Bold, Almarai ExtraBold, DIN Next Arabic Heavy).
- Size: 9–10 (≈50 px at 720 wide). Colour `#FFFFFF`. Alignment: center.
- Shadow: ON, colour `#000000`, opacity 70%, blur 12, distance 4, angle -90° (down).
- Position: X 0, Y ≈ **-25%** below center (the chest area — clear of face and hands; above platform UI buttons).
- Save as preset: *1218 L1 White*.

**Line 2 – Gold (payoff)**
- Same font, size 10–11 (slightly larger than Line 1; never smaller).
- Fill: gradient `#F0BA4E` (top) → `#E5A93B` → `#D49B28` (bottom). If gradient is unavailable, solid `#E5A93B`.
- Glow: ON, colour `#E5A93B`, intensity 35–45%, radius small. Shadow: ON as Line 1.
- Position: directly under Line 1, gap ≈ ⅓ of the text height.
- Save as preset: *1218 L2 Gold*.

**Tag pill (chapter indicator)** – Text "01 / 03", size 5, white; Background ON `#0A0A0C` at 55%, rounded; thin gold border if your version supports it. Position Y ≈ +38% (top safe margin, under the status bar). Save as *1218 Pill*.

## 2. For every beat in storyboard.md (repeat 79×)
1. Move the playhead to **In**. Add *1218 L1 White*, type **Line 1** exactly as in the table. End it at **Out**.
2. Move the playhead to **L2**. Add *1218 L2 Gold*, type **Line 2** exactly. End it at **Out**.
3. Apply the motion for the beat type (below).
4. Add the SFX for the beat type (below) on an audio track **under** the main clip.

Tip: after the first beat of each type, select both text clips → Copy → paste at the next beat's In, then only retype the words and trim. This keeps the styles 100% identical.

## 3. Motion recipes (CapCut keyframes)
| Beat type | Line 1 | Line 2 | Extra |
|---|---|---|---|
| **H – Hook/Cut** | Keyframes at In and In+0.25s: Position Y +3% → 0, Scale 96% → 100%, Opacity 0 → 100% | Same recipe starting at L2 | Corner brackets (see 4) for 0.9s from In |
| **T – Twist/Key** | Same as H | In-animation **Pop** / *Scale up* 0.3s (or keyframes Scale 85% → 104% → 100% over 0.3s) + **Wipe/Mask reveal right→left** 0.3s | Lens light sweep across Line 2 from L2+0.08s for ~0.55s; corner brackets from L2 for 0.9s |
| **B – Tension/Build** | Same as H | Same as H at L2 | Keyframe Scale 100% → 102% on **both text clips** from In to Out (micro-zoom on the text only, not on the video, so framing is untouched) |
| **C – Climax/Hold** | Same as H, then **no exit animation** (anchor hold) | Same as H at L2 | Brackets stay on until Out; out-animation Fade 0.35s |
| **F – Flow** | Same as H | Same as H at L2 | none |

All beats: Out-animation *Fade out* 0.14s (C: 0.35s).

## 4. Side accents
- **Corner brackets:** Stickers → search "frame corner" / "bracket" (thin white), or a Shape with 4 L-corners. Place around the two-line block, scale in 0.2s, hold, fade 0.3s. Only on H, T, C beats.
- **Lens light sweep:** Effects → search "light sweep" / "shine" / "flare line". Put it on the Line 2 clip only (or as an overlay masked to the text), duration ~0.55s, moving right → left. Only on T beats.
- **Tag pill:** at the first beat of each chapter (beats 1, 15, 51 in storyboard.md: chapter starts at 00:00, 00:35.7, 02:13.4), show *1218 Pill* with 01 / 03, 02 / 03, 03 / 03 for 2.6s, fade in 0.3s, fade out 0.4s.

## 5. SFX (Audio → Sound effects, or import from `output/src/`)
| Beat type | Sound | Place | Volume |
|---|---|---|---|
| H | "Sub Bass Boom" / "Cinematic Impact" (or `sfx_boom.wav`) | start exactly at In | ≈ 40% (-8 dB) |
| T | "Heavy Whoosh" / "Metallic Swoosh" (or `sfx_whoosh.wav`) | loudest point on L2 (start ≈0.16s before L2) | ≈ 30% (-10 dB) |
| B | "Riser" / "Tension rise" (short, ~1.3s) | ending exactly at L2 | ≈ 15% (-16 dB) |
| C | "Low drone" / "Atmosphere" (~5s) | starting at In, fade-out 2.5s | ≈ 20% (-14 dB) |
| F | none | — | — |

Never raise the main clip's volume to compensate; lower the SFX instead if anything competes with the voice.

## 6. Check and leave open
1. Play from 00:00 and spot-check one beat of each type (e.g. beats 1 H, 2 T, 6 B, 77 C).
2. Confirm the main clip's cuts, speed and volume are unchanged (the track is still locked).
3. **Do not export.** Leave the project open on the timeline.
