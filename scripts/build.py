"""Draws every image in the profile README. Standard library only.

  python3 scripts/build.py             redraw everything
  python3 scripts/build.py activity    redraw only the contribution chart

The chart needs GITHUB_TOKEN; without it the existing chart files are kept.
Type is stored as outlines (glyphs.json) because GitHub blocks web fonts in SVGs.
"""
import json
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "assets"
FONTS = json.loads((HERE / "glyphs.json").read_text())
ICONS = json.loads((HERE / "icons.json").read_text())
DATA = json.loads((HERE / "tracks.json").read_text())
USER = "SaaiM2005"

THEMES = {
    "dark": dict(bg="#151914", ink="#F1EFE6", muted="#A3A698", faint="#4C5347", rule="#30362D", accent="#FF7A3D"),
    "light": dict(bg="#F2EFE6", ink="#171A15", muted="#5A5E52", faint="#B4B3A2", rule="#D9D5C7", accent="#BF3F0B"),
}


def width(s, size, font="text", track=0):
    return sum(FONTS[font][c][0] / 1000 * size + track for c in s)


def text(x, y, s, size, fill, font="text", anchor="start", track=0):
    w = width(s, size, font, track)
    x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
    k, out = size / 1000, []
    for c in s:
        adv, d = FONTS[font][c]
        if d:
            out.append(f'<path transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" d="{d}"/>')
        x += adv * k + track
    return f'<g fill="{fill}">{"".join(out)}</g>'


def line(pts):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)


def svg(name, theme, w, h, title, body, css=""):
    t = THEMES[theme]
    motion = f"<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>" if css else ""
    (OUT / f"{name}-{theme}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{title}</title>{motion}"
        f'<rect width="{w}" height="{h}" rx="8" fill="{t["bg"]}"/>{body}</svg>\n'
    )


# --- hero: 95 osprey tracks, with one bird's round trip drawn on top ---

def hero(theme, small):
    t = THEMES[theme]
    w, h = (400, 640) if small else (880, 500)
    # Equirectangular, narrowed by cos(20 deg) so the continents keep their shape.
    ppd = 5.4 if small else 6.3
    cx, top = (222, 210) if small else (690, 28)
    proj = lambda lon, lat: (cx + (lon + 78) * ppd * 0.94, top + (55 - lat) * ppd)

    flock = "".join(line([proj(*p) for p in tr]) for tr in DATA["tracks"].values())
    trip = [proj(lon, lat) for _, lon, lat in DATA["x0"]]
    d = line(trip)
    sx, sy = trip[0]
    fx, fy = proj(*min(DATA["x0"], key=lambda q: q[2])[1:])

    css = (
        ".d{stroke-dasharray:1000;animation:d 7s cubic-bezier(.45,.05,.4,1) .4s both}"
        "@keyframes d{from{stroke-dashoffset:1000}to{stroke-dashoffset:0}}"
        ".b{animation:b 7s cubic-bezier(.45,.05,.4,1) .4s both}"
        "@keyframes b{from{stroke-dashoffset:0}to{stroke-dashoffset:-1000}}"
    )
    b = [
        f'<path d="{flock}" fill="none" stroke="{t["faint"]}" stroke-width=".7" stroke-linejoin="round" opacity=".75"/>',
        f'<path class="d" pathLength="1000" d="{d}" fill="none" stroke="{t["accent"]}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>',
        f'<path class="b" pathLength="1000" d="{d}" fill="none" stroke="{t["ink"]}" stroke-width="9" stroke-linecap="round" stroke-dasharray="0 2000" stroke-dashoffset="-1000"/>',
    ]
    if small:
        b += [text(22, 68, "Sai", 60, t["ink"], "wide", track=-1.5), text(22, 124, "Mahajan", 60, t["ink"], "wide", track=-1.5),
              text(24, 160, "Full-stack engineer working on", 18, t["ink"]), text(24, 184, "ERP systems and machine learning", 18, t["ink"])]
        notes, ny, size = ["One osprey, tracked", "by satellite: north to", "south and back,", "July 1996 to April 1997"], 538, 15
        nx = 24
        lab = 14
    else:
        b += [text(38, 116, "Sai", 80, t["ink"], "wide", track=-2.5), text(38, 191, "Mahajan", 80, t["ink"], "wide", track=-2.5),
              text(42, 236, "Full-stack engineer working on", 21, t["ink"]), text(42, 264, "ERP systems and machine learning", 21, t["ink"])]
        notes, ny, size, nx = ["One osprey, tracked by satellite: north to south", "and back, July 1996 to April 1997. The grey lines", "are other birds from the data I model."], 420, 14, 42
        lab = 13
    b += [text(nx, ny + i * size * 1.45, s, size, t["muted"]) for i, s in enumerate(notes)]
    b += [text(sx - 12, sy - 10, "46\u00b0N", lab, t["accent"], "bold", "end"), text(fx + 14, fy + 18, "13\u00b0S", lab, t["accent"], "bold")]
    svg("hero" + "-sm" * small, theme, w, h, "Sai Mahajan, full-stack engineer working on ERP systems and machine learning", "".join(b), css)


# --- stack ---

STACK = [
    ("Languages", [("TypeScript", "typescript"), ("JavaScript", "javascript"), ("Python", "python"), ("Java", "openjdk"), ("PHP", "php"), ("C", "c"), ("C++", "cplusplus")]),
    ("Frontend", [("Angular", "angular"), ("React", "react"), ("Tailwind CSS", "tailwindcss"), ("Vite", "vite"), ("HTML", "html5"), ("CSS", "css")]),
    ("Backend", [("Node.js", "nodedotjs"), ("Express", "express"), ("FastAPI", "fastapi"), ("Flask", "flask"), ("Laravel", "laravel"), ("Yii2", "yii"), ("CodeIgniter", "codeigniter")]),
    ("Databases", [("MySQL", "mysql"), ("PostgreSQL", "postgresql"), ("MongoDB", "mongodb"), ("Firebase", "firebase")]),
    ("Machine learning", [("TensorFlow", "tensorflow"), ("Keras", "keras"), ("scikit-learn", "scikitlearn"), ("Pandas", "pandas"), ("NumPy", "numpy")]),
    ("Tools", [("Git", "git"), ("GitHub", "github"), ("Docker", "docker"), ("FFmpeg", "ffmpeg"), ("Cloudinary", "cloudinary"), ("Figma", "figma"), ("Photoshop", "adobephotoshop")]),
]


def stack(theme, small):
    t = THEMES[theme]
    w, m = (400, 22) if small else (880, 38)
    x0, cols = (m, 2) if small else (212, 4)
    col, row, icon, size = (w - m - x0) / cols, 42, 22, 17
    y, b = 24, ""
    for i, (label, items) in enumerate(STACK):
        if i:
            b += f'<path d="M{m} {y}H{w - m}" stroke="{t["rule"]}"/>'
            y += 20
        mid = y + row / 2
        b += text(m, mid + 5.5, label, 16, t["accent"], "bold")
        if small:
            mid += 36
            y += 36
        for j, (name, key) in enumerate(items):
            x, cy = x0 + j % cols * col, mid + j // cols * row
            b += f'<path transform="translate({x:.1f} {cy - icon / 2:.1f}) scale({icon / 24:.4f})" fill="{t["ink"]}" d="{ICONS[key]}"/>'
            b += text(x + icon + 11, cy + 6, name, size, t["ink"], "bold")
        y += -(-len(items) // cols) * row + 20
    svg("stack" + "-sm" * small, theme, w, y + 4, "Tech stack", b)


# --- activity ---

def fetch_weeks():
    q = '{user(login:"%s"){contributionsCollection{contributionCalendar{weeks{contributionDays{contributionCount date}}}}}}' % USER
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": q}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        weeks = json.load(r)["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(k["contributionDays"][0]["date"], sum(d["contributionCount"] for d in k["contributionDays"])) for k in weeks]


def activity(theme, small, weeks):
    t = THEMES[theme]
    w, h, m = (400, 220, 22) if small else (880, 220, 38)
    weeks = weeks[-27:]
    base, top = h - 46, 66
    step = (w - 2 * m) / len(weeks)
    peak = max(n for _, n in weeks) or 1
    b = text(m, 38, "Contributions per week, last six months", 16, t["ink"], "bold")
    best = max(range(len(weeks)), key=lambda i: weeks[i][1])
    month, last_x = None, -99
    for i, (day, n) in enumerate(weeks):
        x, bh = m + i * step, n / peak * (base - top)
        fill = t["accent"] if i == best and n else t["muted"]
        b += f'<rect x="{x:.1f}" y="{base - max(bh, 2):.1f}" width="{step * .68:.1f}" height="{max(bh, 2):.1f}" rx="1.5" fill="{fill if n else t["rule"]}"/>'
        mo = date.fromisoformat(day).strftime("%b")
        if mo != month and x - last_x > 36 and x < w - m - 24:
            b += text(x, base + 24, mo, 13, t["muted"])
            last_x = x
        month = mo
    if weeks[best][1]:
        b += text(m + best * step + step * .34, base - (base - top) - 7, str(weeks[best][1]), 14, t["accent"], "bold", "middle")
    svg("activity" + "-sm" * small, theme, w, h, "Contributions per week", b)


def main():
    OUT.mkdir(exist_ok=True)
    only_activity = sys.argv[1:] == ["activity"]
    weeks = fetch_weeks() if os.environ.get("GITHUB_TOKEN") else None
    if only_activity and not weeks:
        sys.exit("GITHUB_TOKEN is not set")
    for theme in THEMES:
        for small in (False, True):
            if weeks:
                activity(theme, small, weeks)
            if only_activity:
                continue
            hero(theme, small)
            stack(theme, small)


if __name__ == "__main__":
    main()
