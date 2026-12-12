import { Component } from "@kornte/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { KeepLast } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";

export class DirectoryResultsDialog extends Component {
    static template = "partner_autocomplete.DirectoryResultsDialog";
    static components = { Dialog };
    static props = { close: Function, title: String, results: Array, onSelect: Function };

    async select(result) {
        this.props.close();
        await this.props.onSelect(result);
    }
}

const writableFields = new Set([
    "name", "street", "street2", "city", "city_id", "zip", "state_id", "country_id",
    "vat", "company_registry", "email", "phone", "website",
]);

export function usePartnerAutocomplete() {
    const orm = useService("orm");
    const dialog = useService("dialog");
    const notification = useService("notification");
    const keepLast = new KeepLast();

    function describe(result) {
        const location = [result.city || result.city_id?.display_name, result.country_id?.display_name]
            .filter(Boolean).join(", ");
        return [result.directory_source, result.source_reference, location].filter(Boolean).join(" · ");
    }

    function displayResults(results, title, onSelect) {
        const items = results.map((item) => ({ ...item, description: describe(item) }));
        if (!items.length) {
            notification.add(_t("No companies were found in this directory."), { type: "info" });
            return;
        }
        dialog.add(DirectoryResultsDialog, { title, results: items, onSelect });
    }

    async function worldwide(query, kind, onSelect) {
        const response = await orm.silent.call("res.partner", "partner_directory_search", [query, 0, kind]);
        displayResults(response.results, _t("Local directory — all countries"), onSelect);
    }

    function external(query, countryId, kind, onSelect) {
        dialog.add(ConfirmationDialog, {
            title: _t("Search an external directory?"),
            body: _t("The search text and selected country will be sent to your company's configured external provider. The provider may retain the request and may charge for it."),
            confirmLabel: _t("Share and Search"),
            cancelLabel: _t("Cancel"),
            cancel: () => {},
            confirm: async () => {
                try {
                    const results = await orm.call("res.partner", "partner_directory_search_external", [query, countryId, kind, true]);
                    displayResults(results, _t("External directory results"), onSelect);
                } catch (error) {
                    const message = error?.data?.message || _t("The external directory could not complete the search.");
                    notification.add(message, { type: "warning", sticky: true });
                }
            },
        });
    }

    async function options(query, countryId, kind, onSelect, cssClass) {
        query = (query || "").trim();
        if (query.length < 3) {
            return [];
        }
        const response = await keepLast.add(
            orm.silent.call("res.partner", "partner_directory_search", [query, countryId, kind])
        );
        const options = response.results.map((suggestion) => {
            const data = { ...suggestion, description: describe(suggestion) };
            return { cssClass, data, label: data.name, onSelect: () => onSelect(data) };
        });
        // Actions are genuine selectable options, including when the local result set is empty.
        if (response.country_filtered) {
            options.push({
                cssClass: "o_directory_worldwide text-info",
                label: _t("Search local directory in all countries"),
                data: { description: _t("Stays inside Kornte") },
                onSelect: () => worldwide(query, kind, onSelect),
            });
        }
        if (response.external_available) {
            options.push({
                cssClass: "o_directory_external text-info",
                label: _t("Search external directory…"),
                data: { description: _t("Shares search text after confirmation") },
                onSelect: () => external(query, countryId, kind, onSelect),
            });
        }
        return options;
    }

    async function getCreateData(result) {
        const company = Object.fromEntries(
            Object.entries(result).filter(([key]) => writableFields.has(key))
        );
        return { company, logo: false, isEnrichAccessible: false };
    }

    function removeUselessFields(company, fieldsToKeep) {
        return Object.fromEntries(Object.entries(company).filter(([key]) => fieldsToKeep.includes(key)));
    }

    return { options, getCreateData, removeUselessFields };
}
