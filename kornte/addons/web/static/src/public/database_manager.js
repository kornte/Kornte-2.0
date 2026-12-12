document.addEventListener("DOMContentLoaded", () => {
    const qs = (selector, root = document) => root.querySelector(selector);
    const qsa = (selector, root = document) => [...root.querySelectorAll(selector)];
    document.documentElement.dataset.kornteDatabaseManager = "2026.10.08.2";

    // Password visibility controls.
    document.body.addEventListener("click", (event) => {
        const toggle = event.target.closest(".o_little_eye");
        if (!toggle) {
            return;
        }
        const wrapper = toggle.closest(".orb-password-wrap, .input-group");
        const input = wrapper?.querySelector('input[type="password"], input[type="text"]');
        if (!input) {
            return;
        }
        const reveal = input.type === "password";
        input.type = reveal ? "text" : "password";
        toggle.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
        const icon = toggle.querySelector("i");
        icon?.classList.toggle("fa-eye", !reveal);
        icon?.classList.toggle("fa-eye-slash", reveal);
    });

    // Fill and open the requested database operation modal.
    document.body.addEventListener("click", (event) => {
        const action = event.target.closest(".o_database_action");
        if (!action) {
            return;
        }
        event.preventDefault();
        const database = action.dataset.db;
        const target = action.dataset.bsTarget;
        const modalElement = target && qs(target);
        if (!modalElement) {
            return;
        }
        const nameInput = qs("input[name=name]", modalElement);
        if (nameInput) {
            nameInput.value = database;
        }
        const duplicateInput = qs("input[name=new_name]", modalElement);
        if (duplicateInput) {
            duplicateInput.value = `${database}_copy`;
        }
        qsa("[data-selected-db]", modalElement).forEach((element) => {
            element.textContent = database;
        });
        Modal.getOrCreateInstance(modalElement).show();
    });

    // Database filtering.
    const search = qs("#orb-database-search");
    const cards = qsa(".orb-db-card");
    const emptyResult = qs("#orb-empty-result");
    search?.addEventListener("input", () => {
        const query = search.value.trim().toLocaleLowerCase();
        let visible = 0;
        for (const card of cards) {
            const matches = !query || card.dataset.dbName.includes(query);
            card.classList.toggle("is-filtered", !matches);
            visible += Number(matches);
        }
        emptyResult?.classList.toggle("is-visible", visible === 0);
    });

    // Backup format controls whether a filestore can be included.
    const backupFormat = qs("#backup_format");
    const filestore = qs("#filestore_div");
    backupFormat?.addEventListener("change", () => {
        filestore?.classList.toggle("d-none", backupFormat.value !== "zip");
    });

    // Generate a temporary master key with a cryptographically secure source.
    const charset = "abcdefghijkmnpqrstuvwxyz23456789";
    const randomValues = new Uint32Array(12);
    window.crypto.getRandomValues(randomValues);
    const rawPassword = [...randomValues].map((value) => charset[value % charset.length]).join("");
    const password = `${rawPassword.slice(0, 4)}-${rawPassword.slice(4, 8)}-${rawPassword.slice(8)}`;
    qsa(".generated_master_pwd").forEach((element) => {
        element.textContent = password;
    });
    qsa(".generated_master_pwd_input").forEach((input) => {
        input.value = password;
        input.setAttribute("autocomplete", "new-password");
    });

    // Copy the temporary management key, with a fallback for browsers that
    // expose the Clipboard API but deny it because of local security policy.
    const copyText = async (text) => {
        if (navigator.clipboard?.writeText) {
            try {
                await navigator.clipboard.writeText(text);
                return;
            } catch {
                // Continue with the local selection fallback below.
            }
        }
        const helper = document.createElement("textarea");
        helper.value = text;
        helper.setAttribute("readonly", "readonly");
        helper.style.position = "fixed";
        helper.style.left = "-9999px";
        helper.style.opacity = "0";
        document.body.appendChild(helper);
        helper.focus();
        helper.select();
        helper.setSelectionRange(0, helper.value.length);
        let copied = false;
        try {
            copied = document.execCommand("copy");
        } finally {
            helper.remove();
        }
        if (!copied) {
            throw new Error("The browser refused clipboard access");
        }
    };

    document.body.addEventListener("click", async (event) => {
        const button = event.target.closest("[data-copy-master]");
        if (!button) {
            return;
        }
        const original = button.innerHTML;
        button.disabled = true;
        try {
            await copyText(password);
            button.innerHTML = '<i class="fa fa-check"></i> Copied';
        } catch {
            button.innerHTML = '<i class="fa fa-exclamation-circle"></i> Copy failed';
        }
        window.setTimeout(() => {
            button.innerHTML = original;
            button.disabled = false;
        }, 1800);
    });

    // Submission safety, progress feedback and backup status.
    qsa("form").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!form.checkValidity()) {
                return;
            }
            if (form.dataset.confirmDelete && !window.confirm("Permanently delete this database? This action cannot be undone.")) {
                event.preventDefault();
                return;
            }
            const submit = qs('[type="submit"]', form);
            submit?.setAttribute("aria-busy", "true");
            if (submit) {
                submit.dataset.originalLabel = submit.innerHTML;
                submit.innerHTML = '<i class="fa fa-circle-o-notch fa-spin"></i> Working…';
            }

            const modalElement = form.closest(".modal");
            if (modalElement) {
                Modal.getOrCreateInstance(modalElement).hide();
            }
            if (modalElement?.classList.contains("o_database_backup") && !qs(".alert-backup-long")) {
                const host = qs("#orb-notice-host");
                if (host) {
                    const notice = document.createElement("div");
                    notice.className = "orb-notice orb-notice-info alert-backup-long";
                    notice.innerHTML = '<i class="fa fa-download"></i><div><strong>Your backup is being prepared.</strong><br/>Large databases and filestores can take several minutes.</div>';
                    host.appendChild(notice);
                }
            }
        });
    });
});
