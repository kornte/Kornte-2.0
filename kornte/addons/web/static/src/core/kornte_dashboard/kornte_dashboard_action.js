/** @kornte-module **/
import { Component, onMounted, onWillStart, onWillUnmount, useState } from "@kornte/owl";
import { _t } from "@web/core/l10n/translation";
import { browser } from "@web/core/browser/browser";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { formatValue } from "./format";
import { KornteChartPanel, KornteStateView } from "./kornte_dashboard_components";

const AUTO_REFRESH_MS = 5 * 60 * 1000;
const STALE_MS = 60 * 1000;
const TONES = ["accent", "success", "warning", "danger", "info", "muted"];

/**
 * Determine whether a dashboard panel/card is visible & authorized for the current user.
 */
export function isDashboardItemVisible(item) {
    if (!item || typeof item !== "object") {
        return false;
    }
    if (
        item.hidden === true ||
        item.visible === false ||
        item.available === false ||
        item.authorized === false ||
        item.restricted === true
    ) {
        return false;
    }
    return true;
}

/**
 * Proportionally redistribute a row of panels onto a 12-column CSS grid using
 * Hamilton (largest-remainder) apportionment so ZERO blank columns ever remain
 * when a panel/card is hidden or unavailable for the current user.
 *
 * Rows whose natural spans exceed 12 are cleanly split into sub-rows first,
 * and every resulting sub-row sums to exactly 12 columns.
 */
export function compactDashboardRow(panels, totalCols = 12) {
    const visible = (panels || []).filter(isDashboardItemVisible);
    if (!visible.length) {
        return [];
    }
    // Split oversized rows into balanced sub-rows (each natural sum <= totalCols)
    const buckets = [];
    let current = [];
    let sum = 0;
    for (const p of visible) {
        const raw = Number(p.span);
        const w = Number.isFinite(raw) && raw >= 1 && raw <= totalCols ? raw : 6;
        if (current.length && sum + w > totalCols) {
            buckets.push(current);
            current = [];
            sum = 0;
        }
        current.push({ panel: p, weight: w });
        sum += w;
    }
    if (current.length) {
        buckets.push(current);
    }

    // Rebalance every bucket to sum to exactly `totalCols`
    return buckets.map((bucket) => {
        if (bucket.length === 1) {
            return [{ ...bucket[0].panel, _normSpan: totalCols }];
        }
        const totalWeight = bucket.reduce((acc, b) => acc + b.weight, 0) || bucket.length;
        const minSpan = bucket.length <= 4 ? 3 : bucket.length <= 6 ? 2 : 1;
        const exact = bucket.map((b) => (b.weight / totalWeight) * totalCols);
        const spans = exact.map((e) => Math.max(minSpan, Math.floor(e)));
        let diff = totalCols - spans.reduce((a, b) => a + b, 0);
        const order = exact
            .map((e, idx) => ({ idx, frac: e - Math.floor(e), w: bucket[idx].weight }))
            .sort((a, b) => (diff >= 0 ? b.frac - a.frac || b.w - a.w : a.frac - b.frac || a.w - b.w));
        let cursor = 0;
        while (diff !== 0 && cursor < order.length * 4) {
            const target = order[cursor % order.length].idx;
            if (diff > 0 && spans[target] < totalCols) {
                spans[target] += 1;
                diff -= 1;
            } else if (diff < 0 && spans[target] > minSpan) {
                spans[target] -= 1;
                diff += 1;
            }
            cursor += 1;
        }
        return bucket.map((b, idx) => ({ ...b.panel, _normSpan: spans[idx] }));
    });
}

/**
 * Runtime DOM safeguard: compacts any CSS 12-column `.kdash-sections` or `.dp-grid`
 * container whose child cards were hidden after render (e.g. role directives / display:none).
 */
export function compactVisibleGrid(container) {
    if (!container || !container.children) {
        return;
    }
    const visible = Array.from(container.children).filter((el) => {
        if (el.classList?.contains("d-none") || el.hidden) {
            return false;
        }
        const style = window.getComputedStyle(el);
        return style.display !== "none" && style.visibility !== "hidden";
    });
    if (!visible.length) {
        container.style.display = "none";
        return;
    }
    container.style.display = "";
    const isFixedCols = container.dataset.kdashAutoCols === "true";
    if (isFixedCols) {
        const maxCols = Number(container.dataset.kdashMaxCols || 3);
        const cols = Math.min(Math.max(visible.length, 1), maxCols);
        container.style.gridTemplateColumns = `repeat(${cols}, minmax(0, 1fr))`;
    }
}

/**
 * Canonical Framework-Native Kornte Dashboard Client Action (`kornte.dashboard`).
 *
 * Calls `this.model.kornte_dashboard(filters)` on any AbstractModel inheriting
 * `kornte.dashboard.base` (or implementing the same spec contract) and renders
 * it strictly following the authoritative Attendance Overview visual standard.
 */
export class KornteDashboardAction extends Component {
    static template = "web.KornteDashboardAction";
    static components = { KornteChartPanel, KornteStateView };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.notification = useService("notification");
        const params = this.props.action?.params || {};
        this.model = params.model;
        this.storageKey = `kornte.dashboard.filters.${this.model || "default"}`;
        this.state = useState({
            spec: null,
            loading: true,
            error: null,
            filters: this.restoreFilters(params.filters),
        });
        this.loadedAt = 0;
        this.format = (value, fmt, options) =>
            formatValue(value, fmt, this.state.spec?.currency, { whole: true, ...(options || {}) });

        onWillStart(() => this.load());
        const onVisible = () => {
            if (!document.hidden && Date.now() - this.loadedAt > STALE_MS) {
                this.load({ silent: true });
            }
        };
        onMounted(() => {
            this.timer = browser.setInterval(
                () => !document.hidden && this.load({ silent: true }),
                AUTO_REFRESH_MS
            );
            document.addEventListener("visibilitychange", onVisible);
        });
        onWillUnmount(() => {
            browser.clearInterval(this.timer);
            document.removeEventListener("visibilitychange", onVisible);
        });
    }

    restoreFilters(fromAction) {
        let saved = {};
        try {
            saved = JSON.parse(browser.localStorage.getItem(this.storageKey) || "{}");
        } catch {
            saved = {};
        }
        return { ...saved, ...(fromAction || {}) };
    }

    saveFilters() {
        const storage = browser.localStorage;
        const payload = JSON.stringify(this.state.filters || {});
        try {
            storage.setItem(this.storageKey, payload);
        } catch {
            try {
                for (const key of Object.keys(storage)) {
                    if (
                        key !== this.storageKey &&
                        (key.startsWith("kornte.dashboard.filters.") ||
                            key.includes(".command_center.filters."))
                    ) {
                        storage.removeItem(key);
                    }
                }
                storage.setItem(this.storageKey, payload);
            } catch {
                // Storage full: keep filter state in memory only.
            }
        }
    }

    async load({ silent = false } = {}) {
        if (!this.model) {
            this.state.error = _t("This dashboard is not configured (missing model).");
            this.state.loading = false;
            return;
        }
        if (!silent) {
            this.state.loading = true;
        }
        try {
            this.state.spec = await this.orm.call(
                this.model,
                "kornte_dashboard",
                [],
                { filters: this.state.filters }
            );
            this.state.error = null;
            this.loadedAt = Date.now();
        } catch (error) {
            if (!silent || !this.state.spec) {
                this.state.error =
                    error?.data?.message ||
                    error?.message ||
                    _t("The dashboard could not be loaded.");
            }
        } finally {
            this.state.loading = false;
        }
    }

    async onFilterChange(key, ev) {
        this.state.filters = { ...this.state.filters, [key]: ev.target.value };
        this.saveFilters();
        await this.load();
    }

    refresh() {
        return this.load();
    }

    async open(action) {
        if (!action) {
            return;
        }
        switch (action.type) {
            case "xmlid":
                return this.actionService.doAction(action.xmlid);
            case "url":
                return this.actionService.doAction({
                    type: "ir.actions.act_url",
                    url: action.url,
                    target: "self",
                });
            case "record":
                return this.actionService.doAction({
                    type: "ir.actions.act_window",
                    res_model: action.model,
                    res_id: action.id,
                    views: [[false, "form"]],
                    target: "current",
                });
            case "model":
                return this.actionService.doAction({
                    type: "ir.actions.act_window",
                    name: action.name,
                    res_model: action.model,
                    domain: action.domain || [],
                    context: action.context || {},
                    views: (action.views || ["list", "form"]).map((v) => [false, v]),
                    target: "current",
                });
            case "method": {
                const result = await this.orm.call(
                    action.model,
                    action.method,
                    action.args || [],
                    action.kwargs || {}
                );
                if (result && typeof result === "object" && result.type) {
                    return this.actionService.doAction(result, {
                        onClose: () => this.load({ silent: true }),
                    });
                }
                if (action.notify) {
                    this.notification.add(action.notify, { type: "success" });
                }
                return this.load({ silent: true });
            }
        }
    }

    get summaryKpis() {
        const kpis = (this.state.spec?.kpis || []).filter(isDashboardItemVisible);
        return kpis.length <= 6 ? kpis : kpis.slice(0, 5);
    }

    get overflowKpis() {
        const kpis = (this.state.spec?.kpis || []).filter(isDashboardItemVisible);
        return kpis.length > 6 ? kpis.slice(5) : [];
    }

    get visibleKpiGroups() {
        return (this.state.spec?.kpi_groups || [])
            .filter(isDashboardItemVisible)
            .map((grp) => ({
                ...grp,
                items: (grp.items || []).filter(isDashboardItemVisible),
            }))
            .filter((grp) => grp.items.length > 0);
    }

    get kpiGroupsStyle() {
        const count = this.visibleKpiGroups.length;
        const cols = count <= 1 ? 1 : count === 3 ? 3 : 2;
        return `--kdash-groups-cols: ${cols};`;
    }

    get visibleTabs() {
        return (this.state.spec?.tabs || this.state.spec?.pages || []).filter(isDashboardItemVisible);
    }

    get normalizedSections() {
        const raw = this.state.spec?.sections || [];
        const rows = [];
        for (const section of raw) {
            const list = Array.isArray(section) ? section : [section];
            for (const packed of compactDashboardRow(list, 12)) {
                if (packed.length) {
                    rows.push(packed);
                }
            }
        }
        return rows;
    }

    get summaryColsStyle() {
        const count = Math.min(Math.max(this.summaryKpis.length, 1), 6);
        return `--kdash-summary-cols: ${count};`;
    }

    get eyebrowText() {
        const spec = this.state.spec;
        if (!spec) {
            return "";
        }
        const raw = spec.header?.eyebrow || spec.company || "";
        return spec.header?.eyebrow && spec.company && !raw.toLowerCase().includes(spec.company.toLowerCase())
            ? `${raw} · ${spec.company}`
            : raw;
    }

    get updatedLabel() {
        return this.state.spec?.updated ? formatValue(this.state.spec.updated, "datetime") : "";
    }

    panelSpanClass(panel) {
        const raw = Number(panel._normSpan || panel.span || 6);
        const span = Number.isFinite(raw) ? Math.min(12, Math.max(1, Math.round(raw))) : 6;
        return `kdash-panel kdash-span-${span}`;
    }

    toneClass(tone, prefix = "is-tone-") {
        return TONES.includes(tone) ? `${prefix}${tone}` : "";
    }

    kpiToneClass(tone) {
        return TONES.includes(tone) ? `is-${tone}` : "is-teal";
    }

    hasChartData(panel) {
        return Boolean(
            panel?.labels?.length &&
                panel?.datasets?.some((d) => Array.isArray(d.data) && d.data.some((v) => v))
        );
    }
}

export { KornteChartPanel as CommandCenterChart, KornteDashboardAction as CommandCenter };

const actions = registry.category("actions");
if (!actions.contains("kornte.dashboard")) {
    actions.add("kornte.dashboard", KornteDashboardAction);
}
