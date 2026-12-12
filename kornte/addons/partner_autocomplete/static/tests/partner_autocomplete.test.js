import { expect, test } from "@odoo/hoot";
import { advanceTime } from "@kornte/hoot-dom";
import { contains, defineModels, fields, models, mountView, onRpc, webModels } from "@web/../tests/web_test_helpers";

async function editAutocomplete(selector, value) {
    await contains(selector).edit(value, { confirm: false });
    await advanceTime(250);
}

class ResPartner extends webModels.ResPartner {
    name = fields.Char();
    is_company = fields.Boolean({ default: true });
    company_type = fields.Selection({
        string: "Company Type", default: "company",
        selection: [["company", "Company"], ["individual", "Individual"]],
        onChange: (record) => { record.is_company = record.company_type === "company"; },
    });
    parent_id = fields.Many2one({ relation: "res.partner" });
    street = fields.Char();
    city = fields.Char();
    zip = fields.Char();
    vat = fields.Char();
    email = fields.Char();
    phone = fields.Char();
    website = fields.Char();
    country_id = fields.Many2one({ relation: "res.country" });
    state_id = fields.Many2one({ relation: "res.country.state" });
    _views = { form: `
        <form>
            <field name="company_type"/>
            <field name="name" widget="field_partner_autocomplete"/>
            <field name="parent_id" widget="res_partner_many2one"/>
            <field name="street"/><field name="city"/><field name="zip"/>
            <field name="state_id"/><field name="country_id"/>
            <field name="vat" widget="field_partner_autocomplete"/>
            <field name="email"/><field name="phone"/><field name="website"/>
        </form>` };
}
class ResCountry extends models.Model {
    _name = "res.country";
    name = fields.Char();
    _records = [{ id: 1, name: "Kenya" }];
}
class ResCountryState extends models.Model {
    _name = "res.country.state";
    name = fields.Char();
    _records = [{ id: 1, name: "Nairobi" }];
}

defineModels({ ...webModels, ResPartner, ResCountry, ResCountryState });

const localCompany = {
    name: "Acacia Sample Supplies Ltd", street: "42 Sample Avenue", city: "Nairobi",
    vat: "P051234567X", country_id: { id: 1, display_name: "Kenya" },
    directory_source: "Local directory", source_reference: "DEMO-001",
};
const externalCompany = {
    name: "External Example Ltd", street: "1 Provider Road", city: "Nairobi",
    country_id: { id: 1, display_name: "Kenya" }, directory_source: "Example provider",
};

onRpc("/mail/data", () => ({}));

onRpc("res.partner", "partner_directory_search", ({ args }) => ({
    results: args[0].toLowerCase().includes("acacia") ? [localCompany] : [],
    country_filtered: args[1] !== 0,
    external_available: true,
}));
onRpc("res.partner", "partner_directory_search_external", ({ args }) => {
    expect(args[3]).toBe(true);
    expect.step("external-request");
    return [externalCompany];
});

test.tags("desktop");
test("Directory: local results fill the company form without a second enrichment call", async () => {
    await mountView({ resModel: "res.partner", type: "form" });
    await editAutocomplete("[name='name'] .dropdown input", "Acacia");
    expect(".partner_autocomplete_dropdown_char").toHaveCount(1);
    await contains(".partner_autocomplete_dropdown_char").click();
    expect("[name='name'] input").toHaveValue("Acacia Sample Supplies Ltd");
    expect("[name='street'] input").toHaveValue("42 Sample Avenue");
    expect("[name='city'] input").toHaveValue("Nairobi");
    expect("[name='vat'] input").toHaveValue("P051234567X");
    expect.verifySteps([]);
});

test.tags("desktop");
test("Directory: external action is available with no local matches and requires confirmation", async () => {
    await mountView({ resModel: "res.partner", type: "form" });
    await editAutocomplete("[name='name'] .dropdown input", "Unknown Company");
    expect(".partner_autocomplete_dropdown_char").toHaveCount(0);
    expect(".o_directory_external").toHaveCount(1);
    await contains(".o_directory_external").click();
    expect(".modal-body").toHaveText(/search text and selected country will be sent/);
    expect.verifySteps([]);
    await contains(".modal-footer .btn-secondary").click();
    expect.verifySteps([]);
    await editAutocomplete("[name='name'] .dropdown input", "Unknown Company");
    await contains(".o_directory_external").click();
    await contains(".modal-footer .btn-primary").click();
    expect.verifySteps(["external-request"]);
    expect(".o_directory_result").toHaveCount(1);
    await contains(".o_directory_result").click();
    expect("[name='name'] input").toHaveValue("External Example Ltd");
    expect("[name='street'] input").toHaveValue("1 Provider Road");
});

test.tags("desktop");
test("Directory: many-to-one creation is not offered when creation is disabled", async () => {
    await mountView({
        resModel: "res.partner", type: "form",
        arch: `<form><field name="company_type"/>
            <field name="parent_id" widget="res_partner_many2one" options="{'no_create': True}"/>
        </form>`,
    });
    await editAutocomplete("[name='parent_id'] input", "Acacia");
    expect(".partner_autocomplete_dropdown_many2one").toHaveCount(0);
    expect(".o_directory_external").toHaveCount(0);
});

test.tags("desktop");
test("Directory: discarding a many-to-one creation leaves the parent field empty", async () => {
    await mountView({
        resModel: "res.partner", type: "form",
        arch: `<form><field name="company_type"/>
            <field name="parent_id" widget="res_partner_many2one"/>
        </form>`,
    });
    await editAutocomplete("[name='parent_id'] input", "Acacia");
    expect(".partner_autocomplete_dropdown_many2one").toHaveCount(1);
    await contains(".partner_autocomplete_dropdown_many2one").click();
    expect(".modal [name='name'] input").toHaveValue("Acacia Sample Supplies Ltd");
    await contains(".modal-footer .btn-secondary").click();
    expect(".modal").toHaveCount(0);
    expect("[name='parent_id'] input").toHaveValue("");
});

test.tags("desktop");
test("Directory: a VAT field searches the local VAT index", async () => {
    onRpc("res.partner", "partner_directory_search", ({ args }) => {
        expect.step(args[2]);
        return { results: [localCompany], country_filtered: false, external_available: false };
    });
    await mountView({ resModel: "res.partner", type: "form" });
    await editAutocomplete("[name='vat'] .dropdown input", "P051");
    expect.verifySteps(["vat"]);
    expect("[name='vat'] .partner_autocomplete_dropdown_char").toHaveCount(1);
});
