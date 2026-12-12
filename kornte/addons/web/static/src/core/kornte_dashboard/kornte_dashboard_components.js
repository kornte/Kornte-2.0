/** @kornte-module **/
import { Component, onMounted, onPatched, onWillStart, onWillUnmount, useRef } from "@kornte/owl";
import { loadBundle } from "@web/core/assets";
import { formatValue } from "./format";

const TONES = ["accent", "success", "warning", "danger", "info", "muted"];

function readChartPalette(el) {
    const s = getComputedStyle(el);
    return {
        accent: s.getPropertyValue("--kdash-teal").trim() || "#00B394",
        success: s.getPropertyValue("--kdash-success").trim() || "#00B394",
        warning: s.getPropertyValue("--kdash-warning").trim() || "#F8C400",
        danger: s.getPropertyValue("--kdash-danger").trim() || "#DC2626",
        info: s.getPropertyValue("--kdash-info").trim() || "#001B3D",
        muted: s.getPropertyValue("--kdash-muted").trim() || "#64748B",
        text: s.getPropertyValue("--kdash-ink-muted").trim() || "#4A5F75",
        grid: s.getPropertyValue("--kdash-divider").trim() || "#E2ECE9",
    };
}

function withAlpha(color, a) {
    if (color.startsWith("#")) {
        let hex = color.slice(1);
        if (hex.length === 3) {
            hex = [...hex].map((c) => c + c).join("");
        }
        const n = parseInt(hex.slice(0, 6), 16);
        return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
    }
    return color.replace(
        /rgba?\(([^)]+)\)/,
        (m, inner) => `rgba(${inner.split(",").slice(0, 3).join(",")}, ${a})`
    );
}

/** Root viewport-safe container matching the Kornte Attendance Overview standard. */
export class KornteDashboardLayout extends Component {
    static template = "web.KornteDashboardLayout";
    static props = {
        extraClass: { type: String, optional: true },
        slots: { type: Object, optional: true },
    };
}

/** Authoritative full-bleed navy header band (#142641 + 7px #F5820B accent bar). */
export class KornteDashboardHeader extends Component {
    static template = "web.KornteDashboardHeader";
    static props = {
        eyebrow: { type: String, optional: true },
        title: String,
        subtitle: { type: String, optional: true },
        loading: { type: Boolean, optional: true },
        onRefresh: { type: Function, optional: true },
        slots: { type: Object, optional: true },
    };
}

/** Full-width top KPI summary strip flush beneath the header band. */
export class KornteSummaryStrip extends Component {
    static template = "web.KornteSummaryStrip";
    static props = {
        items: Array,
        cols: { type: Number, optional: true },
        onSelect: { type: Function, optional: true },
    };
    get styleCols() {
        const n = this.props.cols || Math.min(Math.max(this.props.items?.length || 1, 1), 6);
        return `--kdash-summary-cols: ${n};`;
    }
}

/** White rounded toolbar card with 5px #00B394 left stripe. */
export class KornteQuickActionsBar extends Component {
    static template = "web.KornteQuickActionsBar";
    static props = {
        title: { type: String, optional: true },
        subtitle: { type: String, optional: true },
        slots: { type: Object, optional: true },
    };
}

/** Single semantic 4px bottom-accent KPI cell. */
export class KornteKpiCard extends Component {
    static template = "web.KornteKpiCard";
    static props = {
        label: String,
        value: [String, Number],
        subtitle: { type: String, optional: true },
        tone: { type: String, optional: true },
        onClick: { type: Function, optional: true },
    };
    get toneClass() {
        const t = this.props.tone;
        return TONES.includes(t) || ["teal", "navy", "slate"].includes(t) ? `is-${t}` : "is-teal";
    }
}

/** Mint-headed (#C8F1E8) grouped KPI card housing 2-4 KornteKpiCard cells. */
export class KornteKpiGroup extends Component {
    static template = "web.KornteKpiGroup";
    static props = {
        title: String,
        icon: { type: String, optional: true },
        cols: { type: Number, optional: true },
        slots: { type: Object, optional: true },
    };
    get styleCols() {
        return `--kdash-group-cols: ${this.props.cols || 3};`;
    }
}

/** Standard white 10px-radius panel with #F8FBFA header & optional View all link. */
export class KornteDashboardPanel extends Component {
    static template = "web.KornteDashboardPanel";
    static props = {
        title: String,
        subtitle: { type: String, optional: true },
        icon: { type: String, optional: true },
        actionLabel: { type: String, optional: true },
        onAction: { type: Function, optional: true },
        mintHeader: { type: Boolean, optional: true },
        extraClass: { type: String, optional: true },
        slots: { type: Object, optional: true },
    };
}

/** Semantic status indicator badge. */
export class KornteStatusBadge extends Component {
    static template = "web.KornteStatusBadge";
    static props = {
        label: String,
        tone: { type: String, optional: true },
        icon: { type: String, optional: true },
    };
    get toneClass() {
        return TONES.includes(this.props.tone) ? `is-tone-${this.props.tone}` : "is-tone-muted";
    }
}

/** Scoped governance / information banner panel. */
export class KornteInfoPanel extends Component {
    static template = "web.KornteInfoPanel";
    static props = {
        tone: { type: String, optional: true },
        slots: { type: Object, optional: true },
    };
}

/** Unified loading, empty, and error state presentation. */
export class KornteStateView extends Component {
    static template = "web.KornteStateView";
    static props = {
        mode: String, // "loading" | "empty" | "error"
        message: { type: String, optional: true },
        icon: { type: String, optional: true },
        onRetry: { type: Function, optional: true },
    };
}

/** Lazy-loaded Chart.js canvas bound to Kornte `--kdash-*` palette tokens. */
export class KornteChartPanel extends Component {
    static template = "web.KornteChartPanel";
    static props = {
        panel: Object,
        currency: { type: Object, optional: true },
        size: { type: String, optional: true }, // "compact" | "default" | "tall"
    };

    setup() {
        this.canvas = useRef("canvas");
        this.chart = null;
        onWillStart(() => loadBundle("web.chartjs_lib"));
        onMounted(() => this.renderChart());
        onPatched(() => this.renderChart());
        onWillUnmount(() => this.chart?.destroy());
    }

    renderChart() {
        this.chart?.destroy();
        this.chart = null;
        const panel = this.props.panel;
        const el = this.canvas.el;
        if (!el || !panel?.labels?.length || !window.Chart) {
            return;
        }
        const colors = readChartPalette(el);
        const kind = panel.chart || "bar";
        const fmt = panel.fmt || "int";
        const currency = this.props.currency;
        const isRound = kind === "doughnut" || kind === "pie";
        const order = ["accent", "info", "warning", "danger", "muted", "success"];
        const datasets = (panel.datasets || []).map((ds, i) => {
            const base = colors[ds.tone] || colors[order[i % order.length]];
            const type = ds.kind || (kind === "area" ? "line" : kind);
            if (isRound) {
                const slices = (ds.data || []).map(
                    (_, j) => colors[(panel.tones || [])[j]] || colors[order[j % order.length]]
                );
                return {
                    label: ds.label,
                    data: ds.data,
                    backgroundColor: slices,
                    borderColor: "#FFFFFF",
                    borderWidth: 2,
                    hoverOffset: 5,
                };
            }
            return {
                type,
                label: ds.label,
                data: ds.data,
                backgroundColor: type === "line" ? withAlpha(base, 0.14) : withAlpha(base, 0.88),
                borderColor: base,
                borderWidth: type === "line" ? 2.2 : 0,
                borderRadius: type === "bar" ? 5 : 0,
                fill: kind === "area" || ds.fill || false,
                tension: 0.32,
                pointRadius: type === "line" ? 2.5 : 0,
                maxBarThickness: 34,
            };
        });
        const tick = (v) => formatValue(v, fmt, currency, { compact: true });
        const valueTicks = fmt === "int" ? { precision: 0 } : {};
        this.chart = new window.Chart(el, {
            type: isRound ? (kind === "pie" ? "pie" : "doughnut") : kind === "area" ? "line" : kind,
            data: { labels: panel.labels, datasets },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: { duration: 220 },
                indexAxis: panel.horizontal ? "y" : "x",
                cutout: kind === "doughnut" ? "68%" : undefined,
                plugins: {
                    legend: {
                        display: isRound || datasets.length > 1,
                        position: isRound ? "right" : "bottom",
                        labels: {
                            color: colors.text,
                            boxWidth: 10,
                            boxHeight: 10,
                            usePointStyle: true,
                            font: { size: 11, weight: "600" },
                        },
                    },
                    tooltip: {
                        callbacks: {
                            label: (ctx) =>
                                `${ctx.dataset.label || ctx.label}: ${formatValue(ctx.raw, fmt, currency)}`,
                        },
                    },
                },
                scales: isRound
                    ? {}
                    : {
                          x: {
                              stacked: !!panel.stacked,
                              grid: { display: !!panel.horizontal, color: colors.grid },
                              ticks: {
                                  color: colors.text,
                                  font: { size: 11 },
                                  ...(panel.horizontal ? { callback: tick, ...valueTicks } : {}),
                              },
                              border: { display: false },
                          },
                          y: {
                              stacked: !!panel.stacked,
                              beginAtZero: true,
                              grid: { display: !panel.horizontal, color: colors.grid },
                              ticks: {
                                  color: colors.text,
                                  maxTicksLimit: 6,
                                  font: { size: 11 },
                                  ...(panel.horizontal ? {} : { callback: tick, ...valueTicks }),
                              },
                              border: { display: false },
                          },
                      },
            },
        });
    }
}
