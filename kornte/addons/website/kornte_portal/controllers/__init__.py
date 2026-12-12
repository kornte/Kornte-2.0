from . import workspace

# Optional native the platform applications extend the single Kornte Portal app.
# Their controllers are loaded only when their source application is present.
for _module in ("account_workspace", "payment_workspace", "event_workspace", "project_workspace", "employee_workspace", "reseller_workspace", "loyalty_workspace", "membership_workspace", "orders_workspace", "unified_workspace"):
    try:
        exec("from . import %s" % _module)
    except ImportError:
        pass
