import { patch } from "@web/core/utils/patch";
import * as spreadsheet from "@odoo/o-spreadsheet";
import { useService } from "@web/core/utils/hooks";
import { navigateToKornteMenu } from "../kornte_chart/kornte_chart_helpers";

patch(spreadsheet.components.FigureComponent.prototype, {
    setup() {
        super.setup();
        this.actionService = useService("action");
        this.notificationService = useService("notification");
    },
    get chartId() {
        if (this.props.figureUI.tag !== "chart" && this.props.figureUI.tag !== "carousel") {
            return undefined;
        }
        return this.env.model.getters.getChartIdFromFigureId(this.props.figureUI.id);
    },
    async navigateToKornteMenu(newWindow) {
        const menu = this.env.model.getters.getChartKornteMenu(this.chartId);
        await navigateToKornteMenu(menu, this.actionService, this.notificationService, newWindow);
    },
    get hasKornteMenu() {
        return this.chartId && this.env.model.getters.getChartKornteMenu(this.chartId) !== undefined;
    },
});

patch(spreadsheet.components.ScorecardChart.prototype, {
    setup() {
        super.setup();
        this.actionService = useService("action");
        this.notificationService = useService("notification");
    },
    async navigateToKornteMenu(newWindow) {
        const menu = this.env.model.getters.getChartKornteMenu(this.props.chartId);
        await navigateToKornteMenu(menu, this.actionService, this.notificationService, newWindow);
    },
    get hasKornteMenu() {
        return this.env.model.getters.getChartKornteMenu(this.props.chartId) !== undefined;
    },
    async onClick() {
        if (this.env.isDashboard() && this.hasKornteMenu) {
            await this.navigateToKornteMenu();
        }
    },
});

patch(spreadsheet.components.GaugeChartComponent.prototype, {
    setup() {
        super.setup();
        this.actionService = useService("action");
        this.notificationService = useService("notification");
    },
    async navigateToKornteMenu(newWindow) {
        const menu = this.env.model.getters.getChartKornteMenu(this.props.chartId);
        await navigateToKornteMenu(menu, this.actionService, this.notificationService, newWindow);
    },
    get hasKornteMenu() {
        return this.env.model.getters.getChartKornteMenu(this.props.chartId) !== undefined;
    },
    async onClick() {
        if (this.env.isDashboard() && this.hasKornteMenu) {
            await this.navigateToKornteMenu();
        }
    },
});
