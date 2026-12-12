/** Follow the operating system when nobody has chosen a colour scheme yet.
 *
 *  Kornte ERP answers "light" whatever the browser says, so the dark bundle is never
 *  requested. This bootstrap writes the `color_scheme` cookie that `ir.http.color_scheme()`
 *  reads (see models/ir_http.py) once, then reloads the page so the server renders the dark
 *  bundle. A cookie already set by the user always wins.
 */
(function () {
    "use strict";
    const RELOAD_FLAG = "kornte_dark_boot";
    if (/color_scheme=(light|dark)/.test(document.cookie)) {
        return;
    }
    if (!window.matchMedia("(prefers-color-scheme: dark)").matches) {
        return;
    }
    try {
        if (window.sessionStorage.getItem(RELOAD_FLAG)) {
            return;
        }
        window.sessionStorage.setItem(RELOAD_FLAG, "1");
    } catch (error) {
        return;
    }
    document.cookie = "color_scheme=dark; path=/; max-age=31536000; SameSite=Lax";
    window.location.reload();
})();
