#!/usr/bin/env bash
# ═════════════════════════════════════════════════════════════════════════════
# 📡 PIRATE TV TOWER · 1-LINER BOOTSTRAPPER (tv-seed.sh)
# Spin up a zero-CPU 24/7 synchronized TV channel on any Pi, Debian PC, or Mac:
#   curl -fsSL https://raw.githubusercontent.com/pibulus/pirate-tv/main/tv-seed.sh | bash
# ═════════════════════════════════════════════════════════════════════════════
set -eo pipefail

DEST="${HOME}/.pirate-tv-kit"
mkdir -p "$DEST/vendor"

BASE_URL="${PIRATE_TV_ORIGIN:-https://raw.githubusercontent.com/pibulus/pirate-tv/main}"

echo "📡 Downloading Pirate TV Tower cartridge..."
for f in pirate-tv.sh station_builder.py README.md vendor/hls.min.js; do
  curl -fsSL "${BASE_URL}/${f}" -o "${DEST}/${f}"
done
chmod +x "${DEST}/pirate-tv.sh" "${DEST}/station_builder.py"

if [[ -r /dev/tty ]]; then
  exec bash "${DEST}/pirate-tv.sh" "$@" </dev/tty
else
  exec bash "${DEST}/pirate-tv.sh" "$@"
fi
