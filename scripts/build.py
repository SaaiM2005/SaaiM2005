"""Draws the SVGs in the profile README. Standard library only.

  python3 scripts/build.py             redraw everything
  python3 scripts/build.py activity    redraw only the stats and the calendar

Stats need GITHUB_TOKEN; without it the existing stats files are kept.
Type is stored as outlines (glyphs.json) because GitHub blocks web fonts in SVGs.
Logos come from skill-icons, devicon and lobe-icons (all MIT) and simpleicons.org.
The dithered pictures come from art.py.
"""
import json
import math
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "assets"
FONTS = json.loads((HERE / "glyphs.json").read_text())
LOGOS = json.loads((HERE / "logos.json").read_text())
USER, SINCE = "SaaiM2005", 2024

# GitHub's own text, secondary text and border colours, so the art sits on the page.
THEMES = {
    "dark": dict(ink="#F0F3F6", muted="#9198A1", rule="#3D444D", page="#0D1117"),
    "light": dict(ink="#1F2328", muted="#59636E", rule="#D1D9E0", page="#FFFFFF"),
}

PHRASES = ["Building. Learning. Shipping.", "Code that survives real users.", "Fixing bugs, then badminton."]

# One line per kind of work: product, machine learning, everyday tools, design and security.
STACK = [
    [("React", "react"), ("Angular", "angular"), ("Python", "python"), ("PHP", "php"), ("FastAPI", "fastapi"), ("PostgreSQL", "postgresql")],
    [("TensorFlow", "tensorflow"), ("Keras", "keras"), ("scikit-learn", "scikitlearn"), ("Pandas", "pandas"), ("NumPy", "numpy"), ("Matplotlib", "matplotlib")],
    [("Git", "git"), ("GitHub", "github"), ("Docker", "docker"), ("Claude", "claude"), ("Antigravity", "antigravity")],
    [("Figma", "figma"), ("Photoshop", "photoshop"), ("Cloudinary", "cloudinary"), ("OWASP ZAP", "zap")],
]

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


def logo(key, theme, x, y, size):
    box, inner = LOGOS[key][theme]
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{box}" fill="none">{inner}</svg>'


def typing(theme):
    """Types each phrase in turn. With reduced motion only the first one shows."""
    t, w, h, size, key = THEMES[theme], 360, 28, 15, 0.055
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
            f'<g class="k" style="animation-delay:{start + j * key:.3f}s">{text(x0 + j * cw, 19, c, size, t["muted"], "mono")}</g>' for j, c in enumerate(s) if c != " "
        )
        b += f'<g class="g g{i}" style="animation-delay:{start:.2f}s">{chars}<rect class="caret c{i}" x="{x0 + 2:.1f}" y="6" width="7.5" height="16" fill="{t["ink"]}"/></g>'
    svg("lines", theme, w, h, " ".join(PHRASES), b, css)


def stack(theme):
    w, col, row, size, b = 432, 72, 62, 26, ""
    for r, items in enumerate(STACK):
        x0 = (w - len(items) * col) / 2
        for i, (name, key) in enumerate(items):
            x = x0 + (i + 0.5) * col
            b += logo(key, theme, x - size / 2, r * row, size) + text(x, r * row + size + 17, name, 12, THEMES[theme]["muted"], anchor="middle")
    svg("tools", theme, w, len(STACK) * row - 14, "Tech stack", b)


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


def stats(theme, days):
    t = THEMES[theme]
    run = best = 0
    for _, n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    cells = [(sum(n for _, n in days), "Contributions"), (sum(n > 0 for _, n in days), "Active days"), (best, "Longest streak")]
    w, b = 330, ""
    cell = w / 3
    for i, (n, label) in enumerate(cells):
        x = cell * (i + 0.5)
        b += text(x, 26, str(n), 26, t["ink"], "bold", "middle") + text(x, 46, label, 12, t["muted"], anchor="middle")
        if i:
            b += f'<path d="M{x - cell / 2:.1f} 6V46" stroke="{t["rule"]}"/>'
    svg("totals", theme, w, 52, ", ".join(f"{label}: {n}" for n, label in cells), b)


def rally(theme, days):
    """The contribution calendar as a court: a shuttlecock lands on the busiest days."""
    t = THEMES[theme]
    w, n_weeks = 416, 32
    pitch = w / n_weeks
    size, top = pitch - 2.6, 56
    offset = (date.fromisoformat(days[-1][0]).weekday() + 1) % 7  # Sunday first, as on GitHub
    shown = days[-(7 * (n_weeks - 1) + offset + 1):]
    spot = lambda i: (i // 7 * pitch + pitch / 2, top + i % 7 * pitch + pitch / 2)
    peak = max(max(n for _, n in shown), 1)

    b, month, last = "", None, -99
    for i, (day, n) in enumerate(shown):
        x, y = spot(i)
        level = 0 if not n else 0.4 + 0.6 * min(1, (n / peak) ** 0.5)
        b += f'<rect x="{x - size / 2:.1f}" y="{y - size / 2:.1f}" width="{size:.1f}" height="{size:.1f}" rx="2" fill="{t["ink"] if n else t["rule"]}" opacity="{level if n else 0.55:.2f}"/>'
        mo = date.fromisoformat(day).strftime("%b")
        if i % 7 == 0:
            if mo != month and x - last > 36 and x < w - 28:
                b += text(x - size / 2, top + 7 * pitch + 14, mo, 11, t["muted"])
                last = x
            month = mo

    h = top + 7 * pitch + 20
    hits = sorted(sorted((i for i, (_, n) in enumerate(shown) if n), key=lambda i: -shown[i][1])[:8])
    css = ""
    if len(hits) > 1:
        # Out along the calendar, then one long clear back to the start.
        stops = [spot(i) for i in hits]
        legs = list(zip(stops, stops[1:] + stops[:1]))
        spans = [0.8 + abs(q[0] - p[0]) / w * 1.6 for p, q in legs]
        total, clock, frames = sum(spans), 0, []
        for leg, ((x0, y0), (x1, y1)) in enumerate(legs):
            rise = min(38 + abs(x1 - x0) * 0.25, min(y0, y1) - 16)
            for k in range(13):
                f = k / 12
                x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f - 4 * rise * f * (1 - f)
                if k == 12 and leg < len(legs) - 1:
                    continue
                dx, dy = x1 - x0, (y1 - y0) - 4 * rise * (1 - 2 * f)
                angle = math.degrees(math.atan2(dy, dx))
                if dx < 0 and angle > 0:
                    angle -= 360
                frames.append(f"{(clock + spans[leg] * f) / total * 100:.2f}%{{transform:translate({x:.1f}px,{y:.1f}px) rotate({angle:.0f}deg) scale(.8)}}")
            clock += spans[leg]
        css = f".s{{transform:translate({stops[-1][0]:.1f}px,{stops[-1][1]:.1f}px) rotate(60deg) scale(.8);animation:s {total:.1f}s linear infinite}}@keyframes s{{{''.join(frames)}}}"
        css += f".h{{opacity:0;transform-box:fill-box;transform-origin:center;animation:h {total:.1f}s ease-out infinite}}@keyframes h{{0%{{opacity:1;transform:scale(1)}}7%,100%{{opacity:0;transform:scale(2.6)}}}}"
        at = 0
        for (x, y), span in zip(stops, spans):
            b += f'<rect class="h" style="animation-delay:{at - total:.2f}s" x="{x - size / 2:.1f}" y="{y - size / 2:.1f}" width="{size:.1f}" height="{size:.1f}" rx="2" fill="none" stroke="{t["ink"]}" stroke-width="1.5"/>'
            at += span
        # Cork leads, feathers trail; the outline in the page colour keeps it clear of the squares.
        feathers = "M-3 -3L-19 -9.5M-3 -1.2L-21 -3.4M-3 1.2L-21 3.4M-3 3L-19 9.5M-10.5 -6L-10.5 6M-19 -9.5Q-23 0 -19 9.5"
        for colour, extra in ((t["page"], 4), (t["ink"], 0)):
            b += f'<g class="s"><path d="{feathers}" fill="none" stroke="{colour}" stroke-width="{1.5 + extra}" stroke-linecap="round" stroke-linejoin="round"/><circle cx="-1" r="{4.6 + extra / 2}" fill="{colour}"/></g>'
    svg("rally", theme, w, round(h), "Contribution calendar with a shuttlecock landing on the busiest days", b, css)


CAREER = [
    ("Now", "Software Developer", "Silicon Mango"),
    ("July 2026", "Junior Associate", "Pezasys ERP"),
    ("December 2025", "Software Development Intern", "Pezasys ERP"),
]


def career(theme):
    """Roles on a dotted rail that thins out the further back it goes."""
    t = THEMES[theme]
    w, row, rail = 400, 50, 130
    h = row * len(CAREER) - 8
    b, dots = "", ""
    for gy in range(int((h - 16) / 3)):
        for gx in range(2):
            if 1 - gy * 3 / h * 0.85 > (BAYER[gy % 4][gx] + 0.5) / 16:
                dots += f"M{rail - 2.5 + gx * 3} {14 + gy * 3}h2v2h-2z"
    b += f'<path d="{dots}" fill="{t["muted"]}"/>'
    for i, (when, role, where) in enumerate(CAREER):
        y = 11 + i * row
        b += f'<rect x="{rail - 5}" y="{y - 5}" width="10" height="10" rx="2" fill="{t["ink"] if i == 0 else t["page"]}" stroke="{t["ink"]}" stroke-width="1.5"/>'
        b += text(rail - 18, y + 4.5, when, 12, t["muted"], anchor="end") + text(rail + 18, y + 5, role, 14.5, t["ink"], "bold") + text(rail + 18, y + 22, where, 12.5, t["muted"])
    svg("career", theme, w, h, "Experience", b)


def main():
    OUT.mkdir(exist_ok=True)
    only_activity = sys.argv[1:] == ["activity"]
    days = fetch_days() if os.environ.get("GITHUB_TOKEN") else None
    if only_activity and not days:
        sys.exit("GITHUB_TOKEN is not set")
    for theme in THEMES:
        if days:
            stats(theme, days)
            rally(theme, days)
        if only_activity:
            continue
        typing(theme)
        stack(theme)
        career(theme)
        for key in ("linkedin", "gmail"):
            svg(f"icon-{key}", theme, 28, 28, key.capitalize(), logo(key, theme, 0, 0, 28))


if __name__ == "__main__":
    main()
