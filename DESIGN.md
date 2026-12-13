# Design system: Technical Editorial

Rules for the static personal site (`index.html`, `/homelab/`, `/openshiftlocal/`, `/wheretolive/`, `/linuxancestry/`, `/followthemoney/`, `/tuning-1vd-ftv/`, and `/pdfscans-cleanup/`), combining a calm, flat paper aesthetic with responsive desktop and mobile grids.

## Principles

1. **Technical Editorial.** Warm off-white paper canvas, crisp dark ink, hairline structural rules, and a single restrained slate-blue accent (`--accent`) for index numbers, active filters, and focus rings.
2. **Flat & calm.** No shadows, gradients, glows, rounded card grids, or entrance animations. Separate sections with spacing and 1px/2px hairline rules only.
3. **Intentional typography.** Pair an editorial serif display face (**Newsreader**) for titles and headings with **IBM Plex Sans** for body copy and **IBM Plex Mono** (tabular numerals) for dates, entry numbers, tags, and code. Self-host all `.woff2` files under `fonts/` — never load fonts from a CDN.
4. **Responsive composition.** Stretch fluidly up to `68rem`–`72rem` instead of locking to a narrow mobile column:
   - Home (`/`): asymmetric 2-column split at `>= 860px`.
   - Series index (`/homelab/`, `/openshiftlocal/`, `/wheretolive/`, `/linuxancestry/`, `/followthemoney/`, `/tuning-1vd-ftv/`, `/pdfscans-cleanup/`): sticky `16.5rem` left rail (intro + frequency-sorted tag filter) beside the post feed at `>= 960px`; collapsible `<details>` tag drawer on smaller viewports.
   - Article view: sticky `14rem` metadata rail at `>= 1060px` alongside `68ch` reading measure, with horizontally scrollable `<pre>` code blocks and `<markdown-accessiblity-table>` tables (`min-width: 0` on all grid content items).
5. **Progressive enhancement only.** Keep individual post pages and home JS-free; restrict client-side JS strictly to tag filtering on index pages (`history.pushState` + `popstate` + `URLSearchParams`, safe DOM `textContent` updates only).

## Tokens

All colours and font stacks live in `:root`. Never hardcode a colour outside `:root`.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#f6f4ef` | page canvas |
| `--surface` | `#eeebe3` | table headers, filter status bar |
| `--text` | `#1c1b18` | body copy, headings, links |
| `--muted` | `#636059` | secondary text, dates, inactive tags |
| `--rule` | `#dedad0` | standard 1px dividers |
| `--rule-strong` | `#1c1b18` | section top rules |
| `--accent` | `#1d4e5f` | entry numbers, active tag, hover & focus ring |
| `--accent-soft` | `rgba(29, 78, 95, 0.08)` | active filter chip tint |
| `--link` | `#1c1b18` | resting link text |
| `--link-underline` | `#b2ada1` | resting underline colour |
| `--code-bg` | `#eeebe3` | inline code and fenced `<pre>` blocks |

## Self-hosted Fonts (`fonts/`)

- `newsreader-400.woff2`, `newsreader-500.woff2`, `newsreader-400-italic.woff2`
- `ibm-plex-sans-400.woff2`, `ibm-plex-sans-500.woff2`, `ibm-plex-sans-600.woff2`
- `ibm-plex-mono-400.woff2`, `ibm-plex-mono-500.woff2`

Keep `theme-color` equal to `#f6f4ef` (`--bg`), keep `overscroll-behavior: none`, `100svh`, `safe-area-inset-*` padding, and disable transitions under `@media (prefers-reduced-motion: reduce)`.
