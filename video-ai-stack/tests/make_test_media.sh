#!/usr/bin/env bash
# Synthetic 9:16 test clip: Arabic+English TTS with pauses, 120bpm kick, 3 visually distinct scenes.
set -euo pipefail; D="${1:-$PWD/media}"; mkdir -p "$D"; cd "$D"
espeak-ng -v ar -s 140 -w s1.wav "مرحبا بكم في هذا الفيديو"; espeak-ng -v ar -s 140 -w s2.wav "النجاح رحلة وليس وجهة"
espeak-ng -v en -s 150 -w s3.wav "This is the final part of the test"
ffmpeg -v error -y -i s1.wav -f lavfi -t 2.5 -i anullsrc=r=22050:cl=mono -i s2.wav -f lavfi -t 2.5 -i anullsrc=r=22050:cl=mono -i s3.wav \
  -filter_complex "[0][1][2][3][4]concat=n=5:v=0:a=1[a]" -map "[a]" -ar 48000 speech.wav
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 speech.wav); T=$(python3 -c "print($DUR/3)")
ffmpeg -v error -y -f lavfi -i "sine=f=60:d=0.08,apad=pad_dur=0.42" -t 0.5 kick.wav
ffmpeg -v error -y -stream_loop -1 -i kick.wav -t "$DUR" -af volume=0.6 beat.wav
ffmpeg -v error -y -f lavfi -i "anoisesrc=d=0.4:c=pink,afade=t=out:d=0.4,highpass=f=800" whoosh.wav
ffmpeg -v error -y -f lavfi -i "testsrc2=s=1080x1920:r=30:d=$T" -f lavfi -i "color=c=0x2255aa:s=1080x1920:r=30:d=$T" \
  -f lavfi -i "mandelbrot=s=1080x1920:r=30" -i speech.wav -i beat.wav \
  -filter_complex "[2]trim=duration=$T,setpts=PTS-STARTPTS[m];[0][1][m]concat=n=3:v=1:a=0,format=yuv420p[v];[3][4]amix=inputs=2:duration=first:normalize=0[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -preset veryfast -crf 23 -c:a aac -shortest test_clip.mp4
echo "$D/test_clip.mp4"
