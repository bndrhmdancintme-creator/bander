#!/usr/bin/env bash
# Smoke-tests every tool in the stack. Requires: source ~/video-ai-stack/activate
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; W="${VAS_HOME:?source activate first}/tests"; O="$W/out"; M="$W/media"
mkdir -p "$O"; [ -s "$M/test_clip.mp4" ] || bash "$REPO/tests/make_test_media.sh" "$M" >/dev/null
T="$M/test_clip.mp4"; S="$REPO/scripts"; pass=0; fail=0
t(){ local name="$1"; shift; if out=$("$@" 2>&1); then echo "PASS  $name  $(echo "$out" | tail -1 | cut -c1-110)"; pass=$((pass+1)); else echo "FAIL  $name"; echo "$out" | tail -5; fail=$((fail+1)); fi; }
t ffmpeg-libs    bash -c "ffmpeg -hide_banner -buildconf | grep -c -E 'enable-(libx264|libx265|libass|libharfbuzz|libfreetype|libvpx|libfribidi)\$' | grep -q 7 && echo 7/7 libs"
t scenedetect    python "$S/scenes.py" "$T" --out "$O/cuts.json"
t auto-editor    bash -c "auto-editor '$M/speech.wav' --margin 0.15s -o '$O/speech_cut.wav' --no-open >/dev/null && ffprobe -v error -show_entries format=duration -of csv=p=0 '$O/speech_cut.wav'"
t moviepy+cv2    python -c "from moviepy import VideoFileClip;import cv2;c=VideoFileClip('$T');c.subclipped(0,1).write_videofile('$O/mp.mp4',logger=None);print(c.size,cv2.__version__)"
t librosa        python "$S/audio_analyze.py" "$T" --out "$O/audio.json"
t faster-whisper python "$S/transcribe.py" "$M/speech.wav" --out "$O"
t whisper.cpp    bash -c "ffmpeg -v error -y -i '$M/speech.wav' -ar 16000 -ac 1 '$O/s16.wav' && whisper-cli -m '$VAS_HOME/whisper.cpp/models/ggml-base.bin' -f '$O/s16.wav' -l en -np -nt | tail -1"
t arabic-pillow  python "$S/arabic_text.py" 'النجاح رحلة' "$O/ar.png"
t libass-arabic  bash -c "python -c \"import pysubs2;s=pysubs2.load('$O/speech.ass');s.events=[pysubs2.SSAEvent(start=0,end=2000,text='النجاح رحلة وليس وجهة')];s.save('$O/ar.ass')\" && ffmpeg -v error -y -ss 1 -i '$T' -frames:v 1 -vf 'ass=$O/ar.ass:fontsdir=$VAS_HOME/fonts' '$O/ass_ar.png' && echo ok"
t sfx+duck+lufs  python "$S/sfx_mix.py" "$T" "$O/mixed.mp4" --sfx "$M/whoosh.wav@4.5:-3" --music "$M/beat.wav:-12" --lufs -14
t ref-analyze    bash -c "python '$S/ref_analyze.py' '$T' --out '$O/ref' | tail -1"
t color-match    python "$S/color_match.py" "$T" "$T" "$O/m.cube" --apply "$T" "$O/graded.mp4"
t manim-arabic   bash -c "cd '$O' && manim -ql --format=mp4 -o manim_ar '$REPO/tests/manim_arabic.py' T --media_dir '$O/manim' 2>&1 | grep -q Rendered && echo rendered"
t remotion-mp4   bash -c "cd '$REPO/remotion' && npx remotion render src/index.ts ArabicTitle '$O/title.mp4' --log=error && echo ok"
t remotion-4444  bash -c "cd '$REPO/remotion' && npx remotion render src/index.ts ArabicTitleOverlay '$O/ov.mov' --codec=prores --prores-profile=4444 --pixel-format=yuva444p10le --image-format=png --log=error && ffprobe -v error -select_streams v -show_entries stream=pix_fmt -of csv=p=0 '$O/ov.mov'"
t remotion-webm  bash -c "cd '$REPO/remotion' && npx remotion render src/index.ts ArabicTitleOverlay '$O/ov.webm' --codec=vp9 --pixel-format=yuva420p --image-format=png --log=error && echo ok"
t demucs         bash -c "ffmpeg -v error -y -i '$T' -vn -ar 44100 -ac 2 '$O/mix.wav' && TORCH_HOME=$VAS_HOME/models/torch demucs --two-stems=vocals -n htdemucs -o '$O/stems' '$O/mix.wav' >/dev/null 2>&1 && ls '$O/stems/htdemucs/mix' | tr '\\n' ' '"
echo; echo "passed $pass  failed $fail"
