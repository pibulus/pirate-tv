#!/usr/bin/env python3
"""
station_builder.py — Pirate TV Tower ("Zero to 24/7 Broadcast Station")
Generates a clean, human-hackable static VOD-HLS (RFC 8216 fMP4) TV station:
  station-config.json   Operator settings (mediaDir, port, accessMode — NOT web-served)
  build_hls.py          Smart ffprobe -c copy fMP4 slicer + keyless IMDb/Wikipedia enricher
  serve.py              Safe static HTTP server (no directory listing, blocks dotfiles)
  start-station.sh      Instant local broadcast (+ optional $0 Cloudflare Quick Tunnel)
  wire-domain.sh        1-command Porkbun/Cloudflare custom domain setup (zero Tailscale)
  nginx-site.conf       0.00% CPU nginx sendfile + Cloudflare Free Edge HIT headers
  README.md             Creator handbook + honest Porkbun domain guide
  public/               Isolated webroot (ONLY public broadcast files live here!):
    ├── index.html      Synchronized wall-clock player + dayparts + T-15s Up Next card
    ├── themes.css      6 WCAG-AA modular aesthetic presets in plain CSS variables
    ├── station.json    Public UI config (no local filesystem paths!)
    ├── schedule.json   Curated film rotation (hand-editable order & booth notes preserved!)
    ├── favicon.svg     Station antenna icon
    ├── og.svg          Social share card banner
    ├── hls.min.js      Vendored HLS engine (zero third-party tracking)
    └── hls/            8s RFC 8216 .mp4 CMAF chunks (cached by Cloudflare Free CDN!)
"""
import argparse
import html as html_mod
import json
import pathlib
import re
import shlex
import stat
import subprocess
import urllib.request

HLS_JS_CDN = "https://cdn.jsdelivr.net/npm/hls.js@1.5.18/dist/hls.min.js"

VIBE_THEME_COLORS = {
    "vapor": "#0d071a",
    "kawaii": "#fff6fa",
    "hacker": "#050807",
    "toybrut": "#fffef7",
    "arthouse": "#0b0a09",
    "solidarity": "#090c0a",
}

VIBE_ACCENT_DEFAULTS = {
    "vapor": "#2bffcc",
    "kawaii": "#ff5ca8",
    "hacker": "#00ff9c",
    "toybrut": "#e85d4a",
    "arthouse": "#d9a441",
    "solidarity": "#2fa866",
}

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$")

THEMES_CSS = """/* ═══════════════════════════════════════════════════════════════════════════
   PIRATE TV TOWER · MODULAR VIBE & COLOR ENGINE (public/themes.css)
   Want to customize your station? Edit any CSS variable below or add your own
   [data-vibe="myvibe"] block, then set "vibe": "myvibe" in public/station.json!
   Preview any vibe live in your browser by adding ?vibe=kawaii to the URL.
   Zero external font trackers — uses crisp native OS & monospace stacks!
   ═══════════════════════════════════════════════════════════════════════════ */

:root,
[data-vibe="vapor"] {
  /* Late-Night VHS 1994 (Default) */
  --bg: #0d071a;
  --bg-glow: rgba(43, 255, 204, 0.10);
  --surface: #19102e;
  --surface-2: #23163f;
  --ink: #ecf2ff;
  --muted: #b5abd6;
  --dim: #988cb8;
  --accent: #2bffcc;
  --accent-text: #2bffcc;
  --accent-ink: #091310;
  --accent-2: #ffa412;
  --live-dot: #ff3864;
  --imdb-bg: rgba(255, 164, 18, 0.16);
  --imdb-fg: #ffc44d;
  --border: rgba(43, 255, 204, 0.24);
  --radius: 10px;
  --pill-radius: 999px;
  --border-w: 1px;
  --shadow: 0 20px 55px rgba(0, 0, 0, 0.65);
  --card-shadow: none;
  --font-head: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  --font-mono: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
  --scanlines: 0.14;
}

[data-vibe="kawaii"] {
  /* Kawaii Cathode — Warm strawberry cream, squishy pills, WCAG AA plum ink */
  --bg: #fff6fa;
  --bg-glow: rgba(255, 112, 166, 0.16);
  --surface: #fffbfd;
  --surface-2: #ffeaf3;
  --ink: #2b1420;
  --muted: #664255;
  --dim: #7a5669;
  --accent: #ff5ca8;
  --accent-text: #c21865;
  --accent-ink: #2b101d;
  --accent-2: #128277;
  --live-dot: #e01e63;
  --imdb-bg: rgba(255, 193, 7, 0.22);
  --imdb-fg: #6b4500;
  --border: rgba(214, 58, 132, 0.34);
  --radius: 22px;
  --pill-radius: 999px;
  --border-w: 2px;
  --shadow: 0 14px 36px rgba(214, 58, 132, 0.16);
  --card-shadow: 0 5px 0 rgba(214, 58, 132, 0.15);
  --font-head: ui-rounded, "SF Pro Rounded", "Hiragino Maru Gothic ProN", Quicksand, system-ui, sans-serif;
  --font-mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --scanlines: 0.03;
}

[data-vibe="hacker"] {
  /* Neo-Futurist Hacker — Phosphor terminal, razor HUD corners, high contrast */
  --bg: #050807;
  --bg-glow: rgba(0, 255, 156, 0.09);
  --surface: #0b120f;
  --surface-2: #101c17;
  --ink: #d8ffe9;
  --muted: #8cc4a8;
  --dim: #70a98d;
  --accent: #00ff9c;
  --accent-text: #00ff9c;
  --accent-ink: #04120c;
  --accent-2: #00d9ff;
  --live-dot: #00ff9c;
  --imdb-bg: rgba(0, 217, 255, 0.14);
  --imdb-fg: #5ce6ff;
  --border: rgba(0, 255, 156, 0.30);
  --radius: 2px;
  --pill-radius: 3px;
  --border-w: 1px;
  --shadow: 0 0 40px rgba(0, 255, 156, 0.10);
  --card-shadow: none;
  --font-head: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
  --font-mono: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
  --scanlines: 0.20;
}

[data-vibe="toybrut"] {
  /* Soft Neo Toybrut — Warm paper, creamy cards, chunky tactile sepia borders */
  --bg: #fffef7;
  --bg-glow: rgba(232, 93, 74, 0.08);
  --surface: #fbf1e4;
  --surface-2: #f4e5d0;
  --ink: #1e1714;
  --muted: #54463d;
  --dim: #66574d;
  --accent: #e85d4a;
  --accent-text: #b53422;
  --accent-ink: #1e1714;
  --accent-2: #a86408;
  --live-dot: #d63c29;
  --imdb-bg: rgba(217, 138, 30, 0.22);
  --imdb-fg: #593500;
  --border: rgba(30, 23, 20, 0.84);
  --radius: 14px;
  --pill-radius: 999px;
  --border-w: 2.5px;
  --shadow: 5px 5px 0 rgba(30, 23, 20, 0.85);
  --card-shadow: 4px 4px 0 rgba(30, 23, 20, 0.82);
  --font-head: ui-sans-serif, system-ui, -apple-system, sans-serif;
  --font-mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --scanlines: 0.0;
}

[data-vibe="arthouse"] {
  /* Midnight Criterion — Velvet darkroom, 35mm warm gold, editorial calm */
  --bg: #0b0a09;
  --bg-glow: rgba(217, 164, 65, 0.07);
  --surface: #141210;
  --surface-2: #1c1917;
  --ink: #f4ecd8;
  --muted: #bdb39f;
  --dim: #9c927e;
  --accent: #d9a441;
  --accent-text: #e3b359;
  --accent-ink: #14110a;
  --accent-2: #e07a5f;
  --live-dot: #d9a441;
  --imdb-bg: rgba(217, 164, 65, 0.16);
  --imdb-fg: #e8be6b;
  --border: rgba(244, 236, 216, 0.16);
  --radius: 6px;
  --pill-radius: 6px;
  --border-w: 1px;
  --shadow: 0 24px 64px rgba(0, 0, 0, 0.8);
  --card-shadow: none;
  --font-head: Georgia, "Iowan Old Style", "Palatino Linotype", serif;
  --font-mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --scanlines: 0.04;
}

[data-vibe="solidarity"] {
  /* Dispatch Broadcast — Documentary clarity, olive-black, emerald & crimson */
  --bg: #090c0a;
  --bg-glow: rgba(47, 168, 102, 0.09);
  --surface: #121714;
  --surface-2: #181f1b;
  --ink: #fbf1e4;
  --muted: #b2bfb6;
  --dim: #8c9c91;
  --accent: #2fa866;
  --accent-text: #4ec985;
  --accent-ink: #07130c;
  --accent-2: #f0b44c;
  --live-dot: #d84343;
  --imdb-bg: rgba(240, 180, 76, 0.16);
  --imdb-fg: #f5c773;
  --border: rgba(251, 241, 228, 0.15);
  --radius: 12px;
  --pill-radius: 999px;
  --border-w: 1px;
  --shadow: 0 22px 60px rgba(0, 0, 0, 0.72);
  --card-shadow: none;
  --font-head: ui-sans-serif, system-ui, -apple-system, sans-serif;
  --font-mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --scanlines: 0.06;
}

/* ── Modular Corner & CRT Overrides (public/station.json) ────────────────── */
[data-corners="round"] { --radius: 22px; --pill-radius: 999px; }
[data-corners="sharp"] { --radius: 2px; --pill-radius: 3px; }
[data-corners="brut"]  { --radius: 12px; --border-w: 2.5px; --card-shadow: 4px 4px 0 var(--border); }

[data-crt="off"]    { --scanlines: 0; }
[data-crt="subtle"] { --scanlines: 0.08; }
[data-crt="heavy"]  { --scanlines: 0.24; }
"""


def sanitize_hex(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if not s.startswith("#"):
        s = "#" + s
    return s if HEX_RE.match(s) else ""


def sanitize_domain(val: str) -> str:
    s = (val or "").strip().lower()
    s = re.sub(r"^https?://", "", s)
    s = s.split("/")[0].split(":")[0].strip(".")
    if s.startswith("www."):
        s = s[4:]
    return s if DOMAIN_RE.match(s) else ""


def sanitize_http_url(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", s):
        s = "https://" + s
    if re.match(r"^https?://[^\s\"'<>]+$", s, re.IGNORECASE):
        return s
    return ""


def make_index_html(cfg: dict) -> str:
    vibe = cfg.get("vibe") if cfg.get("vibe") in VIBE_THEME_COLORS else "vapor"
    theme_color = cfg.get("customBg") or VIBE_THEME_COLORS[vibe]
    station_name = cfg.get("stationName") or "Pirate TV"
    tagline = cfg.get("tagline") or "Independent 24/7 synchronized cinema & television broadcast."
    call_sign = cfg.get("callSign") or "CH 01"

    esc_name = html_mod.escape(station_name)
    esc_tag = html_mod.escape(tagline)
    esc_call = html_mod.escape(call_sign)
    esc_vibe = html_mod.escape(vibe)
    esc_tc = html_mod.escape(theme_color)

    return f"""<!DOCTYPE html>
<!--
  PIRATE TV TOWER · SYNCHRONIZED 24/7 BROADCAST PLAYER
  Hackable by design!
    - Change colors, fonts, or vibe presets in: public/themes.css & public/station.json
    - Reorder films or add host booth notes in: public/schedule.json
    - Add new .mp4/.mkv movies by running:      python3 build_hls.py
    - Preview any vibe live in browser URL:     ?vibe=kawaii | hacker | toybrut | arthouse | vapor | solidarity
-->
<html lang="en" data-vibe="{esc_vibe}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc_name} — Live 24/7 Broadcast</title>
  <meta name="description" content="{esc_tag}">
  <meta name="theme-color" content="{esc_tc}">
  <meta property="og:title" content="{esc_name} — Live 24/7 Broadcast">
  <meta property="og:description" content="{esc_tag}">
  <meta property="og:type" content="website">
  <meta property="og:image" content="/og.svg">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc_name} — Live 24/7 Broadcast">
  <meta name="twitter:description" content="{esc_tag}">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="stylesheet" href="/themes.css">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ background: var(--bg); color: var(--ink); scrollbar-color: var(--accent) var(--bg); scrollbar-width: thin; }}
    body {{
      font-family: var(--font-head);
      background: radial-gradient(circle at 50% 0%, var(--bg-glow), transparent 52%), var(--bg);
      color: var(--ink);
      min-height: 100vh;
      line-height: 1.5;
    }}

    .top-ribbon {{
      height: 4px;
      width: 100%;
      background: linear-gradient(90deg, var(--accent) 0%, var(--accent-2) 50%, var(--accent) 100%);
    }}

    .shell {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 1.15rem 1.15rem 3.5rem;
    }}

    header {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.8rem;
      margin-bottom: 1rem;
    }}

    .brand {{ display: flex; flex-direction: column; gap: 0.2rem; min-width: 0; }}
    .brand-row {{ display: flex; align-items: center; gap: 0.65rem; flex-wrap: wrap; }}
    .on-air-pill {{
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      padding: 0.26rem 0.7rem;
      border-radius: var(--pill-radius);
      background: rgba(216, 67, 67, 0.14);
      background: color-mix(in srgb, var(--live-dot) 15%, transparent);
      border: var(--border-w) solid rgba(216, 67, 67, 0.45);
      border-color: color-mix(in srgb, var(--live-dot) 50%, transparent);
      font-family: var(--font-mono);
      font-size: 0.73rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--ink);
      white-space: nowrap;
    }}
    .on-air-dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--live-dot);
      animation: pulse 1.8s ease-in-out infinite;
    }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
    @media (prefers-reduced-motion: reduce) {{
      .on-air-dot {{ animation: none; }}
    }}

    .brand-title {{
      font-size: clamp(1.25rem, 3vw, 1.8rem);
      font-weight: 700;
      letter-spacing: -0.02em;
      line-height: 1.15;
    }}
    .brand-tagline {{
      font-size: 0.86rem;
      color: var(--muted);
    }}

    .header-actions {{ display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; }}

    .pill-btn {{
      appearance: none;
      background: var(--surface);
      color: var(--ink);
      border: var(--border-w) solid var(--border);
      border-radius: var(--pill-radius);
      box-shadow: var(--card-shadow);
      padding: 0.48rem 0.92rem;
      min-height: 40px;
      font-family: var(--font-mono);
      font-size: 0.78rem;
      text-decoration: none;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 0.4rem;
      white-space: nowrap;
      transition: transform 0.1s ease, border-color 0.15s ease;
    }}
    .pill-btn:hover {{ border-color: var(--accent); }}
    .pill-btn:active {{ transform: scale(0.96); }}
    .pill-btn[hidden] {{ display: none !important; }}
    .pill-btn.support-cta {{
      background: var(--accent);
      color: var(--accent-ink);
      border-color: var(--accent);
      font-weight: 700;
    }}

    @media (max-width: 640px) {{
      .pill-btn {{ min-height: 44px; padding: 0.55rem 0.95rem; }}
    }}

    /* ── TV Stage ── */
    .tv-frame {{
      position: relative;
      width: 100%;
      aspect-ratio: 16 / 9;
      background: #000;
      border-radius: var(--radius);
      overflow: hidden;
      border: var(--border-w) solid var(--border);
      box-shadow: var(--shadow);
    }}
    .tv-frame::after {{
      content: "";
      position: absolute;
      inset: 0;
      pointer-events: none;
      z-index: 4;
      opacity: var(--scanlines, 0);
      background: repeating-linear-gradient(
        0deg,
        rgba(0, 0, 0, 0.55) 0px,
        rgba(0, 0, 0, 0.55) 1px,
        transparent 1px,
        transparent 3px
      );
    }}
    .tv-frame.splice-flash video {{
      filter: brightness(1.6) contrast(1.25) saturate(0.3);
      transition: filter 0.22s ease-out;
    }}

    video {{
      width: 100%;
      height: 100%;
      object-fit: contain;
      background: #000;
      display: block;
    }}

    .tv-bug {{
      position: absolute;
      top: 0.85rem;
      right: 0.95rem;
      z-index: 6;
      pointer-events: none;
      font-family: var(--font-mono);
      font-size: 0.74rem;
      letter-spacing: 0.1em;
      padding: 0.22rem 0.55rem;
      border-radius: 4px;
      background: rgba(0, 0, 0, 0.72);
      color: rgba(255, 255, 255, 0.84);
    }}

    .upnext-toast {{
      position: absolute;
      left: 0.95rem;
      bottom: 0.95rem;
      z-index: 7;
      pointer-events: none;
      max-width: min(76vw, 420px);
      padding: 0.45rem 0.75rem;
      border-radius: 6px;
      border-left: 3px solid var(--accent);
      background: rgba(8, 8, 12, 0.86);
      color: #f6f4f0;
      font-family: var(--font-mono);
      font-size: 0.74rem;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .upnext-toast[hidden] {{ display: none; }}

    .unmute-cta {{
      position: absolute;
      left: 50%;
      bottom: 1.25rem;
      transform: translateX(-50%);
      z-index: 8;
      background: var(--accent);
      color: var(--accent-ink);
      border: var(--border-w) solid rgba(0, 0, 0, 0.25);
      border-radius: var(--pill-radius);
      padding: 0.68rem 1.35rem;
      min-height: 44px;
      white-space: nowrap;
      font-family: var(--font-mono);
      font-size: 0.86rem;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 8px 28px rgba(0, 0, 0, 0.55);
    }}
    .unmute-cta[hidden] {{ display: none; }}

    /* ── Now Screening Bar ── */
    .now-bar {{
      margin-top: 1rem;
      background: var(--surface);
      border: var(--border-w) solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--card-shadow);
      padding: 1.05rem 1.15rem;
    }}
    .now-top {{
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      justify-content: space-between;
      gap: 0.6rem;
    }}
    .now-kicker {{
      font-family: var(--font-mono);
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.09em;
      text-transform: uppercase;
      color: var(--accent-text);
    }}
    .now-title-row {{
      display: flex;
      align-items: center;
      gap: 0.6rem;
      flex-wrap: wrap;
      margin-top: 0.15rem;
    }}
    .now-title {{
      font-size: clamp(1.15rem, 2.4vw, 1.5rem);
      font-weight: 700;
    }}
    .imdb-badge {{
      display: inline-flex;
      align-items: center;
      min-height: 32px;
      font-family: var(--font-mono);
      font-size: 0.73rem;
      font-weight: 700;
      padding: 0.2rem 0.58rem;
      border-radius: 5px;
      background: var(--imdb-bg);
      border: 1px solid currentColor;
      color: var(--imdb-fg);
      text-decoration: none;
      white-space: nowrap;
    }}
    .imdb-badge[hidden] {{ display: none; }}
    .now-meta {{
      font-family: var(--font-mono);
      font-size: 0.8rem;
      color: var(--muted);
    }}
    .booth-note {{
      margin-top: 0.5rem;
      padding: 0.45rem 0.75rem;
      border-left: 3px solid var(--accent-text);
      background: var(--surface-2);
      border-radius: 0 6px 6px 0;
      font-size: 0.88rem;
      color: var(--ink);
    }}
    .booth-note[hidden] {{ display: none; }}
    .now-desc {{
      margin-top: 0.45rem;
      color: var(--muted);
      font-size: 0.94rem;
      max-width: 82ch;
    }}

    .progress-row {{
      margin-top: 0.85rem;
      display: flex;
      align-items: center;
      gap: 0.75rem;
    }}
    .progress-track {{
      flex: 1;
      height: 6px;
      background: rgba(128, 128, 128, 0.24);
      background: color-mix(in srgb, var(--ink) 14%, transparent);
      border-radius: 999px;
      overflow: hidden;
    }}
    .progress-fill {{
      height: 100%;
      width: 100%;
      transform-origin: left center;
      transform: scaleX(0);
      background: linear-gradient(90deg, var(--accent), var(--accent-2));
      will-change: transform;
    }}
    .time-readout {{
      font-family: var(--font-mono);
      font-size: 0.76rem;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
      flex-shrink: 0;
      color: var(--muted);
      text-align: right;
    }}

    .player-controls {{
      margin-top: 0.85rem;
      padding-top: 0.8rem;
      border-top: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
      justify-content: space-between;
    }}
    .ctrl-group {{ display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }}

    /* ── Broadcast Schedule Grid ── */
    .panel {{
      margin-top: 1.25rem;
      background: var(--surface);
      border: var(--border-w) solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--card-shadow);
      padding: 1.1rem 1.15rem;
    }}
    .panel-title {{
      font-family: var(--font-mono);
      font-size: 0.78rem;
      text-transform: uppercase;
      letter-spacing: 0.09em;
      color: var(--muted);
      margin-bottom: 0.85rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
    }}
    .sched-list {{ list-style: none; display: flex; flex-direction: column; gap: 0.5rem; }}
    .sched-item {{
      display: grid;
      grid-template-columns: 84px minmax(0, 1fr) auto;
      gap: 0.75rem;
      align-items: center;
      padding: 0.62rem 0.8rem;
      border-radius: calc(var(--radius) * 0.7);
      background: var(--surface-2);
      border: 1px solid transparent;
    }}
    @media (max-width: 520px) {{
      .sched-item {{
        grid-template-columns: 64px minmax(0, 1fr) auto;
        gap: 0.5rem;
        padding: 0.55rem 0.65rem;
      }}
    }}
    .sched-item.is-live {{ border-color: var(--accent); }}
    .sched-time {{
      font-family: var(--font-mono);
      font-size: 0.77rem;
      font-variant-numeric: tabular-nums;
      color: var(--muted);
      white-space: nowrap;
    }}
    .sched-item.is-live .sched-time {{ color: var(--accent-text); font-weight: 700; }}
    .sched-body {{ min-width: 0; }}
    .sched-name {{ font-weight: 600; font-size: 0.95rem; overflow-wrap: anywhere; }}
    .sched-sub {{ font-size: 0.79rem; color: var(--dim); overflow-wrap: anywhere; }}
    .sched-dur {{ font-family: var(--font-mono); font-size: 0.75rem; color: var(--dim); white-space: nowrap; }}

    footer {{
      margin-top: 2.2rem;
      text-align: center;
      font-family: var(--font-mono);
      font-size: 0.76rem;
      color: var(--dim);
    }}
  </style>
</head>
<body>
  <div class="top-ribbon" aria-hidden="true"></div>
  <div class="shell">
    <header>
      <div class="brand">
        <div class="brand-row">
          <span class="on-air-pill"><span class="on-air-dot"></span> LIVE 24/7</span>
          <h1 class="brand-title" id="station-name">{esc_name}</h1>
        </div>
        <p class="brand-tagline" id="station-tagline"{"" if cfg.get("tagline") else " hidden"}>{esc_tag if cfg.get("tagline") else ""}</p>
      </div>
      <div class="header-actions">
        <a class="pill-btn support-cta" id="support-btn" href="#" target="_blank" rel="noopener noreferrer" hidden></a>
        <button type="button" class="pill-btn" id="btn-share">🔗 Share Channel</button>
      </div>
    </header>

    <div class="tv-frame" id="tv-frame">
      <div class="tv-bug" id="tv-bug">{esc_call}</div>
      <div class="upnext-toast" id="upnext-toast" hidden></div>
      <video id="tv-video" playsinline autoplay muted preload="auto" crossorigin="anonymous"></video>
      <button type="button" class="unmute-cta" id="btn-unmute">🔊 Tap for Sound</button>
    </div>

    <section class="now-bar" aria-live="polite">
      <div class="now-top">
        <div>
          <div class="now-kicker" id="now-kicker">NOW SCREENING · SYNCHRONIZED WORLDWIDE</div>
          <div class="now-title-row">
            <div class="now-title" id="now-title">Tuning into broadcast…</div>
            <a class="imdb-badge" id="now-imdb" href="#" target="_blank" rel="noopener noreferrer" hidden>IMDb ↗</a>
          </div>
        </div>
        <div class="now-meta" id="now-meta"></div>
      </div>
      <div class="booth-note" id="booth-note" hidden></div>
      <p class="now-desc" id="now-desc"></p>
      <div class="progress-row">
        <div class="progress-track"><div class="progress-fill" id="progress-fill"></div></div>
        <span class="time-readout" id="time-readout">--:-- / --:--</span>
      </div>
      <div class="player-controls">
        <div class="ctrl-group">
          <button type="button" class="pill-btn" id="btn-mute" hidden>🔊 Sound On</button>
          <button type="button" class="pill-btn" id="btn-resync">⚡ Sync to Live</button>
          <button type="button" class="pill-btn" id="btn-cc" hidden>CC: ON</button>
        </div>
        <div class="ctrl-group">
          <button type="button" class="pill-btn" id="btn-fs">⛶ Fullscreen</button>
        </div>
      </div>
    </section>

    <section class="panel">
      <div class="panel-title">
        <span>📺 Broadcast Lineup</span>
        <span id="tz-label">Local Time</span>
      </div>
      <ul class="sched-list" id="sched-list"></ul>
    </section>

    <footer id="station-footer">{esc_name} · 24/7 Synchronized Broadcast · Zero Ads · Zero Algorithms</footer>
  </div>

  <script src="/hls.min.js"></script>
  <script>
  (function () {{
    const video = document.getElementById('tv-video');
    const tvFrame = document.getElementById('tv-frame');
    const upnextToast = document.getElementById('upnext-toast');
    const btnUnmute = document.getElementById('btn-unmute');
    const btnMute = document.getElementById('btn-mute');
    const btnResync = document.getElementById('btn-resync');
    const btnCc = document.getElementById('btn-cc');
    const btnFs = document.getElementById('btn-fs');
    const btnShare = document.getElementById('btn-share');

    let stationCfg = {{}};
    let schedule = null;
    let hls = null;
    let activeCycleKey = null;
    let ccEnabled = true;
    let shareTimer = null;
    let tickTimer = null;
    let pausedForHiddenTab = false;

    const IS_APPLE_MOBILE = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
      (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

    function fmtClock(sec) {{
      sec = Math.max(0, Math.floor(sec || 0));
      const h = Math.floor(sec / 3600);
      const m = Math.floor((sec % 3600) / 60);
      const s = sec % 60;
      const mm = String(m).padStart(2, '0');
      const ss = String(s).padStart(2, '0');
      return h > 0 ? (h + ':' + mm + ':' + ss) : (m + ':' + ss);
    }}

    function daypartLabel() {{
      const h = new Date().getHours();
      if (h >= 1 && h < 6) return 'VAMPIRE HOURS';
      if (h >= 6 && h < 12) return 'MATINEE DRIFT';
      if (h >= 12 && h < 18) return 'AFTERNOON DOUBLE';
      if (h >= 18 && h < 23) return 'PRIME FEATURE';
      return 'LATE-NIGHT CULT';
    }}

    function contrastInk(hex) {{
      const m = /^#?([0-9a-fA-F]{{6}})$/.exec(hex || '');
      if (!m) return null;
      const n = parseInt(m[1], 16);
      const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
      return ((r * 299 + g * 587 + b * 114) / 1000) >= 150 ? '#141110' : '#fffef7';
    }}

    function safeHttpUrl(raw) {{
      if (!raw || typeof raw !== 'string') return '';
      try {{
        const u = new URL(raw, location.origin);
        return (u.protocol === 'https:' || u.protocol === 'http:') ? u.href : '';
      }} catch (e) {{
        return '';
      }}
    }}

    function applyStationConfig(cfg) {{
      if (!cfg) return;
      stationCfg = cfg;
      const params = new URLSearchParams(location.search);
      const vibe = params.get('vibe') || cfg.vibe || 'vapor';
      document.documentElement.setAttribute('data-vibe', vibe);
      if (cfg.corners && cfg.corners !== 'default') {{
        document.documentElement.setAttribute('data-corners', cfg.corners);
      }}
      if (cfg.crt && cfg.crt !== 'default') {{
        document.documentElement.setAttribute('data-crt', cfg.crt);
      }}
      if (cfg.customAccent && /^#[0-9a-fA-F]{{3,8}}$/.test(cfg.customAccent)) {{
        document.documentElement.style.setProperty('--accent', cfg.customAccent);
        document.documentElement.style.setProperty('--accent-text', cfg.customAccent);
        const ink = contrastInk(cfg.customAccent);
        if (ink) document.documentElement.style.setProperty('--accent-ink', ink);
      }}
      if (cfg.customBg && /^#[0-9a-fA-F]{{3,8}}$/.test(cfg.customBg)) {{
        document.documentElement.style.setProperty('--bg', cfg.customBg);
      }}
      if (cfg.stationName) {{
        document.getElementById('station-name').textContent = cfg.stationName;
        document.title = cfg.stationName + ' — Live 24/7 Broadcast';
      }}
      if (cfg.callSign) {{
        document.getElementById('tv-bug').textContent = cfg.callSign;
      }}
      const tl = document.getElementById('station-tagline');
      if (cfg.tagline) {{
        tl.textContent = cfg.tagline;
        tl.hidden = false;
      }} else {{
        tl.hidden = true;
      }}
      const sb = document.getElementById('support-btn');
      const validUrl = safeHttpUrl(cfg.supportUrl);
      if (cfg.supportLabel && validUrl) {{
        sb.textContent = cfg.supportLabel + ' ↗';
        sb.href = validUrl;
        sb.hidden = false;
      }} else {{
        sb.hidden = true;
      }}
      if (cfg.footerText) {{
        document.getElementById('station-footer').textContent = cfg.footerText;
      }}
    }}

    function getLiveState() {{
      if (!schedule || !Array.isArray(schedule.programs) || !schedule.programs.length) return null;
      const progs = schedule.programs.filter(p => p && Number(p.duration) > 0);
      if (!progs.length) return null;
      const total = progs.reduce((acc, p) => acc + Number(p.duration), 0);
      if (total <= 0) return null;
      const anchor = Number(schedule.anchorEpoch) || 1700000000;
      const nowSec = Date.now() / 1000;
      let pos = (nowSec - anchor) % total;
      if (pos < 0) pos += total;
      const cycleIndex = Math.floor((nowSec - anchor) / total);
      let cursor = 0;
      for (let i = 0; i < progs.length; i++) {{
        const dur = Number(progs[i].duration);
        if (pos < cursor + dur) {{
          const nextProg = progs[(i + 1) % progs.length];
          return {{
            index: i,
            program: progs[i],
            nextProgram: nextProg,
            offset: pos - cursor,
            duration: dur,
            cycleKey: cycleIndex + ':' + i + ':' + progs[i].slug,
            progs: progs
          }};
        }}
        cursor += dur;
      }}
      return {{
        index: 0, program: progs[0], nextProgram: progs[0],
        offset: 0, duration: Number(progs[0].duration),
        cycleKey: cycleIndex + ':0:' + progs[0].slug, progs: progs
      }};
    }}

    function safePlay() {{
      video.play().catch(function () {{
        if (!video.muted) {{
          video.muted = true;
          video.play().catch(function () {{}});
        }}
        syncMuteUi();
      }});
    }}

    function applyTrackMode() {{
      if (video.textTracks && video.textTracks[0]) {{
        video.textTracks[0].mode = ccEnabled ? 'showing' : 'disabled';
      }}
    }}

    function mountSubtitles(vttUrl) {{
      Array.from(video.querySelectorAll('track')).forEach(t => t.remove());
      if (!vttUrl) {{
        btnCc.hidden = true;
        return;
      }}
      const tr = document.createElement('track');
      tr.kind = 'subtitles';
      tr.label = 'Subtitles';
      tr.srclang = 'en';
      tr.src = vttUrl;
      tr.default = ccEnabled;
      video.appendChild(tr);
      btnCc.hidden = false;
      btnCc.textContent = ccEnabled ? 'CC: ON' : 'CC: OFF';
      tr.addEventListener('load', applyTrackMode, {{ once: true }});
      setTimeout(applyTrackMode, 300);
    }}

    function triggerSpliceFlash() {{
      tvFrame.classList.add('splice-flash');
      setTimeout(() => tvFrame.classList.remove('splice-flash'), 240);
    }}

    function loadProgram(st, isTransition) {{
      const prog = st.program;
      activeCycleKey = st.cycleKey;
      if (isTransition) triggerSpliceFlash();

      const call = stationCfg.callSign || 'LIVE';
      document.getElementById('now-kicker').textContent = daypartLabel() + ' · SYNCHRONIZED ON ' + call;
      document.getElementById('now-title').textContent = String(prog.title || 'Untitled Broadcast');
      const metaBits = [prog.year, prog.director, prog.stars].filter(Boolean);
      document.getElementById('now-meta').textContent = metaBits.join(' · ');

      const noteEl = document.getElementById('booth-note');
      if (prog.note) {{
        noteEl.textContent = '🎙️ ' + String(prog.note);
        noteEl.hidden = false;
      }} else {{
        noteEl.hidden = true;
      }}
      document.getElementById('now-desc').textContent = String(prog.synopsis || '');

      const imdbEl = document.getElementById('now-imdb');
      if (prog.imdbId && /^tt\\d{{5,12}}$/.test(String(prog.imdbId))) {{
        imdbEl.href = 'https://www.imdb.com/title/' + prog.imdbId + '/';
        imdbEl.hidden = false;
      }} else {{
        imdbEl.hidden = true;
      }}

      if (hls) {{ hls.destroy(); hls = null; }}
      video.onloadedmetadata = null;

      const preferNativeHls = IS_APPLE_MOBILE && video.canPlayType('application/vnd.apple.mpegurl');

      if (!preferNativeHls && window.Hls && Hls.isSupported()) {{
        hls = new Hls({{
          startPosition: st.offset,
          maxBufferLength: 40,
          backBufferLength: 15,
        }});
        hls.loadSource(prog.hls);
        hls.attachMedia(video);
        hls.on(Hls.Events.MANIFEST_PARSED, function () {{
          mountSubtitles(prog.vtt || null);
          safePlay();
        }});
        hls.on(Hls.Events.ERROR, function (_ev, data) {{
          if (!data || !data.fatal) return;
          if (data.type === Hls.ErrorTypes.NETWORK_ERROR) {{
            hls.startLoad();
          }} else if (data.type === Hls.ErrorTypes.MEDIA_ERROR) {{
            hls.recoverMediaError();
          }} else {{
            const cur = getLiveState();
            if (cur) setTimeout(() => loadProgram(cur, false), 1500);
          }}
        }});
      }} else if (video.canPlayType('application/vnd.apple.mpegurl')) {{
        video.src = prog.hls;
        video.onloadedmetadata = function () {{
          video.onloadedmetadata = null;
          mountSubtitles(prog.vtt || null);
          video.currentTime = st.offset;
          safePlay();
        }};
      }}
      renderSchedule();
    }}

    function renderSchedule() {{
      const list = document.getElementById('sched-list');
      list.textContent = '';
      const st = getLiveState();
      if (!st) {{
        const li = document.createElement('li');
        li.className = 'sched-item';
        const tm = document.createElement('span');
        tm.className = 'sched-time';
        tm.textContent = '--:--';
        const body = document.createElement('div');
        body.className = 'sched-body';
        const nm = document.createElement('div');
        nm.className = 'sched-name';
        nm.textContent = 'Sign-on standby — no movies sliced yet';
        const sb = document.createElement('div');
        sb.className = 'sched-sub';
        sb.textContent = 'Drop .mp4 or .mkv files into your movies folder and run: python3 build_hls.py';
        body.appendChild(nm);
        body.appendChild(sb);
        li.appendChild(tm);
        li.appendChild(body);
        li.appendChild(document.createElement('span'));
        list.appendChild(li);
        return;
      }}

      const progs = st.progs;
      let tSec = Date.now() / 1000 - st.offset;
      for (let step = 0; step < progs.length; step++) {{
        const idx = (st.index + step) % progs.length;
        const p = progs[idx];
        const d = new Date(tSec * 1000);
        const li = document.createElement('li');
        li.className = 'sched-item' + (step === 0 ? ' is-live' : '');

        const tm = document.createElement('span');
        tm.className = 'sched-time';
        tm.textContent = step === 0 ? 'NOW' : d.toLocaleTimeString([], {{ hour: '2-digit', minute: '2-digit' }});

        const body = document.createElement('div');
        body.className = 'sched-body';
        const nm = document.createElement('div');
        nm.className = 'sched-name';
        nm.textContent = String(p.title || 'Untitled');
        body.appendChild(nm);

        const subTxt = [p.year, p.director || p.stars].filter(Boolean).join(' · ');
        if (subTxt) {{
          const sb = document.createElement('div');
          sb.className = 'sched-sub';
          sb.textContent = subTxt;
          body.appendChild(sb);
        }}

        const dur = document.createElement('span');
        dur.className = 'sched-dur';
        dur.textContent = Math.max(1, Math.round(Number(p.duration) / 60)) + 'm';

        li.appendChild(tm);
        li.appendChild(body);
        li.appendChild(dur);
        list.appendChild(li);
        tSec += Number(p.duration);
      }}
    }}

    function syncTick() {{
      if (document.hidden && pausedForHiddenTab) return;
      const st = getLiveState();
      if (!st) return;

      if (st.cycleKey !== activeCycleKey) {{
        loadProgram(st, activeCycleKey !== null);
        return;
      }}

      const remaining = st.duration - st.offset;
      if (remaining > 0.5 && remaining <= 15 && st.nextProgram) {{
        const ny = st.nextProgram.year ? ' (' + st.nextProgram.year + ')' : '';
        upnextToast.textContent = 'UP NEXT · ' + String(st.nextProgram.title || '') + ny;
        upnextToast.hidden = false;
      }} else {{
        upnextToast.hidden = true;
      }}

      const drift = Math.abs((video.currentTime || 0) - st.offset);
      if (!video.seeking && video.readyState >= 2 && drift > 10) {{
        video.currentTime = st.offset;
        if (video.paused) safePlay();
      }}

      const ratio = st.duration > 0 ? Math.min(1, Math.max(0, st.offset / st.duration)) : 0;
      document.getElementById('progress-fill').style.transform = 'scaleX(' + ratio.toFixed(4) + ')';
      document.getElementById('time-readout').textContent = fmtClock(st.offset) + ' / ' + fmtClock(st.duration);
    }}

    function syncMuteUi() {{
      const muted = video.muted || video.volume === 0;
      const paused = video.paused && activeCycleKey !== null && video.readyState >= 2;
      if (paused) {{
        btnUnmute.textContent = muted ? '▶ Tap to Tune In' : '▶ Resume Broadcast';
        btnUnmute.hidden = false;
        btnMute.hidden = true;
      }} else if (muted) {{
        btnUnmute.textContent = '🔊 Tap for Sound';
        btnUnmute.hidden = false;
        btnMute.hidden = true;
      }} else {{
        btnUnmute.hidden = true;
        btnMute.hidden = false;
        btnMute.textContent = '🔊 Sound On';
      }}
    }}

    video.addEventListener('volumechange', syncMuteUi);
    video.addEventListener('play', syncMuteUi);
    video.addEventListener('pause', syncMuteUi);
    video.addEventListener('ended', function () {{
      activeCycleKey = null;
      syncTick();
    }});
    video.addEventListener('webkitendfullscreen', function () {{
      const st = getLiveState();
      if (st) {{
        if (Math.abs((video.currentTime || 0) - st.offset) > 6) video.currentTime = st.offset;
        safePlay();
      }}
      syncMuteUi();
    }});

    document.addEventListener('visibilitychange', function () {{
      if (document.hidden) {{
        // Zero idle CPU/bandwidth tax: if viewer hasn't unmuted, pause segment fetching while hidden
        if (video.muted || video.paused) {{
          pausedForHiddenTab = true;
          if (hls) hls.stopLoad();
          video.pause();
        }}
      }} else if (pausedForHiddenTab) {{
        pausedForHiddenTab = false;
        const st = getLiveState();
        if (st) {{
          if (hls) hls.startLoad(st.offset);
          video.currentTime = st.offset;
          safePlay();
        }}
      }}
    }});

    btnUnmute.addEventListener('click', function () {{
      video.muted = false;
      video.volume = 1;
      const st = getLiveState();
      if (st && Math.abs((video.currentTime || 0) - st.offset) > 6) {{
        video.currentTime = st.offset;
      }}
      safePlay();
      syncMuteUi();
    }});

    btnMute.addEventListener('click', function () {{
      video.muted = !video.muted;
      if (!video.muted) safePlay();
      syncMuteUi();
    }});

    btnResync.addEventListener('click', function () {{
      const st = getLiveState();
      if (!st) return;
      loadProgram(st, true);
    }});

    btnCc.addEventListener('click', function () {{
      ccEnabled = !ccEnabled;
      btnCc.textContent = ccEnabled ? 'CC: ON' : 'CC: OFF';
      applyTrackMode();
    }});

    btnFs.addEventListener('click', function () {{
      if (document.fullscreenElement) document.exitFullscreen();
      else if (tvFrame.requestFullscreen) tvFrame.requestFullscreen();
      else if (video.webkitEnterFullscreen) video.webkitEnterFullscreen();
    }});

    function copyFallback(text) {{
      try {{
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        const ok = document.execCommand('copy');
        ta.remove();
        if (ok) return true;
      }} catch (e) {{}}
      window.prompt('Copy channel link:', text);
      return false;
    }}

    function flashShareCopied() {{
      if (shareTimer) clearTimeout(shareTimer);
      btnShare.textContent = '✓ Link Copied!';
      shareTimer = setTimeout(() => {{ btnShare.textContent = '🔗 Share Channel'; }}, 2000);
    }}

    btnShare.addEventListener('click', function () {{
      const shareUrl = new URL(location.href);
      const v = new URLSearchParams(location.search).get('vibe');
      shareUrl.search = v ? ('?vibe=' + encodeURIComponent(v)) : '';
      const cleanUrl = shareUrl.toString();

      if (navigator.share) {{
        navigator.share({{ title: document.title, url: cleanUrl }}).catch(function () {{}});
      }} else if (navigator.clipboard && window.isSecureContext) {{
        navigator.clipboard.writeText(cleanUrl).then(flashShareCopied).catch(function () {{
          if (copyFallback(cleanUrl)) flashShareCopied();
        }});
      }} else {{
        if (copyFallback(cleanUrl)) flashShareCopied();
      }}
    }});

    try {{
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
      if (tz) document.getElementById('tz-label').textContent = tz.replace(/_/g, ' ');
    }} catch (e) {{}}

    function refreshSchedule() {{
      if (document.hidden) return;
      fetch('/schedule.json', {{ cache: 'no-cache' }})
        .then(r => r.json())
        .then(sched => {{
          if (sched && Array.isArray(sched.programs)) {{
            schedule = sched;
            renderSchedule();
          }}
        }})
        .catch(function () {{}});
    }}

    Promise.all([
      fetch('/station.json', {{ cache: 'no-cache' }}).then(r => r.json()).catch(() => ({{}})),
      fetch('/schedule.json', {{ cache: 'no-cache' }}).then(r => r.json()).catch(() => ({{ programs: [] }}))
    ]).then(([cfg, sched]) => {{
      applyStationConfig(cfg);
      schedule = sched;
      const st = getLiveState();
      if (st) loadProgram(st, false);
      else renderSchedule();
      syncMuteUi();
      tickTimer = setInterval(syncTick, 1000);
      setInterval(refreshSchedule, 180000);
    }});
  }})();
  </script>
</body>
</html>
"""


BUILD_HLS_PY = """#!/usr/bin/env python3
\"\"\"
build_hls.py — Atomic Zero-CPU RFC 8216 fMP4 Slicer + Keyless IMDb/Wikipedia Enricher
- Preserves hand-curated film order, anchorEpoch, and custom "note" booth intros in public/schedule.json!
- Writes to a staging directory first so Ctrl+C mid-slice NEVER bricks a film!
- Checks 8-bit yuv420p compatibility so 10-bit anime MKVs transcode cleanly instead of black-screening.
- Reports prime-time 8:00 PM broadcast rotation drift across a 7-night week!

Usage:
  python3 build_hls.py               # Slice any new movies in station-config.json's mediaDir
  python3 build_hls.py --no-imdb     # Skip keyless online metadata lookup
  python3 build_hls.py --media /dir  # Override media folder
\"\"\"
import argparse
import datetime
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OPERATOR_CFG = ROOT / "station-config.json"
PUBLIC_DIR = ROOT / "public"
PUBLIC_STATION = PUBLIC_DIR / "station.json"
SCHED_FILE = PUBLIC_DIR / "schedule.json"
HLS_DIR = PUBLIC_DIR / "hls"

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".m4v", ".webm"}
NOISE_TOKENS = re.compile(
    r"\\b(1080p|720p|2160p|480p|4k|bluray|brrip|bdrip|webrip|web-dl|webdl|hdtv|dvdrip|"
    r"x264|x265|h264|h265|hevc|aac|aac2\\.0|ac3|eac3|dts|10bit|hi10p|repack|proper|remux|yify|yts|rarbg|etrg)\\b.*",
    re.IGNORECASE,
)


def clean_filename(stem: str) -> tuple[str, int | None]:
    s = re.sub(r"\\(.*?www\\..*?\\)", " ", stem)
    # Strip trailing [release] tags, but keep leading bracketed titles like [REC] (2007)!
    s = re.sub(r"(?<=\\S)\\s*\\[(?:1080p|720p|2160p|480p|x264|x265|h264|hevc|bluray|web|bd|dvd|aac|ac3|[^\\]]*rip[^\\]]*)\\]", " ", s, flags=re.IGNORECASE)
    s = s.replace(".", " ").replace("_", " ")
    s = NOISE_TOKENS.sub("", s)

    max_year = datetime.date.today().year + 1
    # Only treat 4-digit numbers AFTER index 0 as release years so "2001: A Space Odyssey"
    # and "1917" keep their titles, and pick the LAST valid year ("Blade Runner 2049 (2017)" -> 2017)!
    year = None
    year_matches = [
        m for m in re.finditer(r"\\b(19\\d{2}|20\\d{2})\\b", s)
        if m.start() > 0 and 1895 <= int(m.group(1)) <= max_year
    ]
    if year_matches:
        ym = year_matches[-1]
        year = int(ym.group(1))
        s = s[: ym.start()]

    s = re.sub(r"[-–—(\\[\\s]+$", "", s)
    s = re.sub(r"\\s+", " ", s).strip()
    return (s or stem, year)


def base_slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "film"


def lookup_metadata(title: str, year: int | None) -> dict:
    meta = {"title": title, "year": year, "director": "", "stars": "", "imdbId": "", "synopsis": ""}
    try:
        q = f"{title} {year}" if year else title
        enc = urllib.parse.quote(q.lower().strip())
        # IMDb suggestion bucket requires an ASCII letter/digit (never '%' on accented/CJK titles!)
        first = next((c for c in q.lower() if c.isascii() and c.isalnum()), "x")
        url = f"https://v3.sg.media-imdb.com/suggestion/{first}/{enc}.json"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=7).read().decode("utf-8"))
        candidates = [d for d in data.get("d", []) if d.get("qid") in ("movie", "tvMovie", "short", "tvMiniSeries", "tvSeries")]
        best = candidates[0] if candidates else (data.get("d") or [{}])[0]
        if best.get("l"):
            meta["title"] = best["l"]
        if best.get("y"):
            meta["year"] = int(best["y"])
        if str(best.get("id", "")).startswith("tt"):
            meta["imdbId"] = best["id"]
        if best.get("s"):
            meta["stars"] = best["s"]
    except Exception:
        pass

    tries = []
    if meta["year"]:
        tries.append(f"{meta['title']} ({meta['year']} film)")
    tries.extend([f"{meta['title']} (film)", meta["title"]])
    for wt in tries:
        try:
            wurl = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(wt.replace(" ", "_"))
            wreq = urllib.request.Request(wurl, headers={"User-Agent": "PirateTVTower/1.0"})
            wdata = json.loads(urllib.request.urlopen(wreq, timeout=6).read().decode("utf-8"))
            ext = (wdata.get("extract") or "").strip()
            if not ext or "may refer to:" in ext:
                continue
            dm = re.search(r"directed by ([A-Z][A-Za-zÀ-ÿ .'-]+?)(?:,| and |\\.| who | based | starring | in | with | from | for )", ext)
            if dm:
                meta["director"] = dm.group(1).strip()
            sents = ext.split(". ")
            short = ". ".join(sents[:2]).strip()
            if not short.endswith("."):
                short += "."
            meta["synopsis"] = short
            break
        except Exception:
            continue
    return meta


def probe_streams(path: pathlib.Path) -> dict:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration:stream=index,codec_type,codec_name,pix_fmt,channels",
            "-of", "json", "--", str(path),
        ],
        text=True,
    )
    info = json.loads(out)
    raw_dur = info.get("format", {}).get("duration")
    dur = round(float(raw_dur), 2) if raw_dur and raw_dur != "N/A" else 0.0
    vcodec = ""
    pix_fmt = ""
    acodec = ""
    achans = 0
    for st in info.get("streams", []):
        if st.get("codec_type") == "video" and not vcodec:
            vcodec = st.get("codec_name", "")
            pix_fmt = st.get("pix_fmt", "")
        elif st.get("codec_type") == "audio" and not acodec:
            acodec = st.get("codec_name", "")
            achans = int(st.get("channels") or 2)
    return {"duration": dur, "vcodec": vcodec, "pix_fmt": pix_fmt, "acodec": acodec, "achans": achans}


def valid_m3u8(m3u8_path: pathlib.Path, expected_dur: float) -> bool:
    if not m3u8_path.exists():
        return False
    try:
        txt = m3u8_path.read_text()
        if "#EXT-X-ENDLIST" not in txt:
            return False
        seg_sum = sum(float(m.group(1)) for m in re.finditer(r"#EXTINF:([0-9.]+)", txt))
        return seg_sum > 0 and abs(seg_sum - expected_dur) < max(15.0, expected_dur * 0.05)
    except Exception:
        return False


def atomic_write_json(path: pathlib.Path, data: dict) -> None:
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\\n")
    tmp.replace(path)


def print_primetime_report(programs: list[dict], anchor: int) -> None:
    total = sum(float(p["duration"]) for p in programs)
    if len(programs) < 2 or total <= 0:
        return
    # Simulate 7 consecutive evenings at 20:00 local time
    today = datetime.date.today()
    seen_8pm = set()
    for d in range(7):
        dt = datetime.datetime(today.year, today.month, today.day, 20, 0) + datetime.timedelta(days=d)
        pos = (dt.timestamp() - anchor) % total
        cur = 0.0
        for idx, p in enumerate(programs):
            if pos < cur + float(p["duration"]):
                seen_8pm.add(idx)
                break
            cur += float(p["duration"])
    drift_min = round(((86400 % total) / 60.0))
    print(f"\\n📺 Broadcast Cycle: {total/3600:.2f}h ({len(programs)} films · shifts +{drift_min}m each day)")
    if len(programs) >= 3 and len(seen_8pm) <= 2:
        print("   💡 Lineup tip: Your total runtime divides evenly near 24h, so 8:00 PM viewers")
        print("      catch the same film most nights. Toss in a 15–40m short film to unlock nightly rotation!")
    elif len(seen_8pm) >= min(len(programs), 5):
        print(f"   ✨ Golden Prime-Time Drift: 8:00 PM viewers catch {len(seen_8pm)} different films across 7 nights!")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--media", default="", help="Override media directory")
    ap.add_argument("--no-imdb", action="store_true", help="Skip keyless IMDb/Wikipedia metadata lookup")
    args = ap.parse_args()

    op_cfg = json.loads(OPERATOR_CFG.read_text()) if OPERATOR_CFG.exists() else {}
    pub_cfg = json.loads(PUBLIC_STATION.read_text()) if PUBLIC_STATION.exists() else {}
    media_dir = pathlib.Path(args.media or op_cfg.get("mediaDir") or (ROOT / "movies")).expanduser().resolve()
    media_dir.mkdir(parents=True, exist_ok=True)
    HLS_DIR.mkdir(parents=True, exist_ok=True)

    # Preserve existing schedule order, custom "note" fields, and custom anchorEpoch!
    existing_sched = {}
    if SCHED_FILE.exists():
        try:
            existing_sched = json.loads(SCHED_FILE.read_text())
        except Exception:
            existing_sched = {}

    anchor_epoch = int(existing_sched.get("anchorEpoch") or 1700000000)
    channel_title = pub_cfg.get("stationName") or existing_sched.get("channel") or "Pirate TV"

    programs: list[dict] = []
    by_source: dict[str, dict] = {}
    used_slugs: set[str] = set()

    for p in existing_sched.get("programs", []):
        slug = p.get("slug")
        if not slug or not (HLS_DIR / slug / "vod.m3u8").exists():
            continue
        programs.append(p)
        used_slugs.add(slug)
        if p.get("source"):
            by_source[p["source"]] = p

    # Discover videos safely (skip hidden/AppleDouble ._* dotfiles and never recurse into public/hls!)
    videos = []
    for p in sorted(media_dir.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in VIDEO_EXTS:
            continue
        if PUBLIC_DIR in p.parents or HLS_DIR in p.parents:
            continue
        rel_parts = p.relative_to(media_dir).parts
        if any(part.startswith(".") for part in rel_parts):
            continue
        videos.append(p)

    if not videos and not programs:
        print(f"No video files found in {media_dir}. Drop .mp4/.mkv files there and re-run!")
        return

    use_imdb = (not args.no_imdb) and op_cfg.get("autoMetadata", True)
    added_count = 0

    for idx, vf in enumerate(videos, 1):
        rel_src = str(vf.relative_to(media_dir))
        if rel_src in by_source:
            entry = by_source[rel_src]
            if valid_m3u8(HLS_DIR / entry["slug"] / "vod.m3u8", float(entry.get("duration") or 0)):
                print(f"[{idx}/{len(videos)}] ✓ Already on air: {entry['title']} ({entry['slug']})")
                continue

        try:
            print(f"[{idx}/{len(videos)}] Probing {vf.name} ...")
            st = probe_streams(vf)
        except Exception as e:
            print(f"   ⚠ Skipping unreadable file {vf.name}: {e}")
            continue

        if not st["vcodec"] or st["duration"] <= 0:
            print(f"   ⚠ Skipping {vf.name} (no valid video stream or zero duration)")
            continue

        raw_title, raw_year = clean_filename(vf.stem)
        cand_slug = base_slug(f"{raw_title}-{raw_year}" if raw_year else raw_title)
        if cand_slug in used_slugs:
            short_hash = hashlib.sha1(rel_src.encode("utf-8")).hexdigest()[:6]
            cand_slug = f"{cand_slug}-{short_hash}"
        used_slugs.add(cand_slug)

        out_dir = HLS_DIR / cand_slug
        m3u8 = out_dir / "vod.m3u8"

        if not valid_m3u8(m3u8, st["duration"]):
            tmp_dir = HLS_DIR / f".tmp-{cand_slug}"
            shutil.rmtree(tmp_dir, ignore_errors=True)
            tmp_dir.mkdir(parents=True, exist_ok=True)

            can_copy_video = st["vcodec"] == "h264" and st["pix_fmt"] in ("yuv420p", "yuvj420p", "")
            v_args = ["-c:v", "copy"] if can_copy_video else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p"]
            if st["acodec"] == "aac" and st["achans"] <= 2:
                a_args = ["-c:a", "copy"]
            elif st["acodec"]:
                a_args = ["-c:a", "aac", "-ac", "2", "-b:a", "160k"]
            else:
                a_args = ["-an"]

            mode_label = (
                "lossless -c copy (zero transcode!)"
                if v_args[1] == "copy" and (a_args[0] == "-an" or a_args[1] == "copy")
                else f"smart remux ({st['vcodec']}/{st['pix_fmt'] or 'std'}/{st['acodec'] or 'silent'} -> h264/aac)"
            )
            print(f"   → Slicing 8s fMP4 segments [{mode_label}] ...")

            map_args = ["-map", "0:v:0"] + (["-map", "0:a:0"] if st["acodec"] else [])
            cmd = [
                "nice", "-n", "19",
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(vf),
                *map_args, *v_args, *a_args,
                "-f", "hls",
                "-hls_time", "8",
                "-hls_playlist_type", "vod",
                "-hls_segment_type", "fmp4",
                "-hls_fmp4_init_filename", "init.mp4",
                "-hls_flags", "independent_segments",
                "-hls_segment_filename", str(tmp_dir / "seg_%04d.mp4"),
                str(tmp_dir / "vod.m3u8"),
            ]
            try:
                subprocess.run(cmd, check=True)
            except BaseException:
                shutil.rmtree(tmp_dir, ignore_errors=True)
                raise

            # Convert sidecar .srt subtitle if present
            srt_cand = vf.with_suffix(".srt")
            if srt_cand.exists():
                vtt_tmp = tmp_dir / "subs.vtt"
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(srt_cand), str(vtt_tmp)], check=False)
                if not vtt_tmp.exists() or vtt_tmp.stat().st_size < 10:
                    vtt_tmp.unlink(missing_ok=True)

            shutil.rmtree(out_dir, ignore_errors=True)
            tmp_dir.rename(out_dir)

        vtt_rel = f"/hls/{cand_slug}/subs.vtt" if (out_dir / "subs.vtt").exists() else None
        is_test_reel = vf.name == "Night.Flight.Sign.On.mp4"
        meta = lookup_metadata(raw_title, raw_year) if (use_imdb and not is_test_reel) else {
            "title": "Station Sign-On Test Pattern" if is_test_reel else raw_title,
            "year": raw_year,
            "director": "",
            "stars": "",
            "imdbId": "",
            "synopsis": "16-second SMPTE color-bars broadcast test loop. Drop .mp4 or .mkv films into your movies folder and run python3 build_hls.py!" if is_test_reel else "",
        }
        entry = {
            "slug": cand_slug,
            "source": rel_src,
            "title": meta["title"],
            "year": meta["year"],
            "director": meta["director"],
            "stars": meta["stars"],
            "imdbId": meta["imdbId"],
            "synopsis": meta["synopsis"],
            "note": "",
            "duration": st["duration"],
            "hls": f"/hls/{cand_slug}/vod.m3u8",
            "vtt": vtt_rel,
        }
        programs.append(entry)
        added_count += 1

        # Atomic incremental publish: existing lineup stays intact while new films append!
        atomic_write_json(SCHED_FILE, {
            "channel": channel_title,
            "anchorEpoch": anchor_epoch,
            "updatedAt": int(time.time()),
            "programs": programs,
        })
        print(f"   ✓ On Air: {entry['title']} ({st['duration']/60:.1f}m) {entry.get('imdbId') or ''}")

    atomic_write_json(SCHED_FILE, {
        "channel": channel_title,
        "anchorEpoch": anchor_epoch,
        "updatedAt": int(time.time()),
        "programs": programs,
    })
    print(f"\\n✓ Broadcast ready! {len(programs)} total film(s) in {SCHED_FILE} ({added_count} newly sliced).")
    print_primetime_report(programs, anchor_epoch)


if __name__ == "__main__":
    main()
"""

SERVE_PY = """#!/usr/bin/env python3
\"\"\"Safe static server for public/ (no directory listing, dotfiles blocked).\"\"\"
import functools
import http.server
import pathlib
import sys


class BroadcastHandler(http.server.SimpleHTTPRequestHandler):
    def list_directory(self, path):
        self.send_error(404, "Directory listing disabled")
        return None

    def do_GET(self):
        parts = [p for p in self.path.split("?")[0].split("/") if p]
        if any(p.startswith(".") for p in parts):
            self.send_error(404, "Not found")
            return
        return super().do_GET()

    def log_message(self, fmt, *args):
        pass


def main():
    bind = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8088
    pub = pathlib.Path(__file__).resolve().parent / "public"
    handler = functools.partial(BroadcastHandler, directory=str(pub))
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    with http.server.ThreadingHTTPServer((bind, port), handler) as httpd:
        httpd.serve_forever()


if __name__ == "__main__":
    main()
"""


def make_favicon(accent: str) -> str:
    acc = sanitize_hex(accent) or "#2bffcc"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="14" fill="#12101a"/>
  <rect x="8" y="14" width="48" height="36" rx="7" fill="none" stroke="{acc}" stroke-width="4"/>
  <line x1="22" y1="6" x2="32" y2="14" stroke="{acc}" stroke-width="3.5" stroke-linecap="round"/>
  <line x1="42" y1="6" x2="32" y2="14" stroke="{acc}" stroke-width="3.5" stroke-linecap="round"/>
  <polygon points="27,24 27,40 41,32" fill="{acc}"/>
</svg>
"""


def make_og_svg(station_name: str, tagline: str, accent: str, bg: str) -> str:
    acc = sanitize_hex(accent) or "#2bffcc"
    bgc = sanitize_hex(bg) or "#0d071a"
    esc_name = html_mod.escape((station_name or "Pirate TV")[:42])
    esc_tag = html_mod.escape((tagline or "24/7 Synchronized Broadcast · Zero Ads · Zero Algorithms")[:78])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <rect width="1200" height="630" fill="{bgc}"/>
  <rect x="48" y="48" width="1104" height="534" rx="24" fill="none" stroke="{acc}" stroke-width="4" stroke-opacity="0.55"/>
  <circle cx="116" cy="128" r="12" fill="#ff3864"/>
  <text x="144" y="137" fill="{acc}" font-family="monospace" font-size="26" font-weight="bold" letter-spacing="4">LIVE 24/7 BROADCAST</text>
  <text x="96" y="310" fill="#ffffff" font-family="sans-serif" font-size="76" font-weight="bold">{esc_name}</text>
  <text x="96" y="385" fill="#b8b8c8" font-family="monospace" font-size="28">{esc_tag}</text>
</svg>
"""


def make_nginx_conf(domain: str, public_dir: pathlib.Path) -> str:
    dom = sanitize_domain(domain) or "tv.example.org"
    pub_str = str(public_dir).replace('"', "")
    return f"""# ─── PIRATE TV TOWER · ZERO-CPU NGINX + CLOUDFLARE EDGE CDN CONFIG ───
# Drop into /etc/nginx/sites-enabled/{dom}.conf and run: sudo nginx -t && sudo systemctl reload nginx
# Because build_hls.py slices into RFC 8216 .mp4 fragments, Cloudflare Free CDN
# caches every 8-second segment at the global edge automatically (CF-Cache-Status: HIT)!

server {{
    listen 80;
    server_name www.{dom};
    server_tokens off;
    return 301 https://{dom}$request_uri;
}}

server {{
    listen 80;
    server_name {dom};
    server_tokens off;

    root "{pub_str}";
    index index.html;
    sendfile on;
    tcp_nopush on;

    location ~ /\\.(?!well-known) {{
        deny all;
    }}

    location = /station.json {{
        add_header Cache-Control "public, max-age=30, s-maxage=60" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    }}

    location = /schedule.json {{
        add_header Cache-Control "public, max-age=30, s-maxage=60" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    }}

    # Immutable 30-day edge caching ONLY on .mp4 media chunks
    location ~* ^/hls/.+\\.mp4$ {{
        default_type video/mp4;
        add_header Cache-Control "public, max-age=604800, s-maxage=2592000, immutable" always;
        add_header Access-Control-Allow-Origin "*" always;
        add_header X-Content-Type-Options "nosniff" always;
    }}

    # Playlists & WebVTT subtitles stay nimble (5m edge cache) so edits propagate fast
    location ~* ^/hls/.+\\.(m3u8|vtt)$ {{
        types {{
            application/vnd.apple.mpegurl m3u8;
            text/vtt vtt;
        }}
        add_header Cache-Control "public, max-age=60, s-maxage=300" always;
        add_header Access-Control-Allow-Origin "*" always;
        add_header X-Content-Type-Options "nosniff" always;
    }}

    location / {{
        add_header Cache-Control "public, max-age=120" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;
        try_files $uri $uri/ =404;
    }}
}}
"""


def make_start_sh(port: int, access_mode: str) -> str:
    safe_mode = access_mode if access_mode in {"lan", "quick-tunnel", "domain"} else "lan"
    safe_port = max(1024, min(65535, int(port or 8088)))
    default_bind = "127.0.0.1" if safe_mode == "quick-tunnel" else "0.0.0.0"
    return f"""#!/usr/bin/env bash
# start-station.sh — Instant Broadcast Server (+ Optional $0 Cloudflare Quick Tunnel)
set -e
DIR="$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)"
PORT="${{1:-{safe_port}}}"
MODE={shlex.quote(safe_mode)}
BIND={shlex.quote(default_bind)}

python3 "$DIR/serve.py" "$BIND" "$PORT" >"$DIR/station-http.log" 2>&1 &
HTTP_PID=$!
trap 'kill $HTTP_PID 2>/dev/null || true' EXIT INT TERM

sleep 0.4
if ! kill -0 "$HTTP_PID" 2>/dev/null; then
  echo "✗ Port ${{PORT}} is already in use! Try another port: bash start-station.sh $((PORT + 1))"
  exit 1
fi

LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || hostname -I 2>/dev/null | awk '{{print $1}}' || echo 'localhost')"

if [[ "$MODE" == "quick-tunnel" ]]; then
  if command -v cloudflared >/dev/null 2>&1; then
    echo "⚡ Opening free public Cloudflare Quick Tunnel (Ctrl+C to stop)..."
    cloudflared tunnel --url "http://127.0.0.1:${{PORT}}"
  else
    echo "⚠ cloudflared is not installed yet, so Quick Tunnel couldn't open a public link."
    echo "  Install it in 10s:  brew install cloudflared   (or: sudo apt install cloudflared)"
    echo "✓ Meanwhile, your station is live locally at: http://127.0.0.1:${{PORT}}"
    wait "$HTTP_PID"
  fi
else
  echo "✓ Station on the air!"
  echo "  • This machine:   http://localhost:${{PORT}}"
  [[ -n "$LAN_IP" && "$LAN_IP" != "localhost" ]] && echo "  • Home Wi-Fi TV:  http://${{LAN_IP}}:${{PORT}}"
  echo "  • Preview vibes:  http://localhost:${{PORT}}/?vibe=kawaii  (or hacker | toybrut | arthouse | vapor | solidarity)"
  wait "$HTTP_PID"
fi
"""


def make_wire_domain_sh(domain: str, port: int) -> str:
    dom = sanitize_domain(domain) or "mychannel.tv"
    safe_port = max(1024, min(65535, int(port or 8088)))
    return f"""#!/usr/bin/env bash
# wire-domain.sh — Zero-Tailscale Custom Domain Tunnel Wiring (Porkbun + Cloudflare)
set -e
RAW_DOM="${{1:-{shlex.quote(dom)}}}"
DOMAIN="$(printf '%s' "$RAW_DOM" | sed -E 's#^https?://##; s#/.*$##; s#^www\\.##')"
TUNNEL_NAME="pirate-tv-$(printf '%s' "$DOMAIN" | tr -cs 'a-zA-Z0-9-' '-' | sed -E 's/^-+|-+$//g')"

echo "═══ WIRING CUSTOM DOMAIN: https://${{DOMAIN}} ═══"
echo "1. Grab an honest domain on https://porkbun.com (~\\$9-\\$11/yr, skip GoDaddy renewal traps!)"
echo "2. Add ${{DOMAIN}} to a free https://dash.cloudflare.com account & point nameservers."
echo ""

if ! command -v cloudflared >/dev/null 2>&1; then
  echo "✗ cloudflared not installed yet. Install: brew install cloudflared  OR  sudo apt install cloudflared"
  exit 1
fi

cloudflared tunnel login
cloudflared tunnel create "$TUNNEL_NAME" || true
cloudflared tunnel route dns "$TUNNEL_NAME" "$DOMAIN"
cloudflared tunnel route dns "$TUNNEL_NAME" "www.$DOMAIN" || true

echo ""
echo "✓ DNS routed! For maximum 0.00% CPU scale (5,000+ viewers via Cloudflare Edge HITs),"
echo "  serve ./public with Nginx using ./nginx-site.conf on port 80 and point cloudflared at http://localhost:80."
echo "  Or test right now with: cloudflared tunnel run --url http://127.0.0.1:{safe_port} $TUNNEL_NAME"
"""


def make_readme(cfg: dict, out_dir: pathlib.Path) -> str:
    name = cfg.get("stationName", "Pirate TV")
    dom = sanitize_domain(cfg.get("domain", "")) or "yourchannel.tv"
    return f"""# 📺 {name} — Zero-CPU 24/7 Broadcast Tower

Built with **Pirate TV Tower** (`pirate-tv.sh`).
Streams synchronized 24/7 cinema & shows to 1 or 10,000 viewers at **`0.00%` CPU** using pre-sliced RFC 8216 Fragmented MP4 (`fMP4`) + wall-clock synchronization + Cloudflare's free global edge CDN.

---

## 🛠️ Hack Your Station (Plain Files, Zero Frameworks!)

Operator scripts stay safely in `{out_dir.name}/`, while **only `public/`** is served to viewers:

| File | What to tweak |
|---|---|
| `public/station.json` | Change `stationName`, `callSign`, `vibe` (`kawaii`, `hacker`, `toybrut`, `arthouse`, `vapor`, `solidarity`), `corners` (`round`, `sharp`, `brut`), `crt` (`off`, `subtle`, `heavy`), or `supportLabel` + `supportUrl`. |
| `public/themes.css` | All 6 WCAG-AA modular color combos & CSS variables in readable vanilla CSS. Add your own `[data-vibe="custom"]` block in seconds! |
| `public/schedule.json` | Reorder films freely, tweak plot synopses, or add a `"note"` host booth intro per film — `build_hls.py` preserves your custom order & notes! |
| `build_hls.py` | Drop new `.mp4` or `.mkv` movies into `{cfg.get("mediaDir")}`, then run `python3 build_hls.py` — auto-fetches IMDb/Wikipedia info (no API key!) and slices 8s `.mp4` segments atomically. |
| `public/index.html` | Single-file vanilla JS broadcast player. Preview vibes live with `?vibe=kawaii`, `?vibe=hacker`, `?vibe=toybrut`, etc. |

---

## 🌐 Honest Domain Guide (Skip the Digital Real-Estate Sleaze!)

Domain registrars are the real-estate agents of the internet — giants like GoDaddy and Namecheap lure you in with `$1.99` year-one promos, then jack renewals to `$35–$50/yr` and upsell fake "privacy protection."

**Do this instead (~$9–$11/yr, zero sleaze):**
1. **Buy your domain at [Porkbun](https://porkbun.com)** (or directly on **Cloudflare Registrar**). Both show honest renewal prices upfront and include free WHOIS privacy.
2. **Create a free [Cloudflare](https://dash.cloudflare.com) account**, add `{dom}`, and paste the 2 Cloudflare nameservers into Porkbun.
3. **Run `./wire-domain.sh {dom}`** + drop `nginx-site.conf` into `/etc/nginx/sites-enabled/`.
   - **Zero Tailscale**: Friends never install an app or type an IP — they just click `https://{dom}`.
   - **Zero Hug-of-Death**: Because segments are static `.mp4` chunks (`s-maxage=2592000, immutable`), Cloudflare caches your broadcast at the edge for free (`CF-Cache-Status: HIT`).

---

## ⚡ Quick Commands

```bash
# Slice new movies & auto-pull IMDb/Wikipedia metadata
python3 build_hls.py

# Start broadcasting locally (or via free instant .trycloudflare.com link)
bash start-station.sh
```
"""


def make_demo_videos(media_dir: pathlib.Path) -> None:
    media_dir.mkdir(parents=True, exist_ok=True)
    existing_vids = [p for p in media_dir.iterdir() if p.is_file() and p.suffix.lower() in {".mp4", ".mkv"} and not p.name.startswith(".") and p.stat().st_size > 10000]
    if existing_vids:
        return
    sample1 = media_dir / "Night.Flight.Sign.On.mp4"
    tmp_sample = media_dir / ".tmp-sign-on.mp4"
    print(f"→ Generating 16s retro SMPTE color-bars sign-on reel ({sample1.name}) ...")
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "smptebars=size=1280x720:rate=24:duration=16",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=16",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ac", "2", "-b:a", "128k",
            str(tmp_sample),
        ],
        check=True,
    )
    tmp_sample.replace(sample1)


def vendor_hls_js(public_dir: pathlib.Path) -> None:
    dest = public_dir / "hls.min.js"
    if dest.exists() and dest.stat().st_size > 50000:
        return
    bundled = pathlib.Path(__file__).resolve().parent / "vendor" / "hls.min.js"
    if bundled.exists() and bundled.stat().st_size > 50000:
        dest.write_bytes(bundled.read_bytes())
        return
    try:
        req = urllib.request.Request(HLS_JS_CDN, headers={"User-Agent": "PirateTVTower/1.0"})
        data = urllib.request.urlopen(req, timeout=15).read()
        if len(data) > 50000:
            dest.write_bytes(data)
    except Exception as e:
        print(f"⚠ Could not download hls.min.js ({e}); Apple Safari native HLS still works offline, or place hls.min.js in {public_dir}")


def make_executable(p: pathlib.Path) -> None:
    p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config-json", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--demo-reel", action="store_true", help="Generate a 16s test reel if mediaDir is empty")
    ap.add_argument("--slice-now", action="store_true", help="Run build_hls.py immediately")
    args = ap.parse_args()

    raw = json.loads(args.config_json)
    out_dir = pathlib.Path(args.out).expanduser().resolve()
    public_dir = out_dir / "public"
    out_dir.mkdir(parents=True, exist_ok=True)
    public_dir.mkdir(parents=True, exist_ok=True)

    media_dir = pathlib.Path(raw.get("mediaDir") or (out_dir / "movies")).expanduser().resolve()
    media_dir.mkdir(parents=True, exist_ok=True)

    vibe = raw.get("vibe") if raw.get("vibe") in VIBE_THEME_COLORS else "vapor"
    custom_accent = sanitize_hex(raw.get("customAccent", ""))
    custom_bg = sanitize_hex(raw.get("customBg", ""))
    domain = sanitize_domain(raw.get("domain", ""))
    support_url = sanitize_http_url(raw.get("supportUrl", ""))
    port = max(1024, min(65535, int(raw.get("port") or 8088)))
    access_mode = raw.get("accessMode") if raw.get("accessMode") in {"lan", "quick-tunnel", "domain"} else "lan"

    # 1. Private operator config (NEVER inside public/!)
    operator_cfg = {
        "mediaDir": str(media_dir),
        "autoMetadata": bool(raw.get("autoMetadata", True)),
        "accessMode": access_mode,
        "domain": domain,
        "port": port,
    }
    (out_dir / "station-config.json").write_text(json.dumps(operator_cfg, indent=2) + "\n")

    # 2. Sanitized public UI config (zero filesystem paths or usernames!)
    public_cfg = {
        "stationName": str(raw.get("stationName") or "Pirate TV").strip(),
        "callSign": str(raw.get("callSign") or "CH 01").strip(),
        "tagline": str(raw.get("tagline") or "").strip(),
        "vibe": vibe,
        "corners": raw.get("corners") if raw.get("corners") in {"default", "round", "sharp", "brut"} else "default",
        "crt": raw.get("crt") if raw.get("crt") in {"default", "off", "subtle", "heavy"} else "default",
        "customAccent": custom_accent,
        "customBg": custom_bg,
        "supportLabel": str(raw.get("supportLabel") or "").strip() if support_url else "",
        "supportUrl": support_url,
        "footerText": str(raw.get("footerText") or "").strip(),
    }
    (public_dir / "station.json").write_text(json.dumps(public_cfg, indent=2) + "\n")
    (public_dir / "themes.css").write_text(THEMES_CSS)
    (public_dir / "index.html").write_text(make_index_html(public_cfg))

    eff_accent = custom_accent or VIBE_ACCENT_DEFAULTS[vibe]
    eff_bg = custom_bg or VIBE_THEME_COLORS[vibe]
    (public_dir / "favicon.svg").write_text(make_favicon(eff_accent))
    (public_dir / "og.svg").write_text(make_og_svg(public_cfg["stationName"], public_cfg["tagline"], eff_accent, eff_bg))

    sched_file = public_dir / "schedule.json"
    if not sched_file.exists():
        sched_file.write_text(json.dumps({"channel": public_cfg["stationName"], "anchorEpoch": 1700000000, "programs": []}, indent=2) + "\n")

    build_py = out_dir / "build_hls.py"
    build_py.write_text(BUILD_HLS_PY)
    make_executable(build_py)

    serve_py = out_dir / "serve.py"
    serve_py.write_text(SERVE_PY)
    make_executable(serve_py)

    start_sh = out_dir / "start-station.sh"
    start_sh.write_text(make_start_sh(port, access_mode))
    make_executable(start_sh)

    wire_sh = out_dir / "wire-domain.sh"
    wire_sh.write_text(make_wire_domain_sh(domain, port))
    make_executable(wire_sh)

    (out_dir / "nginx-site.conf").write_text(make_nginx_conf(domain, public_dir))
    (out_dir / "README.md").write_text(make_readme({**operator_cfg, **public_cfg}, out_dir))

    vendor_hls_js(public_dir)

    if args.demo_reel:
        make_demo_videos(media_dir)

    if args.slice_now:
        subprocess.run(["python3", str(build_py)], check=True)


if __name__ == "__main__":
    main()
