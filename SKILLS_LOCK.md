# Skills lock

Vetted 2026-12-22 on Linux, Python 3.13, Node 22, FFmpeg 6.1.1. Smoke tests: **20/20 passed in 18 s** (`python3 .claude/skills/edit-squad/scripts/smoke.py`).

## Installed

| Skill | Source and version | Licence | Purpose | Vetting | Smoke test |
|---|---|---|---|---|---|
| `ffmpeg-skill` | [kajisho5/ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) 4.40.44, commit `6e452fe4f3f1d15787a02c061e4a7736bf1fa2b6` | MIT | Cut, join, J/L-cut, beat snap, crop, LUT, ducking, captions, delivery checks | 18.5k stars, active the same day. Python standard library only. No network calls, no `shell=True`, no `eval`/`exec`; refuses URL inputs and overwriting. Installer, MCP server and repo hooks not installed | 6/6 pass |
| `sfx` | [levyxdev/sfx](https://github.com/levyxdev/sfx) 1.0.0, commit `e45628a034411d644a428d7b59bb75d5130bb25c` | CC0-1.0 | 558 sounds with timing data, voice-aware mixing | New, 0 stars, so its one script was read in full. Downloads only the WAVs a mix uses and checks each SHA-256. **Local change:** download URL pinned from `main` to the commit above | 1/1 pass |
| `procedural-sfx` | [bianbianzhu/procedural-sfx](https://github.com/bianbianzhu/procedural-sfx) commit `5eff10fa85ce0515464fce7ed72696993bcedf12` | MIT | Makes sounds from code when the library lacks one | New, 1 star. Uses numpy, scipy, soundfile. No network. Runs recipe files passed to `--recipes`, so pass only your own. `agents/` folder left out | 1/1 pass |
| `edit-squad` | Written for this repo | - | Runner, cache, word guard, face tracking, LUTs, wind cleanup, gates, memo | Fills gaps no acceptable candidate covered | 12/12 pass, 4 of them checking that bad input is refused or clean input left alone |

Git tree hashes at install, to detect later edits (`git rev-parse HEAD:.claude/skills/<name>`):

```
ffmpeg-skill    9e6fdc3079fcde9c1209b9bb2f09c761973d931e
procedural-sfx  392abe84d8fb7c7df7bc302e160631c4bab51570
sfx             72b0dfdf5ea65d7218d9404e2b58b8629b7eba9d
```

### Runtime downloads (cached in `~/.cache`, never committed)

| Item | Pin | Licence |
|---|---|---|
| Python packages | `edit-squad/requirements.lock`, installed with `--require-hashes` | Mostly permissive; not audited one by one |
| YuNet face detector, 230 KB | SHA-256 `8f2383e4...2552fa4`, checked in `setup.sh` | MIT |
| faster-whisper `turbo` (default), `medium`, `small`, `base` | Hugging Face revision in `words.py` | MIT |

The test clip `edit-squad/fixture/talk3s.mp4` is cut from ffmpeg-skill's demo footage: AI-generated, the person does not exist.

## Rejected or not installed

Cloned and inspected, never run:

| Candidate | Why |
|---|---|
| [Joona-t/gradekit](https://github.com/Joona-t/gradekit) | **Its licence excludes Claude by name.** No code reused; `grade.py` was written independently |
| [KazKozDev/auto-vertical-reframe](https://github.com/KazKozDev/auto-vertical-reframe) | Needs AGPL-3.0 `ultralytics` plus PyTorch, and ships a binary `.pt` model, a format that can run code when loaded |
| [CunFeng-Walton/wide2short](https://github.com/CunFeng-Walton/wide2short) | Same `ultralytics` and PyTorch dependency, built around a GPU |
| [browser-use/video-use](https://github.com/browser-use/video-use) | Transcription requires an ElevenLabs API key and uploads the audio |
| [kurbaitaev/ghost-editor](https://github.com/kurbaitaev/ghost-editor) | B-roll and audit steps use a Gemini key; includes an AI narrator, against the voice lock |
| [nateherkai/herk-edit-kit](https://github.com/nateherkai/herk-edit-kit) | 406 MB; mostly motion graphics; some scripts need outside API keys; includes brand assets not licensed for reuse |
| [Melvynx/video-agent-skills](https://github.com/Melvynx/video-agent-skills) | Bundles a skill that promotes the author's paid course; overlaps with what is installed |
| [Viprasol-Tech/claude-video-editing-skills](https://github.com/Viprasol-Tech/claude-video-editing-skills) | 95 skills, mostly style presets: every description would cost tokens in every session |
| [AndersonAdelino/skills](https://github.com/AndersonAdelino/skills) | Silence cutting duplicates ffmpeg-skill; bundles an unrelated server-deploy skill |
| [flower0wine/sound-effect](https://github.com/flower0wine/sound-effect) | Searches several sound sites with mixed licences; the CC0 library is simpler |
| [WyattBlue/auto-editor](https://github.com/WyattBlue/auto-editor), [slhck/ffmpeg-normalize](https://github.com/slhck/ffmpeg-normalize) | Good tools, but duplicate ffmpeg-skill's silence and loudness tools |

Other search results were passed over on title and description alone and were not inspected.

Already available through your plugins and left alone: `video-editor-pipeline`, `it-reelsmaker`, `whisperx-transcription`, `ffmpeg-media-toolkit`, `hyperframes-video`.

## How to add a skill

1. Clone at a commit into a scratch folder; run nothing.
2. Read the licence text itself, not just GitHub's label.
3. Search for network calls, `shell=True`, `eval`/`exec`, piped installers, binaries, pickled models, hooks and API keys. Read every script that has any.
4. Check it does something the installed skills do not.
5. Copy in only what is needed, pin its downloads, add a smoke test, then add a row and tree hash here.
