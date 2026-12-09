---
name: "PlanWise AI"
description: "Calm, editorial, product-led light-mode design system for PlanWise AI consumer finance prototype."
---

## Overview

PlanWise AI is a consumer finance prototype designed to make dense market, portfolio, and planning information feel calm, trustworthy, and effortless to scan. Inspired by Apple.com's editorial clarity rather than dense enterprise dashboards or trading terminals, the interface relies on generous whitespace, crisp typographic hierarchy, neutral light surfaces, and a single confident blue accent.

Every figure clearly communicates its provenance—distinguishing real/reference data, user input, simulated portfolio numbers, example data, and unvalidated AI guidance. Green and red are strictly reserved for financial direction (gains and losses, positive and negative sentiment), never used decoratively.

## Colors

The palette is strictly light-mode only: pure white cards and pages (`#ffffff`) set against a subtle cool-gray section canvas (`#f5f5f7`), anchored by near-black primary text (`#1d1d1f`) and a single blue interactive accent (`#0071e3`, hover `#0077ed`). Hairline dividers (`#d2d2d7`) replace heavy borders and drop shadows.

- **Primary (`#0071e3`):** Used for primary pill actions, active controls, links, and focus rings.
- **Surfaces (`#ffffff`, `#f5f5f7`):** Crisp white for the page and cards; `#f5f5f7` for alternating section bands, subtle tracks, and secondary button fills.
- **Text (`#1d1d1f`, `#6e6e73`, `#86868b`):** Three-tier neutral hierarchy for headings/body, secondary metadata, and quiet disclaimers.
- **Financial & Status (`#1d8f4e`, `#d70015`, `#fff1f0` / `#b42318`):** Positive and negative direction indicators, plus calm warning banners for negative simulated balances or validation alerts.

```yaml
colors:
  primary: "#0071e3"
  on-primary: "#ffffff"
  primary-hover: "#0077ed"
  primary-container: "#ecf0ff"
  on-primary-container: "#00458f"
  surface: "#ffffff"
  on-surface: "#1d1d1f"
  surface-section: "#f5f5f7"
  on-surface-variant: "#6e6e73"
  muted: "#86868b"
  outline: "#d2d2d7"
  positive: "#1d8f4e"
  positive-container: "#eaf7ef"
  on-positive-container: "#146c3a"
  negative: "#d70015"
  warning: "#fff1f0"
  on-warning: "#b42318"
```

## Typography

**Archivo** is used for display and section headings with tight negative tracking to echo an editorial consumer-product feel. **Recursive** serves as the body and UI font for high legibility and crisp tabular numbers (`tabular-nums`) across prices, percentages, balances, and P/L figures. **Source Code Pro** is reserved exclusively for very small technical metadata, tickers when needed, and timestamps.

Every display and headline level above `32px` includes a corresponding `-mobile` token (`<= 32px`).

```yaml
typography:
  display-lg:
    fontFamily: "Archivo"
    fontSize: 44px
    fontWeight: 700
    lineHeight: 50px
    letterSpacing: -0.8px
  display-lg-mobile:
    fontFamily: "Archivo"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 38px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Archivo"
    fontSize: 32px
    fontWeight: 600
    lineHeight: 38px
    letterSpacing: -0.5px
  headline-md:
    fontFamily: "Archivo"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.3px
  headline-sm:
    fontFamily: "Archivo"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.2px
  title-md:
    fontFamily: "Recursive"
    fontSize: 17px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: -0.1px
  body-lg:
    fontFamily: "Recursive"
    fontSize: 17px
    fontWeight: 400
    lineHeight: 26px
    letterSpacing: 0px
  body-md:
    fontFamily: "Recursive"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Recursive"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 19px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Recursive"
    fontSize: 15px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  label-md:
    fontFamily: "Recursive"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Recursive"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
  mono-xs:
    fontFamily: "Source Code Pro"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 15px
    letterSpacing: 0.2px
```

## Layout & Spacing

Desktop uses a centered max-width container (`1280px`) with generous horizontal margins (`24px`–`32px`) and `48px`–`64px` vertical rhythm between major sections. Tablet (`1024px`) collapses two-column splits cleanly. Mobile (`390px`) uses a single-column layout with `20px`–`24px` gutters, minimum `44px` tap targets, a slim top bar, and a 6-item bottom tab bar with short labels (`Ideas`, `Goals`, `Watchlist`, `Trading`, `Assistant`, `Settings`).

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  section-lg: 64px
  page-margin: 24px
```

## Elevation & Depth

PlanWise AI uses **flat tonal layers and hairline dividers** instead of drop shadows, glassmorphism, or heavy borders. Cards sit on `#ffffff` with a `1px` `#d2d2d7` hairline border or rest on a `#f5f5f7` section background. Sticky navigation uses a solid `#ffffff` surface with a `1px` `#d2d2d7` bottom hairline—never `backdrop-blur` or translucent glass.

## Shapes

Cards use generous, calm corner radii (`18px`–`24px`). Primary and secondary buttons, segmented control thumbs, and provenance badges are pill-shaped (`9999px`). Inputs use `12px`–`14px` radii with `48px` height.

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 14px
  lg: 18px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Interactions feel crisp, quiet, and immediate. Hover and focus transitions settle within `120ms`, while collapsible disclosures and tab switches use a smooth `200ms` ease-out curve. Nothing loops, pulses, or animates layout geometry.

```yaml
motion:
  state-change:
    duration: 120ms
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

- **Tone of voice:** Calm, transparent, plain-spoken, and non-promotional. Explain financial concepts (stop distance, big-move chance, leverage risk) in plain English without jargon or hype.
- **Capitalisation:** Sentence case across all headings, buttons, badges, and navigation items (e.g., "Trade ideas", "Your sector", "AI · Not validated"). Never all-caps badges.
- **Provenance clarity:** Always label data sources explicitly (`Simulated`, `Example Data`, `AI · Not validated`, `User Input`, `Needs Review`).
- **Numbers:** Always use `tabular-nums` for prices, balances, percentages, and P/L. Format currency as `$1,000.00` and signed changes as `+$0.00 (+0.00%)` or `-$12.40 (-1.24%)`.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
