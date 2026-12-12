from kornte import api ,models ,_ 


class MembershipWorkspaceRegistry (models .AbstractModel ):
    _inherit ="portal.workspace.registry"

    @api .model 
    def _member (self ,partner ):
        if not self ._model_available ("membership.member"):
            return self .env ["res.partner"].browse ()
        return self .env ["membership.member"].sudo ().search ([("partner_id","child_of",partner .commercial_partner_id .id )],limit =1 )

    @api .model 
    def _suite_items (self ):
        items =[]
        optional =(
        ("rt.training.program","membership_learning",_ ("Learning"),"/workspace/learning","fa-graduation-cap"),
        ("event.event","membership_events",_ ("Events & Conferences"),"/workspace/events","fa-calendar"),
        ("membership.certification.scheme","membership_certification",_ ("Certification"),"/workspace/learning/transcripts","fa-certificate"),
        ("membership.accreditation.application","membership_accreditation",_ ("Accreditation"),"/workspace/learning/badges","fa-check-circle"),
        ("rt.research.program","membership_research",_ ("Research"),"/research/publications","fa-flask"),
        ("membership.mobile.token","membership_mobile",_ ("Mobile Access"),"/workspace/security","fa-mobile"),
        )
        for model_name ,key ,label ,url ,icon in optional :
            if self ._model_available (model_name )and self .env [model_name ].has_access ("read"):
                items .append ({"key":key ,"name":label ,"url":url ,"icon":icon ,"sequence":70 +len (items )})
        return items 

    @api .model 
    def _extension_navigation (self ,partner ):
        result =super ()._extension_navigation (partner )
        if not self ._model_available ("membership.member"):
            return result 
        member =self ._member (partner )
        suite_items =self ._suite_items ()
        if not member :
            return result +[{
            "key":"membership_apply","name":_ ("Membership"),"icon":"fa-id-card-o","sequence":20 ,
            "items":[{"key":"membership_application","name":_ ("Apply for Membership"),"url":"/workspace/membership/apply","icon":"fa-pencil-square-o","sequence":10 }]+suite_items ,
            }]
        return result +[{
        "key":"membership","name":_ ("Membership"),"icon":"fa-id-card-o","sequence":20 ,
        "items":[
        {"key":"membership_overview","name":_ ("Overview"),"url":"/workspace/membership","icon":"fa-dashboard","sequence":10 },
        {"key":"membership_renewals","name":_ ("Renewals & Payments"),"url":"/workspace/membership/renewals","icon":"fa-refresh","sequence":20 },
        {"key":"membership_card","name":_ ("Membership Card"),"url":"/workspace/membership/card","icon":"fa-credit-card","sequence":30 },
        {"key":"membership_documents","name":_ ("Documents"),"url":"/workspace/membership/documents","icon":"fa-folder-open-o","sequence":40 },
        {"key":"membership_cpd","name":_ ("CPD"),"url":"/workspace/membership/cpd","icon":"fa-graduation-cap","sequence":50 },
        {"key":"membership_committees","name":_ ("Committees"),"url":"/workspace/membership/committees","icon":"fa-users","sequence":60 },
        ]+suite_items ,
        }]

    @api .model 
    def _extension_dashboard (self ,partner ):
        result =super ()._extension_dashboard (partner )
        if not self ._model_available ("membership.member"):
            return result 
        member =self ._member (partner )
        if not member :
            return result +[{"key":"membership_apply","title":_ ("Membership"),"value":_ ("Not yet a member"),"text":_ ("Submit an application from your workspace."),"url":"/workspace/membership/apply","icon":"fa-id-card-o","span":2 ,"sequence":20 }]
        open_balance =sum (member .invoice_ids .filtered (lambda m :m .state =="posted"and m .payment_state not in ("paid","reversed")).mapped ("amount_residual"))
        return result +[
        {"key":"membership_status","title":_ ("Membership status"),"value":dict (member ._fields ["state"].selection ).get (member .state ,member .state ),"text":member .member_number ,"url":"/workspace/membership","icon":"fa-id-card-o","sequence":20 },
        {"key":"membership_expiry","title":_ ("Days to expiry"),"value":member .days_to_expiry if member .expiry_date else "—","text":member .expiry_date or _ ("No expiry date"),"url":"/workspace/membership/renewals","icon":"fa-calendar","sequence":21 },
        {"key":"membership_cpd","title":_ ("CPD progress"),"value":f"{member .cpd_points :g} / {member .cpd_target :g}","text":_ ("Compliant")if member .cpd_compliant else _ ("Points still required"),"url":"/workspace/membership/cpd","icon":"fa-graduation-cap","sequence":22 },
        {"key":"membership_balance","title":_ ("Outstanding balance"),"value":f"{member .company_id .currency_id .symbol or ''} {open_balance :,.2f}","text":_ ("Posted membership invoices"),"url":"/workspace/membership/renewals","icon":"fa-money","sequence":23 },
        ]

    @api .model 
    def _extension_quick_actions (self ,partner ):
        result =super ()._extension_quick_actions (partner )
        if not self ._model_available ("membership.member"):
            return result 
        member =self ._member (partner )
        if member :
            return result +[
            {"key":"membership_upload","name":_ ("Upload document"),"url":"/workspace/membership/documents","icon":"fa-upload","sequence":20 },
            {"key":"membership_renew","name":_ ("Renew membership"),"url":"/workspace/membership/renewals","icon":"fa-refresh","sequence":21 },
            ]
        return result +[{"key":"membership_apply","name":_ ("Apply for membership"),"url":"/workspace/membership/apply","icon":"fa-pencil","sequence":20 }]
