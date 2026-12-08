# Zentra Dashboard Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement task-by-task.

**Goal:** Add a read-only, interactive Real Estate executive dashboard.

**Architecture:** A role-gated abstract model uses ORM aggregates and serializable relational domains. The client action renders the same payload for live and synthetic data and opens standard Odoo views for drill-down.

**Tech Stack:** Odoo 20, OWL, Python 3.12, SCSS and SVG.

**Spec:** [Real Estate Overview design](2026-12-08-zentra-dashboard-design.md)

## Global Constraints

- Only `custom_addons/zentra_dashboard`; no commits, dependency installs, or DB changes requested.
- No Sales Orders, gateway, external AI, or `sudo()`.
- Default live data; independently editable periods of at most 366 days. Demo does not use real record links.

## Review Focus

- Duplicate offers and viewers must not inflate counts of unique properties or contacts.
- Date boundaries must handle partial weeks, future leaping dates and DST.
- Invoice-hidden and other-company rows cannot enter metrics or drill-down.
- Old or superseded filter responses must not replace the latest data.
- Missing comparison and retention data must not imply a 0% rate.

### Task 1: Metrics and permissions

- [ ] Test `periods.py` without a database: strict input, length, partial buckets and DST offset. Run `./venvodoo20/bin/python custom_addons/zentra_dashboard/tests/check_periods.py` before and after implementation.
- [ ] Add manifest, package and `models/zentra_dashboard.py`. Contract: `get_dashboard(current=None, comparison=None, granularity='day', demo=False)` returns selected ranges, active currency, access availability, comparative series, funnel and volume values, and serializable action domains. Build private domains to count the same cohort and enforce related-model access. Aggregate by the user’s calendar. Add Odoo integration tests for pipeline, duplicate offers, and restricted users.

### Task 2: Client action and visuals

- [ ] Register the Overview menu and action. Build `static/src/dashboard.js`, `.xml`, and `.scss`. Keep visual markup scoped to `.o_zentra_dashboard`, chart patterns inline, responsive grid, filters, accessible table views, widget settings and local-rule Explore. Track requests so only the latest updates state.
- [ ] Compile descriptors/templates and JS, run the period test and code review. Odoo module tests and live capture only on an explicitly selected disposable DB. Report gaps instead of claiming install or UI validation.
