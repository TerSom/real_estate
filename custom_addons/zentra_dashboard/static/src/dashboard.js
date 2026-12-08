/** @odoo-module **/

import { Component, computed, onMounted, proxy, useProps } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

const WIDGETS = {
    funnel: _t("Sales Funnel"), volume: _t("Invoiced Volume"), retention: _t("Repeat Viewings"),
    viewings: _t("Viewings"), prospects: _t("Prospects"), insights: _t("Insights"),
};
const STAGES = [
    [_t("Offers Received"), "offers"], [_t("Offer Accepted"), "accepted"],
    [_t("Property Sold"), "sold"], [_t("Posted Invoice"), "invoiced"], [_t("Paid Invoice"), "paid"],
];
const SEGMENTS = [_t("Paid"), _t("Partially Paid"), _t("Other Outstanding")];
const PROPERTY_ACTION = "real_estate.real_estate_property_action";
const VIEWING_ACTION = "real_estate.real_estate_viewing_action";
const INVOICE_ACTION = "account.action_move_out_invoice_type";
const NAV = [
    [_t("Properties"), PROPERTY_ACTION], [_t("Offers"), "real_estate.real_estate_offer_action"],
    [_t("Viewings"), VIEWING_ACTION], [_t("Invoices"), INVOICE_ACTION],
    [_t("Reports"), "real_estate.action_real_estate_report_wizard"],
];
const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });
const compact = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
const shortDate = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", timeZone: "UTC" });
const pct = (part, whole) => whole ? part * 100 / whole : null;
let instance = 0;

export class ZentraDashboard extends Component {
    static template = "zentra_dashboard.Overview";
    props = useProps(standardActionServiceProps);
    widgets = WIDGETS;
    nav = NAV;
    tags = [...STAGES.map(([, tag]) => tag), "viewings", "prospects"];
    svgId = `zentra-${++instance}`;

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.storageKey = `zentra.widgets:${session.db}:${session.uid}`;
        const hidden = {};
        try {
            const saved = JSON.parse(browser.localStorage.getItem(this.storageKey));
            for (const key of Object.keys(WIDGETS)) {
                hidden[key] = saved?.[key] === true;
            }
        } catch { /* Storage is optional. */ }
        this.state = proxy({
            data: null, pending: true, error: "", dates: [], granularity: "day", demo: false,
            hidden, settings: false, explore: true, query: "", submitted: null, tag: "", tables: {},
            activeStage: null, retentionPoint: null,
        });
        this.request = 0;
        this.change = () => this.load();
        onMounted(() => this.load());
    }

    async load() {
        const s = this.state;
        const request = ++this.request;
        s.pending = true;
        s.error = "";
        s.activeStage = s.retentionPoint = null;
        try {
            const dates = [...s.dates];
            const data = await this.orm.call("zentra.dashboard", "get_dashboard", [
                dates.length ? dates.slice(0, 2) : null,
                dates.length ? dates.slice(2, 4) : null,
                s.granularity, s.demo,
            ]);
            if (request === this.request) {
                s.dates = [...data.current, ...data.comparison];
                s.data = data;
            }
        } catch {
            if (request === this.request) {
                s.error = _t("Could not load the overview. Check that both date ranges are valid and no longer than 366 days, then retry.");
            }
        } finally {
            if (request === this.request) {
                s.pending = false;
            }
        }
    }

    toggleWidget(key) {
        this.state.hidden[key] = !this.state.hidden[key];
        try {
            browser.localStorage.setItem(this.storageKey, JSON.stringify(this.state.hidden));
        } catch { /* The preference still applies to this view. */ }
    }

    toggleTable(key) {
        this.state.tables[key] = !this.state.tables[key];
    }

    setDate(index, value) {
        this.state.dates[index] = value;
    }

    setGranularity(value) {
        this.state.granularity = value;
    }

    setDemo() {
        this.state.demo = !this.state.demo;
        this.load();
    }

    format(value, abbreviate = false) {
        return value == null ? "—" : (abbreviate ? compact : number).format(value);
    }

    percent(value) {
        return value == null ? "—" : `${this.format(value)}%`;
    }

    signed(value, suffix = "") {
        return value == null ? "—" : `${value > 0 ? "+" : ""}${this.format(value)}${suffix}`;
    }

    money(value) {
        return new Intl.NumberFormat(undefined, {
            style: "currency", currency: this.state.data.currency,
            maximumFractionDigits: this.state.data.currency_digits,
        }).format(value);
    }

    dateLabel(iso) {
        return shortDate.format(new Date(`${iso}T00:00:00Z`));
    }

    bucketLabel(point) {
        return point.start === point.end ? this.dateLabel(point.start)
            : `${this.dateLabel(point.start)} – ${this.dateLabel(point.end)}`;
    }

    pipeline = computed(() => {
        const values = this.state.data?.periods[0].funnel || [];
        const unit = 10 ** Math.floor(Math.log10(values[0] || 1));
        const max = Math.ceil((values[0] || 1) / unit * 1.1) * unit;
        const y = (value) => 180 - (value || 0) * 166 / max;
        return {
            ticks: [max, max * 0.75, max * 0.5, max * 0.25, 0].map((value) => ({ value, y: y(value) })),
            stages: values.map((value, index) => {
                const x = 50 + index * 134;
                const top = y(value);
                const nextY = y(values[index + 1]);
                return {
                    label: STAGES[index][0], tag: STAGES[index][1], value, x, top,
                    conversion: index && value != null ? pct(value, values[index - 1]) : null,
                    link: value != null && values[index + 1] != null
                        ? `${x + 113},${top} ${x + 134},${nextY} ${x + 134},180 ${x + 113},180` : "",
                };
            }),
        };
    });

    volume = computed(() => {
        const [primary, previous] = this.state.data?.periods || [];
        if (!primary?.volume) {
            return null;
        }
        const total = primary.volume.reduce((sum, value) => sum + value, 0);
        const comparative = previous.volume.reduce((sum, value) => sum + value, 0);
        return { total, delta: pct(total - comparative, comparative), segments: primary.volume.map((value, index) => ({
            label: SEGMENTS[index], value, share: Math.max(0, Math.min(100, pct(value, total) || 0)),
        })) };
    });

    retention = computed(() => {
        const series = this.state.data?.periods[0].series || [];
        const width = 300 / (series.length || 1);
        const points = series.map((point, index) => {
            const rate = pct(point.returning, point.completed);
            return { ...point, x: index * width, endX: (index + 1) * width, rate, y: 142 - (rate || 0) * 1.21 };
        });
        let peak = null;
        const lines = [];
        let run = [];
        const flush = () => {
            if (!run.length) {
                return;
            }
            const first = run[0];
            const last = run.at(-1);
            const step = `M${first.x},${first.y}${run.map((point, index) => `${index ? ` V${point.y}` : ""} H${point.endX}`).join("")}`;
            lines.push({ key: first.start, step, area: `${step} V142 H${first.x} Z` });
            run = [];
        };
        for (const point of points) {
            if (point.rate == null) {
                flush();
            } else {
                run.push(point);
                if (!peak || point.rate > peak.rate) {
                    peak = point;
                }
            }
        }
        flush();
        return { points, peak, lines, labels: points.filter((_, index) =>
            index === 0 || index === points.length - 1 || (points.length > 2 && index === Math.floor(points.length / 2))) };
    });

    activity = computed(() => {
        const [current, previous] = this.state.data?.periods || [];
        if (!current) {
            return [];
        }
        return ["viewings", "prospects"].map((key) => {
            const recent = current.series.slice(-7);
            const max = Math.max(0, ...recent.map((point) => point[key]));
            return {
                key, value: current[key], delta: current[key] - previous[key],
                peak: max && recent.find((point) => point[key] === max),
                columns: recent.map((point) => ({ ...point, value: point[key],
                    dots: Array.from({ length: point[key] ? Math.max(1, Math.round(point[key] * 5 / max)) : 0 }, (_, i) => i),
                })),
            };
        });
    });

    insight = computed(() => {
        const [current, comparison] = this.state.data?.periods || [];
        if (!current) {
            return {};
        }
        const rate = pct(current.funnel[1], current.funnel[0]);
        const prior = pct(comparison.funnel[1], comparison.funnel[0]);
        return { rate, prior, delta: rate == null || prior == null ? null : rate - prior,
            accepted: current.funnel[1], cohort: current.funnel[0] };
    });

    canNavigate(xmlId) {
        return xmlId !== INVOICE_ACTION || this.state.data?.invoice_access;
    }

    openNav(xmlId) {
        if (xmlId === INVOICE_ACTION) {
            return this.openList("account.move", _t("Property Invoices"), this.state.data.invoice_domain);
        }
        return this.action.doAction(xmlId);
    }

    async openList(model, title, domain) {
        if (!domain) {
            return;
        }
        if (model === "account.move") {
            const action = await this.action.loadAction(INVOICE_ACTION);
            return this.action.doAction({
                ...action, name: title, domain, views: action.views.filter(([, type]) => type !== "search"),
            });
        }
        return this.action.doAction({
            type: "ir.actions.act_window", name: title, res_model: model,
            views: [[false, "list"], [false, "form"]], domain, context: { active_test: false },
        });
    }

    tableLabel(key) {
        return this.state.tables[key] ? _t("Show chart: %s", WIDGETS[key]) : _t("Show data table: %s", WIDGETS[key]);
    }

    inspectRetention(ev) {
        const { left, width } = ev.currentTarget.getBoundingClientRect();
        const { points } = this.retention();
        const index = Math.min(points.length - 1, Math.max(0, Math.floor((ev.clientX - left) * points.length / width)));
        this.state.retentionPoint = points[index] || null;
    }

    stepRetention(ev) {
        const direction = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
        if (!direction) {
            return;
        }
        ev.preventDefault();
        const { points } = this.retention();
        const index = points.findIndex((point) => point.start === this.state.retentionPoint?.start);
        this.state.retentionPoint = points[Math.max(0, Math.min(points.length - 1, index + direction))];
    }

    chooseTag(tag) {
        this.state.tag = tag;
        this.state.query = this.state.query.replace(/\/[a-z-]+/gi, "").trim();
        this.state.submitted = null;
    }

    drill(key, index = 0) {
        if (this.state.demo || this.state.pending || this.state.error) {
            return;
        }
        const domains = this.state.data?.periods[0].domains;
        if (key === "funnel") {
            return this.openList("real.estate.property", STAGES[index][0], domains.funnel[index]);
        }
        if (key === "volume") {
            return this.openList("account.move", WIDGETS.volume, domains.volume[index]);
        }
        return this.openList("real.estate.viewing", WIDGETS[key], domains.viewings);
    }

    submitExplore() {
        const word = this.state.query.match(/\/([a-z-]+)/i)?.[1]?.toLowerCase();
        const tag = word || this.state.tag;
        this.state.submitted = this.tags.includes(tag) ? tag : "";
    }

    exploreResult = computed(() => {
        const tag = this.state.submitted;
        if (!tag || !this.state.data) {
            return null;
        }
        const index = this.tags.indexOf(tag);
        if (index < STAGES.length) {
            const { label, value, conversion } = this.pipeline().stages[index];
            return { key: "funnel", index, label, value, conversion };
        }
        return { key: tag, index: 0, label: WIDGETS[tag], value: this.state.data.periods[0][tag], conversion: null };
    });
}

registry.category("actions").add("zentra_dashboard.overview", ZentraDashboard);
