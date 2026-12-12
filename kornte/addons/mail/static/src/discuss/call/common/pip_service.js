import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { reactive } from "@kornte/owl";
import { Meeting } from "./meeting";

export const callPipService = {
    dependencies: ["mail.popout", "notification"],

    /**
     * @param {import("@web/env").KornteEnv} env
     * @param {import("services").ServiceFactories} services
     */
    start(env, services) {
        const popout = services["mail.popout"].createManager(Symbol("discuss.native.pip"));
        const notification = services.notification;
        let pipWindow = null;
        let opening = false;
        let requestGeneration = 0;
        const state = reactive({ active: false });

        function markClosed(closedWindow) {
            // The old window's polling callback may arrive during a new request.
            if (opening && !closedWindow) {
                return;
            }
            // A delayed close notification for an older window must not close a newer one.
            if (closedWindow && pipWindow !== closedWindow) {
                return;
            }
            if (pipWindow && !pipWindow.closed && !closedWindow) {
                return;
            }
            pipWindow = null;
            state.active = false;
        }

        popout.addHooks(
            () => {},
            () => markClosed()
        );

        function closePip() {
            // Invalidate a browser permission/popup request which is still in flight.
            requestGeneration++;
            const previousWindow = pipWindow;
            pipWindow = null;
            state.active = false;
            previousWindow?.close();
        }

        /**
         * @param {Object} [param0] native pip options
         * @param {Component} [param0.context]
         */
        async function openPip({ context } = {}) {
            const rtc = env.services["discuss.rtc"];
            if (!rtc?.channel || opening || state.active) {
                return;
            }
            const channel = rtc.channel;
            const generation = ++requestGeneration;
            opening = true;
            // Keep the existing transition ordering: the main call view is hidden while
            // the external meeting view is mounted. Roll back on every failure below.
            state.active = true;
            let externalWindow;
            try {
                const isShadowRoot =
                    typeof ShadowRoot !== "undefined" &&
                    context?.root?.el?.getRootNode() instanceof ShadowRoot;
                externalWindow = await popout.pip(Meeting, {
                    props: { isPip: true },
                    options: { useAlternativeAssets: isShadowRoot },
                });
                const sameChannel = rtc.channel?.eq
                    ? rtc.channel.eq(channel)
                    : rtc.channel === channel;
                if (generation !== requestGeneration || !sameChannel) {
                    externalWindow?.close();
                    if (generation === requestGeneration) {
                        state.active = false;
                    }
                    return;
                }
                if (!externalWindow || externalWindow.closed) {
                    throw new Error("The call window was blocked or closed");
                }
                pipWindow = externalWindow;
                externalWindow.addEventListener("keydown", (ev) => rtc.onKeyDown(ev));
                externalWindow.addEventListener("keyup", (ev) => rtc.onKeyUp(ev));
                externalWindow.addEventListener("pagehide", () => markClosed(externalWindow), {
                    once: true,
                });
                externalWindow.document.body.style.backgroundColor = "black";
                externalWindow.document.body.style.overflow = "hidden";
                externalWindow.document.body.style.display = "block";
            } catch (_error) {
                if (generation !== requestGeneration) {
                    externalWindow?.close();
                    return;
                }
                externalWindow?.close();
                pipWindow = null;
                state.active = false;
                notification.add(
                    _t("Could not open the call window. Allow pop-ups or try again from the call tab."),
                    { type: "warning" }
                );
            } finally {
                opening = false;
            }
        }
        return reactive({
            get isNativePipAvailable() {
                return Boolean(window.documentPictureInPicture);
            },
            get pipWindow() {
                return pipWindow;
            },
            state,
            closePip,
            openPip,
        });
    },
};

registry.category("services").add("discuss.pip_service", callPipService);
