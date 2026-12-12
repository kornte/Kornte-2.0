import { session } from "@web/session";

/**
 * This script, served with frontend pages, displays buttons in the top left
 * corner to provide the authenticated user an access to his kornte backend.
 * In the case of the page being viewed in the website_preview client action,
 * it will forward some events to its parent.
 */
document.addEventListener("DOMContentLoaded", () => {
    if (session.is_website_user) {
        return;
    }

    // The corner target is deliberately outside the website header. On touch
    // the first tap opens the menu; on desktop hover/focus reveals the button.
    // The same button is reachable by keyboard even while visually transparent.
    const corner = document.querySelector(".o_kornte_frontend_corner");
    if (corner) {
        const trigger = corner.querySelector(".o_kornte_corner_trigger");
        const menu = corner.querySelector(".o_kornte_frontend_apps_menu");
        const items = () => [...menu.querySelectorAll('[role="menuitem"]')];
        const setOpen = (open, focusIndex = null) => {
            menu.hidden = !open;
            corner.classList.toggle("is-open", open);
            trigger.setAttribute("aria-expanded", String(open));
            if (open && focusIndex !== null) {
                const links = items();
                links[focusIndex < 0 ? links.length - 1 : focusIndex]?.focus();
            }
        };
        trigger.addEventListener("click", (event) => {
            const open = menu.hidden;
            setOpen(open, open && event.detail === 0 ? 0 : null);
        });
        trigger.addEventListener("keydown", (event) => {
            if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                setOpen(true, event.key === "ArrowDown" ? 0 : -1);
            }
        });
        menu.addEventListener("keydown", (event) => {
            const links = items();
            if (!links.length) {
                return;
            }
            const index = links.indexOf(document.activeElement);
            let next = null;
            if (event.key === "ArrowDown") next = (index + 1) % links.length;
            if (event.key === "ArrowUp") next = (index + links.length - 1) % links.length;
            if (event.key === "Home") next = 0;
            if (event.key === "End") next = links.length - 1;
            if (next !== null) {
                event.preventDefault();
                links[next].focus();
            }
        });
        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape" && !menu.hidden) {
                event.preventDefault();
                event.stopPropagation();
                setOpen(false);
                trigger.focus();
            }
        });
        document.addEventListener("pointerdown", (event) => {
            if (!corner.contains(event.target) && !menu.hidden) setOpen(false);
        });
        document.addEventListener("focusin", (event) => {
            if (!corner.contains(event.target) && !menu.hidden) setOpen(false);
        });
    }

    // Match the web client's locale-aware app-switcher ordering without
    // sorting Edit (a command, not an app) into the application list.
    for (const menu of document.querySelectorAll(".o_kornte_frontend_apps_menu")) {
        const apps = [...menu.querySelectorAll(".o_kornte_frontend_app")];
        apps.sort(
            (a, b) =>
                a.textContent.trim().localeCompare(b.textContent.trim(), undefined, {
                    sensitivity: "base",
                    numeric: true,
                }) || Number(a.dataset.menuId) - Number(b.dataset.menuId)
        );
        const separator = menu.querySelector(".o_kornte_frontend_apps_separator");
        for (const app of apps) {
            menu.insertBefore(app, separator);
        }
    }

    // Point each desktop/mobile Edit entry at the current page, including its
    // query and fragment. On translations, use the native language switch
    // before editing the default-language version of the page.
    const editLinks = document.querySelectorAll(".o_kornte_frontend_edit");
    const current = new URL(window.location.href);
    const makeEditorUrl = (path, parameter) => {
        const editor = new URL("/kornte/action-website.website_preview", current.origin);
        editor.searchParams.set("path", path);
        editor.searchParams.set(parameter, "1");
        if (document.documentElement.dataset.websiteId) {
            editor.searchParams.set("website_id", document.documentElement.dataset.websiteId);
        }
        return editor.href;
    };
    for (const link of editLinks) {
        let path = current.pathname + current.search + current.hash;
        if (link.dataset.defaultLanguageEdit === "1") {
            const nextSlash = `${current.pathname}/`.indexOf("/", 1);
            const defaultPath = current.pathname.substring(nextSlash) || "/";
            const languageSwitch = new URL("/website/lang/default", current.origin);
            languageSwitch.searchParams.set("r", defaultPath + current.search + current.hash);
            path = languageSwitch.pathname + languageSwitch.search;
        }
        link.href = makeEditorUrl(path, "enable_editor");
    }

    // A restricted translator may write a child record even if the page's
    // main object is read-only. Use the same check as the native editor before
    // opening translation mode; the server remains authoritative on writes.
    for (const link of document.querySelectorAll(".o_kornte_frontend_translate")) {
        const translation = new URL(current);
        translation.searchParams.set("edit_translations", "1");
        link.href = makeEditorUrl(
            translation.pathname + translation.search + translation.hash,
            "edit_translations"
        );
        if (link.dataset.needsAccessCheck === "1") {
            link.addEventListener("click", async (event) => {
                event.preventDefault();
                event.stopPropagation();
                const records = {};
                const main = document.documentElement.dataset.mainObject?.match(/(.+)\((-?\d+),/);
                if (main) {
                    records[main[1]] = Number(main[2]);
                }
                for (const el of document.querySelectorAll(
                    "[data-res-model][data-res-id]:not([data-res-model='ir.ui.view']), " +
                        "[data-oe-model][data-oe-id]:not([data-oe-model='ir.ui.view'])"
                )) {
                    const model = el.dataset.resModel || el.dataset.oeModel;
                    const id = Number(el.dataset.resId || el.dataset.oeId);
                    if (model && Number.isInteger(id) && id > 0 && !records[model]) {
                        records[model] = id;
                    }
                }
                try {
                    if (!Object.keys(records).length) {
                        throw new Error("No editable record found");
                    }
                    // This file is in the minimal frontend bundle, which does
                    // not contain the full webclient RPC/translation modules.
                    const response = await fetch("/website/check_can_modify_any", {
                        method: "POST",
                        credentials: "same-origin",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            jsonrpc: "2.0",
                            method: "call",
                            id: Date.now(),
                            params: {
                                records: Object.entries(records).map(([res_model, res_id]) => ({
                                    res_model,
                                    res_id,
                                })),
                            },
                        }),
                    });
                    const result = await response.json();
                    if (!response.ok || result.error || result.result !== true) {
                        throw new Error("Translation access check failed");
                    }
                    window.top.location.assign(link.href);
                } catch {
                    window.alert(
                        link.querySelector(".o_kornte_translation_error_message")?.textContent.trim() ||
                            "Unable to start translation. Check your access or connection and try again."
                    );
                }
            });
        }
    }

    if (!window.frameElement) {
        // Auto redirect to frontend if edit/translation mode is requested
        const currentUrl = new URL(window.location.href);
        currentUrl.pathname = `/@${currentUrl.pathname}`;
        if (
            currentUrl.searchParams.get("enable_editor") ||
            currentUrl.searchParams.get("edit_translations")
        ) {
            document.body.innerHTML = "";
            window.location.replace(currentUrl.href);
            return;
        }
        if (editLinks.length) {
            document.addEventListener(
                "keydown",
                (ev) => {
                    if (ev.key === "a" && ev.altKey) {
                        ev.preventDefault();
                        window.location.assign(editLinks[0].href);
                    }
                },
                true
            );
        }
    } else {
        const backendUserDropdownLinkEl = document.getElementById("o_backend_user_dropdown_link");
        if (backendUserDropdownLinkEl) {
            backendUserDropdownLinkEl.classList.add("d-none");
            backendUserDropdownLinkEl.classList.remove("d-flex");
        }
        // Multiple reasons to do this:
        // - It seems like DOMContentLoaded doesn't always trigger when
        //   listened from the parent window
        // - Having an event that's fire only when the page is from Kornte avoids
        //   weird behaviours. (e.g. if we want to clear out the iframe, it might
        //   fire an DOMContentLoaded on a non kornte page)
        window.frameElement.dispatchEvent(new CustomEvent("KornteFrameContentLoaded"));
    }
});
