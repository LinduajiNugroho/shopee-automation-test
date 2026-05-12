#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if ! [[ -S /tmp/.X11-unix/X99 ]]; then
  Xvfb :99 -screen 0 1280x720x24 &
  sleep 0.5
fi
export DISPLAY=:99
source .venv/bin/activate
exec python main.py --login
