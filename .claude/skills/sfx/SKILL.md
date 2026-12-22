---
name: sfx
description: Sound effects for videos and animations from a CC0 library of 558 sounds (synthesized, recorded and game-UI), each with the data to choose it, place it on the frame and mix it onto music or a voiceover, with a report to check the mix without hearing it. Use when adding sound effects, foley or UI sounds to a video, animation or demo.
---

# sfx

A library of sound effects that are free for any use ([CC0](https://github.com/levyxdev/sfx/blob/main/LICENSE)): SFX Kit's 320 code-synthesized sounds and 238 recordings, all as 48 kHz WAVs on one loudness scale. `sounds.json` has every sound's data; the WAVs live in the [repo](https://github.com/levyxdev/sfx), and `scripts/mix.mjs` fetches the ones a mix uses.

## 1. Choose

Start from the picture: list every moment that should make a sound, with its time and what happens. Then pick a sound for each:

- [moments.md](moments.md) maps common on-screen moments to sounds.
- [catalogue.md](catalogue.md) has every sound in one line: grep it for a word, or read a category whole.
- A sound's `origin` sets its character. **synthesized** (SFX Kit) is clean and consistent; **recorded** has natural texture; **designed** (Kenney's game UI) is playful and game-like. Keep one character through a video, and mix origins only on purpose.

A moment repeats (a list, footsteps, several pops): name it with a pattern such as `footstep-wood-*` or a list of ids, and the takes rotate so the repeats don't sound mechanical. For a sound that should stay monotonous on purpose (an alarm), name one id.

## 2. Place

Write the cue list, `cues.json`:

```json
{ "duration": 12.5, "cues": [
  { "t": 0.80, "sound": "whoosh-medium-soft" },
  { "t": 1.30, "sound": "impact-light-firm", "gain": -2 },
  { "t": 3.30, "sound": "data-countup-medium", "rate": 1.214, "length": 1.2 }
] }
```

`t` is the moment on the timeline the sound should meet. The mixer starts each sound at `t − sync.at`, so its sync point lands on `t`. What that moment is depends on the sound's `sync.meets`:

| `sync.meets` | Put `t` on |
| --- | --- |
| `instant` | the frame it happens: a hit, a press, something appearing or landing |
| `action-start` | the first frame of the action the sound runs with (typing, writing, a count-up, a crowd talking) |
| `move-peak` | the move's fastest point: the middle of an ease-in-out, a quarter in for an ease-out |
| `arrival` | what a build leads to: the reveal, the cut, the landing |
| `release` | the frame something is let go or sent off |

- `gain` is dB on top of the sound's own level; `rate` speeds it up or slows it down, pitch with it, within its `adapt.rate`; `length` trims it to that many seconds on the timeline, with a fade.
- A sound that runs with an action (`fits_seconds` in its data) fits a moment exactly at `rate = span_seconds ÷ the moment's length`. [fitting.md](fitting.md) covers rates, trims, loops, layering and tuning.
- Keep cues of the same kind (two hits, two whooshes) at least 0.15 s apart; closer, they blur into one. Sounds layered on one moment (a boom on a riser's end, a shimmer on a whoosh's sync point) share its `t`; a whoosh into a hit overlaps on purpose.
- When the video's picture is code, keep its cue list beside the animation's timeline, from the same constants, so a change to one moves both.

## 3. Mix

```
node <skill-dir>/scripts/mix.mjs cues.json out.m4a [--music song.mp3] [--voice voiceover.wav] [--from s] [--to s] [--sfx-gain dB] [--music-gain dB] [--voice-gain dB]
```

It writes the mixed track (`.m4a`, or `.wav` for 24-bit), and `out.m4a.report.json`. Merge the track into the silent video with ffmpeg. `--from`/`--to` cut a window from the music and the cue list; `duration` in the cue file sets the length when there's no music.

Levels to start from:

- **Voiceover-led:** the defaults. Every sound comes down by its `under_voiceover_db` where its body overlaps speech in `--voice`.
- **Music-led** (no voice, loud mastered music): `--sfx-gain 8 --music-gain -4`, then adjust per cue.

The WAVs come from a clone of the repo when one is found (`SFX_HOME`, or the repo the script sits in), else from `~/.cache/sfx/`, else from GitHub, checked against their `sha256`.

## 4. Check

You can't hear the mix, so judge it by the report. Each cue line has its **margin**: the cue's peak over the mean of the music and voice in the 0.4 s from its moment.

- `buried` (under 8 dB over music): raise its `gain`, or pick a harder variant.
- `harsh` (over 20 dB over music): lower it, or pick a softer variant.
- `under voice`: already lowered for speech. `competes with the voice even lowered`: move it off the speech or choose another sound.
- `they blur into one`: two cues of the same kind under 0.15 s apart; move one of the two, or drop it. Layers on one moment share a `t` and aren't flagged.
- `nothing under it`: the music is shorter than the video; extend the music first.
- `MISSING`: no sound matches that id or pattern; fix the name from the catalogue.
- `takes turns through N sets`: the pattern matches more than one weight or intensity; name one, such as `hit-wood-medium-*`.
- The whole mix: loudness between −14 and −16 LUFS, true peak under −1 dBFS.

The thresholds were set by ear on music-led short videos (a clear mix sat at 10–15 dB). A report that passes means the numbers are right; give the person the file to listen to, and leave the judgment of how it sounds to them.

When nothing in the library fits a moment, find a CC0 or public-domain recording and add it to the library (the repo's `AGENTS.md`), so every video after this one has it too.
