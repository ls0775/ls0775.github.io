import datetime as dt
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import sync_blogs as sync


class BlogImagesTest(unittest.TestCase):
    def setUp(self):
        self.series = replace(sync.SERIES_CONFIGS[0], branch="feature/diagrams")
        self.today = dt.date(2026, 12, 30)
        self.post = sync.Post(1, "Example", "post-01.md", self.today, "", self.series.url_prefix)

    def test_localizes_relative_and_same_repo_urls_without_changing_external_links(self):
        rendered = (
            '<p><a href="./images/flow%20chart.svg#phase"><img alt="CPU &amp; RAM"\n'
            ' src="https://raw.githubusercontent.com/ls0775/homelab/refs/heads/feature/diagrams/'
            'docs/blogs/images/flow%20chart.svg#phase"></a></p>\n'
            '<a href="https://example.com/more"><img src="../screenshots/result.png"></a>\n'
            '<img src="https://github.com/ls0775/homelab/blob/feature/diagrams/diagrams/overview.svg">\n'
            '<img src="https://example.com/image.png">\n'
            '<img src="https://github.com/ls0775/homelab/blob/main/other.svg">\n'
            '<img src="../../../outside.svg">\n'
            '<a href="./images/not-embedded.png">Download</a>\n'
            '<code>&lt;img src="./images/example.png"&gt;</code>'
        )
        actual, paths = sync._localize_images(rendered, self.series, self.post)
        self.assertEqual(paths, {
            "docs/blogs/images/flow chart.svg", "docs/screenshots/result.png", "diagrams/overview.svg",
        })
        flow_url = "/homelab/assets/docs/blogs/images/flow%20chart.svg#phase"
        self.assertIn(f'<a href="{flow_url}"><img alt="CPU &amp; RAM" src="{flow_url}"></a>', actual)
        self.assertIn(
            '<a href="https://example.com/more"><img src="/homelab/assets/docs/screenshots/result.png"></a>',
            actual,
        )
        self.assertIn('<img src="/homelab/assets/diagrams/overview.svg">', actual)
        self.assertEqual(actual.splitlines()[-5:], rendered.splitlines()[-5:])

    def test_sync_copies_only_published_images_once_and_removes_stale_copies(self):
        calendar = (
            "| 1 | [First](./post-01-first.md) | 2026-12-28 |\n"
            "| 2 | [Second](./post-02-second.md) | 2026-12-29 |\n"
            "| 3 | [Future](./post-03-future.md) | 2026-12-31 |\n"
        )
        binary = b"\x89PNG\r\n\x1a\n\x00\xff"
        with tempfile.TemporaryDirectory() as temp_dir:
            series = replace(self.series, output_dir=Path(temp_dir))
            asset_dir = series.output_dir / "assets/docs/blogs/images"
            asset_dir.mkdir(parents=True)
            stale = asset_dir / "unused.png"
            stale.write_bytes(b"stale")
            with (
                patch.object(sync, "_resolve_series_token", return_value=("source-token", True)),
                patch.object(sync, "_fetch_repo_file", side_effect=[calendar, "First", "Second", "Future"]),
                patch.object(sync, "_render_markdown", return_value='<img src="images/a%20b.png">') as render,
                patch.object(sync, "_api_request", return_value=binary) as request,
            ):
                sync._sync_series(series, self.today)

            self.assertEqual(render.call_count, 2)
            request.assert_called_once_with(
                "source-token",
                "/repos/ls0775/homelab/contents/docs/blogs/images/a%20b.png?ref=feature%2Fdiagrams",
                raw=True,
            )
            self.assertEqual((asset_dir / "a b.png").read_bytes(), binary)
            self.assertFalse(stale.exists())
            for slug in ("post-01-first", "post-02-second"):
                page = (series.output_dir / slug / "index.html").read_text()
                self.assertIn('<img src="/homelab/assets/docs/blogs/images/a%20b.png">', page)
            self.assertFalse((series.output_dir / "post-03-future").exists())


class BlogReadingOrderTest(unittest.TestCase):
    def test_ordered_series_lists_steps_and_redirects_only_to_published_posts(self):
        today = dt.date(2026, 12, 30)
        calendar = (
            "| 2 | [Step 1](./post-02-pedal.md) | 2026-12-28 |\n"
            "| 1 | [Start here](./post-01-start.md) | 2026-12-29 |\n"
            "| 3 | [Step 2](./post-03-future.md) | 2026-12-31 |\n"
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            series = replace(
                sync.SERIES_CONFIGS[0],
                output_dir=Path(temp_dir),
                reading_order=True,
                post_redirects=(
                    ("post-01-old-start", "post-01-start"),
                    ("post-02-old-pedal", "post-02-pedal#detail"),
                    ("post-03-old-future", "post-03-future"),
                ),
            )
            with (
                patch.object(sync, "_resolve_series_token", return_value=("source-token", True)),
                patch.object(sync, "_fetch_repo_file", side_effect=[calendar, "Step 1", "Start", "Future"]),
                patch.object(sync, "_render_markdown", return_value="<p>Article</p>"),
            ):
                sync._sync_series(series, today)

            index = (series.output_dir / "index.html").read_text()
            self.assertLess(index.index(">Start here<"), index.index(">Step 1<"))
            self.assertNotIn("post-num", index)
            start = (series.output_dir / "post-01-start/index.html").read_text()
            self.assertIn("Next step &rarr;", start)
            self.assertIn('href="/homelab/post-02-pedal/">Step 1</a>', start)
            for old, destination in (
                ("post-01-old-start", "/homelab/post-01-start/"),
                ("post-02-old-pedal", "/homelab/post-02-pedal/#detail"),
            ):
                redirect = (series.output_dir / old / "index.html").read_text()
                self.assertIn(f'content="0; url={destination}"', redirect)
                self.assertIn(f'href="{destination}"', redirect)
            self.assertFalse((series.output_dir / "post-03-old-future").exists())


class BlogPrepareMarkdownTest(unittest.TestCase):
    def setUp(self):
        self.private_series = replace(sync.SERIES_CONFIGS[0], is_private_repo=True)

    def test_strips_leading_html_comments_before_heading(self):
        raw = (
            "<!-- Recent commits:\n"
            "abc1234 fix typo\n"
            "-->\n\n"
            "# My Post Title\n\n"
            "**Tags:** proxmox, kubernetes\n\n"
            "Body paragraph.\n"
        )
        prepared = sync._prepare_markdown(raw, self.private_series)
        self.assertNotIn("<!--", prepared)
        self.assertNotIn("abc1234", prepared)
        self.assertNotIn("# My Post Title", prepared)
        self.assertNotIn("**Tags:**", prepared)
        self.assertEqual(prepared, "Body paragraph.")

    def test_private_repo_rejects_relative_doc_and_private_github_links(self):
        with self.assertRaises(RuntimeError):
            sync._prepare_markdown("# T\n\nSee [ADR](../adr/025.md).", self.private_series)
        with self.assertRaises(RuntimeError):
            sync._prepare_markdown(
                "# T\n\nSee [repo](https://github.com/ls0775/homelab/blob/main/foo.md).",
                self.private_series,
            )
        with self.assertRaises(RuntimeError):
            sync._prepare_markdown(
                "# T\n\nSee [side](https://github.com/ls0775/OpenShiftLocal).",
                self.private_series,
            )

    def test_private_repo_allows_images_and_in_series_links(self):
        raw = (
            "# T\n\n**Tags:** proxmox\n\n"
            "![diagram](../screenshots/a.png) and [next](./post-02-foo.md).\n"
        )
        prepared = sync._prepare_markdown(raw, self.private_series)
        self.assertIn("![diagram](../screenshots/a.png)", prepared)
        self.assertIn("[next](/homelab/post-02-foo/)", prepared)


if __name__ == "__main__":
    unittest.main()
