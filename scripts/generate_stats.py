#!/usr/bin/env python3
"""Builds two modern SVG cards (activity + top languages) for a GitHub profile README.
Uses only the Python standard library. Reads GITHUB_TOKEN and USERNAME from the environment.
Output: dist/stats-card.svg and dist/langs-card.svg
"""
import os, json, urllib.request, urllib.error, datetime, collections
from html import escape

TOKEN = os.environ.get("GITHUB_TOKEN", "")
USER = os.environ.get("USERNAME", "InduniPalliyaguru")
OUT_DIR = os.environ.get("OUT_DIR", "dist")

BG, BORDER, TEXT, MUTED = "#0d1117", "#30363d", "#e6edf3", "#7d8590"
FONT = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

LANG_COLORS = {
    "Java": "#b07219", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "HTML": "#e34c26",
    "CSS": "#663399", "Python": "#3572A5", "SCSS": "#c6538c", "Shell": "#89e051",
    "C": "#aaaaaa", "C++": "#f34b7d", "PHP": "#4F5D95", "Kotlin": "#A97BFF", "Dart": "#00B4AB",
    "Jupyter Notebook": "#DA5B0B", "Vue": "#41b883", "Dockerfile": "#384d54", "SQL": "#e38c00",
}
FALLBACK = ["#58a6ff", "#3fb950", "#d29922", "#f778ba", "#a371f7", "#79c0ff", "#ff7b72"]


def api(url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-stats-generator",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


# ---------------------------------------------------------------- data
def fetch_data():
    info = {"user": {}, "repos": [], "langs": {}, "days": []}
    try:
        info["user"] = api(f"https://api.github.com/users/{USER}")
    except Exception as e:
        print("user fetch failed:", e)
    try:
        page = 1
        while True:
            chunk = api(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}")
            info["repos"] += chunk
            if len(chunk) < 100:
                break
            page += 1
    except Exception as e:
        print("repos fetch failed:", e)
    langs = collections.Counter()
    for repo in info["repos"]:
        if repo.get("fork"):
            continue
        try:
            for name, b in api(repo["languages_url"]).items():
                langs[name] += b
        except Exception as e:
            print("languages failed for", repo.get("name"), e)
    info["langs"] = dict(langs)
    try:
        q = """query($login:String!){user(login:$login){contributionsCollection{
          contributionCalendar{totalContributions weeks{contributionDays{contributionCount date}}}}}}"""
        res = api("https://api.github.com/graphql", {"query": q, "variables": {"login": USER}})
        cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        info["total"] = cal["totalContributions"]
        info["days"] = [d for w in cal["weeks"] for d in w["contributionDays"]]
    except Exception as e:
        print("contributions fetch failed:", e)
        info["total"] = None
    return info


def streaks(days):
    counts = [d["contributionCount"] for d in sorted(days, key=lambda d: d["date"])]
    if not counts:
        return None, None
    longest = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    i = len(counts) - 1
    if counts[i] == 0:          # today may still be empty
        i -= 1
    current = 0
    while i >= 0 and counts[i] > 0:
        current += 1
        i -= 1
    return current, longest


def monthly(days):
    today = datetime.date.today()
    keys = []
    y, m = today.year, today.month
    for _ in range(12):
        keys.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    keys.reverse()
    totals = {k: 0 for k in keys}
    for d in days:
        dt = datetime.date.fromisoformat(d["date"])
        if (dt.year, dt.month) in totals:
            totals[(dt.year, dt.month)] += d["contributionCount"]
    return [(datetime.date(y, m, 1).strftime("%b"), totals[(y, m)]) for (y, m) in keys]


# ---------------------------------------------------------------- render
def fmt(n):
    return "—" if n is None else f"{n:,}"


def frame(w, h, body, title):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">
  <title>{escape(title)}</title>
  <defs>
    <linearGradient id="bar" x1="0" y1="1" x2="0" y2="0">
      <stop offset="0" stop-color="#1f6feb"/><stop offset="1" stop-color="#58d5ff"/>
    </linearGradient>
    <linearGradient id="top" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#1f6feb" stop-opacity="0"/><stop offset="0.5" stop-color="#58d5ff"/><stop offset="1" stop-color="#1f6feb" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="16" fill="{BG}" stroke="{BORDER}"/>
  <rect x="{w*0.2}" y="0.5" width="{w*0.6}" height="2" fill="url(#top)"/>
{body}
</svg>'''


def stats_card(info):
    w, h = 1000, 320
    user = info["user"]
    cur, longest = streaks(info["days"])
    stars = sum(r.get("stargazers_count", 0) for r in info["repos"])
    tiles = [
        ("Contributions", info.get("total"), "#58d5ff"),
        ("Current streak", cur, "#3fb950"),
        ("Longest streak", longest, "#d29922"),
        ("Public repos", user.get("public_repos", len(info["repos"])), "#a371f7"),
        ("Stars earned", stars, "#f778ba"),
        ("Followers", user.get("followers"), "#79c0ff"),
    ]
    out = [f'  <text x="40" y="48" font-family="{FONT}" font-size="18" font-weight="600" fill="{TEXT}">GitHub Activity</text>',
           f'  <text x="40" y="68" font-family="{FONT}" font-size="12" fill="{MUTED}">@{escape(USER)}</text>',
           f'  <text x="960" y="48" text-anchor="end" font-family="{FONT}" font-size="12" fill="{MUTED}">last 12 months</text>']
    # tiles: 3 columns x 2 rows
    tx0, ty0, tw, th, gap = 40, 96, 140, 100, 12
    for i, (label, val, color) in enumerate(tiles):
        x = tx0 + (i % 3) * (tw + gap)
        y = ty0 + (i // 3) * (th + gap)
        out.append(f'''  <rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="12" fill="#161b22" stroke="{BORDER}"/>
  <rect x="{x+16}" y="{y+18}" width="18" height="3" rx="1.5" fill="{color}"/>
  <text x="{x+16}" y="{y+58}" font-family="{FONT}" font-size="30" font-weight="700" fill="{TEXT}">{fmt(val)}</text>
  <text x="{x+16}" y="{y+80}" font-family="{FONT}" font-size="12" fill="{MUTED}">{label}</text>''')
    # monthly bar chart
    months = monthly(info["days"]) if info["days"] else []
    cx0, cx1, base, top = 520, 960, 270, 110
    if months:
        mx = max(v for _, v in months) or 1
        pitch = (cx1 - cx0) / 12
        bw = 22
        for i in range(4):  # grid lines
            gy = base - (base - top) * i / 3
            out.append(f'  <line x1="{cx0}" y1="{gy:.0f}" x2="{cx1}" y2="{gy:.0f}" stroke="#21262d" stroke-width="1"/>')
        for i, (m, v) in enumerate(months):
            bh = max(3, (base - top) * v / mx) if v else 3
            x = cx0 + i * pitch + (pitch - bw) / 2
            y = base - bh
            fill = "url(#bar)" if v else "#21262d"
            out.append(f'''  <rect x="{x:.1f}" y="{y:.1f}" width="{bw}" height="{bh:.1f}" rx="5" fill="{fill}">
    <animate attributeName="height" from="0" to="{bh:.1f}" dur="0.9s" begin="{i*0.05:.2f}s" fill="freeze"/>
    <animate attributeName="y" from="{base}" to="{y:.1f}" dur="0.9s" begin="{i*0.05:.2f}s" fill="freeze"/>
  </rect>
  <text x="{x+bw/2:.1f}" y="{base+20}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{MUTED}">{m}</text>''')
            if v:
                out.append(f'  <text x="{x+bw/2:.1f}" y="{y-6:.1f}" text-anchor="middle" font-family="{FONT}" font-size="10" fill="{MUTED}">{v}</text>')
    else:
        out.append(f'  <text x="740" y="190" text-anchor="middle" font-family="{FONT}" font-size="13" fill="{MUTED}">Contribution data is not available yet</text>')
    return frame(w, h, "\n".join(out), "GitHub activity")


def langs_card(info):
    w, h = 1000, 230
    langs = sorted(info["langs"].items(), key=lambda kv: -kv[1])[:6]
    total = sum(v for _, v in langs) or 1
    out = [f'  <text x="40" y="48" font-family="{FONT}" font-size="18" font-weight="600" fill="{TEXT}">Top Languages</text>',
           f'  <text x="960" y="48" text-anchor="end" font-family="{FONT}" font-size="12" fill="{MUTED}">by code size, public repos</text>']
    if not langs:
        out.append(f'  <text x="500" y="130" text-anchor="middle" font-family="{FONT}" font-size="13" fill="{MUTED}">No language data yet</text>')
        return frame(w, h, "\n".join(out), "Top languages")
    bx, bw_total, by, bh = 40, 920, 74, 14
    out.append(f'''  <clipPath id="barclip"><rect x="{bx}" y="{by}" width="{bw_total}" height="{bh}" rx="7">
    <animate attributeName="width" from="0" to="{bw_total}" dur="1.1s" fill="freeze"/></rect></clipPath>
  <rect x="{bx}" y="{by}" width="{bw_total}" height="{bh}" rx="7" fill="#21262d"/>
  <g clip-path="url(#barclip)">''')
    x = bx
    colors = []
    for i, (name, b) in enumerate(langs):
        color = LANG_COLORS.get(name, FALLBACK[i % len(FALLBACK)])
        colors.append(color)
        seg = bw_total * b / total
        out.append(f'    <rect x="{x:.1f}" y="{by}" width="{seg+1:.1f}" height="{bh}" fill="{color}"/>')
        x += seg
    out.append("  </g>")
    for i, (name, b) in enumerate(langs):
        col, row = i % 3, i // 3
        lx = 40 + col * 310
        ly = 128 + row * 40
        pct = 100 * b / total
        out.append(f'''  <circle cx="{lx+6}" cy="{ly-5}" r="6" fill="{colors[i]}"/>
  <text x="{lx+22}" y="{ly}" font-family="{FONT}" font-size="14" font-weight="500" fill="{TEXT}">{escape(name)}</text>
  <text x="{lx+270}" y="{ly}" text-anchor="end" font-family="{FONT}" font-size="14" fill="{MUTED}">{pct:.1f}%</text>''')
    return frame(w, h, "\n".join(out), "Top languages")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    info = fetch_data()
    with open(os.path.join(OUT_DIR, "stats-card.svg"), "w", encoding="utf-8") as f:
        f.write(stats_card(info))
    with open(os.path.join(OUT_DIR, "langs-card.svg"), "w", encoding="utf-8") as f:
        f.write(langs_card(info))
    print("cards written to", OUT_DIR)


if __name__ == "__main__":
    main()
