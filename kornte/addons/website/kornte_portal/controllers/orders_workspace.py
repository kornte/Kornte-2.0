from kornte import http
from kornte.http import request
from kornte.addons.website.kornte_portal.controllers.workspace import PartnerWorkspace


class OrdersWorkspace(PartnerWorkspace):
    """Keep old workspace bookmarks; native sales routes retain authorization."""

    @http.route(["/account/orders", "/account/orders/page/<int:page>"], type="http", auth="user", website=False)
    def account_orders(self, page=1, **kw):
        target = "/my/orders" + (("/page/%s" % page) if page and page > 1 else "")
        return self._redirect_with_query(target)

    @http.route("/account/orders/<int:order_id>", type="http", auth="user", website=False)
    def account_order_detail(self, order_id, **kw):
        return self._redirect_with_query("/my/orders/%s" % order_id)

    @http.route("/account/orders/<int:order_id>/cancel", type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def account_order_cancel(self, order_id, **post):
        # Do not cancel in sudo. The native order page owns permitted actions.
        return request.redirect("/my/orders/%s?review_order_actions=1" % order_id, code=303)
