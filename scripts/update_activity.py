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

    cell = 12
    step = 15
    x0 = 60
    y0 = 66
    positive = sorted(n for n in counts if n > 0)
    # Quartile-based levels keep identical daily counts the same color.
    thresholds = [positive[(len(positive) - 1) * k // 4] for k in (1, 2, 3)] if positive else [0, 0, 0]

    def level(n):
        return 0 if n == 0 else 1 + sum(n > threshold for threshold in thresholds)

    graph = ['<style>@media (prefers-reduced-motion: reduce) { .motion { display: none } }</style>',
             text(24, 27, "Contribution calendar", 15, PLUM, 700)]
    for row, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        graph.append(text(24, y0 + row * step + 10, label, 11))

    previous_month = None
    last_label_x = -100
    for column, week in enumerate(weeks):
        x = x0 + column * step
        for day in week["contributionDays"]:
            date = dt.date.fromisoformat(day["date"])
            month = (date.year, date.month)
            if month != previous_month:
                if x - last_label_x >= 44:
                    graph.append(text(x, 53, date.strftime("%b"), 11))
                    last_label_x = x
                previous_month = month

            row = day["weekday"]
            if not isinstance(row, int) or not 0 <= row <= 6 or row != (date.weekday() + 1) % 7:
                raise ValueError("Invalid day of week")
            count = day["contributionCount"]
            y = y0 + row * step
            graph.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{PALETTE[level(count)]}">'
                         f'<title>{date}: {count} contribution(s)</title></rect>')

    # Keep the original violet scanner on a separate track below the heatmap.
    distance = (len(weeks) - 1) * step
    graph.append(f'<path d="M{x0} 183H{x0 + distance + cell}" stroke="#382452" stroke-width="2"/>')
    if distance:
        graph.append(f'<g class="motion"><circle cx="{x0 + cell // 2}" cy="183" r="3" fill="{PALETTE[-1]}">'
                     f'<animateTransform attributeName="transform" type="translate" values="0 0;{distance} 0;0 0" '
                     'dur="15s" repeatCount="indefinite"/></circle></g>')

    graph.append(text(24, 210, f"{total:,} contributions · {active:,} active days", 12, INK))
    graph.append(text(685, 210, "Less", 11))
    for i, color in enumerate(PALETTE):
        graph.append(f'<rect x="{725 + i * 16}" y="200" width="12" height="12" rx="2" fill="{color}"/>')
    graph.append(text(814, 210, "More", 11))
    contribution = shell(227, "Contribution calendar",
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
