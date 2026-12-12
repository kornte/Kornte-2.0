import { components } from "@odoo/o-spreadsheet";
import { patch } from "@web/core/utils/patch";

patch(components.ChartJsComponent.prototype, {
    createChart(chartData) {
        if (this.env.model.getters.isDashboard()) {
            chartData = this.addKornteMenuPluginToChartData(chartData);
        }
        super.createChart(chartData);
    },
    updateChartJs(chartData) {
        if (this.env.model.getters.isDashboard()) {
            chartData = this.addKornteMenuPluginToChartData(chartData);
        }
        super.updateChartJs(chartData);
    },
    addKornteMenuPluginToChartData(chartData) {
        chartData.chartJsConfig.options.plugins.chartKornteMenuPlugin = {
            env: this.env,
            menu: this.env.model.getters.getChartKornteMenu(this.props.chartId),
        };
        return chartData;
    },
});
