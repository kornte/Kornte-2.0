# Part of Odoo. See LICENSE file for full copyright and licensing details.

from . import ir_http
from kornte import models, tools
from kornte.http import request


class Base(models.AbstractModel):
    _inherit = 'base'

    def get_base_url(self):
        """
        Returns the base url for a given record, given the following priority:

        1. If the record has a `website_id` field, we use the url from this
           website as base url, if set.
        2. If the record has a `company_id` field, we use the website from that
           company (if set). Note that a company doesn't really have a website,
           it is retrieve through some heuristic in its `website_id`'s compute.
        3. Use the ICP `web.base.url` (super)

        :return: the base url for this record
        :rtype: string
        """
        # Preserve the original record/company/website priority, but never
        # emit a legacy HTTP domain to an HTTPS browser or proxy origin.
        base_url = super().get_base_url()
        if self:
            self.ensure_one()
            if self._name == 'website':
                base_url = self.domain or base_url
            elif 'website_id' in self and self.sudo().website_id.domain:
                base_url = self.sudo().website_id.domain
            elif 'company_id' in self and self.company_id.website_id.domain:
                base_url = self.company_id.website_id.domain
        if request and request.httprequest.is_secure:
            base_url = tools.urls.secure_url(base_url, request.httprequest.url_root)
        return base_url

    def get_website_meta(self):
        # dummy version of 'get_website_meta' above; this is a graceful fallback
        # for models that don't inherit from 'website.seo.metadata'
        return {}

    def _get_base_lang(self):
        """ Returns the default language of the website as the base language if the record is bound to it """
        website = ir_http.get_request_website()
        if website:
            return website.default_lang_id.code
        return super()._get_base_lang()
