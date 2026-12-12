import { useChildRef } from "@web/core/utils/hooks";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { CharField, charField } from "@web/views/fields/char/char_field";
import { useInputField } from "@web/views/fields/input_field_hook";

import { usePartnerAutocomplete } from "@partner_autocomplete/js/partner_autocomplete_core";
import { PartnerAutoComplete } from "@partner_autocomplete/js/partner_autocomplete_component";

export class PartnerAutoCompleteCharField extends CharField {
    static template = "partner_autocomplete.PartnerAutoCompleteCharField";
    static components = { ...CharField.components, PartnerAutoComplete };

    setup() {
        super.setup();
        this.partnerAutocomplete = usePartnerAutocomplete();
        this.inputRef = useChildRef();
        useInputField({ getValue: () => this.props.record.data[this.props.name] || "", parse: (v) => this.parse(v), ref: this.inputRef });
    }

    get sources() {
        return [{
            options: (request) => {
                const countryId = this.props.record.data?.country_id?.id || false;
                const kind = this.props.name === "vat" ? "vat" : "name";
                return this.partnerAutocomplete.options(request, countryId, kind,
                    (result) => this.onSelectPartnerAutocompleteOption(result),
                    "partner_autocomplete_dropdown_char");
            },
            optionSlot: "partnerOption",
            placeholder: _t("Searching local directory..."),
        }];
    }

    async onSelectPartnerAutocompleteOption(option) {
        const data = await this.partnerAutocomplete.getCreateData(option);
        if (!data?.company) {
            return;
        }
        const company = this.partnerAutocomplete.removeUselessFields(data.company, Object.keys(this.props.record.fields));
        if (company.name) {
            await this.props.record.update({ name: company.name });
        }
        // Keep the form dirty: the user reviews and saves it normally.
        await this.props.record.update(company);
    }
}

export const partnerAutoCompleteCharField = { ...charField, component: PartnerAutoCompleteCharField };
registry.category("fields").add("field_partner_autocomplete", partnerAutoCompleteCharField);
