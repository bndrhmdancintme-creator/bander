#!/usr/bin/env bash
# 1218 — full build, voice -> finished 9:16 film. Run from anywhere:
#
#   ./film-1218/build.sh                          # no voice yet: board + 1218 typography + SFX/drone bed
#   ./film-1218/build.sh --voice /path/1218.mov   # with your voice (any audio/video file ffmpeg reads)
#   ./film-1218/build.sh --voice 1218.mov --words new_whisperx.json   # a NEW recording: re-time everything
#   ./film-1218/build.sh --skip-board             # reuse out/board_1080x1920.mp4 (only audio/typography changed)
#
# Stages (each can be re-run on its own, see README.md):
#   1 align     beats.txt + word timestamps -> audio/timing.json, beats.json, script.json, out/1218.srt
#   2 board     cinematic-film engine (Skia) renders the camera move over the wall  -> out/board_1080x1920.mp4
#   3 sfx       skill cue list (thinned) + 1218 stem (boom / whoosh / riser / drone + bed)
#   4 mix       voice (if any) at -16 LUFS, effects ducked under it by sidechain, master -15 LUFS / -1.5 dBTP
#   5 finish    1218 typography band composited in the safe zone -> out/1218_final[_voice].mp4
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SK="$HERE/../.agents/skills/cinematic-film/scripts"
cd "$HERE"
VOICE=""; WORDS=""; SKIP_BOARD=0; CRF=18
while [ $# -gt 0 ]; do
  case "$1" in
    --voice) VOICE="$2"; shift 2;;
    --words) WORDS="$2"; shift 2;;
    --skip-board) SKIP_BOARD=1; shift;;
    --crf) CRF="$2"; shift 2;;
    *) echo "unknown option $1"; exit 2;;
  esac
done
DUR=219.0333
if [ -n "$VOICE" ]; then
  DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VOICE")
fi

echo "== 1 align (duration $DUR s)"
python3 tools/align.py --duration "$DUR" ${WORDS:+--words "$WORDS"}

echo "== 2 board"
if [ "$SKIP_BOARD" = 0 ] || [ ! -f out/board_1080x1920.mp4 ]; then
  python3 "$SK/prep_assets.py" --project . >/dev/null
  python3 "$SK/render.py" --project . --size 1080x1920 --crf "$CRF" --out out/board_1080x1920.mp4 2>&1 | grep -v Fontconfig
fi

echo "== 3 sfx"
python3 tools/sfx1218.py
python3 "$SK/render.py" --project . --cues --size 540x960 2>&1 | grep -v Fontconfig | tail -1
python3 tools/thin_cues.py
python3 "$SK/build_sfx.py" --project . | tail -1

echo "== 4 mix"
FX='[1:a]volume=-8dB[s];[2:a]volume=0dB[k];[s][k]amix=inputs=2:normalize=0[fx]'
if [ -n "$VOICE" ]; then
  ffmpeg -v error -y -i "$VOICE" -vn -ac 2 -ar 48000 -af "highpass=f=70,loudnorm=I=-16:TP=-2:LRA=9" audio/voice.wav
  ffmpeg -v error -y -i audio/voice.wav -i audio/sfx.wav -i audio/sfx1218.wav -filter_complex \
    "$FX;[0:a]asplit=2[v][sc];[fx][sc]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=320:makeup=1[duck];\
[v][duck]amix=inputs=2:normalize=0:duration=first,afade=t=out:st=$(python3 -c "print(max(0,$DUR-2.5))"):d=2.5,\
loudnorm=I=-15:TP=-1.5:LRA=11[a]" -map "[a]" -ar 48000 -c:a pcm_s16le audio/mix.wav
  OUT=out/1218_final_voice.mp4
else
  ffmpeg -v error -y -f lavfi -t "$DUR" -i anullsrc=r=48000:cl=stereo -i audio/sfx.wav -i audio/sfx1218.wav -filter_complex \
    "$FX;[fx]atrim=0:$DUR,loudnorm=I=-22:TP=-2:LRA=11[a]" -map "[a]" -ar 48000 -c:a pcm_s16le audio/mix.wav
  OUT=out/1218_final_no_voice.mp4
fi

echo "== 5 finish -> $OUT"
BAND_Y=$(python3 -c "import sys; sys.path.insert(0,'tools'); import overlay1218 as o; print(o.BAND_Y)")
BAND_H=$(python3 -c "import sys; sys.path.insert(0,'tools'); import overlay1218 as o; print(o.BAND_H)")
python3 tools/overlay1218.py beats.json src/Tajawal-Black.ttf 0 "$DUR" | \
ffmpeg -v error -stats -y -i out/board_1080x1920.mp4 \
  -f rawvideo -pix_fmt rgba -s 1080x"$BAND_H" -r 30 -i - -i audio/mix.wav \
  -filter_complex "[0:v][1:v]overlay=0:$BAND_Y:eof_action=pass:format=auto,format=yuv420p[v]" \
  -map "[v]" -map 2:a -c:v libx264 -preset medium -crf "$CRF" -profile:v high -movflags +faststart \
  -c:a aac -b:a 256k -shortest "$OUT"
ffmpeg -v error -y -i "$OUT" -vf scale=540:-2 -c:v libx264 -crf 28 -c:a aac -b:a 128k "${OUT%.mp4}_preview.mp4"
echo "done: $OUT  (+ out/1218.srt, ${OUT%.mp4}_preview.mp4)"
