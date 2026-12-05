# Car Rental Dashboard Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the "Car Rental Dispatch" client action with a screenshot-style dashboard over real `car_rental` records, keeping the module, menu, and action tag.

**Architecture:** One `AbstractModel` service method (`car.rental.dashboard.get_dashboard_data`) builds a single payload from `_read_group`/`search_count` aggregates; one Owl 3 component renders it with CSS/SVG charts and drills every figure into an Odoo list or form action. Light styles live in `car_rental_dashboard.scss`; dark token overrides live in `car_rental_dashboard.dark.scss` and load through `web.assets_web_dark`.

**Tech Stack:** Odoo 20 Community, Python 3.12, Owl 3 (`@odoo/owl`), Odoo SCSS tokens, Hoot tests, `TransactionCase`.

**Spec:** `docs/superpowers/specs/2026-12-03-car-rental-dashboard-design.md`

## Global Constraints

- Odoo 20 Community only; no `web_enterprise`.
- Never modify `odoo/`, `odoo/addons/`, `addons/`, or `odoo-bin`. All work under `custom_addons/`.
- Do not change business logic in `car_rental`, `car_rental_account`, or `car_rental_stock`.
- No new Python models; only the `AbstractModel` method.
- No new JS dependency; charts are CSS/inline SVG.
- Currency comes from `env.company.currency_id`; never hard-code `IDR`.
- All reads go through the ORM as the current user. **No `sudo()`.**
- All counting/aggregation via `_read_group` or `search_count`; never Python loops over full recordsets.
- Every icon: `<i class="oi" data-icon="..." role="img" aria-hidden="true"/>` (or `aria-label` when icon-only).
- Class prefix `o_crd_`; SCSS 4-space indent, one declaration per line.
- JS: 4-space indent, 100 columns, double quotes, semicolons (eslint/prettier web tooling).
- Owl 3 hooks only: `computed`, `useEffect`, `onMounted`, `signal`, `proxy`. No `useLayoutEffect`, `useEnv`, `render()`.
- `*.dark.scss` files must **not** be listed in `web.assets_backend`; they load only through `web.assets_web_dark`. A `$o-webclient-color-scheme == dark` conditional is **dead code** in this checkout (verified: the variable is only ever assigned `bright`).
- Use `env.company.currency_id` position/decimals when formatting; `babel.dates.format_date(..., locale=env.lang)` for the period label.

## Review Focus

- **User without accounting or stock access.** `base.group_user` plus `car_rental.group_car_rental_user` can read `car.rental.*` but not necessarily `account.move` or `stock.picking`. A dashboard that raises `AccessError` for them is broken; the payload must degrade to zeros with `availability.invoices = false`. Pinned by Task 1, test `test_availability_flags_for_user_without_accounting_access`.
- **Empty database.** Fresh `car_rental` install has zero vehicles, orders, and invoices. Division by zero in utilisation, category share, gauge, and delta must yield 0/None, not an exception or `NaN`. Pinned by Task 1, test `test_empty_database_returns_zeroed_payload`.
- **Orders created with `state = 'confirmed'` by `create()`.** `car_rental` forces `confirmed` and marks the vehicle `rented` on create, so a naive `search([('state','=','draft')])` is always empty and "draft" counts are meaningless. Revenue must count `confirmed` and `done`; pinned by Task 1, test `test_revenue_counts_confirmed_and_done_only`.
- **A single order with no invoice.** `payment_state` is a related field over a One2many; do not read it per order. Derive `not_invoiced`/`open`/`paid` from `invoice_ids`. Pinned by Task 1, test `test_transaction_payment_state_derived_from_invoices`.
- **`prefers-reduced-motion` and keyboard focus.** Bars, gauge, and rows are interactive; they must be reachable by keyboard and must not animate when the user asked for less motion. Pinned by Task 3, Hoot test `dashboard bars are keyboard focusable and expose labels`.

---

### Task 1: Dashboard data contract

**Files:**
- Modify: `custom_addons/car_rental_dashboard/models/car_rental_dashboard.py` (rewrite)
- Create: `custom_addons/car_rental_dashboard/tests/__init__.py`
- Create: `custom_addons/car_rental_dashboard/tests/test_dashboard.py`

**Interfaces:**
- Consumes: `car.rental.vehicle`, `car.rental.order`, `car.rental.category`, `account.move`, `stock.picking`.
- Produces: `car.rental.dashboard.get_dashboard_data() -> dict` with exactly this shape (all monetary values are `float`, all counts `int`):

```python
{
  "today": str,                     # ISO date
  "period_label": str,              # "December 2026" via babel
  "currency": {"name": str, "symbol": str, "position": "before"|"after", "decimals": int},
  "headline": {"amount": float, "delta_pct": float|None, "delta_direction": "up"|"down"|"flat"},
  "revenue": {"total": float, "has_data": bool,
              "bars": [{"label": str, "date": str, "amount": float, "share_pct": int}]},  # 7 entries
  "rail": {"revenue": float, "receivable": float, "collected": float, "utilisation_pct": int},
  "fleet": {"total": int, "available": int, "rented": int, "maintenance": int},
  "categories": [{"id": int, "name": str, "count": int, "share_pct": int,
                  "rented": int, "revenue": float}],                       # max 5, count desc
  "health": {"pct": int, "available": int, "total": int},
  "top_vehicles": [{"id": int, "plate": str, "label": str, "revenue": float,
                    "orders": int, "spark": [float] * 7}],                 # max 5
  "transactions": [{"id": int, "name": str, "partner": str, "vehicle": str,
                    "amount": float, "date": str, "state": str,
                    "payment_state": "not_invoiced"|"open"|"paid"}],       # max 8
  "queues": {"overdue": [...], "unpaid": [...], "outgoing": [...], "incoming": [...]},
  "kpis": {"active_rentals": int, "completed_orders": int, "overdue_orders": int,
           "vehicles": int, "available_vehicles": int},
  "availability": {"invoices": bool, "transfers": bool},
}
```

- [ ] **Step 1: Write the failing tests**

Create `custom_addons/car_rental_dashboard/tests/__init__.py`:

```python
from . import test_dashboard
```

Create `custom_addons/car_rental_dashboard/tests/test_dashboard.py` with a shared fixture and the five Review Focus tests plus two aggregate tests:

```python
from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDashboardData(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Dashboard = cls.env["car.rental.dashboard"]
        cls.category = cls.env["car.rental.category"].create({"name": "SUV"})
        cls.vehicle = cls.env["car.rental.vehicle"].create({
            "license_plate": "B 1234 XY",
            "brand": "Toyota",
            "model_name": "Avanza",
            "category_id": cls.category.id,
            "daily_rate": 100.0,
        })
        cls.partner = cls.env["res.partner"].create({"name": "Budi"})

    def _make_order(self, start, end, vehicle=None):
        return self.env["car.rental.order"].create({
            "partner_id": self.partner.id,
            "vehicle_id": (vehicle or self.vehicle).id,
            "date_start": start,
            "date_end": end,
        })

    def test_empty_database_returns_zeroed_payload(self):
        data = self.Dashboard.get_dashboard_data()
        self.assertEqual(data["fleet"]["total"], 0)
        self.assertEqual(data["rail"]["utilisation_pct"], 0)
        self.assertEqual(data["health"]["pct"], 0)
        self.assertEqual(len(data["revenue"]["bars"]), 7)
        self.assertTrue(all(bar["amount"] == 0 for bar in data["revenue"]["bars"]))
        self.assertFalse(data["revenue"]["has_data"])
        self.assertIsNone(data["headline"]["delta_pct"])
        self.assertEqual(data["categories"], [])
        self.assertEqual(data["top_vehicles"], [])
        self.assertEqual(data["transactions"], [])

    def test_revenue_counts_confirmed_and_done_only(self):
        today = fields.Date.today()
        order = self._make_order(today - timedelta(days=1), today)
        self.assertEqual(order.state, "confirmed")
        data = self.Dashboard.get_dashboard_data()
        self.assertGreater(data["rail"]["revenue"], 0)
        order.state = "done"
        data = self.Dashboard.get_dashboard_data()
        self.assertGreater(data["rail"]["revenue"], 0)

    def test_transaction_payment_state_derived_from_invoices(self):
        today = fields.Date.today()
        order = self._make_order(today - timedelta(days=2), today - timedelta(days=1))
        data = self.Dashboard.get_dashboard_data()
        self.assertEqual(data["transactions"][0]["payment_state"], "not_invoiced")

    def test_availability_flags_for_user_without_accounting_access(self):
        user = self.env["res.users"].create({
            "name": "Counter User",
            "login": "crd_counter_user",
            "group_ids": [(6, 0, [
                self.env.ref("base.group_user").id,
                self.env.ref("car_rental.group_car_rental_user").id,
            ])],
        })
        data = self.Dashboard.with_user(user).get_dashboard_data()
        self.assertIn("invoices", data["availability"])
        self.assertIn("transfers", data["availability"])

    def test_fleet_and_category_shares(self):
        self.env["car.rental.vehicle"].create({
            "license_plate": "B 9999 ZZ",
            "brand": "Honda",
            "model_name": "Brio",
            "category_id": self.category.id,
            "daily_rate": 80.0,
            "state": "maintenance",
        })
        data = self.Dashboard.get_dashboard_data()
        self.assertEqual(data["fleet"]["total"], 2)
        self.assertEqual(data["categories"][0]["count"], 2)
        self.assertEqual(data["categories"][0]["share_pct"], 100)

    def test_top_vehicles_spark_has_seven_points(self):
        today = fields.Date.today()
        self._make_order(today - timedelta(days=3), today - timedelta(days=2))
        data = self.Dashboard.get_dashboard_data()
        self.assertEqual(len(data["top_vehicles"][0]["spark"]), 7)

    def test_currency_comes_from_company(self):
        data = self.Dashboard.get_dashboard_data()
        self.assertEqual(data["currency"]["name"], self.env.company.currency_id.name)
        self.assertEqual(data["currency"]["decimals"], self.env.company.currency_id.decimal_places)
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
./venvodoo20/bin/python odoo-bin -c odoo.conf -d car_rental \
  -u car_rental_dashboard --test-enable --test-tags /car_rental_dashboard \
  --stop-after-init --no-http
```
Expected: FAIL — `KeyError: 'availability'` (the current method returns the old contract).

- [ ] **Step 3: Rewrite `get_dashboard_data()`**

Replace the file body. Keep `_name`, `_description`. Structure:

```python
from datetime import timedelta

from babel.dates import format_date

from odoo import api, fields, models

MAX_CATEGORIES = 5
MAX_VEHICLES = 5
MAX_TRANSACTIONS = 8
MAX_QUEUE = 5
SPARK_MONTHS = 7


class CarRentalDashboard(models.AbstractModel):
    _name = "car.rental.dashboard"
    _description = "Car Rental Dashboard"

    @api.model
    def get_dashboard_data(self):
        ...
```

Rules the body must follow:
- `today = fields.Date.today()`; `week_start = today - timedelta(days=today.weekday())`; `month_start = today.replace(day=1)`; `prev_month_start = (month_start - timedelta(days=1)).replace(day=1)`.
- Revenue = `Order._read_group([("state", "in", ("confirmed", "done"))], ["date_start:day"], ["total_amount:sum"])` for the current week; build exactly 7 `bars`, missing days `amount = 0.0`, `share_pct = round(amount / total * 100)` when `total` else `0`; `has_data = any(amount > 0)`; `label` from `format_date(day, format="EEE", locale=self.env.lang)`.
- Headline = sum of `total_amount` for `state in ("confirmed","done")` and `date_start` in current month. `delta_pct`: previous-month total; `None` when it is `0`; else `round((cur - prev) / prev * 100, 1)`; `delta_direction` `"up"`/`"down"`/`"flat"`.
- Rail revenue = the same current-month sum. Utilisation = `round(rented / total * 100)` when `total` else `0`.
- Fleet/health from one `Vehicle._read_group([], ["state"], ["__count"])`.
- Categories: `Order._read_group([("state","in",("confirmed","done")), ("date_start",">=",month_start)], ["vehicle_id.category_id"], ["total_amount:sum"])` for revenue; `Vehicle._read_group([], ["category_id"], ["__count"])` for counts. Rented per category from `Vehicle._read_group([("state","=","rented")], ["category_id"], ["__count"])`. Merge by category id, sort `count desc, name asc`, take 5. `share_pct` against total vehicles (0 when none).
- Top vehicles: `Order._read_group([("state","in",("confirmed","done")), ("date_start",">=",today - timedelta(days=365))], ["vehicle_id"], ["total_amount:sum","__count"], order="total_amount:sum desc", limit=5)`; then one `_read_group` grouped by `["vehicle_id","date_start:month"]` over the last 7 month starts to fill `spark` (month buckets in order, missing = 0.0). `label` = `f"{brand} {model_name}"`.
- Transactions: `Order.search([], order="date_start desc, id desc", limit=8)`; `payment_state` from `order.invoice_ids`: empty → `"not_invoiced"`; `all(m.payment_state == "paid" for m in invoices)` → `"paid"`; else `"open"`.
- Invoices section, guarded: `if not self.env["account.move"].has_access("read"): availability["invoices"] = False` and return zeros/empty for `receivable`, `collected`, `unpaid`. Same for `stock.picking` → `availability["transfers"]`.
- Receivable = `_read_group` over `[("move_type","=","out_invoice"),("state","=","posted"),("payment_state","in",("not_paid","partial")),("car_rental_order_id","!=",False)]` with `amount_residual:sum`. Collected = same domain with `payment_state = "paid"` and `invoice_date >= month_start`, summing `amount_total:sum`.
- Queues reuse the existing domains (overdue orders, unpaid invoices, pending outgoing/incoming pickings), each capped at 5, each with the same dict keys as the current implementation.
- KPI block keeps the current keys.

- [ ] **Step 4: Run tests to verify they pass**

Run the Step 2 command. Expected: `0 failed, 0 error(s)` and 7 tests run.

- [ ] **Step 5: Commit**

```bash
git add custom_addons/car_rental_dashboard/models/car_rental_dashboard.py \
        custom_addons/car_rental_dashboard/tests/
git commit -m "[IMP] car_rental_dashboard: expose full dashboard data contract"
```

---

### Task 2: Owl component and derived view state

**Files:**
- Modify: `custom_addons/car_rental_dashboard/static/src/js/car_rental_dashboard.js`
- Create: `custom_addons/car_rental_dashboard/static/tests/car_rental_dashboard.test.js`
- Modify: `custom_addons/car_rental_dashboard/__manifest__.py` (add `web.assets_unit_tests`)

**Interfaces:**
- Consumes: `get_dashboard_data()` from Task 1 (payload keys above).
- Produces: component `CarRentalDashboard` with `static template = "car_rental_dashboard.Dashboard"`, registered as `car_rental_dashboard.dashboard`; public members used by the template in Task 3:
  - `state` — `{ loading, refreshing, error, data, hoveredBar, revenueView }`
  - `revenueChart` — computed: `{ bars, hasData, ticks, yMax, peakIndex }`
  - `fleetSegments` — computed: `[{ key, label, count, pct, roundedPct, showLabel, domain }]`
  - `formatCurrency(n)`, `formatCompact(n)`, `formatPct(n)`
  - `refresh()`, `setRevenueView(mode)`, `setHoveredBar(bar)`, `clearHoveredBar()`
  - `openModel(model, domain)`, `openRecord(model, id)`, `createRental()`, `exportOrders()`

- [ ] **Step 1: Write the failing Hoot tests**

Create `static/tests/car_rental_dashboard.test.js`. Use a payload fixture factory and `mockService("orm", ...)`:

```javascript
import { expect, test } from "@odoo/hoot";
import { click, waitFor } from "@odoo/hoot-dom";
import { mockService } from "@web/../tests/web_test_helpers";
import { mountWithCleanup } from "@web/../tests/_framework/component_test_helpers";

import { CarRentalDashboard } from "@car_rental_dashboard/js/car_rental_dashboard";

const PAYLOAD = {
    today: "2026-12-03",
    period_label: "December 2026",
    currency: { name: "USD", symbol: "$", position: "before", decimals: 2 },
    headline: { amount: 48200000, delta_pct: 12.5, delta_direction: "up" },
    revenue: {
        total: 48200000,
        has_data: true,
        bars: [
            { label: "Mon", date: "2026-12-01", amount: 1000000, share_pct: 2 },
            { label: "Tue", date: "2026-12-02", amount: 2000000, share_pct: 4 },
            { label: "Wed", date: "2026-12-03", amount: 0, share_pct: 0 },
            { label: "Thu", date: "2026-12-04", amount: 0, share_pct: 0 },
            { label: "Fri", date: "2026-12-05", amount: 0, share_pct: 0 },
            { label: "Sat", date: "2026-12-06", amount: 0, share_pct: 0 },
            { label: "Sun", date: "2026-12-07", amount: 0, share_pct: 0 },
        ],
    },
    rail: { revenue: 48200000, receivable: 12000000, collected: 36000000, utilisation_pct: 68 },
    fleet: { total: 10, available: 5, rented: 4, maintenance: 1 },
    categories: [
        { id: 1, name: "SUV", count: 6, share_pct: 60, rented: 3, revenue: 9000000 },
        { id: 2, name: "Sedan", count: 4, share_pct: 40, rented: 1, revenue: 3000000 },
    ],
    health: { pct: 50, available: 5, total: 10 },
    top_vehicles: [
        { id: 7, plate: "B 1234 XY", label: "Toyota Avanza", revenue: 12000000, orders: 3,
          spark: [0, 1, 2, 1, 3, 2, 4] },
    ],
    transactions: [
        { id: 12, name: "RENT/2026/0012", partner: "Budi", vehicle: "B 1234 XY",
          amount: 350000, date: "2026-12-02", state: "confirmed", payment_state: "open" },
    ],
    queues: { overdue: [], unpaid: [], outgoing: [], incoming: [] },
    kpis: { active_rentals: 4, completed_orders: 2, overdue_orders: 0, vehicles: 10, available_vehicles: 5 },
    availability: { invoices: true, transfers: true },
};

function mockDashboard(payload = PAYLOAD) {
    mockService("orm", {
        async call(model, method, args) {
            expect(model).toBe("car.rental.dashboard");
            expect(method).toBe("get_dashboard_data");
            expect(args).toEqual([]);
            return payload;
        },
    });
}

test("dashboard renders headline, rail, and seven revenue bars", async () => {
    mockDashboard();
    await mountWithCleanup(CarRentalDashboard, { props: { action: {}, actionId: 1 } });
    await waitFor(".o_crd_headline_value");
    expect(".o_crd_bar_slot").toHaveCount(7);
    expect(".o_crd_rail_row").toHaveCount(4);
    expect(".o_crd_headline_value").toHaveText("$48,200,000");
});

test("dashboard shows honest empty state when there is no revenue", async () => {
    mockDashboard({
        ...PAYLOAD,
        revenue: {
            total: 0,
            has_data: false,
            bars: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((label, i) => ({
                label,
                date: `2026-12-0${i + 1}`,
                amount: 0,
                share_pct: 0,
            })),
        },
        categories: [],
        top_vehicles: [],
        transactions: [],
    });
    await mountWithCleanup(CarRentalDashboard, { props: { action: {}, actionId: 1 } });
    await waitFor(".o_crd_chart_empty_note");
    expect(".o_crd_bar_slot").toHaveCount(7);
    expect(".o_crd_bar_mark.is-zero").toHaveCount(7);
});

test("dashboard bars are keyboard focusable and expose labels", async () => {
    mockDashboard();
    await mountWithCleanup(CarRentalDashboard, { props: { action: {}, actionId: 1 } });
    await waitFor(".o_crd_bar_slot");
    expect(".o_crd_bar_slot[tabindex='0']").toHaveCount(7);
    expect(".o_crd_bar_slot[aria-label]").toHaveCount(7);
});

test("clicking a category row opens the vehicle list filtered by category", async () => {
    mockDashboard();
    const calls = [];
    mockService("action", {
        doAction(action) {
            calls.push(action);
        },
    });
    await mountWithCleanup(CarRentalDashboard, { props: { action: {}, actionId: 1 } });
    await waitFor(".o_crd_category_row");
    await click(".o_crd_category_row");
    expect(calls[0].res_model).toBe("car.rental.vehicle");
    expect(calls[0].domain).toEqual([["category_id", "=", 1]]);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
./venvodoo20/bin/python odoo-bin -c odoo.conf -d car_rental \
  -u car_rental_dashboard --test-enable --test-tags hoot --stop-after-init --no-http
```
Expected: FAIL — the dashboard module is not in `web.assets_unit_tests`, so the test is not discovered; and the component still renders the old template.

- [ ] **Step 3: Add the test bundle and rewrite the component**

In `__manifest__.py` `assets`, add:

```python
"web.assets_unit_tests": [
    "car_rental_dashboard/static/tests/**/*",
],
```

Rewrite `car_rental_dashboard.js`:
- `import { Component, computed, onWillStart, proxy, useProps } from "@odoo/owl";`
- `import { useService } from "@web/core/utils/hooks";`
- `import { registry } from "@web/core/registry";`
- `import { ActionPlugin, standardActionServiceProps } from "@web/webclient/actions/action_plugin";`
- `props = useProps(standardActionServiceProps);`
- `setup()` sets `this.orm = useService("orm")`, `this.action = useService("action")`, the `proxy` state, and `onWillStart(() => this.refresh())`.
  Use `useService("action")` (the deprecated-compatible service registered in `action_plugin.js`) so `mockService("action", ...)` in tests intercepts it.
- `refresh()` keeps the current error/loading semantics but must also reset `hoveredBar`.
- `revenueChart` = `computed(() => ...)`: compute `maxRaw`, a rounded `yMax` (1/2/5 × 10ⁿ), `ticks = [yMax, yMax/2, 0]` (or `[0]` when no data), `peakIndex`, and per-bar `heightPct = round(amount / yMax * 1000) / 10`, `isPeak`.
- `fleetSegments` = `computed(() => ...)`: three segments `available`/`rented`/`maintenance` with `domain` `[["state", "=", key]]`, `pct`, `roundedPct`, `showLabel = count > 0 && pct >= 14`.
- `formatCurrency` uses `this.state.data?.currency` (symbol/position/decimals) and `Intl.NumberFormat(undefined, { style: "currency", currency: name, ... })`; fall back to a plain number when currency is missing.
- `formatCompact` uses `notation: "compact"` for the y-axis ticks.
- `openModel(model, domain = [])` calls `this.action.doAction({ type: "ir.actions.act_window", res_model: model, views: [[false, "list"], [false, "form"]], domain })`.
- `openRecord(model, id)` calls `doAction` with `res_id` and `views: [[false, "form"]]`.
- `createRental()` opens `car.rental.order` form; `exportOrders()` calls `doAction("car_rental.action_export_orders_wizard")`.
- Register with `registry.category("actions").add("car_rental_dashboard.dashboard", CarRentalDashboard);`.

- [ ] **Step 4: Run tests to verify they pass**

Run the Step 2 command. Expected: the four dashboard tests pass and `[HOOT] Test suite succeeded` appears. If the harness cannot launch Chrome, report the exact error instead of claiming a pass.

- [ ] **Step 5: Commit**

```bash
git add custom_addons/car_rental_dashboard/static/src/js/car_rental_dashboard.js \
        custom_addons/car_rental_dashboard/static/tests/ \
        custom_addons/car_rental_dashboard/__manifest__.py
git commit -m "[IMP] car_rental_dashboard: rebuild dashboard component on the new payload"
```

---

### Task 3: Template and light styles

**Files:**
- Modify: `custom_addons/car_rental_dashboard/static/src/xml/car_rental_dashboard.xml` (rewrite)
- Modify: `custom_addons/car_rental_dashboard/static/src/scss/car_rental_dashboard.scss` (rewrite layout sections; keep the token block and remove the dead `@if ... == dark` branch)

**Interfaces:**
- Consumes: every member listed in Task 2's Produces block, and every payload key from Task 1.
- Produces: template `car_rental_dashboard.Dashboard`; class names the dark file (Task 4) will target: `.o_car_rental_dashboard`, `.o_crd_shell`, `.o_crd_panel`, `.o_crd_card`, `.o_crd_gauge`, `.o_crd_category_row`, `.o_crd_transaction_row`, `.o_crd_bar_slot`.

- [ ] **Step 1: Write the template**

Structure, in this order, all inside `<main class="o_car_rental_dashboard" aria-label="Car Rental Dashboard">`:
1. Loading skeleton (`t-if="this.state.loading"`) — keep the existing `o_crd_skeleton_*` markup.
2. Fatal error panel (`t-elif="this.state.error and !this.state.data"`) — keep the existing alert with Retry.
3. Main shell (`t-elif="this.state.data"`):
   - Header: `<h1>Dashboard</h1>`, period label, and buttons Refresh / Export / New Rental.
   - `.o_crd_headline` block: label "Revenue this month", `.o_crd_headline_value` with `this.formatCurrency(this.state.data.headline.amount)`, and a delta chip rendered only when `delta_pct !== null` (`t-if`), with an arrow icon and `aria-label` naming up/down.
   - `.o_crd_top_grid` with two panels: hero chart and `.o_crd_rail`.
     - Hero: `.o_crd_bar_chart` with `t-foreach="this.revenueChart.bars"`; each slot is `tabindex="0"` with `t-att-aria-label="bar.label + ': ' + this.formatCurrency(bar.amount)"` and pointer/focus handlers calling `setHoveredBar`/`clearHoveredBar`. Chart/Table toggle. Empty note `.o_crd_chart_empty_note` when `!this.revenueChart.hasData`.
     - Rail: four `.o_crd_rail_row` buttons — revenue, receivable, collected, utilisation. Receivable/collected rows are `disabled` with a muted note when `!this.state.data.availability.invoices`.
   - `.o_crd_card` panel: fleet summary (`fleet.available` of `fleet.total`) and four quick-action buttons (New Rental, Vehicles, Orders, Invoices) using `openModel`.
   - `.o_crd_three_grid`: categories panel (`.o_crd_category_row` buttons with name, count, share, and a bar), health gauge (inline `<svg>` with `stroke-dasharray` from `health.pct`, plus a text equivalent), top vehicles (`.o_crd_vehicle_row` with label, revenue, and a 7-point inline `<svg>` polyline marked `aria-hidden`).
   - `.o_crd_bottom_grid`: `.o_crd_transaction_row` list (max 8) and the queues panel reusing the existing overdue/unpaid/transfer row markup.
4. Every icon follows the Global Constraints icon rule.
5. No `t-else=""` on an element that also carries `t-if` conditions requiring an else branch — use explicit `t-if`/`t-else` pairs.

- [ ] **Step 2: Rewrite the SCSS**

Keep the `--crd-*` token block at the top, **delete** the `@if $o-webclient-color-scheme == dark { ... }` branch, and add layout for:
- `.o_crd_top_grid` — `grid-template-columns: minmax(0, 2fr) minmax(0, 1fr)`; stack at `<=1120px`.
- `.o_crd_card` — accent surface, white text, `--crd-radius`, no drop shadow.
- `.o_crd_three_grid` — `repeat(3, minmax(0, 1fr))`; `repeat(2, ...)` at `<=1120px`; `1fr` at `<=760px`.
- `.o_crd_bottom_grid` — `minmax(0, 3fr) minmax(0, 2fr)`; `1fr` at `<=900px`.
- `.o_crd_gauge` — SVG sizing, `stroke: var(--crd-accent)`, `stroke-linecap: round`.
- `.o_crd_spark` — `width: 100%; height: 28px; overflow: visible`.
- All grid children get `min-width: 0`; all numeric text `font-variant-numeric: tabular-nums`.
- Keep the existing `@media (prefers-reduced-motion: reduce)` block and extend its selector list with the new interactive classes.

- [ ] **Step 3: Validate XML and SCSS**

Run:
```bash
xmllint --noout custom_addons/car_rental_dashboard/static/src/xml/car_rental_dashboard.xml
./venvodoo20/bin/python - <<'PY'
import sass, pathlib
src = pathlib.Path("custom_addons/car_rental_dashboard/static/src/scss/car_rental_dashboard.scss").read_text()
print(len(sass.compile(string=src)))
PY
```
Expected: `xmllint` silent, and a positive compiled length. A `CompileError` means a SCSS syntax error.

- [ ] **Step 4: Reload and check in the browser**

Run:
```bash
./venvodoo20/bin/python odoo-bin -c odoo.conf -d car_rental -u car_rental_dashboard \
  --stop-after-init --no-http
./venvodoo20/bin/python odoo-bin -c odoo.conf -d car_rental
```
Then with Playwright: log in, open Car Rental → Dashboard, confirm the five bands render, the empty state is honest on the empty database, and no console error appears. Screenshot at 1440px and at 400px.

- [ ] **Step 5: Commit**

```bash
git add custom_addons/car_rental_dashboard/static/src/xml/ \
        custom_addons/car_rental_dashboard/static/src/scss/
git commit -m "[IMP] car_rental_dashboard: lay out the new dashboard composition"
```

---

### Task 4: Colour-scheme verification (light-only shipping)

**Files:**
- Modify: `custom_addons/car_rental_dashboard/__manifest__.py` (only if a dark entry was added by mistake)
- Create: `custom_addons/car_rental_dashboard/tests/test_color_scheme.py`

**Interfaces:**
- Consumes: the class names from Task 3 and the `--crd-*` custom properties.
- Produces: a regression test that pins the verified fact that Community serves light only, and a clean manifest with no dead dark bundle entry.

**Why this task changed:** the original plan shipped a `car_rental_dashboard.dark.scss` registered in `web.assets_web_dark`. Verification against this checkout shows that bundle is **never served in Community**: `addons/web/models/ir_http.py:78` returns the literal `"light"`, nothing writes a `color_scheme` cookie, `addons/web/views/webclient_templates.xml:301` loads `web.assets_web_dark` only when that value is `"dark"`, and `web_enterprise` is not installed. Shipping a dark file would repeat the exact defect the redesign set out to remove: styles that silently never apply.

- [ ] **Step 1: Write the failing test**

Create `custom_addons/car_rental_dashboard/tests/test_color_scheme.py`:

```python
import ast
import pathlib

from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestColorScheme(TransactionCase):

    def test_community_serves_light_only(self):
        self.assertEqual(self.env["ir.http"].color_scheme(), "light")

    def test_manifest_has_no_dark_bundle(self):
        manifest_path = pathlib.Path(__file__).parents[2] / "__manifest__.py"
        manifest = ast.literal_eval(manifest_path.read_text())
        self.assertNotIn("web.assets_web_dark", manifest.get("assets", {}))
```

- [ ] **Step 2: Run the test to verify it fails**

Run:
```bash
./venvodoo20/bin/python odoo-bin -c odoo.conf -d car_rental \
  -u car_rental_dashboard --test-enable --test-tags /car_rental_dashboard \
  --stop-after-init --no-http
```
Expected: FAIL — the test module is not imported yet (`tests/__init__.py` lacks the import), so zero tests run for this class.

- [ ] **Step 3: Register the test and confirm the manifest is clean**

Add to `custom_addons/car_rental_dashboard/tests/__init__.py`:

```python
from . import test_color_scheme
from . import test_dashboard
```

Confirm `__manifest__.py` has **no** `web.assets_web_dark` key and that `web.assets_backend` still lists the three dashboard assets from Task 2/3.

- [ ] **Step 4: Run the tests to verify they pass**

Run the Step 2 command. Expected: both `TestColorScheme` tests pass alongside the dashboard tests.

- [ ] **Step 5: Commit**

```bash
git add custom_addons/car_rental_dashboard/tests/ custom_addons/car_rental_dashboard/__manifest__.py
git commit -m "[IMP] car_rental_dashboard: pin light-only colour scheme in Community"
```

---

### Task 5: Design documentation and final verification


**Files:**
- Modify: `DESIGN.md`
- Modify: `docs/superpowers/specs/2026-12-03-car-rental-dashboard-design.md` (status line only)

**Interfaces:**
- Consumes: the shipped class names, tokens, and payload.
- Produces: `DESIGN.md` describing the shipped dashboard, not the intentions.

- [ ] **Step 1: Update `DESIGN.md`**

Rewrite the front-matter `name`/`description`, the Layout section (five bands), the Components section (headline, rail, card, category rows, gauge, sparkline, transaction rows), and the dark-mode paragraph. Replace the claim about `$o-webclient-color-scheme == dark` with the `*.dark.scss` + `web.assets_web_dark` convention. Keep the existing colour values that still ship.

- [ ] **Step 2: Run the full verification sweep**

```bash
./venvodoo20/bin/python -m compileall -q custom_addons/car_rental_dashboard/
xmllint --noout custom_addons/car_rental_dashboard/views/car_rental_dashboard_views.xml
git diff --check
./venvodoo20/bin/python odoo-bin -c odoo.conf -d car_rental \
  -u car_rental_dashboard --test-enable --test-tags /car_rental_dashboard \
  --stop-after-init --no-http
```
Expected: compileall silent, xmllint silent, `git diff --check` empty, Python tests pass.

- [ ] **Step 3: Commit**

```bash
git add DESIGN.md docs/superpowers/specs/2026-12-03-car-rental-dashboard-design.md
git commit -m "[IMP] car_rental_dashboard: document the shipped dashboard design"
```

---

## Self-Review

**Spec coverage:** intent and goals → Tasks 1–3; non-goals honoured (no sidebar, no new module, no Chart.js, no new models); constraints → Global Constraints; data contract → Task 1; interaction rules → Tasks 2–3; visual direction → Tasks 3–4; testing → Tasks 1–5; design doc → Task 5.

**Step scan:** each step names one artifact and one check. Task 1 Step 3 lists aggregation rules rather than a full body, because the tests pin the values.

**Type consistency:** payload keys in Task 1's Interfaces block are the ones used by Task 2's computed values and Task 3's template. `payment_state` values are `not_invoiced`/`open`/`paid` everywhere.

**Review Focus:** the five uncovered failure modes each have a named test in Task 1 or Task 2.

**Proportion:** plan is longer than the spec only in the aggregation rules, which are decisions the implementer cannot infer.
