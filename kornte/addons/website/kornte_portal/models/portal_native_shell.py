from kornte import _, api, models
from kornte.http import request


class PortalNativeShell(models.AbstractModel):
    _inherit = "portal.workspace.registry"

    @api.model
    def _uses_unified_portal_shell(self):
        # Website routing rewrites language-prefixed paths before rendering.
        # The HTTPRequest wrapper exposes path, but not Werkzeug's url_rule.
        # This selection controls presentation only, never authorization.
        path = request.httprequest.path
        return path == "/my" or path.startswith("/my/")

    @api.model
    def _native_portal_shell_values(self, sale_order=False):
        from kornte.addons.website.kornte_portal.controllers.workspace import PartnerWorkspace
        controller = PartnerWorkspace()
        if request.env.user._is_public():
            # A bearer-token document share must never reveal another user's
            # portal navigation or profile. The document controller still owns
            # the token and record-access checks.
            return {
                "workspace_profile": {"name": _("Shared document"), "email": "", "theme": "system", "accent": "indigo"},
                "workspace_navigation": [],
                "workspace_page_key": "native_portal",
                "workspace_brand": controller._workspace_brand(),
                "workspace_company": request.env.company,
                "workspace_title": "",
                "workspace_is_public": True,
            }
        path = request.httprequest.path
        pages = (
            ("/my/invoices", "workspace_invoices"),
            ("/my/orders", "account_orders"),
            ("/my/quotes", "quotations_home"),
            ("/my/account", "portal_account"),
            ("/my/addresses", "workspace_addresses"),
            ("/my/security", "workspace_security"),
            ("/my/payment_method", "workspace_payment_methods"),
            ("/my/projects", "workspace_projects"),
            ("/my/tasks", "workspace_tasks"),
        )
        page_key = next((key for prefix, key in pages if path == prefix or path.startswith(prefix + "/")), "native_portal")
        # The native sale controller authorizes the document before rendering it.
        # Quotation and confirmed-order details share /my/orders/<id>; use the
        # already-authorized record solely to select the matching navigation item.
        if (path.startswith("/my/orders/") and getattr(sale_order, "_name", "") == "sale.order"
                and sale_order.state in ("draft", "sent", "cancel")):
            page_key = "quotations_home"
        return controller._workspace_values(page_key)

    @api.model
    def _fallback_workspace_values(self, page_key="workspace_home"):
        from kornte.addons.website.kornte_portal.controllers.workspace import PartnerWorkspace
        controller = PartnerWorkspace()
        return controller._workspace_values(page_key)

    @api.model
    def _fallback_account_home_values(self):
        from kornte.addons.website.kornte_portal.controllers.workspace import PartnerWorkspace
        partner = self.env.user.partner_id
        controller = PartnerWorkspace()
        return controller._workspace_values("account_home", **self.get_account_page(partner))
