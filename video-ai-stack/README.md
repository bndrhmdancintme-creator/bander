# video-ai-stack

Open-source, CPU-only video editing, motion-graphics and audio-post toolkit for an AI editing agent.
Code lives here; heavy, rebuildable assets (venv, models, fonts, whisper.cpp build) live in `~/video-ai-stack`.

```bash
bash video-ai-stack/setup.sh            # idempotent install/rebuild (VAS_WHISPER=small for a lighter model)
source ~/video-ai-stack/activate        # venv + PATH + HF cache
bash video-ai-stack/tests/run_all.sh    # smoke-tests every tool
```

## What's installed

| Area | Tools |
|---|---|
| Core engine | FFmpeg 6.1 (x264, x265, libass, HarfBuzz, FriBidi, FreeType, libvpx, SVT-AV1, ProRes, vidstab, zimg), Auto-Editor, PySceneDetect, MoviePy 2, OpenCV 5 |
| Motion graphics | Remotion 4 (React; 1080×1920 @30fps; MP4, ProRes 4444 + WebM VP9 with alpha), Manim, Pillow + libraqm (native Arabic shaping), arabic-reshaper + python-bidi (fallback) |
| Fonts | Tajawal (Medium→Black), Cairo VF, IBM Plex Sans Arabic, Noto Sans/Kufi Arabic, Almarai, Readex Pro, Changa, Lalezar, Rubik |
| Audio intelligence | faster-whisper (word timestamps; ar/en), whisper.cpp, librosa, pydub, pyloudnorm, SoX; Demucs (htdemucs, CPU torch) |
| Reference/grade | `ref_analyze.py`, `color_match.py` (.cube LUT → ffmpeg `lut3d`), colour-science, imagehash, yt-dlp |
| Agent skills | Official Remotion skills in `../.claude/skills/remotion-*` |

## Scripts (`scripts/`)

| Script | Does |
|---|---|
| `transcribe.py IN [--lang ar] [--model large-v3-turbo] [--no-vad]` | Filters known Whisper hallucinations (e.g. "ترجمة نانسي قنقر"); JSON with word timestamps + `.srt` + 9:16 `.ass` captions (Tajawal, RTL-shaped by libass) |
| `scenes.py IN [--split DIR]` | Cut list, shot-length stats, optional split into clips |
| `audio_analyze.py IN` | Tempo, beats, onsets, energy peaks, integrated LUFS, non-silent ranges |
| `sfx_mix.py VIDEO OUT --sfx a.wav@1.2:-3 … --music bed.mp3:-18 --lufs -14` | Place SFX, sidechain-duck music under dialogue, two-pass loudnorm |
| `arabic_text.py "نص" out.png [--font] [--size] [--stroke]` | Transparent PNG of correctly shaped Arabic |
| `ref_analyze.py REF.mp4` | Pacing (cuts/min, shot lengths, cut-on-beat ratio), per-shot grade (luma, contrast, black/white points, saturation, warmth/tint, 5-colour palette), motion energy, loudness/tempo, contact sheet |
| `color_match.py SRC REF out.cube [--apply in out]` | Builds a LUT that moves SRC's tone curve and colour balance toward REF |

Jump cuts: `auto-editor in.mp4 --margin 0.15s -o out.mp4`.

## Remotion (`remotion/`)

Effects in `src/fx.tsx`: `SlideUp`, `ScalePop` (spring overshoot), `LightSweep` (specular band clipped to glyphs), `LBrackets` (corner brackets that draw in and fit the parent box).
Compositions: `ArabicTitle` (opaque) and `ArabicTitleOverlay` (transparent).

```bash
cd remotion
npx remotion render src/index.ts ArabicTitleOverlay out.mov --codec=prores --prores-profile=4444 --pixel-format=yuva444p10le --image-format=png
npx remotion render src/index.ts ArabicTitleOverlay out.webm --codec=vp9 --pixel-format=yuva420p --image-format=png
npx remotion render src/index.ts ArabicTitle out.mp4 --props='{"title":"…","subtitle":"…","accent":"#FFC83D","transparent":false}'
```

`remotion.config.ts` uses the pre-installed Chromium headless shell (`REMOTION_CHROME` overrides the path), because remotion.media is not reachable here.

## Known limits

- No GPU: default ASR model is large-v3-turbo (int8, ~1.6 GB). Use `--model large-v3` for maximum accuracy (slower) or `small` for speed.
- Demucs needs download.pytorch.org and download-r2.pytorch.org (now allowed in the "bander" environment). PyPI torch would pull ~3 GB of CUDA libraries.

## GSAP (`gsap-kit/`)

`render.mjs` seeks a paused GSAP timeline (`window.TL`) frame by frame in headless Chromium and pipes PNGs into ffmpeg:
`cd gsap-kit && npm ci && node render.mjs title.html out.mp4 30`. `title.html` is a 9:16 Arabic title (SplitText by words, so letters stay joined).
Playwright is pinned to 1.63 to match the pre-installed browser. Return nothing from `page.evaluate` (a GSAP timeline or FontFaceSet cannot be serialized and hangs).
