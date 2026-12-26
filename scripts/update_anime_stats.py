from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "assets" / "anime-stats.svg"
USERNAME = os.getenv("GITHUB_USERNAME", "kumi369")
TOKEN = os.getenv("GITHUB_TOKEN")


@dataclass
class Stats:
    total_stars: int
    year_commits: int
    total_prs: int
    total_issues: int
    contributed_repos: int
    year_label: int
    updated_label: str


def github_graphql(query: str, variables: dict) -> dict:
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is required to update anime stats.")

    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    request = Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-anime-stats-updater",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        message = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API request failed: {message}") from exc

    if payload.get("errors"):
        raise RuntimeError(f"GitHub API returned errors: {payload['errors']}")

    return payload["data"]


def fetch_total_stars() -> int:
    query = """
    query($username: String!, $cursor: String) {
      user(login: $username) {
        repositories(
          ownerAffiliations: OWNER
          isFork: false
          first: 100
          after: $cursor
          privacy: PUBLIC
        ) {
          nodes {
            stargazerCount
          }
          pageInfo {
            hasNextPage
            endCursor
          }
        }
      }
    }
    """

    cursor = None
    total = 0

    while True:
        data = github_graphql(query, {"username": USERNAME, "cursor": cursor})
        repositories = data["user"]["repositories"]
        total += sum(repo["stargazerCount"] for repo in repositories["nodes"])

        if not repositories["pageInfo"]["hasNextPage"]:
            return total

        cursor = repositories["pageInfo"]["endCursor"]


def fetch_contribution_stats() -> Stats:
    now = datetime.now(timezone.utc)
    year_start = datetime(now.year, 1, 1, tzinfo=timezone.utc).isoformat()
    year_end = datetime(now.year + 1, 1, 1, tzinfo=timezone.utc).isoformat()

    query = """
    query($username: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $username) {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoriesWithContributedCommits
        }
      }
    }
    """

    data = github_graphql(
        query,
        {"username": USERNAME, "from": year_start, "to": year_end},
    )
    contributions = data["user"]["contributionsCollection"]

    return Stats(
        total_stars=fetch_total_stars(),
        year_commits=contributions["totalCommitContributions"],
        total_prs=contributions["totalPullRequestContributions"],
        total_issues=contributions["totalIssueContributions"],
        contributed_repos=contributions["totalRepositoriesWithContributedCommits"],
        year_label=now.year,
        updated_label=now.strftime("%d %b %Y %H:%M UTC"),
    )


def build_svg(stats: Stats) -> str:
    font = 'font-family="Segoe UI, Helvetica, Arial, sans-serif"'
    tiles = [
        (stats.year_commits, f"commits in {stats.year_label}"),
        (stats.contributed_repos, "repos worked on"),
        (stats.total_stars, "stars earned"),
    ]
    cells = "".join(
        f'''<text x="{48 + i * 200}" y="172" fill="#FFFFFF" {font} font-size="72" font-weight="800">{value}</text>
  <text x="{50 + i * 200}" y="206" fill="#A5D3C3" {font} font-size="20">{label}</text>'''
        for i, (value, label) in enumerate(tiles)
    )
    return f"""<svg width="920" height="280" viewBox="0 0 920 280" fill="none" xmlns="http://www.w3.org/2000/svg" role="img">
  <title>GitHub activity</title>
  <style>
    .bob {{ animation: bob 3s ease-in-out infinite alternate }}
    .eye {{ transform-box: fill-box; transform-origin: center; animation: blink 4.5s infinite }}
    .arm {{ transform-origin: 142px 152px; animation: wave 1.1s ease-in-out infinite alternate }}
    @keyframes bob {{ to {{ transform: translateY(-7px) }} }}
    @keyframes blink {{ 0%, 93%, 100% {{ transform: scaleY(1) }} 96% {{ transform: scaleY(.1) }} }}
    @keyframes wave {{ from {{ transform: rotate(-10deg) }} to {{ transform: rotate(12deg) }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important }} }}
  </style>
  <clipPath id="c"><rect width="920" height="280" rx="14"/></clipPath>
  <g clip-path="url(#c)">
  <rect width="920" height="280" fill="#06332D"/>
  <circle cx="782" cy="300" r="190" fill="#0C5546"/>
  <text x="48" y="66" fill="#F3B61F" {font} font-size="26" font-weight="700">Still building</text>
  {cells}
  <g transform="translate(670 40)"><g class="bob">
    <path d="M62 14L90 34L78 0L62 14Z" fill="#5B7CFA"/>
    <path d="M162 14L134 34L146 0L162 14Z" fill="#5B7CFA"/>
    <path d="M78 150C78 138 94 132 112 132C130 132 146 138 146 150L156 260H68L78 150Z" fill="#F3B61F"/>
    <path d="M84 146L64 206" stroke="#7AA2FF" stroke-width="12" stroke-linecap="round"/>
    <g class="arm"><path d="M142 152L194 112" stroke="#7AA2FF" stroke-width="12" stroke-linecap="round"/><circle cx="198" cy="108" r="10" fill="#F8D4D8"/></g>
    <path d="M56 78C56 42 82 18 112 18C142 18 168 42 168 78V122H56V78Z" fill="#7AA2FF"/>
    <path d="M70 84C84 80 96 72 102 60C114 76 134 82 154 84V104C154 130 134 142 112 142C90 142 70 130 70 104V84Z" fill="#F8D4D8"/>
    <ellipse class="eye" cx="93" cy="102" rx="6" ry="10" fill="#1E293B"/>
    <ellipse class="eye" cx="131" cy="102" rx="6" ry="10" fill="#1E293B"/>
    <path d="M106 120C110 124 114 124 118 120" stroke="#1E293B" stroke-width="3.5" stroke-linecap="round"/>
    <circle cx="82" cy="118" r="7" fill="#F17FA6" fill-opacity="0.6"/>
    <circle cx="142" cy="118" r="7" fill="#F17FA6" fill-opacity="0.6"/>
  </g></g>
  <text x="50" y="250" fill="#7FB5A4" {font} font-size="15">Updated {stats.updated_label}</text>
  </g>
</svg>
"""


def main() -> None:
    stats = fetch_contribution_stats()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(build_svg(stats), encoding="utf-8")
    print(f"Updated {OUTPUT_PATH} for {USERNAME}.")


if __name__ == "__main__":
    main()
