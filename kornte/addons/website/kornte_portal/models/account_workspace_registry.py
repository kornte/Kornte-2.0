from kornte import _ ,api ,fields ,models 


class AccountPartnerWorkspace (models .AbstractModel ):
    _inherit ="portal.workspace.registry"

    @api .model 
    def _invoice_domain (self ):
        return [
        ("state","not in",("cancel","draft")),
        ("move_type","in",("out_invoice","out_refund","in_invoice","in_refund","out_receipt","in_receipt")),
        ]

    @api .model 
    def _extension_navigation (self ,partner ):
        sections =list (super ()._extension_navigation (partner )or [])
        if not self ._model_available ("account.move"):
            return sections 
        Move =self .env ["account.move"]
        if Move .has_access ("read"):
            sections .append ({
            "key":"finance",
            "name":_ ("Finance"),
            "icon":"fa-credit-card",
            "sequence":30 ,
            "items":[
            {"key":"workspace_invoices","name":_ ("Invoices & Bills"),"url":"/my/invoices","icon":"fa-file-text-o","sequence":10 },
            ],
            })
        return sections 

    @api .model 
    def _extension_dashboard (self ,partner ):
        widgets =list (super ()._extension_dashboard (partner )or [])
        if not self ._model_available ("account.move"):
            return widgets 
        Move =self .env ["account.move"]
        if not Move .has_access ("read"):
            return widgets 
        domain =self ._invoice_domain ()
        count =Move .search_count (domain )
        if count :
            overdue =Move .search_count (domain +[
            ("move_type","in",("out_invoice","out_receipt")),
            ("payment_state","not in",("paid","reversed","blocked")),
            ("invoice_date_due","<",fields .Date .today ()),
            ])
            widgets .append ({
            "key":"invoices",
            "title":_ ("Invoices & Bills"),
            "value":count ,
            "subtitle":_ ("%s overdue")%overdue if overdue else _ ("No overdue invoices"),
            "url":"/my/invoices",
            "sequence":30 ,
            })
        return widgets 
