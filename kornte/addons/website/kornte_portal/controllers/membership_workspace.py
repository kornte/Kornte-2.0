import base64 
from kornte import _ ,fields ,http 
from werkzeug.exceptions import NotFound
from kornte .exceptions import UserError 
from kornte .http import request 
from kornte .addons .website .kornte_portal .controllers .workspace import PartnerWorkspace 

MAX_DOCUMENT_SIZE =15 *1024 *1024 


class MembershipWorkspace (PartnerWorkspace ):

    def _member (self ):
        if "membership.member" not in request .env .registry .models:
            raise NotFound()
        partner =request .env .user .partner_id 
        return request .env ["membership.member"].sudo ().search ([("partner_id","child_of",partner .commercial_partner_id .id )],limit =1 )

    def _member_values (self ,page_key ,**extra ):
        member =self ._member ()
        values =self ._workspace_values (page_key ,member =member )
        values .update (extra )
        return values 

    @http .route ("/workspace/membership",type ="http",auth ="user",website =False )
    def membership_overview (self ,**kw ):
        member =self ._member ()
        if not member :return request .redirect ("/workspace/membership/apply")
        invoices =member .invoice_ids .sorted (lambda x :x .invoice_date or fields .Date .today (),reverse =True )[:5 ]
        documents =member .document_ids .sorted (lambda x :x .id ,reverse =True )[:5 ]
        return request .render ("website.membership_overview",self ._member_values ("membership_overview",invoices =invoices ,documents =documents ))

    @http .route ("/workspace/membership/apply",type ="http",auth ="user",website =False ,methods =["GET","POST"],csrf =True )
    def membership_apply (self ,**post ):
        if self ._member ():return request .redirect ("/workspace/membership")
        categories =request .env ["membership.category"].sudo ().search ([("active","=",True ),("company_id","=",request .env .company .id )])
        error =False 
        if request .httprequest .method =="POST":
            category =categories .filtered (lambda c :str (c .id )==str (post .get ("category_id")))[:1 ]
            if not category :
                error =_ ("Select a valid membership category.")
            else :
                request .env ["membership.member"].sudo ().create ({"partner_id":request .env .user .partner_id .id ,"category_id":category .id ,"company_id":category .company_id .id ,"state":"submitted","notes":post .get ("notes")or False })
                return request .redirect ("/workspace/membership?applied=1")
        return request .render ("website.membership_apply",self ._member_values ("membership_application",categories =categories ,error =error ))

    @http .route ("/workspace/membership/renewals",type ="http",auth ="user",website =False )
    def membership_renewals (self ,**kw ):
        member =self ._member ()
        if not member :return request .redirect ("/workspace/membership/apply")
        return request .render ("website.membership_renewals",self ._member_values ("membership_renewals",renewals =member .renewal_ids .sorted (lambda r :r .id ,reverse =True ),invoices =member .invoice_ids .sorted (lambda r :r .id ,reverse =True )))

    @http .route ("/workspace/membership/renew",type ="http",auth ="user",website =False ,methods =["POST"],csrf =True )
    def membership_renew (self ,**post ):
        member =self ._member ()
        if not member or member .state not in ("approved","active","grace","expired"):
            return request .redirect ("/workspace/membership/renewals?error=1")
        existing =member .renewal_ids .filtered (lambda r :r .state in ("draft","invoiced"))[:1 ]
        if existing :
            return request .redirect ("/workspace/membership/renewals?existing=1")
        renewal =request .env ["membership.renewal"].sudo ().create ({"member_id":member .id })
        try :
            renewal .action_create_invoice ()
        except UserError :
            return request .redirect ("/workspace/membership/renewals?configuration_error=1")
        return request .redirect ("/workspace/membership/renewals?created=1")

    @http .route ("/workspace/membership/card",type ="http",auth ="user",website =False )
    def membership_card (self ,**kw ):
        member =self ._member ()
        if not member :return request .redirect ("/workspace/membership/apply")
        card =member .card_ids .filtered (lambda c :c .state =="active")[:1 ]
        return request .render ("website.membership_card",self ._member_values ("membership_card",card =card ))

    @http .route ("/workspace/membership/documents",type ="http",auth ="user",website =False )
    def membership_documents (self ,**kw ):
        member =self ._member ()
        if not member :return request .redirect ("/workspace/membership/apply")
        return request .render ("website.membership_documents",self ._member_values ("membership_documents",documents =member .document_ids .sorted (lambda d :d .id ,reverse =True )))

    @http .route ("/workspace/membership/documents/upload",type ="http",auth ="user",website =False ,methods =["POST"],csrf =True )
    def membership_document_upload (self ,**post ):
        member =self ._member ();upload =request .httprequest .files .get ("document")
        if not member or not upload or not upload .filename :return request .redirect ("/workspace/membership/documents?error=1")
        raw =upload .read (MAX_DOCUMENT_SIZE +1 )
        if not raw or len (raw )>MAX_DOCUMENT_SIZE :return request .redirect ("/workspace/membership/documents?size_error=1")
        request .env ["membership.document"].sudo ().create ({
        "member_id":member .id ,"name":(post .get ("name")or upload .filename ).strip (),
        "document_type":post .get ("document_type")if post .get ("document_type")in dict (request .env ["membership.document"]._fields ["document_type"].selection )else "other",
        "attachment":base64 .b64encode (raw ),"filename":upload .filename ,
        "issue_date":post .get ("issue_date")or False ,"expiry_date":post .get ("expiry_date")or False ,
        })
        return request .redirect ("/workspace/membership/documents?uploaded=1")

    @http .route ("/workspace/membership/document/<int:document_id>/download",type ="http",auth ="user",website =False )
    def membership_document_download (self ,document_id ,**kw ):
        member =self ._member ();document =request .env ["membership.document"].sudo ().browse (document_id ).exists ()
        if not member or not document or document .member_id !=member :raise NotFound()
        return request .make_response (base64 .b64decode (document .attachment ),headers =[("Content-Type","application/octet-stream"),("Content-Disposition",f'attachment; filename="{document .filename or document .name }"')])

    @http .route ("/workspace/membership/cpd",type ="http",auth ="user",website =False )
    def membership_cpd (self ,**kw ):
        member =self ._member ()
        if not member :return request .redirect ("/workspace/membership/apply")
        entries =request .env ["membership.cpd.entry"].sudo ().search ([("member_id","=",member .id )],order ="activity_date desc")
        target =member .cpd_target or 0.0 ;progress =min (100 ,(member .cpd_points /target *100 ))if target else 100 
        return request .render ("website.membership_cpd",self ._member_values ("membership_cpd",entries =entries ,cpd_progress =progress ))

    @http .route ("/workspace/membership/cpd/submit",type ="http",auth ="user",website =False ,methods =["POST"],csrf =True )
    def membership_cpd_submit (self ,**post ):
        member =self ._member ();evidence =request .httprequest .files .get ("evidence")
        if not member :raise NotFound()
        try :points =float (post .get ("points")or 0 )
        except ValueError :points =0 
        if not post .get ("name")or not post .get ("activity_date")or points <=0 :return request .redirect ("/workspace/membership/cpd?error=1")
        vals ={"member_id":member .id ,"name":post ["name"].strip (),"activity_date":post ["activity_date"],"points":points ,"state":"submitted"}
        if evidence and evidence .filename :
            raw =evidence .read (MAX_DOCUMENT_SIZE +1 )
            if len (raw )<=MAX_DOCUMENT_SIZE :vals .update (evidence =base64 .b64encode (raw ),evidence_filename =evidence .filename )
        request .env ["membership.cpd.entry"].sudo ().create (vals )
        return request .redirect ("/workspace/membership/cpd?submitted=1")

    @http .route ("/workspace/membership/committees",type ="http",auth ="user",website =False )
    def membership_committees (self ,**kw ):
        member =self ._member ()
        if not member :return request .redirect ("/workspace/membership/apply")
        return request .render ("website.membership_committees",self ._member_values ("membership_committees",committee_lines =member .committee_membership_ids ))


class MembershipCardVerification (http .Controller ):
    @http .route ('/membership/verify/<string:token>',type ='http',auth ='public',website =True ,sitemap =False )
    def verify_card (self ,token ,**kwargs ):
    # Membership is an optional extension. Keep Kornte Portal installable
    # without it and return 404 if the membership addon is not installed.
        if 'membership.card'not in request .env .registry .models :
            raise NotFound()
        card =request .env ['membership.card'].sudo ().search ([('token','=',token )],limit =1 )
        return request .render ('website.membership_card_verify',{'card':card })
