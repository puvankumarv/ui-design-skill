# Sources

Every rule in this skill carries one of these tags. Values tagged **[verify]** have not yet been checked against their source; as of 0.4.0 none remain (see *Verified values* below), and any new design-system number must be added with the tag until it is checked. **[std]** marks common practice with no single confirming source: flag it to the user.

## Standards and platform guidance

| Tag | Source | Used for |
|---|---|---|
| `WCAG` | W3C, Web Content Accessibility Guidelines 2.2 (Recommendation, Oct 2023), https://www.w3.org/TR/WCAG22/ | Contrast, target size, focus, labels, motion, reflow |
| `WEBDEV` | Google, web.dev: Core Web Vitals, image and font performance, https://web.dev/articles/vitals | LCP / INP / CLS targets, image and font loading |
| `MDN` | Mozilla, MDN Web Docs, https://developer.mozilla.org/ | Modern CSS and HTML features |
| `HTML` | WHATWG HTML Living Standard, https://html.spec.whatwg.org/ | Semantic elements |
| `APG` | W3C WAI-ARIA Authoring Practices Guide, https://www.w3.org/WAI/ARIA/apg/ | Menus, tabs, dialogs, accordions |

## Design systems

| Tag | Source | Used for |
|---|---|---|
| `CARBON` | IBM Carbon Design System, https://carbondesignsystem.com/ | Spacing scale, data tables, motion durations and easing, dashboards |
| `POLARIS` | Shopify Polaris, https://polaris.shopify.com/ | Admin layouts, filters, empty states, settings |
| `ATLAS` | Atlassian Design System, https://atlassian.design/ | Forms, empty states, danger zones |
| `SLDS` | Salesforce Lightning Design System, https://www.lightningdesignsystem.com/ | Enterprise density, app body type |
| `M3` | Google Material Design 3, https://m3.material.io/ | Motion durations and easing |
| `GOVUK` | GOV.UK Design System, https://design-system.service.gov.uk/ | Form patterns, error messages, button labels |

## UX research

| Tag | Source | Used for |
|---|---|---|
| `NNG` | Nielsen Norman Group: B2B website usability research, form and table articles, https://www.nngroup.com/ | Pricing transparency, buying committees, proof, forms |
| `BAY` | Baymard Institute: form and checkout usability research, https://baymard.com/ | Labels, required / optional marking, inline validation, line length |

## This project's own research

| Tag | Source | Used for |
|---|---|---|
| `[archive]`, `[n/29]` | 29 B2B homepages, 4 pricing pages and 10 pricing components from the Inspo archive, captured 2026-11-22 (`../b2b-ui-research/site_survey.md`) | Hero layouts, visuals, CTAs, fold rules, style directions |
| `[live]`, `[n/8]` | 8 live B2B homepages + Linear pricing, recorded 2026-11-22 (`../b2b-ui-research/live_site_notes.md`) | Section order, CTA frequency, motion timings |

Site names appear in this skill only to cite where a structural pattern was observed. They are not endorsements, and their brands and content are never reused.

## Verified values

Checked on 2026-12-08 against each system's own published source (design tokens and styles in its public repository), not secondary write-ups.

| Value | Result | Source |
|---|---|---|
| Carbon motion durations: fast-01 70, fast-02 110, moderate-01 150, moderate-02 240, slow-01 400, slow-02 700ms | Confirmed | `carbon-design-system/carbon` `packages/motion/tokens/motion.tokens.json` |
| Carbon easings: standard productive `(0.2, 0, 0.38, 0.9)` / expressive `(0.4, 0.14, 0.3, 1)`; entrance `(0, 0, 0.38, 0.9)` / `(0, 0, 0.3, 1)`; exit `(0.2, 0, 1, 0.9)` / `(0.4, 0.14, 1, 1)` | Confirmed | same file; `packages/motion/src/tokens.ts` |
| Carbon spacing scale: 2, 4, 8, 12, 16, 24, 32, 40, 48, 64, 80, 96, 160px | Confirmed. `tokens.py` adds a 128px step Carbon doesn't have | `packages/layout/tokens/layout.tokens.json` |
| Carbon data-table row heights: xs 24, sm 32, md 40, lg 48 (default), xl 64px | Confirmed. Earlier notes listed only 32 / 48 / 64 as the main set | `packages/styles/scss/components/data-table/_data-table.scss` |
| Carbon zebra striping is optional | Confirmed: an opt-in `--zebra` modifier | same file |
| App body type 14px / 20px | Confirmed for Carbon `body-01` (14px × 1.42857); compact is 14/18. **Corrected** for Salesforce Lightning, which uses 13px (`font-size-3`) | `packages/type/src/styles.ts`, `scale.ts`; `salesforce-ux/design-system` `design-tokens/aliases/font-size.yml`, `ui/utilities/text/_index.scss` |
| Material 3 durations: short 50–200, medium 250–400, long 450–600ms | Confirmed; M3 also has extra-long 700–1000ms | `material-components/material-web` `tokens/versions/v0_192/_md-sys-motion.scss` |
| Material 3 emphasized easing `cubic-bezier(0.2, 0, 0, 1)` | Confirmed; the same curve as M3 standard (emphasized-decelerate is `(0.05, 0.7, 0.1, 1)`) | same file |
