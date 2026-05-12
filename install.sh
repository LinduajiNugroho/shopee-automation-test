#!/usr/bin/env bash
set -euo pipefail

# Install Shopee flash sale bot on Ubuntu Server LTS.
# Usage: sudo bash install.sh   OR   bash install.sh (without systemd copy)

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

echo "[1/6] APT update & base packages"
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv python3-pip curl ca-certificates fonts-liberation libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2 libpango-1.0-0 libcairo2 xvfb

echo "[2/6] Virtualenv"
if command -v python3.11 >/dev/null 2>&1; then
  PY="python3.11"
else
  PY="python3"
fi
"$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip wheel
pip install -r requirements.txt

echo "[3/6] Playwright Chromium"
python -m playwright install chromium
python -m playwright install-deps chromium || true

echo "[4/6] Directories"
mkdir -p cookies logs screenshots

echo "[5/6] Env template"
if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env from .env.example — edit before production run."
fi

echo "[6/6] Optional systemd unit (copy manually)"
echo "  sudo cp deploy/shopee-bot.service /etc/systemd/system/"
echo "  sudo sed -i 's|/opt/shopee-flashsale-bot|$PROJECT_ROOT|g' /etc/systemd/system/shopee-bot.service"
echo "  sudo systemctl daemon-reload && sudo systemctl enable --now shopee-bot.service"

echo "Done. Activate venv: source .venv/bin/activate"
echo "First login (needs display or Xvfb): Xvfb :99 -screen 0 1280x720x24 & export DISPLAY=:99 && python main.py --login"
