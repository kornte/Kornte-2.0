# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from . import tools
from .tools.external_only import install_external_only_guard

# Install the no-vendor transport guard before loading models or dependent
# addons. Legacy direct JSON-RPC calls now fail locally with an actionable
# message; configured iap.provider adapters remain available for external APIs.
install_external_only_guard()

from . import models

# compatibility imports
from kornte.addons.iap.tools.iap_tools import iap_jsonrpc as jsonrpc
from kornte.addons.iap.tools.iap_tools import InsufficientCreditError
