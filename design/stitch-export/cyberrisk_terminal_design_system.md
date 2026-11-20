---
name: "CyberRisk Terminal"
description: "A high-contrast, terminal-inspired command-line control room design system for cybersecurity financial-risk quantification and executive decision support."
---

## Overview

CyberRisk Terminal is a cybersecurity financial-risk decision-support platform built for two distinct audiences: executives who need crisp monetary risk figures (Expected Annual Loss, VaR, CVaR, ROSI) and security analysts who inspect asset inventories, CVE exploit likelihoods, and Monte Carlo simulation parameters.

The visual language is a **terminal / command-line control room** — polished, calm under pressure, and scannable rather than a retro gimmick. Near-black layered surfaces replace pure black to prevent halation, paired with 1px structural borders, monospace numerals and navigation, and clean neo-grotesque sans-serif reserved strictly for multi-sentence prose. Every status color is paired with an icon or explicit text tag so color is never the sole carrier of meaning.

## Colors

The palette uses **Phosphor Green** as the primary interactive and confirmation signal on deep slate-obsidian surfaces. Semantic accents carry strict domain meaning: **Amber** for warnings and stale data, **Crimson Red** for critical exposures and infeasible states, **Cyan** for informational telemetry and observed metrics, and **Violet** exclusively for ML-predicted values.

- **Surface & Layers:** Deep near-black canvas (`surface`) stepping outward to `surface-container-low`, `surface-container`, and `surface-container-high` for panels, drawers, and modals.
- **Primary (Phosphor Green):** Primary actions (`$ run assessment`, `$ optimize`), active navigation indicators, and positive risk-reduction deltas.
- **Semantic Accents:** Never used decoratively. Every badge, chip, and status bar pairs its semantic hue with a text label or icon.

```yaml
colors:
  primary: "#22C55E"
  on-primary: "#04180B"
  primary-container: "#0B2E1A"
  on-primary-container: "#86EFAC"
  secondary: "#22D3EE"
  on-secondary: "#041B20"
  secondary-container: "#082F3A"
  on-secondary-container: "#A5F3FC"
  tertiary: "#A78BFA"
  on-tertiary: "#160B2E"
  tertiary-container: "#26164A"
  on-tertiary-container: "#DDD6FE"
  warning: "#F59E0B"
  on-warning: "#1C1100"
  warning-container: "#2E1E04"
  on-warning-container: "#FDE68A"
  error: "#F87171"
  on-error: "#220505"
  error-container: "#3B0D0D"
  on-error-container: "#FECACA"
  surface: "#0A0D0E"
  on-surface: "#E6EDF3"
  surface-dim: "#07090A"
  surface-container-low: "#101518"
  surface-container: "#151C21"
  surface-container-high: "#1C252C"
  on-surface-variant: "#94A3B8"
  outline: "#2B3945"
  outline-variant: "#1E2830"
```

## Typography

CyberRisk Terminal uses **Spline Sans Mono** (with system monospace fallback) for all numbers, financial figures, tables, navigation items, breadcrumbs, badges, and command buttons, ensuring strict vertical alignment via `tabular-nums`. **Wix Madefor Display** is used for large executive KPI figures and page titles, while **Instrument Sans** is reserved exclusively for long-form methodology prose, explanations, and multi-line callouts.

```yaml
typography:
  display-lg:
    fontFamily: "Wix Madefor Display"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Wix Madefor Display"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Spline Sans Mono"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Spline Sans Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0.2px
  label-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.3px
  label-sm:
    fontFamily: "Spline Sans Mono"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.4px
```

## Layout & Spacing

The application uses a **12-column fluid grid** inside the main content area, anchored by a persistent 240px left command sidebar on desktop (`1440px`), collapsing to a 64px icon rail on tablet (`768px–1024px`) and a slide-over drawer on mobile (`390px`). A strict 4px/8px spacing scale governs internal padding and section gaps so tables, KPI cards, and chart frames align cleanly.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy is established through **tonal surface stepping and crisp 1px structural borders** rather than drop shadows. Base canvas (`surface`) sits at `#0A0D0E`, cards and chart frames sit on `surface-container-low` (`#101518`) with `1px solid outline` (`#2B3945`), and interactive drawers, command palettes, and popovers step up to `surface-container` (`#151C21`) or `surface-container-high` (`#1C252C`). Subtle 1px box-drawing corner ticks and a faint phosphor focus ring (`ring-primary`) provide terminal precision without neon clutter.

## Shapes

Corner radii are tight and architectural to reinforce the command-line control room aesthetic. Cards, inputs, and buttons use crisp 4px (`sm`) or 6px (`DEFAULT`) corners, while status chips and data-label badges use 2px (`xs`) or pill (`full`) only for live indicator dots.

```yaml
rounded:
  xs: 2px
  sm: 4px
  DEFAULT: 6px
  md: 8px
  lg: 12px
  full: 9999px
```

## Motion & Micro-interaction

Motion is crisp, mechanical, and strictly CSS-only (no WebGL or heavy canvas loops). Interactive hover states and focus rings resolve in 100ms, drawers and command palette overlays enter in 200ms, and a CSS-only blinking block cursor (`_`) signals active terminal prompts. All animations respect `prefers-reduced-motion` and the global **"Reduce effects"** shell toggle, which disables scanlines, glow transitions, and cursor blink.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

Copy is **concise, transparent, and epistemically honest**. Every financial metric, ML prediction, and governance mapping is framed as an estimate requiring qualified human review.

- **Capitalisation:** Sentence case for headings and descriptions; uppercase or `[ BRACKETED ]` monospace tags for data-label badges (`OBSERVED`, `PREDICTED`, `SYNTHETIC`, `USER_PROVIDED`, `IMPORTED`, `SIMULATED`) and `[ TAB ]` toggles.
- **Action Labels:** Command-line verb syntax for primary execution actions (`$ run assessment`, `$ optimize`, `$ export csv`), and clear verb phrases for secondary actions (`Add asset`, `Review mapping`, `Retry connection`).
- **Numbers & Currency:** All monetary figures use **INR (`₹`) with Indian digit grouping** (e.g. `₹1,50,000`, `₹4,82,50,000`) and `tabular-nums`. All charts include explicit units (`INR`, `%`, `CVSS`) and a one-line plain-text summary alternative beneath the chart.
- **Error & Empty States:** Always state what happened, why, and the concrete next action (`Retry API`, `Upload dataset`, `Adjust budget constraint`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html`: `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html`: `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html`: `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Table** → `@components/table.html`: `table-standard`, `table-interactive`, `table-selectable`
- **Tabs** → `@components/tabs.html`: `tabs-horizontal`, `tabs-with-icon`
