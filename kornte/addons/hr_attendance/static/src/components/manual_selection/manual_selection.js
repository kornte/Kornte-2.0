import { Component, useState, onWillStart, onMounted, onWillUpdateProps, onWillUnmount } from "@kornte/owl";

import { Domain } from "@web/core/domain";
import { Dropdown } from "@web/core/dropdown/dropdown";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { Pager } from "@web/core/pager/pager";

const DEPT_ICON_RULES = [
    [/admin|exec|manage|board|govern/i, "fa-shield"],
    [/medic|clinic|health|nurs|hosp|matern|lab|pharm|surg|doctor/i, "fa-medkit"],
    [/finan|account|audit|treasur|billing|pay/i, "fa-calculator"],
    [/hr|human|people|talent|recruit/i, "fa-users"],
    [/it|tech|ict|eng|soft|dev|cyber|data|sys/i, "fa-laptop"],
    [/sale|market|comm|brand|growth|bus/i, "fa-line-chart"],
    [/ops|operat|logist|supply|ware|fleet|maint|facil|store|procure/i, "fa-cogs"],
    [/sec|guard|access|safety/i, "fa-lock"],
    [/legal|compli|risk/i, "fa-balance-scale"],
    [/edu|train|learn|acad|school|teach/i, "fa-graduation-cap"],
    [/support|service|care|help|desk|recep|front/i, "fa-headphones"],
];

export class KioskManualSelection extends Component {
    static template = "hr_attendance.public_kiosk_manual_selection";
    static components = {
        Dropdown,
        DropdownItem,
        Pager,
    };
    static props = {
        displayBackButton: { type: Boolean },
        token: { type: String },
        departments: { type: Array },
        searchQuery: { type: String, optional: true },
        onSearchInput: { type: Function, optional: true },
        onClearSearch: { type: Function, optional: true },
        onSelectEmployee: { type: Function },
        onClickBack: { type: Function },
        onMetaUpdated: { type: Function, optional: true },
        summary: { type: Object, optional: true },
        refreshTick: { type: Number, optional: true },
    };

    setup() {
        this._searchTimer = null;
        this._fetchSeq = 0;
        this._isMounted = false;
        this._pendingMeta = null;
        this.state = useState({
            employeesData: {
                count: 0,
                records: [],
            },
            departments: [...(this.props.departments || [])],
            totalEmployees: (this.props.summary && this.props.summary.total_employees) || 0,
            onSiteCount: (this.props.summary && this.props.summary.on_site_count) || 0,
            onBreakCount: (this.props.summary && this.props.summary.on_break_count) || 0,
            checkedOutCount: (this.props.summary && this.props.summary.checked_out_count) || 0,
            activeDepartmentId: false,
            activeDepartmentName: _t("All"),
            statusFilter: "all", // all | on_site | on_break | checked_out
            offset: 0,
            limit: this.calculateLimit(),
            searchInput: this.props.searchQuery || "",
            loading: false,
            error: "",
        });

        onWillStart(async () => {
            await this._fetchEmployeeData();
        });

        onMounted(() => {
            this._isMounted = true;
            if (this._pendingMeta && this.props.onMetaUpdated) {
                const meta = this._pendingMeta;
                this._pendingMeta = null;
                this.props.onMetaUpdated(meta);
            }
        });

        onWillUpdateProps((nextProps) => {
            const nextQuery = nextProps.searchQuery || "";
            if (nextQuery !== this.state.searchInput) {
                this.state.searchInput = nextQuery;
                this.state.offset = 0;
                this._debouncedFetch();
            }
            if (nextProps.refreshTick !== this.props.refreshTick) {
                this._fetchEmployeeData();
            }
        });

        onWillUnmount(() => {
            this._isMounted = false;
            this._pendingMeta = null;
            if (this._searchTimer) {
                clearTimeout(this._searchTimer);
            }
        });
    }

    calculateLimit() {
        const w = window.innerWidth || 1280;
        if (w >= 1600) {
            return 24;
        }
        if (w >= 1200) {
            return 18;
        }
        if (w >= 768) {
            return 12;
        }
        return 12;
    }

    get allCount() {
        if (this.state.totalEmployees > 0) {
            return this.state.totalEmployees;
        }
        if (!this.state.activeDepartmentId && !this.state.searchInput && this.state.statusFilter === "all") {
            return this.state.employeesData.count;
        }
        return this.state.departments.reduce((acc, d) => acc + (d.count || 0), 0);
    }

    get hasActiveFilters() {
        return Boolean(
            this.state.activeDepartmentId ||
            (this.state.searchInput || "").trim() ||
            this.state.statusFilter !== "all"
        );
    }

    departmentIcon(depName) {
        const label = depName || "";
        for (const [re, icon] of DEPT_ICON_RULES) {
            if (re.test(label)) {
                return icon;
            }
        }
        return "fa-building-o";
    }

    statusMeta(employee) {
        const ps = employee.presence_state || (employee.status === "checked_in" ? "on_site" : "checked_out");
        if (ps === "on_site") {
            return { cls: "kr_status_pill--onsite", label: _t("On Site"), cardCls: "is-onsite" };
        }
        if (ps === "online") {
            return { cls: "kr_status_pill--onsite", label: _t("On Site"), cardCls: "is-onsite" };
        }
        if (ps === "on_break") {
            return { cls: "kr_status_pill--break", label: _t("On Break"), cardCls: "is-break" };
        }
        return { cls: "kr_status_pill--out", label: _t("Checked Out"), cardCls: "is-out" };
    }

    _debouncedFetch() {
        if (this._searchTimer) {
            clearTimeout(this._searchTimer);
        }
        this._searchTimer = setTimeout(() => {
            this._fetchEmployeeData();
        }, 160);
    }

    async _onPagerChanged({ offset, limit }) {
        this.state.offset = offset;
        this.state.limit = limit;
        await this._fetchEmployeeData();
    }

    async _fetchEmployeeData() {
        const seq = ++this._fetchSeq;
        this.state.loading = true;
        this.state.error = "";
        try {
            const deptDomain = this.state.activeDepartmentId
                ? [["department_id", "=", this.state.activeDepartmentId]]
                : [];
            const domain = Domain.and([deptDomain]).toList();
            const q = (this.state.searchInput || "").trim();
            const results = await rpc("/hr_attendance/employees_infos", {
                token: this.props.token,
                limit: this.state.limit,
                offset: this.state.offset,
                domain,
                search_query: q || null,
                status_filter: this.state.statusFilter !== "all" ? this.state.statusFilter : null,
            });
            if (seq !== this._fetchSeq) {
                return;
            }
            this.state.employeesData.records = (results && results.records) || [];
            this.state.employeesData.count = (results && results.length) || 0;
            if (results && Array.isArray(results.departments)) {
                this.state.departments = results.departments;
            }
            if (results && results.summary) {
                this.state.totalEmployees = results.summary.total_employees || 0;
                this.state.onSiteCount = results.summary.on_site_count || 0;
                this.state.onBreakCount = results.summary.on_break_count || 0;
                this.state.checkedOutCount = results.summary.checked_out_count || 0;
            }
            if (this.props.onMetaUpdated && results) {
                const meta = {
                    departments: results.departments,
                    summary: results.summary,
                };
                if (this._isMounted) {
                    this.props.onMetaUpdated(meta);
                } else {
                    this._pendingMeta = meta;
                }
            }
        } catch (_err) {
            if (seq !== this._fetchSeq) {
                return;
            }
            this.state.error = _t("Unable to load employees right now. Check the server connection and try again.");
        } finally {
            if (seq === this._fetchSeq) {
                this.state.loading = false;
            }
        }
    }

    async onDepartmentClick(departmentId = false) {
        this.state.activeDepartmentId = departmentId || false;
        if (departmentId) {
            const dep = this.state.departments.find((d) => d.id === departmentId);
            this.state.activeDepartmentName = dep ? dep.name : _t("Department");
        } else {
            this.state.activeDepartmentName = _t("All");
        }
        this.state.offset = 0;
        await this._fetchEmployeeData();
    }

    async onStatusFilterClick(filterKey) {
        if (this.state.statusFilter === filterKey) {
            return;
        }
        this.state.statusFilter = filterKey;
        this.state.offset = 0;
        await this._fetchEmployeeData();
    }

    onLocalSearchInput(ev) {
        const val = ev.target.value;
        this.state.searchInput = val;
        this.state.offset = 0;
        if (this.props.onSearchInput) {
            this.props.onSearchInput(val);
        }
        this._debouncedFetch();
    }

    async resetFilters() {
        this.state.activeDepartmentId = false;
        this.state.activeDepartmentName = _t("All");
        this.state.statusFilter = "all";
        this.state.searchInput = "";
        this.state.offset = 0;
        if (this.props.onClearSearch) {
            this.props.onClearSearch();
        }
        await this._fetchEmployeeData();
    }

    onCardKeydown(ev, employeeId) {
        if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            this.props.onSelectEmployee(employeeId);
        }
    }
}
