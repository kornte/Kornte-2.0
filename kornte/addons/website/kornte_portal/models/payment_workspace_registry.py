from kornte import _ ,api ,models 


class PaymentPartnerWorkspace (models .AbstractModel ):
    _inherit ="portal.workspace.registry"

    @api .model 
    def _token_domain (self ,partner ):
        return [
        ("partner_id.commercial_partner_id","=",partner .commercial_partner_id .id ),
        ("active","=",True ),
        ]

    @api .model 
    def _extension_navigation (self ,partner ):
        sections =list (super ()._extension_navigation (partner )or [])
        if not self ._model_available ("payment.token"):
            return sections 
        sections .append ({
        "key":"payments",
        "name":_ ("Payments"),
        "icon":"fa-credit-card",
        "sequence":35 ,
        "items":[
        {"key":"workspace_payment_methods","name":_ ("Payment Methods"),"url":"/my/payment_method","icon":"fa-credit-card-alt","sequence":10 },
        ],
        })
        return sections 
