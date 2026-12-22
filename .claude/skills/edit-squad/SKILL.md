---
name: edit-squad
description: Runs Bander's editing agent squad on real footage - word-safe cutting, face-tracked 9:16 framing, skin-safe LUT grading, SFX, wind cleanup, loudness and SRT - with one cached command and no AI voice or face generation. Use to edit a talking-head clip or reel end to end ("سوي مونتاج لهذا المقطع", "edit this reel", "run the squad"). For a single small operation use ffmpeg-skill directly.
---

# Edit squad

One job file in, one finished video out. Rendering uses no LLM calls; agents only make choices.

`S=.claude/skills/edit-squad/scripts` (run from the repo root)

## Run

1. Setup, once per container: `bash $S/prewarm.sh` (tools and the 1.6 GB `turbo` speech model; instant when already cached). Use `setup.sh` alone if you will not transcribe.
2. `python3 $S/squad.py init FOOTAGE -o projects/NAME/job.json`, then the draft: `python3 $S/squad.py run projects/NAME/job.json`.
3. **Exit 0: every gate passed. Stop unless the user wants something the draft lacks.** Exit 2: a gate failed; start only the agent that owns it. Exit 1: error.
4. Otherwise start `agent-cutter` if the cut needs work and re-run. With the cut locked, start only the needed ones of `agent-framer`, `agent-colorist`, `agent-sfx`, `agent-sound-design` in parallel. Each writes only `job.d/<name>.json`; the runner refuses keys an agent does not own.
5. Re-run once. Unchanged stages come from the cache.
6. Look at one contact sheet: `python3 .claude/skills/ffmpeg-skill/scripts/look.py OUTPUT --tiles 3x2 --safe reels`.
7. Give the user the video, the SRT, what a person must still check (listen to the mix, read the SRT) and the memo from `agent-optimizer`.

| Gate in `qa` | Owner | Fails when |
|---|---|---|
| `words_kept` | cutter | a transcribed word would be cut (stops before rendering) |
| `framing` | framer | face leaves the crop, or over 10% of movement is outside it |
| `color` | colorist | skin hue moves over 6 degrees, or the look clips too much |
| `sfx` | sfx | a cue names a sound that does not exist |
| `loudness` | sound-design | over 0.5 LU from target, or true peak over the ceiling |
| `platform`, `delivery` | main session | wrong shape, length or codec for the destination |

## Job keys

`language` ar, `asr_model` turbo (`base` for a fast draft) · `cut` {enabled, threshold, min_silence, margin} · `frame` {mode: track, blur, center, none; aspect; width} · `grade` {recipe: clean-warm, bw-master or a path; strength} · `sfx` [{t, sound, gain}] · `wind` auto or false · `voice` null · `music` {file, volume, fade_out} · `loudness` {lufs, tp} · `captions` {burn: false} · `platform` reels, tiktok, shorts, ... or null · `quality` CRF 16

## Locks

- The person's voice and face are never generated, cloned, converted, retouched or replaced, by these scripts or by any connected tool.
- Captions are a separate `.srt`. Burn them in only when the user asks (`captions.burn`).
- Sources are never overwritten. Music comes from the user or a licensed source.
- Before adding a third-party skill, follow "How to add a skill" in `SKILLS_LOCK.md`.

## Limits

- The word guard protects words the transcript contains. A word the model never heard is protected only by the silence threshold.
- `motion_inside` measures movement, not hands. Look at the frames.
- For the glitch and B-roll look, use `style-engine/` on the squad's output.
- After any change to these scripts: `python3 $S/smoke.py` (about 20 s).
