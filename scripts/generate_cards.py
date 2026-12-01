#!/usr/bin/env python3
"""Generate animated SVG stat cards for the profile README.

Runs in GitHub Actions (see .github/workflows/cards.yml) so the cards never
depend on a rate-limited public service. Uses only the standard library.

Env: GITHUB_TOKEN (required), GH_LOGIN (default: digitalvanhess), OUT_DIR.
"""
import datetime as dt
import json
import os
import urllib.request
from html import escape

LOGIN = os.environ.get("GH_LOGIN", "digitalvanhess")
OUT = os.environ.get("OUT_DIR", "assets")
TOKEN = os.environ["GITHUB_TOKEN"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      totalCount
      nodes {
        stargazerCount
        isArchived
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

THEMES = {
    "dark": dict(bg="#0d1117", panel="#161b22", border="#30363d", text="#e6edf3",
                 muted="#8b949e", a1="#22d3ee", a2="#a855f7", grid="#21262d"),
    "light": dict(bg="#ffffff", panel="#f6f8fa", border="#d0d7de", text="#1f2328",
                  muted="#656d76", a1="#0891b2", a2="#7c3aed", grid="#eaeef2"),
}
FONT = "font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Sans-Serif"


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(payload["errors"])
    return payload["data"]["user"]


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    # today may have no contributions yet; that shouldn't break the streak
    i = len(counts) - 1
    if counts and counts[i] == 0:
        i -= 1
    current = 0
    while i >= 0 and counts[i]:
        current += 1
        i -= 1
    return current, longest


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def frame(t, w, h, inner):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<defs>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{t['a1']}"/><stop offset="1" stop-color="{t['a2']}"/>
  </linearGradient>
  <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{t['a2']}" stop-opacity=".35"/><stop offset="1" stop-color="{t['a2']}" stop-opacity="0"/>
  </linearGradient>
</defs>
<style>
  text {{ {FONT}; fill:{t['text']}; }}
  .muted {{ fill:{t['muted']}; font-size:12px; }}
  .title {{ font-size:16px; font-weight:700; fill:url(#g); }}
  .big {{ font-size:26px; font-weight:800; }}
  .fade {{ animation:fade .7s ease-out both; }}
  .grow {{ transform-box:fill-box; transform-origin:left; animation:grow 1.1s cubic-bezier(.2,.8,.2,1) both; }}
  .draw {{ stroke-dasharray:2000; animation:draw 2.4s ease-out both; }}
  .pulse {{ animation:pulse 2s ease-in-out infinite; transform-box:fill-box; transform-origin:center; }}
  @keyframes fade {{ from {{ opacity:0; transform:translateY(6px); }} }}
  @keyframes grow {{ from {{ transform:scaleX(0); }} }}
  @keyframes draw {{ from {{ stroke-dashoffset:2000; }} }}
  @keyframes pulse {{ 0%,100% {{ transform:scale(1); opacity:1; }} 50% {{ transform:scale(1.6); opacity:.4; }} }}
</style>
<rect x=".5" y=".5" rx="12" width="{w-1}" height="{h-1}" fill="{t['bg']}" stroke="{t['border']}"/>
<rect x="0" y="0" width="{w}" height="3" rx="1.5" fill="url(#g)" class="grow"/>
{inner}
</svg>"""


def stats_card(t, u, cur, longest):
    cc = u["contributionsCollection"]
    stars = sum(n["stargazerCount"] for n in u["repositories"]["nodes"])
    items = [
        ("🔥", "Current streak", plural(cur, "day")),
        ("🏆", "Longest streak", plural(longest, "day")),
        ("📦", "Commits (1y)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("🔀", "Pull requests", cc["totalPullRequestContributions"]),
        ("🗂", "Repositories", u["repositories"]["totalCount"]),
        ("⭐", "Stars earned", stars),
    ]
    total = cc["contributionCalendar"]["totalContributions"]
    rows = []
    for i, (icon, label, val) in enumerate(items):
        col, row = i % 2, i // 2
        x, y = 190 + col * 150, 62 + row * 44
        rows.append(
            f'<g class="fade" style="animation-delay:{.25 + i * .12:.2f}s">'
            f'<text x="{x}" y="{y}" class="muted">{icon} {label}</text>'
            f'<text x="{x}" y="{y + 20}" style="font-size:17px;font-weight:700">{val}</text></g>'
        )
    ring = f"""
<g class="fade" style="animation-delay:.1s">
  <circle cx="92" cy="104" r="54" fill="none" stroke="{t['grid']}" stroke-width="8"/>
  <circle cx="92" cy="104" r="54" fill="none" stroke="url(#g)" stroke-width="8" stroke-linecap="round"
          transform="rotate(-90 92 104)" class="draw"/>
  <text x="92" y="108" text-anchor="middle" class="big">{total:,}</text>
  <text x="92" y="128" text-anchor="middle" class="muted">contributions</text>
  <text x="92" y="143" text-anchor="middle" class="muted">this year</text>
</g>"""
    inner = f'<text x="24" y="34" class="title fade">⚡ GitHub Stats</text>{ring}{"".join(rows)}'
    return frame(t, 495, 195, inner)


def langs_card(t, u):
    totals = {}
    for repo in u["repositories"]["nodes"]:
        if repo["isArchived"]:  # archived repos were merged elsewhere; avoid double counting
            continue
        for e in repo["languages"]["edges"]:
            name, color = e["node"]["name"], e["node"]["color"] or "#888"
            size, _ = totals.get(name, (0, color))
            totals[name] = (size + e["size"], color)
    top = sorted(totals.items(), key=lambda kv: -kv[1][0])[:6]
    whole = sum(v[0] for _, v in top) or 1
    # stacked bar
    x, segs = 24, []
    for i, (name, (size, color)) in enumerate(top):
        w = 447 * size / whole
        segs.append(f'<rect x="{x:.1f}" y="50" width="{w:.1f}" height="10" fill="{color}" class="grow" style="animation-delay:{i * .12:.2f}s"/>')
        x += w
    legend = []
    for i, (name, (size, color)) in enumerate(top):
        col, row = i % 2, i // 2
        lx, ly = 28 + col * 230, 92 + row * 30
        legend.append(
            f'<g class="fade" style="animation-delay:{.5 + i * .1:.2f}s">'
            f'<circle cx="{lx}" cy="{ly - 4}" r="5" fill="{color}"/>'
            f'<text x="{lx + 14}" y="{ly}" style="font-size:13px;font-weight:600">{escape(name)}</text>'
            f'<text x="{lx + 200}" y="{ly}" text-anchor="end" class="muted">{100 * size / whole:.1f}%</text></g>'
        )
    inner = (f'<text x="24" y="34" class="title fade">🧬 Most Used Languages</text>'
             f'<clipPath id="bar"><rect x="24" y="50" width="447" height="10" rx="5"/></clipPath>'
             f'<g clip-path="url(#bar)">{"".join(segs)}</g>{"".join(legend)}')
    return frame(t, 495, 195, inner)


def activity_card(t, days):
    days = days[-60:]
    counts = [d["contributionCount"] for d in days]
    w, h, left, top, pw, ph = 1000, 260, 50, 58, 920, 150
    peak = max(max(counts), 1)
    pts = [(left + pw * i / (len(counts) - 1), top + ph - ph * c / peak) for i, c in enumerate(counts)]

    def smooth(points):
        d = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            cx = (x0 + x1) / 2
            d += f" C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
        return d

    line = smooth(pts)
    area = f"{line} L{pts[-1][0]:.1f},{top + ph} L{pts[0][0]:.1f},{top + ph} Z"
    grid = "".join(
        f'<line x1="{left}" x2="{left + pw}" y1="{top + ph * k / 4:.1f}" y2="{top + ph * k / 4:.1f}" stroke="{t["grid"]}"/>'
        f'<text x="{left - 10}" y="{top + ph * k / 4 + 4:.1f}" text-anchor="end" class="muted">{round(peak * (4 - k) / 4)}</text>'
        for k in range(5)
    )
    ticks = "".join(
        f'<text x="{pts[i][0]:.1f}" y="{top + ph + 22}" text-anchor="middle" class="muted">'
        f'{dt.date.fromisoformat(days[i]["date"]).strftime("%b %d")}</text>'
        for i in range(0, len(days), 10)
    )
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{t["a1"]}" class="fade" style="animation-delay:{1 + i * .02:.2f}s"/>'
        for i, (x, y) in enumerate(pts) if counts[i]
    )
    lx, ly = pts[-1]
    total = sum(counts)
    inner = f"""
<text x="24" y="34" class="title fade">📈 Contribution Activity · last 60 days</text>
<text x="{w - 24}" y="34" text-anchor="end" class="muted fade">{total} contributions</text>
{grid}{ticks}
<path d="{area}" fill="url(#fill)" class="fade" style="animation-delay:1.2s"/>
<path d="{line}" fill="none" stroke="url(#g)" stroke-width="3" stroke-linecap="round" class="draw"/>
{dots}
<circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="{t['a2']}" class="pulse"/>"""
    return frame(t, w, h, inner)


def main():
    u = fetch()
    days = [d for wk in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in wk["contributionDays"]]
    cur, longest = streaks(days)
    os.makedirs(OUT, exist_ok=True)
    for name, t in THEMES.items():
        for kind, svg in (("stats", stats_card(t, u, cur, longest)),
                          ("languages", langs_card(t, u)),
                          ("activity", activity_card(t, days))):
            with open(os.path.join(OUT, f"{kind}-{name}.svg"), "w", encoding="utf-8") as f:
                f.write(svg)
    print(f"cards written to {OUT}/ (streak {cur}, longest {longest})")


if __name__ == "__main__":
    main()
