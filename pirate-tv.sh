#!/usr/bin/env bash
# ═════════════════════════════════════════════════════════════════════════════
# 📡 PIRATE TV TOWER v1.1 — "ZERO TO 24/7 BROADCAST STATION"
# Standalone cartridge for spinning up an uncensorable, zero-CPU (0.00% CPU!)
# 24/7 synchronized cinema/TV channel with modular aesthetics, keyless IMDb
# metadata, RFC 8216 fMP4 Cloudflare Edge caching, and zero Tailscale.
#
# Usage:
#   bash pirate-tv.sh                                 # Interactive 5-step wizard
#   bash pirate-tv.sh --demo                          # Safe sandboxed test-drive + 16s test reel
#   bash pirate-tv.sh --add-movies [station-dir]      # Slice new movies & refresh IMDb metadata
#   bash pirate-tv.sh --non-interactive [--out <dir>] [--vibe kawaii|hacker|toybrut|arthouse|vapor|solidarity]
# ═════════════════════════════════════════════════════════════════════════════
set -eo pipefail
export PATH="$PATH:/usr/games:/usr/local/bin:/opt/homebrew/bin"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

DEMO_MODE=0
NON_INTERACTIVE=0
ADD_MOVIES_MODE=0
ADD_MOVIES_DIR=""
OUT_DIR=""
CLI_VIBE="vapor"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --demo)
      DEMO_MODE=1
      shift
      ;;
    --non-interactive)
      NON_INTERACTIVE=1
      shift
      ;;
    --out)
      [[ $# -ge 2 && "$2" != --* ]] || { echo "✗ --out requires a folder path"; exit 1; }
      OUT_DIR="$2"
      shift 2
      ;;
    --vibe)
      [[ $# -ge 2 && "$2" != --* ]] || { echo "✗ --vibe requires a preset name"; exit 1; }
      CLI_VIBE="$2"
      shift 2
      ;;
    --add-movies)
      ADD_MOVIES_MODE=1
      if [[ $# -ge 2 && "$2" != --* ]]; then
        ADD_MOVIES_DIR="$2"
        shift 2
      else
        shift
      fi
      ;;
    -h|--help)
      sed -n '2,13p' "$0" | sed 's/^# //'
      exit 0
      ;;
    *)
      shift
      ;;
  esac
done

if [[ "$DEMO_MODE" -eq 1 && -z "$OUT_DIR" ]]; then
  OUT_DIR="${HOME}/.cache/pirate-tv-demo"
fi

rainbow() {
  if command -v lolcat >/dev/null 2>&1; then lolcat -f; else cat; fi
}

banner() {
  local text="$1"
  local font="${2:-slant}"
  if command -v figlet >/dev/null 2>&1; then
    figlet -f "$font" -- "$text" 2>/dev/null | rainbow || figlet -- "$text" | rainbow
  else
    printf "\n═══ %s ═══\n" "$text" | rainbow
  fi
}

rule_bar() {
  printf '━%.0s' {1..72} | rainbow
  printf '\n'
}

# Respect Ctrl+C / Esc (exit code 130) inside gum confirm!
confirm_step() {
  local rc=0
  gum confirm "$@" || rc=$?
  [[ "$rc" -eq 130 ]] && exit 130
  return "$rc"
}

ensure_core_media_tools() {
  local missing=()
  for cmd in python3 ffmpeg ffprobe; do
    command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
  done
  [[ ${#missing[@]} -eq 0 ]] && return 0
  echo "✗ Missing required media tools: ${missing[*]}"
  if [[ "$OSTYPE" == darwin* ]]; then
    echo "  Install with: brew install python ffmpeg"
  else
    echo "  Install with: sudo apt-get update && sudo apt-get install -y python3 ffmpeg"
  fi
  exit 1
}

ensure_interactive_tools() {
  ensure_core_media_tools
  if ! command -v gum >/dev/null 2>&1; then
    if [[ "$OSTYPE" == linux* ]] && command -v apt-get >/dev/null 2>&1; then
      echo "→ gum is needed for the interactive menu. Install gum (+ figlet/lolcat) via apt?"
      read -r -p "  Install now with sudo apt-get? [Y/n] " ans
      if [[ "${ans:-Y}" =~ ^[Yy]$ ]]; then
        sudo mkdir -p /etc/apt/keyrings
        if [[ ! -f /etc/apt/sources.list.d/charm.list ]]; then
          curl -fsSL https://repo.charm.sh/apt/gpg.key | sudo gpg --yes --dearmor -o /etc/apt/keyrings/charm.gpg
          echo "deb [signed-by=/etc/apt/keyrings/charm.gpg] https://repo.charm.sh/apt/ * *" | sudo tee /etc/apt/sources.list.d/charm.list >/dev/null
        fi
        sudo apt-get update -qq
        sudo apt-get install -y -qq gum figlet lolcat curl
      else
        exit 1
      fi
    else
      echo "✗ Missing interactive menu tool: gum"
      echo "  Install on macOS: brew install gum figlet lolcat"
      exit 1
    fi
  fi
}

if [[ "$ADD_MOVIES_MODE" -eq 1 ]]; then
  ensure_core_media_tools
  TARGET_STATION="${ADD_MOVIES_DIR:-$PWD}"
  if [[ ! -f "$TARGET_STATION/build_hls.py" ]]; then
    echo "✗ Could not find build_hls.py in: $TARGET_STATION"
    echo "  Pass your station folder, e.g.: bash pirate-tv.sh --add-movies ~/midnight-ramen-tv"
    exit 1
  fi
  banner "ON THE AIR" "small"
  python3 "$TARGET_STATION/build_hls.py"
  exit 0
fi

if [[ "$NON_INTERACTIVE" -eq 1 ]]; then
  ensure_core_media_tools
  [[ -z "$OUT_DIR" ]] && OUT_DIR="${HOME}/midnight-ramen-tv"
  CFG_JSON=$(python3 -c '
import json, sys
out_dir, vibe = sys.argv[1], sys.argv[2]
print(json.dumps({
  "stationName": "Midnight Ramen TV",
  "callSign": "CH 01",
  "tagline": "24/7 curated cult cinema, anime & late-night transmissions.",
  "vibe": vibe,
  "corners": "default",
  "crt": "default",
  "customAccent": "",
  "customBg": "",
  "supportLabel": "",
  "supportUrl": "",
  "footerText": "Midnight Ramen TV · 24/7 Synchronized Broadcast · Zero Ads · Zero Algorithms",
  "mediaDir": out_dir + "/movies",
  "autoMetadata": True,
  "accessMode": "lan",
  "domain": "",
  "port": 8088
}))
' "$OUT_DIR" "$CLI_VIBE")
  EXTRA_ARGS=()
  [[ "$DEMO_MODE" -eq 1 ]] && EXTRA_ARGS+=(--demo-reel --slice-now)
  python3 "$SCRIPT_DIR/station_builder.py" \
    --config-json "$CFG_JSON" \
    --out "$OUT_DIR" \
    "${EXTRA_ARGS[@]}"
  exit 0
fi

ensure_interactive_tools

clear
banner "PIRATE TV" "slant"
echo "  📡  ZERO TO 24/7 TV STATION  ·  0.00% CPU  ·  NO ALGORITHMS  ·  NO TAILSCALE" | rainbow
rule_bar
echo ""

MODE_NOTE="LIVE STATION BUILD"
[[ "$DEMO_MODE" -eq 1 ]] && MODE_NOTE="SAFE DEMO MODE (sandboxed in $OUT_DIR + 16s test reel)"

gum style \
  --border rounded \
  --border-foreground 212 \
  --padding "1 2" \
  "Welcome to Pirate TV Tower (${MODE_NOTE})." \
  "Turn any folder of .mp4/.mkv movies into a synchronized 24/7 public TV channel" \
  "that runs at 0.00% CPU and survives 5,000+ concurrent viewers on free Cloudflare CDN."

# ── STEP 1/5 · Station Identity & Support Button ─────────────────────────────
echo ""
gum style --foreground 86 "STEP 1/5 · NAME YOUR CHANNEL"

STATION_NAME=$(gum input --header "What is your TV channel called? (Enter for Midnight Ramen TV)" --placeholder "Midnight Ramen TV")
[[ -z "$STATION_NAME" ]] && STATION_NAME="Midnight Ramen TV"

STATION_SLUG=$(printf '%s' "$STATION_NAME" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g')
[[ -z "$STATION_SLUG" ]] && STATION_SLUG="pirate-tv"
if [[ -z "$OUT_DIR" ]]; then
  if [[ "$STATION_SLUG" == *-tv ]]; then
    OUT_DIR="${HOME}/${STATION_SLUG}"
  else
    OUT_DIR="${HOME}/${STATION_SLUG}-tv"
  fi
fi

clear
banner "$STATION_NAME" "small"
rule_bar

CALL_SIGN=$(gum input --header "Corner channel badge (top-right of TV — Enter for CH 01):" --placeholder "CH 01")
[[ -z "$CALL_SIGN" ]] && CALL_SIGN="CH 01"

TAGLINE=$(gum input --header "Short station tagline (optional — press Enter to skip):" --placeholder "24/7 independent cinema, zero ads, synchronized worldwide.")

SUPPORT_LABEL=""
SUPPORT_URL=""
if confirm_step --default=false "Add a charity / mutual-aid / tip button in the top bar?"; then
  SUPPORT_LABEL=$(gum input --header "Button label:" --placeholder "🍉 Support Relief")
  [[ -z "$SUPPORT_LABEL" ]] && SUPPORT_LABEL="Support Channel"
  SUPPORT_URL=$(gum input --header "Link URL:" --placeholder "https://www.pcrf.net/")
fi

# ── STEP 2/5 · Modular Vibe Preset ───────────────────────────────────────────
echo ""
gum style --foreground 86 "STEP 2/5 · PICK YOUR CHANNEL VIBE"
gum style --foreground 245 "Plain CSS variables in public/themes.css — preview any vibe live via ?vibe=kawaii!"

VIBE_CHOICE=$(gum choose \
  --header "Choose your starting aesthetic:" \
  "🌸 kawaii     · Warm strawberry cream, bubblegum + mint, squishy bouncy pills" \
  "💚 hacker     · Neo-futurist obsidian, phosphor matrix green + cyan, razor HUD" \
  "🧸 toybrut    · Soft Neo Toybrut warm paper, creamy cards, chunky tactile borders" \
  "🎞️ arthouse   · Midnight Criterion darkroom, 35mm warm gold, gallery calm" \
  "📼 vapor      · Late-Night 1994 VHS indigo, cathode teal + Prevue amber" \
  "🫒 solidarity · Documentary dispatch, deep olive-slate, emerald & crimson")

VIBE="vapor"
case "$VIBE_CHOICE" in
  🌸*) VIBE="kawaii" ;;
  💚*) VIBE="hacker" ;;
  🧸*) VIBE="toybrut" ;;
  🎞️*) VIBE="arthouse" ;;
  📼*) VIBE="vapor" ;;
  🫒*) VIBE="solidarity" ;;
esac

# ── STEP 3/5 · Movies Folder ─────────────────────────────────────────────────
echo ""
gum style --foreground 86 "STEP 3/5 · WHERE ARE YOUR MOVIES?"
gum style --foreground 245 "Film year, director, cast, synopsis & IMDb badge are fetched automatically (no API key needed)."

DRIVE_OPTS=("${OUT_DIR}/movies (create dedicated station movies folder)")
for cand in "${HOME}/Movies" /media/*/* /mnt/* /Volumes/*; do
  [[ -d "$cand" ]] || continue
  bname=$(basename "$cand")
  [[ "$bname" == "Macintosh HD" || "$bname" == "Preboot" || "$bname" == "Recovery" ]] && continue
  DRIVE_OPTS+=("$cand")
done
DRIVE_OPTS+=("✏️  Type a custom folder path...")

MEDIA_PICK=$(gum choose --header "Pick the folder with your .mp4 / .mkv files:" "${DRIVE_OPTS[@]}")
if [[ "$MEDIA_PICK" == ✏️* ]]; then
  MEDIA_DIR=$(gum input --header "Full path to movies folder:" --placeholder "${OUT_DIR}/movies")
  [[ -z "$MEDIA_DIR" ]] && MEDIA_DIR="${OUT_DIR}/movies"
elif [[ "$MEDIA_PICK" == *" (create dedicated station movies folder)" ]]; then
  MEDIA_DIR="${OUT_DIR}/movies"
else
  MEDIA_DIR="$MEDIA_PICK"
fi
mkdir -p "$MEDIA_DIR"

# ── STEP 4/5 · Honest Domain Guide & Zero-Tailscale Sharing ──────────────────
echo ""
gum style --foreground 86 "STEP 4/5 · HOW WILL PEOPLE TUNE IN? (ZERO TAILSCALE)"

gum style \
  --border rounded \
  --border-foreground 214 \
  --padding "0 2" \
  "🏠 REAL TALK ON DOMAINS: Domain registrars are the sleazy real-estate agents of the web." \
  "Skip GoDaddy & Namecheap ($2 promo bait -> $45 renewal traps + fake privacy upsells)." \
  "👉 Honest pick: https://porkbun.com or Cloudflare Registrar (~$9-$11/yr, free privacy, real prices)."

NET_PICK=$(gum choose \
  --header "Choose your broadcast antenna:" \
  "⚡ Instant Free Public URL (Cloudflare Quick Tunnel — $0, live link in 5 seconds!)" \
  "🌐 My Own Domain on Porkbun + Cloudflare (0.00% CPU + infinite viewer CDN cache!)" \
  "🏠 Home Wi-Fi / LAN Only (watch on phones & TVs at home)")

ACCESS_MODE="lan"
DOMAIN=""
if [[ "$NET_PICK" == ⚡* ]]; then
  ACCESS_MODE="quick-tunnel"
  if ! command -v cloudflared >/dev/null 2>&1; then
    gum style --foreground 214 \
      "  💡 Note: cloudflared isn't installed yet on this machine." \
      "     Install anytime with:  brew install cloudflared   (or: sudo apt install cloudflared)"
  fi
elif [[ "$NET_PICK" == 🌐* ]]; then
  ACCESS_MODE="domain"
  DOMAIN=$(gum input --header "Enter your domain (e.g. midnightramen.tv):" --placeholder "mychannel.tv")
fi

# ── STEP 5/5 · Forge Station & Prepare Broadcast ─────────────────────────────
echo ""
gum style --foreground 86 "STEP 5/5 · FORGING YOUR BROADCAST TOWER -> ${OUT_DIR}"

CFG_JSON=$(python3 -c '
import json, sys
(name, call, tag, vibe, slabel, surl, mdir, amode, dom) = sys.argv[1:10]
print(json.dumps({
  "stationName": name,
  "callSign": call,
  "tagline": tag,
  "vibe": vibe,
  "corners": "default",
  "crt": "default",
  "customAccent": "",
  "customBg": "",
  "supportLabel": slabel,
  "supportUrl": surl,
  "footerText": f"{name} · 24/7 Synchronized Broadcast · Zero Ads · Zero Algorithms",
  "mediaDir": mdir,
  "autoMetadata": True,
  "accessMode": amode,
  "domain": dom,
  "port": 8088
}))
' "$STATION_NAME" "$CALL_SIGN" "$TAGLINE" "$VIBE" "$SUPPORT_LABEL" "$SUPPORT_URL" "$MEDIA_DIR" "$ACCESS_MODE" "$DOMAIN")

BUILD_FLAGS=()
if [[ "$DEMO_MODE" -eq 1 ]]; then
  BUILD_FLAGS+=(--demo-reel)
elif [[ -z "$(find "$MEDIA_DIR" -maxdepth 2 -type f \( -iname '*.mp4' -o -iname '*.mkv' -o -iname '*.mov' -o -iname '*.webm' \) ! -name '.*' -print -quit 2>/dev/null)" ]]; then
  if confirm_step --default=true "Your movies folder is empty right now — generate a 16s retro color-bars test reel so you can tune in immediately?"; then
    BUILD_FLAGS+=(--demo-reel)
  fi
fi

python3 "$SCRIPT_DIR/station_builder.py" \
  --config-json "$CFG_JSON" \
  --out "$OUT_DIR" \
  "${BUILD_FLAGS[@]}"

if [[ -n "$(find "$MEDIA_DIR" -maxdepth 3 -type f \( -iname '*.mp4' -o -iname '*.mkv' -o -iname '*.mov' -o -iname '*.webm' \) ! -name '.*' -print -quit 2>/dev/null)" ]]; then
  if confirm_step --default=true "Prepare your movies for 24/7 broadcast right now?"; then
    python3 "$OUT_DIR/build_hls.py"
  fi
fi

echo ""
banner "ON THE AIR!" "small"
rule_bar
gum style \
  --border double \
  --border-foreground 46 \
  --padding "1 2" \
  "✓ Station forged at: ${OUT_DIR}" \
  "  • Start broadcasting: bash \"${OUT_DIR}/start-station.sh\"" \
  "  • Add more movies:    drop .mp4/.mkv into \"${MEDIA_DIR}\" && python3 \"${OUT_DIR}/build_hls.py\"" \
  "  • Remix colors/CSS:   open \"${OUT_DIR}/public/themes.css\" or \"${OUT_DIR}/public/station.json\"" \
  "  • Reorder lineup:     edit \"${OUT_DIR}/public/schedule.json\" (order & host notes stay intact!)" \
  "  • Wire custom domain: bash \"${OUT_DIR}/wire-domain.sh\" ${DOMAIN:-yourchannel.tv}"

if [[ "$DEMO_MODE" -eq 0 ]] && confirm_step --default=true "Start broadcasting right now?"; then
  exec bash "$OUT_DIR/start-station.sh"
fi
