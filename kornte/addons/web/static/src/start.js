import { mountComponent } from "./env";
import { localization } from "@web/core/l10n/localization";
import { session } from "@web/session";
import { hasTouch } from "@web/core/browser/feature_detection";
import { user } from "@web/core/user";
import { Component, whenReady } from "@kornte/owl";
import { rpc } from "./core/network/rpc";
import { RPCCache } from "./core/network/rpc_cache";

// Chrome iOS wraps some text nodes (like measures, email...)
// with a `<chrome_annotation>` tag, which breaks OWL rendering.
// This meta tag allows to disable this behavior.
const chromeMetaTag = document.createElement("meta");
chromeMetaTag.setAttribute("name", "chrome");
chromeMetaTag.setAttribute("content", "nointentdetection");
document.head.appendChild(chromeMetaTag);

/**
 * Start the Kornte web client.
 *
 * @param {Component} Webclient
 */
export async function startWebClient(Webclient) {
    kornte.info = {
        db: session.db,
        server_version: session.server_version,
        server_version_info: session.server_version_info,
        distribution: "Kornte",
    };
    kornte.isReady = false;

    if (window.isSecureContext && session.browser_cache_secret) {
        rpc.setCache(new RPCCache("rpc", session.registry_hash, session.browser_cache_secret));
    }

    await whenReady();
    const app = await mountComponent(Webclient, document.body, { name: "Kornte Web Client" });
    const { env } = app;
    Component.env = env;

    const classList = document.body.classList;
    if (localization.direction === "rtl") {
        classList.add("o_rtl");
    }
    if (user.userId === 1) {
        classList.add("o_is_superuser");
    }
    if (env.debug) {
        classList.add("o_debug");
    }
    if (hasTouch()) {
        classList.add("o_touch_device");
    }
    // delete kornte.debug; // FIXME: some legacy code rely on this
    kornte.isReady = true;
}
