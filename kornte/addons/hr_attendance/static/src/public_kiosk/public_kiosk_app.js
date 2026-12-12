import { App, whenReady, Component, useState, onMounted, onWillUnmount } from "@kornte/owl";
import { CardLayout } from "@hr_attendance/components/card_layout/card_layout";
import { KioskManualSelection } from "@hr_attendance/components/manual_selection/manual_selection";
import { KioskPersonVerification } from "@hr_attendance/components/person_verification/person_verification";
import { makeEnv, startServices } from "@web/env";
import { getTemplate } from "@web/core/templates";
import { _t, appTranslateFn } from "@web/core/l10n/translation";
import { MainComponentsContainer } from "@web/core/main_components_container";
import { rpc } from "@web/core/network/rpc";
import { useService, useBus } from "@web/core/utils/hooks";
import { url } from "@web/core/utils/urls";
import { KioskGreetings } from "@hr_attendance/components/greetings/greetings";
import { KioskPinCode } from "@hr_attendance/components/pin_code/pin_code";
import { KioskBarcodeScanner } from "@hr_attendance/components/kiosk_barcode/kiosk_barcode";
import { browser } from "@web/core/browser/browser";
import { NewEmployeeDialog } from "@hr_attendance/components/new_employee_dialog/new_employee_dialog";
import { session } from "@web/session";

function makeIdempotencyKey() {
    if (window.crypto && window.crypto.randomUUID) {
        return window.crypto.randomUUID();
    }
    return `kr-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function playAudio(fnName) {
    try {
        const helper = window.KornteAttendanceAudio;
        if (helper && typeof helper[fnName] === "function") {
            helper[fnName]();
        }
    } catch (_err) {
        // non-blocking audio feedback
    }
}

class kioskAttendanceApp extends Component {
    static template = "hr_attendance.public_kiosk_app";
    static props = {
        token: { type: String },
        companyId: { type: Number },
        companyName: { type: String },
        departments: { type: Array },
        kioskMode: { type: String },
        initialScreen: { type: String, optional: true },
        barcodeSource: { type: String },
        fromTrialMode: { type: Boolean },
        deviceTrackingEnabled: { type: Boolean },
        usePin: { type: Boolean, optional: true },
        kioskDelay: { type: Number, optional: true },
        hasUltraAttendance: { type: Boolean, optional: true },
        devices: { type: Array, optional: true },
        workModes: { type: Array, optional: true },
        summary: { type: Object, optional: true },
        lang: { type: String },
    };
    static components = {
        KioskBarcodeScanner,
        CardLayout,
        KioskManualSelection,
        KioskPersonVerification,
        KioskGreetings,
        KioskPinCode,
        MainComponentsContainer,
    };

    setup() {
        this.dialogService = useService("dialog");
        this.barcode = useService("barcode");
        this.notification = useService("notification");
        this.ui = useService("ui");
        this.companyImageUrl = url("/web/binary/company_logo", {
            company: this.props.companyId,
        });

        let initialDisplay = "settings";
        let initialScanMode = "rfid";
        if (this.props.initialScreen === "rfid") {
            initialDisplay = "main";
            initialScanMode = "rfid";
        } else if (this.props.initialScreen === "barcode") {
            initialDisplay = "main";
            initialScanMode = "barcode";
        } else if (this.props.initialScreen === "manual") {
            initialDisplay = "manual";
        } else if (this.props.initialScreen === "settings") {
            initialDisplay = "settings";
        } else if (this.props.kioskMode === "settings" || this.props.fromTrialMode) {
            initialDisplay = "settings";
        } else if (this.props.kioskMode === "manual") {
            initialDisplay = "manual";
        } else if (this.props.kioskMode === "barcode") {
            initialDisplay = "main";
            initialScanMode = "barcode";
        } else {
            initialDisplay = "main";
            initialScanMode = "rfid";
        }

        this.manualKioskMode = this.props.kioskMode === "manual";
        this.lockScanner = false;
        this._currentConfirmKey = null;

        this.state = useState({
            active_display: initialDisplay,
            kioskMode: this.props.kioskMode,
            scanMode: initialScanMode, // rfid | barcode
            searchQuery: "",
            departments: [...(this.props.departments || [])],
            summary: { ...(this.props.summary || { total_employees: 0, on_site_count: 0, on_break_count: 0, checked_out_count: 0 }) },
            devices: [...(this.props.devices || [])],
            selectedDeviceId: false,
            isScanningBusy: false,
            scanLastError: "",
            refreshTick: 0,
            audioMuted: Boolean(window.KornteAttendanceAudio && window.KornteAttendanceAudio.isMuted()),
            isFullscreen: Boolean(document.fullscreenElement),
            // Person Verification (Screen 4) reactive state
            verify: {
                phase: "pending", // pending | confirmed | error
                method: "rfid", // rfid | barcode | manual
                returnDisplay: initialDisplay,
                employeeData: null,
                recordedAction: "",
                recordedAt: "",
                closedOpenBreak: false,
                errorCode: "",
                errorMessage: "",
                scannedCode: "",
                isSubmitting: false,
            },
        });

        // Always listen for RFID/barcode keyboard-wedge scan events across scanner screens
        useBus(this.barcode.bus, "barcode_scanned", (ev) => this.onBarcodeScanned(ev.detail.barcode));

        this._onFsChange = () => {
            this.state.isFullscreen = Boolean(document.fullscreenElement);
        };
        onMounted(() => {
            document.addEventListener("fullscreenchange", this._onFsChange);
            this._statusPoll = setInterval(() => this.refreshStatus(true), 60000);
        });
        onWillUnmount(() => {
            document.removeEventListener("fullscreenchange", this._onFsChange);
            if (this._statusPoll) {
                clearInterval(this._statusPoll);
            }
        });

        luxon.Settings.defaultLocale = this.props.lang;
    }

    get showHeaderBack() {
        return this.state.active_display === "settings" || this.state.active_display === "verify" || (this.state.active_display === "manual" && (!this.manualKioskMode || this.props.fromTrialMode));
    }

    get showHeaderSearch() {
        return this.state.active_display === "manual";
    }

    switchDisplay(screen) {
        const displays = ["main", "manual", "verify", "settings", "greet", "pin"];
        this.state.active_display = displays.includes(screen) ? screen : "main";
        if (screen !== "manual") {
            this.state.searchQuery = "";
        }
        if (screen === "main") {
            this.state.scanLastError = "";
        }
    }

    onHeaderSelectMode(action) {
        this.state.scanLastError = "";
        if (action === "manual") {
            this.state.searchQuery = "";
            this.state.active_display = "manual";
            this.state.refreshTick += 1;
        } else if (action === "barcode") {
            this.state.scanMode = "barcode";
            this.state.kioskMode = "barcode";
            this.state.active_display = "main";
        } else if (action === "rfid") {
            this.state.scanMode = "rfid";
            this.state.kioskMode = "barcode_manual";
            this.state.active_display = "main";
        } else if (action === "settings") {
            this.state.active_display = "settings";
            this.refreshStatus(true);
        }
    }

    async setSetting(mode, preferredScanMode = null) {
        try {
            await rpc("/hr_attendance/set_settings", {
                token: this.props.token,
                mode: mode,
            });
        } catch (_err) {
            // Non-manager/public tablet operator may still switch the active capture screen seamlessly
        }
        this.state.kioskMode = mode;
        this.state.scanLastError = "";
        if (mode === "manual") {
            this.manualKioskMode = false;
            this.state.active_display = "manual";
            this.state.refreshTick += 1;
        } else {
            this.manualKioskMode = false;
            this.state.scanMode = preferredScanMode || (mode === "barcode" ? "barcode" : "rfid");
            this.state.active_display = "main";
        }
    }

    newSetUp() {
        this.dialogService.add(NewEmployeeDialog, { token: this.props.token });
    }

    async refreshStatus(silent = false) {
        try {
            const res = await rpc("/hr_attendance/kiosk_status", { token: this.props.token });
            if (res && res.status === "ok") {
                this.state.departments = res.departments || this.state.departments;
                this.state.summary = res.summary || this.state.summary;
                this.state.devices = res.devices || [];
                if (this.state.active_display === "manual") {
                    this.state.refreshTick += 1;
                }
                if (!silent) {
                    this.notification.add(_t("Live terminal status refreshed."), { type: "success" });
                }
            }
        } catch (_err) {
            if (!silent) {
                this.notification.add(_t("Unable to reach server. Please check network connection."), { type: "danger" });
            }
        }
    }

    onDirectoryMetaUpdated({ departments, summary }) {
        if (Array.isArray(departments)) {
            if (JSON.stringify(this.state.departments) !== JSON.stringify(departments)) {
                this.state.departments = departments;
            }
        }
        if (summary) {
            if (JSON.stringify(this.state.summary) !== JSON.stringify(summary)) {
                this.state.summary = summary;
            }
        }
    }

    onSearchInput(value) {
        this.state.searchQuery = value;
    }

    onClearSearch() {
        this.state.searchQuery = "";
    }

    onToggleAudio() {
        if (window.KornteAttendanceAudio) {
            this.state.audioMuted = window.KornteAttendanceAudio.toggleMute();
        } else {
            this.state.audioMuted = !this.state.audioMuted;
        }
    }

    async onToggleFullscreen() {
        try {
            if (!document.fullscreenElement) {
                await document.documentElement.requestFullscreen();
            } else {
                await document.exitFullscreen();
            }
        } catch (_err) {
            // browser blocked fullscreen gesture
        }
    }

    onSelectDevice(deviceId) {
        this.state.selectedDeviceId = deviceId || false;
    }

    displayNotification(text, type = "danger") {
        this.notification.add(text, { type });
    }

    async makeRpcWithGeolocation(route, params) {
        if (!this.props.deviceTrackingEnabled || !navigator.geolocation) {
            return rpc(route, { ...params });
        }
        return new Promise((resolve, reject) => {
            let settled = false;
            const fallbackTimer = setTimeout(() => {
                if (!settled) {
                    settled = true;
                    rpc(route, { ...params }).then(resolve, reject);
                }
            }, 3500);
            navigator.geolocation.getCurrentPosition(
                ({ coords: { latitude, longitude } }) => {
                    if (settled) return;
                    settled = true;
                    clearTimeout(fallbackTimer);
                    rpc(route, { ...params, latitude, longitude }).then(resolve, reject);
                },
                () => {
                    if (settled) return;
                    settled = true;
                    clearTimeout(fallbackTimer);
                    rpc(route, { ...params }).then(resolve, reject);
                },
                { enableHighAccuracy: true, timeout: 3000 }
            );
        });
    }

    /**
     * Step 1 (Manual Select): Identify employee and open Screen 4 (Person Verification)
     * WITHOUT automatically recording attendance.
     */
    async kioskConfirm(employeeId) {
        this._currentConfirmKey = makeIdempotencyKey();
        this.state.isScanningBusy = true;
        try {
            const res = await rpc("/hr_attendance/identify_employee", {
                token: this.props.token,
                employee_id: employeeId,
                method: "manual",
            });
            if (res && res.status === "ok" && res.employee) {
                this.employeeData = res.employee;
                Object.assign(this.state.verify, {
                    phase: "pending",
                    method: "manual",
                    returnDisplay: "manual",
                    employeeData: res.employee,
                    recordedAction: "",
                    recordedAt: "",
                    closedOpenBreak: false,
                    errorCode: "",
                    errorMessage: "",
                    scannedCode: "",
                    isSubmitting: false,
                });
                this.switchDisplay("verify");
            } else {
                playAudio("playError");
                Object.assign(this.state.verify, {
                    phase: "error",
                    method: "manual",
                    returnDisplay: "manual",
                    employeeData: (res && res.employee) || null,
                    errorCode: (res && res.error_code) || "not_found",
                    errorMessage: (res && res.message) || _t("Could not find employee record."),
                    scannedCode: "",
                    isSubmitting: false,
                });
                this.switchDisplay("verify");
            }
        } catch (_err) {
            playAudio("playError");
            this.displayNotification(_t("Network or server error while loading employee details."));
        } finally {
            this.state.isScanningBusy = false;
        }
    }

    /**
     * Step 1 (RFID / Barcode Scan): Identify employee and transition directly to Screen 4
     * (Person Verification), skipping Employee Selection. Does NOT auto-record attendance.
     */
    async onBarcodeScanned(barcode) {
        if (this.lockScanner || this.state.active_display !== "main") {
            return;
        }
        const cleaned = (barcode || "").trim();
        this.lockScanner = true;
        this.state.isScanningBusy = true;
        this.state.scanLastError = "";
        this._currentConfirmKey = makeIdempotencyKey();
        const method = this.state.scanMode === "barcode" ? "barcode" : "rfid";

        try {
            const res = await rpc("/hr_attendance/identify_employee", {
                token: this.props.token,
                identifier: cleaned,
                method,
            });
            if (res && res.status === "ok" && res.employee) {
                playAudio("playScan");
                this.employeeData = res.employee;
                Object.assign(this.state.verify, {
                    phase: "pending",
                    method,
                    returnDisplay: "main",
                    employeeData: res.employee,
                    recordedAction: "",
                    recordedAt: "",
                    closedOpenBreak: false,
                    errorCode: "",
                    errorMessage: "",
                    scannedCode: cleaned,
                    isSubmitting: false,
                });
                this.switchDisplay("verify");
            } else {
                playAudio("playError");
                const errMsg = (res && res.message) || _t("No employee matches badge '%(code)s'.", { code: cleaned });
                Object.assign(this.state.verify, {
                    phase: "error",
                    method,
                    returnDisplay: "main",
                    employeeData: (res && res.employee) || null,
                    errorCode: (res && res.error_code) || "not_found",
                    errorMessage: errMsg,
                    scannedCode: cleaned,
                    isSubmitting: false,
                });
                this.switchDisplay("verify");
            }
        } catch (error) {
            playAudio("playError");
            const msg = (error && error.data && error.data.message) || _t("Network or server error while verifying badge. Please try again.");
            this.state.scanLastError = msg;
            Object.assign(this.state.verify, {
                phase: "error",
                method,
                returnDisplay: "main",
                employeeData: null,
                errorCode: "network_error",
                errorMessage: msg,
                scannedCode: cleaned,
                isSubmitting: false,
            });
            this.switchDisplay("verify");
        } finally {
            this.lockScanner = false;
            this.state.isScanningBusy = false;
        }
    }

    /**
     * Step 2 (Explicit Confirmation): Record Check In or Check Out via backend with
     * anti-duplicate protection, idempotency key, PIN validation, and ultra_attendance sync.
     */
    async onConfirmVerification({ employeeId, expectedAction, pinCode, workMode }) {
        if (this.state.verify.isSubmitting) {
            return;
        }
        this.state.verify.isSubmitting = true;
        const idemKey = this._currentConfirmKey || makeIdempotencyKey();
        this._currentConfirmKey = idemKey;

        try {
            const res = await this.makeRpcWithGeolocation("/hr_attendance/kiosk_confirm_attendance", {
                token: this.props.token,
                employee_id: employeeId,
                expected_action: expectedAction,
                pin_code: pinCode,
                method: this.state.verify.method,
                work_mode: workMode || "office",
                device_id: this.state.selectedDeviceId || false,
                idempotency_key: idemKey,
            });
            if (res && res.status === "ok" && res.employee) {
                this.employeeData = res.employee;
                if (res.summary) {
                    this.state.summary = res.summary;
                }
                playAudio(res.recorded_action === "check_out" ? "playCheckOut" : "playCheckIn");
                Object.assign(this.state.verify, {
                    phase: "confirmed",
                    employeeData: res.employee,
                    recordedAction: res.recorded_action,
                    recordedAt: res.recorded_at || "",
                    closedOpenBreak: Boolean(res.closed_open_break),
                    errorCode: "",
                    errorMessage: "",
                });
                this.state.refreshTick += 1;
                // Generate fresh key so a deliberate subsequent action is never rejected as replay
                this._currentConfirmKey = makeIdempotencyKey();
            } else {
                playAudio("playError");
                const code = (res && res.error_code) || "error";
                Object.assign(this.state.verify, {
                    phase: "error",
                    employeeData: (res && res.employee) || this.state.verify.employeeData,
                    errorCode: code,
                    errorMessage: (res && res.message) || _t("Could not record attendance. Please try again."),
                });
            }
        } catch (error) {
            playAudio("playError");
            Object.assign(this.state.verify, {
                phase: "error",
                errorCode: "network_error",
                errorMessage: (error && error.data && error.data.message) || _t("Connection failed while recording attendance. Please check your network and retry."),
            });
        } finally {
            this.state.verify.isSubmitting = false;
        }
    }

    /**
     * Step 2b (Break Start / End): Real ultra.attendance.break tracking synced with kiosk.
     */
    async onToggleBreak({ employeeId, action, breakType, pinCode }) {
        if (this.state.verify.isSubmitting) {
            return;
        }
        this.state.verify.isSubmitting = true;
        try {
            const res = await rpc("/hr_attendance/kiosk_toggle_break", {
                token: this.props.token,
                employee_id: employeeId,
                action,
                break_type: breakType || "rest",
                pin_code: pinCode,
            });
            if (res && res.status === "ok" && res.employee) {
                this.employeeData = res.employee;
                if (res.summary) {
                    this.state.summary = res.summary;
                }
                playAudio("playBreak");
                Object.assign(this.state.verify, {
                    phase: "confirmed",
                    employeeData: res.employee,
                    recordedAction: res.recorded_action,
                    recordedAt: res.recorded_at || "",
                    closedOpenBreak: false,
                    errorCode: "",
                    errorMessage: "",
                });
                this.state.refreshTick += 1;
            } else {
                playAudio("playError");
                Object.assign(this.state.verify, {
                    phase: "error",
                    employeeData: (res && res.employee) || this.state.verify.employeeData,
                    errorCode: (res && res.error_code) || "error",
                    errorMessage: (res && res.message) || _t("Unable to update break status."),
                });
            }
        } catch (_err) {
            playAudio("playError");
            Object.assign(this.state.verify, {
                phase: "error",
                errorCode: "network_error",
                errorMessage: _t("Connection failed while updating break status."),
            });
        } finally {
            this.state.verify.isSubmitting = false;
        }
    }

    onRetryVerification() {
        this._currentConfirmKey = makeIdempotencyKey();
        if (this.state.verify.employeeData && this.state.verify.employeeData.active) {
            this.state.verify.phase = "pending";
            this.state.verify.errorCode = "";
            this.state.verify.errorMessage = "";
        } else {
            this.onCancelVerification();
        }
    }

    onCancelVerification() {
        const target = this.state.verify.returnDisplay === "manual" ? "manual" : "main";
        this.state.scanLastError = "";
        this.switchDisplay(target);
        if (target === "manual") {
            this.state.refreshTick += 1;
        }
    }

    onContinueAfterConfirm() {
        const target = this.state.verify.returnDisplay === "manual" ? "manual" : "main";
        this.state.scanLastError = "";
        this.switchDisplay(target);
        if (target === "manual") {
            this.state.refreshTick += 1;
        }
    }

    // Legacy method preserved for compatibility if anything invokes KioskPinCode directly
    async onManualSelection(employeeId, enteredPin) {
        const result = await this.makeRpcWithGeolocation("/hr_attendance/manual_selection", {
            token: this.props.token,
            employee_id: employeeId,
            pin_code: enteredPin,
        });
        if (result && result.attendance) {
            this.employeeData = result;
            this.switchDisplay("greet");
        } else if (enteredPin) {
            this.displayNotification(_t("Wrong Pin"));
        }
    }

    kioskReturn() {
        if (this.state.active_display === "verify") {
            this.onCancelVerification();
        } else if (this.state.active_display === "settings") {
            if (window.history.length > 1) {
                history.back();
            } else {
                this.switchDisplay("main");
            }
        } else if (this.state.active_display === "manual") {
            this.switchDisplay("settings");
        } else if (this.state.active_display === "main") {
            this.switchDisplay("settings");
        } else {
            this.switchDisplay("main");
        }
    }
}

export async function createPublicKioskAttendance(document, kiosk_backend_info) {
    await whenReady();
    const env = makeEnv();
    await startServices(env);
    session.server_version_info = kiosk_backend_info.server_version_info;
    const app = new App(kioskAttendanceApp, {
        getTemplate,
        env: env,
        props: {
            token: kiosk_backend_info.token,
            companyId: kiosk_backend_info.company_id,
            companyName: kiosk_backend_info.company_name,
            departments: kiosk_backend_info.departments || [],
            kioskMode: kiosk_backend_info.kiosk_mode,
            initialScreen: kiosk_backend_info.initial_screen || "",
            barcodeSource: kiosk_backend_info.barcode_source,
            fromTrialMode: Boolean(kiosk_backend_info.from_trial_mode),
            deviceTrackingEnabled: Boolean(kiosk_backend_info.device_tracking_enabled),
            usePin: Boolean(kiosk_backend_info.use_pin),
            kioskDelay: kiosk_backend_info.kiosk_delay || 10000,
            hasUltraAttendance: Boolean(kiosk_backend_info.has_ultra_attendance),
            devices: kiosk_backend_info.devices || [],
            workModes: kiosk_backend_info.work_modes || [],
            summary: kiosk_backend_info.summary || {},
            lang: kiosk_backend_info.lang,
        },
        dev: env.debug,
        translateFn: appTranslateFn,
        translatableAttributes: ["data-tooltip"],
    });
    return app.mount(document.body);
}

export default { kioskAttendanceApp, createPublicKioskAttendance };
