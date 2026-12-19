# 1218 — QA report

## Delivered
| Item | File | Check |
| --- | --- | --- |
| Final film (no voice yet) | `out/1218_final_no_voice.mp4` (449 MB, not in git: regenerate with `build.sh`) | 1080x1920, 30 fps, H.264 CRF 21, AAC 48 kHz, **219.033 s** = length of the 1218 recording |
| Phone preview | `out/1218_final_no_voice_preview.mp4` (540x960, 12 MB) | same cut |
| Synced SRT | `out/1218.srt` | 81 two-line cues (white line / gold line), timed to the real spoken words |
| Storyboard & beat sheet | `out/storyboard.md` | 81 beats · 6 chapters: timestamp, emotion, shot, visual source, both text lines, motion curve, SFX |
| Build pipeline | `build.sh` + `tools/` + `scene.py` | full rebuild: ~15 min for the board + ~9 min to finish (4 CPU, 16 GB) |

Audio without the voice: effects + drone bed only, mastered quiet on purpose (−22.6 LUFS integrated, −2.3 dBFS peak).
With `--voice` the master goes to −15 LUFS / −1.5 dBTP, with the effects ducked under the voice by sidechain.

## Voice-to-story mapping
- The 1218 recording's WhisperX word timestamps (575 words, 0–218.9 s) were mapped onto the corrected script (574 words).
  **87% of words matched exactly**; the other 13% (spelling differences, numbers) were placed in the gaps
  between matched words. Hits on those words can be off by about ±0.2 s.
- Corrections made to the supplied text so the on-screen Arabic reads cleanly (QA to approve):
  `فيله` → `فيه` · `زيك زيك` → `زيي زيك` (as spoken) · `افتحت` → `فتحت` · hamza spellings normalised (أ/إ) ·
  `اسوء` → `أسوأ`.

## Missing or limited in `cinematic skill`, and how each gap was covered
1. **No voice file in this session.** The 1218 recording itself (`1218.mov`) is not in the container or the repo.
   Its word timestamps were, so the whole picture is timed to the real voice. → Run `./film-1218/build.sh --voice 1218.mov --skip-board`
   (~9 min) to get `1218_final_voice.mp4`; nothing else changes.
2. **The engine can't shape Arabic** (Skia draws Latin type with no Arabic shaping). → All Arabic text is in
   the 1218 typography layer (Pillow + libraqm, Tajawal Black OFL). The wall carries English caps and numbers.
3. **No Arabic font** ships with the skill. → Tajawal Black (`src/`, SIL OFL).
4. **No 9:16 layouts.** The skill's shipped scenes are 16:9. → `scene.py` is laid out for vertical:
   one wall running top to bottom, heroes framed at 33% height, clear of the text band at 51–80%.
5. **No drone sound** in `build_sfx.py`. → `tools/sfx1218.py` synthesises the Low Atmospheric Drone, Sub-Bass Boom
   (from the earlier 1218 boom), Heavy Whoosh, riser, and a continuous drone bed.
6. **No B-roll or photo assets** in the skill or the workspace for this personal story. Wikimedia Commons is blocked
   by this environment's network policy, and an archive would hold no photos of Bander anyway. The `motion-assets`
   skill (AI stills) is not installed. → Every visual is drawn in code (ledgers, stamps, counters, cards, string, routes,
   tallies). No AI or fake photos were used. The contract is marked RECREATION (rule 7).
7. **Approval gates.** The skill stops four times for approval. They were collapsed into self-review because you
   asked for an autonomous end-to-end build. Review stills: `out/contact_*.png` (regenerate with `tools/contact.py`).
8. **Overriding the brief:** the skill's renderer is Python/Skia + FFmpeg, so the pipeline uses that instead of Remotion.

## Self-review: issues found and fixed before the final render
Empty frames while a hit waited for its word (beats 7, 50, 65, 74, 79): the camera now holds on context and
counters roll in from the start of the line. Card titles overflowed: titles now auto-fit to the card. The
"river" highlight was invisible on the dark cork: replaced with teal banks. The faith beat lit bare cork: a gold line
of light now draws across. The tally beat showed the previous counter at the top: cluster moved. 73 automatic
camera whooshes cut down to 39 quieter ones so they don't step on the 1218 hits.

## Fixed in the second pass
- Card titles are now measured with the real fonts and shrunk to fit ("MARKETING AGENCY" no longer touches the edge).
- "THE HEIST" cut from size 1250 to 950 so it fits the 9:16 frame. The camera now lands just before the name is said, so it is never cropped.
- Six cards (agency, client 01/02, the new account, "then this", clothing brand) now arrive at the start of their line
  instead of waiting for the gold word, so the board is never empty for more than a beat.

## Still deliberate
- Beats 5 ("alone") and 43 (before "الإيمان") are near-darkness on purpose, and whips are motion-blurred.

## Drawing revision pass (literal Arabic-to-drawing)
- 65 of 81 beats redrawn as literal line drawings of the line's focal noun/verb (illus.py). Examples: تحرق السفن → two ships burning off an island; السجن → cell bars, door open, he walks out; النهر → a river with the far bank lit; الإيمان → a candle lit on the word; هدف → a target hit on the word.
- Kept unchanged: hook beats 1–3, NOW, THE HEIST, transitions, and the name/number beats that were already literal. Full table: `out/drawing_revision_log.md`. Contact sheet: `out/drawings_contact.png`.
- Safe zone: tools/safezone.py checks every drawing against the camera on every beat. All stay above the 0.51 text band while framed; beat 40's tear touches 0.53 only during the whip to beat 41.
- Final file: h264 1080x1920 30 fps, AAC, 219.033 s (`1218_final_no_voice_1080p_9mbps.mp4`, 254 MB). Voice still not mixed in (no voice file in this session); audio, typography and SFX design unchanged.
