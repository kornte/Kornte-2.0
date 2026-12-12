import { CorePlugin, CoreViewPlugin, UIPlugin } from "@odoo/o-spreadsheet";

/**
 * An o-spreadsheet core plugin with access to all custom Kornte plugins
 * @type {import("@spreadsheet").KornteCorePluginConstructor}
 **/
export const KornteCorePlugin = CorePlugin;

/**
 * An o-spreadsheet CoreView plugin with access to all custom Kornte plugins
 * @type {import("@spreadsheet").KornteUIPluginConstructor}
 **/
export const KornteCoreViewPlugin = CoreViewPlugin;

/**
 * An o-spreadsheet UI plugin with access to all custom Kornte plugins
 * @type {import("@spreadsheet").KornteUIPluginConstructor}
 **/
export const KornteUIPlugin = UIPlugin;
