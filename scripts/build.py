#!/usr/bin/env python3
"""Draws the profile images in assets/ from profile.json and live GitHub data.

Runs in GitHub Actions. The account is detected from the repository owner, so
nothing here changes when the username does. Standard library only.
"""
import json
import os
import re
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ICONS = ROOT / "scripts" / "icons.json"
FONTS = json.loads((ROOT / "scripts" / "fonts.json").read_text())
CONFIG = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))

# Colors: change these to restyle everything.
PETROL, RAISED, LINE = "#0E3B3A", "#154B49", "#2C6562"
CREAM, SAGE, MARIGOLD = "#FFF6E0", "#A9CBC2", "#FFB52E"


def width(text, font, size):
    return sum(FONTS[font]["widths"].get(c, 0.65) for c in text) * size


def text(x, y, value, size, color=CREAM, font="body", anchor="start"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" class="{font}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}">{escape(value)}</text>')


def svg(w, h, body, css="", radius=20):
    faces = "".join(f"@font-face{{font-family:{n};src:url(data:font/woff2;base64,{f['woff2']})}}"
                    f".{n}{{font-family:{n},'Segoe UI',Helvetica,Arial,sans-serif}}"
                    for n, f in FONTS.items() if f'class="{n}"' in body)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h:.0f}" viewBox="0 0 {w} {h:.0f}" fill="none">'
            f'<style>{faces}{css}</style><rect width="{w}" height="{h:.0f}" rx="{radius}" fill="{PETROL}"/>{body}</svg>\n')


# ------------------------------------------------------------------ hero

def graph(x, y, scale):
    """An agent loop: plan, call tools and the model, go round again, then answer."""
    plan, tools, model, answer = CONFIG["graph"]
    edges = ["M70 130C70 60 110 40 160 40", "M200 40C270 40 290 75 290 110",
             "M290 150C290 220 230 225 180 225C110 225 70 200 70 170", "M310 130H385"]
    out = "".join(f'<path d="{d}" stroke="{LINE}" stroke-width="3"/>'
                  f'<path d="{d}" pathLength="100" class="pulse p{i}" stroke="{MARIGOLD}" stroke-width="4" stroke-linecap="round"/>'
                  for i, d in enumerate(edges))
    for cx, cy, name, dx, dy, anchor in ((70, 150, plan, 34, 7, "start"), (180, 40, tools, 0, -34, "middle"),
                                         (290, 130, model, -34, 7, "end"), (408, 130, answer, 0, 52, "middle")):
        last = name == answer
        out += (f'<circle cx="{cx}" cy="{cy}" r="22" fill="{MARIGOLD if last else RAISED}" stroke="{MARIGOLD if last else SAGE}" stroke-width="3"/>'
                + text(cx + dx, cy + dy, name, 20, CREAM, "body", anchor))
    return f'<g transform="translate({x} {y}) scale({scale})">{out}</g>'


PULSE = (".pulse{stroke-dasharray:14 200;stroke-dashoffset:15;animation:run 6s linear infinite}"
         ".p1{animation-delay:1.2s}.p2{animation-delay:2.4s}.p3{animation-delay:4.2s}"
         "@keyframes run{0%{stroke-dashoffset:15}22%,100%{stroke-dashoffset:-101}}"
         "@media (prefers-reduced-motion:reduce){.pulse{animation:none}}")


def hero(phone):
    name, title, lines = CONFIG["name"], CONFIG["title"], CONFIG["line"]
    if phone:
        size = min(76, 384 / width(name, "display", 1))
        body = text(28, 104, name, round(size), CREAM, "display") + text(30, 150, title, 26, MARIGOLD)
        body += "".join(text(30, 192 + i * 30, line, 22, SAGE) for i, line in enumerate(lines))
        return svg(440, 530, body + graph(4, 270, 0.92), PULSE)
    size = min(92, 420 / width(name, "display", 1))
    body = text(44, 142, name, round(size), CREAM, "display") + text(48, 194, title, 28, MARIGOLD)
    body += "".join(text(48, 236 + i * 29, line, 21, SAGE) for i, line in enumerate(lines))
    return svg(960, 320, body + graph(500, 38, 0.95), PULSE)


# ----------------------------------------------------------------- stack

SLUGS = {"c++": "cplusplus", "c#": "csharp", "tailwind": "tailwindcss", "scikit-learn": "scikitlearn"}


def icon(name, cache):
    """The tool's Simple Icons logo, or None if it has none. New ones are downloaded once."""
    slug = SLUGS.get(name.lower()) or re.sub(r"[^a-z0-9]", "", name.lower().replace(".", "dot"))
    if slug not in cache:
        try:
            url = f"https://cdn.jsdelivr.net/npm/simple-icons@16/icons/{slug}.svg"
            with urllib.request.urlopen(url, timeout=20) as reply:
                cache[slug] = re.search(r'<path d="([^"]+)"', reply.read().decode()).group(1)
        except urllib.error.URLError:
            print(f"no logo for {name}; showing its name only")
            return None
    return cache[slug]


def stack(phone, cache):
    w, pad, left, size, row = (440, 28, 28, 22, 42) if phone else (960, 48, 180, 21, 42)
    body, y = "", 54 if phone else 60
    for n, (group, tools) in enumerate(CONFIG["stack"].items()):
        if n:
            body += f'<path d="M{pad} {y - 40}H{w - pad}" stroke="{LINE}"/>'
        body += text(pad, y, group, size, MARIGOLD)
        y += row if phone else 0
        x = left
        for tool in tools:
            path = icon(tool, cache)
            need = width(tool, "body", size) + (31 if path else 0)
            if x > left and x + need > w - pad:
                x, y = left, y + row
            if path:
                body += f'<path transform="translate({x:.1f} {y - 18}) scale(.92)" d="{path}" fill="{SAGE}"/>'
            body += text(x + (31 if path else 0), y, tool, size)
            x += need + 30
        y += 70
    return svg(w, y - 38, body)


# -------------------------------------------------------------- activity

QUERY = """query($login:String!,$prs:String!){prs:search(query:$prs,type:ISSUE){issueCount} user(login:$login){
  repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount}
  contributionsCollection{totalCommitContributions
    contributionCalendar{totalContributions weeks{contributionDays{contributionCount}}}}}}"""


def github():
    login, token = os.environ.get("GITHUB_REPOSITORY_OWNER"), os.environ.get("GITHUB_TOKEN")
    if not (login and token):
        return None
    request = urllib.request.Request("https://api.github.com/graphql",
                                     json.dumps({"query": QUERY, "variables": {"login": login, "prs": f"author:{login} is:pr is:public"}}).encode(),
                                     {"Authorization": f"bearer {token}", "User-Agent": "profile"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        result = json.load(reply)
    if result.get("errors"):
        raise SystemExit(f"GitHub returned errors: {result['errors']}")
    return {**result["data"]["user"], "prs": result["data"]["prs"]["issueCount"]}


def activity(phone, user):
    """A year of contributions as a signal: one bar per week, mirrored around a centre line."""
    w, pad = (440, 28) if phone else (960, 48)
    if user is None:
        return svg(w, 120, text(w / 2, 67, "Appears after the first build", 21, SAGE, "body", "middle"))
    year = user["contributionsCollection"]
    calendar = year["contributionCalendar"]
    weeks = [sum(d["contributionCount"] for d in week["contributionDays"]) for week in calendar["weeks"]]
    weeks = weeks[-26:] if phone else weeks[-53:]
    peak, step, mid = max(weeks + [1]), (w - 2 * pad) / len(weeks), 108
    body = ""
    for i, count in enumerate(weeks):
        half = 3 + 65 * (count / peak) ** 0.6 if count else 2
        color = MARIGOLD if count == peak else SAGE if count else LINE
        body += f'<rect x="{pad + i * step + step * .2:.1f}" y="{mid - half:.1f}" width="{step * .6:.1f}" height="{2 * half:.1f}" rx="{min(step * .3, half):.1f}" fill="{color}"/>'
    stats = [(calendar["totalContributions"], "contributions, past year"), (year["totalCommitContributions"], "commits, past year"),
             (user["prs"], "pull requests"), (user["repositories"]["totalCount"], "public repositories")]
    stats = [s for s in stats if s[0]]
    y = 238
    for i, (value, label) in enumerate(stats):
        if phone:
            body += text(pad + 86, y + i * 44, f"{value:,}", 25, CREAM, "display", "end") + text(pad + 102, y + i * 44, label, 22, SAGE)
        else:
            x = pad + i * (w - 2 * pad) / len(stats)
            body += text(x, y, f"{value:,}", 34, CREAM, "display") + text(x, y + 32, label, 18, SAGE)
    return svg(w, y + 44 * len(stats) - 16 if phone else 304, body)


def button(label):
    w = round(width(label, "body", 18) + 48)
    return svg(w, 44, text(w / 2, 28, label, 18, MARIGOLD, "body", "middle"), "", 12)


def main():
    cache = json.loads(ICONS.read_text())
    user = github()
    files = {f"button-{key}.svg": button(label) for key, label in CONFIG["buttons"].items()}
    for suffix, phone in (("", False), ("-phone", True)):
        files[f"hero{suffix}.svg"] = hero(phone)
        files[f"stack{suffix}.svg"] = stack(phone, cache)
        files[f"activity{suffix}.svg"] = activity(phone, user)
    ASSETS.mkdir(exist_ok=True)
    for name, content in files.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
    ICONS.write_text(json.dumps(cache, indent=1, sort_keys=True) + "\n")
    print(f"drew {len(files)} images" + ("" if user else " (no GitHub data: activity left empty)"))


if __name__ == "__main__":
    main()
