"""Generate Light/Dark custom SVG assets for skyblueao77's GitHub Profile README."""

from __future__ import annotations

import json
import math
import os
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GITHUB_USERNAME", "skyblueao77")
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

THEMES = {
    "light": {
        "bg_start": "#ffffff",
        "bg_end": "#f6f8fa",
        "border": "#d0d7de",
        "text_primary": "#1f2328",
        "text_secondary": "#59636e",
        "text_muted": "#6e7781",
        "accent": "#0969da",
        "accent_soft": "#ddf4ff",
        "wave_1": "#0969da",
        "wave_2": "#1f883d",
        "grid": "#d0d7de",
        "bar_bg": "#eaeef2",
    },
    "dark": {
        "bg_start": "#0d1117",
        "bg_end": "#161b22",
        "border": "#30363d",
        "text_primary": "#e6edf3",
        "text_secondary": "#8b949e",
        "text_muted": "#6e7681",
        "accent": "#58a6ff",
        "accent_soft": "#1f6feb33",
        "wave_1": "#58a6ff",
        "wave_2": "#3fb950",
        "grid": "#30363d",
        "bar_bg": "#21262d",
    },
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
      }
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
    }
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        name
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
""".strip()


@dataclass
class ProfileStats:
    total_contributions: int
    commits: int
    pull_requests: int
    issues: int
    repositories: int
    stars: int
    top_languages: list[tuple[str, str, float]]


def _fetch_graphql(token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "skyblueao77-profile-svg-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_via_gh_cli() -> dict | None:
    try:
        res = subprocess.run(
            ["gh", "api", "graphql", "-F", f"login={USERNAME}", "-f", f"query={GRAPHQL_QUERY}"],
            capture_output=True,
            text=True,
            check=True,
            timeout=20,
        )
        return json.loads(res.stdout)
    except (FileNotFoundError, subprocess.SubprocessError, json.JSONDecodeError):
        return None


def fetch_profile_stats() -> ProfileStats:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    raw: dict | None = None
    if token:
        try:
            raw = _fetch_graphql(token)
        except (urllib.error.URLError, json.JSONDecodeError):
            raw = None
    if raw is None:
        raw = _fetch_via_gh_cli()

    if raw and "data" in raw and raw["data"].get("user"):
        user = raw["data"]["user"]
        contrib = user["contributionsCollection"]
        repos = user["repositories"]["nodes"]
        total_stars = sum(r.get("stargazerCount", 0) for r in repos)

        lang_sizes: dict[str, int] = {}
        lang_colors: dict[str, str] = {}
        for repo in repos:
            for edge in repo.get("languages", {}).get("edges", []):
                name = edge["node"]["name"]
                color = edge["node"].get("color") or "#8b949e"
                size = edge.get("size", 0)
                lang_sizes[name] = lang_sizes.get(name, 0) + size
                lang_colors[name] = color

        total_bytes = sum(lang_sizes.values()) or 1
        sorted_langs = sorted(lang_sizes.items(), key=lambda x: x[1], reverse=True)
        top_5 = sorted_langs[:5]
        other_bytes = sum(size for _, size in sorted_langs[5:])

        top_languages: list[tuple[str, str, float]] = [
            (name, lang_colors[name], (size / total_bytes) * 100.0) for name, size in top_5
        ]
        if other_bytes > 0:
            top_languages.append(("Other", "#8b949e", (other_bytes / total_bytes) * 100.0))

        return ProfileStats(
            total_contributions=contrib["contributionCalendar"]["totalContributions"],
            commits=contrib["totalCommitContributions"],
            pull_requests=contrib["totalPullRequestContributions"],
            issues=contrib["totalIssueContributions"],
            repositories=user["repositories"]["totalCount"],
            stars=total_stars,
            top_languages=top_languages,
        )

    raise RuntimeError("Failed to fetch live GitHub profile statistics via GraphQL API or gh CLI.")


def _wave_path(
    width: int, height: int, y_base: float, amp: float, freq: float, phase: float
) -> str:
    points = []
    step = 12
    for x in range(0, width + step, step):
        y = y_base + amp * math.sin(2 * math.pi * freq * (x / width) + phase)
        points.append(f"{x},{y:.1f}")
    return f"M 0,{y_base:.1f} L " + " L ".join(points) + f" L {width},{height} L 0,{height} Z"


def _contour_lines(width: int) -> str:
    lines = []
    for idx, offset in enumerate(range(-10, 80, 18)):
        pts = []
        for x in range(440, width + 16, 16):
            t = (x - 440) / 400.0
            y = (
                42
                + offset
                + 16 * math.sin(t * math.pi * 2.1 + idx * 0.55)
                + 7 * math.cos(t * math.pi * 3.4 - idx * 0.3)
            )
            pts.append(f"{x},{y:.1f}")
        opacity = 0.28 - idx * 0.035
        lines.append(
            f'<path d="M {" L ".join(pts)}" fill="none" stroke="url(#contourGrad)" '
            f'stroke-width="1.2" stroke-opacity="{max(opacity, 0.08):.2f}" />'
        )
    return "\n    ".join(lines)


SANS_FONT = (
    '-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", "Noto Sans JP", '
    '"Hiragino Sans", "Hiragino Kaku Gothic ProN", "Yu Gothic UI", "Meiryo", '
    "Helvetica, Arial, sans-serif"
)
MONO_FONT = 'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace'


def render_hero_svg(theme_name: str) -> str:
    t = THEMES[theme_name]
    width, height = 840, 224

    grid_lines = []
    for x in range(40, width, 40):
        grid_lines.append(
            f'<line x1="{x}" y1="0" x2="{x}" y2="{height}" '
            f'stroke="{t["grid"]}" stroke-width="0.6" stroke-opacity="0.32" />'
        )
    for y in range(35, height, 35):
        grid_lines.append(
            f'<line x1="0" y1="{y}" x2="{width}" y2="{y}" '
            f'stroke="{t["grid"]}" stroke-width="0.6" stroke-opacity="0.32" />'
        )

    wave1 = _wave_path(width, height, 184, 9, 2.0, 0.0)
    wave2 = _wave_path(width, height, 196, 7, 2.5, 1.4)
    contours = _contour_lines(width)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"
  viewBox="0 0 {width} {height}" role="img"
  aria-label="skyblueao77 — Civil Engineering × Software, AI &amp; GIS">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t["bg_start"]}" />
      <stop offset="100%" stop-color="{t["bg_end"]}" />
    </linearGradient>
    <linearGradient id="contourGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["wave_1"]}" />
      <stop offset="100%" stop-color="{t["wave_2"]}" />
    </linearGradient>
    <clipPath id="cardClip">
      <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" />
    </clipPath>
    <style>
      .title {{
        font-family: {SANS_FONT};
        font-size: 34px;
        font-weight: 700;
        fill: {t["text_primary"]};
        letter-spacing: -0.5px;
      }}
      .subtitle {{
        font-family: {SANS_FONT};
        font-size: 16px;
        font-weight: 600;
        fill: {t["accent"]};
      }}
      .tagline {{
        font-family: {MONO_FONT};
        font-size: 12px;
        fill: {t["text_secondary"]};
      }}
      .tagline-ja {{
        font-family: {SANS_FONT};
        font-size: 12px;
        fill: {t["text_secondary"]};
      }}
      .badge-text {{
        font-family: {MONO_FONT};
        font-size: 10.5px;
        font-weight: 600;
        fill: {t["accent"]};
      }}
      @keyframes floatSlow {{
        0%, 100% {{ transform: translateY(0px); }}
        50% {{ transform: translateY(-4px); }}
      }}
      @keyframes pulseNode {{
        0%, 100% {{ opacity: 0.45; r: 3; }}
        50% {{ opacity: 1; r: 4.5; }}
      }}
      .wave-anim-1 {{ animation: floatSlow 7s ease-in-out infinite; }}
      .wave-anim-2 {{ animation: floatSlow 9s ease-in-out infinite reverse; }}
      .node-pulse {{ animation: pulseNode 3.6s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .wave-anim-1, .wave-anim-2, .node-pulse {{ animation: none; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#cardClip)">
    <rect width="{width}" height="{height}" fill="url(#bgGrad)" />
    <g>{"".join(grid_lines)}</g>

    <!-- Topographic contour lines (GIS / Civil Engineering motif) -->
    {contours}
    <circle cx="632" cy="72" r="3" fill="{t["wave_1"]}" class="node-pulse" />
    <circle cx="728" cy="96" r="3" fill="{t["wave_2"]}" class="node-pulse" />
    <circle cx="548" cy="110" r="3" fill="{t["wave_1"]}" class="node-pulse" />

    <!-- Hydrological waves -->
    <path d="{wave1}" fill="{t["wave_1"]}" fill-opacity="0.09" class="wave-anim-1" />
    <path d="{wave2}" fill="{t["wave_2"]}" fill-opacity="0.08" class="wave-anim-2" />

    <!-- Header content -->
    <g transform="translate(36, 34)">
      <rect x="0" y="0" width="292" height="22" rx="11"
        fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-opacity="0.35" />
      <text x="12" y="15" class="badge-text">CIVIL ENGINEERING × SOFTWARE · AI · GIS</text>

      <text x="0" y="60" class="title">skyblueao77</text>
      <text x="0" y="88" class="subtitle">
        Civil Engineering × Python, TypeScript, GeoAI &amp; Rust
      </text>
      <text x="0" y="114" class="tagline">
        Numerical Simulation  •  GeoAI &amp; Disaster GIS  •  Interactive Learning Systems
      </text>
      <text x="0" y="136" class="tagline-ja">
        土木工学 × 数値シミュレーション・防災GIS / GeoAI・インタラクティブ学習基盤
      </text>
    </g>
  </g>

  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12"
    fill="none" stroke="{t["border"]}" />
</svg>
"""


def render_stats_svg(theme_name: str, stats: ProfileStats) -> str:
    t = THEMES[theme_name]
    width, height = 840, 196

    metrics = [
        ("Contributions (1y)", f"{stats.total_contributions:,}"),
        ("Commits", f"{stats.commits:,}"),
        ("Pull Requests", f"{stats.pull_requests:,}"),
        ("Issues", f"{stats.issues:,}"),
        ("Public Repos", f"{stats.repositories:,}"),
        ("Stars Earned", f"{stats.stars:,}"),
    ]

    metric_items = []
    for idx, (label, val) in enumerate(metrics):
        col = idx % 2
        row = idx // 2
        x = 28 + col * 186
        y = 66 + row * 40
        metric_items.append(
            f'<text x="{x}" y="{y}" class="metric-label">{escape(label)}</text>'
            f'<text x="{x}" y="{y + 18}" class="metric-value">{escape(val)}</text>'
        )

    bar_x = 436
    bar_y = 62
    bar_w = 372
    bar_h = 10

    visible_langs = [(name, color, pct) for name, color, pct in stats.top_languages if pct > 0]
    raw_widths = [max((pct / 100.0) * bar_w, 2.0) for _, _, pct in visible_langs]
    raw_total = sum(raw_widths) or 1.0
    norm_widths = [(w / raw_total) * bar_w for w in raw_widths]

    bar_segments = []
    cur_x = float(bar_x)
    for idx, ((name, color, pct), norm_w) in enumerate(
        zip(visible_langs, norm_widths, strict=True)
    ):
        seg_w = (bar_x + bar_w - cur_x) if idx == len(visible_langs) - 1 else round(norm_w, 1)
        seg_w = max(seg_w, 0.0)
        bar_segments.append(
            f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" '
            f'fill="{escape(color)}" ><title>{escape(name)}: {pct:.1f}%</title></rect>'
        )
        cur_x += seg_w

    legend_items = []
    for idx, (name, color, pct) in enumerate(stats.top_languages):
        col = idx % 2
        row = idx // 2
        lx = 436 + col * 190
        ly = 98 + row * 26
        legend_items.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{escape(color)}" />'
            f'<text x="{lx + 16}" y="{ly}" class="lang-name">{escape(name)}</text>'
            f'<text x="{lx + 178}" y="{ly}" text-anchor="end" class="lang-pct">{pct:.1f}%</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"
  viewBox="0 0 {width} {height}" role="img"
  aria-label="skyblueao77 GitHub Stats and Top Languages">
  <defs>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" />
    </clipPath>
    <style>
      .card-title {{
        font-family: {SANS_FONT};
        font-size: 14px;
        font-weight: 600;
        fill: {t["text_primary"]};
      }}
      .metric-label {{
        font-family: {SANS_FONT};
        font-size: 11.5px;
        fill: {t["text_secondary"]};
      }}
      .metric-value {{
        font-family: {MONO_FONT};
        font-size: 15px;
        font-weight: 700;
        fill: {t["text_primary"]};
      }}
      .lang-name {{
        font-family: {SANS_FONT};
        font-size: 12px;
        font-weight: 500;
        fill: {t["text_primary"]};
      }}
      .lang-pct {{
        font-family: {MONO_FONT};
        font-size: 11.5px;
        fill: {t["text_secondary"]};
      }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12"
    fill="{t["bg_start"]}" stroke="{t["border"]}" />
  <line x1="412" y1="20" x2="412" y2="{height - 20}" stroke="{t["border"]}" stroke-width="1" />

  <!-- Left column: GitHub Activity -->
  <text x="28" y="36" class="card-title">GitHub Activity / 活動実績</text>
  {"".join(metric_items)}

  <!-- Right column: Top Languages -->
  <text x="436" y="36" class="card-title">Top Languages / 主要言語 (Public)</text>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{t["bar_bg"]}" />
  <g clip-path="url(#barClip)">
    {"".join(bar_segments)}
  </g>
  {"".join(legend_items)}
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    stats = fetch_profile_stats()

    for theme in ("light", "dark"):
        (ASSETS_DIR / f"hero-{theme}.svg").write_text(render_hero_svg(theme), encoding="utf-8")
        (ASSETS_DIR / f"stats-{theme}.svg").write_text(
            render_stats_svg(theme, stats), encoding="utf-8"
        )

    print(f"Generated SVG assets in {ASSETS_DIR} for {USERNAME}.")


if __name__ == "__main__":
    main()
