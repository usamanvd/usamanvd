"""Render the GitHub profile cards, or refresh their public contribution data."""
from argparse import ArgumentParser
from base64 import b64encode
from calendar import month_abbr
from collections import Counter
from datetime import date, timedelta
from functools import cache
from html import escape
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data/contributions.json"
FONT = ROOT / "assets/Manrope.ttf"
PROFILE = "usamanvd"
WIDTH = 920
INK = "#eaf2ff"
MUTED = "#9db0c9"
ACCENT = "#73e6ce"
LINE = "#304259"
HEAT = ("#243449", "#245752", "#288b7e", "#41bda7", "#83f1d5")

PROJECTS = (
    ("medidistro", "MediDistro 2.0", "WINDOWS BUSINESS SOFTWARE",
     ("Pharmacy operations across a Main PC and connected workstations.",
      "Sales, purchasing, batch inventory, accounting and reports."),
     "TypeScript  /  C#  /  SQL Server"),
    ("weather", "Weather 2.0", "NATIVE ANDROID APP",
     ("A small weather app with animated skies, radar, forecasts and widgets.",),
     "Java  /  Android SDK"),
    ("viperfall", "Viperfall", "ANDROID GAME",
     ("Helicopter combat for Android, built with Godot 4.",),
     "Godot 4  /  GDScript"),
    ("motopulse", "MotoPulse", "FLUTTER MOBILE APP",
     ("Fuel economy, maintenance reminders and an expense ledger for riders.",),
     "Flutter  /  Dart"),
)
TILES = (
    ("demo", "Request a demo", "MediDistro 2.0", '<path d="M7 4h10M7 20h10M9 4v5l-4 7a2.5 2.5 0 0 0 2 4h10a2.5 2.5 0 0 0 2-4l-4-7V4M8 14h8"/>'),
    ("activity-link", "GitHub activity", "Contribution history", '<path d="M3 17h3l3-7 4 9 3-13 3 8h2"/>'),
    ("contact", "Get in touch", "Projects and collaborations", '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 7 8 6 8-6"/>'),
)


class ContributionCalendar(HTMLParser):
    """Read counts and dates shown in GitHub's public calendar."""

    def __init__(self):
        super().__init__()
        self.cells = {}
        self.label = {}
        self.current = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "td" and attrs.get("data-date") and "ContributionCalendar-day" in attrs.get("class", ""):
            self.cells[attrs["id"]] = date.fromisoformat(attrs["data-date"])
        if tag == "tool-tip" and attrs.get("for") in self.cells:
            self.current = attrs["for"]
            self.label[self.current] = ""

    def handle_data(self, data):
        if self.current is not None:
            self.label[self.current] += data

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.current = None

    def counts(self):
        result = {}
        for id_, day in self.cells.items():
            label = self.label.get(id_, "").strip()
            if label.startswith("No contributions"):
                count = 0
            else:
                match = re.match(r"([\d,]+) contributions?\b", label)
                if not match:
                    raise ValueError(f"GitHub omitted the contribution count for {day}")
                count = int(match[1].replace(",", ""))
            result[day] = count
        return validate_days(result)


def validate_days(days):
    dates = sorted(days)
    if not 365 <= len(dates) <= 371 or any(
        right - left != timedelta(days=1) for left, right in zip(dates, dates[1:])
    ) or any(type(count) is not int or count < 0 for count in days.values()):
        raise ValueError("Expected a complete GitHub contribution calendar with nonnegative counts")
    return days


def refresh_data():
    request = Request(
        f"https://github.com/users/{PROFILE}/contributions",
        headers={"User-Agent": f"{PROFILE} profile-card generator", "Accept-Language": "en-US"},
    )
    with urlopen(request, timeout=25) as response:
        contents = response.read(2_000_001)
    if len(contents) > 2_000_000:
        raise ValueError("GitHub returned an unexpectedly large calendar")
    parser = ContributionCalendar()
    parser.feed(contents.decode("utf-8"))
    days = parser.counts()
    DATA.parent.mkdir(parents=True, exist_ok=True)
    temporary = DATA.with_suffix(".json.tmp")
    temporary.write_text(json.dumps({
        "source": f"https://github.com/{PROFILE}",
        "days": {day.isoformat(): days[day] for day in sorted(days)},
    }, indent=2) + "\n", encoding="utf-8")
    temporary.replace(DATA)


@cache
def subset(glyphs):
    with TemporaryDirectory() as directory:
        result = Path(directory) / "profile.woff"
        subprocess.run([
            sys.executable, "-m", "fontTools.subset", str(FONT),
            f"--output-file={result}", "--flavor=woff",
            "--layout-features=kern,liga,tnum", f"--text={glyphs}",
        ], check=True)
        return b64encode(result.read_bytes()).decode("ascii")


def text(x, y, content, size, fill=INK, weight=600, anchor="start", tracking=0):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" letter-spacing="{tracking}">{escape(str(content))}</text>')


def rectangle(x, y, w, h, fill, radius=0, stroke="none"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>'


def card_markup(width, height, title, description, body, delay=0, animated=True, hero=False):
    parsed = ElementTree.fromstring(f"<g>{body}</g>")
    glyphs = "".join(sorted(set("".join(parsed.itertext()))))
    font = subset(glyphs)
    motion = f"""
.reveal {{ animation: reveal .58s cubic-bezier(.2,.7,.26,1) {delay}ms backwards }}
.bars {{ transform-box:fill-box; transform-origin:center bottom; animation: grow .76s ease {delay + 120}ms backwards }}
@keyframes reveal {{ from {{ opacity:.45; transform:translateY(7px) }} to {{ opacity:1; transform:translateY(0) }} }}
@keyframes grow {{ from {{ transform:scaleY(.05) }} to {{ transform:scaleY(1) }} }}
@media (prefers-reduced-motion: reduce) {{
  .reveal, .bars {{ animation:none }}
  .motion-only {{ display:none }}
}}""" if animated else ""
    pulse = ""
    if hero and animated:
        pulse = ('<circle class="motion-only" cx="753" cy="131" r="3" fill="#a4f6e6" opacity="0">'
                 '<animate attributeName="r" values="3;17" dur="1.04s" begin=".2s"/>'
                 '<animate attributeName="opacity" values="0;.48;0" dur="1.04s" begin=".2s"/>'
                 '</circle>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">
<title id="title">{escape(title)}</title>
<desc id="description">{escape(description)}</desc>
<style>
@font-face {{ font-family:Profile; src:url(data:font/woff;base64,{font}) format("woff"); font-weight:200 800 }}
text {{ font-family:Profile,"Segoe UI",system-ui,sans-serif; font-variant-numeric:tabular-nums }}{motion}
</style>
<defs>
<linearGradient id="surface" x2="100%" y2="100%"><stop stop-color="#162741"/><stop offset="1" stop-color="#0d192b"/></linearGradient>
<linearGradient id="accent" x1="0" y1="1" x2="0" y2="0"><stop stop-color="#318e86"/><stop offset="1" stop-color="#90f0d9"/></linearGradient>
<pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#56718d" opacity=".27"/></pattern>
</defs>
{rectangle(.5, .5, width - 1, height - 1, "url(#surface)", 22, LINE)}
<g class="reveal">{body}</g>
{pulse}
</svg>
'''


def hero():
    diagram = """
<path d="M753 131 815 96m-62 35 62 35m-62-35h105" fill="none" stroke="#4b847f" stroke-width="1.5"/>
<circle cx="753" cy="131" r="34" fill="none" stroke="#365873"/>
<circle cx="753" cy="131" r="51" fill="none" stroke="#31475e" stroke-dasharray="2 6"/>
<rect x="739" y="120" width="28" height="22" rx="5" fill="#173d47" stroke="#73e6ce" stroke-width="1.5"/>
<path d="M745 127h16m-16 7h8" stroke="#73e6ce" stroke-width="1.5" stroke-linecap="round"/>
<g fill="#1a394a" stroke="#5aced0"><rect x="806" y="87" width="18" height="18" rx="4"/>
<rect x="806" y="157" width="18" height="18" rx="4"/><circle cx="858" cy="131" r="5"/></g>
"""
    body = rectangle(655, 15, 247, 206, "url(#dots)", 14)
    body += rectangle(43, 39, 28, 3, ACCENT, 1.5)
    body += text(43, 68, "FULL-STACK DEVELOPER", 15, ACCENT, 800, tracking=2.3)
    body += text(39, 139, "Usama Bin Naveed", 69, weight=800, tracking=-3.4)
    body += text(43, 185, "I build desktop systems and mobile apps.", 26, MUTED)
    return body + diagram


def tile(title, detail, icon):
    return ('<g transform="translate(22 19) scale(1.12)" fill="none" stroke="#73e6ce" '
            f'stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">{icon}</g>'
            '<path d="M258 21h15v15m0-15-15 15" fill="none" stroke="#8db2c2" '
            'stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>'
            + text(22, 75, title, 25, weight=800, tracking=-.6)
            + text(22, 102, detail, 16, MUTED))


ICONS = (
    '<rect x="4" y="5" width="32" height="23" rx="3"/><path d="M13 35h14m-7-7v7m-10-19h5l3-4 4 8 3-4h6"/>',
    '<path d="M24 28H11a6 6 0 0 1-1-12 8 8 0 0 1 15-1 7 7 0 0 1-1 13z"/><path d="M22 5v4m10 5h4m-6-6 3-3"/>',
    '<path d="M6 22h14l5-6h7l4 4v4H22l-4 6H8m12-21v7m-11-7h22M3 28l3-6 4-3"/>',
    '<path d="m15 9 7 11h-8l7 11 9-14h-8l4-8z"/><circle cx="20" cy="20" r="16"/>',
)


def project(category, title, lines, stack, index):
    y = 123 if len(lines) == 1 else 154
    body = rectangle(0.8, 22, 3, y - 44, ACCENT if index == 0 else "#5787a3", 1.5)
    body += text(30, 28, category, 13, ACCENT, 800, tracking=1.7)
    body += text(29, 63, title, 34, weight=800, tracking=-1)
    for row, line in enumerate(lines):
        body += text(30, 91 + row * 23, line, 19, MUTED)
    body += text(890, y - 20, stack, 17, MUTED, anchor="end", weight=750)
    body += rectangle(841, 19, 48, 48, "#1a354a", 13, "#3d6171")
    body += (f'<g transform="translate(847 25) scale(.9)" stroke="{ACCENT}" fill="none" '
             f'stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round">{ICONS[index]}</g>')
    return body, y


def month_start(end, months_ago):
    year, month = divmod(end.year * 12 + end.month - 1 - months_ago, 12)
    return date(year, month + 1, 1)


def activity_card(days):
    end = max(days)
    months = [month_start(end, i) for i in range(11, -1, -1)]
    shown = {day: count for day, count in days.items() if day >= months[0]}
    counts = Counter()
    for day, count in shown.items():
        counts[day.replace(day=1)] += count
    peak = max(shown, key=lambda d: (shown[d], d))
    pointer = end if days[end] else end - timedelta(days=1)
    streak = 0
    while days.get(pointer, 0):
        streak += 1
        pointer -= timedelta(days=1)
    stats = (
        ("TOTAL CONTRIBUTIONS", f"{sum(shown.values()):,}", f"{min(shown):%d %b %Y} to {end:%d %b %Y}"),
        ("CURRENT STREAK", f"{streak} {'day' if streak == 1 else 'days'}", ""),
        ("ACTIVE DAYS", f"{sum(count > 0 for count in shown.values())}", ""),
        ("BUSIEST DAY", f"{shown[peak]:,}" if shown[peak] else "None", f"{peak:%d %b %Y}" if shown[peak] else ""),
    )
    body = text(30, 41, "Contributions by month", 30, weight=800, tracking=-.7)
    for i, (label, value, note) in enumerate(stats):
        x = 31 + 217 * i
        body += text(x, 80, label, 12, ACCENT, 800, tracking=1.2)
        body += text(x - 1, 112, value, 28, weight=800, tracking=-.5)
        if note:
            body += text(x, 132, note, 13, MUTED)
    largest = max(4, *(counts[month] for month in months))
    scale = 4 * math.ceil(largest / 4)
    chart_y, chart_height = 284, 119
    for level in range(5):
        y = chart_y - round(chart_height * level / 4)
        body += f'<path d="M58 {y}H887" stroke="{LINE}" stroke-width="1"/>'
        body += text(47, y + 5, f"{scale * level // 4:,}", 12, MUTED, anchor="end")
    bars, labels = [], []
    for i, month in enumerate(months):
        x = 76 + i * 69
        height = chart_height * counts[month] / scale
        if height:
            bars.append(
                f'<g><title>{month:%B %Y}: {counts[month]:,}</title>'
                + rectangle(x, round(chart_y - height, 2), 44, round(height, 2), "url(#accent)", min(height / 2, 4)) + "</g>"
            )
        labels.append(text(x + 22, 309, month_abbr[month.month], 15, MUTED, anchor="middle"))
    body += '<g class="bars">' + "".join(bars) + "</g>" + "".join(labels)
    description = " · ".join(f"{label.title()} {value}" + (f" ({note})" if note else "") for label, value, note in stats)
    return body, description


def heatmap(days):
    first, last = min(days), max(days)
    start = first - timedelta(days=(first.weekday() + 1) % 7)
    body = text(30, 44, "Contribution calendar", 30, weight=800, tracking=-.7)
    body += text(889, 44, f"{first:%b %Y} – {last:%b %Y}", 16, MUTED, anchor="end")
    for row, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        body += text(30, 106 + row * 16, label, 14, MUTED)
    active = sorted(count for count in days.values() if count > 0)
    levels = [active[(len(active) - 1) * fraction // 4] for fraction in (1, 2, 3)] if active else []
    last_month_x = -100
    for day, count in sorted(days.items()):
        week, row = divmod((day - start).days, 7)
        x, y = 78 + week * 15, 95 + row * 16
        first_month_has_room = day == first and (day + timedelta(days=6)).month == day.month
        if (first_month_has_room or day.day == 1) and x - last_month_x >= 50 and x < 862:
            body += text(x, 78, month_abbr[day.month], 14, MUTED)
            last_month_x = x
        level = 0 if not count else 4 - sum(count < boundary for boundary in levels)
        body += f'<g><title>{day.isoformat()}: {count:,}</title>{rectangle(x, y, 12, 12, HEAT[level], 2.5)}</g>'
    body += text(31, 224, f"{sum(days.values()):,} contributions visible on GitHub", 15, MUTED)
    body += text(754, 224, "Less", 14, MUTED, anchor="end")
    for i, fill in enumerate(HEAT):
        body += rectangle(764 + i * 17, 212, 12, 12, fill, 2.5)
    return body + text(853, 224, "More", 14, MUTED)


def render(output, static):
    days = validate_days({
        date.fromisoformat(day): count
        for day, count in json.loads(DATA.read_text(encoding="utf-8"))["days"].items()
    })

    def write(name, width, height, title, description, body, delay, is_hero=False):
        output.mkdir(parents=True, exist_ok=True)
        (output / f"{name}.svg").write_text(
            card_markup(width, height, title, description, body, delay, not static, is_hero),
            encoding="utf-8", newline="\n",
        )
        if not static:
            reduced = output / "static"
            reduced.mkdir(exist_ok=True)
            (reduced / f"{name}.svg").write_text(
                card_markup(width, height, title, description, body, delay, False, is_hero),
                encoding="utf-8", newline="\n",
            )

    write("hero", WIDTH, 223, "Usama Bin Naveed",
          "Full-stack developer building desktop systems and mobile apps.", hero(), 0, True)
    for i, (name, title, detail, icon) in enumerate(TILES):
        write(name, 296, 121, title, detail, tile(title, detail, icon), 155 + 50 * i)
    for i, (name, title, category, lines, stack) in enumerate(PROJECTS):
        body, height = project(category, title, lines, stack, i)
        write(name, WIDTH, height, title, " ".join(lines) + " " + stack, body, 300 + 75 * i)
    body, description = activity_card(days)
    write("activity", WIDTH, 327, "Contributions by month", description, body, 640)
    write("calendar", WIDTH, 243, "GitHub contribution calendar",
          f"{sum(days.values()):,} contributions visible from {min(days)} to {max(days)}.",
          heatmap(days), 810)


def main():
    options = ArgumentParser(description=__doc__)
    options.add_argument("--refresh-data", action="store_true", help="Fetch only the public contribution JSON")
    options.add_argument("--output", type=Path, default=ROOT / "cards")
    args = options.parse_args()
    if args.refresh_data:
        refresh_data()
    else:
        render(args.output, os.environ.get("STATIC") == "1")


if __name__ == "__main__":
    main()
