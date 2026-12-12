import { registries, chartHelpers } from "@odoo/o-spreadsheet";
import { _t } from "@web/core/l10n/translation";
import { KornteChart } from "./kornte_chart";
import { onGeoKornteChartItemHover, onGeoKornteChartItemClick } from "./kornte_chart_helpers";

const { chartRegistry } = registries;

const {
    getGeoChartDatasets,
    CHART_COMMON_OPTIONS,
    getChartLayout,
    getChartTitle,
    getGeoChartScales,
    getGeoChartTooltip,
} = chartHelpers;

export class KornteGeoChart extends KornteChart {
    constructor(definition, sheetId, getters) {
        super(definition, sheetId, getters);
        this.colorScale = definition.colorScale;
        this.missingValueColor = definition.missingValueColor;
        this.region = definition.region;
    }

    getDefinition() {
        return {
            ...super.getDefinition(),
            colorScale: this.colorScale,
            missingValueColor: this.missingValueColor,
            region: this.region,
        };
    }
}

chartRegistry.add("odoo_geo", {
    match: (type) => type === "odoo_geo",
    createChart: (definition, sheetId, getters) => new KornteGeoChart(definition, sheetId, getters),
    getChartRuntime: createKornteChartRuntime,
    validateChartDefinition: (validator, definition) =>
        KornteGeoChart.validateChartDefinition(validator, definition),
    transformDefinition: (definition) => KornteGeoChart.transformDefinition(definition),
    getChartDefinitionFromContextCreation: () => KornteGeoChart.getDefinitionFromContextCreation(),
    name: _t("Geo"),
});

function createKornteChartRuntime(chart, getters) {
    const background = chart.background || "#FFFFFF";
    const { datasets, labels } = chart.dataSource.getData();

    const definition = chart.getDefinition();
    const locale = getters.getLocale();

    const chartData = {
        labels,
        dataSetsValues: datasets.map((ds) => ({ data: ds.data, label: ds.label })),
        locale,
        availableRegions: getters.getGeoChartAvailableRegions(),
        geoFeatureNameToId: getters.geoFeatureNameToId,
        getGeoJsonFeatures: getters.getGeoJsonFeatures,
    };

    const config = {
        type: "choropleth",
        data: {
            datasets: getGeoChartDatasets(definition, chartData),
        },
        options: {
            ...CHART_COMMON_OPTIONS,
            layout: getChartLayout(definition, chartData),
            scales: getGeoChartScales(definition, chartData),
            plugins: {
                title: getChartTitle(definition, getters),
                tooltip: getGeoChartTooltip(definition, chartData),
                legend: { display: false },
            },
            onHover: onGeoKornteChartItemHover(),
            onClick: onGeoKornteChartItemClick(getters, chart),
        },
    };

    return { background, chartJsConfig: config };
}
