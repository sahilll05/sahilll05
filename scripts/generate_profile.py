#!/usr/bin/env python3
"""
Self-contained Pixel Studio SVG generator for Sahil Powar (@sahilll05).
Generates dark and light theme SVGs in ./assets/ using live GitHub data
with zero external service dependencies.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import textwrap
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USERNAME", "sahilll05")
FEATURED_REPOS = ["SATHash", "CardioRetina", "VAJRA", "PRAMAN"]
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

LANG_COLORS: dict[str, str] = {
    "TypeScript": "#3178c6",
    "Python": "#3572A5",
    "Kotlin": "#A97BFF",
    "Solidity": "#AA6746",
    "JavaScript": "#f1e05a",
    "C++": "#f34b7d",
    "Java": "#b07219",
    "Dart": "#00B4AB",
    "Go": "#00ADD8",
    "Rust": "#dea584",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "Shell": "#89e051",
}

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "bg": "#06080c",
        "panel": "#0a0d12",
        "panel_alt": "#0d1117",
        "border": "#1b222c",
        "border_hi": "#283240",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "dim": "#6e7681",
        "accent": "#58a6ff",
        "accent2": "#3fb950",
        "accent3": "#d2a8ff",
        "warn": "#f2cc60",
        "wall": "#080b10",
        "wall_grid": "#0e131c",
        "floor": "#05070a",
        "desk": "#261b14",
        "desk_top": "#33241b",
        "desk_edge": "#1a120d",
        "shelf": "#241913",
        "shelf_inner": "#120d0a",
        "sky_top": "#040814",
        "sky_bot": "#0e1930",
        "cloud": "#1d2c48",
        "city": "#060a14",
        "win_lit": "#ffd571",
        "lamp_glow": "#fbbf24",
        "heat": ["#0d1117", "#0e4429", "#006d32", "#26a641", "#39d353"],
        "is_dark": True,
    },
}


def fetch_url(url: str, accept: str = "application/vnd.github+json") -> str:
    headers = {
        "User-Agent": "sahilll05-pixel-studio-generator",
        "Accept": accept,
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_json(url: str) -> Any:
    return json.loads(fetch_url(url))


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def fetch_contributions(username: str) -> dict[str, Any]:
    raw = fetch_url(f"https://github.com/users/{username}/contributions", accept="text/html")

    total_match = re.search(r"([\d,]+)\s+contributions\s+in the last year", raw)
    total_year = int(total_match.group(1).replace(",", "")) if total_match else 0

    tip_map: dict[str, int] = {}
    for m in re.finditer(
        r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>',
        raw,
    ):
        cid, tip_text = m.group(1), m.group(2).strip()
        if tip_text.startswith("No contributions"):
            tip_map[cid] = 0
        else:
            cnt_m = re.match(r"(\d+)\s+contribution", tip_text)
            tip_map[cid] = int(cnt_m.group(1)) if cnt_m else 1

    days: list[dict[str, Any]] = []
    for m in re.finditer(
        r'<td\b([^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*)>',
        raw,
    ):
        attrs, date_str = m.group(1), m.group(2)
        id_m = re.search(r'id="([^"]+)"', attrs)
        lvl_m = re.search(r'data-level="(\d+)"', attrs)
        cid = id_m.group(1) if id_m else ""
        level = int(lvl_m.group(1)) if lvl_m else 0
        count = tip_map.get(cid, level)
        days.append({"date": date_str, "level": level, "count": count})

    days.sort(key=lambda d: d["date"])

    best_streak = 0
    running = 0
    for d in days:
        if d["count"] > 0:
            running += 1
            if running > best_streak:
                best_streak = running
        else:
            running = 0

    current_streak = 0
    if days:
        idx = len(days) - 1
        if days[idx]["count"] == 0 and idx > 0:
            idx -= 1
        while idx >= 0 and days[idx]["count"] > 0:
            current_streak += 1
            idx -= 1

    if total_year == 0 and days:
        total_year = sum(d["count"] for d in days)

    return {
        "total_year": total_year,
        "best_streak": best_streak,
        "current_streak": current_streak,
        "days": days,
    }


def fetch_github_data(username: str) -> dict[str, Any]:
    user = fetch_json(f"https://api.github.com/users/{username}")
    repos = fetch_json(f"https://api.github.com/users/{username}/repos?per_page=100&sort=updated")
    own_repos = [r for r in repos if not r.get("fork")]

    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)

    lang_counts: dict[str, int] = {}
    for r in own_repos:
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
    languages = sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))

    repo_by_name = {r["name"].lower(): r for r in own_repos}
    featured: list[dict[str, Any]] = []
    for name in FEATURED_REPOS:
        if name.lower() in repo_by_name:
            featured.append(repo_by_name[name.lower()])
    if len(featured) < 4:
        used = {r["name"].lower() for r in featured}
        extras = sorted(
            [r for r in own_repos if r["name"].lower() not in used],
            key=lambda r: (-int(r.get("stargazers_count", 0)), r.get("pushed_at", "")),
        )
        for r in extras:
            if len(featured) >= 4:
                break
            featured.append(r)

    commits: list[tuple[str, str, str]] = []
    for r in featured:
        rname = r["name"]
        try:
            rc = fetch_json(f"https://api.github.com/repos/{username}/{rname}/commits?per_page=2")
            for c in rc:
                sha = c.get("sha", "")[:7]
                msg = (c.get("commit", {}).get("message", "") or "").splitlines()[0].strip()
                if msg:
                    commits.append((rname, sha, msg))
        except Exception:
            pass

    if not commits:
        commits = [
            ("PRAMAN", "c43948c", "ci: fix python ruff lint formatting"),
            ("CardioRetina", "3ee144c", "fix(auth): case-insensitive login diagnostics"),
            ("VAJRA", "6c0b45c", "docs: align README with LLM red-teaming paper"),
            ("SATHash", "b7a6055", "Add evaluation script for Sentinel-2 metrics"),
        ]

    contrib = fetch_contributions(username)

    return {
        "user": user,
        "own_repos": own_repos,
        "public_repos": int(user.get("public_repos", len(repos))),
        "total_stars": total_stars,
        "languages": languages,
        "featured": featured[:4],
        "commits": commits[:8],
        "contrib": contrib,
    }


def render_pixel_room(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    user = data["user"]
    name = (user.get("name") or USERNAME).upper()
    commits = data["commits"]
    langs = data["languages"][:8]

    # Build scrolling commit lines for the monitor
    commit_lines_svg: list[str] = []
    y_cursor = 0
    loop_items = commits + commits  # duplicate for seamless vertical scroll
    line_h = 18
    for repo_name, sha, msg in loop_items:
        short_repo = repo_name[:12]
        max_msg = 25
        short_msg = (msg[: max_msg - 1] + "…") if len(msg) > max_msg else msg
        commit_lines_svg.append(
            f'<text x="0" y="{y_cursor}" font-size="10.5" fill="#79c0ff">{esc(short_repo)}</text>'
            f'<text x="86" y="{y_cursor}" font-size="10.5" fill="#7ee787">{esc(sha)}</text>'
            f'<text x="138" y="{y_cursor}" font-size="10.5" fill="#e6edf3">{esc(short_msg)}</text>'
        )
        y_cursor += line_h
    half_height = len(commits) * line_h

    # Build pixel books on shelf for each language
    books_svg: list[str] = []
    shelf_slots = [
        (650, 96, 5),   # top shelf max 5 books
        (650, 156, 6),  # mid shelf max 6 books
    ]
    book_idx = 0
    for sx, sy, max_b in shelf_slots:
        bx = sx
        for _ in range(max_b):
            if book_idx >= len(langs):
                break
            lang_name, count = langs[book_idx]
            color = LANG_COLORS.get(lang_name, t["accent"])
            bw = 16 + min(8, count)
            bh = 34 + (book_idx % 3) * 4
            by = sy - bh
            label = lang_name[:3].upper()
            books_svg.append(
                f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="1.5" fill="{color}" stroke="#0b0f17" stroke-width="1.2"/>'
                f'<rect x="{bx + 2}" y="{by + 4}" width="{bw - 4}" height="3" fill="#ffffff" fill-opacity="0.35"/>'
                f'<text x="{bx + bw / 2:.1f}" y="{by + bh - 7}" text-anchor="middle" font-size="7" font-weight="700" fill="#ffffff">{esc(label)}</text>'
            )
            bx += bw + 4
            book_idx += 1

    # Night stars or daylight sun in window
    if t["is_dark"]:
        sky_fx = """
    <circle cx="64" cy="70" r="1.5" fill="#ffffff" class="tw1"/>
    <circle cx="102" cy="58" r="1.2" fill="#ffd571" class="tw2"/>
    <circle cx="148" cy="74" r="1.5" fill="#ffffff" class="tw1"/>
    <circle cx="190" cy="60" r="1.2" fill="#a5d6ff" class="tw2"/>
    <circle cx="218" cy="84" r="1.4" fill="#ffffff" class="tw1"/>
    <circle cx="204" cy="66" r="11" fill="#fde68a"/>
    <circle cx="209" cy="63" r="10" fill="{sky_top}"/>
""".format(sky_top=t["sky_top"])
    else:
        sky_fx = """
    <circle cx="202" cy="70" r="16" fill="#fde047" fill-opacity="0.35" class="tw1"/>
    <circle cx="202" cy="70" r="11" fill="#facc15"/>
"""

    wall_grid_lines = "\n".join(
        f'<line x1="16" y1="{y}" x2="864" y2="{y}" stroke="{t["wall_grid"]}" stroke-width="1"/>'
        for y in range(32, 290, 24)
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="400" viewBox="0 0 880 400" role="img" aria-label="{esc(name)} Pixel Studio">
  <defs>
    <linearGradient id="skyGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t["sky_top"]}"/>
      <stop offset="100%" stop-color="{t["sky_bot"]}"/>
    </linearGradient>
    <clipPath id="winClip">
      <rect x="44" y="46" width="192" height="176" rx="2"/>
    </clipPath>
    <clipPath id="termClip">
      <rect x="284" y="106" width="312" height="114"/>
    </clipPath>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; }}
      .sans {{ font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }}
      .cloud1 {{ animation: drift1 18s linear infinite; }}
      .cloud2 {{ animation: drift2 26s linear infinite; }}
      .tw1 {{ animation: tw 2.4s ease-in-out infinite; }}
      .tw2 {{ animation: tw 3.1s ease-in-out infinite 0.8s; }}
      .beacon {{ animation: blink 1.6s steps(2, start) infinite; }}
      .cursor {{ animation: blink 1s steps(2, start) infinite; }}
      .scroll {{ animation: scrollUp 12s linear infinite; }}
      .steam1 {{ animation: steam 2.6s ease-in-out infinite; }}
      .steam2 {{ animation: steam 2.6s ease-in-out infinite 1.1s; }}
      @keyframes drift1 {{ from {{ transform: translateX(-30px); }} to {{ transform: translateX(210px); }} }}
      @keyframes drift2 {{ from {{ transform: translateX(-50px); }} to {{ transform: translateX(210px); }} }}
      @keyframes tw {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.25; }} }}
      @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
      @keyframes scrollUp {{ from {{ transform: translateY(0px); }} to {{ transform: translateY(-{half_height}px); }} }}
      @keyframes steam {{ 0% {{ transform: translateY(0px); opacity: 0.7; }} 100% {{ transform: translateY(-14px); opacity: 0; }} }}
    </style>
  </defs>

  <!-- Outer studio frame -->
  <rect x="1" y="1" width="878" height="398" rx="10" fill="{t["wall"]}" stroke="{t["border"]}" stroke-width="2"/>
  {wall_grid_lines}
  <!-- Floor -->
  <rect x="2" y="292" width="876" height="106" rx="0" fill="{t["floor"]}"/>
  <line x1="2" y1="292" x2="878" y2="292" stroke="{t["border"]}" stroke-width="2"/>

  <!-- Left Window -->
  <rect x="36" y="38" width="208" height="192" rx="4" fill="{t["panel_alt"]}" stroke="{t["border_hi"]}" stroke-width="2"/>
  <rect x="44" y="46" width="192" height="176" rx="2" fill="url(#skyGrad)"/>
  <g clip-path="url(#winClip)">
    {sky_fx}
    <g class="cloud1" fill="{t["cloud"]}" fill-opacity="0.75">
      <rect x="0" y="92" width="36" height="10" rx="2"/>
      <rect x="8" y="86" width="20" height="8" rx="2"/>
    </g>
    <g class="cloud2" fill="{t["cloud"]}" fill-opacity="0.55">
      <rect x="0" y="118" width="44" height="10" rx="2"/>
      <rect x="10" y="112" width="22" height="8" rx="2"/>
    </g>
    <!-- City skyline -->
    <rect x="44" y="164" width="26" height="58" fill="{t["city"]}"/>
    <rect x="74" y="148" width="32" height="74" fill="{t["city"]}"/>
    <rect x="110" y="172" width="28" height="50" fill="{t["city"]}"/>
    <rect x="142" y="138" width="34" height="84" fill="{t["city"]}"/>
    <rect x="158" y="124" width="2" height="14" fill="{t["city"]}"/>
    <circle cx="159" cy="123" r="2" fill="#f85149" class="beacon"/>
    <rect x="180" y="158" width="30" height="64" fill="{t["city"]}"/>
    <rect x="214" y="170" width="26" height="52" fill="{t["city"]}"/>
    <!-- Lit pixel windows -->
    <rect x="82" y="158" width="5" height="6" fill="{t["win_lit"]}"/>
    <rect x="93" y="168" width="5" height="6" fill="{t["win_lit"]}"/>
    <rect x="150" y="148" width="5" height="6" fill="{t["win_lit"]}"/>
    <rect x="163" y="160" width="5" height="6" fill="{t["win_lit"]}"/>
    <rect x="150" y="174" width="5" height="6" fill="{t["win_lit"]}"/>
    <rect x="188" y="168" width="5" height="6" fill="{t["win_lit"]}"/>
  </g>
  <!-- Window mullions -->
  <line x1="140" y1="46" x2="140" y2="222" stroke="{t["border_hi"]}" stroke-width="3"/>
  <line x1="44" y1="134" x2="236" y2="134" stroke="{t["border_hi"]}" stroke-width="3"/>
  <!-- Window sill + plant -->
  <rect x="30" y="226" width="220" height="10" rx="2" fill="{t["shelf"]}" stroke="{t["border"]}" stroke-width="1.5"/>
  <rect x="196" y="210" width="22" height="16" rx="2" fill="#c2785c"/>
  <rect x="200" y="198" width="6" height="12" rx="2" fill="#2ea043"/>
  <rect x="208" y="194" width="6" height="16" rx="2" fill="#3fb950"/>

  <!-- Wall Nameplate -->
  <rect x="272" y="30" width="336" height="32" rx="4" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="1.5"/>
  <circle cx="288" cy="46" r="4" fill="{t["accent2"]}"/>
  <text x="300" y="50" class="mono" font-size="11.5" font-weight="700" fill="{t["text"]}">{esc(name)} · PIXEL STUDIO</text>
  <text x="596" y="50" text-anchor="end" class="mono" font-size="10.5" fill="{t["accent"]}">@{esc(USERNAME)}</text>

  <!-- Main Monitor -->
  <rect x="272" y="74" width="336" height="164" rx="6" fill="{t["panel"]}" stroke="{t["border_hi"]}" stroke-width="2"/>
  <rect x="282" y="84" width="316" height="142" rx="3" fill="{t["bg"]}"/>
  <!-- Terminal titlebar -->
  <rect x="282" y="84" width="316" height="20" rx="2" fill="{t["panel"]}"/>
  <circle cx="294" cy="94" r="3.5" fill="#ff5f56"/>
  <circle cx="306" cy="94" r="3.5" fill="#ffbd2e"/>
  <circle cx="318" cy="94" r="3.5" fill="#27c93f"/>
  <text x="332" y="97.5" class="mono" font-size="9.5" fill="#8b949e">{esc(USERNAME)}@studio: ~/git-log</text>

  <!-- Scrolling terminal commits -->
  <g clip-path="url(#termClip)">
    <g transform="translate(292, 122)">
      <g class="scroll mono">
        {''.join(commit_lines_svg)}
      </g>
    </g>
    <rect x="284" y="204" width="312" height="18" fill="{t["bg"]}" fill-opacity="0.95"/>
    <text x="292" y="216" class="mono" font-size="10" fill="#3fb950">$ git status --short</text>
    <rect x="416" y="207" width="7" height="11" fill="#3fb950" class="cursor"/>
  </g>
  <!-- Monitor stand -->
  <rect x="424" y="238" width="32" height="22" fill="{t["border"]}"/>
  <rect x="396" y="256" width="88" height="7" rx="2" fill="{t["panel"]}"/>

  <!-- Right Bookshelf -->
  <rect x="636" y="34" width="210" height="196" rx="4" fill="{t["shelf_inner"]}" stroke="{t["shelf"]}" stroke-width="4"/>
  <rect x="640" y="96" width="202" height="7" fill="{t["shelf"]}"/>
  <rect x="640" y="156" width="202" height="7" fill="{t["shelf"]}"/>
  <text x="648" y="49" class="mono" font-size="8.5" font-weight="700" fill="#e6edf3" fill-opacity="0.8">LANGUAGE SHELF</text>
  <g class="mono">
    {''.join(books_svg)}
  </g>
  <!-- Bottom shelf items: mini server/cube + badge -->
  <rect x="652" y="182" width="52" height="36" rx="2" fill="{t["bg"]}" stroke="{t["border_hi"]}" stroke-width="1.2"/>
  <circle cx="662" cy="192" r="2.5" fill="#3fb950"/>
  <circle cx="670" cy="192" r="2.5" fill="#58a6ff"/>
  <rect x="658" y="202" width="40" height="3" fill="{t["border"]}"/>
  <rect x="658" y="208" width="28" height="3" fill="{t["border"]}"/>
  <text x="720" y="196" class="mono" font-size="9.5" font-weight="700" fill="#f2cc60">AI · ML · SEC</text>
  <text x="720" y="211" class="mono" font-size="9" fill="#e6edf3">{len(data["languages"])} LANGUAGES</text>

  <!-- Desk -->
  <rect x="24" y="262" width="832" height="16" rx="3" fill="{t["desk_top"]}" stroke="{t["desk_edge"]}" stroke-width="1.5"/>
  <rect x="34" y="278" width="812" height="18" fill="{t["desk"]}"/>
  <rect x="44" y="296" width="18" height="76" fill="{t["desk_edge"]}"/>
  <rect x="818" y="296" width="18" height="76" fill="{t["desk_edge"]}"/>

  <!-- Desk Lamp -->
  <polygon points="94,188 124,188 142,262 76,262" fill="{t["lamp_glow"]}" fill-opacity="0.11"/>
  <rect x="82" y="254" width="38" height="8" rx="2" fill="{t["border_hi"]}"/>
  <line x1="101" y1="254" x2="88" y2="212" stroke="{t["border_hi"]}" stroke-width="4"/>
  <line x1="88" y1="212" x2="108" y2="188" stroke="{t["border_hi"]}" stroke-width="4"/>
  <polygon points="98,180 120,180 126,192 92,192" fill="{t["accent"]}"/>

  <!-- Mechanical Keyboard + Mouse -->
  <rect x="336" y="248" width="140" height="14" rx="2" fill="{t["bg"]}" stroke="{t["border_hi"]}" stroke-width="1.2"/>
  <rect x="342" y="251" width="128" height="4" fill="{t["border_hi"]}"/>
  <rect x="342" y="257" width="90" height="3" fill="{t["dim"]}"/>
  <rect x="492" y="250" width="20" height="12" rx="4" fill="{t["panel"]}" stroke="{t["border_hi"]}" stroke-width="1"/>

  <!-- Coffee Mug + Steam -->
  <rect x="556" y="242" width="18" height="20" rx="2" fill="#d97706"/>
  <rect x="574" y="247" width="6" height="10" rx="2" fill="none" stroke="#d97706" stroke-width="2"/>
  <rect x="561" y="232" width="2" height="7" fill="{t["muted"]}" class="steam1"/>
  <rect x="567" y="230" width="2" height="8" fill="{t["muted"]}" class="steam2"/>

  <!-- Bottom studio footer bar -->
  <rect x="28" y="344" width="824" height="36" rx="6" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="1.5"/>
  <circle cx="46" cy="362" r="4" fill="{t["accent2"]}"/>
  <text x="58" y="366" class="mono" font-size="10.5" fill="{t["text"]}">LIVE TELEMETRY</text>
  <text x="172" y="366" class="mono" font-size="10.5" fill="{t["muted"]}">· {data["public_repos"]} REPOS · {data["contrib"]["total_year"]} CONTRIBUTIONS (1Y) · {len(data["languages"])} LANGUAGES</text>
  <text x="836" y="366" text-anchor="end" class="mono" font-size="10.5" fill="{t["accent"]}">github.com/{esc(USERNAME)}</text>
</svg>'''


def render_studio_about(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    user = data["user"]
    name = user.get("name") or USERNAME
    bio = user.get("bio") or "AI & ML Engineer | Security Researcher"
    top_langs = " · ".join(l for l, _ in data["languages"][:5]) or "Python · TypeScript · Solidity"
    active_repo = data["featured"][-1]["name"] if data["featured"] else "PRAMAN"
    featured_list = " · ".join(r["name"] for r in data["featured"])

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="178" viewBox="0 0 880 178" role="img" aria-label="About {esc(name)}: {esc(bio)}">
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; }}
    .sans {{ font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }}
  </style>
  <rect x="1" y="1" width="878" height="176" rx="10" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="2"/>
  <rect x="1" y="1" width="878" height="32" rx="10" fill="{t["panel_alt"]}"/>
  <rect x="1" y="20" width="878" height="13" fill="{t["panel_alt"]}"/>
  <line x1="1" y1="33" x2="879" y2="33" stroke="{t["border"]}" stroke-width="1.5"/>

  <text x="20" y="21" class="mono" font-size="11.5" font-weight="700" fill="{t["accent"]}">&gt; WHOAMI</text>

  <!-- Left Identity Block -->
  <rect x="20" y="50" width="60" height="60" rx="8" fill="{t["bg"]}" stroke="{t["accent"]}" stroke-width="2"/>
  <text x="50" y="88" text-anchor="middle" class="mono" font-size="24" font-weight="800" fill="{t["accent"]}">SP</text>

  <text x="96" y="72" class="sans" font-size="20" font-weight="700" fill="{t["text"]}">{esc(name)}</text>
  <text x="96" y="92" class="mono" font-size="11.5" fill="{t["muted"]}">{esc(bio)}</text>
  <text x="96" y="111" class="mono" font-size="10.5" fill="{t["accent3"]}">@{esc(USERNAME)} · Building AI/ML, Security &amp; Verifiable Systems</text>

  <!-- Divider -->
  <line x1="20" y1="126" x2="860" y2="126" stroke="{t["border"]}" stroke-width="1" stroke-dasharray="4 4"/>

  <!-- Structured Info Row -->
  <text x="20" y="147" class="mono" font-size="10.5" font-weight="700" fill="{t["accent2"]}">STACK</text>
  <text x="92" y="147" class="mono" font-size="10.5" fill="{t["text"]}">{esc(top_langs)}</text>

  <text x="450" y="147" class="mono" font-size="10.5" font-weight="700" fill="{t["warn"]}">PROJECTS</text>
  <text x="530" y="147" class="mono" font-size="10.5" fill="{t["text"]}">{esc(featured_list)}</text>

  <text x="20" y="164" class="mono" font-size="10" fill="{t["dim"]}">FOCUS: Deep Learning · Remote Sensing · Medical AI · LLM Red-Teaming · On-Chain Attestations</text>
</svg>'''


def render_pixel_hud(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    c = data["contrib"]
    items = [
        ("CONTRIBUTIONS (1Y)", str(c["total_year"]), t["accent2"], "LAST 365 DAYS"),
        ("PUBLIC REPOS", str(data["public_repos"]), t["accent"], f"{len(data['own_repos'])} ORIGINAL"),
        ("STARS EARNED", str(data["total_stars"]), t["warn"], "ACROSS REPOS"),
        ("BEST STREAK", f"{c['best_streak']}D", t["accent3"], f"NOW: {c['current_streak']}D"),
    ]
    cards: list[str] = []
    card_w = 208
    gap = 16
    for i, (label, value, color, sub) in enumerate(items):
        x = i * (card_w + gap)
        cards.append(f'''
  <g transform="translate({x}, 0)">
    <rect x="1" y="1" width="{card_w - 2}" height="90" rx="8" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="2"/>
    <rect x="2" y="2" width="{card_w - 4}" height="4" rx="2" fill="{color}"/>
    <text x="16" y="26" class="mono" font-size="10" font-weight="700" fill="{t["muted"]}">{esc(label)}</text>
    <text x="16" y="59" class="mono" font-size="26" font-weight="800" fill="{t["text"]}">{esc(value)}</text>
    <text x="16" y="78" class="mono" font-size="9.5" fill="{color}">{esc(sub)}</text>
  </g>''')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="92" viewBox="0 0 880 92" role="img" aria-label="GitHub Stats HUD">
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; }}
  </style>
  {''.join(cards)}
</svg>'''


PIXEL_FONT: dict[str, list[str]] = {
    ">": ["10000", "01000", "00100", "00010", "00100", "01000", "10000"],
    " ": ["000", "000", "000", "000", "000", "000", "000"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
}


def render_pixel_header(title: str, _badge: str, theme_name: str) -> str:
    t = THEMES[theme_name]
    px = 3
    cur_x = 4
    top_y = 9
    glyphs: list[str] = []
    for ch in title.upper():
        rows = PIXEL_FONT.get(ch, PIXEL_FONT[" "])
        width_cols = len(rows[0])
        for r_i, row in enumerate(rows):
            for c_i, bit in enumerate(row):
                if bit == "1":
                    glyphs.append(
                        f'<rect x="{cur_x + c_i * px}" y="{top_y + r_i * px}" width="{px}" height="{px}" fill="{t["accent2"]}"/>'
                    )
        cur_x += width_cols * px + 4

    line_start = cur_x + 14
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="38" viewBox="0 0 880 38" role="img" aria-label="{esc(title)}">
  {''.join(glyphs)}
  <line x1="{line_start}" y1="19" x2="876" y2="19" stroke="{t["border"]}" stroke-width="1.5" stroke-dasharray="6 6"/>
</svg>'''


def render_pixel_card(repo: dict[str, Any], index: int, theme_name: str) -> str:
    t = THEMES[theme_name]
    name = repo.get("name", "Project")
    desc = (repo.get("description") or "Open-source project by Sahil Powar.").strip()
    lang = repo.get("language") or "Code"
    stars = int(repo.get("stargazers_count", 0))
    forks = int(repo.get("forks_count", 0))
    lang_color = LANG_COLORS.get(lang, t["accent"])

    wrapped = textwrap.wrap(desc, width=54)[:3]
    if len(textwrap.wrap(desc, width=54)) > 3 and wrapped:
        last = wrapped[-1]
        wrapped[-1] = (last[:51] + "...") if len(last) > 51 else last + "..."

    desc_svg = "\n".join(
        f'<text x="18" y="{68 + idx * 17}" class="sans" font-size="12" fill="{t["muted"]}">{esc(line)}</text>'
        for idx, line in enumerate(wrapped)
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="432" height="156" viewBox="0 0 432 156" role="img" aria-label="{esc(name)}: {esc(desc)}">
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; }}
    .sans {{ font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }}
  </style>
  <rect x="1" y="1" width="430" height="154" rx="8" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="2"/>
  <rect x="2" y="2" width="428" height="4" rx="2" fill="{lang_color}"/>

  <!-- Repo Index & Name -->
  <text x="18" y="34" class="mono" font-size="11" font-weight="700" fill="{t["dim"]}">0{index + 1}/</text>
  <text x="44" y="34" class="mono" font-size="15" font-weight="700" fill="{t["accent"]}">{esc(name)}</text>

  <!-- Language Badge -->
  <rect x="316" y="17" width="98" height="22" rx="4" fill="{t["panel_alt"]}" stroke="{t["border"]}" stroke-width="1"/>
  <circle cx="328" cy="28" r="4" fill="{lang_color}"/>
  <text x="338" y="31.5" class="mono" font-size="10" font-weight="600" fill="{t["text"]}">{esc(lang[:10])}</text>

  <!-- Description -->
  {desc_svg}

  <!-- Footer meta -->
  <line x1="18" y1="122" x2="414" y2="122" stroke="{t["border"]}" stroke-width="1"/>
  <text x="18" y="140" class="mono" font-size="10.5" fill="{t["muted"]}">★ {stars}   ⑂ {forks}</text>
  <text x="414" y="140" text-anchor="end" class="mono" font-size="10" fill="{t["accent2"]}">VIEW REPO →</text>
</svg>'''


def render_studio_log(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    contrib = data["contrib"]
    days = contrib["days"]
    last_days = days[-182:] if len(days) >= 182 else days  # 26 weeks x 7 days

    # Pad to full weeks starting on Sunday
    if last_days:
        first_dt = dt.date.fromisoformat(last_days[0]["date"])
        # GitHub week starts on Sunday (weekday(): Mon=0..Sun=6 -> (weekday+1)%7)
        offset = (first_dt.weekday() + 1) % 7
        padded = ([{"date": "", "level": 0, "count": 0}] * offset) + last_days
    else:
        padded = [{"date": "", "level": 0, "count": 0}] * 182

    # Keep exact 26 columns if slightly longer
    if len(padded) > 182:
        padded = padded[-182:]

    cell = 13
    step = 17
    start_x = 42
    start_y = 58
    cells_svg: list[str] = []
    month_labels: list[str] = []
    seen_months: set[tuple[int, int]] = set()

    for idx, d in enumerate(padded):
        col = idx // 7
        row = idx % 7
        cx = start_x + col * step
        cy = start_y + row * step
        lvl = max(0, min(4, int(d["level"])))
        fill = t["heat"][lvl]
        cells_svg.append(
            f'<rect x="{cx}" y="{cy}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}" stroke="{t["border"]}" stroke-opacity="0.35" stroke-width="0.6"/>'
        )
        if row == 0 and d["date"]:
            d_obj = dt.date.fromisoformat(d["date"])
            ym = (d_obj.year, d_obj.month)
            if ym not in seen_months:
                seen_months.add(ym)
                month_labels.append(
                    f'<text x="{cx}" y="{start_y - 8}" class="mono" font-size="9.5" fill="{t["muted"]}">{d_obj.strftime("%b").upper()}</text>'
                )

    # Language bar at bottom
    langs = data["languages"]
    total_lang_repos = sum(cnt for _, cnt in langs) or 1
    bar_x = 42
    bar_w = 796
    bar_y = 196
    bar_segs: list[str] = []
    legend_items: list[str] = []
    cur_x = float(bar_x)
    for i, (lname, cnt) in enumerate(langs[:6]):
        seg_w = (cnt / total_lang_repos) * bar_w
        if i == min(5, len(langs) - 1):
            seg_w = (bar_x + bar_w) - cur_x
        color = LANG_COLORS.get(lname, t["accent"])
        bar_segs.append(
            f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{max(2.0, seg_w):.1f}" height="8" fill="{color}"/>'
        )
        cur_x += seg_w

    lx = 42
    for lname, cnt in langs[:6]:
        pct = round((cnt / total_lang_repos) * 100)
        color = LANG_COLORS.get(lname, t["accent"])
        legend_items.append(
            f'<circle cx="{lx}" cy="222" r="4" fill="{color}"/>'
            f'<text x="{lx + 9}" y="225.5" class="mono" font-size="10" fill="{t["text"]}">{esc(lname)} {pct}%</text>'
        )
        lx += 126

    # Right summary panel beside heatmap (x=495..840)
    summary_x = 508
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="880" height="244" viewBox="0 0 880 244" role="img" aria-label="26 weeks of contributions, streak, and languages">
  <style>
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; }}
  </style>
  <rect x="1" y="1" width="878" height="242" rx="10" fill="{t["panel"]}" stroke="{t["border"]}" stroke-width="2"/>

  <!-- Header -->
  <text x="42" y="28" class="mono" font-size="12" font-weight="700" fill="{t["accent"]}">&gt; CONTRIBUTION LOG</text>
  <text x="196" y="28" class="mono" font-size="10.5" fill="{t["muted"]}">· LAST 26 WEEKS</text>
  <text x="838" y="28" text-anchor="end" class="mono" font-size="10.5" fill="{t["accent2"]}">{contrib["total_year"]} CONTRIBUTIONS IN THE LAST YEAR</text>

  <!-- Day labels -->
  <text x="18" y="{start_y + 1 * step + 10}" class="mono" font-size="8.5" fill="{t["dim"]}">MON</text>
  <text x="18" y="{start_y + 3 * step + 10}" class="mono" font-size="8.5" fill="{t["dim"]}">WED</text>
  <text x="18" y="{start_y + 5 * step + 10}" class="mono" font-size="8.5" fill="{t["dim"]}">FRI</text>

  {''.join(month_labels)}
  {''.join(cells_svg)}

  <!-- Right Streak Telemetry Card -->
  <rect x="{summary_x}" y="56" width="330" height="118" rx="8" fill="{t["panel_alt"]}" stroke="{t["border"]}" stroke-width="1.5"/>
  <text x="{summary_x + 18}" y="80" class="mono" font-size="10" font-weight="700" fill="{t["muted"]}">STREAK TELEMETRY</text>

  <text x="{summary_x + 18}" y="114" class="mono" font-size="24" font-weight="800" fill="{t["accent2"]}">{contrib["current_streak"]}d</text>
  <text x="{summary_x + 18}" y="130" class="mono" font-size="9.5" fill="{t["muted"]}">CURRENT STREAK</text>

  <line x1="{summary_x + 164}" y1="90" x2="{summary_x + 164}" y2="136" stroke="{t["border"]}" stroke-width="1"/>

  <text x="{summary_x + 184}" y="114" class="mono" font-size="24" font-weight="800" fill="{t["accent3"]}">{contrib["best_streak"]}d</text>
  <text x="{summary_x + 184}" y="130" class="mono" font-size="9.5" fill="{t["muted"]}">BEST STREAK</text>

  <text x="{summary_x + 18}" y="158" class="mono" font-size="9.5" fill="{t["dim"]}">LESS</text>
  <rect x="{summary_x + 54}" y="149" width="11" height="11" rx="2" fill="{t["heat"][0]}" stroke="{t["border"]}" stroke-width="0.6"/>
  <rect x="{summary_x + 69}" y="149" width="11" height="11" rx="2" fill="{t["heat"][1]}"/>
  <rect x="{summary_x + 84}" y="149" width="11" height="11" rx="2" fill="{t["heat"][2]}"/>
  <rect x="{summary_x + 99}" y="149" width="11" height="11" rx="2" fill="{t["heat"][3]}"/>
  <rect x="{summary_x + 114}" y="149" width="11" height="11" rx="2" fill="{t["heat"][4]}"/>
  <text x="{summary_x + 132}" y="158" class="mono" font-size="9.5" fill="{t["dim"]}">MORE</text>

  <!-- Language Bar -->
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="8" rx="4" fill="{t["panel_alt"]}"/>
  <clipPath id="langBarClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="8" rx="4"/></clipPath>
  <g clip-path="url(#langBarClip)">
    {''.join(bar_segs)}
  </g>
  {''.join(legend_items)}
</svg>'''


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for stale in ASSETS_DIR.glob("*-light.svg"):
        stale.unlink()
    for stale in ASSETS_DIR.glob("*-dark.svg"):
        stale.unlink()
    stale_log = ASSETS_DIR / "studio-log.svg"
    if stale_log.exists():
        stale_log.unlink()

    data = fetch_github_data(USERNAME)
    mode = "dark"

    (ASSETS_DIR / "pixel-room.svg").write_text(
        render_pixel_room(data, mode), encoding="utf-8"
    )
    (ASSETS_DIR / "studio-about.svg").write_text(
        render_studio_about(data, mode), encoding="utf-8"
    )
    (ASSETS_DIR / "pixel-hud.svg").write_text(
        render_pixel_hud(data, mode), encoding="utf-8"
    )
    (ASSETS_DIR / "pixel-header.svg").write_text(
        render_pixel_header("> PROJECTS", "", mode),
        encoding="utf-8",
    )
    for idx, repo in enumerate(data["featured"]):
        (ASSETS_DIR / f"pixel-card-{idx}.svg").write_text(
            render_pixel_card(repo, idx, mode), encoding="utf-8"
        )

    print(
        f"Generated dark Pixel Studio SVGs for @{USERNAME} in {ASSETS_DIR} "
        f"({data['public_repos']} repos, {data['contrib']['total_year']} contributions)."
    )


if __name__ == "__main__":
    main()
