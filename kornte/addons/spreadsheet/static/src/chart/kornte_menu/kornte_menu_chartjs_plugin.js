import {
    navigateToKornteMenu,
    isChartJSMiddleClick,
} from "@spreadsheet/chart/kornte_chart/kornte_chart_helpers";

export const chartKornteMenuPlugin = {
    id: "chartKornteMenuPlugin",
    afterEvent(chart, { event }, { env, menu }) {
        const isDashboard = env?.model.getters.isDashboard();
        if (!menu || !isDashboard) {
            return;
        }
        event.native.target.style.cursor = "pointer";

        const middleClick = isChartJSMiddleClick(event);
        if (
            (event.type !== "click" && !middleClick) ||
            event.native.defaultPrevented
        ) {
            return;
        }
        navigateToKornteMenu(menu, env.services.action, env.services.notification, middleClick);
    },
};
