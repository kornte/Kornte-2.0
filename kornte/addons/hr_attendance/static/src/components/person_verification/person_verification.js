import { Component, useState, onWillUnmount, onWillUpdateProps } from "@kornte/owl";
import { registry } from "@web/core/registry";
import { deserializeDateTime } from "@web/core/l10n/dates";

const { DateTime } = luxon;

export class KioskPersonVerification extends Component {
    static template = "hr_attendance.PersonVerification";
    static props = {
        phase: { type: String }, // pending | confirmed | error
        method: { type: String }, // rfid | barcode | manual
        employeeData: { type: [Object, Boolean], optional: true },
        recordedAction: { type: String, optional: true }, // check_in | check_out | break_started | break_ended
        recordedAt: { type: String, optional: true },
        closedOpenBreak: { type: Boolean, optional: true },
        errorCode: { type: String, optional: true },
        errorMessage: { type: String, optional: true },
        scannedCode: { type: String, optional: true },
        isSubmitting: { type: Boolean, optional: true },
        workModes: { type: Array, optional: true },
        hasUltraAttendance: { type: Boolean, optional: true },
        kioskDelay: { type: Number, optional: true },
        onConfirm: { type: Function },
        onToggleBreak: { type: Function, optional: true },
        onCancel: { type: Function },
        onContinue: { type: Function },
        onTryAgain: { type: Function, optional: true },
        onIdentifyManually: { type: Function, optional: true },
        onNavigateHome: { type: Function, optional: true },
        onNavigateMethod: { type: Function, optional: true },
    };

    setup() {
        this.formatFloatTime = registry.category("formatters").get("float_time");
        this._countdownTimer = null;
        this.state = useState({
            pinCode: "",
            workMode: (this.props.employeeData && this.props.employeeData.active_work_mode) || "office",
            breakType: "rest",
            showBreakPicker: false,
            showKeypad: false,
            countdownSec: 0,
            autoReturnPaused: false,
            pinError: "",
        });

        this.padKeys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "C", "0", "⌫"];

        if (this.props.phase === "confirmed") {
            this._startAutoReturn();
        }

        onWillUpdateProps((nextProps) => {
            if (nextProps.phase === "confirmed" && this.props.phase !== "confirmed") {
                this.state.pinCode = "";
                this.state.pinError = "";
                this.state.showBreakPicker = false;
                this._startAutoReturn(nextProps.kioskDelay);
            } else if (nextProps.phase !== "confirmed") {
                this._clearAutoReturn();
            }
            if (
                nextProps.employeeData &&
                (!this.props.employeeData || nextProps.employeeData.id !== this.props.employeeData.id)
            ) {
                this.state.pinCode = "";
                this.state.pinError = "";
                this.state.workMode = nextProps.employeeData.active_work_mode || "office";
                this.state.showBreakPicker = false;
            }
        });

        onWillUnmount(() => {
            this._clearAutoReturn();
        });
    }

    _clearAutoReturn() {
        if (this._countdownTimer) {
            clearInterval(this._countdownTimer);
            this._countdownTimer = null;
        }
        this.state.countdownSec = 0;
    }

    _startAutoReturn(delayMs) {
        this._clearAutoReturn();
        const ms = Number(delayMs || (this.props.employeeData && this.props.employeeData.kiosk_delay) || this.props.kioskDelay || 10000);
        if (!ms || ms < 2000) {
            return;
        }
        this.state.autoReturnPaused = false;
        this.state.countdownSec = Math.ceil(ms / 1000);
        this._countdownTimer = setInterval(() => {
            if (this.state.autoReturnPaused) {
                return;
            }
            if (this.state.countdownSec <= 1) {
                this._clearAutoReturn();
                this.props.onContinue();
            } else {
                this.state.countdownSec -= 1;
            }
        }, 1000);
    }

    togglePauseAutoReturn() {
        this.state.autoReturnPaused = !this.state.autoReturnPaused;
    }

    get methodBreadcrumb() {
        if (this.props.method === "barcode") {
            return "Barcode Scanner";
        }
        if (this.props.method === "manual") {
            return "Employee Selection";
        }
        return "RFID Reader";
    }

    get methodBadgeLabel() {
        if (this.props.method === "barcode") {
            return "Barcode Badge";
        }
        if (this.props.method === "manual") {
            return this.requiresPin ? "Manual + PIN" : "Manual Selection";
        }
        return "RFID Token";
    }

    get emp() {
        return this.props.employeeData || null;
    }

    get isCheckedIn() {
        return Boolean(this.emp && this.emp.attendance_state === "checked_in");
    }

    get isOnBreak() {
        return Boolean(this.emp && this.emp.open_break);
    }

    get requiresPin() {
        return Boolean(this.emp && this.emp.use_pin);
    }

    get isInactive() {
        return Boolean(this.emp && this.emp.active === false);
    }

    get designationLabel() {
        if (!this.emp) {
            return "";
        }
        return this.emp.job_title || this.emp.department_name || "Employee";
    }

    get confirmButtonLabel() {
        if (this.props.isSubmitting) {
            return "Recording...";
        }
        return this.isCheckedIn ? "Confirm Check Out" : "Confirm Check In";
    }

    get pendingHeading() {
        if (this.requiresPin) {
            return this.isCheckedIn ? "Verify PIN to Check Out" : "Verify PIN to Check In";
        }
        return "Awaiting Confirmation";
    }

    get pendingSubtext() {
        if (this.isOnBreak) {
            return "Currently on break. End your break or confirm check out to close your shift.";
        }
        return this.isCheckedIn
            ? "You are currently checked in. Confirm below to record check out."
            : "Please verify your details and confirm to check in.";
    }

    get confirmedHeading() {
        if (this.props.recordedAction === "break_started") {
            return "Break Started!";
        }
        if (this.props.recordedAction === "break_ended") {
            return "Welcome Back!";
        }
        return "Identity Confirmed!";
    }

    get confirmedSubtext() {
        if (this.props.recordedAction === "check_in") {
            return "You are now checked in.";
        }
        if (this.props.recordedAction === "check_out") {
            return this.props.closedOpenBreak
                ? "Your open break was closed and you are now checked out."
                : "You are now checked out.";
        }
        if (this.props.recordedAction === "break_started") {
            return "Your break session has been recorded.";
        }
        if (this.props.recordedAction === "break_ended") {
            return "Your break has ended and shift tracking resumed.";
        }
        return "Your attendance has been recorded.";
    }

    get formattedRecordedTime() {
        if (this.props.recordedAt) {
            try {
                const dt = deserializeDateTime(this.props.recordedAt);
                return dt.toLocaleString(DateTime.DATETIME_MED);
            } catch (_err) {
                return DateTime.now().toLocaleString(DateTime.DATETIME_MED);
            }
        }
        return DateTime.now().toLocaleString(DateTime.DATETIME_MED);
    }

    get formattedCheckInTime() {
        if (!this.emp || !this.emp.last_check_in) {
            return "";
        }
        try {
            return deserializeDateTime(this.emp.last_check_in).toLocaleString(DateTime.TIME_SIMPLE);
        } catch (_err) {
            return "";
        }
    }

    get formattedHoursToday() {
        if (!this.emp || this.emp.hours_today === undefined || this.emp.hours_today === null) {
            return "00:00";
        }
        try {
            return this.formatFloatTime(this.emp.hours_today);
        } catch (_err) {
            return `${Number(this.emp.hours_today).toFixed(2)}h`;
        }
    }

    get errorMeta() {
        const code = this.props.errorCode || "error";
        if (code === "duplicate_attendance") {
            return {
                title: "Duplicate Attendance Prevented",
                icon: "fa-shield",
                tone: "is-warn",
            };
        }
        if (code === "inactive_employee") {
            return {
                title: "Inactive Employee",
                icon: "fa-ban",
                tone: "is-danger",
            };
        }
        if (code === "invalid_pin") {
            return {
                title: "Incorrect PIN Code",
                icon: "fa-lock",
                tone: "is-danger",
            };
        }
        if (code === "not_found" || code === "empty_identifier") {
            return {
                title: "Verification Failed",
                icon: "fa-times",
                tone: "is-danger",
            };
        }
        if (code === "ambiguous") {
            return {
                title: "Duplicate Badge Detected",
                icon: "fa-users",
                tone: "is-warn",
            };
        }
        if (code === "policy_blocked") {
            return {
                title: "Policy Check Failed",
                icon: "fa-exclamation-triangle",
                tone: "is-warn",
            };
        }
        if (code === "busy") {
            return {
                title: "Terminal Busy",
                icon: "fa-clock-o",
                tone: "is-warn",
            };
        }
        return {
            title: "Verification Failed",
            icon: "fa-exclamation",
            tone: "is-danger",
        };
    }

    get footerText() {
        if (this.props.phase === "confirmed") {
            return `Attendance recorded at ${this.formattedRecordedTime}.`;
        }
        if (this.props.phase === "error") {
            return this.props.errorMessage || "Verification could not be completed. Please try again or contact HR.";
        }
        return "Please confirm your details to proceed with attendance.";
    }

    get footerTone() {
        if (this.props.phase === "error") {
            return this.errorMeta.tone === "is-warn" ? "kr_card_footer--warn" : "kr_card_footer--error";
        }
        return "";
    }

    onPinInput(ev) {
        this.state.pinCode = ev.target.value;
        this.state.pinError = "";
    }

    onPinKeyClick(key) {
        this.state.pinError = "";
        if (key === "C") {
            this.state.pinCode = "";
        } else if (key === "⌫") {
            this.state.pinCode = this.state.pinCode.slice(0, -1);
        } else if (this.state.pinCode.length < 16) {
            this.state.pinCode += key;
        }
    }

    onWorkModeChange(ev) {
        this.state.workMode = ev.target.value;
    }

    onBreakTypeChange(ev) {
        this.state.breakType = ev.target.value;
    }

    handleConfirmClick() {
        if (!this.emp || this.props.isSubmitting || this.isInactive) {
            return;
        }
        if (this.requiresPin && this.emp.has_pin && !this.state.pinCode.trim()) {
            this.state.pinError = "Please enter your PIN code before confirming.";
            return;
        }
        this.props.onConfirm({
            employeeId: this.emp.id,
            expectedAction: this.isCheckedIn ? "check_out" : "check_in",
            pinCode: this.requiresPin ? this.state.pinCode : false,
            workMode: this.state.workMode,
        });
    }

    handleBreakAction(action) {
        if (!this.emp || this.props.isSubmitting || !this.props.onToggleBreak) {
            return;
        }
        if (this.requiresPin && this.emp.has_pin && !this.state.pinCode.trim()) {
            this.state.pinError = "Please enter your PIN code first.";
            return;
        }
        this.props.onToggleBreak({
            employeeId: this.emp.id,
            action,
            breakType: this.state.breakType,
            pinCode: this.requiresPin ? this.state.pinCode : false,
        });
    }

    onPinKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.handleConfirmClick();
        }
    }

    handleContinue() {
        this._clearAutoReturn();
        this.props.onContinue();
    }

    handleTryAgain() {
        this.state.pinCode = "";
        this.state.pinError = "";
        if (this.props.onTryAgain) {
            this.props.onTryAgain();
        }
    }
}
