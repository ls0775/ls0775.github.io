#!/usr/bin/env python3
"""Sync and publish blog series from ls0775/homelab and ls0775/OpenShiftLocal."""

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
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SOURCE_OWNER = "ls0775"
API_BASE = "https://api.github.com"
SITE_ROOT = Path(__file__).resolve().parent.parent
HOMELAB_ROOT = SITE_ROOT / "homelab"
BLOG_ROOT = SITE_ROOT / "blog"

HOMELAB_SUPPLEMENTAL_POSTS: tuple[dict[str, Any], ...] = ()

CALENDAR_ROW_RE = re.compile(
    r"^\|\s*(\d+)\s*\|\s*\[(.+?)\]\(\./(post-\d{2}[^)]+\.md)\)\s*\|(?:\s*[^|]*\|)?\s*(\d{4}-\d{2}-\d{2})\s*\|$"
)
TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
TAGS_RE = re.compile(r"^\*\*Tags:\*\*\s*(.+?)\s*$", re.MULTILINE)
POST_LINK_RE = re.compile(r"\(\./(post-\d{2}[^)]+)\.md\)")
REL_DOC_LINK_RE = re.compile(r"\]\((\.\./[^)#\s]+)(#[^)\s]+)?\)")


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


@dataclass(frozen=True)
class Post:
    number: int
    title: str
    source_filename: str
    publish_date: dt.date
    markdown: str
    url_prefix: str
    tags: tuple[str, ...] = ()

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
            'Side-lab notes live at <a href="/blog/openshiftlocal/">OpenShift Local</a>.'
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
        output_dir=BLOG_ROOT / "openshiftlocal",
        url_prefix="/blog/openshiftlocal",
        index_page_title="OpenShift Local | ls0775",
        post_title_suffix="OpenShift Local | ls0775",
        heading="OpenShift Local",
        intro_html=(
            "Side-lab notes on bare-metal RHEL and Red Hat OpenShift Local, "
            'spun out from the <a href="/homelab/">homelab notes</a>.'
        ),
        index_back_href="/",
        index_back_label="Home",
        post_back_href="/blog/openshiftlocal/",
        post_back_label="OpenShift Local",
        primary_token_env="OPENSHIFTLOCAL_REPO_TOKEN",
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
) -> Any:
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=body,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req) as response:
            content_type = response.headers.get("Content-Type", "")
            raw_body = response.read()
            if "application/json" in content_type:
                return json.loads(raw_body.decode("utf-8"))
            return raw_body.decode("utf-8")
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API {method} {path} failed: {exc.code} {details}") from exc


def _fetch_repo_file(token: str, repo: str, branch: str, repo_path: str) -> str:
    result = _api_request(
        token,
        f"/repos/{SOURCE_OWNER}/{repo}/contents/{repo_path}?ref={branch}",
    )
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


def _extract_fallback_title(markdown: str) -> str:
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
    <meta name="theme-color" content="#faf9f6">{head_suffix}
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


def _render_post_html(series: BlogSeries, post: Post, rendered_markdown_html: str) -> str:
    tags_html = _render_tags_html(post.tags, series.url_prefix)
    tags_block = f"\n            {tags_html}" if tags_html else ""
    content = f"""        <header class="post-header">
            <a class="back-link" href="{series.post_back_href}">&larr; {series.post_back_label}</a>
            <h1>{html.escape(post.title)}</h1>
            <p class="post-date">{post.date_label}</p>{tags_block}
        </header>
        <article class="prose">
{rendered_markdown_html}
        </article>
"""
    return _template(f"{post.title} | {series.post_title_suffix}", content)


def _render_index_html(series: BlogSeries, posts: list[Post]) -> str:
    all_tags = sorted({tag for post in posts for tag in post.tags})
    filter_block = ""
    extra_script = ""
    if all_tags:
        filter_links = " ".join(
            [f'<a href="{series.url_prefix}/" data-tag="" aria-current="true">All</a>']
            + [
                f'<a href="{series.url_prefix}/?tag={urllib.parse.quote(tag)}" data-tag="{html.escape(tag, quote=True)}">{html.escape(tag)}</a>'
                for tag in all_tags
            ]
        )
        filter_block = f"""        <nav class="tag-filter" aria-label="Filter posts by tag">
            <p class="tag-filter-label">Tags</p>
            <div class="tag-filter-list">{filter_links}</div>
        </nav>
        <p class="filter-status" aria-live="polite" hidden></p>
"""
        extra_script = _render_tag_filter_script(series.url_prefix, len(posts))

    item_blocks: list[str] = []
    for post in posts:
        tags_attr = html.escape(" ".join(post.tags), quote=True)
        tags_html = _render_tags_html(post.tags, series.url_prefix)
        meta_parts = [f'<time datetime="{post.publish_date.isoformat()}">{post.date_label}</time>']
        if tags_html:
            meta_parts.append(tags_html)
        meta_block = f'\n                <div class="post-meta">{"".join(meta_parts)}</div>'
        item_blocks.append(
            f"""            <li data-tags="{tags_attr}">
                <a href="{post.url}">{html.escape(post.title)}</a>{meta_block}
            </li>"""
        )

    items = "\n".join(item_blocks)
    content = f"""        <header class="index-header">
            <a class="back-link" href="{series.index_back_href}">&larr; {series.index_back_label}</a>
            <h1>{series.heading}</h1>
            <p>{series.intro_html}</p>
        </header>
{filter_block}        <section class="post-list-wrap">
            <ol class="post-list">
{items}
            </ol>
        </section>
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
                "and ensure docs/blogs/README.md is merged to main."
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
        )
        if post.publish_date <= today:
            posts.append(post)

    posts.sort(key=lambda p: (p.publish_date, p.number), reverse=True)
    published_slugs = {post.slug for post in posts}
    _clear_stale_post_dirs(series.output_dir, published_slugs)

    for post in posts:
        rendered = _render_markdown(token, series.repo, post.markdown)
        post_dir = series.output_dir / post.slug
        post_dir.mkdir(parents=True, exist_ok=True)
        (post_dir / "index.html").write_text(
            _render_post_html(series, post, rendered),
            encoding="utf-8",
        )

    (series.output_dir / "index.html").write_text(
        _render_index_html(series, posts),
        encoding="utf-8",
    )
    print(f"Published {len(posts)} post(s) from {series.repo}@{series.branch} to {series.output_dir}")


def _write_legacy_blog_redirect() -> None:
    BLOG_ROOT.mkdir(parents=True, exist_ok=True)
    _clear_stale_post_dirs(BLOG_ROOT, set())
    redirect_head = """    <meta http-equiv="refresh" content="0; url=/homelab/">
    <link rel="canonical" href="https://ls0775.github.io/homelab/">"""
    redirect_body = """        <header class="index-header">
            <a class="back-link" href="/">&larr; Home</a>
            <h1>Homelab</h1>
            <p>Moved to <a href="/homelab/">/homelab/</a>.</p>
        </header>"""
    (BLOG_ROOT / "index.html").write_text(
        _template("Homelab | ls0775", redirect_body, extra_head=redirect_head),
        encoding="utf-8",
    )


def main() -> None:
    today = dt.date.today()
    for series in SERIES_CONFIGS:
        _sync_series(series, today)
    _write_legacy_blog_redirect()


if __name__ == "__main__":
    main()
