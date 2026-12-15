#!/usr/bin/env python3
"""Generate the squares-style GitHub profile README cards.

Original implementation: every card is a self-contained animated SVG made of
contribution-style squares (CSS keyframes only, no JavaScript), rendered in
dark + light variants. Live GitHub numbers are fetched when possible and
cached in profile/data.json, so a failed fetch never shows fake numbers.

Usage: python3 profile/build.py [--no-fetch]
Deps: Pillow only (+ stdlib).
"""
import base64
import datetime
import io
import json
import math
import os
import random
import sys
import urllib.request
import urllib.error
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "profile"
ASSETS = ROOT / "assets"
LOOP = 12  # seconds

THEMES = {
    "light": {
        "bg": "#FBF3EC", "card": "#FFF9F3", "border": "#EAD3CC",
        "text": "#1E0B0C", "muted": "#7A5E5A", "accent": "#C1271F",
        "empty": "#F1E2DD",
        "scale": ["#F1E2DD", "#F7C6BF", "#F08A80", "#E1141A", "#9A0B10"],
        "portrait": ["#F6E7E1", "#F9D9D2", "#F7C6BF", "#F08A80",
                     "#E8544A", "#C1271F", "#8F0E13"],
        "tile": "#FFF3EA",
    },
    "dark": {
        "bg": "#140A0B", "card": "#1C0E10", "border": "#2E1A1C",
        "text": "#FBF3EC", "muted": "#A98F8B", "accent": "#FF5A5E",
        "empty": "#24100F",
        "scale": ["#24100F", "#5A0D12", "#9A1218", "#E1141A", "#FF5A5E"],
        "portrait": ["#24100F", "#FFC9BC", "#FFA08F", "#FF6B5E",
                     "#E1141A", "#B91C22", "#7A141A"],
        "tile": "#241214",
    },
}

LANG_COLORS = {
    "HTML": "#E34C26", "CSS": "#663399", "JavaScript": "#E8B90F",
    "TypeScript": "#3178C6", "Python": "#3572A5", "PHP": "#777BB4",
    "Dart": "#00B4AB", "Shell": "#89E051", "Dockerfile": "#384D54",
    "Procfile": "#8A6D3B", "Java": "#B07219", "C++": "#F34B7D",
}

PIXEL_FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    " ": ["00000"] * 7,
}

CSS = """
text{font-family:ui-monospace,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace}
.sq{transform-box:fill-box;transform-origin:center;animation:pop 12s ease-in-out infinite;animation-delay:calc(var(--d,0s) - 12s)}
@keyframes pop{0%{opacity:0;transform:scale(.2)}5%{opacity:1;transform:scale(1)}84%{opacity:1;transform:scale(1)}92%,100%{opacity:0;transform:scale(.55)}}
.fade{animation:fade 12s ease-in-out infinite;animation-delay:calc(var(--d,0s) - 12s)}
@keyframes fade{0%{opacity:0}6%{opacity:1}84%{opacity:1}92%,100%{opacity:0}}
@media (prefers-reduced-motion:reduce){.sq,.fade{animation:none!important;opacity:1!important;transform:none!important}}
"""


def esc(s):
    return escape(str(s), {'"': "&quot;"})


def sq(x, y, s, fill, delay=0.0, rx=2):
    return (f'<rect class="sq" style="--d:{delay:.2f}s" x="{x:.1f}" y="{y:.1f}" '
            f'width="{s:.1f}" height="{s:.1f}" rx="{rx}" fill="{fill}"/>')


def txt(x, y, s, size, fill, delay=0.0, weight="400", anchor="start", cls="fade"):
    return (f'<text class="{cls}" style="--d:{delay:.2f}s" x="{x:.1f}" y="{y:.1f}" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}">{esc(s)}</text>')


def wrap_text(s, max_chars):
    words, lines, cur = str(s).split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > max_chars and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines


def svg_doc(w, h, theme, body, title):
    t = THEMES[theme]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">'
        f"<title>{esc(title)}</title><style>{CSS}</style>"
        f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="18" '
        f'fill="{t["card"]}" stroke="{t["border"]}" stroke-width="2"/>'
        + "".join(body) + "</svg>\n"
    )


def card_title(t, label, x=36, y=52):
    out = [sq(x, y - 16, 14, t["scale"][3], 0.05),
           sq(x + 20, y - 16, 14, t["scale"][2], 0.12),
           sq(x + 40, y - 16, 14, t["scale"][1], 0.19),
           txt(x + 68, y, label, 21, t["muted"], 0.15, weight="700")]
    return out


# ---------------------------------------------------------------- portrait
def portrait_grid():
    jpg = PROFILE / "avatar.jpg"
    if jpg.exists():
        src = jpg
    else:  # text-only snapshot pushes carry the portrait as base64
        src = io.BytesIO(base64.b64decode((PROFILE / "avatar.b64").read_text()))
    im = Image.open(src).convert("L").resize((40, 40), Image.LANCZOS)
    px = im.load()
    grid = []
    for y in range(40):
        row = []
        for x in range(40):
            lum = px[x, y] / 255.0
            lum = min(1.0, max(0.0, (lum - 0.06) / 0.86)) ** 0.9
            row.append(1.0 - lum)  # darkness 0..1
        grid.append(row)
    return grid


def header_card(cfg, data, theme, grid):
    t = THEMES[theme]
    body = []
    # portrait squares
    x0, y0, cell, pitch = 36, 14, 8, 9.8
    for gy in range(40):
        for gx in range(40):
            d = grid[gy][gx]
            # idx 0 is reserved for the plain background; skin highlights
            # must not fall into it (they would punch holes in dark mode)
            idx = 0 if d < 0.045 else 1 + min(5, int((d - 0.045) * 6.4))
            delay = 0.15 + (gx + gy) * 0.016
            body.append(sq(x0 + gx * pitch, y0 + gy * pitch, cell,
                           t["portrait"][idx], delay, rx=1.6))
    # name in 5x7 pixel letters
    name = cfg["display_name"].upper()
    px, gap, nx, ny = 13, 20, 486, 66
    rng = random.Random(42)
    for li, ch in enumerate(name):
        glyph = PIXEL_FONT.get(ch, PIXEL_FONT[" "])
        for gy in range(7):
            for gx in range(5):
                x = nx + li * (5 * px + gap) + gx * (px + 2)
                y = ny + gy * (px + 2)
                if glyph[gy][gx] == "1":
                    body.append(sq(x, y, px, t["scale"][3],
                                   0.5 + (li * 5 + gx) * 0.03 + gy * 0.02, rx=2.5))
                elif rng.random() < 0.16:  # faint random graph behind letters
                    body.append(sq(x, y, px, t["empty"],
                                   0.3 + rng.random() * 0.8, rx=2.5))
    body.append(txt(nx + 2, 218, cfg["tagline"], 34, t["text"], 1.15, weight="700"))
    body.append(txt(nx + 2, 258, cfg["location"], 21, t["muted"], 1.3))
    body.append(txt(nx + 2, 292, "$ " + cfg["status"], 19, t["accent"], 1.45))
    # contribution strip
    total = data["stats"]["contributions_last_year"]
    body.append(txt(nx + 2, 344,
                    f"{total:,} contributions in the last year", 19, t["muted"], 1.6))
    days = data["contributions"][-70:]
    for i, day in enumerate(days):
        lvl = min(4, day.get("level", 0))
        body.append(sq(nx + 2 + i * 10.4, 362, 8, t["scale"][lvl],
                       1.5 + i * 0.012, rx=1.6))
    return svg_doc(1280, 420, theme, body, f"{name} - {cfg['tagline']}")


def about_card(cfg, data, theme):
    t = THEMES[theme]
    body = card_title(t, "$ git log --oneline")
    rows = cfg["about"]
    top, rh = 96, 47
    # branch line
    body.append(f'<rect class="fade" style="--d:.2s" x="66" y="{top - 8}" '
                f'width="3" height="{rh * (len(rows) - 1) + 16}" fill="{t["border"]}"/>')
    for i, row in enumerate(rows):
        y = top + i * rh
        d = 0.3 + i * 0.22
        body.append(sq(60, y - 13, 15, t["scale"][3] if i == 0 else t["scale"][2], d, rx=3))
        body.append(txt(96, y, row["hash"], 19, t["accent"], d + 0.05, weight="700"))
        msg = row["message"]
        if len(msg) > 84:
            msg = msg[:83] + "…"
        body.append(txt(196, y, msg, 19, t["text"], d + 0.1))
        body.append(txt(1244, y, row["date"], 17, t["muted"], d + 0.15, anchor="end"))
        if row.get("head"):
            body.append(txt(96, y + 24, "HEAD -> main", 15, t["muted"], d + 0.12))
    return svg_doc(1280, 96 + rh * len(rows) + 26, theme, body, "About - git log")


def stack_card(cfg, data, theme):
    t = THEMES[theme]
    body = card_title(t, "stack")
    tw, th, gap, x0, y0 = 290, 104, 16, 36, 84
    for i, item in enumerate(cfg["stack"]):
        col, row = i % 4, i // 4
        x, y = x0 + col * (tw + gap), y0 + row * (th + gap)
        d = 0.25 + i * 0.16
        body.append(f'<rect class="fade" style="--d:{d:.2f}s" x="{x}" y="{y}" '
                    f'width="{tw}" height="{th}" rx="14" fill="{t["tile"]}" '
                    f'stroke="{t["border"]}"/>')
        # 3x3 mini squares in brand colour shades
        rng = random.Random(i * 7 + 3)
        for gy in range(3):
            for gx in range(3):
                fill = item["color"] if rng.random() > 0.3 else t["empty"]
                body.append(sq(x + 20 + gx * 17, y + 20 + gy * 17, 13, fill,
                               d + (gx + gy) * 0.05, rx=3))
        body.append(txt(x + 84, y + 48, item["name"], 23, t["text"], d + 0.1, weight="700"))
        body.append(txt(x + 84, y + 78, item["sub"], 16, t["muted"], d + 0.16))
    return svg_doc(1280, y0 + 2 * th + gap + 36, theme, body, "Tech stack")


def stats_card(cfg, data, theme):
    t = THEMES[theme]
    s = data["stats"]
    items = [("Contributions", "last year", s["contributions_last_year"]),
             ("Public", "repos", s["public_repos"]),
             ("Pull", "requests", s["pull_requests"]),
             ("Issues", "", s["issues"]),
             ("Stars", "earned", s["stars"])]
    body = card_title(t, "stats")
    vmax = max(v for _, _, v in items) or 1
    base_y = 286
    for i, (l1, l2, v) in enumerate(items):
        cx = 84 + i * 114
        d = 0.3 + i * 0.18
        # log-scaled tower of stacked squares (1..5 blocks)
        blocks = 1 + round(4 * math.log10(v + 1) / math.log10(vmax + 1)) if v else 1
        for b in range(blocks):
            lvl = 1 + min(3, b * 4 // max(1, blocks))
            fill = t["scale"][lvl] if v else t["empty"]
            body.append(sq(cx - 17, base_y - (b + 1) * 38 + 4, 34, fill,
                           d + b * 0.09, rx=6))
        body.append(txt(cx, base_y - blocks * 38 - 12, f"{v:,}", 24, t["text"],
                        d + 0.2, weight="700", anchor="middle"))
        body.append(txt(cx, base_y + 28, l1, 16, t["muted"], d + 0.25, anchor="middle"))
        if l2:
            body.append(txt(cx, base_y + 50, l2, 16, t["muted"], d + 0.28, anchor="middle"))
    return svg_doc(630, 360, theme, body, "GitHub stats")


def languages_card(cfg, data, theme):
    t = THEMES[theme]
    langs = data["languages"][:6]
    # largest-remainder allocation of exactly 100 squares
    raw = [l["percent"] for l in langs]
    total = sum(raw) or 1
    exact = [r / total * 100 for r in raw]
    alloc = [int(e) for e in exact]
    for i in sorted(range(len(langs)), key=lambda i: exact[i] - alloc[i], reverse=True):
        if sum(alloc) >= 100:
            break
        alloc[i] += 1
    body = card_title(t, "languages")
    cells = []
    for li, n in enumerate(alloc):
        cells += [li] * n
    cells = (cells + [len(langs) - 1] * 100)[:100]
    for i, li in enumerate(cells):
        gx, gy = i % 10, i // 10
        body.append(sq(40 + gx * 27, 84 + gy * 27, 22,
                       LANG_COLORS.get(langs[li]["name"], t["scale"][3]),
                       0.25 + i * 0.011, rx=4))
    for li, lang in enumerate(langs):
        y = 108 + li * 42
        d = 0.5 + li * 0.15
        body.append(sq(344, y - 16, 17,
                       LANG_COLORS.get(lang["name"], t["scale"][3]), d, rx=4))
        body.append(txt(372, y, lang["name"], 20, t["text"], d + 0.05, weight="700"))
        pct = f"{lang['percent']:.1f}%" if lang["percent"] >= 0.05 else "<0.1%"
        body.append(txt(594, y, pct, 18, t["muted"], d + 0.1, anchor="end"))
    body.append(txt(344, 108 + len(langs) * 42 + 6, "by code bytes, public repos",
                    14, t["muted"], 1.4))
    return svg_doc(630, 360, theme, body, "Top languages")


def streaks(days):
    longest = cur = 0
    best_end = -1
    run = 0
    for i, d in enumerate(days):
        run = run + 1 if d["count"] > 0 else 0
        if run > longest:
            longest, best_end = run, i
    # current: ending today, or yesterday if today is still empty
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["count"] > 0:
        cur += 1
        idx -= 1
    best = set(range(best_end - longest + 1, best_end + 1)) if longest else set()
    return cur, longest, best


def streak_card(cfg, data, theme):
    t = THEMES[theme]
    days = data["contributions"][-371:]
    cur, longest, best = streaks(days)
    total = data["stats"]["contributions_last_year"]
    body = card_title(t, "contributions")
    body.append(txt(1244, 52,
                    f"{total:,} last year   ·   current streak {cur}d   ·   longest {longest}d",
                    19, t["text"], 0.3, weight="700", anchor="end"))
    # align to weeks: pad so last day lands in final column
    pad = (7 - len(days) % 7) % 7
    cells = [None] * pad + days
    cols = math.ceil(len(cells) / 7)
    x0, y0, cell, pitch = 64, 96, 16, 20.6
    for i, day in enumerate(cells):
        if day is None:
            continue
        gx, gy = i // 7, i % 7
        real_idx = i - pad
        lvl = min(4, day.get("level", 0))
        fill = t["scale"][lvl]
        delay = 0.2 + gx * 0.02
        if real_idx in best and lvl > 0:
            fill = t["scale"][4]
            delay = 0.9 + (real_idx - min(best)) * 0.03
        body.append(sq(x0 + gx * pitch, y0 + gy * pitch, cell, fill, delay, rx=3.5))
    ly = y0 + 7 * pitch + 34
    body.append(txt(x0, ly, "less", 15, t["muted"], 1.2))
    for i in range(5):
        body.append(sq(x0 + 52 + i * 24, ly - 14, 16, t["scale"][i], 1.25 + i * 0.06, rx=3.5))
    body.append(txt(x0 + 52 + 5 * 24 + 6, ly, "more", 15, t["muted"], 1.55))
    body.append(txt(1244, ly, "brightest run = longest streak", 15, t["muted"],
                    1.6, anchor="end"))
    return svg_doc(1280, int(ly + 34), theme, body, "Contribution calendar and streak")


def project_card(cfg, data, theme, proj, seed):
    t = THEMES[theme]
    info = data.get("projects", {}).get(proj["repo"], {})
    body = []
    rng = random.Random(seed)
    for gy in range(4):
        for gx in range(4):
            if rng.random() > 0.45:
                body.append(sq(500 + gx * 27, 28 + gy * 27, 21,
                               t["scale"][rng.randint(1, 3)],
                               0.2 + (gx + gy) * 0.06, rx=4))
    body.append(txt(36, 62, proj["name"], 32, t["text"], 0.25, weight="700"))
    for i, line in enumerate(wrap_text(proj["desc"], 42)[:2]):
        body.append(txt(36, 102 + i * 28, line, 18, t["muted"], 0.4 + i * 0.12))
    lang = info.get("language") or ""
    meta_y = 182
    if lang:
        body.append(sq(36, meta_y - 15, 16, LANG_COLORS.get(lang, t["scale"][3]), 0.7, rx=4))
        body.append(txt(62, meta_y, lang, 17, t["text"], 0.75))
    body.append(txt(210, meta_y,
                    f"★ {info.get('stars', 0)}   forks {info.get('forks', 0)}",
                    17, t["muted"], 0.85))
    if proj.get("live"):
        body.append(txt(594, meta_y, "live demo →", 17, t["accent"], 0.95,
                        weight="700", anchor="end"))
    return svg_doc(630, 220, theme, body, f"Project {proj['name']}")


def link_card(cfg, data, theme, link):
    t = THEMES[theme]
    body = [sq(24, 24, 62, t["scale"][3], 0.2, rx=14),
            txt(55, 66, link["glyph"], 24, "#FFF9F3", 0.35, weight="700", anchor="middle"),
            txt(104, 52, link["name"], 23, t["text"], 0.4, weight="700"),
            txt(104, 82, link["sub"][:24], 13, t["muted"], 0.5)]
    return svg_doc(310, 110, theme, body, link["name"])


def footer_card(cfg, data, theme):
    t = THEMES[theme]
    body = [txt(36, 58, "$ git push origin main", 22, t["text"], 0.2, weight="700")]
    n = 56
    for i in range(n):
        body.append(sq(36 + i * 21.4, 86, 16, t["scale"][1 + min(3, i * 4 // n)],
                       0.35 + i * 0.03, rx=3.5))
    body.append(txt(36, 152, "done: everything up-to-date", 19, t["accent"], 2.1))
    body.append(txt(1244, 152, "cards auto-update daily via GitHub Actions",
                    16, t["muted"], 2.2, anchor="end"))
    return svg_doc(1280, 190, theme, body, "Footer")


# ---------------------------------------------------------------- fetching
def http_json(url, token=None, payload=None):
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-squares-builder",
        **({"Authorization": f"Bearer {token}"} if token else {}),
        **({"Content-Type": "application/json"} if payload else {}),
    }, data=json.dumps(payload).encode() if payload else None)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def fetch_graphql(cfg, data, token):
    user = cfg["username"]
    query = """
    query($login:String!,$cursor:String){
      user(login:$login){
        followers{totalCount}
        pullRequests{totalCount}
        issues{totalCount}
        contributionsCollection{
          contributionCalendar{ totalContributions
            weeks{ contributionDays{ date contributionCount } } } }
        repositories(first:100, after:$cursor, ownerAffiliations:OWNER,
                     privacy:PUBLIC, isFork:false){
          totalCount pageInfo{ hasNextPage endCursor }
          nodes{ name stargazerCount forkCount
                 languages(first:12){ edges{ size node{ name } } } } }
      } }"""
    cursor, repos, head = None, [], None
    for _ in range(4):
        resp = http_json("https://api.github.com/graphql", token,
                         {"query": query, "variables": {"login": user, "cursor": cursor}})
        u = resp["data"]["user"]
        head = u
        repos += u["repositories"]["nodes"]
        page = u["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        cursor = page["endCursor"]
    cal = head["contributionsCollection"]["contributionCalendar"]
    days = [{"date": d["date"], "count": d["contributionCount"],
             "level": 0 if d["contributionCount"] == 0 else
                      1 if d["contributionCount"] < 5 else
                      2 if d["contributionCount"] < 15 else
                      3 if d["contributionCount"] < 40 else 4}
            for w in cal["weeks"] for d in w["contributionDays"]]
    lang_bytes = {}
    for r in repos:
        for e in (r.get("languages") or {}).get("edges", []):
            lang_bytes[e["node"]["name"]] = lang_bytes.get(e["node"]["name"], 0) + e["size"]
    total_bytes = sum(lang_bytes.values()) or 1
    data["stats"] = {
        "contributions_last_year": cal["totalContributions"],
        "public_repos": head["repositories"]["totalCount"],
        "pull_requests": head["pullRequests"]["totalCount"],
        "issues": head["issues"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "followers": head["followers"]["totalCount"],
    }
    data["languages"] = [{"name": k, "percent": round(v / total_bytes * 100, 2)}
                         for k, v in sorted(lang_bytes.items(),
                                            key=lambda kv: -kv[1])[:6]]
    by_name = {r["name"]: r for r in repos}
    for proj in cfg["projects"]:
        r = by_name.get(proj["repo"])
        if r:
            langs = (r.get("languages") or {}).get("edges", [])
            data.setdefault("projects", {})[proj["repo"]] = {
                "stars": r["stargazerCount"], "forks": r["forkCount"],
                "language": langs[0]["node"]["name"] if langs else ""}
    data["contributions"] = days
    data["source"] = "GitHub GraphQL (Actions token)"
    return True


def fetch_rest(cfg, data, token):
    """Best-effort refresh without GraphQL. Each section merges only on full
    success, so partial/rate-limited responses never corrupt the cache."""
    user = cfg["username"]
    changed = []
    try:
        u = http_json(f"https://api.github.com/users/{user}", token)
        data["stats"]["public_repos"] = u["public_repos"]
        data["stats"]["followers"] = u["followers"]
        changed.append("profile")
    except Exception as e:
        print(f"fetch: profile skipped ({e})")
    try:
        repos, page = [], 1
        while True:
            batch = http_json(
                f"https://api.github.com/users/{user}/repos"
                f"?per_page=100&type=owner&page={page}", token)
            repos += batch
            if len(batch) < 100:
                break
            page += 1
        own = [r for r in repos if not r["fork"]]
        data["stats"]["stars"] = sum(r["stargazers_count"] for r in own)
        by_name = {r["name"]: r for r in own}
        for proj in cfg["projects"]:
            r = by_name.get(proj["repo"])
            if r:
                data.setdefault("projects", {})[proj["repo"]] = {
                    "stars": r["stargazers_count"], "forks": r["forks_count"],
                    "language": r.get("language") or ""}
        changed.append("repos")
    except Exception as e:
        print(f"fetch: repos skipped ({e})")
    for key, q in (("pull_requests", "type:pr"), ("issues", "type:issue")):
        try:
            r = http_json(f"https://api.github.com/search/issues"
                          f"?q=author:{user}+{q}&per_page=1", token)
            data["stats"][key] = r["total_count"]
            changed.append(key)
        except Exception as e:
            print(f"fetch: {key} skipped ({e})")
    try:
        r = http_json(f"https://github-contributions-api.jogruber.de/v4/{user}?y=last")
        data["contributions"] = r["contributions"]
        data["stats"]["contributions_last_year"] = r["total"]["lastYear"]
        changed.append("contributions")
    except Exception as e:
        print(f"fetch: contributions skipped ({e})")
    if changed:
        data["source"] = "GitHub REST/search + contributions API: " + ",".join(changed)
    return bool(changed)


def fetch(cfg, data):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    ok = False
    if token:
        try:
            ok = fetch_graphql(cfg, data, token)
        except Exception as e:
            print(f"fetch: GraphQL failed ({e}), trying REST")
    if not ok:
        ok = fetch_rest(cfg, data, token)
    if ok:
        data["fetched_at"] = datetime.date.today().isoformat()
    return ok


# ---------------------------------------------------------------- rendering
def picture(name, alt, width="100%"):
    base = "https://raw.githubusercontent.com/abhiramunni/abhiramunni/main/assets"
    return (f'<picture><source media="(prefers-color-scheme: dark)" '
            f'srcset="{base}/{name}-dark.svg">'
            f'<img width="{width}" src="{base}/{name}-light.svg" alt="{esc(alt)}"></picture>')


def render(cfg, data):
    ASSETS.mkdir(exist_ok=True)
    grid = portrait_grid()
    cards = {
        "header": lambda th: header_card(cfg, data, th, grid),
        "about": lambda th: about_card(cfg, data, th),
        "stack": lambda th: stack_card(cfg, data, th),
        "stats": lambda th: stats_card(cfg, data, th),
        "languages": lambda th: languages_card(cfg, data, th),
        "streak": lambda th: streak_card(cfg, data, th),
        "footer": lambda th: footer_card(cfg, data, th),
    }
    for i, proj in enumerate(cfg["projects"]):
        cards[f"project-{proj['repo'].lower()}"] = (
            lambda th, p=proj, s=i * 13 + 5: project_card(cfg, data, th, p, s))
    for link in cfg["links"]:
        slug = link["name"].lower().replace(" ", "-")
        cards[f"link-{slug}"] = lambda th, l=link: link_card(cfg, data, th, l)
    for name, fn in cards.items():
        for theme in ("dark", "light"):
            (ASSETS / f"{name}-{theme}.svg").write_text(fn(theme), encoding="utf-8")
    # README
    proj_pics = []
    for proj in cfg["projects"]:
        pic = picture(f"project-{proj['repo'].lower()}",
                      f"{proj['name']} project", "49%")
        proj_pics.append(f'<a href="https://github.com/{cfg["username"]}/{proj["repo"]}">{pic}</a>')
    link_pics = [f'<a href="{l["url"]}">{picture("link-" + l["name"].lower().replace(" ", "-"), l["name"], "23%")}</a>'
                 for l in cfg["links"]]
    readme = f"""<!-- Squares profile README for @{cfg['username']} — generated by profile/build.py.
     Edit profile/config.json, then run: python3 profile/build.py
     Cards auto-refresh daily via .github/workflows/profile-cards.yml -->

{picture("header", cfg["display_name"] + " - " + cfg["tagline"])}

{picture("about", "About me")}

{picture("stack", "Tech stack")}

<p align="center">{picture("stats", "GitHub stats", "49%")} {picture("languages", "Top languages", "49%")}</p>

{picture("streak", "Contribution calendar and streak")}

<p align="center">{proj_pics[0]} {proj_pics[1]}</p>
<p align="center">{proj_pics[2]} {proj_pics[3]}</p>

<p align="center">{' '.join(link_pics)}</p>

{picture("footer", "git push origin main - everything up-to-date")}
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    # local preview (gitignored)
    rows = "".join(
        f'<h3>{name}</h3><div style="background:#140A0B;padding:12px">'
        f'<img src="assets/{name}-dark.svg" style="width:100%"></div>'
        f'<div style="background:#FBF3EC;padding:12px">'
        f'<img src="assets/{name}-light.svg" style="width:100%"></div>'
        for name in cards)
    (ROOT / "preview.html").write_text(
        f"<!doctype html><meta charset=utf-8><title>profile preview</title>"
        f"<body style='font-family:monospace;max-width:1100px;margin:auto'>{rows}",
        encoding="utf-8")
    return sorted(cards)


def main():
    cfg = json.loads((PROFILE / "config.json").read_text(encoding="utf-8"))
    data = json.loads((PROFILE / "data.json").read_text(encoding="utf-8"))
    if "--no-fetch" not in sys.argv:
        if fetch(cfg, data):
            (PROFILE / "data.json").write_text(
                json.dumps(data, indent=1), encoding="utf-8")
            print(f"fetch ok ({data['source']}), fetched_at={data['fetched_at']}")
        else:
            print("fetch failed entirely; rendering from cached data.json")
    names = render(cfg, data)
    print(f"rendered {len(names)} cards x2 themes: {', '.join(names)}")
    print("stats:", data["stats"])
    print("languages:", data["languages"])


if __name__ == "__main__":
    main()
