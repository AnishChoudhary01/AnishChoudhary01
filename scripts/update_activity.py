"""Generate GitHub activity SVGs from the official GraphQL API, no dependencies."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import urllib.request
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
ACTIVITY_ASSETS = ("streak.svg", "contributions.svg")
QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
  }
}
"""
PALETTE = ("var(--empty)", "#3d235e", "#6537a5", "#9260e5", "#d8baff")
MONO = "ui-monospace, SFMono-Regular, Consolas, Liberation Mono, monospace"
SANS = "Arial, Helvetica, sans-serif"
INK = "var(--ink)"
MUTED = "var(--muted)"
VIOLET = "var(--violet)"
THEME = """<style>
  :root {
    --ink: #2b1e35;
    --muted: #604d70;
    --violet: #7038ad;
    --ring: #8950cc;
    --empty: #eee8f3;
    --track: #cdb9df;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --ink: #f5eef8;
      --muted: #cdbed8;
      --violet: #cda5fa;
      --ring: #ab76e5;
      --empty: #211a2a;
      --track: #58456b;
    }
  }
</style>"""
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


def text(x,y,label,size=13,color=MUTED,weight=400,extra="",family=MONO):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="{family}" font-size="{size}" font-weight="{weight}" {extra}>{escape(str(label))}</text>'


def shell(height,title,desc,body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>
{THEME}
{body}
</svg>'''


def pending():
    def panel(label):
        return shell(105, label, "Awaiting first data sync. No statistics are shown.",
                     text(28, 38, label, 26, INK, 700, family=SANS)
                     + text(28, 80, "AWAITING FIRST SYNC", 23, VIOLET, 600, family=SANS))

    return panel("Streak statistics"), panel("Contribution calendar")


def streaks(dates, counts, as_of):
    runs = []
    one_day = dt.timedelta(days=1)
    for day, count in sorted(zip(dates, counts)):
        if not count:
            continue
        if runs and runs[-1][1] + one_day == day:
            runs[-1] = (runs[-1][0], day)
        else:
            runs.append((day, day))
    if not runs:
        return None, None
    current = runs[-1] if as_of - runs[-1][1] in (dt.timedelta(), one_day) else None
    longest = max(runs, key=lambda run: run[1] - run[0])
    return current, longest


def period(start, end):
    first = f"{start:%b} {start.day}"
    last = f"{end:%b} {end.day}, {end.year}"
    if start == end:
        return last
    if start.year != end.year:
        first += f", {start.year}"
    return first + " – " + last


def render_streaks(dates, counts, total, updated):
    current, longest = streaks(dates, counts, dt.date.fromisoformat(updated))
    values = [("Total Contributions", f"{total:,}", period(min(dates), max(dates)))]
    for title, run in [("Current Streak", current), ("Longest Streak", longest)]:
        length = (run[1] - run[0]).days + 1 if run else 0
        duration = f"{length:,} {'day' if length == 1 else 'days'}"
        values.append((title, duration, period(*run) if run else "No active dates"))

    elements = [
        text(28, 39, "Streak statistics", 26, INK, 700, family=SANS),
        '<path d="M468 55A54 54 0 1 1 432 55" fill="none" stroke="var(--ring)" '
        'stroke-width="3.5" stroke-linecap="round"/>',
        '<path d="M455 37a15 15 0 1 0 10 22 16 16 0 0 1-10-22Z" fill="var(--violet)"/>',
    ]
    for i, (label, value, dates_label) in enumerate(values):
        x = 150 + i * 300
        if i == 1:
            number, unit = value.split()
            elements.extend([text(x, 116, number, 41, VIOLET, 700, 'text-anchor="middle"', SANS),
                             text(x, 140, unit, 19, MUTED, 600, 'text-anchor="middle"', SANS)])
        else:
            elements.append(text(x, 120, value, 45 if i == 0 else 40, VIOLET, 700, 'text-anchor="middle"', SANS))
        elements.extend([text(x, 186, label, 23, INK, 700, 'text-anchor="middle"', SANS),
                         text(x, 215, dates_label, 19, MUTED, 400, 'text-anchor="middle"', SANS)])
    desc = "; ".join(f"{label}: {value} ({dates_label})" for label, value, dates_label in values)
    return shell(225, "Streak statistics", desc + f". GitHub calendar synced {updated} UTC.", "".join(elements))


def courier_track(start_x, end_x, y):
    parts = [COURIER, f'<path d="M{start_x-12} {y}H{end_x+12}" stroke="var(--track)" stroke-width="1.4"/>']
    if start_x == end_x:
        parts.append(f'<use href="#lunar-courier" transform="translate({end_x} {y})"/>')
    else:
        parts.extend([
            COURIER_MOTION,
            f'<use class="docked-courier" href="#lunar-courier" transform="translate({end_x} {y})"/>',
            f'<g class="motion" opacity="0" transform="translate({start_x} {y})">'
            '<use href="#lunar-courier"/>'
            '<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.08;.94;1" dur="4.8s"/>'
            f'<animateTransform attributeName="transform" type="translate" from="{start_x} {y}" '
            f'to="{end_x} {y}" dur="4.8s"/></g>',
        ])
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
    if not isinstance(total, int) or total < 0:
        raise ValueError("Unexpected statistic")
    stats = render_streaks(dates, counts, total, updated)
    cell = 12
    step = 15
    x0 = 60
    y0 = 122
    positive = sorted(n for n in counts if n > 0)
    # Quartile-based levels keep identical daily counts the same color.
    thresholds = [positive[(len(positive) - 1) * k // 4] for k in (1, 2, 3)] if positive else [0, 0, 0]

    def level(n):
        return 0 if n == 0 else 1 + sum(n > threshold for threshold in thresholds)

    graph = [text(28, 36, "Contribution Calendar", 26, INK, 700, family=SANS)]
    for row, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        graph.append(text(24, y0 + row * step + 10, label, 12))

    previous_month = None
    last_label_x = -100
    for column, week in enumerate(weeks):
        x = x0 + column * step
        for day in week["contributionDays"]:
            date = dt.date.fromisoformat(day["date"])
            month = (date.year, date.month)
            if month != previous_month:
                if x - last_label_x >= 44:
                    graph.append(text(x, y0 - 13, date.strftime("%b"), 12))
                    last_label_x = x
                previous_month = month

            row = day["weekday"]
            if not isinstance(row, int) or not 0 <= row <= 6 or row != (date.weekday() + 1) % 7:
                raise ValueError("Invalid day of week")
            count = day["contributionCount"]
            y = y0 + row * step
            graph.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{PALETTE[level(count)]}">'
                         f'<title>{date}: {count} contribution(s)</title></rect>')

    first_week = x0 + cell // 2
    last_week = first_week + (len(weeks) - 1) * step
    graph.extend(courier_track(first_week, last_week, y0 - 42))

    graph.append(text(28, 257, period(start, end), 17, MUTED, family=SANS))
    graph.append(text(671, 257, "Less", 15, MUTED, family=SANS))
    for i, color in enumerate(PALETTE):
        graph.append(f'<rect x="{714 + i * 20}" y="246" width="14" height="14" rx="2" fill="{color}"/>')
    graph.append(text(826, 257, "More", 15, MUTED, family=SANS))
    contribution = shell(269, "Contribution Calendar",
                         f"GitHub contributions from {start} to {end}: {total:,} contributions.",
                         "".join(graph))
    return stats, contribution


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", default="AnishChoudhary01")
    parser.add_argument("--assets", type=Path, default=ROOT / "assets")
    parser.add_argument("--initialize", action="store_true", help="Create placeholders; never use to refresh live stats.")
    args = parser.parse_args()
    if args.initialize:
        if any((args.assets / name).exists() for name in ACTIVITY_ASSETS):
            parser.error("Refusing to overwrite existing activity assets with placeholders")
        artifacts = pending()
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            parser.error("GITHUB_TOKEN is required for a genuine data sync.")
        user = fetch(args.user, token)
        updated = dt.datetime.now(dt.timezone.utc).date().isoformat()
        artifacts = render(user, updated)
    args.assets.mkdir(parents=True, exist_ok=True)
    for name, content in zip(ACTIVITY_ASSETS, artifacts):
        temp = args.assets/(name+".tmp")
        temp.write_text(content,encoding="utf-8")
        temp.replace(args.assets/name)


if __name__ == "__main__":
    main()
