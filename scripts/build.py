"""Draws the SVGs in the profile README. Standard library only.

  python3 scripts/build.py             redraw everything
  python3 scripts/build.py activity    redraw only the stats and language charts

Stats need GITHUB_TOKEN; without it the existing stats files are kept.
Type is stored as outlines (glyphs.json) because GitHub blocks web fonts in SVGs.
Logos come from skill-icons, devicon and lobe-icons (all MIT) and simpleicons.org.
The dithered pictures come from art.py.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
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

PHRASES = ["Building. Learning. Shipping.", "Code that survives real users.", "React to PostgreSQL, end to end."]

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
    years = api("graphql", {"query": f'{{user(login:"{USER}"){{{parts}}}}}'})["data"]["user"].values()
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


# --- languages ---

LANGUAGES = {  # extension -> language; notebooks are left out because their saved output dwarfs the code
    "ts": "TypeScript", "tsx": "TypeScript", "js": "JavaScript", "jsx": "JavaScript", "mjs": "JavaScript", "py": "Python",
    "java": "Java", "html": "HTML", "css": "CSS", "c": "C", "h": "C", "cpp": "C++", "php": "PHP", "sql": "SQL", "go": "Go", "rs": "Rust", "kt": "Kotlin", "dart": "Dart",
}
# GitHub's own language colours, nudged where one would vanish into the page.
COLOURS = {
    "TypeScript": "#3178C6", "JavaScript": "#E3C62F", "Python": "#4B8BBE", "Java": "#C27A2C", "HTML": "#E34C26", "CSS": "#8A5CC7",
    "C": "#8B949E", "C++": "#F34B7D", "PHP": "#7A86B8", "SQL": "#E38C00", "Go": "#00ADD8", "Rust": "#C08A6A", "Kotlin": "#A97BFF", "Dart": "#00B4AB",
}
# Installed packages, copied libraries and generated files: not code written for the repo.
SKIP = re.compile(r"(^|/)(venv|\.venv|env|node_modules|vendor|site-packages|dist|build|\.local|attached_assets|maps|jupyter)/|\.min\.|/components/ui/")


def api(path, body=None):
    req = urllib.request.Request(
        "https://api.github.com/" + path,
        json.dumps(body).encode() if body else None,
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_languages():
    """Bytes of code per language for every public repo that is not a fork: [(created, {language: bytes})]."""
    repos = [r for r in api(f"users/{USER}/repos?per_page=100") if not r["fork"] and r["name"] != USER and not r["private"]]

    def measure(repo):
        try:
            tree = api(f"repos/{USER}/{repo['name']}/git/trees/{repo['default_branch']}?recursive=1")["tree"]
        except urllib.error.HTTPError as e:
            if e.code in (404, 409):  # an empty repo has no tree
                return repo["created_at"][:10], {}
            raise
        found = {}
        for f in tree:
            lang = LANGUAGES.get(f["path"].rsplit(".", 1)[-1].lower())
            if f["type"] == "blob" and lang and f["size"] and not SKIP.search(f["path"]):
                found[lang] = found.get(lang, 0) + f["size"]
        return repo["created_at"][:10], found

    with ThreadPoolExecutor(8) as pool:
        return sorted((r for r in pool.map(measure, repos) if r[1]), key=lambda r: r[0])


def slug(lang):
    return lang.lower().replace("+", "p").replace("#", "sharp")


def language_rows(repos):
    total = {}
    for _, found in repos:
        for lang, n in found.items():
            total[lang] = total.get(lang, 0) + n
    everything = sum(total.values())
    return [(lang, n / everything, sum(lang in f for _, f in repos)) for lang, n in sorted(total.items(), key=lambda kv: -kv[1])]


def percent(share):
    return f"{share * 100:.0f}%" if share >= 0.01 else "under 1%"


def language_bar(theme, i, lang, share, count, widest):
    """One row of the chart. Each is its own image so that each can be its own link."""
    t = THEMES[theme]
    w, h, x0, full = 432, 26, 92, 200
    cells = max(1, round(share / widest * full / 4))
    dots = ""
    for gx in range(cells):
        for gy in range(3):
            # Solid at the root, breaking up into dots towards the tip.
            if gx < cells * 0.55 or (BAYER[gy][gx % 4] + 0.5) / 16 > (gx / cells - 0.55) / 0.45 * 0.75:
                dots += f"M{x0 + gx * 4} {7 + gy * 4}h3.2v3.2h-3.2z"
    css = f".b{{transform-origin:{x0}px 0;animation:b .9s cubic-bezier(.2,.7,.2,1) {i * 0.08:.2f}s both}}@keyframes b{{from{{transform:scaleX(0)}}}}"
    b = text(x0 - 12, 17.5, lang, 13, t["ink"], "bold", "end") + f'<path class="b" fill="{COLOURS[lang]}" d="{dots}"/>'
    b += text(x0 + full + 60, 17.5, percent(share), 13, t["ink"], anchor="end") + text(w, 17.5, f"{count} repo{'s' * (count != 1)}", 12, t["muted"], anchor="end")
    svg(f"lang-{slug(lang)}", theme, w, h, f"{lang}: {percent(share)} of my code, in {count} repos", b, css)


def language_timeline(theme, repos, order):
    """A dot for each repo a language appears in, placed by start date and sized by code."""
    t = THEMES[theme]
    w, row, x0, top = 432, 27, 92, 8
    first, last = date(SINCE, 1, 1).toordinal(), date.today().toordinal()
    px = lambda d: x0 + 10 + (d - first) / (last - first) * (w - x0 - 26)
    h = top + row * len(order) + 22
    b = ""
    for y in range(SINCE, date.today().year + 1):
        x = px(date(y, 1, 1).toordinal())
        b += f'<path d="M{x:.1f} {top}V{h - 20}" stroke="{t["rule"]}" stroke-dasharray="2 3"/>' + text(x, h - 5, str(y), 11, t["muted"])
    for i, lang in enumerate(order):
        cy = top + row * (i + 0.5)
        used = [(px(date.fromisoformat(d).toordinal()), f[lang]) for d, f in repos if lang in f]
        b += text(x0 - 12, cy + 4.5, lang, 13, t["ink"], "bold", "end")
        b += f'<path d="M{used[0][0]:.1f} {cy}H{used[-1][0]:.1f}" stroke="{COLOURS[lang]}" stroke-width="1.5" opacity=".5"/>'
        for x, n in used:
            r = max(2.6, min(10, (n / 2200) ** 0.5))
            b += f'<circle class="o" style="animation-delay:{(x - x0) / (w - x0) * 1.4:.2f}s" cx="{x:.1f}" cy="{cy}" r="{r:.1f}" fill="{COLOURS[lang]}" stroke="{t["page"]}"/>'
    css = ".o{transform-box:fill-box;transform-origin:center;animation:o .5s cubic-bezier(.2,.7,.2,1) both}@keyframes o{from{transform:scale(0)}}"
    svg("timeline", theme, w, h, "Languages over time", b, css)


def languages(repos):
    rows = language_rows(repos)
    for old in OUT.glob("lang-*.svg"):
        old.unlink()
    for theme in THEMES:
        for i, (lang, share, count) in enumerate(rows):
            language_bar(theme, i, lang, share, count, rows[0][1])
        language_timeline(theme, repos, [r[0] for r in rows])
    links = []
    for lang, share, count in rows:
        url = f"https://github.com/{USER}?tab=repositories&amp;type=source&amp;language={urllib.parse.quote(lang.lower())}"
        n = slug(lang)
        links.append(
            f'  <a href="{url}"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/lang-{n}-dark.svg">'
            f'<img src="assets/lang-{n}-light.svg" alt="{lang}: {percent(share)} of my code, in {count} repo{"s" * (count != 1)}"></picture></a>'
        )
    readme = HERE.parent / "README.md"
    before, rest = readme.read_text().split("<!-- languages:start -->")
    after = rest.split("<!-- languages:end -->")[1]
    readme.write_text(before + '<!-- languages:start -->\n<p align="center">\n' + "<br>\n".join(links) + "\n</p>\n<!-- languages:end -->" + after)


# --- experience ---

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
    if days:
        languages(fetch_languages())
    for theme in THEMES:
        if days:
            stats(theme, days)
        if only_activity:
            continue
        typing(theme)
        stack(theme)
        career(theme)
        for key in ("linkedin", "gmail"):
            svg(f"icon-{key}", theme, 28, 28, key.capitalize(), logo(key, theme, 0, 0, 28))


if __name__ == "__main__":
    main()
