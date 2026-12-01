#!/usr/bin/env python3
"""
Tokyo-Night-styled animated Contribution Eraser SVG generator.
Fetches the user's last-year GitHub contribution calendar via GraphQL
and renders a self-contained SVG where an animated eraser sweeps across
the heatmap, erasing cells column-by-column before restoring them.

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
BG_COLOR = "#1a1b27"
CARD_BG = "#1f2335"
BORDER_COLOR = "#292e42"
TITLE_COLOR = "#c0caf5"
MUTED_COLOR = "#565f89"
ACCENT_BLUE = "#7aa2f7"
ACCENT_PURPLE = "#bb9af7"
ACCENT_CYAN = "#7dcfff"
ERASER_PINK = "#f7768e"
ERASER_PINK_DARK = "#db4b68"
ERASER_SLEEVE = "#7aa2f7"
ERASER_SLEEVE_DARK = "#3d59a1"

# 5-level heatmap ramp (0 = empty, 1..4 = increasing contributions)
LEVEL_COLORS = [
    "#24283b",  # level 0
    "#2e3c64",  # level 1
    "#4d69b8",  # level 2
    "#7aa2f7",  # level 3
    "#bb9af7",  # level 4
]

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

LOOP_SECONDS = 18.0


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


def compute_summary(weeks):
    all_days = [d for w in weeks for d in w]
    active_days = sum(1 for d in all_days if d["count"] > 0)
    best_day = max((d["count"] for d in all_days), default=0)

    streak = 0
    for d in reversed(all_days):
        if d["count"] > 0:
            streak += 1
        elif streak == 0:
            # Allow today to be 0 if yesterday was active
            continue
        else:
            break
    return active_days, best_day, streak


def build_svg(login, total, weeks):
    W = 860
    H = 228
    CELL = 11.0
    GAP = 3.5
    STEP = CELL + GAP

    num_weeks = max(1, len(weeks))
    grid_w = num_weeks * STEP - GAP
    grid_x = (W - grid_w) / 2.0
    grid_y = 72.0
    grid_h = 7 * STEP - GAP

    active_days, best_day, streak = compute_summary(weeks)

    # Month labels above the first week each month appears
    month_labels = []
    seen_month = None
    for col, week in enumerate(weeks):
        if not week:
            continue
        ym = week[0]["date"][:7]
        if ym != seen_month:
            seen_month = ym
            # Avoid crowding the very last column
            if col < num_weeks - 1:
                dt = datetime.strptime(week[0]["date"], "%Y-%m-%d")
                mx = grid_x + col * STEP
                month_labels.append(
                    f'<text x="{mx:.1f}" y="{grid_y - 10:.1f}" class="month">{dt.strftime("%b")}</text>'
                )

    # Per-column keyframes: cells stay visible until eraser sweeps over col,
    # fade out to 0.08 (erased), stay erased, then restore cleanly together.
    sweep_start = 4.0
    sweep_end = 68.0
    restore_start = 82.0
    restore_end = 92.0

    col_keyframes = []
    col_classes = []
    base_cells = []
    active_cols_svg = []

    for col, week in enumerate(weeks):
        x = grid_x + col * STEP
        frac = col / max(1, num_weeks - 1)
        t_hit = sweep_start + frac * (sweep_end - sweep_start)
        t_gone = min(sweep_end + 2.0, t_hit + 1.8)
        t_res = restore_start + frac * (restore_end - restore_start)
        t_back = min(98.0, t_res + 2.5)

        col_keyframes.append(
            f"@keyframes c{col} {{ "
            f"0%, {t_hit:.2f}% {{ opacity: 1; }} "
            f"{t_gone:.2f}%, {t_res:.2f}% {{ opacity: 0; }} "
            f"{t_back:.2f}%, 100% {{ opacity: 1; }} }}"
        )
        col_classes.append(f".col-{col} {{ animation: c{col} {LOOP_SECONDS:.1f}s linear infinite; }}")

        col_active = []
        for row, day in enumerate(week):
            y = grid_y + row * STEP
            # Permanent empty slot underneath so erased cells leave the dark grid socket
            base_cells.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL:.0f}" height="{CELL:.0f}" rx="2.5" fill="{LEVEL_COLORS[0]}" />'
            )
            if day["level"] > 0:
                color = LEVEL_COLORS[day["level"]]
                col_active.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{CELL:.0f}" height="{CELL:.0f}" rx="2.5" fill="{color}" />'
                )

        if col_active:
            active_cols_svg.append(
                f'  <g class="col-{col}">\n    ' + "\n    ".join(col_active) + "\n  </g>"
            )

    # Eraser motion: glides left-to-right across grid while scrubbing up & down
    x_start = grid_x - 36
    x_end = grid_x + grid_w + 18
    y_top = grid_y + 6
    y_bot = grid_y + grid_h - 32

    scrub_steps = 16
    eraser_stops = [
        f"0% {{ transform: translate({x_start:.1f}px, {y_top:.1f}px) rotate(-18deg); opacity: 0; }}",
        f"{sweep_start - 1.5:.2f}% {{ transform: translate({x_start:.1f}px, {y_top:.1f}px) rotate(-18deg); opacity: 1; }}",
    ]
    for i in range(scrub_steps + 1):
        f = i / scrub_steps
        pct = sweep_start + f * (sweep_end - sweep_start)
        ex = grid_x + f * grid_w - 8
        ey = y_top if i % 2 == 0 else y_bot
        rot = -22 if i % 2 == 0 else -12
        eraser_stops.append(
            f"{pct:.2f}% {{ transform: translate({ex:.1f}px, {ey:.1f}px) rotate({rot}deg); opacity: 1; }}"
        )
    eraser_stops.extend([
        f"{sweep_end + 3.0:.2f}% {{ transform: translate({x_end:.1f}px, {y_top:.1f}px) rotate(-18deg); opacity: 0; }}",
        f"100% {{ transform: translate({x_start:.1f}px, {y_top:.1f}px) rotate(-18deg); opacity: 0; }}",
    ])
    eraser_kf = "@keyframes eraserSweep {\n      " + "\n      ".join(eraser_stops) + "\n    }"

    # Legend swatches on top right
    legend_x = W - 156
    legend_y = 26
    legend_rects = []
    for i, c in enumerate(LEVEL_COLORS):
        lx = legend_x + 32 + i * 14
        legend_rects.append(
            f'<rect x="{lx}" y="{legend_y - 9}" width="10" height="10" rx="2" fill="{c}" />'
        )

    title_text = f"{login} / contribution-eraser"
    total_text = f"{total:,} contributions in the last year"

    return f'''<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Animated contribution eraser for {xml_escape(login)}">
  <defs>
    <filter id="eraserShadow" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="4" stdDeviation="4" flood-color="#090a10" flood-opacity="0.65" />
    </filter>
    <style>
      .title {{ font-family: 'Courier New', monospace; font-size: 13px; font-weight: bold; fill: {TITLE_COLOR}; }}
      .subtitle {{ font-family: 'Courier New', monospace; font-size: 11.5px; fill: {ACCENT_BLUE}; }}
      .month {{ font-family: 'Courier New', monospace; font-size: 10px; fill: {MUTED_COLOR}; }}
      .legend {{ font-family: 'Courier New', monospace; font-size: 10px; fill: {MUTED_COLOR}; }}
      .stat-k {{ font-family: 'Courier New', monospace; font-size: 10.5px; fill: {MUTED_COLOR}; }}
      .stat-v {{ font-family: 'Courier New', monospace; font-size: 10.5px; font-weight: bold; fill: {ACCENT_CYAN}; }}
      .eraser {{ animation: eraserSweep {LOOP_SECONDS:.1f}s ease-in-out infinite; }}
      {eraser_kf}
      {" ".join(col_keyframes)}
      {" ".join(col_classes)}
      @media (prefers-reduced-motion: reduce) {{
        .eraser {{ display: none; }}
        {", ".join(f".col-{c}" for c in range(num_weeks))} {{ animation: none; opacity: 1; }}
      }}
    </style>
  </defs>

  <!-- Outer Tokyo Night container -->
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG_COLOR}" stroke="{BORDER_COLOR}" stroke-width="1" />
  <rect x="24" y="48" width="{W - 48}" height="140" rx="10" fill="{CARD_BG}" stroke="{BORDER_COLOR}" stroke-width="1" />

  <!-- Header -->
  <circle cx="34" cy="26" r="4" fill="{ACCENT_PURPLE}" />
  <text x="46" y="30" class="title">{xml_escape(title_text)}</text>
  <text x="300" y="30" class="subtitle">{xml_escape(total_text)}</text>

  <!-- Legend -->
  <text x="{legend_x}" y="{legend_y}" class="legend">Less</text>
  {"".join(legend_rects)}
  <text x="{legend_x + 106}" y="{legend_y}" class="legend">More</text>

  <!-- Month labels -->
  {"".join(month_labels)}

  <!-- Base empty grid sockets -->
  <g>
    {"".join(base_cells)}
  </g>

  <!-- Animated active contribution columns -->
{chr(10).join(active_cols_svg)}

  <!-- Animated Eraser -->
  <g class="eraser" filter="url(#eraserShadow)">
    <!-- Pink rubber tip -->
    <rect x="0" y="0" width="22" height="32" rx="4" fill="{ERASER_PINK}" />
    <rect x="0" y="25" width="22" height="7" rx="2" fill="{ERASER_PINK_DARK}" />
    <!-- Blue sleeve -->
    <rect x="16" y="0" width="26" height="32" rx="4" fill="{ERASER_SLEEVE}" />
    <rect x="16" y="25" width="26" height="7" rx="2" fill="{ERASER_SLEEVE_DARK}" />
    <!-- Highlight stripe -->
    <rect x="20" y="5" width="18" height="3" rx="1.5" fill="{TITLE_COLOR}" opacity="0.45" />
    <!-- Eraser crumb dots -->
    <circle cx="-4" cy="28" r="2" fill="{ACCENT_PURPLE}" opacity="0.8" />
    <circle cx="-8" cy="21" r="1.5" fill="{ACCENT_CYAN}" opacity="0.7" />
    <circle cx="-3" cy="14" r="1.3" fill="{ERASER_PINK}" opacity="0.75" />
  </g>

  <!-- Footer stats -->
  <text x="28" y="210" class="stat-k">ACTIVE DAYS: <tspan class="stat-v">{active_days}</tspan>   ·   BEST DAY: <tspan class="stat-v">{best_day}</tspan>   ·   STREAK: <tspan class="stat-v">{streak}d</tspan></text>
  <text x="{W - 28}" y="210" text-anchor="end" class="stat-k">TOKYO NIGHT · ERASER</text>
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
