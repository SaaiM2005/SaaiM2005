"""Draws the SVGs in the profile README. Standard library only.

  python3 scripts/build.py             redraw everything
  python3 scripts/build.py activity    redraw only the stats and the graph

Stats need GITHUB_TOKEN; without it the existing stats files are kept.
Type is stored as outlines (glyphs.json) because GitHub blocks web fonts in SVGs.
Logo tiles come from github.com/tandpfun/skill-icons (MIT) and simpleicons.org.
The dithered pictures come from art.py.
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
TILES = json.loads((HERE / "tiles.json").read_text())
USER, SINCE = "SaaiM2005", 2024

# GitHub's own text, secondary text and border colours, so the art sits on the page.
THEMES = {
    "dark": dict(ink="#F0F3F6", muted="#9198A1", rule="#3D444D"),
    "light": dict(ink="#1F2328", muted="#59636E", rule="#D1D9E0"),
}

PHRASES = ["Building. Learning. Shipping.", "Angular up front, PHP behind it.", "Training LSTMs on the side."]

STACK = (
    "typescript javascript python java php c cpp html css react angular tailwindcss "
    "vite nodejs expressjs fastapi flask laravel yii codeigniter mysql postgresql mongodb firebase "
    "tensorflow keras scikitlearn pandas numpy docker git github ffmpeg cloudinary figma photoshop"
).split()

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def width(s, size, font="text"):
    return sum(FONTS[font][c][0] for c in s) / 1000 * size


def text(x, y, s, size, fill, font="text", anchor="start"):
    x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * width(s, size, font)
    k, out = size / 1000, []
    for c in s:
        adv, d = FONTS[font][c]
        if d:
            out.append(f'<path transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" d="{d}"/>')
        x += adv * k
    return f'<g fill="{fill}">{"".join(out)}</g>'


def svg(name, theme, w, h, title, body, css=""):
    style = f"<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.caret{{display:none}}}}</style>" if css else ""
    (OUT / f"{name}-{theme}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{title}</title>{style}{body}</svg>\n"
    )


def tile(key, theme, x, y, size):
    box, inner = TILES[key][theme]
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{box}" fill="none">{inner}</svg>'


def typing(theme):
    """Types each phrase in turn. With reduced motion only the first one shows."""
    t, w, h, size, key = THEMES[theme], 560, 40, 23, 0.055
    slot = 4.2
    total = slot * len(PHRASES)
    css = (
        f".g{{opacity:0;animation:g {total}s step-end infinite both}}.g0{{opacity:1}}@keyframes g{{0%{{opacity:1}}{100 / len(PHRASES) - 2:.2f}%,100%{{opacity:0}}}}"
        f".k{{animation:k {total}s step-end infinite both}}@keyframes k{{0%{{opacity:0}}.01%{{opacity:1}}50%,100%{{opacity:0}}}}"
    )
    b = ""
    for i, s in enumerate(PHRASES):
        cw = width("a", size, "mono")
        x0 = (w - cw * len(s)) / 2
        run = len(s) * key / total * 100
        css += f".c{i}{{animation:c{i} {total}s infinite both;animation-delay:{i * slot - total * (i > 0):.2f}s}}@keyframes c{i}{{0%{{transform:none;animation-timing-function:steps({len(s)})}}{run:.2f}%,100%{{transform:translateX({cw * len(s):.1f}px)}}}}"
        start = i * slot - total * (i > 0)
        chars = "".join(
            f'<g class="k" style="animation-delay:{start + j * key:.3f}s">{text(x0 + j * cw, 27, c, size, t["muted"], "mono")}</g>' for j, c in enumerate(s) if c != " "
        )
        b += f'<g class="g g{i}" style="animation-delay:{start:.2f}s">{chars}<rect class="caret c{i}" x="{x0 + 2:.1f}" y="8" width="11" height="24" fill="{t["ink"]}"/></g>'
    svg("typing", theme, w, h, " ".join(PHRASES), b, css)


def stack(theme, small):
    cols, size, gap = (6, 50, 14) if small else (12, 56, 14)
    w = cols * (size + gap) - gap
    rows = -(-len(STACK) // cols)
    b = "".join(tile(k, theme, i % cols * (size + gap), i // cols * (size + gap), size) for i, k in enumerate(STACK))
    svg("stack" + "-sm" * small, theme, w, rows * (size + gap) - gap, "Tech stack", b)


def fetch_days():
    this_year = date.today().year
    parts = " ".join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{contributionCalendar{{weeks{{contributionDays{{date contributionCount}}}}}}}}'
        for y in range(SINCE, this_year + 1)
    )
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": f'{{user(login:"{USER}"){{{parts}}}}}'}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        years = json.load(r)["data"]["user"].values()
    days = {d["date"]: d["contributionCount"] for y in years for k in y["contributionCalendar"]["weeks"] for d in k["contributionDays"]}
    today = date.today().isoformat()
    return sorted((d, n) for d, n in days.items() if d <= today)


def stats(theme, small, days):
    t = THEMES[theme]
    run = best = 0
    for _, n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    cells = [(sum(n for _, n in days), "Contributions" if small else f"Contributions since {SINCE}"), (sum(n > 0 for _, n in days), "Active days"), (best, "Longest streak" if small else "Longest streak, days")]
    w, b = (400 if small else 690), ""
    cell = w / 3
    for i, (n, label) in enumerate(cells):
        x = cell * (i + 0.5)
        b += text(x, 48, str(n), 44, t["ink"], "bold", "middle") + text(x, 80, label, 15 if small else 16, t["muted"], anchor="middle")
        if i:
            b += f'<path d="M{x - cell / 2:.1f} 12V84" stroke="{t["rule"]}"/>'
    svg("stats" + "-sm" * small, theme, w, 96, ", ".join(f"{label}: {n}" for n, label in cells), b)


def graph(theme, small, days):
    """Weekly totals as a line, over a dithered fill that thins towards the axis."""
    t = THEMES[theme]
    n_weeks = 26
    days = days[-7 * n_weeks:]
    weeks = [(days[i][0], sum(n for _, n in days[i:i + 7])) for i in range(0, len(days), 7)]
    w, h = (400, 220) if small else (880, 240)
    left, right, top, base = 30, w - 8, 16, h - 34
    peak = max(max(n for _, n in weeks), 1)
    lim = next(m for m in (5, 10, 20, 40, 60, 80, 100, 150, 200, 400, 1000, 10**6) if m >= peak)
    px = lambda i: left + 8 + i * (right - left - 12) / (len(weeks) - 1)
    py = lambda n: base - n / lim * (base - top)
    pts = [(px(i), py(n)) for i, (_, n) in enumerate(weeks)]

    b = ""
    for n in (0, lim // 2, lim):
        b += f'<path d="M{left} {py(n):.1f}H{right}" stroke="{t["rule"]}"/>' + text(left - 8, py(n) + 4.5, str(n), 13, t["muted"], anchor="end")
    cell, dots = 4, ""
    for gx in range(int((right - left) / cell)):
        x = left + gx * cell + 2
        if not pts[0][0] <= x <= pts[-1][0]:
            continue
        i = min(int((x - pts[0][0]) / (pts[1][0] - pts[0][0])), len(pts) - 2)
        f = (x - pts[i][0]) / (pts[i + 1][0] - pts[i][0])
        y0 = pts[i][1] + f * (pts[i + 1][1] - pts[i][1])
        for gy in range(int((base - y0) / cell)):
            y = base - (gy + 1) * cell
            if (y0 < y) and 0.75 * (base - y) / (base - top) + 0.06 > (BAYER[gy % 4][gx % 4] + 0.5) / 16:
                dots += f"M{x} {y}h2.4v2.4h-2.4z"
    b += f'<path d="{dots}" fill="{t["muted"]}"/>'
    b += f'<path d="M{"L".join(f"{x:.1f} {y:.1f}" for x, y in pts)}" fill="none" stroke="{t["ink"]}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>'
    month, last = None, -99
    for i, (day, _) in enumerate(weeks):
        mo = date.fromisoformat(day).strftime("%b")
        if mo != month and px(i) - last > 40 and px(i) < right - 26:
            b += text(px(i), base + 24, mo, 13, t["muted"])
            last = px(i)
        month = mo
    svg("graph" + "-sm" * small, theme, w, h, "Contributions per week, last six months", b)


def main():
    OUT.mkdir(exist_ok=True)
    only_activity = sys.argv[1:] == ["activity"]
    days = fetch_days() if os.environ.get("GITHUB_TOKEN") else None
    if only_activity and not days:
        sys.exit("GITHUB_TOKEN is not set")
    for theme in THEMES:
        if days:
            stats(theme, False, days)
            stats(theme, True, days)
            graph(theme, False, days)
            graph(theme, True, days)
        if only_activity:
            continue
        typing(theme)
        stack(theme, False)
        stack(theme, True)
        for key in ("linkedin", "gmail"):
            svg(key, theme, 48, 48, key.capitalize(), tile(key, theme, 0, 0, 48))


if __name__ == "__main__":
    main()
