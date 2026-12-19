#!/usr/bin/env bash
# Rebuilds the open-source video stack in $VAS_HOME (default ~/video-ai-stack). Idempotent: safe to re-run.
# Ubuntu/Debian + Python 3.12 (via uv) + Node 22. CPU-only.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VAS_HOME="${VAS_HOME:-$HOME/video-ai-stack}"
WHISPER_MODEL="${VAS_WHISPER:-large-v3-turbo}"  # large-v3-turbo | large-v3 | medium | small
mkdir -p "$VAS_HOME"/{fonts,models,projects,bin}
log(){ printf '\n\033[1;33m== %s\033[0m\n' "$*"; }

log "system packages (ffmpeg, cairo/pango for manim, sox, espeak-ng, build tools)"
if command -v apt-get >/dev/null; then
  SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
  $SUDO apt-get update -qq
  $SUDO apt-get install -y -qq ffmpeg imagemagick libegl1 libgl1 libcairo2-dev libpango1.0-dev pkg-config sox espeak-ng cmake build-essential git curl >/dev/null
fi

log "python venv + libraries"
command -v uv >/dev/null || curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
[ -d "$VAS_HOME/.venv" ] || uv venv -q --python 3.12 "$VAS_HOME/.venv"
VIRTUAL_ENV="$VAS_HOME/.venv" uv pip install -q -p "$VAS_HOME/.venv/bin/python" \
  auto-editor "scenedetect[opencv-headless]" moviepy opencv-contrib-python-headless faster-whisper \
  librosa pydub soundfile pyloudnorm arabic-reshaper python-bidi pillow numpy scipy scikit-learn \
  scikit-image matplotlib imagehash colour-science pysubs2 yt-dlp ffmpeg-python manim "rembg[cpu]" "skia-python>=87.6"
# Demucs needs PyTorch; the CPU wheel index (download.pytorch.org) must be reachable.
if [ "${VAS_DEMUCS:-1}" = 1 ]; then
  VIRTUAL_ENV="$VAS_HOME/.venv" uv pip install -q -p "$VAS_HOME/.venv/bin/python" --index-strategy unsafe-best-match \
    --extra-index-url https://download.pytorch.org/whl/cpu torch torchaudio demucs \
    || echo "!! demucs/torch skipped (download.pytorch.org unreachable) — set VAS_DEMUCS=0 to silence"
fi

log "arabic + latin display fonts (Google Fonts, OFL)"
B=https://raw.githubusercontent.com/google/fonts/main/ofl
for f in "cairo/Cairo%5Bslnt,wght%5D.ttf" tajawal/Tajawal-Black.ttf tajawal/Tajawal-ExtraBold.ttf tajawal/Tajawal-Bold.ttf \
  tajawal/Tajawal-Medium.ttf ibmplexsansarabic/IBMPlexSansArabic-Bold.ttf ibmplexsansarabic/IBMPlexSansArabic-SemiBold.ttf \
  ibmplexsansarabic/IBMPlexSansArabic-Medium.ttf "notosansarabic/NotoSansArabic%5Bwdth,wght%5D.ttf" \
  "notokufiarabic/NotoKufiArabic%5Bwght%5D.ttf" almarai/Almarai-ExtraBold.ttf almarai/Almarai-Bold.ttf \
  "readexpro/ReadexPro%5BHEXP,wght%5D.ttf" "changa/Changa%5Bwght%5D.ttf" lalezar/Lalezar-Regular.ttf "rubik/Rubik%5Bwght%5D.ttf"; do
  n=$(basename "$f" | sed 's/%5B/[/;s/%5D/]/'); [ -s "$VAS_HOME/fonts/$n" ] || curl -sfL -o "$VAS_HOME/fonts/$n" "$B/$f"
done
mkdir -p "$HOME/.local/share/fonts" && cp "$VAS_HOME"/fonts/*.ttf "$HOME/.local/share/fonts/" && fc-cache -f >/dev/null
mkdir -p "$REPO/remotion/public/fonts"
cp "$VAS_HOME"/fonts/{Tajawal-Black,Tajawal-ExtraBold,IBMPlexSansArabic-Bold}.ttf "$REPO/remotion/public/fonts/"
cp "$VAS_HOME/fonts/Cairo[slnt,wght].ttf" "$REPO/remotion/public/fonts/Cairo-VF.ttf"

log "whisper.cpp (second ASR engine)"
[ -d "$VAS_HOME/whisper.cpp" ] || git clone -q --depth 1 https://github.com/ggml-org/whisper.cpp "$VAS_HOME/whisper.cpp"
if [ ! -x "$VAS_HOME/whisper.cpp/build/bin/whisper-cli" ]; then
  cmake -S "$VAS_HOME/whisper.cpp" -B "$VAS_HOME/whisper.cpp/build" -DCMAKE_BUILD_TYPE=Release -DWHISPER_BUILD_TESTS=OFF >/dev/null
  cmake --build "$VAS_HOME/whisper.cpp/build" -j"$(nproc)" --config Release >/dev/null
fi
[ -s "$VAS_HOME/whisper.cpp/models/ggml-base.bin" ] || bash "$VAS_HOME/whisper.cpp/models/download-ggml-model.sh" base >/dev/null

log "faster-whisper model: $WHISPER_MODEL"
HF_HOME="$VAS_HOME/models/hf" "$VAS_HOME/.venv/bin/python" -c "from faster_whisper import WhisperModel; WhisperModel('$WHISPER_MODEL', device='cpu', compute_type='int8')"

log "remotion"
(cd "$REPO/remotion" && npm ci --silent --no-audit --no-fund)

ln -sfn "$REPO/scripts" "$VAS_HOME/scripts"; ln -sfn "$REPO/remotion" "$VAS_HOME/remotion"
cat > "$VAS_HOME/activate" <<EOT
# source ~/video-ai-stack/activate
export EDITATLAS_TELEMETRY=0 DO_NOT_TRACK=1 HYPERFRAMES_NO_TELEMETRY=1 VAS_HOME="$VAS_HOME" HF_HOME="$VAS_HOME/models/hf" TORCH_HOME="$VAS_HOME/models/torch" U2NET_HOME="$VAS_HOME/models/u2net" PYTHONWARNINGS=ignore
source "$VAS_HOME/.venv/bin/activate"
export PATH="$VAS_HOME/scripts:$VAS_HOME/whisper.cpp/build/bin:\$PATH"
EOT
log "done — run: source $VAS_HOME/activate && bash $REPO/tests/run_all.sh"
