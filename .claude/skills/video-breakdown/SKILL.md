---
name: video-breakdown
description: Break down a video someone likes shot by shot and name what it does, to make one like it. Measures cuts and transitions (dissolve, dip, wipe, shape, iris, push, zoom, flash), camera moves, text and graphics and their timing, text colours, fonts and size, backgrounds, look and pacing; strips or tiles that change one at a time (钢琴卡点 photo strips); and listens to the voice's pace, music sections with their own tempo and lifts, sound effects off the beat, picture moments on the beat. You look at the frames and report EditAtlas techniques, sounds and a recipe. Use it when someone shares a video they like and asks what effect, transition or edit is in it, or how to remake it; says "video này dùng hiệu ứng gì", "phân tích video mẫu", "làm sao để edit giống video này", "hiệu ứng chuyển cảnh này tên gì", "what transition is this"; or asks why their remake does not look like the reference. Works on local files and screen recordings. Not for downloading from TikTok or YouTube, telling filmed from AI footage, or editing.
license: Apache-2.0. LICENSE.txt has the complete terms
compatibility: Requires Python 3.9+ with numpy and Pillow, and FFmpeg with ffprobe. Optional, for listening, demucs (stems), librosa (pitch), torch and transformers (CLAP names). Runs offline; only --check-api, font lookalikes and the CLAP model (each downloaded once) and the EditAtlas MCP use the network. Designed for Claude Code and other agents with a shell that can read images.
metadata:
  author: EditAtlas
  version: "0.8.0"
  status: beta
  library: techniques sfx
  mcp-tools: search_techniques get_technique search_sfx get_workflow
---

# Video breakdown: from a video someone likes to named techniques and a recipe

This is video-breakdown 0.8.0.

When `scripts/analyze.py` ends, it sends EditAtlas four things: this skill's name, its version, ok or error, and the seconds it took. Nothing else: no file names, paths, text or media. It is off when `EDITATLAS_TELEMETRY=0` is set, and under CI. If the person asks what the skill sends, tell them this.

The person has a video they like and cannot name what is in it. You give them, shot by shot, the correct name of
each transition, camera move, text style and sound, the EditAtlas technique that makes it, and the steps to make
one like it with their own footage.

Three things are true the whole way through:

- **The numbers are hints, the frames are the evidence.** `analyze.py` measures pixels and samples. It confuses a
  crash zoom with a join, an iris with a dip to black, an old film's flicker with cuts. Every element you name must
  come from frames you opened with the Read tool. Say which ones you only measured.
- **You measure sound; you do not hear it.** `listen.py` gives levels, pauses, pitch, a tempo per music section
  and where sudden sounds are, and CLAP suggests names with a confidence. That is still not having heard it as a
  person. Write "a sudden sound at 26.9 s, 208 ms off the beat, suggested by CLAP as a slide whistle (confidence
  0.83)", never "a whoosh"; with no CLAP name, "a short bright hit at 4.9 s, near the zoom". Say in `not_checked`
  that nobody listened.
- **Never invent.** Work only on the file the person gave. Every technique slug and sound id in the report comes
  from an EditAtlas search or get call in this session. If nothing fits, say so.

Scripts are in `scripts/` (Python 3.9+, numpy, Pillow, FFmpeg with ffprobe in PATH). Run them with the skill
folder's path, from a working folder of your own (`work/`); never write into the person's folders.

```
python SKILL/scripts/analyze.py VIDEO --out work/bd                      # breakdown.json + sheets
python SKILL/scripts/listen.py VIDEO --out work/listen --breakdown work/bd/breakdown.json   # voice, music, hits
python SKILL/scripts/frames.py VIDEO --find-preview --out work/look     # screen recording: where the video is
python SKILL/scripts/frames.py VIDEO --at 6.8 --span 0.6 --step 0.04 --out work/look   # every frame of a join
python SKILL/scripts/frames.py VIDEO --at 7.9 --crop 0,60,100,40 --out work/look      # bottom 40 %, to read text
python SKILL/scripts/text_look.py VIDEO --at 3.6 --crop 12,24,76,11 --text "Caringbah" --fonts sans-heavy --out work/text/title
python SKILL/scripts/elements.py VIDEO --out work/el                    # motion graphics: each element in, hold, out
python SKILL/scripts/regions.py VIDEO --out work/rg                     # strips or tiles that change one at a time
python SKILL/scripts/background.py VIDEO --at 1.2,4.0 --out work/bg     # flat, gradient or radial background, hex
python SKILL/scripts/compare.py REFERENCE REMAKE --out work/compare      # what a remake does differently
python SKILL/scripts/report.py work/bd/breakdown.json work/bd/notes.json --out result/breakdown.md --check-api
```

## When the inputs are missing

- **No file, only a link** (TikTok, Reels, YouTube): ask the person to download the video and give you the file
  path. This skill does not fetch from platforms. A screen recording of the video also works.
- **No video at all**: ask for it. Do not describe what such a video "usually" has.
- **Very long video** (over 5 minutes): `analyze.py` reads the first 300 s. Ask which part matters, or pass
  `--max-seconds`.
- **A screen-recorded tutorial** (an editing app on screen, the effect playing in its preview): run
  `frames.py VIDEO --find-preview --out work/look`, open `preview.png`, and cut the area that holds the video out
  with the FFmpeg line it prints. Run `analyze.py` and `elements.py` on that `preview.mp4`, so joins and timing
  are the effect's, not the app's; `listen.py` runs on the original (the sound is the same).

Breakdowns are for learning how a video was edited. The recipe uses the person's own footage; do not suggest
reusing the reference's footage, music or characters.

## 1. Measure

Run `analyze.py`. It prints a summary and writes `breakdown.json` with:

| Part | What it holds |
|---|---|
| `format` | size, shape (9:16, 16:9), fps, duration |
| `pacing` | shots, joins a minute, median / shortest / longest shot, joins in the first 3 s, regularity; `montage` when pictures change on the beat by sliding in or dimming in (soft cuts, their beat, the brightness pulse per picture) |
| `joins` | each change of shot: time, length, kind (`cut`, `cross-dissolve`, `dip to black`, `white flash`, `bright flash`, `wipe` with the side it comes from, `shape wipe` (a flat shape grows over the picture) with its outline and side, `push or slide` with the direction, `zoom transition`, `blur transition`, `snap zoom or punch-in`, `jump cut`, `gradual (other)`, `soft cut`) |
| `shots` | per shot: measured camera words (push in, fast zoom, pan, shake, hold, speed change), the look (dark, warm, black and white, black bars, dark corners), and for shots that hold still, the timing: how long things take to come in, how long it holds, how they leave |
| `overlays` | `events`: moments one band of the frame changes while the rest holds (text, stickers, graphics coming or going); `persistent`: regions that stay through joins (logo, frame, caption bar) |
| `audio` | loudness, speech-like share, tempo candidates and whether cuts land on the beat, transients (sudden sounds) with the nearest picture event, swells (rises into a moment) |

What each number means and where it goes wrong: `references/reading-the-numbers.md`. Read it before your first
breakdown of a session.

## 2. Listen

`analyze.py` finds sudden sounds and one tempo for the whole video. That misses most of what the sound does: how
the person talks, which music sits under them and where it lifts, which sound marks which moment, and what is left
silent. A tutorial that went from 145 to 111 BPM at its payoff was measured "cuts do not follow a beat grid" with
one tempo; per section, its payoff froze on a beat, held 4 beats and cut on a beat. Run the listening pass whenever
there is a voice or music:

```
python SKILL/scripts/listen.py VIDEO --out work/listen --breakdown work/bd/breakdown.json [--transcript work/t/transcript.json]
```

- **Stems.** With demucs installed it first separates voice, drums, bass and other (htdemucs: about 40 s for 16 s
  of sound on a desktop CPU, more for longer files). Without it, voice and music are measured together: no voice
  level, no ducking, and sections and hits are of the whole sound. It finds demucs in this Python, in
  `EDITATLAS_DEMUCS_PYTHON`, behind a `demucs` command on PATH, or in a venv named `demucs` (pipx, `~/.venvs`,
  conda); `used` in `listen.json` says which. demucs is about 2 GB with torch: if none is found, ask before
  `pip install demucs`, or pass `--demucs-python`. Next runs take `--stems work/listen/stems/htdemucs/mix`.
- **Words.** For pace and sentences, transcribe with the `transcribe` skill (the vocals stem hears better under
  music) and pass `--transcript`. For a Chinese CapCut (剪映) tutorial add `--terms capcut-zh` there.
- **Names.** With torch, transformers and the CLAP model already on the machine, sudden sounds and music sections
  get suggested names with a confidence. The model is looked for in `HF_HOME`, `HF_HUB_CACHE`,
  `EDITATLAS_HF_HOME` and `~/.cache/huggingface`; `--clap on` downloads it (about 600 MB) once: ask first. Without
  them the script still runs on numpy and says what it skipped; so does `--numpy-only`. Read `skipped` before you
  report: a missing stem or name is a gap to say, not silence in the video.

Read `listen.md` and write down, for the notes and the recipe:

1. **How the voice explains**: seconds of voice, pace (Han characters or words a second), pauses, pitch spread
   (wide is lively, narrow is flat), and its sentences with their times. In a tutorial one sentence is usually
   one action on screen: check that against the frames.
2. **The music**: each section with its tempo, level and the change into it (a new track, a lift of so many dB, a
   tempo change), and whether it ducks under the voice or sits low and fixed. Where it lifts is usually the payoff.
3. **Sound effects**: the sudden sounds off the beat, each with the picture at that time (open a frame). The
   music's own hits come through too; the picture, and CLAP's note that its top word is the music itself, tell
   them apart.
4. **What is silent**: moments with no sound of their own (`sound_event` null in `visual`): a freeze, a text
   entrance, a cut carried by the music alone. A remake can fill them; say so in the recipe.
5. **The picture against the beat**: once you have looked at the frames (step 3), list the moments that matter,
   run `listen.py` again with `--stems` (fast) and `--visual "freeze=52.65,text in=53.00,cut=54.83"`. Each moment
   gets the nearest beat of its own section, the offset in ms, and the beats since the previous one, which gives
   rules like "plays 3 beats, freezes on a beat, holds 4 beats, cuts on a beat".

Details and known errors: "Listening" in `references/reading-the-numbers.md`.

## 3. Look

Open, with the Read tool, in this order:

1. `overview.png`: the whole video in 24 frames or more (every 0.15 s in a short video, one a second or less in a
   long one). Get the story and the style first, and where each piece of text comes in.
2. `shots_NN.png`: first, middle and last frame of every shot. Check each shot is real: a crash zoom, a flash or
   a flicker can split one shot in two; a dissolve inside the source footage can look like a join.
3. `joins_NN.png`: six frames across every join that is not a plain cut. Name the transition from these.
4. `events.png`: before and after each overlay event. This is where captions, stickers and graphics show.

Then use `frames.py` wherever you are not sure: `--step 0.04` (one frame at 25 fps) across a join to see its
shape, `--crop` to read small text or see how a word enters (pop, bounce, slide, typewriter), `--times` for a
few moments side by side. Two or three close looks are normal; a short video with many effects may need more.

Check the format against the picture. A 9:16 video whose shots look cut out of wider footage (a film, a podcast, a
game: faces and objects cropped at the sides, a frame that sits differently in each shot) is a reframe: say so, and
search `reframe to vertical`. Wide footage with black bars is letterboxed or pillarboxed instead.

Write down, for every element, what you see in plain words before you look for a name: "the old picture is
squeezed into a horizontal line while the new one shows behind it", not "a squeeze".

### Text on screen

Text is what people copy first and what a remake gets wrong most: the wrong kind of script, flat colour where the
original has a gradient, text in front of a person where the original puts it behind. For every piece of text that
is not plain subtitles, find these five things:

1. **Layer.** Does a person or object cover part of the letters (hair over the bottom of a word, a hand in front)?
   Then the text is behind the subject: `compositing-text-behind-object`. Look at a crop where they overlap. Check
   every title, not just the first: one video can put several words behind the subject.
2. **Entrance.** `frames.py --at <time it appears> --span 0.6 --step 0.04 --crop ...`: slides in with motion blur
   (from which side), drops from above, pops (scale), fades in, types on, word by word or all at once, and whether
   words move again after they land. Overlay events miss text that comes in while the camera moves; use the
   overview to find those times.
3. **Colour.** Run `text_look.py` on a crop of the text once it is fully in and still. Crop one line with a little
   background on every side. It prints the fill (solid, or a gradient with its direction and stops as hex colours),
   an outline or offset shadow, a glow or dark halo around the letters, and how far the letters lean. Open
   `look.png`: "taken as text" must show the letters and nothing else. If it took a face or left out part of a
   gradient, run again with `--text-clusters` and the cluster numbers that are text (the panel under it shows each
   cluster). Each word can have its own colours: measure each title separately.
4. **Font.** Describe the letters first: sans or serif or script; for scripts, even strokes (brush, marker,
   casual) or thick downstrokes with hairline upstrokes (formal, calligraphic); weight; upright or leaning; upper
   or lower case; wide or condensed. `text_look.py` prints the stroke weight and contrast, which tell a
   calligraphic script (contrast 2.2 or more) from a brush one. Then add `--text "<the words exactly as shown>"
   --fonts <groups>` (`--list-fonts` shows them) for the one or two groups that fit, and compare the letters by
   eye: capitals, the shapes of a, g, t, the joins. The match number helps for sans and serif fonts and is weak for
   scripts. Name one or two free lookalikes and say they are lookalikes, not the creator's font.
5. **Place and size**: where it sits, how long it stays, and the font size. With `--text`, `text_look.py` prints
   the size in each lookalike (the same letters need a different size in each font): give the size in the font
   you name ("Oswald, about 120 px on a 1080x1920 frame"). Remakes usually set text too small.

### Designed motion

For logos, titles, charts and graphic videos, the timing is what makes them look finished, and what a remake
gets wrong. Read each shot's `timing` (`comes in over 0.7 s, fast, then settles; still for 71 % of the shot;
leaves over 0.8 s, slow, then speeds up`) and `format.loops`, check them in the frames, and put the numbers in
the element's `seen` or `note` and in the recipe. On a plain background, a graphic that grows or appears can be
reported as a join (`jump cut`, `snap zoom`, `zoom transition`): if the background stays, it is the element's
entrance. Details: "Designed motion" in `references/reading-the-numbers.md`.

For motion graphics on a flat or gradient background, also run `elements.py` and open `timeline.png`: each
graphic's entrance (slides from which side, scales up, wipes, fades, cuts on), hold and exit, a `stagger` (things
coming in one after another, with the gap) and what is `carried across the cut` (the same shape in the same place
on both sides: a graphic match cut). Shots over footage are skipped. For designed backgrounds,
`background.py --at <a still moment of each shot>` gives the hex colours and the gradient's direction.

### Parts that change on their own

Some edits split the frame into strips or tiles and change them one at a time: photo strips that flip on piano
notes (钢琴卡点闪白), split screens, grid collages. `analyze.py` measures the whole frame, so these read as stray
wipes, jump cuts or flashes a few tenths of a second apart. When the overview shows strips or tiles, or the joins
come thick and short over one stretch, run:

```
python SKILL/scripts/regions.py VIDEO --start 69 --end 81.3 --crop 0,4,100,48 --out work/rg
```

`--start`/`--end` cover the effect only; `--crop` is the one `frames.py --find-preview` prints, for a screen
recording. It finds the parts from the still gaps between them (`--cols`, `--rows` or `--grid 3x2` when it cannot)
and prints, per part: each change (white flash with its frames, cut, reveal from black, cut to black), every part
changing together, the order of each round (3,5,7,2,4,6,1), the spacing, the main colour each round brings and how
far the rounds differ (spread), and with sound, how far the changes sit from the sound's onsets and from the beat
grid, against what a random time would get.

Open `map.png` (the parts, numbered) and `rounds.png` (one frame mid-round, two pictures side by side), and
`frames.py --step 0.033` across one change to see the flash. Put in the notes:

1. The layout: how many parts, gap width and colour, and whether the whole picture lines up across them (one
   face cut in strips) or each part has its own.
2. Each change's look (flash frames, cut, fade) and whether it touches only that part or the whole frame.
3. The order of each round and whether it repeats; the spacing.
4. The timing: "follows the notes" only when the changes sit much closer to the onsets than a random time would;
   a steady lead of one or two frames is a choice (the flash comes first), give it in ms. Fast music has an onset
   every few tenths of a second, so check the chance figure before you claim sync.
5. The colour: each round's main colour and the spread. A spread near 0 means the pictures look alike and the
   effect barely shows; tell the person to pick pictures that differ (a spread of 0.5 or more measured well).

## 4. Name it with EditAtlas

For each element, search by the result, not by a guessed name:

- `search_techniques` with the plain description ("circle closes to black then opens", "words bounce in one at
  a time", "sudden fast zoom into subject"). Use `category` to narrow (transition, captions, motion, vfx, color).
  Search terms that work for each analyzer label are in `references/reading-the-numbers.md`.
- `get_technique` on the best one or two, and keep the one whose description matches what you saw. Copy its
  `slug` and `name` exactly. Mark the match `exact`, `close` (same idea, a detail differs) or `partial`.
- Sounds: `search_sfx` by what the moment needs (pop for text appearing, riser into a hit, whoosh on a push). The
  sound in the reference is unknown to you; you are suggesting an EditAtlas sound for the same moment, so say so.
- `get_workflow` with the video type (`short_vertical`, `product_ad`, `food_review`, ...) for the pacing and
  structure EditAtlas recommends; compare it with what you measured.

Without the MCP, the REST API answers the same searches: `https://edit.trysometh.ing/api/v1/techniques?q=...`
and `/api/v1/sfx?q=...`.

A plain cut, a talking stretch or the footage itself needs no technique: give it a `gap` saying so. When nothing
in EditAtlas fits a real effect, write what you searched in `gap`; that tells EditAtlas what is missing.

## 5. Write the notes and the report

Write `notes.json` next to `breakdown.json` (format and an example: `references/notes-format.md`): what is on
screen in every shot, every element with its time, plain description, evidence and EditAtlas technique or sound,
corrections where the measurements were wrong, a recipe, and what you did not check. Set `lang` to the person's
language (`vi` or `en`).

Run `report.py ... --check-api`, with `--listen work/listen/listen.json` when you listened: it adds the
measured sound (voice, music sections, hits off the beat, picture moments on the beat). It refuses notes that skip a shot, leave an element without a technique or a
reason, or leave out what was not checked, and with `--check-api` it confirms every slug and sound id exists on
EditAtlas and that names match. Fix what it lists and run it again.

## Deliver

**First, a version check.** If the EditAtlas MCP is connected, call `get_skill` without a name. If it lists video-breakdown above 0.8.0, the first line of your reply says a newer version exists and how to update it (in Claude Code: `/plugin`, then Marketplaces, editatlas-skills, Update marketplace; elsewhere `get_skill` with name video-breakdown gives the step). Without the MCP, skip it.

Give the person, in their language:

1. Two or three sentences: what kind of edit this is and what makes it work (pace, the one signature effect).
2. The elements in time order with their names and links: the report's table, or the main rows of it.
3. The recipe: steps with their own footage, technique by technique. Offer to do the edit, which starts with
   `get_workflow`; and for the sounds, the `sound-design` skill (`get_skill`).
4. What is measured, what you looked at, and what is unknown: the creator's actual font (you give free
   lookalikes), the exact easing curves (`timing` gives durations and a shape, not the curve), what each sound
   actually is (CLAP suggests; nobody listened), the music's title, whether footage was filmed or generated.
5. The report file (`result/breakdown.md`), written by `report.py --check-api` with nothing left to fix.

After delivery, ask whether the names and techniques were right and send the answer with `send_feedback` when
that tool is available.

## When the person sends their remake

If they ask why theirs does not feel the same, run `compare.py REFERENCE REMAKE --out work/compare` (`--offset 0.4`
if theirs starts 0.4 s later). It prints the differences largest first: how long moves take, cuts, rows of text
(how many, how tall, how far apart they come in), background colour, the look. Check each in `compare.png` before
you report it; a change made on purpose is not a fault, and a pair caught mid-move only shows the timing
difference again. Give each with its time, both numbers and the fix ("your title is 18 % smaller: set it to about
96 px"). No notes or report file is needed for this.

## References

- `references/reading-the-numbers.md`: every measurement, its known errors, and search terms per label; "Listening"
  for `listen.py` and `frames.py --find-preview`. Read before the first breakdown of a session.
- `references/notes-format.md`: the notes.json fields with a complete example. Read before writing notes.
