#!/usr/bin/env python3
"""Generate assets/stats.svg and assets/activity.svg from real GitHub data.

Standard library only. Run by .github/workflows/update-panels.yml with the
workflow's built-in GITHUB_TOKEN. Only public data is read.

  python scripts/generate_panels.py            # live data (needs GITHUB_TOKEN, GH_USER)
  python scripts/generate_panels.py --seed     # "waiting for first sync" state
  python scripts/generate_panels.py --mock D   # sample data into directory D (layout testing only)
"""
import datetime
import json
import os
import random
import sys
import urllib.request
from html import escape

# Palette: editorial ivory/orange + charcoal terminal
IVORY, CARD, HAIR = "#F7F2E8", "#F3EBDA", "#D6C9AE"
INK, SLATE, OLIVE = "#2B2723", "#4B5262", "#626430"
TERRA, BURNT, AMBER = "#A9482A", "#CF5F1B", "#F0A33C"
CHAR, CHAR_BAR, PAPER, DIM = "#26231F", "#1D1B18", "#EFE6D2", "#9C9484"
LEVELS = ["#E7DCC6", "#F5CC91", "#EFA14E", "#D2641C", "#8F3B1C"]
LANG_COLORS = [AMBER, BURNT, TERRA, OLIVE, "#7C8294", "#CDBF9F"]

STYLE = (
    "<style>"
    ".serif{font-family:'Iowan Old Style','Palatino Linotype',Palatino,'Book Antiqua',Georgia,'Times New Roman',serif}"
    ".mono{font-family:ui-monospace,'SF Mono',SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace}"
    "</style>"
)


def head(w, h, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f"<title>{escape(title)}</title>{STYLE}")


def txt(x, y, s, cls, size, fill, extra=""):
    return f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" fill="{fill}" {extra}>{escape(str(s))}</text>'


def window(x, y, w, h, title=""):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{CHAR}"/>',
           f'<path d="M{x} {y+16}a16 16 0 0 1 16-16h{w-32}a16 16 0 0 1 16 16v26H{x}z" fill="{CHAR_BAR}"/>']
    for i, c in enumerate((TERRA, AMBER, "#8E9A45")):
        out.append(f'<circle cx="{x+26+i*22}" cy="{y+21}" r="6" fill="{c}"/>')
    if title:
        out.append(txt(x + w / 2, y + 27, title, "mono", 14, DIM, 'text-anchor="middle"'))
    return "".join(out)


# ---------------------------------------------------------------- stats panel
def render_stats(d):
    W, H = 1000, 420
    pending = d is None
    o = [head(W, H, "GitHub statistics for Sujal Tambe"), window(0, 0, W, H, "gh stats --public")]
    rows = [("public repositories", "repos"), ("commits, last 12 months", "commits"),
            ("pull requests, last 12 months", "prs"), ("stars earned", "stars")]
    y = 124
    for label, key in rows:
        val = "-" if pending else f"{d[key]:,}"
        o.append(txt(48, y, label, "mono", 21, PAPER))
        o.append(txt(470, y, val, "mono", 30, AMBER, 'text-anchor="end" font-weight="bold"'))
        o.append(f'<path d="M48 {y+16}H470" stroke="#3A3631" stroke-width="1"/>')
        y += 62
    # languages
    o.append(txt(540, 104, "languages, by share of code", "mono", 15, DIM))
    bx, bw = 540, 412
    o.append(f'<rect x="{bx}" y="124" width="{bw}" height="22" rx="11" fill="#3A3631"/>')
    if pending:
        o.append(txt(bx, 196, "Waiting for the first sync.", "mono", 18, PAPER))
        o.append(txt(bx, 226, "Fills in after the first run of", "mono", 18, DIM))
        o.append(txt(bx, 252, "Actions > Update profile panels.", "mono", 18, DIM))
    else:
        langs = d["langs"]
        total = sum(s for _, s in langs) or 1
        o.append(f'<clipPath id="lc"><rect x="{bx}" y="124" width="{bw}" height="22" rx="11"/></clipPath><g clip-path="url(#lc)">')
        cx = bx
        for i, (name, size) in enumerate(langs):
            w = bw * size / total
            o.append(f'<rect x="{cx:.1f}" y="124" width="{w+0.5:.1f}" height="22" fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>')
            cx += w
        o.append("</g>")
        ly = 190
        for i, (name, size) in enumerate(langs):
            o.append(f'<rect x="{bx}" y="{ly-14}" width="14" height="14" rx="3" fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>')
            o.append(txt(bx + 26, ly, name, "mono", 19, PAPER))
            o.append(txt(bx + bw, ly, f"{100*size/total:.1f}%", "mono", 19, DIM, 'text-anchor="end"'))
            ly += 34
    stamp = "first sync pending" if pending else f"synced {d['when']} UTC"
    o.append(txt(48, H - 28, stamp, "mono", 14, DIM))
    o.append("</svg>")
    return "".join(o)


# -------------------------------------------------------------- activity panel
def render_activity(d):
    W, H = 1000, 300
    pending = d is None
    o = [head(W, H, "Public contribution activity for Sujal Tambe"),
         f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="20" fill="{CARD}" stroke="{HAIR}" stroke-width="2"/>']
    cell, gap, x0, y0 = 14, 3, 48, 112
    step = cell + gap
    if pending:
        o.append(txt(48, 58, "Public contributions appear here after the first workflow run.", "serif", 26, SLATE, 'font-style="italic"'))
        weeks = [[(None, 0)] * 7 for _ in range(53)]
    else:
        total = d["total"]
        o.append(txt(48, 58, f"{total:,} public contributions in the last year", "serif", 30, SLATE))
        weeks = d["weeks"]
    peak = max([c for w in weeks for _, c in w] or [0]) or 1
    last_month = None
    for wi, week in enumerate(weeks[:53]):
        for di, (date, c) in enumerate(week):
            lvl = 0 if c == 0 else (1 if peak == 1 else 1 + min(3, int(4 * (c - 1) / peak)))
            o.append(f'<rect x="{x0+wi*step}" y="{y0+di*step}" width="{cell}" height="{cell}" rx="3" fill="{LEVELS[lvl]}"/>')
        if not pending and week and week[0][0]:
            m = week[0][0][5:7]
            if m != last_month:
                name = datetime.date(2000, int(m), 1).strftime("%b")
                o.append(txt(x0 + wi * step, 98, name, "mono", 13, DIM))
                last_month = m
    lx = W - 48 - 5 * step - 90
    o.append(txt(lx, 266, "less", "mono", 13, DIM, 'text-anchor="end"'))
    for i, c in enumerate(LEVELS):
        o.append(f'<rect x="{lx+10+i*step}" y="254" width="{cell}" height="{cell}" rx="3" fill="{c}"/>')
    o.append(txt(lx + 20 + 5 * step, 266, "more", "mono", 13, DIM))
    o.append("</svg>")
    return "".join(o)


# ------------------------------------------------------------------ data
QUERY = """query($login:String!){user(login:$login){
contributionsCollection{totalCommitContributions totalPullRequestContributions
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){totalCount
nodes{stargazerCount languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-panels"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload or not payload.get("data", {}).get("user"):
        raise SystemExit(f"GitHub API error: {payload.get('errors') or 'user not found'}")
    u = payload["data"]["user"]
    cc = u["contributionsCollection"]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    ranked = sorted(langs.items(), key=lambda kv: -kv[1])
    top, rest = ranked[:5], sum(s for _, s in ranked[5:])
    if rest:
        top.append(("Other", rest))
    weeks = [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]]
             for w in cc["contributionCalendar"]["weeks"]]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
    return (
        {"repos": u["repositories"]["totalCount"], "commits": cc["totalCommitContributions"],
         "prs": cc["totalPullRequestContributions"],
         "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]), "langs": top, "when": now},
        {"total": cc["contributionCalendar"]["totalContributions"], "weeks": weeks})


def mock():
    rnd = random.Random(1)
    start = datetime.date(2026, 1, 4)
    weeks = [[((start + datetime.timedelta(days=7 * w + d)).isoformat(),
               rnd.choice([0, 0, 0, 1, 2, 4, 7]) if rnd.random() < 0.35 else 0) for d in range(7)] for w in range(52)]
    return ({"repos": 4, "commits": 38, "prs": 2, "stars": 3,
             "langs": [("HTML", 58000), ("JavaScript", 31000), ("CSS", 22000), ("Python", 6000)], "when": "2026-12-15 12:00"},
            {"total": sum(c for w in weeks for _, c in w), "weeks": weeks})


def main(argv):
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
    if "--seed" in argv:
        stats = act = None
    elif "--mock" in argv:
        out = argv[argv.index("--mock") + 1]
        os.makedirs(out, exist_ok=True)
        stats, act = mock()
    else:
        token, login = os.environ.get("GITHUB_TOKEN"), os.environ.get("GH_USER")
        if not token or not login:
            raise SystemExit("Set GITHUB_TOKEN and GH_USER, or use --seed / --mock DIR.")
        stats, act = fetch(login, token)
    for name, svg in (("stats.svg", render_stats(stats)), ("activity.svg", render_activity(act))):
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write(svg)
        print("wrote", os.path.join(out, name))


if __name__ == "__main__":
    main(sys.argv[1:])
