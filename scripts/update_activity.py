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
<style>@media(prefers-reduced-motion:reduce){{.motion{{display:none}}}}</style>
<rect x="1" y="1" width="898" height="{height-2}" rx="5" fill="#0b0910" stroke="#513777"/>
{body}
</svg>'''


def pending():
    def one(label, height):
        return shell(height,label,"Awaiting first data sync. No statistics are shown.",
            text(24,34,label,15,"#bd99ff",700,'letter-spacing="2"')+
            text(24,height//2+15,"AWAITING FIRST SYNC",25,"#f4f0eb",700)+
            text(24,height-20,"Run the Midnight Protocol activity workflow to fetch real GitHub data.",13)+
            '<g opacity=".7"><circle cx="821" cy="63" r="27" fill="none" stroke="#7143c8" stroke-dasharray="3 5"/><path d="M825 44a20 20 0 1 0 16 28 21 21 0 0 1-16-28" fill="#bd99ff"/></g>')
    return one("ACTIVITY INTELLIGENCE",138), one("CONTRIBUTION SIGNAL",165)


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
    elements = [text(24,27,"ACTIVITY INTELLIGENCE",13,"#bd99ff",700,'letter-spacing="2"'),
        text(876,27,"SYNC "+updated,12,"#c3b6d3",400,'text-anchor="end"')]
    for i,(label,value) in enumerate(values):
        x = 24+i*218
        elements += [text(x,80,f"{value:,}",35,"#f4f0eb",700),
                     text(x,106,label,12,"#bd99ff",700)]
        if i: elements.append(f'<path d="M{x-14} 46v68" stroke="#39264f"/>')
    elements.append(text(24,135,f"Calendar: {start.isoformat()} to {end.isoformat()} · GitHub-visible counts",12))
    stats = shell(151,"Activity intelligence", "; ".join(f"{k}: {v:,}" for k,v in values)+f". Updated {updated}.", "".join(elements))

    cell = 12
    step = 15
    x0 = 60
    y0 = 66
    positive = sorted(n for n in counts if n > 0)
    # Quartile-based levels avoid arbitrary inflated values, with equal counts kept equal.
    thresholds = [positive[(len(positive)-1)*k//4] for k in (1,2,3)] if positive else [0,0,0]
    def level(n):
        return 0 if n == 0 else 1 + sum(n>t for t in thresholds)
    graph = [text(24,27,"CONTRIBUTION SIGNAL",13,"#bd99ff",700,'letter-spacing="2"')]
    for r,day in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        graph.append(text(24,y0+r*step+10,day,11))
    prev_month = None
    last_label_x = -100
    for w,week in enumerate(weeks):
        x = x0+w*step
        for day in week["contributionDays"]:
            d = dt.date.fromisoformat(day["date"])
            month = (d.year,d.month)
            if month != prev_month:
                if x-last_label_x >= 44:
                    graph.append(text(x,53,d.strftime("%b"),11))
                    last_label_x = x
                prev_month = month
            r = day["weekday"]
            if not isinstance(r,int) or not 0 <= r <= 6 or r != (d.weekday()+1)%7:
                raise ValueError("Invalid day of week")
            n = day["contributionCount"]
            graph.append(f'<rect x="{x}" y="{y0+step*r}" width="{cell}" height="{cell}" rx="2" fill="{PALETTE[level(n)]}"><title>{d.isoformat()}: {n} contribution(s)</title></rect>')
    # An animated scanning line travels BELOW the actual grid; it never obscures or changes counts.
    last_x = x0+(len(weeks)-1)*step
    distance = last_x-x0
    graph.append(f'<path d="M{x0} 183H{last_x+cell}" stroke="#382452" stroke-width="2"/>')
    if distance:
        graph.append(f'<g class="motion"><circle cx="{x0+6}" cy="183" r="3" fill="#d8baff"><animateTransform attributeName="transform" type="translate" values="0 0;{distance} 0;0 0" dur="15s" repeatCount="indefinite"/></circle></g>')
    graph.append(text(24,210,f"{total:,} contributions · {active:,} active days",12,"#f4f0eb"))
    graph.append(text(685,210,"Less",11))
    for i,color in enumerate(PALETTE):
        graph.append(f'<rect x="{725+i*16}" y="200" width="12" height="12" rx="2" fill="{color}"/>')
    graph.append(text(814,210,"More",11))
    contribution = shell(227,"Contribution signal",f"GitHub contribution calendar, {start} to {end}, {total:,} contributions. Animated scanner below the graph.", "".join(graph))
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
