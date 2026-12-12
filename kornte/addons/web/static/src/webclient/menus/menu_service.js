import { session } from "@web/session";
import { browser } from "../../core/browser/browser";
import { registry } from "../../core/registry";

const loadMenusUrl = `/web/webclient/load_menus`;

export const menuService = {
    dependencies: ["action"],
    async start(env) {
        let currentAppId;
        let menusData;

        const fetchMenus = async (reload) => {
            if (!reload && kornte.loadMenusPromise) {
                return kornte.loadMenusPromise;
            }
            const res = await browser.fetch(loadMenusUrl, { cache: "no-store" });
            if (!res.ok) {
                throw new Error("Error while fetching menus");
            }
            return res.json();
        };
        const clearMenuCache = () => {
            browser.localStorage.removeItem("webclient_menus");
            browser.localStorage.removeItem("webclient_menus_version");
        };
        const saveMenuCache = (serialized) => {
            try {
                // Reserve headroom for other localStorage keys. An oversized
                // menu remains available from memory and is fetched on reload.
                if (serialized.length > 4 * 1024 * 1024) {
                    clearMenuCache();
                    return;
                }
                browser.localStorage.setItem("webclient_menus", serialized);
                browser.localStorage.setItem("webclient_menus_version", session.registry_hash);
            } catch (error) {
                try {
                    clearMenuCache();
                } catch (_) {
                    // Storage can be disabled entirely; in-memory menus still work.
                }
                if (error?.name !== "QuotaExceededError") {
                    console.error("Could not cache menus; using live menu data", error);
                }
            }
        };
        let storedMenus;
        let storedMenusVersion;
        try {
            storedMenus = browser.localStorage.getItem("webclient_menus");
            storedMenusVersion = browser.localStorage.getItem("webclient_menus_version");
        } catch (error) {
            console.error("Menu storage is unavailable; using live menu data", error);
        }

        let parsedStoredMenus;
        if (storedMenus && storedMenusVersion === session.registry_hash) {
            try {
                parsedStoredMenus = JSON.parse(storedMenus);
                if (!parsedStoredMenus || typeof parsedStoredMenus !== "object" || !parsedStoredMenus.root) {
                    throw new Error("Invalid cached menu data");
                }
            } catch (_) {
                storedMenus = undefined;
                try {
                    clearMenuCache();
                } catch (_) {
                    // A disabled cache is optional; fetch live menus below.
                }
            }
        }
        if (storedMenus && storedMenusVersion === session.registry_hash) {
            fetchMenus().then((res) => {
                if (res) {
                    const fetchedMenus = JSON.stringify(res);
                    if (fetchedMenus !== storedMenus) {
                        saveMenuCache(fetchedMenus);
                        menusData = res;
                        env.bus.trigger("MENUS:APP-CHANGED");
                    }
                }
            });
            menusData = parsedStoredMenus;
        } else {
            menusData = await fetchMenus();
            if (menusData) {
                saveMenuCache(JSON.stringify(menusData));
            }
        }

        function _getMenu(menuId) {
            return menusData[menuId];
        }
        function setCurrentMenu(menu) {
            menu = typeof menu === "number" ? _getMenu(menu) : menu;
            if (menu && menu.appID !== currentAppId) {
                currentAppId = menu.appID;
                try {
                    browser.sessionStorage.setItem("menu_id", currentAppId);
                } catch (error) {
                    if (!["QuotaExceededError", "SecurityError"].includes(error?.name)) {
                        console.error("Could not remember current menu", error);
                    }
                }
                env.bus.trigger("MENUS:APP-CHANGED");
            }
        }

        return {
            getAll() {
                return Object.values(menusData);
            },
            getApps() {
                return this.getMenu("root").children.map((mid) => this.getMenu(mid));
            },
            getMenu: _getMenu,
            getCurrentApp() {
                if (!currentAppId) {
                    return;
                }
                return this.getMenu(currentAppId);
            },
            getMenuAsTree(menuID) {
                const menu = this.getMenu(menuID);
                if (!menu.childrenTree) {
                    menu.childrenTree = menu.children.map((mid) => this.getMenuAsTree(mid));
                }
                return menu;
            },
            async selectMenu(menu) {
                menu = typeof menu === "number" ? this.getMenu(menu) : menu;
                if (!menu.actionID) {
                    return;
                }
                await env.services.action.doAction(menu.actionID, {
                    clearBreadcrumbs: true,
                    onActionReady: () => {
                        setCurrentMenu(menu);
                    },
                });
            },
            setCurrentMenu,
            async reload() {
                if (fetchMenus) {
                    menusData = await fetchMenus(true);
                    env.bus.trigger("MENUS:APP-CHANGED");
                }
            },
        };
    },
};

registry.category("services").add("menu", menuService);
