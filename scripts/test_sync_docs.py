import tempfile
import unittest
from pathlib import Path

import sync_docs


class SyncDocsTest(unittest.TestCase):
    def test_registry_covers_all_eight_repos_with_exact_branches(self) -> None:
        branch_map = {s.repo: s.branch for s in sync_docs.DOCS_SITES}
        self.assertEqual(
            branch_map,
            {
                "budgetgovau.ls0775.com": "main",
                "budgetnswgovau": "main",
                "budgetbaysidenswgovau": "main",
                "wheretolive.ls0775.com": "main",
                "linuxancestry.ls0775.com": "master",
                "followthemoney.ls0775.com": "main",
                "companydirectors.ls0775.com": "master",
                "victoriapass.ls0775.com": "main",
            },
        )
        for site in sync_docs.DOCS_SITES:
            self.assertEqual(site.docs_url, f"/docs/{site.repo}/")
            self.assertEqual(site.output_dir, sync_docs.DOCS_ROOT / site.repo)

    def test_render_docs_index_html_groups_and_links_every_site(self) -> None:
        rendered = sync_docs.render_docs_index_html()
        self.assertIn("https://github.com/zensical/zensical", rendered)
        self.assertIn("Australian Budget Simulator Trilogy", rendered)
        self.assertIn("Apps &amp; Platforms", rendered)
        for site in sync_docs.DOCS_SITES:
            self.assertIn(f'href="/docs/{site.repo}/"', rendered)
            self.assertIn(site.live_url, rendered)
        self.assertNotIn("Build journal", rendered)

    def test_atomic_replace_dir_replaces_only_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sibling = root / "other-repo"
            sibling.mkdir()
            (sibling / "keep.txt").write_text("keep")

            dst = root / "target-repo"
            dst.mkdir()
            (dst / "old.txt").write_text("old")

            src = root / "built"
            src.mkdir()
            (src / "index.html").write_text("<h1>new</h1>")

            sync_docs.atomic_replace_dir(src, dst)
            self.assertFalse((dst / "old.txt").exists())
            self.assertEqual((dst / "index.html").read_text(), "<h1>new</h1>")
            self.assertEqual((sibling / "keep.txt").read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
