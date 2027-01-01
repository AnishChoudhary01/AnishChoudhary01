"""Generate GitHub activity SVGs from the official GraphQL API, no dependencies."""
import argparse
from collections import Counter
import datetime as dt
import json
import os
from pathlib import Path
import urllib.request
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
ACTIVITY_ASSETS = ("activity-overview.svg", "activity-overview-mobile.svg", "contributions.svg")
QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    createdAt
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
  }
}
"""
HISTORY_QUERY = """
query($login: String!, $start: DateTime!, $end: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $start, to: $end) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""
LANGUAGE_FIELDS = """
  pageInfo { hasNextPage endCursor }
  edges { size node { name } }
"""
REPOSITORIES_QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(first: 50, after: $cursor, privacy: PUBLIC, ownerAffiliations: [OWNER], isFork: false) {
      pageInfo { hasNextPage endCursor }
      nodes {
        id
        languages(first: 100) { """ + LANGUAGE_FIELDS + """ }
      }
    }
  }
}
"""
MORE_LANGUAGES_QUERY = """
query($id: ID!, $cursor: String!) {
  node(id: $id) {
    ... on Repository {
      languages(first: 100, after: $cursor) { """ + LANGUAGE_FIELDS + """ }
    }
  }
}
"""
PALETTE = ("var(--empty)", "#3d235e", "#6537a5", "#9260e5", "#d8baff")
LANGUAGE_PALETTE = ("#884bc6", "#c99cf0", "#a370e1", "#5f328a", "#ddbbf4", "#7953b6", "#b18ad4")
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


def graphql(query, variables, token):
    payload = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=payload,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                 "User-Agent": "Midnight-Protocol-Profile"})
    with urllib.request.urlopen(req, timeout=30) as response:
        data = json.load(response)
    if data.get("errors"):
        raise RuntimeError("GitHub GraphQL returned errors: " + "; ".join(
            error.get("message", "unknown error") for error in data["errors"]))
    return data["data"]


def fetch(login, token):
    user = graphql(QUERY, {"login": login}, token).get("user")
    if not user or user["login"].lower() != login.lower():
        raise ValueError("GitHub did not return the requested user.")
    return user


def annual_windows(created, now):
    """Yield inclusive API timestamps for separate, nonoverlapping calendar years."""
    if created > now:
        raise ValueError("GitHub returned an account creation time in the future.")
    zone = dt.timezone.utc
    first = created.date()
    while first <= now.date():
        last = min(now.date(), dt.date(first.year, 12, 31), first + dt.timedelta(days=364))
        start = max(created, dt.datetime.combine(first, dt.time.min, zone))
        end = min(now, dt.datetime.combine(last, dt.time.max, zone))
        yield start, end
        first = last + dt.timedelta(days=1)


def fetch_lifetime(login, token, created, now):
    totals = {}
    for start, end in annual_windows(created, now):
        response = graphql(HISTORY_QUERY, {
            "login": login, "start": start.isoformat(), "end": end.isoformat(),
        }, token)
        weeks = response["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        period_counts = {}
        for week in weeks:
            for value in week["contributionDays"]:
                day = dt.date.fromisoformat(value["date"])
                if start.date() <= day <= end.date():
                    count = value["contributionCount"]
                    if type(count) is not int or count < 0:
                        raise ValueError(f"GitHub returned an invalid contribution count for {day}.")
                    if period_counts.setdefault(day, count) != count:
                        raise ValueError(f"GitHub returned conflicting contribution counts for {day}.")
        expected = (end.date() - start.date()).days + 1
        if len(period_counts) != expected:
            raise ValueError(f"GitHub returned {len(period_counts)} of {expected} dates for {start.year}.")
        totals.update(period_counts)
    return totals


def next_cursor(page):
    info = page["pageInfo"]
    if not info["hasNextPage"]:
        return None
    if not info["endCursor"]:
        raise ValueError("GitHub returned an incomplete page cursor.")
    return info["endCursor"]


def fetch_languages(login, token):
    totals = Counter()
    cursor = None
    while True:
        repositories = graphql(REPOSITORIES_QUERY, {"login": login, "cursor": cursor}, token)
        repositories = repositories["user"]["repositories"]
        for repository in repositories["nodes"]:
            languages = repository["languages"]
            while languages is not None:
                for edge in languages["edges"]:
                    totals[edge["node"]["name"]] += edge["size"]
                language_cursor = next_cursor(languages)
                if language_cursor is None:
                    break
                response = graphql(MORE_LANGUAGES_QUERY,
                                   {"id": repository["id"], "cursor": language_cursor}, token)
                languages = response["node"]["languages"]
        cursor = next_cursor(repositories)
        if cursor is None:
            return totals


def text(x,y,label,size=13,color=MUTED,weight=400,extra="",family=MONO):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="{family}" font-size="{size}" font-weight="{weight}" {extra}>{escape(str(label))}</text>'


def shell(height,title,desc,body,width=900):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>
{THEME}
{body}
</svg>'''


def pending():
    def panel(label):
        return shell(105, label, "Awaiting first data sync. No statistics are shown.",
                     text(28, 38, label, 26, INK, 700, family=SANS)
                     + text(28, 80, "AWAITING FIRST SYNC", 23, VIOLET, 600, family=SANS))

    overview = panel("Activity overview")
    return overview, overview, panel("Contribution calendar")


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


def streak_column(daily, created, as_of):
    if not daily or min(daily) != created or max(daily) != as_of:
        raise ValueError("The lifetime contribution dates do not match the account history.")
    if len(daily) != (as_of - created).days + 1:
        raise ValueError("The lifetime contribution history contains missing days.")
    current, longest = streaks(daily.keys(), daily.values(), as_of)
    values = [("Total Contributions", f"{sum(daily.values()):,}", (created, as_of))]
    for title, run in [("Current Streak", current), ("Longest Streak", longest)]:
        length = (run[1] - run[0]).days + 1 if run else 0
        values.append((title, f"{length:,} {'day' if length == 1 else 'days'}", run))

    elements = [
        text(12, 25, "Streak Statistics", 20, INK, 700, family=SANS),
        text(12, 48, f"GitHub member since {period(created, created)}", 15, MUTED, family=SANS),
        '<g transform="translate(218 108) scale(.75) translate(-450 -106)">',
        '<path d="M468 55A54 54 0 1 1 432 55" fill="none" stroke="var(--ring)" '
        'stroke-width="3.5" stroke-linecap="round"/>',
        '<path d="M455 37a15 15 0 1 0 10 22 16 16 0 0 1-10-22Z" fill="var(--violet)"/>',
        "</g>",
    ]
    summaries = []
    for i, (label, value, dates) in enumerate(values):
        x = 73 + i * 145
        center = 'text-anchor="middle"'
        if i == 1:
            number, unit = value.split()
            elements.extend([text(x, 116, number, 31, VIOLET, 700, center, SANS),
                             text(x, 135, unit, 14, MUTED, 600, center, SANS)])
        else:
            elements.append(text(x, 119, value, 34 if i == 0 else 30, VIOLET, 700, center, SANS))
        fit = center + (' textLength="134" lengthAdjust="spacingAndGlyphs"' if i == 0 else "")
        elements.append(text(x, 169, label, 17, INK, 700, fit, SANS))
        if dates:
            start, end = dates
            elements.append(text(x, 192, period(start, start), 14, MUTED, 400, center, SANS))
            if start != end:
                elements.append(text(x, 210, f"to {period(end, end)}", 14, MUTED, 400, center, SANS))
        else:
            elements.append(text(x, 192, "No active dates", 14, MUTED, 400, center, SANS))
        summaries.append(f"{label}: {value} ({period(*dates) if dates else 'No active dates'})")
    return "".join(elements), "; ".join(summaries)


def language_column(language_bytes):
    if any(type(value) is not int or value < 0 for value in language_bytes.values()):
        raise ValueError("Invalid GitHub language byte count.")
    ranked = sorted(((name, size) for name, size in language_bytes.items()
                     if size and name.casefold() != "jupyter notebook"),
                    key=lambda item: (-item[1], item[0].casefold()))
    elements = [
        text(12, 25, "Most Used Languages", 20, INK, 700, family=SANS),
        text(12, 48, "Excludes Jupyter Notebook", 15, MUTED, family=SANS),
    ]
    if not ranked:
        elements.append(text(12, 92, "No source-language bytes reported.", 16, MUTED, family=SANS))
        return "".join(elements), "No source-language bytes reported, excluding Jupyter Notebook."
    total = sum(size for _, size in ranked)
    entries = ranked[:6]
    if len(ranked) > 6:
        entries.append(("Other", sum(size for _, size in ranked[6:])))
    cursor = 0
    summaries = []
    for i, (name, size) in enumerate(entries):
        color = LANGUAGE_PALETTE[i]
        x0 = 12 + 412 * cursor / total
        cursor += size
        x1 = 12 + 412 * cursor / total
        elements.append(f'<rect class="language-segment" x="{x0:.5f}" y="64" width="{x1-x0:.5f}" height="14" fill="{color}"/>')
        x = 12 + i % 2 * 212
        y = 105 + i // 2 * 26
        percent = "<0.1%" if size / total < .001 else f"{size / total:.1%}"
        elements.append(f'<circle cx="{x+5}" cy="{y-5}" r="5" fill="{color}"/>')
        fit = 'textLength="130" lengthAdjust="spacingAndGlyphs"' if len(name) > 17 else ""
        elements.extend([text(x + 18, y, name, 16, INK, 600, fit, SANS),
                         text(x + 200, y, percent, 16, VIOLET, 600, 'text-anchor="end"', SANS)])
        summaries.append(f"{name}: {percent}")
    elements.append(text(12, 210, "Detected bytes in owned public repositories, excluding forks.", 13, MUTED, family=SANS))
    return "".join(elements), "Excludes Jupyter Notebook. " + "; ".join(summaries)


def render_overviews(daily, created, as_of, language_bytes):
    streak, streak_desc = streak_column(daily, created, as_of)
    languages, languages_desc = language_column(language_bytes)
    title = "Lifetime GitHub contribution statistics and most used languages"
    desc = f"GitHub account created {created}. {streak_desc}. {languages_desc}."
    desktop = shell(222, title, desc, streak + '<g transform="translate(464 0)">' + languages + '</g>')
    mobile = shell(445, title, desc, streak + '<g transform="translate(0 222)">' + languages + '</g>', width=436)
    return desktop, mobile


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


def render_calendar(user):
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
    return contribution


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
        now = dt.datetime.now(dt.timezone.utc)
        created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00")).astimezone(dt.timezone.utc)
        daily = fetch_lifetime(args.user, token, created, now)
        languages = fetch_languages(args.user, token)
        artifacts = (*render_overviews(daily, created.date(), now.date(), languages), render_calendar(user))
    args.assets.mkdir(parents=True, exist_ok=True)
    for name, content in zip(ACTIVITY_ASSETS, artifacts):
        temp = args.assets/(name+".tmp")
        temp.write_text(content,encoding="utf-8")
        temp.replace(args.assets/name)


if __name__ == "__main__":
    main()
