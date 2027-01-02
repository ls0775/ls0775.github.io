# ls0775.github.io

Personal static site publishing:
- **Blog journals** (4 series) synced via `scripts/sync_blogs.py` and `.github/workflows/sync-blogs.yml`
- **Zensical technical documentation** (8 apps) synced via `scripts/sync_docs.py` and `.github/workflows/sync-docs.yml`

## Blog publishing pipeline

Content is maintained in four journal-first repositories and synced as static HTML sharing `/blog/blog.css`:

1. **Homelab:** `ls0775/homelab` (`docs/blogs/`) -> published under `homelab/` (`/homelab/`, with `/blog/` redirecting to `/homelab/`)
2. **OpenShift Local:** `ls0775/OpenShiftLocal` (`docs/blogs/`) -> published under `openshiftlocal/` (`/openshiftlocal/`, with `/blog/openshiftlocal/` redirecting to `/openshiftlocal/`)
3. **1VD-FTV Tuning:** `ls0775/tuning-1VD-FTV` (`docs/blogs/`) -> published under `tuning-1vd-ftv/` (`/tuning-1vd-ftv/`)
4. **PDF Scans Cleanup:** `ls0775/pdfscans-cleanup` (`docs/blogs/`) -> published under `pdfscans-cleanup/` (`/pdfscans-cleanup/`)

- Source indexes are parsed from `docs/blogs/README.md` in each repository.
- Future-dated posts remain unpublished until `publish_date <= today`.
- Images referenced by published posts through relative paths or same-repository file URLs are copied into the series' generated `assets/` directory.

```bash
python3 scripts/sync_blogs.py
```

Branch overrides (`HOMELAB_REF`, `OPENSHIFTLOCAL_REF`, `TUNING_1VD_REF`, `PDFSCANS_REF`) can be used to preview unmerged branches.

## Zensical documentation pipeline (`docs/`)

Technical specification sites are pulled from source repositories via `scripts/sync_docs.py` and `.github/workflows/sync-docs.yml` (built with [Zensical](https://github.com/zensical/zensical)) and published under `/docs/<repo-name>/`:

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

### Required secrets

On each source repository (optional, enables immediate push-triggered sync):
- `SITE_SYNC_TOKEN` — fine-grained PAT with `Contents: Read and write` scoped to `ls0775/ls0775.github.io`.

On `ls0775/ls0775.github.io` (for reading private source repos):
- `HOMELAB_REPO_TOKEN` — shared read-only PAT covering the source repositories (with optional per-repo overrides in `sync-blogs.yml` / `sync-docs.yml`).
