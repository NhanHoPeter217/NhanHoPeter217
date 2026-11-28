#!/usr/bin/env python3
"""Generate assets/generated/stats.svg from the GitHub GraphQL API.

Runs in GitHub Actions with the built-in GITHUB_TOKEN (no personal token needed),
so the card never hits the shared rate limits that break hosted stats widgets.
Local run:  GITHUB_TOKEN=$(gh auth token) python3 scripts/build_stats.py
Stdlib only - no pip install step.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USER = os.environ.get("PROFILE_USER", "NhanHoPeter217")
OUT = Path(__file__).resolve().parent.parent / "assets" / "generated" / "stats.svg"
# Notebooks/markup inflate byte counts without reflecting code you write.
EXCLUDED_LANGS = {"Jupyter Notebook", "HTML", "CSS", "SCSS", "Handlebars", "EJS", "Pug", "PLpgSQL",
                  "Dockerfile", "Makefile", "Shell", "Batchfile", "Procfile"}
# Same idea as github-readme-stats size_weight/count_weight: rank by size^0.5 * repos^0.5
# so one huge repo does not drown out languages used across many projects.
SIZE_WEIGHT, COUNT_WEIGHT = 0.5, 0.5
TOP_LANGS = 6

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
BG, PANEL, BORDER, GRID = "#0B0F19", "#111827", "#243049", "#1A2233"
TEXT, MUTED = "#E6EAF2", "#8B98B0"
VIOLET, CYAN, PINK, GREEN = "#8B5CF6", "#22D3EE", "#F472B6", "#34D399"

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def gql(token: str, variables: dict) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats-card"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    return payload["data"]["user"]


def fetch(token: str) -> dict:
    user = gql(token, {"login": USER, "cursor": None})
    repos = list(user["repositories"]["nodes"])
    page = user["repositories"]["pageInfo"]
    while page["hasNextPage"]:
        nxt = gql(token, {"login": USER, "cursor": page["endCursor"]})["repositories"]
        repos += nxt["nodes"]
        page = nxt["pageInfo"]
    user["repositories"]["nodes"] = repos
    return user


def streaks(days: list[dict], today: date) -> tuple[int, int]:
    counts = {d["date"]: d["contributionCount"] for d in days}
    ordered = sorted(counts)
    longest = run = 0
    for d in ordered:
        run = run + 1 if counts[d] > 0 else 0
        longest = max(longest, run)
    # current streak: today may still be empty, so start from yesterday in that case
    cur, day = 0, today
    if counts.get(day.isoformat(), 0) == 0:
        day -= timedelta(days=1)
    while counts.get(day.isoformat(), 0) > 0:
        cur += 1
        day -= timedelta(days=1)
    return cur, longest


def summarize(user: dict, today: date) -> dict:
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]]
    cur, longest = streaks(days, today)
    active = sum(1 for d in days if d["contributionCount"] > 0)

    langs: dict[str, list] = {}
    stars = 0
    for repo in user["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name in EXCLUDED_LANGS:
                continue
            entry = langs.setdefault(name, [0, e["node"]["color"] or MUTED, 0])
            entry[0] += e["size"]
            entry[2] += 1
    score = {n: (v[0] ** SIZE_WEIGHT) * (v[2] ** COUNT_WEIGHT) for n, v in langs.items()}
    total = sum(score.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -score[kv[0]])[:TOP_LANGS]
    shown = sum(score[n] for n, _ in top) or 1
    return {
        "contributions": cal["totalContributions"],
        "active": active,
        "prs": user["pullRequests"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "stars": stars,
        "current": cur,
        "longest": longest,
        "weekly": weekly,
        # percentages of all (non-excluded) code; bar widths normalised to the top-N
        "langs": [(n, v[1], score[n] / total * 100, score[n] / shown) for n, v in top],
        "since": user["createdAt"][:4],
    }


def fmt(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 10_000 else f"{n:,}"


def render(s: dict, today: date) -> str:
    W, H = 1200, 420
    tiles = [
        ("contributions", fmt(s["contributions"]), "last 12 months", CYAN),
        ("active days", fmt(s["active"]), "last 12 months", VIOLET),
        ("current streak", f"{s['current']}d", "days in a row", GREEN),
        ("longest streak", f"{s['longest']}d", "last 12 months", PINK),
        ("pull requests", fmt(s["prs"]), f"all-time · {s['repos']} public repos" + (f" · {s['stars']}★" if s["stars"] else ""), CYAN),
    ]
    out = []
    tw, gap, tx0, ty = (1120 - 4 * 16) / 5, 16, 40, 76
    for i, (label, value, sub, color) in enumerate(tiles):
        x = tx0 + i * (tw + gap)
        out.append(
            f'<g><rect x="{x:.1f}" y="{ty}" width="{tw:.1f}" height="100" rx="12" fill="{PANEL}" stroke="{BORDER}"/>'
            f'<rect x="{x:.1f}" y="{ty + 22}" width="3" height="56" rx="1.5" fill="{color}"/>'
            f'<text x="{x + 20:.1f}" y="{ty + 30}" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(label)}</text>'
            f'<text x="{x + 20:.1f}" y="{ty + 68}" font-family="{SANS}" font-size="32" font-weight="700" fill="{TEXT}">{escape(value)}</text>'
            f'<text x="{x + 20:.1f}" y="{ty + 88}" font-family="{SANS}" font-size="12" fill="{MUTED}">{escape(sub)}</text></g>'
        )

    # weekly contributions area chart
    cx, cy, cw, ch = 40, 206, 680, 180
    out.append(f'<rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="12" fill="{PANEL}" stroke="{BORDER}"/>')
    out.append(f'<text x="{cx + 20}" y="{cy + 28}" font-family="{MONO}" font-size="12" fill="{MUTED}">weekly contributions · 52w</text>')
    weekly = s["weekly"] or [0]
    peak = max(weekly) or 1
    out.append(f'<text x="{cx + cw - 20}" y="{cy + 28}" text-anchor="end" font-family="{MONO}" font-size="12" fill="{MUTED}">peak {peak}/wk</text>')
    px0, px1, py0, py1 = cx + 20, cx + cw - 20, cy + ch - 20, cy + 46
    for k in range(4):
        gy = py1 + (py0 - py1) * k / 3
        out.append(f'<line x1="{px0}" x2="{px1}" y1="{gy:.1f}" y2="{gy:.1f}" stroke="{GRID}"/>')
    step = (px1 - px0) / max(len(weekly) - 1, 1)
    pts = [(px0 + i * step, py0 - (v / peak) * (py0 - py1)) for i, v in enumerate(weekly)]
    line = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"M{px0},{py0} L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f" L{px1},{py0} Z"
    out.append(f'<path d="{area}" fill="url(#area)"/>')
    out.append(f'<path class="draw" d="{line}" fill="none" stroke="url(#stroke)" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" pathLength="1"/>')
    lx, ly = pts[-1]
    out.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="4" fill="{CYAN}"/><circle class="ping" cx="{lx:.1f}" cy="{ly:.1f}" r="4" fill="none" stroke="{CYAN}"/>')

    # top languages
    lx0, lw = 744, 416
    out.append(f'<rect x="{lx0}" y="{cy}" width="{lw}" height="{ch}" rx="12" fill="{PANEL}" stroke="{BORDER}"/>')
    out.append(f'<text x="{lx0 + 20}" y="{cy + 28}" font-family="{MONO}" font-size="12" fill="{MUTED}">top languages · weighted by size &amp; repos</text>')
    bx, bw, by = lx0 + 20, lw - 40, cy + 44
    out.append(f'<clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">')
    x = bx
    for name, color, _, frac in s["langs"]:
        w = frac * bw
        out.append(f'<rect x="{x:.1f}" y="{by}" width="{w + 0.5:.1f}" height="10" fill="{color}"/>')
        x += w
    out.append("</g>")
    for i, (name, color, pct, _) in enumerate(s["langs"]):
        col, row = i % 2, i // 2
        x, y = bx + col * (bw / 2), by + 42 + row * 34
        out.append(
            f'<circle cx="{x + 5}" cy="{y - 4}" r="5" fill="{color}"/>'
            f'<text x="{x + 18}" y="{y}" font-family="{SANS}" font-size="14" fill="{TEXT}">{escape(name)}'
            f'<tspan fill="{MUTED}" font-family="{MONO}" font-size="12"> {pct:.1f}%</tspan></text>'
        )

    stamp = today.strftime("%Y-%m-%d")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub activity for {USER}: {s['contributions']} contributions in the last year">
  <title>GitHub activity · {USER}</title>
  <defs>
    <linearGradient id="stroke" x1="0" x2="1"><stop offset="0" stop-color="{VIOLET}"/><stop offset="1" stop-color="{CYAN}"/></linearGradient>
    <linearGradient id="area" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity="0.28"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></linearGradient>
    <style>
      .draw {{ stroke-dasharray: 1; stroke-dashoffset: 0; animation: draw 2.4s ease-out; }}
      @keyframes draw {{ from {{ stroke-dashoffset: 1; }} to {{ stroke-dashoffset: 0; }} }}
      .ping {{ animation: ping 2s ease-out infinite; transform-box: fill-box; transform-origin: center; }}
      @keyframes ping {{ from {{ transform: scale(1); opacity: .9; }} to {{ transform: scale(3.2); opacity: 0; }} }}
    </style>
  </defs>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="19.5" fill="{BG}" stroke="{BORDER}"/>
  <text x="40" y="48" font-family="{MONO}" font-size="16" fill="{TEXT}"><tspan fill="{GREEN}">$</tspan> gh stats <tspan fill="{CYAN}">--user</tspan> {escape(USER)}</text>
  <text x="{W - 40}" y="48" text-anchor="end" font-family="{MONO}" font-size="12" fill="{MUTED}">on GitHub since {s['since']} · updated {stamp}</text>
  {chr(10).join('  ' + o for o in out)}
</svg>
"""


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is required", file=sys.stderr)
        return 1
    today = datetime.now(timezone.utc).date()
    stats = summarize(fetch(token), today)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(stats, today), encoding="utf-8")
    print(f"wrote {OUT.relative_to(OUT.parents[2])}: "
          f"{stats['contributions']} contributions, streak {stats['current']}/{stats['longest']}, "
          f"langs {[n for n, *_ in stats['langs']]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
