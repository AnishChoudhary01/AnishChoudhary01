"""Generate GitHub activity SVGs from the official GraphQL API, no dependencies."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import urllib.request
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    repositories(first: 1, privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
    followers { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
  }
}
"""
PALETTE = ["#1d1727", "#3d235e", "#6537a5", "#9260e5", "#d8baff"]
MONO = "ui-monospace, SFMono-Regular, Consolas, Liberation Mono, monospace"
INK = "#f4f0eb"
PLUM = "#bfa1cd"
COURIER = """<defs>
  <g id="lunar-courier" stroke-linejoin="round">
    <path d="M-24-5q10-4 25-3l26-1-5 5-39 3Z" fill="#442750" stroke="#b893ce" stroke-width="1.3"/>
    <path d="M-27-2h10m-14 3h17" stroke="#8c639f" stroke-width="1.2" stroke-linecap="round"/>
    <path d="M-7-20 7-21l7 8-6 7H-9l-3-7Z" fill="#d9c3e2" stroke="#17101e" stroke-width="1.7"/>
    <path d="M-4-11l-4 5h-6l-1-3 7-6m13 4 6 4h8l1-3-9-5" fill="#f4f0eb" stroke="#17101e" stroke-width="1.4"/>
    <path d="M-5-19q-8 4-19-1l3 5-5 2q11 4 21-1Z" fill="#a06bb3" stroke="#23152a" stroke-width="1.2"/>
    <ellipse cx="1" cy="-28" rx="13" ry="12" fill="#f4f0eb" stroke="#17101e" stroke-width="1.8"/>
    <path d="M1-37q8 0 11 7-1 9-12 10-4-4-4-8 0-5 5-9Z" fill="#3e2850"/>
    <path d="M2-34q4 0 6 4" fill="none" stroke="#d9b8e7" stroke-width="1.6" stroke-linecap="round"/>
    <path d="M-9-31l3-2m-4 7h2" stroke="#9b719e" stroke-width="1" stroke-linecap="round"/>
  </g>
</defs>"""
COURIER_MOTION = """<style>
  @media (prefers-reduced-motion: reduce) { .motion { display: none } }
  @media (prefers-reduced-motion: no-preference) {
    .docked-courier { animation: dock-courier 4.8s linear both }
  }
  @keyframes dock-courier {
    0%, 95% { opacity: 0 }
    100% { opacity: 1 }
  }
</style>"""


def fetch(login, token):
    payload = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=payload,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                 "User-Agent": "Midnight-Protocol-Profile"})
    with urllib.request.urlopen(req, timeout=30) as response:
        data = json.load(response)
    if data.get("errors"):
        raise RuntimeError("GitHub GraphQL returned errors: " + "; ".join(
            error.get("message", "unknown error") for error in data["errors"]))
    user = data.get("data", {}).get("user")
    if not user or user["login"].lower() != login.lower():
        raise ValueError("GitHub did not return the requested user.")
    return user


def text(x,y,label,size=13,color="#c3b6d3",weight=400,extra=""):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="{MONO}" font-size="{size}" font-weight="{weight}" {extra}>{escape(str(label))}</text>'


def shell(height,title,desc,body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>
<rect x="1" y="1" width="898" height="{height-2}" fill="#100d14" stroke="#59445c"/>
{body}
</svg>'''


def pending():
    def panel(label):
        return shell(142, label, "Awaiting first data sync. No statistics are shown.",
                     text(28, 43, label, 28, PLUM, 700)
                     + '<path d="M28 64H872" stroke="#57405a"/>'
                     + text(28, 112, "AWAITING FIRST SYNC", 31, INK, 700))

    return panel("GitHub statistics"), panel("Contribution calendar")


def courier_tracks(tracks):
    parts = [COURIER]
    for start_x, end_x, y in tracks:
        parts.append(f'<path d="M{start_x-14} {y}H{end_x+14}" stroke="#76577d" stroke-width="1.4"/>')

    start_x, end_x, y = tracks[-1]
    moving = end_x > start_x
    docked_class = ' class="docked-courier"' if moving else ""
    parts.append(f'<use{docked_class} href="#lunar-courier" transform="translate({end_x} {y})"/>')
    if moving:
        parts.append(COURIER_MOTION)
        timings = [(0, 4.8)] if len(tracks) == 1 else [(0, 2.3), (2.5, 2.3)]
        for (start_x, end_x, y), (begin, duration) in zip(tracks, timings):
            parts.append(f'<g class="motion" opacity="0" transform="translate({start_x} {y})">'
                         '<use href="#lunar-courier"/>'
                         f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.09;.94;1" begin="{begin}s" dur="{duration}s"/>'
                         f'<animateTransform attributeName="transform" type="translate" from="{start_x} {y}" to="{end_x} {y}" begin="{begin}s" dur="{duration}s"/>'
                         '</g>')
    return parts


def render(user, updated):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = calendar["weeks"]
    if not 1 <= len(weeks) <= 54:
        raise ValueError("Unexpected contribution calendar length")
    days = [day for week in weeks for day in week["contributionDays"]]
    if not days:
        raise ValueError("Empty calendar response")
    dates = [dt.date.fromisoformat(day["date"]) for day in days]
    counts = [day["contributionCount"] for day in days]
    if any(not isinstance(n, int) or n < 0 for n in counts):
        raise ValueError("Invalid contribution counts")
    if len(set(dates)) != len(dates):
        raise ValueError("Duplicate calendar dates")
    start, end = min(dates), max(dates)
    total = calendar["totalContributions"]
    active = sum(n > 0 for n in counts)
    values = [
        ("CONTRIBUTIONS", total),
        ("ACTIVE DAYS", active),
        ("PUBLIC REPOS", user["repositories"]["totalCount"]),
        ("FOLLOWERS", user["followers"]["totalCount"])
    ]
    if any(not isinstance(n,int) or n<0 for _,n in values):
        raise ValueError("Unexpected statistic")
    elements = [text(28, 41, "GitHub statistics", 28, INK, 700),
                text(872, 41, f"Updated {updated} UTC", 24, PLUM, extra='text-anchor="end"'),
                '<path d="M28 59H872M28 171H872" stroke="#57405a"/>']
    for i, (label, value) in enumerate(values):
        x = 28 + (i % 2) * 446
        baseline = 115 + (i // 2) * 112
        elements += [text(x, baseline, f"{value:,}", 50, INK, 700),
                     text(x, baseline + 36, label, 26, PLUM, 700)]
    stats = shell(278, "GitHub statistics",
                  "; ".join(f"{label}: {value:,}" for label, value in values) + f". Updated {updated}.",
                  "".join(elements))

    cell = 20
    column_pitch = 28
    row_pitch = 24
    x0 = 106
    band_pitch = 266
    # Long ranges wrap once so individual days are still visible at phone widths.
    band_width = (len(weeks) + 1) // 2 if len(weeks) > 27 else len(weeks)
    positive = sorted(n for n in counts if n > 0)
    # Quartile-based levels avoid arbitrary inflated values, with equal counts kept equal.
    thresholds = [positive[(len(positive)-1)*k//4] for k in (1,2,3)] if positive else [0,0,0]
    def level(n):
        return 0 if n == 0 else 1 + sum(n>t for t in thresholds)
    graph = [text(28, 36, "Contribution calendar", 26, INK, 700),
             text(872, 36, f"{start} to {end}", 23, PLUM, extra='text-anchor="end"')]
    tracks = []
    for band, offset in enumerate(range(0, len(weeks), band_width)):
        band_weeks = weeks[offset:offset + band_width]
        track_y = 93 + band * band_pitch
        y0 = track_y + 43
        tracks.append((x0 + cell // 2, x0 + (len(band_weeks) - 1) * column_pitch + cell // 2, track_y))
        for row, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
            graph.append(text(28, y0 + row * row_pitch + 17, label, 23))

        previous_month = None
        last_label_x = -100
        for column, week in enumerate(band_weeks):
            x = x0 + column * column_pitch
            for day in week["contributionDays"]:
                date = dt.date.fromisoformat(day["date"])
                month = (date.year, date.month)
                if month != previous_month and x - last_label_x >= 62:
                    graph.append(text(x, y0 - 11, date.strftime("%b"), 23))
                    previous_month = month
                    last_label_x = x

                row = day["weekday"]
                if not isinstance(row, int) or not 0 <= row <= 6 or row != (date.weekday() + 1) % 7:
                    raise ValueError("Invalid day of week")
                count = day["contributionCount"]
                y = y0 + row_pitch * row
                graph.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{PALETTE[level(count)]}"><title>{date}: {count} contribution(s)</title></rect>')

    graph.extend(courier_tracks(tracks))
    footer = tracks[-1][2] + 251
    graph += [f'<path d="M28 {footer-24}H872" stroke="#57405a"/>',
              text(28, footer + 11, f"{total:,} contributions · {active:,} active days", 23, INK),
              text(618, footer + 11, "Less", 21)]
    for i, color in enumerate(PALETTE):
        graph.append(f'<rect x="{682+i*22}" y="{footer-5}" width="18" height="18" rx="2" fill="{color}"/>')
    graph.append(text(801, footer + 11, "More", 21))
    courier_description = ("A lunar courier travels above the calendar cells." if len(weeks) > 1
                           else "A lunar courier rests above the calendar cells.")
    contribution = shell(footer + 37, "Contribution calendar",
                         f"GitHub contributions from {start} to {end}: {total:,} contributions. "
                         + courier_description, "".join(graph))
    return stats, contribution


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", default="AnishChoudhary01")
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--initialize", action="store_true", help="Create placeholders; never use to refresh live stats.")
    args = parser.parse_args()
    if args.initialize:
        if any((args.assets/name).exists() for name in ("stats.svg","contributions.svg")):
            parser.error("Refusing to overwrite existing activity assets with placeholders")
        artifacts = pending()
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            parser.error("GITHUB_TOKEN is required for a genuine data sync.")
        user = fetch(args.user,token)
        artifacts = render(user,dt.datetime.now(dt.timezone.utc).date().isoformat())
    args.assets.mkdir(parents=True, exist_ok=True)
    for name,content in zip(("stats.svg","contributions.svg"),artifacts):
        temp = args.assets/(name+".tmp")
        temp.write_text(content,encoding="utf-8")
        temp.replace(args.assets/name)


if __name__ == "__main__":
    main()
