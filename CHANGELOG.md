# Changelog

## 0.5.0 (2026-12-09)

- Audit a live page by URL: `check_page.py https://…` fetches the page (following redirects), resolves `<base href>`, and checks it together with its linked stylesheets and one level of `@import`. Font-service CSS is skipped. Responses are capped in size (3 MB page, 1.5 MB per stylesheet, 20 stylesheets) and time, only http and https are allowed, and requests carry a generic User-Agent.
- New `net-*` findings: `net-stylesheet` when a stylesheet couldn't be loaded (so its rules weren't checked), and `net-js-rendered` when the served HTML is nearly empty because JavaScript builds the page, so a clean result isn't mistaken for a pass.
- `--fix` works on URLs too, writing the fixed copy to `--out`.
- MCP: `check_page` and `fix_page` accept `url` as an alternative to `html`; the `audit_page` prompt uses it.
- New `fetch.py`; 9 new tests run against a local HTTP server, so CI never needs the internet.
- TLS works on Pythons with an empty certificate store (the python.org macOS installer): the fetcher falls back to certifi or the system CA bundle, never disables verification, and explains how to fix it if no bundle is found.
- Fewer false positives, found by auditing live sites (gov.uk went from 14 errors to 2): contrast skips disabled controls (exempt under WCAG 1.4.3), decorative icon parts, and text coloured exactly like its background; target size only looks at the element a selector styles, not its ancestors, pseudo-elements or inner icon parts.

## 0.4.0 (2026-12-08)

- Verified every design-system number against the systems' own published sources (design tokens and styles in their public repositories) and removed all [verify] tags. A new *Verified values* table in `references/sources.md` lists each value, the result and the exact source file.
- Confirmed: Carbon motion durations and all six easing curves, the spacing scale, data-table row heights (now listed in full: 24 / 32 / 40 / 48 default / 64px), opt-in zebra striping, and `body-01` at 14/20px; Material 3 duration ranges and emphasized easing.
- Corrected: Salesforce Lightning body text is 13px (`font-size-3`), not 14px. `pages/app-screens.md` now gives Carbon's 14/20 (and 14/18 compact) as the default and SLDS 13px as the denser option.
- Added: Carbon's expressive entrance and exit curves in `motion.md`, Material 3's extra-long durations, and a note that `tokens.py`'s 128px spacing step isn't in Carbon.
- Tests pin the motion tokens to Carbon's curves, check the spacing scale, and fail if an unverified value is left in the references.

## 0.3.0 (2026-11-30)

- Every checker finding now carries a `fix`: the exact change to make. Contrast failures get a passing colour with the same hue (and a fill alternative for coloured buttons), unlabelled fields get a label built from their placeholder, buzzwords get a per-word rewrite hint, and generic headings get a benefit-led pattern. Findings also say whether they're `autofix`able.
- `check_page.py --fix` applies the safe automatic fixes and writes `<name>.fixed.html` (or `--in-place` / `--out`): doctype, lang, charset, viewport; lazy-loading below the fold and an eager, high-priority hero image; image width and height read from local PNG, GIF, JPEG and WebP files; Google Fonts `display=swap`; `defer` on blocking scripts; `muted playsinline` on autoplay video; autocomplete on personal fields; `100vh` to `100dvh`; `color-scheme` for dark themes; a reduced-motion block. It never touches content, colours, alt text or layout, and running it twice changes nothing.
- New MCP tool `fix_page`; `check_page` findings include `fix` and `autofix`.

## 0.2.0 (2026-11-28)

- New example pages: a SaaS pricing page (billing toggle, plan cards, comparison table) and an API dashboard in the developer style (dark by default, light theme, KPI cards, charts, data table with density toggle). Examples now cover the homepage, pricing and app-dashboard blueprints in two style directions.
- Checker: transparent backgrounds are no longer measured for contrast (they showed false failures on dark themes).
- Checker: on pricing pages the primary CTA is expected in the plan cards rather than the hero, as the pricing blueprint specifies.
- Checker: app screens are exempt from the unsourced-stat rule, since their figures are the user's own data.

## 0.1.0 (2026-11-24)

First version.

- Skill with 8 page modules (homepage, pricing, product-feature, solution, security-trust, demo-request, industrial, app-screens) and shared references for components, cards, styles, motion, accessibility, modern web, AI slop, copy and inspiration.
- Page checker with accessibility, semantic HTML, performance, modern CSS, motion, B2B conversion and AI-slop rules.
- Design tokens for 5 style directions, with contrast-safe handling of any brand accent.
- Page blueprints per page type and sales motion.
- MCP server (dual-era protocol) with tools, resources, prompts and completions.
- Example SaaS homepage that passes the checker.
- Research notes from 29 archive homepages, 8 live B2B sites and public design systems.
