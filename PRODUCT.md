# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primary user: daily car rental operations / front-desk staff using Odoo 20 Community on desktop and tablet/mobile at the rental counter. They open the dashboard at the start of shifts and between handovers to check available vehicles, resolve overdue returns, and track pending accessory transfers and open invoices.

## Product Purpose

Give daily rental operations staff an immediate command surface to spot blocked or overdue work and jump directly into the underlying Odoo records (`car.rental.order`, `car.rental.vehicle`, `account.move`, `stock.picking`) to resolve them.

## Positioning

Unlike passive executive reporting views, this dashboard treats live operational exceptions—overdue rentals, unpaid customer invoices, and pending accessory deliveries/returns—as the primary workspace rather than secondary footnotes.

## Operating Context

- Runs inside the Odoo 20 Community backend web client (`ir.actions.client` tag `car_rental_dashboard.dashboard`) as the first menu item under Car Rental (`sequence="1"`).
- Counter staff work in short, frequent bursts between customer pickups, vehicle returns, and billing/warehouse handoffs.
- Monetary values are formatted in IDR (`Intl.NumberFormat` with `currency: 'IDR'`, zero decimals).

## Capabilities and Constraints

- Must preserve existing model links and record/list navigation: `car.rental.vehicle`, `car.rental.order`, `account.move`, and `stock.picking`.
- Must preserve core actions: Refresh (`get_dashboard_data`), Export (`car_rental.action_export_orders_wizard`), and New Rental (`car.rental.order` form).
- Data source is `car.rental.dashboard.get_dashboard_data()` (`today`, `week_label`, `kpis`, `fleet`, `payments`, `transfers`, `revenue`, `alerts`).
- Odoo 20 Community Owl 3 frontend runtime (`useProps(standardActionServiceProps)`, `ActionPlugin`, `orm` service, Odoo `oi` / icon tooling).

## Product Principles

1. **Action queue before vanity summary:** Overdue rentals, pending accessory transfers, and open invoices drive daily work and take priority over decorative KPI tiles.
2. **Direct drill-down:** Every metric, status segment, and alert item must lead straight to the filtered list or exact record form in Odoo.
3. **Shift-start legibility:** Staff should read fleet readiness, today's bottlenecks, and weekly revenue within seconds without scanning cluttered decoration.
4. **Honest operational state:** Empty queues and zero counts should communicate a clear operational state rather than look broken or padded.

## Accessibility & Inclusion

- Keyboard-operable controls with clear focus visibility and readable contrast for counter environments.
