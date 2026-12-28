"""Draws the SVGs in the profile README. Standard library only.

  python3 scripts/build.py             redraw everything
  python3 scripts/build.py activity    redraw only the contribution numbers and chart

Contributions need GITHUB_TOKEN; without it the existing files are kept.
Type is stored as outlines (glyphs.json) because GitHub blocks web fonts in SVGs.
Panels are 410 wide so that two sit side by side on a desktop and stack on a phone.
Logos come from skill-icons, devicon and lobe-icons (all MIT) and simpleicons.org.
"""
import base64
import json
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
PANEL = 410

# Neutrals are GitHub's own. Glow and sky are sampled from the horizon photo.
THEMES = {
    "dark": dict(ink="#F0F3F6", muted="#9198A1", rule="#3D444D", page="#0D1117", glow="#FF8A3D", sky="#5B8DB8"),
    "light": dict(ink="#1F2328", muted="#59636E", rule="#D1D9E0", page="#FFFFFF", glow="#D9540B", sky="#2F6690"),
}

PHRASES = ["Building. Learning. Shipping.", "Code that survives real users.", "React to PostgreSQL, end to end."]

CAREER = [
    ("Now", "Software Developer", "Silicon Mango"),
    ("July 2026", "Junior Associate", "Pezasys ERP"),
    ("Dec 2025", "Software Development Intern", "Pezasys ERP"),
]

NUMBERS = [("95+", "features", "shipped"), ("60+", "production", "bugs fixed"), ("5", "core ERP", "modules")]

CERTIFICATES = [
    ("Deep Learning", "NPTEL, IIT Ropar"),
    ("Python for Data Science, AI & Development", "IBM"),
    ("Web Development", "Internshala"),
]

MILESTONES = [
    ("Runner-up, Smart India Hackathon 2024", "College round, 30+ teams"),
    ("Finalist, GDG Hackathon", "National level"),
    ("B.Tech, Computer Science (AI & ML)", "DKTE, 2026"),
]

STACK = {
    "stack-web": [
        ("Web and backend", [("React", "react"), ("Angular", "angular"), ("Python", "python"), ("PHP", "php"), ("FastAPI", "fastapi"), ("PostgreSQL", "postgresql")]),
        ("Shipping and security", [("Git", "git"), ("GitHub", "github"), ("Docker", "docker"), ("Cloudinary", "cloudinary"), ("OWASP ZAP", "zap")]),
    ],
    "stack-ml": [
        ("Machine learning", [("TensorFlow", "tensorflow"), ("Keras", "keras"), ("scikit-learn", "scikitlearn"), ("Pandas", "pandas"), ("NumPy", "numpy"), ("Matplotlib", "matplotlib")]),
        ("AI tools and design", [("Claude", "claude"), ("Antigravity", "antigravity"), ("Figma", "figma"), ("Photoshop", "photoshop")]),
    ],
}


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


def svg(name, w, h, title, body, css=""):
    style = f"<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.caret{{display:none}}}}</style>" if css else ""
    title = title.replace("&", "&amp;")
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{title}</title>{style}{body}</svg>\n"
    )


def logo(key, theme, x, y, size):
    box, inner = LOGOS[key][theme]
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="{box}" fill="none">{inner}</svg>'


def typing(x0, y, size, fill, caret):
    """Types each phrase in turn. With reduced motion only the first one shows."""
    key, slot = 0.055, 4.2
    total = slot * len(PHRASES)
    cw = width("a", size, "mono")
    css = (
        f".g{{opacity:0;animation:g {total}s step-end infinite both}}.g0{{opacity:1}}@keyframes g{{0%{{opacity:1}}{100 / len(PHRASES) - 2:.2f}%,100%{{opacity:0}}}}"
        f".k{{animation:k {total}s step-end infinite both}}@keyframes k{{0%{{opacity:0}}.01%{{opacity:1}}50%,100%{{opacity:0}}}}"
    )
    b = ""
    for i, s in enumerate(PHRASES):
        run = len(s) * key / total * 100
        start = i * slot - total * (i > 0)
        css += f".c{i}{{animation:c{i} {total}s infinite both}}@keyframes c{i}{{0%{{transform:none;animation-timing-function:steps({len(s)})}}{run:.2f}%,100%{{transform:translateX({cw * len(s):.1f}px)}}}}"
        chars = "".join(f'<g class="k" style="animation-delay:{start + j * key:.3f}s">{text(x0 + j * cw, y, c, size, fill, "mono")}</g>' for j, c in enumerate(s) if c != " ")
        b += (
            f'<g class="g g{i}" style="animation-delay:{start:.2f}s">{chars}'
            f'<rect class="caret c{i}" style="animation-delay:{start:.2f}s" x="{x0 + 3:.1f}" y="{y - size * 0.82:.1f}" width="{size * 0.5:.1f}" height="{size:.1f}" fill="{caret}"/></g>'
        )
    return b, css


def hero():
    """The whole photo, uncropped, with the name on the dark cloud below the horizon."""
    photo = base64.b64encode((HERE / "horizon.jpg").read_bytes()).decode()
    line, css = typing(62, 638, 27, "#D5DBE1", "#FF8A3D")
    b = f'<clipPath id="r"><rect width="1200" height="675" rx="14"/></clipPath><g clip-path="url(#r)"><image width="1200" height="675" href="data:image/jpeg;base64,{photo}"/></g>'
    b += text(56, 528, "Sai Mahajan", 118, "#FFFFFF", "serif") + text(62, 594, "Software Developer at Silicon Mango", 32, "#F0F3F6") + line
    svg("hero", 1200, 675, "Sai Mahajan, Software Developer at Silicon Mango", b, css)


def horizon(theme):
    """Section divider: the photo's horizon as a hairline."""
    t = THEMES[theme]
    b = (
        f'<linearGradient id="h"><stop offset="0" stop-color="{t["rule"]}"/><stop offset=".45" stop-color="{t["sky"]}"/>'
        f'<stop offset=".85" stop-color="{t["glow"]}"/><stop offset="1" stop-color="#FFC24B"/></linearGradient><rect y="5" width="840" height="2" rx="1" fill="url(#h)"/>'
    )
    svg(f"horizon-{theme}", 840, 12, "", b)


def career(theme):
    t, row, rail = THEMES[theme], 58, 98
    b = f'<path d="M{rail} 14V{14 + row * (len(CAREER) - 1)}" stroke="{t["rule"]}" stroke-width="1.5"/>'
    for i, (when, role, where) in enumerate(CAREER):
        y = 14 + i * row
        b += f'<circle cx="{rail}" cy="{y}" r="5.5" fill="{t["glow"] if i == 0 else t["page"]}" stroke="{t["glow"] if i == 0 else t["muted"]}" stroke-width="1.8"/>'
        b += text(rail - 20, y + 5, when, 14, t["muted"], anchor="end") + text(rail + 22, y + 5.5, role, 17, t["ink"], "bold") + text(rail + 22, y + 26, where, 14.5, t["muted"])
    svg(f"career-{theme}", PANEL, 164, "Experience", b)


def numbers(theme):
    t, b = THEMES[theme], ""
    for i, (n, top, bottom) in enumerate(NUMBERS):
        x = 14 + i * 136
        b += text(x, 72, n, 78, t["glow"] if i == 0 else t["ink"], "serif") + text(x + 2, 104, top, 15, t["muted"]) + text(x + 2, 124, bottom, 15, t["muted"])
    svg(f"numbers-{theme}", PANEL, 164, "At Pezasys ERP: " + ", ".join(" ".join(n) for n in NUMBERS), b)


def ledger(name, theme, heading, rows):
    t = THEMES[theme]
    b = text(2, 24, heading, 26, t["ink"], "serif")
    for i, (what, who) in enumerate(rows):
        y = 62 + i * 54
        b += f'<path d="M2 {y - 22}H{PANEL - 14}" stroke="{t["rule"]}"/>' + text(2, y, what, 15.5, t["ink"], "bold") + text(2, y + 20, who, 14, t["muted"])
    svg(f"{name}-{theme}", PANEL, 196, heading, b)


def stack(name, theme, groups):
    t, col, size, b = THEMES[theme], 67, 32, ""
    for g, (label, items) in enumerate(groups):
        y = g * 112
        b += text(2, y + 16, label, 15, t["ink"], "bold")
        for i, (tool, key) in enumerate(items):
            x = (i + 0.5) * col
            b += logo(key, theme, x - size / 2, y + 32, size) + text(x, y + 82, tool, 11.5, t["muted"], anchor="middle")
    svg(f"{name}-{theme}", PANEL, 200, "Tech stack", b)


def fetch_days():
    parts = " ".join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{contributionCalendar{{weeks{{contributionDays{{date contributionCount}}}}}}}}'
        for y in range(SINCE, date.today().year + 1)
    )
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": f'{{user(login:"{USER}"){{{parts}}}}}'}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        years = json.load(r)["data"]["user"].values()
    days = {d["date"]: d["contributionCount"] for y in years for k in y["contributionCalendar"]["weeks"] for d in k["contributionDays"]}
    return sorted((d, n) for d, n in days.items() if d <= date.today().isoformat())


def totals(theme, days):
    t = THEMES[theme]
    run = best = 0
    for _, n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    cells = [(sum(n for _, n in days), "contributions", f"since {SINCE}"), (sum(n > 0 for _, n in days), "active", "days"), (best, "days, longest", "streak")]
    b = ""
    for i, (n, top, bottom) in enumerate(cells):
        x = 2 + i * 140
        b += text(x, 62, str(n), 66, t["ink"], "serif") + text(x + 2, 92, top, 15, t["muted"]) + text(x + 2, 112, bottom, 15, t["muted"])
    svg(f"totals-{theme}", PANEL, 150, ", ".join(f"{n} {a} {c}" for n, a, c in cells), b)


def weeks(theme, days):
    """Half a year of weekly totals, lit from the baseline up like the photo."""
    t, base, top = THEMES[theme], 118, 14
    days = days[-7 * 26:]
    sums = [(days[i][0], sum(n for _, n in days[i:i + 7])) for i in range(0, len(days), 7)]
    peak, step = max(max(n for _, n in sums), 1), PANEL / len(sums)
    b = f'<linearGradient id="w" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="{base}" y2="{top}"><stop stop-color="{t["glow"]}"/><stop offset="1" stop-color="{t["sky"]}"/></linearGradient>'
    month, last = None, -99
    for i, (day, n) in enumerate(sums):
        x, h = i * step, max(2, n / peak * (base - top))
        b += f'<rect class="v" style="animation-delay:{i * 0.03:.2f}s" x="{x:.1f}" y="{base - h:.1f}" width="{step - 4:.1f}" height="{h:.1f}" rx="1.5" fill="{"url(#w)" if n else t["rule"]}"/>'
        mo = date.fromisoformat(day).strftime("%b")
        if mo != month and x - last > 38 and x < PANEL - 24:
            b += text(x, base + 20, mo, 12, t["muted"])
            last = x
        month = mo
    css = f".v{{transform-origin:0 {base}px;animation:v .8s cubic-bezier(.2,.7,.2,1) both}}@keyframes v{{from{{transform:scaleY(0)}}}}"
    svg(f"weeks-{theme}", PANEL, 150, "Contributions per week, last six months", b, css)


def main():
    OUT.mkdir(exist_ok=True)
    only_activity = sys.argv[1:] == ["activity"]
    days = fetch_days() if os.environ.get("GITHUB_TOKEN") else None
    if only_activity and not days:
        sys.exit("GITHUB_TOKEN is not set")
    for theme in THEMES:
        if days:
            totals(theme, days)
            weeks(theme, days)
        if only_activity:
            continue
        horizon(theme)
        career(theme)
        numbers(theme)
        ledger("certificates", theme, "Certifications", CERTIFICATES)
        ledger("milestones", theme, "Milestones", MILESTONES)
        for name, groups in STACK.items():
            stack(name, theme, groups)
        for key in ("linkedin", "gmail"):
            svg(f"icon-{key}-{theme}", 28, 28, key.capitalize(), logo(key, theme, 0, 0, 28))
    if not only_activity:
        hero()


if __name__ == "__main__":
    main()
