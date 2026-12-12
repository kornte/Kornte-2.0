import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";

import { Component, onWillStart, onWillDestroy, useState } from "@kornte/owl";

export class AttendanceActionHelper extends Component {
    static template = "hr_attendance.AttendanceActionHelper";
    static props = ["noContentHelp"];
    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.isDestroyed = false;
        this.state = useState({
            hasDemoData: false,
        });
        onWillDestroy(() => {
            this.isDestroyed = true;
        });
        onWillStart(async () => {
            this.isHrUser = await user.hasGroup("hr.group_hr_user");
            if (this.isDestroyed) return;
            this.hasAttendanceRight = await user.hasGroup("hr_attendance.group_hr_attendance_user");
            if (this.isDestroyed) return;
            if (this.hasAttendanceRight && this.isHrUser){
                this.state.hasDemoData = await this.orm.call("hr.attendance", "has_demo_data", []);
            }
        });
    }

    loadAttendanceScenario() {
        this.actionService.doAction("hr_attendance.action_load_demo_data");
    }

    LoadTryKiosk() {
        this.actionService.doAction("hr_attendance.action_try_kiosk");
    }
};
