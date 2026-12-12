from kornte import _ ,api ,models 


class ResellerPartnerWorkspace (models .AbstractModel ):
    _inherit ="portal.workspace.registry"

    @api .model 
    def _lead_domain (self ,partner ,lead_type ):
        return [
        ("partner_assigned_id","child_of",partner .commercial_partner_id .id ),
        ("type","=",lead_type ),
        ]

    @api .model 
    def _extension_navigation (self ,partner ):
        sections =list (super ()._extension_navigation (partner )or [])
        if not self ._model_available ("crm.lead"):
            return sections 
        Lead =self .env ["crm.lead"]
        if "partner_assigned_id"not in Lead ._fields :
            return sections 
        lead_count =Lead .search_count (self ._lead_domain (partner ,"lead"))if Lead .has_access ("read")else 0 
        opportunity_count =Lead .search_count (self ._lead_domain (partner ,"opportunity"))if Lead .has_access ("read")else 0 
        if lead_count or opportunity_count :
            sections .append ({
            "key":"reseller",
            "name":_ ("Reseller"),
            "icon":"fa-handshake-o",
            "sequence":45 ,
            "items":[
            {"key":"workspace_leads","name":_ ("Assigned Leads"),"url":"/workspace/leads","icon":"fa-user-plus","sequence":10 },
            {"key":"workspace_opportunities","name":_ ("Opportunities"),"url":"/workspace/opportunities","icon":"fa-line-chart","sequence":20 },
            ],
            })
        return sections 

    @api .model 
    def _extension_dashboard (self ,partner ):
        widgets =list (super ()._extension_dashboard (partner )or [])
        if not self ._model_available ("crm.lead"):
            return widgets 
        Lead =self .env ["crm.lead"]
        if "partner_assigned_id"not in Lead ._fields :
            return widgets 
        if Lead .has_access ("read"):
            count =Lead .search_count (self ._lead_domain (partner ,"opportunity"))
            if count :
                widgets .append ({
                "key":"opportunities",
                "title":_ ("Opportunities"),
                "value":count ,
                "subtitle":_ ("Assigned reseller opportunities"),
                "url":"/workspace/opportunities",
                "sequence":45 ,
                })
        return widgets 
