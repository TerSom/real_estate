---
name: "Car Rental Dispatch"
description: "Calibrated counter dispatch and telemetry bay for Odoo 20 car rental operations."
colors:
  accent: "#0f766e"
  accent-hover: "#0d5e57"
  accent-tint: "#ecfdf5"
  bg: "#f4f6f8"
  surface: "#ffffff"
  surface-subtle: "#f8fafc"
  ink: "#111827"
  ink-secondary: "#4b5563"
  ink-muted: "#525c6b"
  border: "#d8dee6"
  border-subtle: "#e9edf2"
  baseline: "#9ca3af"
  critical: "#dc2626"
  critical-tint: "#fef2f2"
  warning: "#b45309"
  warning-tint: "#fffbeb"
  info: "#2563eb"
  info-tint: "#eff6ff"
  clear: "#008a17"
  series-available: "#00a87e"
  series-rented: "#257de0"
  series-maintenance: "#e5641f"
  label-on-segment: "#0b0b0b"
typography:
  display:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "-0.025em"
    fontFeature: "tnum"
  headline:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  title:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 700
    lineHeight: 1.45
    letterSpacing: "-0.01em"
  body:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.45
rounded:
  xs: "3px"
  sm: "4px"
  md: "6px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "12px"
  lg: "16px"
  xl: "20px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "7px 12px"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
    textColor: "{colors.surface}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "7px 12px"
  button-secondary-hover:
    backgroundColor: "{colors.surface-subtle}"
    textColor: "{colors.ink}"
  metric-cell:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    padding: "14px 16px"
  ledger-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
  count-pill:
    backgroundColor: "{colors.border-subtle}"
    textColor: "{colors.ink-secondary}"
    rounded: "{rounded.pill}"
    padding: "2px 7px"
  status-tag-out:
    backgroundColor: "{colors.info-tint}"
    textColor: "{colors.info}"
    rounded: "{rounded.sm}"
    padding: "2px 6px"
  status-tag-in:
    backgroundColor: "{colors.accent-tint}"
    textColor: "{colors.accent}"
    rounded: "{rounded.sm}"
    padding: "2px 6px"
---

# Design System: Car Rental Dispatch

## Overview

**Creative North Star: "The Calibrated Counter Dispatch Bay"**

Car Rental Dispatch treats daily rental operations as a high-legibility instrument bay rather than a passive reporting summary. Counter staff work in short, frequent bursts between vehicle handovers, returns, and billing handoffs, so live exception queues sit directly beneath a compact command strip and a 4-cell telemetry bar. Every surface is hairline-ruled, flat at rest, and anchored to tabular numerals so counts, IDR totals, and due dates align vertically without visual wobble.

Visual restraint is enforced by limiting color saturation to operational meaning. Cool slate grounds and crisp white panels carry the bulk of the interface, while a single deep operational teal accent marks primary actions, focus rings, and interactive drill-down links. Semantic alert tints appear only when an exception queue or overdue counter is non-zero.

**Key Characteristics:**
- Hairline-ruled (`1px solid`) flat containers with crisp value stepping from cool slate ground to white surface
- Exception-first hierarchy placing Overdue Rentals, Open Invoices, and Accessory Transfers above charts
- Tabular numerals (`tabular-nums`) across every metric, currency figure, axis tick, and timestamp
- Single operational teal accent paired with CVD-validated emerald, blue, and orange fleet telemetry series
- Full light and dark (`$o-webclient-color-scheme == dark`) parity via `--crd-*` CSS custom properties

## Colors

A cool-slate neutral architecture paired with one operational teal accent and CVD-validated semantic and telemetry series.

### Primary
- **Deep Operational Teal** (`accent`): Reserved for the primary CTA ("New Rental"), active focus-visible outlines, text selection, inline drill-down links, and hover arrow emphasis.
- **Deepened Operational Teal** (`accent-hover`): Hover state for the primary CTA and inline drill-down links.
- **Mint Wash** (`accent-tint`): Subtle background tint for incoming return direction tags.

### Neutral
- **Cool Slate Ground** (`bg`): Base canvas behind all dispatch bands (`#0f1217` in dark mode).
- **Crisp White Surface** (`surface`): Primary card, panel, telemetry strip, and secondary button background (`#181b22` in dark mode).
- **Subtle Slate Tint** (`surface-subtle`): Card headers, chart readout bar, segmented toggle track, and row hover states (`#1e232c` in dark mode).
- **Deep Graphite Ink** (`ink`): Primary headings, KPI values, ledger titles, and active controls (`#e5e7eb` in dark mode).
- **Slate Secondary Ink** (`ink-secondary`): Metric labels, legend labels, and inactive toggle text (`#9ca3af` in dark mode).
- **Muted Slate Ink** (`ink-muted`): Subtitles, timestamps, axis ticks, and empty-state copy (`#9ca3af` in dark mode).
- **Hairline Rule** (`border`): Outer container borders, command bar bottom rule, and secondary button strokes (`#2c3340` in dark mode).
- **Subtle Hairline Divider** (`border-subtle`): Internal cell dividers, ledger row separators, and chart gridlines (`#232934` in dark mode).
- **Chart Baseline Rule** (`baseline`): Grounded x-axis baseline for the 7-day revenue column chart (`#4b5563` in dark mode).
- **High-Contrast Segment Ink** (`label-on-segment`): Dark label text inside wide fleet allocation bar segments for AA+ contrast.

### Semantic & Telemetry
- **Critical Signal Red** (`critical` / `critical-tint`): Non-zero overdue return cells, alert count pills, and error panel borders.
- **Amber Warning** (`warning` / `warning-tint`): Non-zero open invoice count pills and warning status dots.
- **Dispatch Blue** (`info` / `info-tint`): Pending accessory transfer indicators and outgoing delivery tags.
- **Clear Nominal Green** (`clear`): Zero-exception status dots when a queue is clear.
- **Fleet Available Emerald** (`series-available`): Available vehicle segment and legend swatch (`#00a888` in dark mode).
- **Fleet Rented & Revenue Blue** (`series-rented`): Rented vehicle segment and weekly revenue bar columns (`#338ced` in dark mode).
- **Fleet Maintenance Orange** (`series-maintenance`): Maintenance vehicle segment and legend swatch (`#e76624` in dark mode).

### Named Rules
**The One-Accent Rule.** Operational teal is reserved strictly for primary actions, focus rings, and interactive links; never use it as decorative card chrome.
**The Honest Zero-State Rule.** Alert tints (`critical-tint`, `warning-tint`) apply only when counts exceed zero; clear queues revert to neutral ground with a nominal green status dot.

## Typography

**Display & Body Font:** Inherits Odoo 20 webclient sans-serif stack (`system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`)
**Character:** Compact, utilitarian, and numerically disciplined. Weight, tight negative tracking on large figures, and `tabular-nums` create hierarchy without introducing decorative display typefaces.

### Hierarchy
- **Display / KPI Figure** (700, `1.75rem`, `1.1` line-height, `-0.025em` tracking, `tabular-nums`): Primary numeric readouts inside the 4-cell telemetry strip.
- **Headline** (700, `1.25rem`, `1.2` line-height, `-0.02em` tracking): Command bar title ("Car Rental Dispatch").
- **Title** (700, `0.9375rem`, `1.45` line-height, `-0.01em` tracking): Section headings ("Action Queues") and telemetry panel titles.
- **Body** (400, `0.875rem`, `1.45` line-height): Base dashboard copy and error descriptions.
- **Label** (600, `0.75rem`, `1.45` line-height): Metric headers, metadata timestamps, table column headers, and toggle controls.

### Named Rules
**The Tabular Numerals Rule.** Every numeric counter, IDR currency amount, percentage, axis tick, and date string uses `font-variant-numeric: tabular-nums` so columns scan cleanly.

## Layout

The shell is centered within `max-width: 1440px` with `20px 24px 28px` outer padding (`14px 16px 24px` below `760px`). Four vertical bands stack in operational priority:

1. **Command Bar:** Single-row flex header with title and week/date metadata on the left, Refresh / Export / New Rental actions on the right (`14px` bottom padding and margin).
2. **Telemetry Strip:** 4-column equal grid (`repeat(4, minmax(0, 1fr))`) separated by `1px` internal dividers (`18px` bottom margin). Collapses to `2x2` at `<=760px`.
3. **Action Queues:** 3-column equal grid (`repeat(3, minmax(0, 1fr))`, `12px` gap) for Overdue Rentals, Open Invoices, and Accessory Transfers. Collapses to 2 columns at `<=1120px` and 1 column at `<=760px`.
4. **Telemetry Row:** Asymmetric `7fr 5fr` split (`12px` gap) pairing the 7-day Weekly Rental Revenue chart/table with Fleet Allocation & Flow. Stacks to `1fr` at `<=1120px`.

## Elevation & Depth

This system is flat by default and uses `1px solid` hairline borders paired with subtle surface value shifts (`bg` -> `surface` -> `surface-subtle`) rather than drop shadows. Depth and interactivity are signaled through background tint transitions (`0.14s`–`0.16s ease`), border contrast shifts, and a `2px` horizontal chevron nudge on hoverable ledger rows.

### Named Rules
**The Flat-By-Default Rule.** Cards, metric cells, and panels carry zero box-shadow at rest; boundaries are drawn exclusively with `1px solid` hairline rules.

## Shapes

Geometry is crisp and technical:

- **Containers & Cards:** `6px` border radius (`--crd-radius`) on the telemetry strip, ledger cards, telemetry panels, and alert banners.
- **Controls & Marks:** `4px` border radius (`--crd-radius-sm`) on action buttons, direction tags, readout bars, legend rows, and chart bar top corners (`4px 4px 0 0` with a flat square baseline).
- **Count Pills:** Full pill (`999px`) reserved strictly for queue count badges.
- **Status Dots:** `8px` circles indicating queue severity (`critical`, `warning`, `info`, `clear`).

## Components

### Buttons
- **Shape:** Tightly rounded (`4px` radius), inline-flex with `6px` icon gap and `7px 12px` padding.
- **Primary:** Solid `accent` background, `accent` border, white text, `0.8125rem` / `600` weight; darkens to `accent-hover` on hover.
- **Secondary:** `surface` background, `1px solid border`, `ink` text; shifts to `surface-subtle` with `baseline` border on hover.
- **Focus:** `2px solid accent` outline with `2px` offset on `:focus-visible`.

### Telemetry Strip Cells
- **Style:** Transparent button cells (`14px 16px` padding) inside a `6px`-rounded `surface` container with `1px solid border-subtle` right dividers.
- **States:** Hover shifts background to `surface-subtle`; non-zero overdue state applies `critical-tint` background and `critical` value ink.

### Ledger Cards & Rows
- **Corner Style:** `6px` radius with `1px solid border` and `overflow: hidden`.
- **Header:** `surface-subtle` background (`11px 14px` padding), `1px solid border-subtle` bottom rule, status dot + title on left, count pill on right.
- **Rows:** Full-width clickable buttons (`10px 14px` padding) separated by `1px solid border-subtle`. Hover shifts background to `surface-subtle` and nudges the trailing chevron `2px` right in `accent`.

### Segmented Toggle (Chart / Table)
- **Style:** `surface-subtle` track with `1px solid border`, `4px` radius, `2px` internal padding.
- **Buttons:** `3px 9px` padding, `3px` radius, `0.75rem` / `600` weight; active button switches to `surface` background and `ink` text.

### Weekly Revenue Bar Chart
- **Plot:** 7 equal columns (`192px` plot height), `22px` bar width (`16px` at `<=420px`), solid `1px` `border-subtle` gridlines and `baseline` x-axis.
- **Interaction:** Pointer hover or keyboard focus (`tabindex="0"`) updates the `surface-subtle` readout bar above the plot and brightens the active bar (`brightness(1.08)`). Peak day renders an inline compact label above the bar.

### Fleet Segmented Bar
- **Style:** `28px` tall horizontal flex bar with `2px` gaps and `4px`-rounded segments (`available`, `rented`, `maintenance`). Segments `>= 14%` render bold percentage labels in `label-on-segment`.

## Do's and Don'ts

### Do:
- **Do** use `1px solid` hairline rules (`--crd-border` / `--crd-border-subtle`) and surface stepping to separate operational bands.
- **Do** apply `font-variant-numeric: tabular-nums` to all KPI figures, currency amounts, percentages, chart ticks, and dates.
- **Do** provide keyboard focus (`:focus-visible` `2px` teal outline) and pointer parity on every interactive cell, ledger row, chart bar, and fleet segment.
- **Do** pair visual charts with a direct Table view toggle and honest zero-state messages with a drill-down link.

### Don't:
- **Don't** add kickers, eyebrows, or decorative marketing badges above section or page headings.
- **Don't** apply drop shadows to cards, metric cells, or panels.
- **Don't** color neutral KPI tiles with pastel gradients; reserve critical/warning tints for non-zero exception states.
- **Don't** use choreographed entrance animations; honor `prefers-reduced-motion: reduce` by disabling all transitions and loading shimmers.
