/** @kornte-module **/
import { _t } from "@web/core/l10n/translation";
import { formatFloat } from "@web/core/utils/numbers";
import { deserializeDate, deserializeDateTime, formatDate, formatDateTime } from "@web/core/l10n/dates";

const EMPTY = "—";

/**
 * Format a Kornte Dashboard value consistently across open-source and premium apps.
 *
 * @param {*} value
 * @param {string} fmt int | number | money | pct | days | hours | date | datetime | text
 * @param {{symbol: string, position: string, digits: number}} [currency]
 * @param {{compact?: boolean, whole?: boolean}} [options]
 * @returns {string}
 */
export function formatValue(value, fmt = "int", currency = null, options = {}) {
    if (value === null || value === undefined || value === false || value === "") {
        return EMPTY;
    }
    switch (fmt) {
        case "text":
            return String(value);
        case "date":
            return formatDate(deserializeDate(value));
        case "datetime":
            return formatDateTime(deserializeDateTime(value));
        case "pct":
            return `${formatFloat(value, { digits: [false, 1] })}%`;
        case "days":
            return _t("%(n)s d", { n: formatFloat(value, { digits: [false, 1] }) });
        case "hours":
            return _t("%(n)s h", { n: formatFloat(value, { digits: [false, 1] }) });
        case "money": {
            const digits = options.whole && Math.abs(value) >= 1000 ? 0 : currency ? currency.digits : 2;
            const amount = options.compact ? compact(value) : formatFloat(value, { digits: [false, digits] });
            if (!currency) {
                return amount;
            }
            return currency.position === "after" ? `${amount} ${currency.symbol}` : `${currency.symbol} ${amount}`;
        }
        case "number":
            return options.compact ? compact(value) : formatFloat(value, { digits: [false, 2] });
        default:
            return options.compact ? compact(value) : formatFloat(Math.round(value), { digits: [false, 0] });
    }
}

/** Compact human representation (e.g. 1 234 567 -> "1.2M"). */
export function compact(value) {
    const abs = Math.abs(value);
    for (const [limit, suffix] of [[1e9, "B"], [1e6, "M"], [1e3, "k"]]) {
        if (abs >= limit) {
            return `${formatFloat(value / limit, { digits: [false, abs >= limit * 100 ? 0 : 1] })}${suffix}`;
        }
    }
    return formatFloat(value, { digits: [false, abs < 10 && value % 1 ? 1 : 0] });
}
