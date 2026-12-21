#!/usr/bin/env python3
"""Self-updating neofetch-style GitHub profile SVG generator for puzzlecracker18.

Generates both `dark_mode.svg` (Obsidian & Antiqued Ember, default) and
`light_mode.svg` (Archival Parchment & Iron Ink) featuring The Plague Physician
micro-ASCII artwork alongside live GitHub statistics.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import sys
from pathlib import Path
from typing import Any

import requests
from dateutil.relativedelta import relativedelta

# =============================================================================
# PROFILE CONFIGURATION — Edit any field here and re-run `python today.py`
# =============================================================================
USERNAME = os.environ.get("GITHUB_USERNAME", "puzzlecracker18")
HEADER_TITLE = "rohit@sharma"
BIRTHDATE = dt.date(2007, 3, 24)  # DD-MM-YYYY: 24-03-2007
TIMEZONE_OFFSET_HOURS = 5.5       # IST (Asia/Kolkata, UTC+5:30)

# Any emails used in git commits (for accurate author matching without extra scopes)
AUTHOR_EMAILS = {
    "rohit390sharma@gmail.com",
    "213190390+puzzlecracker18@users.noreply.github.com",
}

PROFILE_SECTIONS: list[dict[str, Any]] = [
    {
        "header": HEADER_TITLE,
        "rows": [
            ("OS", "Windows 11, Android 14, Linux"),
            ("Uptime", "{UPTIME}"),  # dynamically computed from BIRTHDATE
            ("Host", "Chitkara University"),
            ("Kernel", "CS Student & Mystery/Conspiracy Lover"),
            ("IDE", "Cursor 3.24.12, VS Code 1.151.0"),
        ],
    },
    {
        "rows": [
            ("Languages.Programming", "C, C++, Python (learning)"),
            ("Languages.Computer", "HTML, CSS"),
            ("Languages.Real", "Hindi, English, Japanese, Russian"),
        ],
    },
    {
        "rows": [
            ("Hobbies.Software", "Open Source"),
        ],
    },
    {
        "header": "- Contact",
        "rows": [
            ("Email.Personal", "rohit390sharma@gmail.com"),
            ("LinkedIn", "in/rohit-sharma-4063ba42b"),
        ],
    },
]

# =============================================================================
# VISUAL THEMES
# =============================================================================
THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "file": "dark_mode.svg",
        "bg": "#101012",
        "border": "#2d241b",
        "glow_stops": [
            ("0%", "#8a4212", "0.22"),
            ("55%", "#4a2209", "0.08"),
            ("100%", "#101012", "0"),
        ],
        "divider": "#261f18",
        "ascii_tiers": [
            "#734120",  # lum 1-3: smoked umber
            "#a6652f",  # lum 4-6: burnished sienna
            "#d48d40",  # lum 7-9: antique copper
            "#f0b566",  # lum 10-12: lantern amber
            "#fae5bc",  # lum 13-15: warm parchment highlight
        ],
        "header": "#f5e3c6",
        "dots": "#52463a",
        "key": "#e59040",
        "value": "#9fc2d6",
        "muted": "#b8a892",
        "paren": "#786b5c",
        "add": "#5ec47c",
        "del": "#e3645b",
    },
    "light": {
        "file": "light_mode.svg",
        "bg": "#f6f1e7",
        "border": "#d6c9b4",
        "glow_stops": [
            ("0%", "#d9b98c", "0.20"),
            ("60%", "#e8d7be", "0.08"),
            ("100%", "#f6f1e7", "0"),
        ],
        "divider": "#dfd3bf",
        "ascii_tiers": [
            "#bfa17c",  # lum 1-3: faint silverpoint wash
            "#96693f",  # lum 4-6: light sepia hatch
            "#6b3f1c",  # lum 7-9: raw umber engraving
            "#42230d",  # lum 10-12: dark walnut ink
            "#1c0e05",  # lum 13-15: iron-gall ink
        ],
        "header": "#21160e",
        "dots": "#b3a48e",
        "key": "#a64d0e",
        "value": "#234a63",
        "muted": "#5c4d3e",
        "paren": "#8a7a68",
        "add": "#1a7f37",
        "del": "#b92b27",
    },
}

REPO_DIR = Path(__file__).resolve().parent
ASCII_DATA_PATH = REPO_DIR / "plague_doctor_ascii.json"
GRAPHQL_URL = "https://api.github.com/graphql"

# =============================================================================
# DATE & UPTIME
# =============================================================================
def compute_uptime(birthdate: dt.date) -> str:
    now_ist = dt.datetime.now(dt.timezone(dt.timedelta(hours=TIMEZONE_OFFSET_HOURS))).date()
    delta = relativedelta(now_ist, birthdate)
    y_lbl = "year" if delta.years == 1 else "years"
    m_lbl = "month" if delta.months == 1 else "months"
    d_lbl = "day" if delta.days == 1 else "days"
    return f"{delta.years} {y_lbl}, {delta.months} {m_lbl}, {delta.days} {d_lbl}"


# =============================================================================
# GITHUB GRAPHQL STATS FETCHER
# =============================================================================
def _gql(token: str, query: str, variables: dict[str, Any]) -> dict[str, Any]:
    resp = requests.post(
        GRAPHQL_URL,
        json={"query": query, "variables": variables},
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
        timeout=30,
    )
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {payload['errors']}")
    return payload["data"]


REPOS_QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: [OWNER], after: $cursor) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        nameWithOwner
        isPrivate
        isFork
        stargazerCount
        defaultBranchRef {
          name
          target {
            ... on Commit {
              history(first: 1) { totalCount }
            }
          }
        }
      }
    }
  }
}
"""

CONTRIBUTED_QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositoriesContributedTo(
      first: 100
      contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]
      after: $cursor
    ) {
      pageInfo { hasNextPage endCursor }
      nodes {
        nameWithOwner
        isPrivate
        defaultBranchRef { name }
      }
    }
  }
}
"""

HISTORY_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    defaultBranchRef {
      target {
        ... on Commit {
          history(first: 100, after: $cursor) {
            pageInfo { hasNextPage endCursor }
            nodes {
              additions
              deletions
              author {
                email
                user { login }
              }
            }
          }
        }
      }
    }
  }
}
"""


def _is_matching_author(author: dict[str, Any] | None, username_lower: str) -> bool:
    if not author:
        return False
    user = author.get("user")
    if user and (user.get("login") or "").lower() == username_lower:
        return True
    email = (author.get("email") or "").lower()
    if email and email in {e.lower() for e in AUTHOR_EMAILS}:
        return True
    return False


def fetch_github_stats(username: str, token: str) -> dict[str, int]:
    username_lower = username.lower()
    followers = 0
    owned_repos: list[dict[str, Any]] = []
    seen_repo_names: set[str] = set()
    stars = 0

    cursor: str | None = None
    while True:
        data = _gql(token, REPOS_QUERY, {"login": username, "cursor": cursor})
        user = data["user"]
        followers = user["followers"]["totalCount"]
        repo_conn = user["repositories"]
        for node in repo_conn["nodes"]:
            if not node:
                continue
            owned_repos.append(node)
            seen_repo_names.add(node["nameWithOwner"])
            stars += int(node.get("stargazerCount") or 0)
        if not repo_conn["pageInfo"]["hasNextPage"]:
            break
        cursor = repo_conn["pageInfo"]["endCursor"]

    contributed_names = set(seen_repo_names)
    cursor = None
    while True:
        data = _gql(token, CONTRIBUTED_QUERY, {"login": username, "cursor": cursor})
        conn = data["user"]["repositoriesContributedTo"]
        for node in conn["nodes"]:
            if node and node.get("nameWithOwner"):
                contributed_names.add(node["nameWithOwner"])
        if not conn["pageInfo"]["hasNextPage"]:
            break
        cursor = conn["pageInfo"]["endCursor"]

    commits = 0
    additions = 0
    deletions = 0

    for full_name in sorted(contributed_names):
        if "/" not in full_name:
            continue
        owner, name = full_name.split("/", 1)
        h_cursor: str | None = None
        while True:
            try:
                data = _gql(token, HISTORY_QUERY, {"owner": owner, "name": name, "cursor": h_cursor})
            except Exception as exc:
                print(f"[warn] Skipping history for {full_name}: {exc}", file=sys.stderr)
                break
            repo = data.get("repository")
            branch_ref = repo.get("defaultBranchRef") if repo else None
            target = branch_ref.get("target") if branch_ref else None
            history = target.get("history") if target else None
            if not history:
                break
            for node in history["nodes"]:
                if not node:
                    continue
                if _is_matching_author(node.get("author"), username_lower):
                    commits += 1
                    additions += int(node.get("additions") or 0)
                    deletions += int(node.get("deletions") or 0)
            if not history["pageInfo"]["hasNextPage"]:
                break
            h_cursor = history["pageInfo"]["endCursor"]

    return {
        "repos": len(owned_repos),
        "contributed": len(contributed_names),
        "stars": stars,
        "commits": commits,
        "followers": followers,
        "additions": additions,
        "deletions": deletions,
        "loc": additions - deletions,
    }


# =============================================================================
# ASCII ART & SVG RENDERER
# =============================================================================
def lum_to_tier(lum: int) -> int:
    if lum <= 3:
        return 0
    if lum <= 6:
        return 1
    if lum <= 9:
        return 2
    if lum <= 12:
        return 3
    return 4


def render_ascii_layer(
    ascii_data: dict[str, Any],
    x0: float,
    y0: float,
    box_w: float,
    box_h: float,
) -> tuple[str, float]:
    n_cols = int(ascii_data["cols"])
    n_rows = int(ascii_data["rows"])
    cell_aspect = 0.54  # matches ChronoRelics native monospace geometry
    cell_w = min(box_w / n_cols, (box_h / n_rows) * cell_aspect)
    cell_h = cell_w / cell_aspect
    art_w = n_cols * cell_w
    art_h = n_rows * cell_h
    ox = x0 + (box_w - art_w) / 2.0
    oy = y0 + (box_h - art_h) / 2.0
    font_size = cell_h * 0.92

    # Group runs into contiguous same-tier horizontal segments
    grid_ch = [[" " for _ in range(n_cols)] for _ in range(n_rows)]
    grid_lm = [[0 for _ in range(n_cols)] for _ in range(n_rows)]
    for row, col, chars, lums in ascii_data["runs"]:
        for i, (ch, hx) in enumerate(zip(chars, lums)):
            if 0 <= row < n_rows and 0 <= col + i < n_cols:
                grid_ch[row][col + i] = ch
                grid_lm[row][col + i] = int(hx, 16)

    parts: list[str] = []
    for r in range(n_rows):
        line = grid_ch[r]
        lums = grid_lm[r]
        if all(ch == " " for ch in line):
            continue
        y = oy + (r + 0.82) * cell_h
        c = 0
        while c < n_cols:
            if line[c] == " ":
                c += 1
                continue
            tier = lum_to_tier(lums[c])
            start = c
            chars_buf: list[str] = []
            while c < n_cols and line[c] != " " and lum_to_tier(lums[c]) == tier:
                chars_buf.append(line[c])
                c += 1
            run_str = "".join(chars_buf)
            rx = ox + start * cell_w
            esc = html.escape(run_str)
            if len(run_str) > 1:
                rw = len(run_str) * cell_w
                parts.append(
                    f'<text x="{rx:.2f}" y="{y:.2f}" class="t{tier}" '
                    f'textLength="{rw:.2f}" lengthAdjust="spacingAndGlyphs">{esc}</text>'
                )
            else:
                parts.append(f'<text x="{rx:.2f}" y="{y:.2f}" class="t{tier}">{esc}</text>')

    return "\n    ".join(parts), font_size


def _compute_line_chars(stats: dict[str, int], uptime: str) -> int:
    min_w = 56
    for sec in PROFILE_SECTIONS:
        if "header" in sec:
            min_w = max(min_w, len(sec["header"]) + 4)
        for k, v in sec["rows"]:
            val = uptime if v == "{UPTIME}" else v
            min_w = max(min_w, len(f". {k}: .. {val}"))
    loc_str = f"{stats['loc']:,} ( {stats['additions']:,}++, {stats['deletions']:,}-- )"
    min_w = max(min_w, len(". Lines of Code on GitHub: .. ") + len(loc_str))
    r_str = f"{stats['repos']:,} {{Contributed: {stats['contributed']:,}}}"
    s_str = f"{stats['stars']:,}"
    c_str = f"{stats['commits']:,}"
    f_str = f"{stats['followers']:,}"
    left_min = max(len(f". Repos: .. {r_str}"), len(f". Commits: .. {c_str}"))
    right_min = max(len(f"Stars: .. {s_str}"), len(f"Followers: .. {f_str}"))
    min_w = max(min_w, left_min + 3 + right_min)
    return min_w


def _fmt_header(title: str, width: int) -> str:
    dashes = "-" * max(2, width - len(title) - 1)
    return (
        f'<tspan class="hdr">{html.escape(title)}</tspan>'
        f'<tspan class="dot"> {dashes}</tspan>'
    )


def _fmt_kv(key: str, val: str, width: int) -> str:
    # Exact format: ". <key>: <dots> <val>" => total length == width
    prefix_len = len(f". {key}: ")
    dots_count = max(2, width - prefix_len - 1 - len(val))
    dots = "." * dots_count
    return (
        f'<tspan class="dot">. </tspan>'
        f'<tspan class="key">{html.escape(key)}:</tspan>'
        f'<tspan class="dot"> {dots} </tspan>'
        f'<tspan class="val">{html.escape(val)}</tspan>'
    )


def _fmt_dual(
    k1: str,
    v1: str,
    k2: str,
    v2: str,
    width: int,
    extra1: str = "",
    right_w: int = 20,
) -> str:
    left_w = width - 3 - right_w  # " | " separator = 3 chars
    left_prefix = len(f". {k1}: ")
    left_val = f"{v1} {extra1}".strip() if extra1 else v1
    dots1 = "." * max(2, left_w - left_prefix - 1 - len(left_val))
    right_prefix = len(f"{k2}: ")
    dots2 = "." * max(2, right_w - right_prefix - 1 - len(v2))

    if extra1:
        left_xml = (
            f'<tspan class="dot">. </tspan>'
            f'<tspan class="key">{html.escape(k1)}:</tspan>'
            f'<tspan class="dot"> {dots1} </tspan>'
            f'<tspan class="val">{html.escape(v1)} </tspan>'
            f'<tspan class="mut">{html.escape(extra1)}</tspan>'
        )
    else:
        left_xml = (
            f'<tspan class="dot">. </tspan>'
            f'<tspan class="key">{html.escape(k1)}:</tspan>'
            f'<tspan class="dot"> {dots1} </tspan>'
            f'<tspan class="val">{html.escape(v1)}</tspan>'
        )

    right_xml = (
        f'<tspan class="key">{html.escape(k2)}:</tspan>'
        f'<tspan class="dot"> {dots2} </tspan>'
        f'<tspan class="val">{html.escape(v2)}</tspan>'
    )
    return f'{left_xml}<tspan class="dot"> | </tspan>{right_xml}'


def _fmt_loc(stats: dict[str, int], width: int) -> str:
    loc_s = f"{stats['loc']:,}"
    add_s = f"{stats['additions']:,}++"
    del_s = f"{stats['deletions']:,}--"
    prefix_plain = ". Lines of Code on GitHub: "
    tail_plain = f"{loc_s} ( {add_s}, {del_s} )"
    dots_count = max(2, width - len(prefix_plain) - 1 - len(tail_plain))
    dots = "." * dots_count
    return (
        f'<tspan class="dot">. </tspan>'
        f'<tspan class="key">Lines of Code on GitHub:</tspan>'
        f'<tspan class="dot"> {dots} </tspan>'
        f'<tspan class="val">{html.escape(loc_s)}</tspan>'
        f'<tspan class="par"> ( </tspan>'
        f'<tspan class="add">{html.escape(add_s)}</tspan>'
        f'<tspan class="par">, </tspan>'
        f'<tspan class="del">{html.escape(del_s)}</tspan>'
        f'<tspan class="par"> )</tspan>'
    )


def build_svg(
    theme_name: str,
    ascii_data: dict[str, Any],
    stats: dict[str, int],
    uptime: str,
) -> str:
    t = THEMES[theme_name]
    line_chars = _compute_line_chars(stats, uptime)

    W, H = 940, 488
    ascii_xml, ascii_fs = render_ascii_layer(
        ascii_data, x0=10, y0=16, box_w=434, box_h=456
    )

    lines_xml: list[str] = []
    for idx, sec in enumerate(PROFILE_SECTIONS):
        if idx > 0:
            lines_xml.append("")
        if "header" in sec:
            lines_xml.append(_fmt_header(sec["header"], line_chars))
        for k, v in sec["rows"]:
            val = uptime if v == "{UPTIME}" else v
            lines_xml.append(_fmt_kv(k, val, line_chars))

    lines_xml.append("")
    lines_xml.append(_fmt_header("- GitHub Stats", line_chars))
    stats_right_w = max(
        20,
        len(f"Stars: .. {stats['stars']:,}"),
        len(f"Followers: .. {stats['followers']:,}"),
    )
    lines_xml.append(
        _fmt_dual(
            "Repos",
            f"{stats['repos']:,}",
            "Stars",
            f"{stats['stars']:,}",
            line_chars,
            extra1=f"{{Contributed: {stats['contributed']:,}}}",
            right_w=stats_right_w,
        )
    )
    lines_xml.append(
        _fmt_dual(
            "Commits",
            f"{stats['commits']:,}",
            "Followers",
            f"{stats['followers']:,}",
            line_chars,
            right_w=stats_right_w,
        )
    )
    lines_xml.append(_fmt_loc(stats, line_chars))

    rx = 456
    row_w = 468
    info_fs = 14.8
    line_h = 21.8
    total_block_h = (len(lines_xml) - 1) * line_h
    y_start = (H - total_block_h) / 2.0 + 4.5

    text_nodes: list[str] = []
    for i, content in enumerate(lines_xml):
        if not content:
            continue
        yy = y_start + i * line_h
        text_nodes.append(
            f'<text x="{rx}" y="{yy:.1f}" textLength="{row_w}" '
            f'lengthAdjust="spacing">{content}</text>'
        )

    stops_xml = "\n      ".join(
        f'<stop offset="{off}" stop-color="{col}" stop-opacity="{op}"/>'
        for off, col, op in t["glow_stops"]
    )
    tier_css = "\n      ".join(
        f".t{i} {{ fill: {col}; }}" for i, col in enumerate(t["ascii_tiers"])
    )

    label = (
        f"ROHIT SHARMA ({USERNAME}) GitHub profile card: "
        f"{stats['repos']} repos, {stats['stars']} stars, "
        f"{stats['commits']} commits, {stats['loc']:,} lines of code"
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(label)}">
  <defs>
    <radialGradient id="lanternGlow-{theme_name}" cx="19%" cy="52%" r="48%">
      {stops_xml}
    </radialGradient>
    <style>
      .ascii {{
        font-family: Consolas, 'Liberation Mono', 'DejaVu Sans Mono', 'Courier New', monospace;
        font-size: {ascii_fs:.2f}px;
        font-weight: 500;
      }}
      {tier_css}
      .mono {{
        font-family: 'Cascadia Mono', 'SFMono-Regular', Menlo, Consolas, 'Liberation Mono', 'Courier New', monospace;
        font-size: {info_fs:.1f}px;
      }}
      .hdr {{ fill: {t["header"]}; font-weight: 600; }}
      .dot {{ fill: {t["dots"]}; }}
      .key {{ fill: {t["key"]}; }}
      .val {{ fill: {t["value"]}; }}
      .mut {{ fill: {t["muted"]}; }}
      .par {{ fill: {t["paren"]}; }}
      .add {{ fill: {t["add"]}; }}
      .del {{ fill: {t["del"]}; }}
    </style>
  </defs>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" ry="10" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <rect x="1" y="1" width="446" height="{H - 2}" rx="10" ry="10" fill="url(#lanternGlow-{theme_name})"/>
  <g class="ascii" xml:space="preserve">
    {ascii_xml}
  </g>
  <g class="mono" xml:space="preserve">
    {chr(10).join("    " + node for node in text_nodes)}
  </g>
</svg>
'''


def _rest_get(url: str, token: str, params: dict[str, Any] | None = None) -> Any:
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = requests.get(url, headers=headers, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def fetch_github_stats_rest(username: str, token: str) -> dict[str, int]:
    """Public-repo REST fallback when a repo-scoped GITHUB_TOKEN restricts GraphQL."""
    username_lower = username.lower()
    user = _rest_get(f"https://api.github.com/users/{username}", token)
    followers = int(user.get("followers") or 0)

    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = _rest_get(
            f"https://api.github.com/users/{username}/repos",
            token,
            params={"per_page": 100, "page": page, "type": "owner"},
        )
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    stars = sum(int(r.get("stargazers_count") or 0) for r in repos)
    commits = 0
    additions = 0
    deletions = 0

    for r in repos:
        full_name = r["full_name"]
        c_page = 1
        while True:
            try:
                c_batch = _rest_get(
                    f"https://api.github.com/repos/{full_name}/commits",
                    token,
                    params={"per_page": 100, "page": c_page},
                )
            except Exception as exc:
                print(f"[warn] Skipping REST commits for {full_name}: {exc}", file=sys.stderr)
                break
            if not c_batch:
                break
            for c in c_batch:
                login = ((c.get("author") or {}).get("login") or "").lower()
                email = (((c.get("commit") or {}).get("author") or {}).get("email") or "").lower()
                if login == username_lower or (email and email in {e.lower() for e in AUTHOR_EMAILS}):
                    commits += 1
                    try:
                        detail = _rest_get(f"https://api.github.com/repos/{full_name}/commits/{c['sha']}", token)
                        stats_obj = detail.get("stats") or {}
                        additions += int(stats_obj.get("additions") or 0)
                        deletions += int(stats_obj.get("deletions") or 0)
                    except Exception:
                        pass
            if len(c_batch) < 100:
                break
            c_page += 1

    return {
        "repos": len(repos),
        "contributed": len(repos),
        "stars": stars,
        "commits": commits,
        "followers": followers,
        "additions": additions,
        "deletions": deletions,
        "loc": additions - deletions,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate neofetch GitHub profile SVGs.")
    parser.add_argument(
        "--stats-json",
        type=Path,
        default=None,
        help="Optional local JSON file with stats (skips live GitHub API call).",
    )
    args = parser.parse_args()

    ascii_data = json.loads(ASCII_DATA_PATH.read_text(encoding="utf-8"))
    uptime = compute_uptime(BIRTHDATE)

    if args.stats_json:
        stats = json.loads(args.stats_json.read_text(encoding="utf-8"))
        if "loc" not in stats:
            stats["loc"] = stats["additions"] - stats["deletions"]
    else:
        token = os.environ.get("ACCESS_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
        if not token:
            print(
                "Error: set ACCESS_TOKEN or GITHUB_TOKEN (or pass --stats-json).",
                file=sys.stderr,
            )
            return 1
        try:
            stats = fetch_github_stats(USERNAME, token)
        except RuntimeError as exc:
            if "FORBIDDEN" in str(exc) or "Resource not accessible by integration" in str(exc):
                print(f"[info] GraphQL restricted for token scope, falling back to REST API: {exc}")
                stats = fetch_github_stats_rest(USERNAME, token)
            else:
                raise

    print(f"Stats for {USERNAME}: {stats}")
    print(f"Uptime (IST): {uptime}")

    for theme_name, theme_cfg in THEMES.items():
        svg = build_svg(theme_name, ascii_data, stats, uptime)
        out_path = REPO_DIR / theme_cfg["file"]
        out_path.write_text(svg, encoding="utf-8")
        print(f"Wrote {out_path.name} ({out_path.stat().st_size / 1024:.1f} KB)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
