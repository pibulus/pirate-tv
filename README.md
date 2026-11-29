<p align="center">
  <img src="./assets/banner.svg" alt="Pirate TV Tower — Zero to 24/7 Broadcast Station in 5 Steps" width="860" />
</p>

# 📡 Pirate TV Tower (`pirate-tv`)

**"Zero to 24/7 TV Station in 5 Steps"** — turn any folder of `.mp4` or `.mkv` movies into a synchronized, zero-CPU (`0.00%` CPU!) 24/7 public television channel.

No subscriptions. No algorithms. No Tailscale homework for your friends.

```bash
curl -fsSL https://raw.githubusercontent.com/pibulus/pirate-tv/main/tv-seed.sh | bash
```

![Viva Palestina TV — live 24/7 synchronized station powered by Pirate TV Tower](screenshots/vivapalestina-live.png)
*Live in the wild: [vivapalestina.tv](https://vivapalestina.tv) — 24/7 synchronized broadcast running on Pirate TV Tower.*

---

## ⚡ Why Static Clock-Synced `fMP4` Beats Live Transcoding

Most DIY TV tools (**Tunarr**, **ErsatzTV**) work like a private 90s cable box: when someone tunes in, they wake up your external hard drive and spin up a real-time `ffmpeg` transcoder. That rocks for 500 mixed files with 2 friends watching — and melts your CPU + home upload if 500 people click a public link.

**Pirate TV Tower flips the architecture inside out:**
1. **Slice Once (`build_hls.py`)**: Probes your movies with `ffprobe` and slices them once (`-c copy` lossless at ~150× speed when already 8-bit `H.264 + AAC`) into static 8-second **RFC 8216 Fragmented MP4 (`.mp4`)** chunks inside `public/hls/`.
2. **"Live" Is Pure Clock Math**: Every browser on Earth computes `(Date.now()/1000 - anchorEpoch) % totalDuration` and lands on the **exact same second of the exact same film** simultaneously.
3. **Free Global Crowd Scale**: Cloudflare's free CDN skips `.ts` segments by default, **but automatically caches `.mp4` files at the edge (`CF-Cache-Status: HIT`)**. Viewer #1 pulls a `1.5 MB` chunk from your box; viewers #2 through #10,000 get served by Cloudflare while your Raspberry Pi or mini-PC sits at **`0.00%` CPU**.

---

## 🎛️ What's Inside

- **5-Step `figlet` + `lolcat` + `gum` Synth Wizard**: Name your station, pick a vibe, point at your movies, choose how friends tune in (`$0` instant Cloudflare Quick Tunnel, custom domain, or home Wi-Fi), and go live.
- **6 WCAG-AA Modular Vibe Presets (`public/themes.css`)**:
  - `🌸 kawaii` — Warm strawberry cream, bubblegum + mint, squishy bouncy pills
  - `💚 hacker` — Neo-futurist obsidian, phosphor matrix green + cyan, razor terminal HUD
  - `🧸 toybrut` — Soft Neo Toybrut warm paper, creamy cards, chunky tactile sepia borders
  - `🎞️ arthouse` — Midnight Criterion darkroom, 35mm gold, editorial calm
  - `📼 vapor` — Late-Night 1994 VHS indigo, cathode teal + Prevue amber
  - `🫒 solidarity` — Documentary dispatch, olive-black, emerald & crimson
  - *Preview any vibe live in your browser with `?vibe=kawaii`, `?vibe=hacker`, etc.*
- **Keyless IMDb + Wikipedia Enrichment**: Cleans torrent filenames (`2001.A.Space.Odyssey.1968.1080p.BluRay.mp4` → *2001: A Space Odyssey*, `1968`) and pulls **IMDb `tt` badge, director, cast, and a 2-sentence plot synopsis** with **zero API keys**.
- **Curator Booth Soul**: Preserves your hand-ordered `public/schedule.json`, supports optional `"note"` host booth intros per film, flashes a T-15s `UP NEXT` corner card before transitions, shifts daypart banners (`MATINEE DRIFT` → `PRIME FEATURE` → `VAMPIRE HOURS`), and checks your lineup for prime-time 8:00 PM rotation drift.
- **Isolated `public/` Webroot**: Operator configs and raw `movies/` never touch the public HTTP directory.

---

## 🚀 Usage

```bash
# Clone & launch interactive wizard
git clone https://github.com/pibulus/pirate-tv.git
cd pirate-tv
bash pirate-tv.sh

# Safe sandboxed demo (generates a 16s SMPTE color-bars test reel)
bash pirate-tv.sh --demo

# Add newly dropped movies to an existing station (preserves lineup order!)
bash pirate-tv.sh --add-movies ~/midnight-ramen-tv
```

### Requirements
- `python3`, `ffmpeg` (`ffprobe`)
- `gum` for the interactive menu (`brew install gum figlet lolcat ffmpeg` on macOS; auto-offered via `apt` on Debian/Ubuntu/Raspberry Pi OS)
- Optional: `cloudflared` for instant `$0` public links or custom domains

---

## 🏠 Honest Note on Domains

Domain registrars are the sleazy real-estate agents of the internet — giants like GoDaddy and Namecheap bait you with `$1.99` year-one promos and quietly renew at `$40+/yr`. Grab domains at **[Porkbun](https://porkbun.com)** or **Cloudflare Registrar** (`~$9–$11/yr`, honest renewals, free privacy), point DNS at Cloudflare's free plan, and run `./wire-domain.sh` inside your generated station.

---

MIT License · Made by [Pablo](https://madebypablo.app) 📡
