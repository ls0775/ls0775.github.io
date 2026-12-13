# Copilot instructions for `ls0775.github.io`

## Build, test, and lint commands

This repository is a static site with no configured build, test, or lint toolchain in-repo.

- **Run locally:** `python3 -m http.server 8000` then open `http://localhost:8000`
- **Regenerate blog pages:** `python3 scripts/sync_blogs.py` (see `README.md`)
- **Automated tests/lint:** not configured (`node --check` can sanity-check the inline index filter script)

## Design system

**All visual decisions follow [`DESIGN.md`](../DESIGN.md).** Read it before touching any HTML or CSS.

## High-level architecture

- The home page is `index.html`, styled by `style.css` (`max-width: 68rem` asymmetric split at `>= 860px`). There is no JavaScript on `/` or on individual article pages.
- The seven writing series build into `homelab/` (`/homelab/`), `openshiftlocal/` (`/openshiftlocal/`), `wheretolive/` (`/wheretolive/`), `linuxancestry/` (`/linuxancestry/`), `followthemoney/` (`/followthemoney/`), `tuning-1vd-ftv/` (`/tuning-1vd-ftv/`), and `pdfscans-cleanup/` (`/pdfscans-cleanup/`), with `blog/index.html` redirecting `/blog/` -> `/homelab/` and `blog/openshiftlocal/index.html` redirecting `/blog/openshiftlocal/` -> `/openshiftlocal/`. All pages are **generated** by `scripts/sync_blogs.py` — edit the template in that script, not the generated HTML. `blog/blog.css` is hand-maintained.
- Both stylesheets share identical `:root` tokens from `DESIGN.md` and self-host Newsreader, IBM Plex Sans, and IBM Plex Mono (`.woff2`) from `fonts/`.

## Key conventions in this codebase

- Semantic HTML in `index.html`; all styling in `style.css` and `blog/blog.css`. Keep progressive-enhancement JS restricted to tag filtering on index pages (built safely with DOM nodes, never `innerHTML`).
- Colours live only in `:root`. Never hardcode a colour in a component rule; extend the tokens instead.
- No shadows, blur, gradients, glows, or entrance animations. Disable transitions under `prefers-reduced-motion`.
- Keep `min-width: 0` on CSS Grid content items (`post-content`, `post-body`, `post-list-wrap`) so wide `<pre>` and `<markdown-accessiblity-table>` blocks scroll horizontally cleanly on mobile.
- Keep `overscroll-behavior: none`, `100svh`, `max(..., env(safe-area-inset-*))` padding, and `theme-color` equal to `#f6f4ef` (`--bg`).
