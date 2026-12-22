#!/usr/bin/env bash
# One-time (per container) setup. Idempotent; about 10 s when uncached. No sudo, nothing outside the cache dir.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
CACHE="${EDIT_SQUAD_CACHE:-$HOME/.cache/edit-squad}"
mkdir -p "$CACHE/models"
for t in ffmpeg ffprobe python3 node; do command -v "$t" >/dev/null || { echo "missing: $t" >&2; exit 1; }; done
LOCK_SHA="$(sha256sum "$HERE/requirements.lock" | cut -d' ' -f1)"
if [ "$(cat "$CACHE/venv/.lock-sha" 2>/dev/null || true)" != "$LOCK_SHA" ]; then
  if command -v uv >/dev/null; then
    [ -x "$CACHE/venv/bin/python" ] || uv venv -q "$CACHE/venv"
    uv pip install -q --require-hashes --python "$CACHE/venv/bin/python" -r "$HERE/requirements.lock"
  else
    [ -x "$CACHE/venv/bin/python" ] || python3 -m venv "$CACHE/venv"
    "$CACHE/venv/bin/python" -m pip install -q --require-hashes -r "$HERE/requirements.lock"
  fi
  echo "$LOCK_SHA" > "$CACHE/venv/.lock-sha"
fi
# YuNet face detector (MIT, 230 KB ONNX), verified by checksum
M="$CACHE/models/yunet.onnx"; SHA=8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4
ok() { echo "$SHA  $1" | sha256sum -c --status 2>/dev/null; }
if ! ok "$M"; then
  curl -fsSL -o "$M.part" https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
  ok "$M.part" || { rm -f "$M.part"; echo "yunet.onnx checksum mismatch" >&2; exit 1; }
  mv "$M.part" "$M"
fi
echo "ready: $CACHE"
