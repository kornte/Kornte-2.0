import { Component, useState, useRef, onWillUnmount, onMounted } from "@kornte/owl";

const { DateTime } = luxon;

export class CardLayout extends Component {
    static template = "hr_attendance.CardLayout";
    static props = {
        slots: Object,
        fromTrialMode: { type: Boolean, optional: true },
        companyImageUrl: { type: String, optional: true },
        companyName: { type: String, optional: true },
        kioskReturn: { type: Function },
        activeDisplay: { type: String },
        scanMode: { type: String, optional: true },
        showBackButton: { type: Boolean, optional: true },
        showHeaderSearch: { type: Boolean, optional: true },
        searchQuery: { type: String, optional: true },
        onSearchInput: { type: Function, optional: true },
        onClearSearch: { type: Function, optional: true },
        onSelectMode: { type: Function, optional: true },
        onOpenSetup: { type: Function, optional: true },
        onRefreshStatus: { type: Function, optional: true },
        audioMuted: { type: Boolean, optional: true },
        onToggleAudio: { type: Function, optional: true },
        summary: { type: Object, optional: true },
        isFullscreen: { type: Boolean, optional: true },
        onToggleFullscreen: { type: Function, optional: true },
    };
    static defaultProps = {
        kioskModeClasses: "",
        showBackButton: false,
        showHeaderSearch: false,
        searchQuery: "",
        audioMuted: false,
        isFullscreen: false,
    };

    setup() {
        this.menuRef = useRef("actionMenu");
        this.state = useState({
            ...this.getDateTime(),
            menuOpen: false,
        });
        this.timeInterval = setInterval(() => {
            const dt = this.getDateTime();
            this.state.dayOfWeek = dt.dayOfWeek;
            this.state.date = dt.date;
            this.state.time = dt.time;
        }, 1000);

        this._onDocClick = (ev) => {
            if (this.state.menuOpen && this.menuRef.el && !this.menuRef.el.contains(ev.target)) {
                this.state.menuOpen = false;
            }
        };
        this._onDocKeydown = (ev) => {
            if (ev.key === "Escape" && this.state.menuOpen) {
                this.state.menuOpen = false;
            }
        };
        onMounted(() => {
            document.addEventListener("click", this._onDocClick);
            document.addEventListener("keydown", this._onDocKeydown);
        });
        onWillUnmount(() => {
            clearInterval(this.timeInterval);
            document.removeEventListener("click", this._onDocClick);
            document.removeEventListener("keydown", this._onDocKeydown);
        });
    }

    getDateTime() {
        const now = DateTime.now();
        return {
            dayOfWeek: now.toFormat("cccc"),
            date: now.toLocaleString({
                ...DateTime.DATE_FULL,
                weekday: undefined,
            }),
            time: now.toLocaleString(DateTime.TIME_SIMPLE),
        };
    }

    get showBack() {
        if (this.props.showBackButton) {
            return true;
        }
        return this.props.activeDisplay === "settings" && Boolean(this.props.fromTrialMode);
    }

    get dropdownLabel() {
        return "Identify Manually";
    }

    get showBottomNavyBar() {
        return this.props.activeDisplay === "main";
    }

    toggleMenu(ev) {
        ev.stopPropagation();
        this.state.menuOpen = !this.state.menuOpen;
    }

    chooseAction(action) {
        this.state.menuOpen = false;
        if (this.props.onSelectMode) {
            this.props.onSelectMode(action);
        }
    }

    handleSearchInput(ev) {
        if (this.props.onSearchInput) {
            this.props.onSearchInput(ev.target.value);
        }
    }

    handleClearSearch() {
        if (this.props.onClearSearch) {
            this.props.onClearSearch();
        }
    }

    handleToggleAudio() {
        if (this.props.onToggleAudio) {
            this.props.onToggleAudio();
        }
    }

    handleToggleFullscreen() {
        this.state.menuOpen = false;
        if (this.props.onToggleFullscreen) {
            this.props.onToggleFullscreen();
        }
    }

    handleRefresh() {
        this.state.menuOpen = false;
        if (this.props.onRefreshStatus) {
            this.props.onRefreshStatus();
        }
    }

    handleOpenSetup() {
        this.state.menuOpen = false;
        if (this.props.onOpenSetup) {
            this.props.onOpenSetup();
        }
    }

    onBrandClick() {
        if (this.props.onSelectMode) {
            this.props.onSelectMode("settings");
        }
    }
}
