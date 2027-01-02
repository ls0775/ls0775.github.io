#!/usr/bin/env python3
"""Pull-model Zensical documentation builder and publisher for ls0775.github.io.

Builds each registered repository's Zensical documentation site into
`docs/<repo-name>/` without modifying any other published directories.

Usage:
    python3 scripts/sync_docs.py [--local-root /path/to/repos] [--only repo1,repo2]
"""

from __future__ import annotations

import argparse
import html
import os
import shutil
import subprocess
import tempfile
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

SOURCE_OWNER = "ls0775"
SITE_ROOT = Path(__file__).resolve().parent.parent
DOCS_ROOT = SITE_ROOT / "docs"


@dataclass(frozen=True)
class DocsSite:
    repo: str
    branch: str
    section: str
    title: str
    tier_label: str
    description: str
    live_url: str
    blog_url: str
    token_env: str
    required_pages: tuple[str, ...]

    @property
    def output_dir(self) -> Path:
        return DOCS_ROOT / self.repo

    @property
    def docs_url(self) -> str:
        return f"/docs/{self.repo}/"


DOCS_SITES: tuple[DocsSite, ...] = (
    DocsSite(
        repo="budgetgovau.ls0775.com",
        branch="main",
        section="Australian Budget Simulator Trilogy",
        title="Budget Gov AU",
        tier_label="Federal Government",
        description="Australian Federal Budget Simulator (2026–27 MYEFO) specifications, reconciliation, schema, and Azure deployment.",
        live_url="https://budgetgovau.ls0775.com/",
        blog_url="/budgetgovau/",
        token_env="BUDGETGOVAU_REPO_TOKEN",
        required_pages=("index.html", "architecture/index.html", "data-schema/index.html"),
    ),
    DocsSite(
        repo="budgetnswgovau",
        branch="main",
        section="Australian Budget Simulator Trilogy",
        title="Budget NSW Gov AU",
        tier_label="NSW State Government",
        description="NSW Government Budget Simulator (2026–27 NSW Budget) specifications, COFOG reconciliation, schema, and Azure deployment.",
        live_url="https://budgetnswgovau.ls0775.com/",
        blog_url="/budgetnswgovau/",
        token_env="BUDGETNSWGOVAU_REPO_TOKEN",
        required_pages=("index.html", "architecture/index.html", "data-schema/index.html"),
    ),
    DocsSite(
        repo="budgetbaysidenswgovau",
        branch="main",
        section="Australian Budget Simulator Trilogy",
        title="Bayside Council Budget",
        tier_label="Local Government",
        description="Bayside Council (NSW) 2026–27 Operational Plan & Budget specifications, PDF reconciliation, OLG ratios, and Azure deployment.",
        live_url="https://baysidebudgetnswgovau.ls0775.com/",
        blog_url="/budgetbaysidenswgovau/",
        token_env="BUDGETBAYSIDE_REPO_TOKEN",
        required_pages=("index.html", "architecture/index.html", "data-schema/index.html"),
    ),
    DocsSite(
        repo="wheretolive.ls0775.com",
        branch="main",
        section="Apps & Platforms",
        title="Where to Live",
        tier_label="Geospatial App",
        description="Architecture, product requirements, and dev container docs for the East Coast Australia spatial filter.",
        live_url="https://wheretolive.ls0775.com/",
        blog_url="/wheretolive/",
        token_env="WHERETOLIVE_REPO_TOKEN",
        required_pages=("index.html", "architecture/index.html", "prd/index.html"),
    ),
    DocsSite(
        repo="linuxancestry.ls0775.com",
        branch="master",
        section="Apps & Platforms",
        title="Linux Ancestry",
        tier_label="Data Visualisation",
        description="Design docs, domain glossary, ADR, and process guides for the interactive Linux distribution family tree.",
        live_url="https://linuxancestry.ls0775.com/",
        blog_url="/linuxancestry/",
        token_env="LINUXANCESTRY_REPO_TOKEN",
        required_pages=("index.html", "design/index.html", "glossary/index.html"),
    ),
    DocsSite(
        repo="followthemoney.ls0775.com",
        branch="main",
        section="Apps & Platforms",
        title="Follow the Money",
        tier_label="Financial Visualisation",
        description="Architecture, data mapping, roadmap, and ASX/US Sankey diagram specifications.",
        live_url="https://followthemoney.ls0775.com/",
        blog_url="/followthemoney/",
        token_env="FOLLOWTHEMONEY_REPO_TOKEN",
        required_pages=("index.html", "architecture/index.html", "data-mapping/index.html"),
    ),
    DocsSite(
        repo="companydirectors.ls0775.com",
        branch="master",
        section="Apps & Platforms",
        title="Company Directors Australia",
        tier_label="Public Data Register",
        description="Architecture, ADRs, operational runbooks, and bug postmortems for the ASX directors register.",
        live_url="https://companydirectors.ls0775.com/",
        blog_url="/companydirectors/",
        token_env="COMPANYDIRECTORS_REPO_TOKEN",
        required_pages=("index.html", "architecture/index.html", "ADR/index.html"),
    ),
    DocsSite(
        repo="victoriapass.ls0775.com",
        branch="main",
        section="Apps & Platforms",
        title="Victoria Pass",
        tier_label="Timelapse Platform",
        description="Normative architecture, storage contracts, scraper, frontend/export, and CI/CD specifications.",
        live_url="https://victoriapass.ls0775.com/",
        blog_url="/victoriapass/",
        token_env="VICTORIAPASS_REPO_TOKEN",
        required_pages=("index.html", "01-architecture/index.html", "02-storage-and-data-contracts/index.html"),
    ),
)


def resolve_token(site: DocsSite) -> str | None:
    for env_name in (site.token_env, "HOMELAB_REPO_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    try:
        proc = subprocess.run(
            ["gh", "auth", "token"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        tok = proc.stdout.strip()
        return tok or None
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None


def clone_repo(site: DocsSite, dest: Path) -> None:
    token = resolve_token(site)
    if token:
        url = f"https://x-access-token:{token}@github.com/{SOURCE_OWNER}/{site.repo}.git"
    else:
        url = f"https://github.com/{SOURCE_OWNER}/{site.repo}.git"

    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    proc = subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", site.branch, url, str(dest)],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    if proc.returncode != 0:
        safe_stderr = proc.stderr.replace(token, "***") if token else proc.stderr
        raise RuntimeError(f"Failed to clone {SOURCE_OWNER}/{site.repo}: {safe_stderr.strip()}")


def validate_built_site(built_dir: Path, site: DocsSite) -> None:
    for rel in site.required_pages:
        target = built_dir / rel
        if not target.is_file() or target.stat().st_size == 0:
            raise RuntimeError(f"Built docs for {site.repo} missing or empty required page: {rel}")


def atomic_replace_dir(src_dir: Path, dst_dir: Path) -> None:
    dst_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = dst_dir.parent / f".{dst_dir.name}.tmp-{os.getpid()}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    shutil.copytree(src_dir, tmp_dir)

    backup_dir = dst_dir.parent / f".{dst_dir.name}.bak-{os.getpid()}"
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    try:
        if dst_dir.exists():
            dst_dir.rename(backup_dir)
        tmp_dir.rename(dst_dir)
    finally:
        if backup_dir.exists():
            shutil.rmtree(backup_dir)
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)


def build_site(site: DocsSite, repo_dir: Path, zensical_bin: str = "zensical") -> None:
    config_file = repo_dir / "zensical.toml"
    if not config_file.is_file():
        raise RuntimeError(f"Missing zensical.toml in {repo_dir}")

    proc = subprocess.run(
        [zensical_bin, "build", "--clean", "--strict", "-f", str(config_file)],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"zensical build failed for {site.repo}:\n{proc.stdout}\n{proc.stderr}".strip()
        )

    built_dir = repo_dir / "site"
    validate_built_site(built_dir, site)
    atomic_replace_dir(built_dir, site.output_dir)
    print(f"Published {site.repo} -> {site.output_dir.relative_to(SITE_ROOT)}/")


def render_docs_index_html(sites: tuple[DocsSite, ...] = DOCS_SITES) -> str:
    grouped: OrderedDict[str, list[DocsSite]] = OrderedDict()
    for site in sites:
        grouped.setdefault(site.section, []).append(site)

    sections_html = []
    for idx, (heading, group_sites) in enumerate(grouped.items(), start=1):
        items = []
        for site in group_sites:
            items.append(
                f"""                    <li>
                        <div class="project-title">
                            <a href="{html.escape(site.docs_url)}">{html.escape(site.title)}</a>
                            <span class="project-url">({html.escape(site.tier_label)})</span>
                        </div>
                        <span class="project-desc">{html.escape(site.description)}
                            <a href="{html.escape(site.live_url)}">Live app</a> ·
                            <a href="{html.escape(site.blog_url)}">Build journal</a> ·
                            <a href="https://github.com/{SOURCE_OWNER}/{html.escape(site.repo)}">Source</a>
                        </span>
                    </li>"""
            )
        sections_html.append(
            f"""            <section class="home-section" aria-labelledby="docs-heading-{idx}">
                <h2 id="docs-heading-{idx}">{html.escape(heading)}</h2>
                <ul class="projects">
{chr(10).join(items)}
                </ul>
            </section>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
    <meta name="description" content="Technical documentation and specifications built with Zensical for ls0775 projects.">
    <meta name="author" content="ls0775">
    <meta name="theme-color" content="#f6f4ef">
    <title>Documentation — ls0775.github.io</title>
    <link rel="icon" type="image/png" href="/favicon.png">
    <link rel="stylesheet" href="/style.css">
</head>

<body>
    <main class="home-grid">
        <header class="home-intro">
            <h1>Docs</h1>
            <p class="lead">Technical specifications and architecture docs built with <a href="https://github.com/zensical/zensical">Zensical</a>.</p>
            <nav class="elsewhere" aria-label="Navigation">
                <a href="/">Home</a>
                <a href="https://github.com/ls0775/" rel="me">GitHub</a>
            </nav>
        </header>

        <div class="home-sections">
{chr(10).join(sections_html)}
        </div>
    </main>
</body>

</html>
"""


def write_docs_index(sites: tuple[DocsSite, ...] = DOCS_SITES) -> None:
    DOCS_ROOT.mkdir(parents=True, exist_ok=True)
    index_path = DOCS_ROOT / "index.html"
    index_path.write_text(render_docs_index_html(sites), encoding="utf-8")
    print(f"Wrote {index_path.relative_to(SITE_ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and publish Zensical docs into docs/<repo>/")
    parser.add_argument(
        "--local-root",
        type=Path,
        default=None,
        help="Build from local sibling repository checkouts under this directory instead of cloning",
    )
    parser.add_argument(
        "--only",
        type=str,
        default=None,
        help="Comma-separated list of repo names to rebuild",
    )
    parser.add_argument(
        "--zensical-bin",
        type=str,
        default="zensical",
        help="Path or command name for zensical CLI",
    )
    args = parser.parse_args()

    selected = DOCS_SITES
    if args.only:
        wanted = {item.strip() for item in args.only.split(",") if item.strip()}
        selected = tuple(s for s in DOCS_SITES if s.repo in wanted)
        if not selected:
            raise SystemExit(f"No configured docs sites match --only={args.only!r}")

    with tempfile.TemporaryDirectory(prefix="zensical-sync-") as tmp:
        tmp_root = Path(tmp)
        for site in selected:
            if args.local_root is not None:
                repo_dir = args.local_root / site.repo
                if not repo_dir.is_dir():
                    raise RuntimeError(f"Local repo directory not found: {repo_dir}")
                build_site(site, repo_dir, zensical_bin=args.zensical_bin)
            else:
                clone_dir = tmp_root / site.repo
                clone_repo(site, clone_dir)
                build_site(site, clone_dir, zensical_bin=args.zensical_bin)

    write_docs_index(DOCS_SITES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
