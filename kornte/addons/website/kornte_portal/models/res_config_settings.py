from kornte import api ,fields ,models 
from kornte .exceptions import ValidationError 


class ResConfigSettings (models .TransientModel ):
    _inherit ="res.config.settings"

    workspace_privacy_policy_url =fields .Char (default ="/privacy-policy")
    workspace_terms_conditions_url =fields .Char (default ="/terms-conditions")

    def _workspace_parameter_key (self ,field_name ):
        company_id =self .company_id .id or self .env .company .id 
        return f"user_portal.company_{company_id }.{field_name }"

    @api .model 
    def get_values (self ):
        values =super ().get_values ()
        params =self .env ["ir.config_parameter"].sudo ()
        company_id =self .env .company .id 
        values .update ({
        "workspace_privacy_policy_url":params .get_param (
        f"user_portal.company_{company_id }.workspace_privacy_policy_url",
        "/privacy-policy",
        ),
        "workspace_terms_conditions_url":params .get_param (
        f"user_portal.company_{company_id }.workspace_terms_conditions_url",
        "/terms-conditions",
        ),
        })
        return values 

    def set_values (self ):
        self .ensure_one ()
        super ().set_values ()
        params =self .env ["ir.config_parameter"].sudo ()
        params .set_param (
        self ._workspace_parameter_key ("workspace_privacy_policy_url"),
        self .workspace_privacy_policy_url or "/privacy-policy",
        )
        params .set_param (
        self ._workspace_parameter_key ("workspace_terms_conditions_url"),
        self .workspace_terms_conditions_url or "/terms-conditions",
        )

    @api .constrains ("workspace_privacy_policy_url","workspace_terms_conditions_url")
    def _check_workspace_legal_urls (self ):
        for settings in self :
            for value in (settings .workspace_privacy_policy_url ,settings .workspace_terms_conditions_url ):
                value =(value or "").strip ()
                if value and not (value .startswith ("/")or value .startswith ("https://")):
                    raise ValidationError (
                    "Workspace legal page links must use a local path beginning with / or a secure HTTPS URL."
                    )
