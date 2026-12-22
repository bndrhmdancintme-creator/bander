#!/usr/bin/env bash
# Download everything an edit needs ahead of time: the venv, the face detector and the default speech model.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
bash "$HERE/setup.sh"
"${EDIT_SQUAD_CACHE:-$HOME/.cache/edit-squad}/venv/bin/python" - "$HERE" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from words import MODELS
from faster_whisper import download_model
repo, rev = MODELS["turbo"]
print("speech model:", download_model(repo, revision=rev))
PY
