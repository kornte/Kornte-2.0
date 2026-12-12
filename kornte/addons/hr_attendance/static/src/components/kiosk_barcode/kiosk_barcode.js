import { useState, useRef, onMounted, onWillUnmount } from "@kornte/owl";
import { BarcodeScanner } from "@barcodes/components/barcode_scanner";
import { scanBarcode } from "@web/core/barcode/barcode_dialog";
import { isDisplayStandalone } from "@web/core/browser/feature_detection";

export class KioskBarcodeScanner extends BarcodeScanner {
    static props = {
        ...BarcodeScanner.props,
        barcodeSource: { type: String, optional: true },
        token: { type: String },
        kioskMode: { type: String },
        scanMode: { type: String, optional: true },
        fromTrialMode: { type: Boolean, optional: true },
        devices: { type: Array, optional: true },
        selectedDeviceId: { type: [Number, Boolean], optional: true },
        onSelectDevice: { type: Function, optional: true },
        onIdentifyManually: { type: Function, optional: true },
        onNavigateHome: { type: Function, optional: true },
        onOpenSetup: { type: Function, optional: true },
        isScanningBusy: { type: Boolean, optional: true },
        lastError: { type: String, optional: true },
        onClearError: { type: Function, optional: true },
    };
    static template = "hr_attendance.BarcodeScanner";

    setup() {
        super.setup();
        this.isDisplayStandalone = isDisplayStandalone();
        this.scanBarcode = () => scanBarcode(this.env, this.facingMode);
        this.codeInputRef = useRef("badgeCodeInput");
        this._deferredInstallPrompt = null;
        this._hidKeyBuffer = "";
        this._hidLastTime = 0;

        this.kioskState = useState({
            readerStatus: "ready", // connected | connecting | disconnected | ready
            readerLabel: "Ready for Scan",
            readerDetail: "",
            showCodeEntry: false,
            typedCode: "",
            showInstallModal: false,
            installFeedback: "",
            hidSupported: Boolean(navigator && navigator.hid),
            hidDeviceName: "",
            cameraSupported: Boolean(navigator && navigator.mediaDevices && navigator.mediaDevices.getUserMedia),
            scanPulse: false,
        });

        this._onBeforeInstallPrompt = (ev) => {
            ev.preventDefault();
            this._deferredInstallPrompt = ev;
        };
        this._onOnline = () => this._evaluateReaderStatus();
        this._onOffline = () => {
            this.kioskState.readerStatus = "disconnected";
            this.kioskState.readerLabel = "Disconnected";
            this.kioskState.readerDetail = "Network offline. Reconnect to verify badges.";
        };
        this._onHidConnect = () => this._probeHidReaders();
        this._onHidDisconnect = () => this._probeHidReaders();

        // Fallback keyboard-wedge listener in case global barcode service ignores non-burst input
        onMounted(() => {
            window.addEventListener("beforeinstallprompt", this._onBeforeInstallPrompt);
            window.addEventListener("online", this._onOnline);
            window.addEventListener("offline", this._onOffline);
            if (navigator && navigator.hid) {
                navigator.hid.addEventListener("connect", this._onHidConnect);
                navigator.hid.addEventListener("disconnect", this._onHidDisconnect);
                this._probeHidReaders();
            } else {
                this._evaluateReaderStatus();
            }
        });

        onWillUnmount(() => {
            window.removeEventListener("beforeinstallprompt", this._onBeforeInstallPrompt);
            window.removeEventListener("online", this._onOnline);
            window.removeEventListener("offline", this._onOffline);
            if (navigator && navigator.hid) {
                navigator.hid.removeEventListener("connect", this._onHidConnect);
                navigator.hid.removeEventListener("disconnect", this._onHidDisconnect);
            }
        });
    }

    get isBarcodeMode() {
        return this.props.scanMode === "barcode";
    }

    get facingMode() {
        if (this.props.barcodeSource === "front") {
            return "user";
        }
        return super.facingMode;
    }

    get installURL() {
        const path = `hr_attendance/${this.props.token}`;
        return `/scoped_app?app_id=hr_attendance&path=${encodeURIComponent(path)}`;
    }

    get breadcrumbLabel() {
        return this.isBarcodeMode ? "Barcode Scanner" : "RFID Reader";
    }

    get bannerTitle() {
        return this.isBarcodeMode ? "Barcode Access" : "RFID Access";
    }

    get bannerSubtitle() {
        return this.isBarcodeMode
            ? "Scan an employee barcode badge with the camera or USB scanner to proceed."
            : "Connect an RFID reader, and scan your badge to proceed.";
    }

    get connectedRegisteredDevice() {
        const list = this.props.devices || [];
        if (this.props.selectedDeviceId) {
            const chosen = list.find((d) => d.id === this.props.selectedDeviceId);
            if (chosen) {
                return chosen;
            }
        }
        return list.find((d) => d.state === "connected") || list[0] || null;
    }

    get effectiveStatus() {
        if (typeof navigator !== "undefined" && navigator.onLine === false) {
            return { key: "disconnected", label: "Offline" };
        }
        if (this.kioskState.readerStatus === "connecting") {
            return { key: "connecting", label: "Connecting..." };
        }
        if (this.kioskState.hidDeviceName) {
            return { key: "connected", label: `Connected · ${this.kioskState.hidDeviceName}` };
        }
        const dev = this.connectedRegisteredDevice;
        if (dev) {
            if (dev.state === "connected") {
                return { key: "connected", label: `Connected · ${dev.name}` };
            }
            if (dev.state === "error" || dev.state === "disconnected") {
                return { key: "disconnected", label: `Disconnected · ${dev.name}` };
            }
        }
        return this.isBarcodeMode
            ? { key: "connected", label: "Scanner Ready" }
            : { key: "connected", label: "Reader Listening" };
    }

    get footerText() {
        if (this.props.lastError) {
            return this.props.lastError;
        }
        if (this.props.isScanningBusy) {
            return "Verifying scanned badge against employee directory...";
        }
        if (this.effectiveStatus.key === "disconnected") {
            return "Reader or network appears disconnected. Check your connection or select Identify Manually.";
        }
        return this.isBarcodeMode
            ? "Hold your employee barcode steady inside the frame or scan with a connected scanner."
            : "Ensure your RFID reader is properly connected for seamless access.";
    }

    get footerTone() {
        if (this.props.lastError) {
            return "kr_card_footer--error";
        }
        if (this.effectiveStatus.key === "disconnected") {
            return "kr_card_footer--warn";
        }
        return "";
    }

    get footerIcon() {
        if (this.props.lastError) {
            return "fa-exclamation";
        }
        if (this.effectiveStatus.key === "disconnected") {
            return "fa-plug";
        }
        return "fa-info";
    }

    async _probeHidReaders() {
        if (!navigator || !navigator.hid) {
            this._evaluateReaderStatus();
            return;
        }
        try {
            const paired = await navigator.hid.getDevices();
            if (paired && paired.length > 0) {
                this.kioskState.hidDeviceName = paired[0].productName || "USB RFID Reader";
                this.kioskState.readerStatus = "connected";
                this.kioskState.readerLabel = "Connected";
                return;
            }
            this.kioskState.hidDeviceName = "";
        } catch (_err) {
            this.kioskState.hidDeviceName = "";
        }
        this._evaluateReaderStatus();
    }

    _evaluateReaderStatus() {
        if (typeof navigator !== "undefined" && navigator.onLine === false) {
            this.kioskState.readerStatus = "disconnected";
            this.kioskState.readerLabel = "Disconnected";
            return;
        }
        const dev = this.connectedRegisteredDevice;
        if (dev && dev.state === "connected") {
            this.kioskState.readerStatus = "connected";
            this.kioskState.readerLabel = "Connected";
        } else if (dev && (dev.state === "disconnected" || dev.state === "error")) {
            this.kioskState.readerStatus = "disconnected";
            this.kioskState.readerLabel = "Disconnected";
        } else {
            this.kioskState.readerStatus = "ready";
            this.kioskState.readerLabel = "Connected";
        }
    }

    async connectHidReader() {
        if (!navigator || !navigator.hid) {
            this.kioskState.installFeedback =
                "Standard USB/Bluetooth keyboard-wedge RFID readers work automatically without pairing — just tap a card. For direct WebHID pairing, use Chrome or Edge over HTTPS.";
            return;
        }
        this.kioskState.readerStatus = "connecting";
        this.kioskState.installFeedback = "";
        try {
            const devices = await navigator.hid.requestDevice({ filters: [] });
            if (devices && devices.length > 0) {
                this.kioskState.hidDeviceName = devices[0].productName || "USB RFID Reader";
                this.kioskState.readerStatus = "connected";
                this.kioskState.installFeedback = `Connected to ${this.kioskState.hidDeviceName}.`;
            } else {
                this._evaluateReaderStatus();
                this.kioskState.installFeedback = "No device selected. Keyboard-wedge readers remain active.";
            }
        } catch (err) {
            this._evaluateReaderStatus();
            this.kioskState.installFeedback = err.message || "Could not request HID device. Keyboard-wedge scanning remains ready.";
        }
    }

    onScanBoxClick() {
        if (this.props.onClearError) {
            this.props.onClearError();
        }
        if (this.isBarcodeMode && this.isBarcodeScannerSupported) {
            this.openMobileScanner();
            return;
        }
        this.kioskState.showCodeEntry = true;
        setTimeout(() => {
            if (this.codeInputRef.el) {
                this.codeInputRef.el.focus();
            }
        }, 40);
    }

    toggleCodeEntry(ev) {
        if (ev) {
            ev.stopPropagation();
        }
        if (this.props.onClearError) {
            this.props.onClearError();
        }
        this.kioskState.showCodeEntry = !this.kioskState.showCodeEntry;
        if (this.kioskState.showCodeEntry) {
            setTimeout(() => {
                if (this.codeInputRef.el) {
                    this.codeInputRef.el.focus();
                }
            }, 40);
        }
    }

    onTypedCodeInput(ev) {
        this.kioskState.typedCode = ev.target.value;
        if (this.props.onClearError) {
            this.props.onClearError();
        }
    }

    submitTypedCode(ev) {
        if (ev) {
            ev.preventDefault();
            ev.stopPropagation();
        }
        const code = (this.kioskState.typedCode || "").trim();
        this.kioskState.scanPulse = true;
        setTimeout(() => {
            this.kioskState.scanPulse = false;
        }, 450);
        this.kioskState.typedCode = "";
        this.props.onBarcodeScanned(code);
    }

    async onInstallClick() {
        if (this._deferredInstallPrompt) {
            try {
                this._deferredInstallPrompt.prompt();
                const choice = await this._deferredInstallPrompt.userChoice;
                if (choice && choice.outcome === "accepted") {
                    this._deferredInstallPrompt = null;
                    return;
                }
            } catch (_err) {
                // fall through to setup modal
            }
        }
        this.kioskState.installFeedback = "";
        this.kioskState.showInstallModal = true;
    }

    closeInstallModal() {
        this.kioskState.showInstallModal = false;
    }

    onDeviceChange(ev) {
        const val = ev.target.value;
        if (this.props.onSelectDevice) {
            this.props.onSelectDevice(val ? Number(val) : false);
        }
    }

    onManualClick(ev) {
        if (ev) {
            ev.stopPropagation();
        }
        if (this.props.onIdentifyManually) {
            this.props.onIdentifyManually();
        }
    }

    onHomeClick() {
        if (this.props.onNavigateHome) {
            this.props.onNavigateHome();
        }
    }
}
