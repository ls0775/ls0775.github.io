# ls0775.github.io

Personal static site and project notes publishing target.

## Publishing pipeline

Content is maintained in eleven source repositories and synced into this repository as static HTML sharing `/blog/blog.css`:

1. **Homelab:** `ls0775/homelab` (`docs/blogs/`) -> published under `homelab/` (`/homelab/`, with `/blog/` redirecting to `/homelab/`)
2. **OpenShift Local:** `ls0775/OpenShiftLocal` (`docs/blogs/`) -> published under `openshiftlocal/` (`/openshiftlocal/`, with `/blog/openshiftlocal/` redirecting to `/openshiftlocal/`)
3. **wheretolive:** `ls0775/wheretolive.ls0775.com` (`docs/blogs/`) -> published under `wheretolive/` (`/wheretolive/`)
4. **Linux Ancestry:** `ls0775/linuxancestry.ls0775.com` (`docs/blogs/`) -> published under `linuxancestry/` (`/linuxancestry/`)
5. **Follow the Money:** `ls0775/followthemoney.ls0775.com` (`docs/blogs/`) -> published under `followthemoney/` (`/followthemoney/`)
6. **Company Directors Australia:** `ls0775/companydirectors.ls0775.com` (`docs/blogs/`) -> published under `companydirectors/` (`/companydirectors/`)
7. **Victoria Pass:** `ls0775/victoriapass.ls0775.com` (`docs/blogs/`) -> published under `victoriapass/` (`/victoriapass/`)
8. **1VD-FTV Tuning:** `ls0775/tuning-1VD-FTV` (`docs/blogs/`) -> published under `tuning-1vd-ftv/` (`/tuning-1vd-ftv/`)
9. **PDF Scans Cleanup:** `ls0775/pdfscans-cleanup` (`docs/blogs/`) -> published under `pdfscans-cleanup/` (`/pdfscans-cleanup/`)
10. **Budget Gov AU:** `ls0775/budgetgovau.ls0775.com` (`docs/blogs/`) -> published under `budgetgovau/` (`/budgetgovau/`)
11. **Budget NSW Gov AU:** `ls0775/budgetnswgovau` (`docs/blogs/`) -> published under `budgetnswgovau/` (`/budgetnswgovau/`)

- Source indexes are parsed from `docs/blogs/README.md` in each repository.
- Future-dated posts remain unpublished until `publish_date <= today`.
- Images referenced by published posts through relative paths or same-repository file URLs are copied into the series' generated `assets/` directory. The post uses these public copies for the image and its source link; external images keep their original URLs.

### Manual sync

```bash
python3 scripts/sync_blogs.py
```

Locally, `sync_blogs.py` falls back to `gh auth token` when token env vars are not set. Branch overrides (`HOMELAB_REF`, `OPENSHIFTLOCAL_REF`, `WHERETOLIVE_REF`, `LINUXANCESTRY_REF`, `FOLLOWTHEMONEY_REF`, `COMPANYDIRECTORS_REF`, `VICTORIAPASS_REF`, `BUDGETGOVAU_REF`, `BUDGETNSWGOVAU_REF`, `TUNING_1VD_REF`, `PDFSCANS_REF`) can be used to preview unmerged branches.

### Automated sync

GitHub Actions workflow `.github/workflows/sync-blogs.yml` runs:
- immediately via `repository_dispatch` (`sync-blogs`) when any source repository pushes `docs/blogs/` changes to its default branch (`main`, or `master` for Linux Ancestry and Company Directors Australia)
- on demand via `workflow_dispatch`
- daily on schedule (`20 0 * * *`) as a fallback (and to publish future-dated posts once `publish_date <= today`)

Concurrent dispatches serialize under the `sync-blogs` concurrency group (`cancel-in-progress: false`) so back-to-back pushes never lose updates.

If generated output changes (including new posts and images under `homelab/`, `openshiftlocal/`, `wheretolive/`, `linuxancestry/`, `followthemoney/`, `companydirectors/`, `victoriapass/`, `budgetgovau/`, `budgetnswgovau/`, `tuning-1vd-ftv/`, `pdfscans-cleanup/`, and `blog/`), it commits and pushes updates automatically.

### Required secrets

On each source repository (to enable immediate push-triggered sync):

- `SITE_SYNC_TOKEN` — fine-grained PAT with `Contents: Read and write` scoped to `ls0775/ls0775.github.io` so `.github/workflows/blog-check.yml` (`sync-site` job) can send `repository_dispatch`. If unset, the job logs a notice and exits cleanly while the daily cron continues syncing.

On `ls0775/ls0775.github.io` (for reading private source repos):

Set repository secrets on `ls0775/ls0775.github.io` with `Contents: Read-only` access to the source repositories:

- `HOMELAB_REPO_TOKEN` — read access to `ls0775/homelab` (and optionally the other repos if scoped together)
- `OPENSHIFTLOCAL_REPO_TOKEN` — dedicated PAT with read access to `ls0775/OpenShiftLocal` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `WHERETOLIVE_REPO_TOKEN` — dedicated PAT with read access to `ls0775/wheretolive.ls0775.com` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `FOLLOWTHEMONEY_REPO_TOKEN` — dedicated PAT with read access to `ls0775/followthemoney.ls0775.com` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `COMPANYDIRECTORS_REPO_TOKEN` — dedicated PAT with read access to `ls0775/companydirectors.ls0775.com` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `VICTORIAPASS_REPO_TOKEN` — optional read-only override for `ls0775/victoriapass.ls0775.com`; the scheduled sync uses the shared `HOMELAB_REPO_TOKEN` when unset
- `BUDGETGOVAU_REPO_TOKEN` — optional read-only override for `ls0775/budgetgovau.ls0775.com`; the scheduled sync uses the shared `HOMELAB_REPO_TOKEN` when unset
- `BUDGETNSWGOVAU_REPO_TOKEN` — optional read-only override for `ls0775/budgetnswgovau`; the scheduled sync uses the shared `HOMELAB_REPO_TOKEN` when unset
- `BUDGETBAYSIDE_REPO_TOKEN` — optional read-only override for `ls0775/budgetbaysidenswgovau`; the scheduled sync uses the shared `HOMELAB_REPO_TOKEN` when unset
- `TUNING_1VD_REPO_TOKEN` — dedicated PAT with read access to `ls0775/tuning-1VD-FTV` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `PDFSCANS_REPO_TOKEN` — dedicated PAT with read access to `ls0775/pdfscans-cleanup` (optional if `HOMELAB_REPO_TOKEN` covers it)

## Zensical Documentation Pipeline (`docs/`)

Technical specification sites are pulled from source repositories' single-source-of-truth `specs/` directories via `scripts/sync_docs.py` and `.github/workflows/sync-docs.yml` (built with [Zensical](https://github.com/zensical/zensical)) and published under `/docs/<repo-name>/`:

1. `ls0775/budgetgovau.ls0775.com` -> `/docs/budgetgovau.ls0775.com/`
2. `ls0775/budgetnswgovau` -> `/docs/budgetnswgovau/`
3. `ls0775/budgetbaysidenswgovau` -> `/docs/budgetbaysidenswgovau/`
4. `ls0775/wheretolive.ls0775.com` -> `/docs/wheretolive.ls0775.com/`
5. `ls0775/linuxancestry.ls0775.com` (`master`) -> `/docs/linuxancestry.ls0775.com/`
6. `ls0775/followthemoney.ls0775.com` -> `/docs/followthemoney.ls0775.com/`
7. `ls0775/companydirectors.ls0775.com` (`master`) -> `/docs/companydirectors.ls0775.com/`
8. `ls0775/victoriapass.ls0775.com` -> `/docs/victoriapass.ls0775.com/`

Local preview/build:

```bash
uv run --with zensical python scripts/sync_docs.py --local-root ..
```

`.github/workflows/sync-docs.yml` runs on `repository_dispatch` (`sync-docs`), `workflow_dispatch`, and daily at `40 0 * * *`, replacing only `docs/<repo-name>/` and `docs/index.html` with a `git pull --rebase` step so it coexists safely with `sync-blogs.yml`. A root `.nojekyll` file ensures GitHub Pages serves all Zensical static assets unmodified.
