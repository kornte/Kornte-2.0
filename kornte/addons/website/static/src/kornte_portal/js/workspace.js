/** @kornte-module **/

const COLLAPSE_KEY = "user_portal.sidebar_collapsed";
const DESKTOP_BREAKPOINT = 1000;

function initPartnerWorkspace() {
    const shells = document.querySelectorAll("[data-pw-shell]");
    // A legacy portal addon may still wrap the same response in its own
    // shell. Keep the consolidated Kornte Portal shell as the single
    // navigation owner so users never see two sidebars.
    shells.forEach((item, index) => {
        if (index > 0) item.remove();
    });
    const shell = shells[0];
    if (!shell) return;

    const collapseButton = shell.querySelector("[data-pw-toggle='collapse']");

    const syncCollapseButton = () => {
        if (!collapseButton) return;
        const collapsed = shell.classList.contains("pw-sidebar-collapsed");
        collapseButton.setAttribute("aria-expanded", String(!collapsed));
        collapseButton.setAttribute("aria-label", collapsed ? "Expand navigation" : "Collapse navigation");
        collapseButton.setAttribute("title", collapsed ? "Expand navigation" : "Collapse navigation");
        const icon = collapseButton.querySelector("i");
        if (icon) {
            icon.className = collapsed ? "fa fa-angle-double-right" : "fa fa-angle-double-left";
        }
    };

    const applySavedState = () => {
        if (window.innerWidth <= DESKTOP_BREAKPOINT) {
            shell.classList.remove("pw-sidebar-collapsed");
        } else {
            let savedCollapsed = false;
            try {
                savedCollapsed = window.localStorage.getItem(COLLAPSE_KEY) === "1";
            } catch (_) {
                // Persisted sidebar state is optional in private or restricted browsers.
            }
            shell.classList.toggle("pw-sidebar-collapsed", savedCollapsed);
        }
        syncCollapseButton();
    };

    shell.querySelectorAll("[data-pw-toggle='sidebar']").forEach((button) => {
        button.addEventListener("click", () => shell.classList.toggle("pw-sidebar-open"));
    });

    // Keep navigation focused on the current task.  Account settings remain
    // independent, while opening one workflow group closes the others.
    shell.querySelectorAll(".pw-nav-workflow").forEach((section) => {
        section.addEventListener("toggle", () => {
            if (!section.open) return;
            shell.querySelectorAll(".pw-nav-workflow").forEach((other) => {
                if (other !== section) other.removeAttribute("open");
            });
        });
    });

    collapseButton?.addEventListener("click", () => {
        if (window.innerWidth <= DESKTOP_BREAKPOINT) return;
        const collapsed = shell.classList.toggle("pw-sidebar-collapsed");
        try {
            window.localStorage.setItem(COLLAPSE_KEY, collapsed ? "1" : "0");
        } catch {
            // the sidebar still collapses; only the memory of it is lost
        }
        syncCollapseButton();
    });

    window.addEventListener("resize", applySavedState, { passive: true });
    applySavedState();
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initPartnerWorkspace, { once: true });
} else {
    initPartnerWorkspace();
}

// Permission-aware topbar profile menu.
document.addEventListener("click", (event) => {
    const trigger = event.target.closest('[data-pw-toggle="profile-menu"]');
    const menus = document.querySelectorAll('[data-pw-profile-menu="1"]');
    if (trigger) {
        const menu = trigger.closest('[data-pw-profile-menu="1"]');
        const open = !menu.classList.contains("is-open");
        menus.forEach((item) => {
            item.classList.remove("is-open");
            const button = item.querySelector('[data-pw-toggle="profile-menu"]');
            if (button) button.setAttribute("aria-expanded", "false");
        });
        if (open) {
            menu.classList.add("is-open");
            trigger.setAttribute("aria-expanded", "true");
        }
        return;
    }
    if (!event.target.closest('[data-pw-profile-menu="1"]')) {
        menus.forEach((menu) => {
            menu.classList.remove("is-open");
            const button = menu.querySelector('[data-pw-toggle="profile-menu"]');
            if (button) button.setAttribute("aria-expanded", "false");
        });
    }
});

document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    document.querySelectorAll('[data-pw-profile-menu="1"].is-open').forEach((menu) => {
        menu.classList.remove("is-open");
        const button = menu.querySelector('[data-pw-toggle="profile-menu"]');
        if (button) {
            button.setAttribute("aria-expanded", "false");
            button.focus();
        }
    });
});

// Full-screen workspace toggle. Uses the browser API with a fixed-shell fallback.
document.addEventListener("click", async (event) => {
    const button = event.target.closest('[data-pw-toggle="fullscreen"]');
    if (!button) return;
    const shell = button.closest("[data-pw-shell]");
    if (!shell) return;

    const sync = (active) => {
        shell.classList.toggle("pw-fullscreen-fallback", active && !document.fullscreenElement);
        button.setAttribute("aria-label", active ? "Exit full screen" : "Enter full screen");
        button.setAttribute("title", active ? "Exit full screen" : "Enter full screen");
        const icon = button.querySelector("i");
        if (icon) icon.className = active ? "fa fa-compress" : "fa fa-expand";
    };

    try {
        if (document.fullscreenElement) {
            await document.exitFullscreen();
            sync(false);
        } else if (shell.requestFullscreen) {
            await shell.requestFullscreen();
            sync(true);
        } else {
            sync(!shell.classList.contains("pw-fullscreen-fallback"));
        }
    } catch (_error) {
        sync(!shell.classList.contains("pw-fullscreen-fallback"));
    }
});

document.addEventListener("fullscreenchange", () => {
    document.querySelectorAll('[data-pw-toggle="fullscreen"]').forEach((button) => {
        const shell = button.closest("[data-pw-shell]");
        const active = document.fullscreenElement === shell;
        shell?.classList.remove("pw-fullscreen-fallback");
        button.setAttribute("aria-label", active ? "Exit full screen" : "Enter full screen");
        button.setAttribute("title", active ? "Exit full screen" : "Enter full screen");
        const icon = button.querySelector("i");
        if (icon) icon.className = active ? "fa fa-compress" : "fa fa-expand";
    });
});


// Drawn profile signature pad. Stored as a PNG data URL in the profile form.
document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll('[data-pw-signature-pad="1"]').forEach((pad) => {
        const canvas = pad.querySelector("canvas");
        const hidden = pad.querySelector('input[name="drawn_signature"]');
        const clear = pad.querySelector('[data-signature-clear="1"]');
        if (!canvas || !hidden) return;
        const ctx = canvas.getContext("2d");
        ctx.lineWidth = 3; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.strokeStyle = "#102d4f";
        let drawing = false; let hasInk = false;
        const point = (event) => { const r = canvas.getBoundingClientRect(); const p = event.touches ? event.touches[0] : event; return {x:(p.clientX-r.left)*(canvas.width/r.width), y:(p.clientY-r.top)*(canvas.height/r.height)}; };
        const start = (event) => { event.preventDefault(); drawing = true; const p = point(event); ctx.beginPath(); ctx.moveTo(p.x,p.y); };
        const move = (event) => { if (!drawing) return; event.preventDefault(); const p=point(event); ctx.lineTo(p.x,p.y); ctx.stroke(); hasInk=true; hidden.value=canvas.toDataURL("image/png"); };
        const stop = () => { drawing=false; if (hasInk) hidden.value=canvas.toDataURL("image/png"); };
        canvas.addEventListener("mousedown", start); canvas.addEventListener("mousemove", move); window.addEventListener("mouseup", stop);
        canvas.addEventListener("touchstart", start, {passive:false}); canvas.addEventListener("touchmove", move, {passive:false}); canvas.addEventListener("touchend", stop);
        if (clear) clear.addEventListener("click", () => { ctx.clearRect(0,0,canvas.width,canvas.height); hidden.value=""; hasInk=false; });
    });
});
