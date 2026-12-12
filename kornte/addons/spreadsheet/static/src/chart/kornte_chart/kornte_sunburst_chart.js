import { registries, chartHelpers } from "@odoo/o-spreadsheet";
import { _t } from "@web/core/l10n/translation";
import { KornteChart } from "./kornte_chart";
import { onKornteChartItemHover, onSunburstKornteChartItemClick } from "./kornte_chart_helpers";

const { chartRegistry } = registries;

const {
    getSunburstChartDatasets,
    CHART_COMMON_OPTIONS,
    getChartLayout,
    getChartTitle,
    getSunburstShowValues,
    getSunburstChartLegend,
    getSunburstChartTooltip,
} = chartHelpers;

export class KornteSunburstChart extends KornteChart {
    constructor(definition, sheetId, getters) {
        super(definition, sheetId, getters);
        this.showLabels = definition.showLabels;
        this.valuesDesign = definition.valuesDesign;
        this.groupColors = definition.groupColors;
        this.pieHolePercentage = definition.pieHolePercentage;
    }

    getDefinition() {
        return {
            ...super.getDefinition(),
            pieHolePercentage: this.pieHolePercentage,
            showLabels: this.showLabels,
            valuesDesign: this.valuesDesign,
            groupColors: this.groupColors,
        };
    }
}

chartRegistry.add("odoo_sunburst", {
    match: (type) => type === "odoo_sunburst",
    createChart: (definition, sheetId, getters) =>
        new KornteSunburstChart(definition, sheetId, getters),
    getChartRuntime: createKornteChartRuntime,
    validateChartDefinition: (validator, definition) =>
        KornteSunburstChart.validateChartDefinition(validator, definition),
    transformDefinition: (definition) => KornteSunburstChart.transformDefinition(definition),
    getChartDefinitionFromContextCreation: () =>
        KornteSunburstChart.getDefinitionFromContextCreation(),
    name: _t("Sunburst"),
});

function createKornteChartRuntime(chart, getters) {
    const background = chart.background || "#FFFFFF";
    const { datasets, labels } = chart.dataSource.getHierarchicalData();

    const definition = chart.getDefinition();
    const locale = getters.getLocale();

    const chartData = {
        labels,
        dataSetsValues: datasets.map((ds) => ({ data: ds.data, label: ds.label })),
        locale,
    };

    const config = {
        type: "doughnut",
        data: {
            labels: chartData.labels,
            datasets: getSunburstChartDatasets(definition, chartData),
        },
        options: {
            ...CHART_COMMON_OPTIONS,
            cutout: chart.pieHolePercentage === undefined ? "25%" : `${chart.pieHolePercentage}%`,
            layout: getChartLayout(definition, chartData),
            plugins: {
                title: getChartTitle(definition, getters),
                legend: getSunburstChartLegend(definition, chartData),
                tooltip: getSunburstChartTooltip(definition, chartData),
                sunburstLabelsPlugin: getSunburstShowValues(definition, chartData),
                sunburstHoverPlugin: { enabled: true },
            },
            onHover: onKornteChartItemHover(),
            onClick: onSunburstKornteChartItemClick(getters, chart),
        },
    };

    return { background, chartJsConfig: config };
}
