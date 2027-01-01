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
ACTIVITY_ASSETS = ("activity-overview.svg", "activity-overview-mobile.svg")
QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    createdAt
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
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --ink: #f5eef8;
      --muted: #cdbed8;
      --violet: #cda5fa;
      --ring: #ab76e5;
    }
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
    def panel(width):
        return shell(90, "Activity overview", "Awaiting first data sync. No statistics are shown.",
                     text(12, 26, "Activity overview", 16, INK, 600, family=SANS)
                     + text(12, 52, "AWAITING FIRST SYNC", 14, VIOLET, 500, family=SANS), width=width)

    return panel(900), panel(436)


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
        text(12, 19, "Streak Statistics", 16, INK, 600, family=SANS),
        '<g transform="translate(218 74) scale(.54) translate(-450 -106)">',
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
            elements.extend([text(x, 79, number, 23, VIOLET, 500, center, SANS),
                             text(x, 94, unit, 12, MUTED, 400, center, SANS)])
        else:
            elements.append(text(x, 80, value, 24 if i == 0 else 23, VIOLET, 500, center, SANS))
        elements.append(text(x, 121, label, 13, INK, 500, center, SANS))
        summaries.append(f"{label}: {value} ({period(*dates) if dates else 'No active dates'})")
    return "".join(elements), "; ".join(summaries)


def language_column(language_bytes):
    if any(type(value) is not int or value < 0 for value in language_bytes.values()):
        raise ValueError("Invalid GitHub language byte count.")
    ranked = sorted(((name, size) for name, size in language_bytes.items()
                     if size and name.casefold() != "jupyter notebook"),
                    key=lambda item: (-item[1], item[0].casefold()))
    elements = [
        text(12, 19, "Most Used Languages", 16, INK, 600, family=SANS),
    ]
    if not ranked:
        elements.append(text(12, 52, "No source-language bytes, excluding Jupyter Notebook.", 13, MUTED, family=SANS))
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
        elements.append(f'<rect class="language-segment" x="{x0:.5f}" y="34" width="{x1-x0:.5f}" height="10" fill="{color}"/>')
        x = 12 + i % 2 * 212
        y = 64 + i // 2 * 19
        percent = "<0.1%" if size / total < .001 else f"{size / total:.1%}"
        elements.append(f'<circle cx="{x+4}" cy="{y-4}" r="3.5" fill="{color}"/>')
        fit = 'textLength="130" lengthAdjust="spacingAndGlyphs"' if len(name) > 17 else ""
        elements.extend([text(x + 14, y, name, 13, INK, 400, fit, SANS),
                         text(x + 200, y, percent, 13, VIOLET, 500, 'text-anchor="end"', SANS)])
        summaries.append(f"{name}: {percent}")
    elements.append(text(12, 143, "Public source bytes · excludes Jupyter Notebook", 12, MUTED, family=SANS))
    return "".join(elements), "Excludes Jupyter Notebook. " + "; ".join(summaries)


def render_overviews(daily, created, as_of, language_bytes):
    streak, streak_desc = streak_column(daily, created, as_of)
    languages, languages_desc = language_column(language_bytes)
    title = "Lifetime GitHub contribution statistics and most used languages"
    desc = f"GitHub account created {created}. {streak_desc}. {languages_desc}."
    desktop = shell(156, title, desc, streak + '<g transform="translate(464 0)">' + languages + '</g>')
    mobile = shell(288, title, desc, streak + '<g transform="translate(0 132)">' + languages + '</g>', width=436)
    return desktop, mobile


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
        artifacts = render_overviews(daily, created.date(), now.date(), languages)
    args.assets.mkdir(parents=True, exist_ok=True)
    for name, content in zip(ACTIVITY_ASSETS, artifacts):
        temp = args.assets/(name+".tmp")
        temp.write_text(content,encoding="utf-8")
        temp.replace(args.assets/name)


if __name__ == "__main__":
    main()
