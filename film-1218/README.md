# 1218 — voice-to-visual documentary build (9:16)

Built strictly with the **`cinematic-film`** skill (`.agents/skills/cinematic-film`, installed with
`npx skills add Moh4696/cinematic-skill`): one continuous camera travels down one warm evidence wall;
every stamp, counter, string and card lands on the word Bander actually says. The 1218 typography
(two-line heavy Arabic, white + burnished gold, L-brackets, lens light sweep) and the 1218 sound
palette (sub-bass boom, heavy whoosh, low atmospheric drone) are layered on top.

> The pipeline is Python/Skia + FFmpeg (the engine the skill ships), not Remotion: the skill defines the
> renderer, so it overrides the generic "Remotion" note in the brief.

## One command

```bash
./film-1218/build.sh --voice /path/to/1218.mov     # full film with the voice
./film-1218/build.sh                                # no voice file yet: picture + typography + SFX/drone bed
./film-1218/build.sh --voice 1218.mov --skip-board  # board already rendered: only re-mix + re-composite (~3 min)
```

Outputs in `film-1218/out/`: `1218_final_voice.mp4` (or `1218_final_no_voice.mp4`), a 540p
`*_preview.mp4`, `1218.srt` (two-line, synced), `storyboard.md` (beat sheet), `qa_report.md`.

## What each file does

| File | Role |
| --- | --- |
| `beats.txt` | The story: corrected script split into 81 two-line beats, 6 chapters, beat type and scene id each |
| `src/1218_words_aligned.json` | WhisperX word timestamps of the real 1218 recording (575 words, 0–218.9 s) |
| `tools/align.py` | Maps the corrected words onto the spoken timeline → `audio/timing.json`, `beats.json`, `script.json`, `out/1218.srt` |
| `scene.py` | The wall and camera (cinematic-film scene); heroes framed at 33% height above the text band |
| `tools/overlay1218.py` | The 1218 typography band, streamed as RGBA into FFmpeg (`--still` for one frame) |
| `tools/sfx1218.py` | Boom / whoosh / riser / drone per beat type + a low drone bed with chapter swells and a silence before "الإيمان" |
| `tools/thin_cues.py` | Thins the engine's automatic camera whooshes so the 1218 hits stay meaningful |
| `tools/storyboard.py` | Writes `out/storyboard.md` |
| `tools/contact.py` | Self-review sheet: probe stills with the typography composited |
| `build.sh` | Everything above, end to end |

## A new recording

The scene never uses fixed seconds. Transcribe the new take with WhisperX (word level), then
`./film-1218/build.sh --voice new.wav --words new_words.json` — every visual and every text beat re-times.
To change wording, edit `beats.txt` (keep the words in spoken order) and re-run.

## Rules kept from the skill

One hero per beat (spotlight dims the rest) · hits land on the spoken word · a phrase is shown one way
(Arabic phrases only in the typography; the wall carries English caps and numbers) · time only moves
forward · type readable in one second on a phone · strings fade, old items dim · nothing invented that
looks real (the contract is marked RECREATION; no fake photos).
