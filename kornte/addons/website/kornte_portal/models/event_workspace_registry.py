from kornte import _ ,api ,models 


class EventPartnerWorkspace (models .AbstractModel ):
    _inherit ="portal.workspace.registry"

    @api .model 
    def _registration_domain (self ,partner ):
        if partner .email :
            return ["|",("partner_id","=",partner .id ),("email","=ilike",partner .email )]
        return [("partner_id","=",partner .id )]

    @api .model 
    def _extension_navigation (self ,partner ):
        sections =list (super ()._extension_navigation (partner )or [])
        if not self ._model_available ("event.registration"):
            return sections 
        Registration =self .env ["event.registration"]
        if Registration .has_access ("read"):
            sections .append ({
            "key":"events",
            "name":_ ("Events"),
            "icon":"fa-calendar",
            "sequence":55 ,
            "items":[
            {"key":"workspace_events","name":_ ("My Registrations"),"url":"/workspace/events","icon":"fa-ticket","sequence":10 },
            ],
            })
        return sections 

    @api .model 
    def _extension_dashboard (self ,partner ):
        widgets =list (super ()._extension_dashboard (partner )or [])
        if not self ._model_available ("event.registration"):
            return widgets 
        count =self .env ["event.registration"].sudo ().search_count (self ._registration_domain (partner ))
        if count :
            widgets .append ({
            "key":"events",
            "title":_ ("Event Registrations"),
            "value":count ,
            "subtitle":_ ("Your registrations and tickets"),
            "url":"/workspace/events",
            "sequence":55 ,
            })
        return widgets 
