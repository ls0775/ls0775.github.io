#!/usr/bin/env python3
"""Sync and publish the site's blog series from their source repositories."""

from __future__ import annotations

import base64
import datetime as dt
import html
import json
import os
import posixpath
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, replace
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SOURCE_OWNER = "ls0775"
API_BASE = "https://api.github.com"
SITE_ROOT = Path(__file__).resolve().parent.parent
HOMELAB_ROOT = SITE_ROOT / "homelab"
OPENSHIFTLOCAL_ROOT = SITE_ROOT / "openshiftlocal"
WHERETOLIVE_ROOT = SITE_ROOT / "wheretolive"
LINUXANCESTRY_ROOT = SITE_ROOT / "linuxancestry"
FOLLOWTHEMONEY_ROOT = SITE_ROOT / "followthemoney"
COMPANYDIRECTORS_ROOT = SITE_ROOT / "companydirectors"
VICTORIAPASS_ROOT = SITE_ROOT / "victoriapass"
BUDGETGOVAU_ROOT = SITE_ROOT / "budgetgovau"
BUDGETNSWGOVAU_ROOT = SITE_ROOT / "budgetnswgovau"
TUNING_1VD_ROOT = SITE_ROOT / "tuning-1vd-ftv"
PDFSCANS_ROOT = SITE_ROOT / "pdfscans-cleanup"
BLOG_ROOT = SITE_ROOT / "blog"

HOMELAB_SUPPLEMENTAL_POSTS: tuple[dict[str, Any], ...] = ()

CALENDAR_ROW_RE = re.compile(
    r"^\|\s*(\d+)\s*\|\s*\[(.+?)\]\(\./(post-\d{2}[^)]+\.md)\)\s*\|(?:\s*[^|]*\|)?\s*(\d{4}-\d{2}-\d{2})\s*\|$"
)
TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
TAGS_RE = re.compile(r"^\*\*Tags:\*\*\s*(.+?)\s*$", re.MULTILINE)
POST_LINK_RE = re.compile(r"\(\./(post-\d{2}[^)]+)\.md\)")
REL_DOC_LINK_RE = re.compile(r"\]\((\.\./[^)#\s]+)(#[^)\s]+)?\)")
IMAGE_SUFFIXES = {".avif", ".bmp", ".gif", ".ico", ".jpeg", ".jpg", ".png", ".svg", ".webp"}


@dataclass(frozen=True)
class BlogSeries:
    slug_id: str
    repo: str
    branch: str
    source_blog_root: str
    output_dir: Path
    url_prefix: str
    index_page_title: str
    post_title_suffix: str
    heading: str
    intro_html: str
    index_back_href: str
    index_back_label: str
    post_back_href: str
    post_back_label: str
    primary_token_env: str
    fallback_token_envs: tuple[str, ...]
    supplemental_posts: tuple[dict[str, Any], ...] = ()
    required: bool = True
    reading_order: bool = False
    post_redirects: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Post:
    number: int
    title: str
    source_filename: str
    publish_date: dt.date
    markdown: str
    url_prefix: str
    tags: tuple[str, ...] = ()
    read_minutes: int = 1

    @property
    def slug(self) -> str:
        return Path(self.source_filename).stem

    @property
    def url(self) -> str:
        return f"{self.url_prefix}/{self.slug}/"

    @property
    def date_label(self) -> str:
        return f"{self.publish_date.day} {self.publish_date.strftime('%B %Y')}"


SERIES_CONFIGS: tuple[BlogSeries, ...] = (
    BlogSeries(
        slug_id="homelab",
        repo="homelab",
        branch=os.getenv("HOMELAB_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=HOMELAB_ROOT,
        url_prefix="/homelab",
        index_page_title="Homelab | ls0775",
        post_title_suffix="Homelab | ls0775",
        heading="Homelab",
        intro_html=(
            "Notes from building and operating my homelab. "
            'Side-lab notes live at <a href="/openshiftlocal/">OpenShift Local</a>.'
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/homelab/",
        post_back_label="Homelab",
        primary_token_env="HOMELAB_REPO_TOKEN",
        fallback_token_envs=("GH_TOKEN", "GITHUB_TOKEN"),
        supplemental_posts=HOMELAB_SUPPLEMENTAL_POSTS,
        required=True,
    ),
    BlogSeries(
        slug_id="openshiftlocal",
        repo="OpenShiftLocal",
        branch=os.getenv("OPENSHIFTLOCAL_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=OPENSHIFTLOCAL_ROOT,
        url_prefix="/openshiftlocal",
        index_page_title="OpenShift Local | ls0775",
        post_title_suffix="OpenShift Local | ls0775",
        heading="OpenShift Local",
        intro_html=(
            "Side-lab notes on bare-metal RHEL and Red Hat OpenShift Local, "
            'spun out from the <a href="/homelab/">homelab notes</a>.'
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/openshiftlocal/",
        post_back_label="OpenShift Local",
        primary_token_env="OPENSHIFTLOCAL_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        supplemental_posts=(),
        required=False,
    ),
    BlogSeries(
        slug_id="wheretolive",
        repo="wheretolive.ls0775.com",
        branch=os.getenv("WHERETOLIVE_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=WHERETOLIVE_ROOT,
        url_prefix="/wheretolive",
        index_page_title="wheretolive | ls0775",
        post_title_suffix="wheretolive | ls0775",
        heading="wheretolive",
        intro_html=(
            'Notes from building <a href="https://wheretolive.ls0775.com/">wheretolive.ls0775.com</a>, '
            "a spatial filter across East Coast Australia."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/wheretolive/",
        post_back_label="wheretolive",
        primary_token_env="WHERETOLIVE_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        supplemental_posts=(),
        required=False,
    ),
    BlogSeries(
        slug_id="linuxancestry",
        repo="linuxancestry.ls0775.com",
        branch=os.getenv("LINUXANCESTRY_REF", "master"),
        source_blog_root="docs/blogs",
        output_dir=LINUXANCESTRY_ROOT,
        url_prefix="/linuxancestry",
        index_page_title="Linux Ancestry | ls0775",
        post_title_suffix="Linux Ancestry | ls0775",
        heading="Linux Ancestry",
        intro_html=(
            'Notes from building <a href="https://linuxancestry.ls0775.com/">linuxancestry.ls0775.com</a>, '
            "an interactive family tree of Linux distributions from 1991 to now."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/linuxancestry/",
        post_back_label="Linux Ancestry",
        primary_token_env="LINUXANCESTRY_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        supplemental_posts=(),
        required=False,
    ),
    BlogSeries(
        slug_id="followthemoney",
        repo="followthemoney.ls0775.com",
        branch=os.getenv("FOLLOWTHEMONEY_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=FOLLOWTHEMONEY_ROOT,
        url_prefix="/followthemoney",
        index_page_title="Follow the Money | ls0775",
        post_title_suffix="Follow the Money | ls0775",
        heading="Follow the Money",
        intro_html=(
            'Notes from building <a href="https://followthemoney.ls0775.com/">followthemoney.ls0775.com</a>, '
            "turning ASX and US income statements into interactive Sankey diagrams."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/followthemoney/",
        post_back_label="Follow the Money",
        primary_token_env="FOLLOWTHEMONEY_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        supplemental_posts=(),
        required=False,
    ),
    BlogSeries(
        slug_id="companydirectors",
        repo="companydirectors.ls0775.com",
        branch=os.getenv("COMPANYDIRECTORS_REF", "master"),
        source_blog_root="docs/blogs",
        output_dir=COMPANYDIRECTORS_ROOT,
        url_prefix="/companydirectors",
        index_page_title="Company Directors Australia | ls0775",
        post_title_suffix="Company Directors Australia | ls0775",
        heading="Company Directors Australia",
        intro_html=(
            'Notes on <a href="https://companydirectors.ls0775.com/">Company Directors Australia</a>, '
            "the public record of ASX-listed company boards, and the governance questions it raises."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/companydirectors/",
        post_back_label="Company Directors Australia",
        primary_token_env="COMPANYDIRECTORS_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        required=False,
    ),
    BlogSeries(
        slug_id="victoriapass",
        repo="victoriapass.ls0775.com",
        branch=os.getenv("VICTORIAPASS_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=VICTORIAPASS_ROOT,
        url_prefix="/victoriapass",
        index_page_title="Victoria Pass | ls0775",
        post_title_suffix="Victoria Pass | ls0775",
        heading="Victoria Pass",
        intro_html=(
            'Notes from building <a href="https://victoriapass.ls0775.com/">Victoria Pass Timelapse</a>, '
            "a viewer and archive for the NSW Victoria Pass traffic camera."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/victoriapass/",
        post_back_label="Victoria Pass",
        primary_token_env="VICTORIAPASS_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        required=False,
    ),
    BlogSeries(
        slug_id="budgetgovau",
        repo="budgetgovau.ls0775.com",
        branch=os.getenv("BUDGETGOVAU_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=BUDGETGOVAU_ROOT,
        url_prefix="/budgetgovau",
        index_page_title="Budget Gov AU | ls0775",
        post_title_suffix="Budget Gov AU | ls0775",
        heading="Budget Gov AU",
        intro_html=(
            'Notes from building <a href="https://budgetgovau.ls0775.com/">Budget Gov AU</a>, '
            "an Australian federal budget simulator based on the 2026–27 MYEFO."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/budgetgovau/",
        post_back_label="Budget Gov AU",
        primary_token_env="BUDGETGOVAU_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        required=False,
    ),
    BlogSeries(
        slug_id="budgetnswgovau",
        repo="budgetnswgovau",
        branch=os.getenv("BUDGETNSWGOVAU_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=BUDGETNSWGOVAU_ROOT,
        url_prefix="/budgetnswgovau",
        index_page_title="Budget NSW Gov AU | ls0775",
        post_title_suffix="Budget NSW Gov AU | ls0775",
        heading="Budget NSW Gov AU",
        intro_html=(
            'Notes from building <a href="https://budgetnswgovau.ls0775.com/">Budget NSW Gov AU</a>, '
            "a New South Wales Government budget simulator based on the 2026–27 NSW Budget."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/budgetnswgovau/",
        post_back_label="Budget NSW Gov AU",
        primary_token_env="BUDGETNSWGOVAU_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        required=False,
    ),
    BlogSeries(
        slug_id="tuning",
        repo="tuning-1VD-FTV",
        branch=os.getenv("TUNING_1VD_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=TUNING_1VD_ROOT,
        url_prefix="/tuning-1vd-ftv",
        index_page_title="1VD-FTV Tuning | ls0775",
        post_title_suffix="1VD-FTV Tuning | ls0775",
        heading="1VD-FTV Tuning",
        intro_html=(
            "A LandCruiser 200 build journal, from the stock road test to Stage 2. "
            "Start with the baseline, then follow each step in order. "
            "Dates follow the road-test records in Git."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/tuning-1vd-ftv/",
        post_back_label="1VD-FTV Tuning",
        primary_token_env="TUNING_1VD_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        supplemental_posts=(),
        required=False,
        reading_order=True,
        post_redirects=(
            ("post-01-building-a-data-driven-tuning-workflow-for-the-1vd-ftv", "post-01-stock-baseline"),
            ("post-02-dialing-in-the-ab60f-lockup-and-shift-schedules", "post-03-converter-lockup"),
            ("post-03-monitoring-egr-intake-fouling-and-no-egt-boost-limits", "post-05-boost#user-content-what-the-log-can-tell-me-about-egr-and-heat"),
            ("post-04-testing-step-4-boost-and-why-i-held-step-5-fueling", "post-05-boost"),
        ),
    ),
    BlogSeries(
        slug_id="pdfscans",
        repo="pdfscans-cleanup",
        branch=os.getenv("PDFSCANS_REF", "main"),
        source_blog_root="docs/blogs",
        output_dir=PDFSCANS_ROOT,
        url_prefix="/pdfscans-cleanup",
        index_page_title="PDF Scans Cleanup | ls0775",
        post_title_suffix="PDF Scans Cleanup | ls0775",
        heading="PDF Scans Cleanup",
        intro_html=(
            "Notes from building a local Python CLI that uses PyMuPDF, Tesseract OCR, "
            "and Claude to rename and sort messy PDF archives."
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/pdfscans-cleanup/",
        post_back_label="PDF Scans Cleanup",
        primary_token_env="PDFSCANS_REPO_TOKEN",
        fallback_token_envs=("HOMELAB_REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"),
        supplemental_posts=(),
        required=False,
    ),
)


def _read_cli_token() -> str | None:
    try:
        result = subprocess.run(
            ["gh", "auth", "token"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.SubprocessError, FileNotFoundError):
        return None
    token = result.stdout.strip()
    return token or None


def _resolve_series_token(series: BlogSeries) -> tuple[str, bool]:
    """Return (token, has_dedicated_token)."""
    primary = os.getenv(series.primary_token_env, "").strip()
    if primary:
        return primary, True

    for env_name in series.fallback_token_envs:
        candidate = os.getenv(env_name, "").strip()
        if candidate:
            return candidate, False

    cli_token = _read_cli_token()
    if cli_token:
        return cli_token, False

    raise RuntimeError(
        f"No GitHub token available for {series.repo}. Set {series.primary_token_env}, "
        "GH_TOKEN, or authenticate with `gh auth login`."
    )


def _api_request(
    token: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    raw: bool = False,
) -> Any:
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=body,
        method=method,
        headers={
            "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req) as response:
            raw_body = response.read()
            if raw:
                return raw_body
            if "application/json" in response.headers.get("Content-Type", ""):
                return json.loads(raw_body)
            return raw_body.decode("utf-8")
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API {method} {path} failed: {exc.code} {details}") from exc


def _repo_file_endpoint(repo: str, branch: str, repo_path: str) -> str:
    return (
        f"/repos/{SOURCE_OWNER}/{repo}/contents/{urllib.parse.quote(repo_path)}"
        f"?{urllib.parse.urlencode({'ref': branch})}"
    )


def _fetch_repo_file(token: str, repo: str, branch: str, repo_path: str) -> str:
    result = _api_request(token, _repo_file_endpoint(repo, branch, repo_path))
    if result.get("encoding") != "base64":
        raise RuntimeError(f"Unexpected encoding for {repo}/{repo_path}: {result.get('encoding')}")
    raw = base64.b64decode(result["content"])
    return raw.decode("utf-8")


def _render_markdown(token: str, repo: str, markdown: str) -> str:
    result = _api_request(
        token,
        "/markdown",
        method="POST",
        payload={"text": markdown, "mode": "gfm", "context": f"{SOURCE_OWNER}/{repo}"},
    )
    if not isinstance(result, str):
        raise RuntimeError("Unexpected markdown render response from GitHub API.")
    return result


def _repo_image_path(series: BlogSeries, post: Post, url: str) -> str | None:
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    path = urllib.parse.unquote(parts.path)
    if parts.scheme or parts.netloc:
        if parts.scheme not in ("https", "http", ""):
            return None
        repo = f"/{SOURCE_OWNER}/{series.repo}"
        if parts.netloc.lower() == "github.com":
            prefixes = (f"{repo}/blob/{series.branch}/", f"{repo}/raw/{series.branch}/")
        elif parts.netloc.lower() == "raw.githubusercontent.com":
            prefixes = (f"{repo}/{series.branch}/", f"{repo}/refs/heads/{series.branch}/")
        else:
            return None
        prefix = next((prefix for prefix in prefixes if path.startswith(prefix)), None)
        if prefix is None:
            return None
        path = path[len(prefix):]
    elif path.startswith("/"):
        path = path.lstrip("/")
    elif path:
        post_source = posixpath.join(series.source_blog_root, post.source_filename)
        path = posixpath.join(posixpath.dirname(post_source), path)

    path = posixpath.normpath(path)
    if path.startswith(("../", "/")) or "\\" in path or "\0" in path:
        return None
    return path if Path(path).suffix.lower() in IMAGE_SUFFIXES else None


class _ImageTagParser(HTMLParser):
    def __init__(self, rendered: str) -> None:
        super().__init__(convert_charrefs=False)
        self.line_starts = [0] + [m.end() for m in re.finditer("\n", rendered)]
        self.tags: list[tuple[int, str, str, list[tuple[str, str | None]]]] = []
        self.feed(rendered)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("a", "img"):
            line, column = self.getpos()
            original = self.get_starttag_text()
            if original is not None:
                self.tags.append((self.line_starts[line - 1] + column, original, tag, attrs))


def _localize_images(
    rendered: str, series: BlogSeries, post: Post
) -> tuple[str, set[str]]:
    tags = _ImageTagParser(rendered).tags
    image_paths = {
        path
        for _, _, tag, attrs in tags
        if tag == "img"
        for name, url in attrs
        if name == "src" and url and (path := _repo_image_path(series, post, url))
    }
    if not image_paths:
        return rendered, image_paths

    pieces: list[str] = []
    cursor = 0
    for offset, original, tag, attrs in tags:
        target = "src" if tag == "img" else "href"
        url = dict(attrs).get(target)
        if not url:
            continue
        path = _repo_image_path(series, post, url)
        if path is None or path not in image_paths:
            continue
        parts = urllib.parse.urlsplit(url)
        local = urllib.parse.urlunsplit(
            ("", "", f"{series.url_prefix}/assets/{urllib.parse.quote(path)}", parts.query, parts.fragment)
        )
        pieces.append(rendered[cursor:offset])
        attributes = "".join(
            f" {name}" if value is None
            else f' {name}="{html.escape(local if name == target else value, quote=True)}"'
            for name, value in attrs
        )
        pieces.append(f"<{tag}{attributes}>")
        cursor = offset + len(original)
    pieces.append(rendered[cursor:])
    return "".join(pieces), image_paths


def _write_images(output_dir: Path, images: dict[str, bytes]) -> None:
    asset_dir = output_dir / "assets"
    for repo_path, data in images.items():
        target = asset_dir / repo_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    for target in asset_dir.rglob("*"):
        if target.is_file() and target.relative_to(asset_dir).as_posix() not in images:
            target.unlink()


def _parse_calendar(readme_markdown: str, repo: str) -> list[tuple[int, str, str, dt.date]]:
    posts: list[tuple[int, str, str, dt.date]] = []
    for line in readme_markdown.splitlines():
        match = CALENDAR_ROW_RE.match(line.strip())
        if not match:
            continue
        number = int(match.group(1))
        title = match.group(2).strip()
        filename = match.group(3).strip()
        publish_date = dt.date.fromisoformat(match.group(4))
        posts.append((number, title, filename, publish_date))

    if not posts:
        raise RuntimeError(f"Could not parse any calendar rows from {repo} docs/blogs/README.md.")
    return posts


def _merge_supplemental_posts(
    posts: list[tuple[int, str, str, dt.date]],
    supplemental_posts: tuple[dict[str, Any], ...],
) -> list[tuple[int, str, str, dt.date]]:
    seen_filenames = {filename for _, _, filename, _ in posts}
    merged = list(posts)

    for extra in supplemental_posts:
        if extra["filename"] in seen_filenames:
            continue
        merged.append(
            (
                int(extra["number"]),
                str(extra["title"]),
                str(extra["filename"]),
                dt.date.fromisoformat(str(extra["publish_date"])),
            )
        )

    return merged


def _estimate_read_minutes(markdown: str) -> int:
    words = len(markdown.split())
    return max(1, round(words / 220))
    match = TITLE_RE.search(markdown)
    if match:
        return match.group(1).strip()
    return "Untitled Post"


def _extract_tags(markdown: str) -> tuple[str, ...]:
    match = TAGS_RE.search(markdown)
    if not match:
        return ()
    seen: set[str] = set()
    tags: list[str] = []
    for raw_tag in match.group(1).split(","):
        tag = raw_tag.strip().lower()
        if tag and tag not in seen:
            seen.add(tag)
            tags.append(tag)
    return tuple(tags)


def _prepare_markdown(markdown: str, series: BlogSeries) -> str:
    # Drop the first top-level heading and metadata tags line to avoid duplicating the header.
    lines = markdown.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    prepared = "\n".join(lines).lstrip()
    prepared = TAGS_RE.sub("", prepared, count=1).lstrip()

    # Rewrite in-series post links to published blog URLs.
    prepared = POST_LINK_RE.sub(rf"({series.url_prefix}/\1/)", prepared)

    # Rewrite relative repository links (e.g. ../adr/001-foo.md) to GitHub blob URLs.
    def _replace_rel_doc(match: re.Match[str]) -> str:
        rel_target = match.group(1)
        anchor = match.group(2) or ""
        normalized = posixpath.normpath(posixpath.join(series.source_blog_root, rel_target))
        if normalized.startswith(".."):
            return match.group(0)
        return f"](https://github.com/{SOURCE_OWNER}/{series.repo}/blob/{series.branch}/{normalized}{anchor})"

    prepared = REL_DOC_LINK_RE.sub(_replace_rel_doc, prepared)
    return prepared


def _template(
    page_title: str,
    content_html: str,
    *,
    extra_head: str = "",
    extra_script: str = "",
) -> str:
    head_suffix = f"\n{extra_head}" if extra_head else ""
    script_suffix = f"\n{extra_script}" if extra_script else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
    <meta name="theme-color" content="#f6f4ef">{head_suffix}
    <title>{html.escape(page_title)}</title>
    <link rel="icon" type="image/png" href="/favicon.png">
    <link rel="stylesheet" href="/blog/blog.css">
</head>
<body>
    <main class="page">
{content_html}
    </main>{script_suffix}
</body>
</html>
"""


def _render_tags_html(tags: tuple[str, ...], url_prefix: str) -> str:
    if not tags:
        return ""
    links = " ".join(
        f'<a href="{url_prefix}/?tag={urllib.parse.quote(tag)}" data-tag="{html.escape(tag, quote=True)}">{html.escape(tag)}</a>'
        for tag in tags
    )
    return f'<div class="post-tags" aria-label="Tags">{links}</div>'


def _render_tag_filter_script(url_prefix: str, total_posts: int) -> str:
    prefix_js = json.dumps(f"{url_prefix}/")
    return f"""    <script>
        (function () {{
            var basePath = {prefix_js};
            var totalPosts = {total_posts};
            var items = Array.prototype.slice.call(document.querySelectorAll(".post-list li"));
            var filterLinks = Array.prototype.slice.call(document.querySelectorAll(".tag-filter-list a"));
            var statusEl = document.querySelector(".filter-status");
            var pageEl = document.querySelector("main.page");
            var drawer = document.querySelector(".filter-drawer");
            var moreTags = document.querySelector(".more-tags");
            if (!items.length || !filterLinks.length || !statusEl || !pageEl) {{
                return;
            }}

            function normalizeTag(raw) {{
                return (raw || "").trim().toLowerCase();
            }}

            function getTagFromUrl() {{
                var params = new URLSearchParams(window.location.search);
                return normalizeTag(params.get("tag"));
            }}

            function updateStatus(activeTag, visibleCount) {{
                statusEl.textContent = "";
                if (!activeTag) {{
                    statusEl.hidden = true;
                    return;
                }}
                var msg = visibleCount === 0
                    ? 'No posts tagged "' + activeTag + '". '
                    : "Showing " + visibleCount + " of " + totalPosts + ' posts tagged "' + activeTag + '". ';
                statusEl.appendChild(document.createTextNode(msg));
                var clearLink = document.createElement("a");
                clearLink.href = basePath;
                clearLink.setAttribute("data-tag", "");
                clearLink.textContent = "Clear";
                statusEl.appendChild(clearLink);
                statusEl.hidden = false;
            }}

            function syncDrawerState(activeTag) {{
                if (drawer) {{
                    if (activeTag) {{
                        drawer.open = true;
                    }} else if (window.innerWidth < 960) {{
                        drawer.open = false;
                    }}
                }}
                if (moreTags && activeTag) {{
                    var insideMore = moreTags.querySelector('a[data-tag="' + activeTag.replace(/"/g, '\\"') + '"]');
                    if (insideMore) {{
                        moreTags.open = true;
                    }}
                }}
            }}

            function applyFilter(rawTag) {{
                var activeTag = normalizeTag(rawTag);
                var visibleCount = 0;

                items.forEach(function (item) {{
                    var rawTags = item.getAttribute("data-tags") || "";
                    var itemTags = rawTags ? rawTags.split(" ") : [];
                    var match = !activeTag || itemTags.indexOf(activeTag) !== -1;
                    item.hidden = !match;
                    if (match) {{
                        visibleCount += 1;
                    }}
                }});

                filterLinks.forEach(function (link) {{
                    var linkTag = normalizeTag(link.getAttribute("data-tag"));
                    if (linkTag === activeTag) {{
                        link.setAttribute("aria-current", "true");
                    }} else {{
                        link.removeAttribute("aria-current");
                    }}
                }});

                updateStatus(activeTag, visibleCount);
                syncDrawerState(activeTag);
            }}

            pageEl.addEventListener("click", function (event) {{
                if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {{
                    return;
                }}
                var target = event.target.closest("a[data-tag]");
                if (!target) {{
                    return;
                }}
                event.preventDefault();
                var tag = normalizeTag(target.getAttribute("data-tag"));
                var nextUrl = tag ? basePath + "?tag=" + encodeURIComponent(tag) : basePath;
                window.history.pushState({{ tag: tag }}, "", nextUrl);
                applyFilter(tag);
            }});

            window.addEventListener("popstate", function () {{
                applyFilter(getTagFromUrl());
            }});

            applyFilter(getTagFromUrl());
        }})();
    </script>"""


def _render_post_html(
    series: BlogSeries,
    post: Post,
    rendered_markdown_html: str,
    *,
    prev_post: Post | None = None,
    next_post: Post | None = None,
) -> str:
    tags_html = _render_tags_html(post.tags, series.url_prefix)
    tags_block = f"\n                {tags_html}" if tags_html else ""
    entry = f"Entry {post.number:02d}"

    nav_items: list[str] = []
    if prev_post is not None:
        label = "Previous step" if series.reading_order else "Previous"
        prefix = "" if series.reading_order else f"{prev_post.number:02d} &middot; "
        nav_items.append(
            f"""                <div class="post-nav-item post-nav-prev">
                    <span class="post-nav-label">&larr; {label}</span>
                    <a class="post-nav-title" href="{prev_post.url}">{prefix}{html.escape(prev_post.title)}</a>
                </div>"""
        )
    else:
        nav_items.append("                <div></div>")

    if next_post is not None:
        label = "Next step" if series.reading_order else "Next"
        prefix = "" if series.reading_order else f"{next_post.number:02d} &middot; "
        nav_items.append(
            f"""                <div class="post-nav-item post-nav-next">
                    <span class="post-nav-label">{label} &rarr;</span>
                    <a class="post-nav-title" href="{next_post.url}">{prefix}{html.escape(next_post.title)}</a>
                </div>"""
        )

    post_nav_html = ""
    if prev_post is not None or next_post is not None:
        nav_body = "\n".join(nav_items)
        post_nav_html = f"""
                <nav class="post-nav" aria-label="Post navigation">
{nav_body}
                </nav>"""

    topbar_meta = "" if series.reading_order else f'\n            <span class="topbar-meta">{entry}</span>'
    rail_meta = "" if series.reading_order else f'\n                <span class="meta-kicker">{entry}</span>'
    content = f"""        <div class="site-topbar">
            <a class="back-link" href="{series.post_back_href}">&larr; {series.post_back_label}</a>{topbar_meta}
        </div>
        <div class="post-shell">
            <aside class="post-meta-rail" aria-label="Post details">{rail_meta}
                <time class="post-date" datetime="{post.publish_date.isoformat()}">{post.date_label}</time>
                <span class="post-readtime">{post.read_minutes} min read</span>{tags_block}
            </aside>
            <div class="post-content">
                <header class="post-header">
                    <h1>{html.escape(post.title)}</h1>
                </header>
                <article class="prose">
{rendered_markdown_html}
                </article>{post_nav_html}
            </div>
        </div>
"""
    return _template(f"{post.title} | {series.post_title_suffix}", content)


def _render_filter_chip(url_prefix: str, tag: str, count: int) -> str:
    return (
        f'<a href="{url_prefix}/?tag={urllib.parse.quote(tag)}" '
        f'data-tag="{html.escape(tag, quote=True)}">'
        f'{html.escape(tag)}<span class="tag-count">{count}</span></a>'
    )


def _render_index_html(series: BlogSeries, posts: list[Post]) -> str:
    tag_counts = Counter(tag for post in posts for tag in post.tags)
    sorted_tags = sorted(tag_counts.items(), key=lambda item: (-item[1], item[0]))

    filter_block = ""
    extra_script = ""
    if sorted_tags:
        if len(sorted_tags) > 12:
            primary_tags = [(t, c) for t, c in sorted_tags if c >= 2]
            if not primary_tags:
                primary_tags = sorted_tags[:10]
            primary_set = {t for t, _ in primary_tags}
            extra_tags = [(t, c) for t, c in sorted_tags if t not in primary_set]
        else:
            primary_tags = sorted_tags
            extra_tags = []

        primary_links = " ".join(
            [
                f'<a href="{series.url_prefix}/" data-tag="" aria-current="true">'
                f'All<span class="tag-count">{len(posts)}</span></a>'
            ]
            + [_render_filter_chip(series.url_prefix, t, c) for t, c in primary_tags]
        )

        more_block = ""
        if extra_tags:
            extra_links = " ".join(
                _render_filter_chip(series.url_prefix, t, c) for t, c in extra_tags
            )
            more_block = f"""
                    <details class="more-tags">
                        <summary>All tags ({len(sorted_tags)})</summary>
                        <div class="tag-filter-list">{extra_links}</div>
                    </details>"""

        filter_block = f"""                <details class="filter-drawer" open>
                    <summary>Filter by tag</summary>
                    <nav class="tag-filter" aria-label="Filter posts by tag">
                        <div class="tag-filter-list">{primary_links}</div>{more_block}
                    </nav>
                </details>
"""
        extra_script = _render_tag_filter_script(series.url_prefix, len(posts))

    item_blocks: list[str] = []
    for post in posts:
        tags_attr = html.escape(" ".join(post.tags), quote=True)
        tags_html = _render_tags_html(post.tags, series.url_prefix)
        meta_parts = [f'<time datetime="{post.publish_date.isoformat()}">{post.date_label}</time>']
        if tags_html:
            meta_parts.append(tags_html)
        marker = "" if series.reading_order else (
            f'\n                    <span class="post-num" aria-hidden="true">{post.number:02d}</span>'
        )
        item_blocks.append(
            f"""                <li data-tags="{tags_attr}">{marker}
                    <div class="post-body">
                        <a class="post-title" href="{post.url}">{html.escape(post.title)}</a>
                        <div class="post-meta">{"".join(meta_parts)}</div>
                    </div>
                </li>"""
        )

    items = "\n".join(item_blocks)
    entry_label = "entry" if len(posts) == 1 else "entries"
    list_class = "post-list post-list--reading-order" if series.reading_order else "post-list"
    content = f"""        <div class="site-topbar">
            <a class="back-link" href="{series.index_back_href}">&larr; {series.index_back_label}</a>
            <span class="topbar-meta">{len(posts)} {entry_label}</span>
        </div>
        <div class="index-shell">
            <aside class="index-rail">
                <header class="index-header">
                    <h1>{series.heading}</h1>
                    <p>{series.intro_html}</p>
                </header>
{filter_block}            </aside>
            <section class="post-list-wrap" aria-label="Posts">
                <p class="filter-status" aria-live="polite" hidden></p>
                <ol class="{list_class}">
{items}
                </ol>
            </section>
        </div>
"""
    return _template(series.index_page_title, content, extra_script=extra_script)


def _clear_stale_post_dirs(output_dir: Path, published_slugs: set[str]) -> None:
    for child in output_dir.iterdir():
        if child.is_dir() and child.name.startswith("post-") and child.name not in published_slugs:
            shutil.rmtree(child)


def _sync_series(series: BlogSeries, today: dt.date) -> None:
    token, has_dedicated_token = _resolve_series_token(series)
    series.output_dir.mkdir(parents=True, exist_ok=True)

    try:
        calendar_md = _fetch_repo_file(
            token,
            series.repo,
            series.branch,
            f"{series.source_blog_root}/README.md",
        )
    except RuntimeError as exc:
        if not series.required and not has_dedicated_token:
            print(
                f"[WARN] Skipping {series.repo} ({series.branch}): {exc}\n"
                f"       Configure {series.primary_token_env} (or grant {series.repo} read access) "
                f"and ensure docs/blogs/README.md is merged to {series.branch}."
            )
            return
        raise

    calendar_rows = _merge_supplemental_posts(
        _parse_calendar(calendar_md, series.repo),
        series.supplemental_posts,
    )

    posts: list[Post] = []
    for number, calendar_title, filename, publish_date in calendar_rows:
        raw_markdown = _fetch_repo_file(
            token,
            series.repo,
            series.branch,
            f"{series.source_blog_root}/{filename}",
        )
        tags = _extract_tags(raw_markdown)
        markdown = _prepare_markdown(raw_markdown, series)
        title = calendar_title or _extract_fallback_title(markdown)
        post = Post(
            number=number,
            title=title,
            source_filename=filename,
            publish_date=publish_date,
            markdown=markdown,
            url_prefix=series.url_prefix,
            tags=tags,
            read_minutes=_estimate_read_minutes(markdown),
        )
        if post.publish_date <= today:
            posts.append(post)

    # Drop a tag identical to the series slug when every post carries it (duplicates "All").
    if posts:
        series_tag = series.slug_id.lower()
        if all(series_tag in post.tags for post in posts):
            posts = [
                replace(post, tags=tuple(t for t in post.tags if t != series_tag))
                for post in posts
            ]

    published_slugs = {post.slug for post in posts}

    chronological = sorted(posts, key=lambda p: (p.number, p.publish_date))
    posts = chronological if series.reading_order else sorted(
        posts, key=lambda p: (p.publish_date, p.number), reverse=True,
    )
    neighbors: dict[int, tuple[Post | None, Post | None]] = {}
    for idx, p in enumerate(chronological):
        neighbors[p.number] = (
            chronological[idx - 1] if idx > 0 else None,
            chronological[idx + 1] if idx + 1 < len(chronological) else None,
        )

    pages: dict[str, str] = {}
    images: dict[str, bytes] = {}
    for post in posts:
        rendered = _render_markdown(token, series.repo, post.markdown)
        rendered, image_paths = _localize_images(rendered, series, post)
        for repo_path in sorted(image_paths - images.keys()):
            images[repo_path] = _api_request(
                token, _repo_file_endpoint(series.repo, series.branch, repo_path), raw=True,
            )
        prev_post, next_post = neighbors[post.number]
        pages[post.slug] = _render_post_html(series, post, rendered, prev_post=prev_post, next_post=next_post)

    redirects = {}
    for old, target in series.post_redirects:
        slug, separator, fragment = target.partition("#")
        if old not in published_slugs and slug in published_slugs:
            redirects[old] = f"{series.url_prefix}/{slug}/{separator}{fragment}"

    _write_images(series.output_dir, images)
    _clear_stale_post_dirs(series.output_dir, published_slugs | redirects.keys())
    for slug, page in pages.items():
        post_dir = series.output_dir / slug
        post_dir.mkdir(parents=True, exist_ok=True)
        (post_dir / "index.html").write_text(page, encoding="utf-8")

    for old, destination in redirects.items():
        _write_redirect_page(
            series.output_dir / old, series.index_page_title, series.heading, destination,
        )

    (series.output_dir / "index.html").write_text(
        _render_index_html(series, posts),
        encoding="utf-8",
    )
    print(f"Published {len(posts)} post(s) from {series.repo}@{series.branch} to {series.output_dir}")


def _write_redirect_page(target_dir: Path, title: str, heading: str, dest_path: str) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    _clear_stale_post_dirs(target_dir, set())
    canonical = f"https://ls0775.github.io{dest_path.split('#', 1)[0]}"
    redirect_head = f"""    <meta http-equiv="refresh" content="0; url={dest_path}">
    <link rel="canonical" href="{canonical}">"""
    redirect_body = f"""        <header class="index-header">
            <a class="back-link" href="/">&larr; Home</a>
            <h1>{html.escape(heading)}</h1>
            <p>Moved to <a href="{dest_path}">{dest_path}</a>.</p>
        </header>"""
    (target_dir / "index.html").write_text(
        _template(title, redirect_body, extra_head=redirect_head),
        encoding="utf-8",
    )


def _write_legacy_redirects() -> None:
    _write_redirect_page(BLOG_ROOT, "Homelab | ls0775", "Homelab", "/homelab/")
    _write_redirect_page(
        BLOG_ROOT / "openshiftlocal",
        "OpenShift Local | ls0775",
        "OpenShift Local",
        "/openshiftlocal/",
    )


def main() -> None:
    today = dt.date.today()
    for series in SERIES_CONFIGS:
        _sync_series(series, today)
    _write_legacy_redirects()


if __name__ == "__main__":
    main()
