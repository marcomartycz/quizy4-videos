#!/bin/sh
# setup.sh – einmal pro neuer Sitzung: Abhängigkeiten prüfen/installieren (dauert ~30 s)
set -e
cd "$(dirname "$0")"
python3 -c "import numpy, cv2, PIL" 2>/dev/null || pip install -q --break-system-packages numpy opencv-python-headless pillow
command -v ffmpeg >/dev/null || { echo "ffmpeg fehlt"; exit 1; }
command -v rsvg-convert >/dev/null || (apt-get install -y -q librsvg2-bin >/dev/null 2>&1 || echo "Hinweis: rsvg-convert fehlt – neue Emojis können nicht extrahiert werden")
[ -f node_modules/@svgmoji/noto/sprites/all.svg ] || npm install --silent --no-save @svgmoji/noto@3.2.0 >/dev/null 2>&1 || echo "Hinweis: Emoji-Paket nicht installiert – nur vorhandene Emojis nutzbar"
fc-list | grep -qi "NotoSansCJK\|DejaVuSans-Bold" || echo "Hinweis: Schrift NotoSansCJK/DejaVu fehlt"
mkdir -p ../jobs
python3 -c "import sys; sys.path.insert(0,'engine'); import quiz_v4, thumbnail, tierbild, flaggen; print('autopilot bereit')"
