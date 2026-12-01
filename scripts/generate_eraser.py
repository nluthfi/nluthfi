#!/usr/bin/env python3
"""
Tokyo-Night-styled animated Contribution Eraser & Pencil Redraw SVG generator.
Fetches the user's last-year GitHub contribution calendar via GraphQL and
renders a self-contained SVG:
  - Phase 1: An eraser sweeps along a wavy path across the 53x7 heatmap while
    active cells dissolve into glowing dust (feTurbulence + feDisplacementMap).
  - Phase 2: A wooden pencil sweeps across to redraw the contribution cells.

Env vars:
  GITHUB_LOGIN   - GitHub username (default: nluthfi)
  GITHUB_TOKEN   - GitHub token with public read access
  OUT_PATH       - Output SVG path (default: assets/eraser.svg)
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape as xml_escape

LOGIN = os.environ.get("GITHUB_LOGIN", "nluthfi")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = os.environ.get("OUT_PATH", "assets/eraser.svg")

# ---- Tokyo Night color scheme ----------------------------------------------
BG_START = "#1a1b27"
BG_END = "#13141f"
PANEL_FILL = "rgba(13, 14, 23, 0.56)"
BORDER_COLOR = "#7aa2f7"
TITLE_COLOR = "#c0caf5"
SUBTITLE_COLOR = "#a9b1d6"
EMPTY_FILL = "#c0caf5"
EMPTY_OPACITY = 0.07

# Level 1..4 colors & opacities (Tokyo Night blue -> purple peak)
LEVEL_STYLE = {
    1: ("#7aa2f7", 0.34),
    2: ("#7aa2f7", 0.55),
    3: ("#7aa2f7", 0.78),
    4: ("#bb9af7", 1.00),
}

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

DUR = 22.0
ERASE_START = 0.095   # ~2.09s
ERASE_END = 0.640     # ~14.08s
DRAW_START = 0.720    # ~15.84s
DRAW_END = 0.890      # ~19.58s
NUM_BUCKETS = 12


def fetch_contributions(login, token):
    """Return (total, weeks) where weeks is a list of lists of day dicts."""
    if not token:
        print("warning: GITHUB_TOKEN not set; rendering empty contribution grid", file=sys.stderr)
        return 0, _empty_weeks()

    import requests

    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    resp = requests.post(
        "https://api.github.com/graphql",
        headers=headers,
        json={"query": query, "variables": {"login": login}},
        timeout=20,
    )
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("errors"):
        raise RuntimeError(f"GraphQL error: {payload['errors']}")

    cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(cal.get("totalContributions", 0))
    weeks = []
    for w in cal.get("weeks", []):
        days = []
        for d in w.get("contributionDays", []):
            days.append({
                "date": d["date"],
                "count": int(d["contributionCount"]),
                "level": LEVEL_MAP.get(d["contributionLevel"], 0),
            })
        weeks.append(days)
    return total, weeks


def _empty_weeks():
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=364)
    weeks = []
    cur = start
    while cur <= today:
        week = []
        for _ in range(7):
            if cur > today:
                break
            week.append({"date": cur.isoformat(), "count": 0, "level": 0})
            cur += timedelta(days=1)
        weeks.append(week)
    return weeks


def _eraser_body():
    return '''<g transform="rotate(-22)"><g>
        <ellipse cx="1" cy="17" rx="18" ry="4.5" fill="#000" opacity="0.34" filter="url(#tb)"/>
        <rect x="-17" y="1" width="34" height="14" rx="4" fill="url(#fg)"/>
        <rect x="-17" y="10" width="34" height="5" rx="2.5" fill="#a9b1d6" opacity="0.72"/>
        <rect x="-17" y="-17" width="34" height="19" rx="5" fill="url(#eg)"/>
        <path d="M-17,-12 a5,5 0 0 1 5,-5 h24 a5,5 0 0 1 5,5 z" fill="#ffffff" opacity="0.3"/>
        <rect x="8" y="-17" width="9" height="19" rx="5" fill="#1a1b27" opacity="0.28"/>
        <rect x="-13" y="-14" width="6" height="14" rx="3" fill="#ffffff" opacity="0.22"/>
        <rect x="-17" y="0" width="34" height="2" fill="#1a1b27" opacity="0.35"/>
        <animateTransform attributeName="transform" type="rotate" values="-3.2;3.2;-3.2" dur="0.85s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.5;1" keySplines="0.4 0 0.6 1;0.4 0 0.6 1"/>
      </g></g>'''


def _pencil_body():
    return '''<g transform="rotate(34)"><g>
        <ellipse cx="2" cy="34" rx="7" ry="3" fill="#000" opacity="0.32" filter="url(#tb)"/>
        <polygon points="-2.1,22 2.1,22 0,32" fill="url(#ld)"/>
        <polygon points="-4.4,15 4.4,15 2.1,22 -2.1,22" fill="#f2e2c4"/>
        <polygon points="-7,7 7,7 4.4,15 -4.4,15" fill="url(#wd)"/>
        <polygon points="0.4,7 7,7 4.4,15 0.4,15" fill="#8a6134" opacity="0.34"/>
        <rect x="-7" y="-30" width="4.6" height="37" fill="url(#bd)"/>
        <rect x="-2.4" y="-30" width="4.6" height="37" fill="url(#bl)"/>
        <rect x="2.2" y="-30" width="4.8" height="37" fill="url(#bm)"/>
        <rect x="-1.6" y="-29" width="1.6" height="35" fill="#ffffff" opacity="0.34"/>
        <rect x="-7" y="-38" width="14" height="9" rx="1.4" fill="url(#fr)"/>
        <rect x="-7" y="-35.6" width="14" height="1.2" fill="#565f89" opacity="0.7"/>
        <rect x="-7" y="-32.6" width="14" height="1.2" fill="#565f89" opacity="0.7"/>
        <rect x="-6" y="-46" width="12" height="9" rx="3.6" fill="url(#pk)"/>
        <rect x="-4.6" y="-45" width="3.4" height="6" rx="1.7" fill="#ffffff" opacity="0.28"/>
        <circle cx="0" cy="31" r="5.5" fill="#bb9af7" opacity="0.35"/>
        <circle cx="0" cy="31" r="2.2" fill="#7dcfff" opacity="0.85"/>
        <animateTransform attributeName="transform" type="rotate" values="-2.6;2.6;-2.6" dur="0.7s" repeatCount="indefinite" calcMode="spline" keyTimes="0;0.5;1" keySplines="0.4 0 0.6 1;0.4 0 0.6 1"/>
      </g></g>'''


def build_svg(login, total, weeks):
    W = 860
    H = 250
    num_weeks = max(1, len(weeks))

    # Grid geometry matching the 860x250 card layout
    GRID_X = 46
    GRID_Y = 96
    STEP = 14
    CELL = 11

    # Dissolve displacement filters (one per horizontal bucket across the grid)
    dissolve_filters = []
    for b in range(NUM_BUCKETS):
        frac = b / max(1, NUM_BUCKETS - 1)
        t0 = ERASE_START + frac * (ERASE_END - ERASE_START)
        t1 = min(ERASE_END + 0.04, t0 + 0.032)
        t2 = min(ERASE_END + 0.06, t1 + 0.020)
        t3 = min(DRAW_START - 0.01, t2 + 0.060)
        seed = 3 + b * 7
        dissolve_filters.append(
            f'<filter id="d{b}" x="-70%" y="-70%" width="240%" height="240%">'
            f'<feTurbulence type="fractalNoise" baseFrequency="1.20" numOctaves="4" seed="{seed}" result="n"/>'
            f'<feDisplacementMap in="SourceGraphic" in2="n" scale="0" xChannelSelector="R" yChannelSelector="G" result="disp">'
            f'<animate attributeName="scale" dur="{DUR:.0f}s" repeatCount="indefinite" '
            f'keyTimes="0;{t0:.4f};{t1:.4f};{t2:.4f};{t3:.4f};1" values="0;0;20;20;0;0"/>'
            f'</feDisplacementMap>'
            f'<feGaussianBlur in="disp" stdDeviation="1.4" result="glow"/>'
            f'<feMerge><feMergeNode in="glow"/><feMergeNode in="disp"/></feMerge>'
            f'</filter>'
        )

    # Build base grid sockets and bucketed active cells
    empty_rects = []
    bucket_cells = [[] for _ in range(NUM_BUCKETS)]

    for col, week in enumerate(weeks):
        x = GRID_X + col * STEP
        frac = col / max(1, num_weeks - 1)
        b = min(NUM_BUCKETS - 1, int(frac * NUM_BUCKETS))

        # Erase timing & pencil redraw timing synced to column horizontal progress
        te0 = ERASE_START + frac * (ERASE_END - ERASE_START)
        te1 = min(ERASE_END + 0.03, te0 + 0.032)
        td0 = DRAW_START + frac * (DRAW_END - DRAW_START)
        td1 = min(0.95, td0 + 0.018)

        for row, day in enumerate(week):
            y = GRID_Y + row * STEP
            # Always render the dark socket underneath so erased cells leave the grid
            empty_rects.append(
                f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2.5" fill="{EMPTY_FILL}" fill-opacity="{EMPTY_OPACITY}"/>'
            )
            lvl = day["level"]
            if lvl > 0:
                fill, op = LEVEL_STYLE[lvl]
                peak = min(1.0, op + 0.22)
                bucket_cells[b].append(
                    f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2.5" fill="{fill}" fill-opacity="{op:.2f}">'
                    f'<animate attributeName="fill-opacity" dur="{DUR:.0f}s" repeatCount="indefinite" '
                    f'keyTimes="0;{te0:.4f};{te1:.4f};{td0:.4f};{td1:.4f};0.9500;1" '
                    f'values="{op:.2f};{op:.2f};0;0;{peak:.2f};{op:.2f};{op:.2f}"/>'
                    f'</rect>'
                )

    active_groups = []
    for b, cells in enumerate(bucket_cells):
        if cells:
            active_groups.append(f'<g filter="url(#d{b})">' + "".join(cells) + "</g>")

    # Looping opacity keyframes for eraser (with trailing ghost) and pencil
    def vis_anim(t_in, t_out, peak=1.0):
        t_in_pre = max(0.0, t_in - 0.008)
        t_out_post = min(1.0, t_out + 0.008)
        return (
            f'<animate attributeName="opacity" dur="{DUR:.0f}s" repeatCount="indefinite" '
            f'keyTimes="0;{t_in_pre:.4f};{t_in:.4f};{t_out:.4f};{t_out_post:.4f};1" '
            f'values="0;0;{peak:.2f};{peak:.2f};0;0"/>'
        )

    total_label = f"{total:,} contributions in the last year"

    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Animated contribution eraser for {xml_escape(login)}">
  <defs>
    {"".join(dissolve_filters)}
    <filter id="tb" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="2.5"/>
    </filter>
    <filter id="trail" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="1.6"/>
    </filter>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{BG_START}"/>
      <stop offset="100%" stop-color="{BG_END}"/>
    </linearGradient>
    <radialGradient id="orb0" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#7aa2f7" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#7aa2f7" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orb1" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#bb9af7" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="#bb9af7" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orb2" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#7dcfff" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#7dcfff" stop-opacity="0"/>
    </radialGradient>
    <!-- Eraser gradients (Tokyo Night blue + bright sleeve) -->
    <linearGradient id="eg" x1="0" y1="0" x2="0.7" y2="1">
      <stop offset="0%" stop-color="#7dcfff"/>
      <stop offset="45%" stop-color="#7aa2f7"/>
      <stop offset="100%" stop-color="#3d59a1"/>
    </linearGradient>
    <linearGradient id="fg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#c0caf5"/>
    </linearGradient>
    <!-- Pencil gradients -->
    <linearGradient id="bl" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffd75e"/>
      <stop offset="100%" stop-color="#e0af68"/>
    </linearGradient>
    <linearGradient id="bm" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#e0af68"/>
      <stop offset="100%" stop-color="#b8830a"/>
    </linearGradient>
    <linearGradient id="bd" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#9c6f08"/>
      <stop offset="100%" stop-color="#d9a316"/>
    </linearGradient>
    <linearGradient id="wd" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#f7e3c0"/>
      <stop offset="100%" stop-color="#d9ac6c"/>
    </linearGradient>
    <linearGradient id="ld" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#6b7280"/>
      <stop offset="100%" stop-color="#1a1b27"/>
    </linearGradient>
    <linearGradient id="fr" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#c0caf5"/>
      <stop offset="45%" stop-color="#7f8aa6"/>
      <stop offset="100%" stop-color="#565f89"/>
    </linearGradient>
    <linearGradient id="pk" x1="0" y1="0" x2="0.6" y2="1">
      <stop offset="0%" stop-color="#ffb3bd"/>
      <stop offset="100%" stop-color="#f7768e"/>
    </linearGradient>
    <!-- Sweep paths -->
    <path id="ep" d="M12.0,169.5 C179.0,70.0 252.9,177.5 326.8,155.5 C415.5,103.5 489.4,183.5 578.1,137.5 C666.8,99.5 740.7,173.5 819.0,139.5" fill="none"/>
    <path id="mp" d="M16.0,113.5 C208.6,177.5 297.3,109.5 385.9,149.5 C504.2,179.5 622.4,113.5 815.0,151.5" fill="none"/>
  </defs>

  <style>
    .orb-a {{ animation: floatA 9s ease-in-out infinite; }}
    .orb-b {{ animation: floatB 11s ease-in-out infinite 1.1s; }}
    .orb-c {{ animation: floatC 13s ease-in-out infinite 0.6s; }}
    @keyframes floatA {{ 0%, 100% {{ transform: translate(0, 0); }} 50% {{ transform: translate(16px, 10px); }} }}
    @keyframes floatB {{ 0%, 100% {{ transform: translate(0, 0); }} 50% {{ transform: translate(-14px, 12px); }} }}
    @keyframes floatC {{ 0%, 100% {{ transform: translate(0, 0); }} 50% {{ transform: translate(12px, -10px); }} }}
  </style>

  <g>
    <!-- Background & ambient Tokyo Night orbs -->
    <rect width="{W}" height="{H}" rx="20" fill="url(#bg)"/>
    <ellipse class="orb-a" cx="138" cy="45" rx="206" ry="115" fill="url(#orb0)"/>
    <ellipse class="orb-b" cx="654" cy="55" rx="241" ry="105" fill="url(#orb1)"/>
    <ellipse class="orb-c" cx="499" cy="220" rx="310" ry="85" fill="url(#orb2)"/>

    <!-- Inner glass panel -->
    <rect x="28" y="26" width="804" height="198" rx="20" fill="{PANEL_FILL}" stroke="{BORDER_COLOR}" stroke-opacity="0.48"/>

    <!-- Header & legend -->
    <text x="46" y="58" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="24" font-weight="800" letter-spacing="-0.4" fill="{TITLE_COLOR}">Contribution Activity</text>
    <text x="48" y="80" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="13" font-weight="600" letter-spacing="0.4" fill="{SUBTITLE_COLOR}">{xml_escape(total_label)}</text>

    <text x="648" y="68" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="11" fill="{SUBTITLE_COLOR}" text-anchor="end">Less</text>
    <rect x="656" y="59" width="11" height="11" rx="2.5" fill="{EMPTY_FILL}" fill-opacity="{EMPTY_OPACITY}"/>
    <rect x="671" y="59" width="11" height="11" rx="2.5" fill="#7aa2f7" fill-opacity="0.34"/>
    <rect x="686" y="59" width="11" height="11" rx="2.5" fill="#7aa2f7" fill-opacity="0.55"/>
    <rect x="701" y="59" width="11" height="11" rx="2.5" fill="#7aa2f7" fill-opacity="0.78"/>
    <rect x="716" y="59" width="11" height="11" rx="2.5" fill="#bb9af7" fill-opacity="1"/>
    <text x="735" y="68" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif" font-size="11" fill="{SUBTITLE_COLOR}">More</text>

    <!-- Base sockets -->
    <g>{"".join(empty_rects)}</g>

    <!-- Dissolving & redrawing active cells -->
    {"".join(active_groups)}

    <!-- Eraser ghost trail -->
    <g opacity="0">
      {vis_anim(ERASE_START + 0.008, ERASE_END + 0.008, peak=0.26)}
      <g filter="url(#trail)">{_eraser_body()}</g>
      <animateMotion dur="{DUR:.0f}s" repeatCount="indefinite" rotate="auto" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;{ERASE_START + 0.008:.4f};{ERASE_END + 0.008:.4f};1">
        <mpath href="#ep"/>
      </animateMotion>
    </g>

    <!-- Eraser main -->
    <g opacity="0">
      {vis_anim(ERASE_START, ERASE_END, peak=1.0)}
      {_eraser_body()}
      <animateMotion dur="{DUR:.0f}s" repeatCount="indefinite" rotate="auto" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;{ERASE_START:.4f};{ERASE_END:.4f};1">
        <mpath href="#ep"/>
      </animateMotion>
    </g>

    <!-- Pencil ghost trail -->
    <g opacity="0">
      {vis_anim(DRAW_START + 0.006, DRAW_END + 0.006, peak=0.24)}
      <g filter="url(#trail)">{_pencil_body()}</g>
      <animateMotion dur="{DUR:.0f}s" repeatCount="indefinite" rotate="auto" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;{DRAW_START + 0.006:.4f};{DRAW_END + 0.006:.4f};1">
        <mpath href="#mp"/>
      </animateMotion>
    </g>

    <!-- Pencil main -->
    <g opacity="0">
      {vis_anim(DRAW_START, DRAW_END, peak=1.0)}
      {_pencil_body()}
      <animateMotion dur="{DUR:.0f}s" repeatCount="indefinite" rotate="auto" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;{DRAW_START:.4f};{DRAW_END:.4f};1">
        <mpath href="#mp"/>
      </animateMotion>
    </g>

    <!-- Outer border -->
    <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="19.5" fill="none" stroke="{BORDER_COLOR}" stroke-opacity="0.62"/>
  </g>
</svg>
'''


def main():
    total, weeks = fetch_contributions(LOGIN, TOKEN)
    svg = build_svg(LOGIN, total, weeks)
    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {OUT_PATH} ({total} contributions, {len(weeks)} weeks)")


if __name__ == "__main__":
    main()
