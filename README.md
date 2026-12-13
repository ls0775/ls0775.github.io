# ls0775.github.io

Personal static site and project notes publishing target.

## Publishing pipeline

Content is maintained in seven source repositories and synced into this repository as static HTML sharing `/blog/blog.css`:

1. **Homelab:** `ls0775/homelab` (`docs/blogs/`) -> published under `homelab/` (`/homelab/`, with `/blog/` redirecting to `/homelab/`)
2. **OpenShift Local:** `ls0775/OpenShiftLocal` (`docs/blogs/`) -> published under `openshiftlocal/` (`/openshiftlocal/`, with `/blog/openshiftlocal/` redirecting to `/openshiftlocal/`)
3. **wheretolive:** `ls0775/wheretolive.ls0775.com` (`docs/blogs/`) -> published under `wheretolive/` (`/wheretolive/`)
4. **Linux Ancestry:** `ls0775/linuxancestry.ls0775.com` (`docs/blogs/`) -> published under `linuxancestry/` (`/linuxancestry/`)
5. **Follow the Money:** `ls0775/followthemoney.ls0775.com` (`docs/blogs/`) -> published under `followthemoney/` (`/followthemoney/`)
6. **1VD-FTV Tuning:** `ls0775/tuning-1VD-FTV` (`docs/blogs/`) -> published under `tuning-1vd-ftv/` (`/tuning-1vd-ftv/`)
7. **PDF Scans Cleanup:** `ls0775/pdfscans-cleanup` (`docs/blogs/`) -> published under `pdfscans-cleanup/` (`/pdfscans-cleanup/`)

- Source indexes are parsed from `docs/blogs/README.md` in each repository.
- Future-dated posts remain unpublished until `publish_date <= today`.

### Manual sync

```bash
python3 scripts/sync_blogs.py
```

Locally, `sync_blogs.py` falls back to `gh auth token` when token env vars are not set. Branch overrides (`HOMELAB_REF`, `OPENSHIFTLOCAL_REF`, `WHERETOLIVE_REF`, `LINUXANCESTRY_REF`, `FOLLOWTHEMONEY_REF`, `TUNING_1VD_REF`, `PDFSCANS_REF`) can be used to preview unmerged branches.

### Automated sync

GitHub Actions workflow `.github/workflows/sync-blogs.yml` runs:
- on demand via `workflow_dispatch`
- daily on schedule (`20 0 * * *`)

If generated output changes (including newly untracked post directories under `homelab/`, `openshiftlocal/`, `wheretolive/`, `linuxancestry/`, `followthemoney/`, `tuning-1vd-ftv/`, `pdfscans-cleanup/`, and `blog/`), it commits and pushes updates automatically.

### Required secrets for private source repos

Set repository secrets on `ls0775/ls0775.github.io` with `Contents: Read-only` access to the source repositories:

- `HOMELAB_REPO_TOKEN` — read access to `ls0775/homelab` (and optionally the other repos if scoped together)
- `OPENSHIFTLOCAL_REPO_TOKEN` — dedicated PAT with read access to `ls0775/OpenShiftLocal` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `WHERETOLIVE_REPO_TOKEN` — dedicated PAT with read access to `ls0775/wheretolive.ls0775.com` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `FOLLOWTHEMONEY_REPO_TOKEN` — dedicated PAT with read access to `ls0775/followthemoney.ls0775.com` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `TUNING_1VD_REPO_TOKEN` — dedicated PAT with read access to `ls0775/tuning-1VD-FTV` (optional if `HOMELAB_REPO_TOKEN` covers it)
- `PDFSCANS_REPO_TOKEN` — dedicated PAT with read access to `ls0775/pdfscans-cleanup` (optional if `HOMELAB_REPO_TOKEN` covers it)
