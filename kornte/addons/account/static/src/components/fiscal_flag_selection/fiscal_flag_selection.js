import { registry } from "@web/core/registry";
import { SelectionField, selectionField } from "@web/views/fields/selection/selection_field";

// Flag emoji are rendered as two letters on Windows. Convert only a leading
// pair of Unicode regional indicators to a local static flag image; ordinary
// labels and unknown options remain untouched, and choice values never change.
export function fiscalFlagLabel(label) {
    const match = /^([\u{1F1E6}-\u{1F1FF}])([\u{1F1E6}-\u{1F1FF}])\s*/u.exec(label || "");
    if (!match) return { label: label || "", flagUrl: false };
    const code = [match[1], match[2]].map((c) => String.fromCharCode(c.codePointAt(0) - 0x1f1e6 + 97)).join("");
    return { label: label.slice(match[0].length), flagUrl: `/base/static/img/country_flags/${code}.png` };
}

export class FiscalFlagSelection extends SelectionField {
    static template = "account.FiscalFlagSelection";
    get choices() {
        return super.options.map(([value, raw]) => ({ value, ...fiscalFlagLabel(raw) }));
    }
    get selectedChoice() {
        return this.choices.find((choice) => choice.value === this.value);
    }
    get flagUrl() {
        return this.selectedChoice?.flagUrl || false;
    }
    get string() {
        return this.selectedChoice?.label || "";
    }
}
registry.category("fields").add("fiscal_flag_selection", { ...selectionField, component: FiscalFlagSelection });
