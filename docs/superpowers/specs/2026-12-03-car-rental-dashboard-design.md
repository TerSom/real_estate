# Car Rental Dashboard — Design

Date: 2026-12-03
Module: `custom_addons/car_rental_dashboard/`
Status: awaiting approval

## Intent

The existing `car_rental_dashboard` addon ships one client action, "Car Rental
Dispatch": a KPI strip, three action-queue ledgers, a weekly revenue chart and a
fleet-allocation panel. It is operationally sharp but visually plain, and it exposes
only a slice of what `car_rental` actually stores.

The owner wants a dashboard that reads like the reference screenshot: a large
headline figure over a chart, a right-hand statistics rail, a saturated "card" panel
with quick actions, a row of three analytical panels (category breakdown, a gauge,
a ranked list), then a recent-transactions list beside an action panel. The content
must come from the real `car_rental` data model — vehicles, orders, customers,
categories, features, mileage, invoices, and stock transfers — not from invented
finance data.

**Why:** the counter staff currently have to open four separate menus to answer "how
is the business doing today". A single scannable page over real records is the point;
the visual style is the delivery mechanism.

## Goals

- One client action under the existing Car Rental menu, replacing "Car Rental Dispatch".
- Mirror the reference screenshot's composition: hero + rail, card panel, 3-panel row,
  transaction list + action panel.
- Every figure derived from real `car_rental` records through one batched server method.
- Every number clickable through to the underlying Odoo list/form records.
- Honest zero states: the `car_rental` development database is currently empty, and the
  page must look deliberate rather than broken when it is.
- Light-mode parity with the Odoo 20 webclient, with `prefers-reduced-motion` honoured.
  (This Community build has no reachable dark scheme — see Constraints.)
- No new JS dependencies; charts drawn with CSS and inline SVG.

## Non-goals

- A custom sidebar or topbar. The Odoo webclient shell stays; the dashboard fills the
  content area only. (Confirmed with the owner.)
- A second dashboard page. This replaces Dispatch rather than sitting beside it.
- Chart.js, any external chart library, or any network-loaded asset.
- New persistent models. This is a read-only projection; the only new Python is an
  `AbstractModel` service method.
- Changing `car_rental`, `car_rental_account` or `car_rental_stock` business logic.
- PDF reports, email digests, or scheduled analytics.

## Anti-goals

- A page that shows fabricated numbers when there are no records.
- A second navigation system competing with Odoo's.
- Decorative gradients, drop shadows, or marketing kickers that the reference screenshot
  does not have.
- A dashboard that hard-codes `IDR` or a company currency; it must use `env.company.currency_id`.

## Constraints

- **Odoo 20 Community, this checkout.** Verified against local source: `_read_group`
  signature (`odoo/orm/models.py:1996`), `.oi` Material Symbols icon class
  (`addons/web/static/src/webclient/icons.scss:68`), client-action registration
  (`registry.category("actions").add`).
- **Dark mode does not exist in this build.** `addons/web/models/ir_http.py:78` returns
  the literal `"light"`; nothing writes a `color_scheme` cookie; and
  `addons/web/views/webclient_templates.xml:301` loads `web.assets_web_dark` only when
  that value is `"dark"`. `web_enterprise` is not installed. So `$o-webclient-color-scheme`
  is always `bright` and a `@if ... == dark` block is dead code. The dashboard ships
  light-only; dark tokens are not written, because they would never be served.
- **House web rules** from `skills/odoo-web-guidelines/`: files organised by feature;
  no getters (use Owl `computed` or plain functions); no RPC in loops; one batched call;
  every icon gets `role="img"` plus `aria-hidden` or a label; `o_` class prefixes;
  4-space SCSS indent; Owl 3 hooks only.
- **Access control.** The server method must read through the ORM as the current user,
  so existing `ir.access` restrictions apply. No `sudo()`.
- **Data volume.** All aggregates via `_read_group` and `search_count`, never Python
  loops over full recordsets for counting. Detail lists capped at 5–8 rows each.
- **Scope is what the user may read.** `car_rental/security/ir.access.csv:5-7` restricts
  `car.rental.order` to `create_uid = user.id` for every rental group, so order-derived
  figures are per-user by design. No ACL change is part of this work. `account.move` and
  `stock.picking` need `account.group_account_readonly` / `stock.group_stock_user`
  respectively, which rental groups do not imply — hence the `availability` flags and
  the zeroed sections for users without them.
- **Single company for rental data.** `car.rental.order` and `car.rental.vehicle` have no
  `company_id` field, so rental aggregates are single-company by construction.
  `account.move` and `stock.picking` are scoped by their own multi-company `ir.access`
  rules. Adding `company_id` to rental models is out of scope.

## Approaches Considered

1. **Replace the action in `car_rental_dashboard` and rebuild its OWL component.**
   Same module, same menu id, new template/SCSS/JS. The dashboard's `depends` already
   pulls in the accounting and stock bridges that supply invoices and transfers.
   *Trade-off:* the largest diff, but no new module, no duplicate menu, no migration
   of anything else. Chosen.

2. **Add a new `car_rental_analytics` addon beside the existing dashboard.**
   *Trade-off:* two dashboards to maintain, two menu entries competing for the same
   job, and duplicated data plumbing. Rejected — the owner chose "replace".

3. **Keep the Dispatch structure and only restyle it.**
   *Trade-off:* smallest diff, but the composition stays strip-plus-three-cards and
   never resembles the reference. Rejected — the owner chose "mirror the screenshot".

## Chosen Approach

Replace the contents of `car_rental_dashboard` with the screenshot composition while
keeping the module boundary, the action tag (`car_rental_dashboard.dashboard`), the menu
id, and the existing `depends` list.

### Layout

Content area only, max-width `1440px`, `20px 24px 28px` padding.

```
┌─────────────────────────────────────────────────────────────┐
│ Pendapatan bulan ini        Rp 48.200.000     [Refresh][+]  │  header
│ <hero number> + delta chip                                  │
├──────────────────────────────┬──────────────────────────────┤
│ HERO PANEL                   │ STATS RAIL                   │
│ 7-day revenue bars           │ Pendapatan      Rp …         │
│ legend + readout             │ Piutang         Rp …         │
│                              │ Terkumpul       Rp …         │
│                              │ ─────────────────────────    │
│                              │ Utilisasi armada 68%         │
├──────────────────────────────┴──────────────────────────────┤
│ CARD PANEL (saturated accent surface, like the bank card)   │
│  Armada siap sewa · 12 kendaraan       [4 quick actions]    │
├───────────────┬────────────────┬────────────────────────────┤
│ PER KATEGORI  │ KESEHATAN      │ ARMADA TERATAS             │
│ stacked bar   │ radial gauge   │ ranked rows + sparkline    │
│ + legend list │ 75%            │                            │
├───────────────┴────────────────┴────────────────────────────┤
│ TRANSAKSI TERBARU (list)     │ PERLU TINDAKAN (queues)      │
└──────────────────────────────┴──────────────────────────────┘
```

Responsive collapse: hero+rail stacks at `<=1120px`; the 3-panel row goes 2-then-1;
the bottom row stacks at `<=900px`; the card panel's quick actions wrap to 2×2 below
`760px`. Every panel is `min-width: 0` so grid children can shrink.

### Data contract

One method, `car.rental.dashboard.get_dashboard_data()`, returning a dict. All
currency values are raw floats; the client formats with the company currency passed in
the payload (`currency`, `currency_position`, `decimal_places`), never a hard-coded `IDR`.

```python
{
  "today": "2026-12-03",
  "period_label": "Desember 2026",
  "currency": {"name": "USD", "symbol": "$", "position": "before", "decimals": 2},
  "headline": {
      "label": "Revenue this month",
      "amount": 0.0,
      "delta_pct": None,          # None when no previous-month data
      "delta_direction": "up|down|flat",
  },
  "revenue": {                     # 7 days of the current week
      "total": 0.0,
      "bars": [{"label": "Mon", "amount": 0.0, "share_pct": 0}],
      "has_data": False,
  },
  "rail": {
      "revenue": 0.0,              # confirmed + done orders this month
      "receivable": 0.0,           # residual on posted rental invoices
      "collected": 0.0,            # paid rental invoices this month
      "utilisation_pct": 0,        # rented / total vehicles
  },
  "fleet": {
      "total": 0, "available": 0, "rented": 0, "maintenance": 0,
      "ready_label": "Ready for counter handover",
  },
  "categories": [                  # top 5 by vehicle count
      {"id": 3, "name": "SUV", "count": 4, "share_pct": 33,
       "rented": 2, "revenue": 1200.0},
  ],
  "health": {                      # "fleet health" gauge
      "pct": 0,                    # available / total * 100
      "available": 0, "total": 0,
      "label": "Available vehicles",
  },
  "top_vehicles": [                # top 5 by order revenue, 12-month window
      {"id": 7, "plate": "B 1234 XY", "brand": "Toyota", "model": "Avanza",
       "revenue": 1200.0, "orders": 3, "spark": [0, 1, 2, 1, 3, 2, 4]},
  ],
  "transactions": [                # 8 most recent orders
      {"id": 12, "name": "RENT/2026/0012", "partner": "Budi",
       "vehicle": "B 1234 XY", "amount": 350.0,
       "date": "2026-12-02", "state": "confirmed",
       "payment_state": "not_paid"},
  ],
  "queues": {
      "overdue": [...], "unpaid": [...],
      "outgoing": [...], "incoming": [...],
  },
  "kpis": {                        # retained for the quick-action panel
      "active_rentals": 0, "completed_orders": 0, "overdue_orders": 0,
      "vehicles": 0, "available_vehicles": 0,
  },
}
```

Aggregation rules:
- Revenue = `sum(total_amount)` on orders with `state in ('confirmed','done')`.
- Receivable = `sum(amount_residual)` on posted `out_invoice` rows linked to a rental order.
- Collected = posted, `payment_state = 'paid'` rental invoices this month.
- Health gauge = available ÷ total vehicles, rendered as "x of y vehicles ready".
- Top vehicles sparkline = last 7 months of order revenue, grouped by `date_start:month`.

### Interaction rules

- Every KPI, rail figure, category row, gauge, vehicle row, transaction row and queue
  row is a `<button>` that opens the corresponding Odoo list or form action.
- Header actions: **Refresh** (re-fetch, keeps current data visible, shows inline error
  on failure), **New Rental** (opens `car.rental.order` form), **Export** (existing
  export wizard).
- Hero chart has a Chart/Table toggle, matching the existing pattern, and a hover/focus
  readout line.
- Loading state is a skeleton matching the new grid; error state is a bordered alert
  with retry. Both already exist in the current component and are carried over.

### Visual direction

Carry over the existing design tokens in `DESIGN.md` (cool slate ground, teal accent,
hairline borders, tabular numerals) and extend them for the new panels:

- **Card panel** uses the saturated accent surface (deep teal → teal gradient is the one
  permitted gradient, mirroring the bank card in the reference).
- **Category stacked bar** uses a 5-step sequential ramp derived from the teal accent,
  each step checked for ≥3:1 contrast against the panel surface.
- **Gauge** is an SVG arc, `stroke-dasharray` driven, with the percentage as text in the
  centre — no canvas, readable by screen readers via a text equivalent.
- **Sparklines** are 1.5px inline SVG polylines, `aria-hidden` with a text summary.
- Light-only, as explained under Constraints: this build never serves a dark bundle, so
  no dark tokens are written and none are claimed.

### Files touched

| File | Change |
|---|---|
| `models/car_rental_dashboard.py` | Rewrite `get_dashboard_data()` to the contract above. |
| `static/src/js/car_rental_dashboard.js` | Rewrite component: Owl 3 hooks, `computed` for derived chart data, batched call. |
| `static/src/xml/car_rental_dashboard.xml` | New template matching the layout. |
| `static/src/scss/car_rental_dashboard.scss` | New layout + panel styles; keep token block. |
| `views/car_rental_dashboard_views.xml` | Menu name stays "Dashboard"; no structural change expected. |
| `DESIGN.md` (repo root) | Update to the new composition and tokens. |
| `tests/` (new) | `HttpCase`/`TransactionCase` for the data contract and access. |

### Testing

- `TransactionCase` on `get_dashboard_data()`: empty database returns zeroed payload with
  `has_data: False`; seeded vehicles/orders produce correct counts, revenue, receivable,
  utilisation and category shares; a user without `car.rental.vehicle` read access gets
  an `AccessError` rather than a leak.
- XML/SCSS/JS syntax checks (`xmllint`, `sass`, `node --check` or eslint where available).
- Browser check on the `car_rental` dev DB via Playwright: desktop and 400px, empty and
  seeded. (Light only — no dark bundle is served in this build.)
- `git diff --check`; focused Ruff run.

## Left to the builder

- Exact spacing inside each panel; the grid skeleton above is fixed, the internal rhythm
  is not.
- Whether the card panel's quick actions are 4 buttons or 3 + a "more" menu.
- Icon choices from the Material Symbols set available in this checkout.
- The precise sequential ramp values for the category bar, provided contrast passes.
- Whether to keep the existing `hoveredSegment` fleet interaction or replace it with the
  gauge's own hover.
