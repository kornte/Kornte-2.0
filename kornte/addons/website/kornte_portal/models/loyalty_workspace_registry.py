from kornte import _ ,api ,fields ,models 


class LoyaltyPartnerWorkspace (models .AbstractModel ):
    _inherit ="portal.workspace.registry"

    @api .model 
    def _card_domain (self ,partner ):
        return [
        ("partner_id","=",partner .id ),
        ("program_id.active","=",True ),
        ("program_id.program_type","in",("loyalty","ewallet")),
        "|",
        ("expiration_date",">=",fields .Date .today ()),
        ("expiration_date","=",False ),
        ]

    @api .model 
    def _extension_navigation (self ,partner ):
        sections =list (super ()._extension_navigation (partner )or [])
        if not self ._model_available ("loyalty.card"):
            return sections 
        count =self .env ["loyalty.card"].sudo ().search_count (self ._card_domain (partner ))
        if count :
            sections .append ({
            "key":"loyalty",
            "name":_ ("Rewards"),
            "icon":"fa-gift",
            "sequence":60 ,
            "items":[
            {"key":"workspace_loyalty","name":_ ("Loyalty & Wallets"),"url":"/workspace/loyalty","icon":"fa-star","sequence":10 },
            ],
            })
        return sections 

    @api .model 
    def _extension_dashboard (self ,partner ):
        widgets =list (super ()._extension_dashboard (partner )or [])
        if not self ._model_available ("loyalty.card"):
            return widgets 
        count =self .env ["loyalty.card"].sudo ().search_count (self ._card_domain (partner ))
        if count :
            widgets .append ({
            "key":"loyalty",
            "title":_ ("Loyalty & Wallets"),
            "value":count ,
            "subtitle":_ ("Active cards"),
            "url":"/workspace/loyalty",
            "sequence":60 ,
            })
        return widgets 
