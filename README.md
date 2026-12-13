# ls0775.github.io

Personal static site and blog publishing target.

## Blog publishing pipeline

Blog source content is maintained in two source repositories and synced into this repository as static HTML sharing `/blog/blog.css`:

1. **Main Homelab Series:** `ls0775/homelab` (`docs/blogs/`) -> published under `homelab/` (`/homelab/`, with `/blog/` redirecting to `/homelab/`)
2. **OpenShift Local Side-Lab Series:** `ls0775/OpenShiftLocal` (`docs/blogs/`) -> published under `blog/openshiftlocal/` (`/blog/openshiftlocal/`)

- Source calendars are parsed from `docs/blogs/README.md` in each repository.
- Future-dated posts remain unpublished until `publish_date <= today`.

### Manual sync

```bash
python3 scripts/sync_blogs.py
```

Locally, `sync_blogs.py` falls back to `gh auth token` when `HOMELAB_REPO_TOKEN` / `OPENSHIFTLOCAL_REPO_TOKEN` are not set. Branch overrides (`HOMELAB_REF`, `OPENSHIFTLOCAL_REF`) can be used to preview unmerged branches.

### Automated sync

GitHub Actions workflow `.github/workflows/sync-blogs.yml` runs:
- on demand via `workflow_dispatch`
- daily on schedule (`20 0 * * *`)

If generated blog output changes (including newly untracked post directories under `homelab/` and `blog/`), it commits and pushes updates automatically.

### Required secrets for private source repos

Set repository secrets on `ls0775/ls0775.github.io` with `Contents: Read-only` access to the source repositories:

- `HOMELAB_REPO_TOKEN` — read access to `ls0775/homelab` (and optionally `ls0775/OpenShiftLocal`)
- `OPENSHIFTLOCAL_REPO_TOKEN` — dedicated PAT with read access to `ls0775/OpenShiftLocal` (optional if `HOMELAB_REPO_TOKEN` covers both repos)

```bash
gh secret set OPENSHIFTLOCAL_REPO_TOKEN --repo ls0775/ls0775.github.io
```
