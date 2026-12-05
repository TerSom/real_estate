---
name: "Car Rental Dashboard"
description: "Revenue-first operations dashboard over live car rental records for Odoo 20 Community."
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
  series-1: "#0f766e"
  series-2: "#0e7490"
  series-3: "#0369a1"
  series-4: "#4338ca"
  series-5: "#7e22ce"
  card-from: "#0f766e"
  card-to: "#115e59"
typography:
  display:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: "2.25rem"
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: "-0.03em"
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
    padding: "7px 12px"
    rounded: "4px"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    padding: "7px 12px"
    rounded: "4px"
  panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "8px"
    padding: "16px"
  card-panel:
    backgroundColor: "{colors.accent}"
    textColor: "#ffffff"
    rounded: "8px"
    padding: "18px 20px"

---
# Design System: Car Rental Dashboard

## Overview

**Creative North Star: "The Counter Ledger"**

The dashboard answers one question first — how is the business doing this month — and
then lets staff walk from that number down into the records behind it. A large headline
figure sits above a seven-day revenue chart; a right-hand rail carries the money and
fleet ratios; a saturated teal card panel offers the four actions staff take most; and
three analytical panels (category mix, fleet-health gauge, top vehicles) feed a closing
row of recent transactions and pending work.

Everything is derived from real `car.rental` records. Every figure is a button that
opens the filtered Odoo list or form, so the dashboard is a starting point rather than a
dead report.

**Key characteristics:**
- One hero number, one chart, then progressively finer detail
- Hairline-ruled flat panels on a cool slate ground; a single saturated teal card panel
- Tabular numerals on every figure, count, percentage and date
- Honest zero states: an empty database shows deliberate empty panels, never fake data
- Light-only: this Community build never serves a dark bundle (see Constraints)

## Colors

- **Cool Slate Ground** (`#f4f6f8`): page canvas behind all panels.
- **Crisp White Surface** (`#ffffff`): panel and row background.
- **Subtle Slate Tint** (`#f8fafc`): readout bar, toggle track, hovered rows.
- **Deep Graphite Ink** (`#111827`): headings and primary figures.
- **Slate Secondary Ink** (`#4b5563`): labels and secondary text.
- **Muted Slate Ink** (`#525c6b`): captions, axis ticks, empty-state copy.
- **Hairline Rule** (`#d8dee6` / `#e9edf2`): panel borders and internal dividers.
- **Operational Teal** (`#0f766e` / hover `#0d5e57`): primary action, chart bars,
  gauge fill, sparklines, focus rings.
- **Card Gradient** (`#0f766e` → `#115e59`): the one permitted gradient, used only on the
  fleet-ready card panel.
- **Semantic tints:** critical red `#dc2626` (downward delta, errors), warning amber
  `#b45309` (open invoices), info blue `#2563eb` (deliveries), clear green `#008a17`.
- **Category series:** five-step ramp `#0f766e`, `#0e7490`, `#0369a1`, `#4338ca`, `#7e22ce`
  for the stacked category bar and its legend swatches.

## Typography

Inherits the Odoo webclient sans-serif stack. Display figure `2.25rem/700` with
`-0.03em` tracking for the headline; panel titles `0.9375rem/700`; labels `0.75rem/600`;
body `0.875rem/400`. Every numeric value uses `font-variant-numeric: tabular-nums`.

## Layout

Centered `max-width: 1440px`, `20px 24px 28px` padding. Five bands:

1. **Header** — title, period label, Refresh / Export / New Rental.
2. **Headline** — "Revenue this month", the large figure, and a delta chip.
3. **Top grid** — hero chart (`2fr`) beside the key-figure rail (`1fr`).
4. **Card panel** — fleet-ready summary and four quick actions.
5. **Three-panel row** — categories, fleet-health gauge, top vehicles.
6. **Bottom row** — recent transactions (`3fr`) and needs-attention queues (`2fr`).

Collapse: top grid and bottom row stack at `<=1120px`; the three-panel row goes 2-then-1;
the card's actions wrap; nothing overflows horizontally at 400px (verified).

## Components

- **Hero chart:** seven CSS bar columns, 192px plot, hover/focus readout line, peak label,
  and a Chart/Table toggle with an equivalent data table.
- **Key-figure rail:** four full-width buttons (revenue, receivable, collected, fleet
  utilisation) with a progress bar on the last.
- **Card panel:** teal gradient surface, `1.75rem/700` fleet figure, four translucent
  white action buttons.
- **Category rows:** colour swatch, name, count, share, monthly revenue; opens the
  vehicle list filtered by category.
- **Fleet-health gauge:** SVG arc driven by `stroke-dasharray`, percentage in the centre,
  caption "x of y vehicles available".
- **Top vehicles:** label, plate, 7-point inline SVG sparkline, 12-month revenue.
- **Transaction rows:** customer, order number and plate, date, amount, payment-state tag
  (`Not invoiced` / `Open` / `Paid`).
- **Queue rows:** overdue returns, open invoices, pending deliveries and returns, each
  opening its filtered list; disabled with a muted style when the user lacks access.

## Do's and Don'ts

**Do** keep every figure clickable through to the underlying record.
**Do** use `tabular-nums` on all numbers so columns line up.
**Do** keep zero states explicit and neutral.
**Don't** add dark-mode styles: this build never serves `web.assets_web_dark`, so they
would be dead code. (Verified: `ir.http.color_scheme()` returns `"light"`.)
**Don't** add drop shadows or decorative gradients beyond the card panel.
**Don't** fabricate numbers when the database is empty.

## Constraints

`car.rental.order` is readable only for records the user created
(`create_uid = user.id`), so order-derived figures are per-user by design.
`account.move` needs `account.group_account_readonly` and `stock.picking` needs
`stock.group_stock_user`; the payload exposes `availability.invoices` and
`availability.transfers`, and the UI disables those rows when access is missing.
Rental models carry no `company_id`, so rental aggregates are single-company.
