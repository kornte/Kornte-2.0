import logging 

from kornte import SUPERUSER_ID ,_ ,http 
from kornte .exceptions import AccessError ,MissingError 
from kornte .http import request 
from werkzeug.exceptions import NotFound

from kornte .addons .website .kornte_portal .controllers .workspace import PartnerWorkspace 
from kornte .addons .portal .controllers .portal import pager as portal_pager 

_logger =logging .getLogger (__name__ )


class AccountWorkspace (PartnerWorkspace ):
    @staticmethod 
    def _kornte_portal_document_url (invoice ,download =False ):
        """Return the unified branded report URL when Stationery is installed.

        Portal invoices must not use ``_get_invoice_legal_documents_all`` or
        ``account.account_invoices`` here: those paths can serve a stored/native
        the platform PDF and therefore bypass the configured Stationery design.
        """
        report =invoice .env .ref (
        'doc_design.action_report_financial_document_a4',
        raise_if_not_found =False ,
        )
        template_getter =getattr (invoice ,'_kornte_document_template',None )
        template =template_getter ()if template_getter else False 
        if not report or not template :
            return False 
        paper_format =template .paper_format or 'a4'
        if paper_format not in ('a4','a5','thermal80'):
            paper_format ='a4'
        route ='/doc_design/document/financial_%s/%s'%(
        paper_format ,invoice .id ,
        )
        return '%s?download=1'%route if download else '%s?preview=html'%route 

    @http .route (["/workspace/invoices","/workspace/invoices/page/<int:page>"],type ="http",auth ="user",website =False )
    def workspace_invoices (self ,page =1 ,date_begin =None ,date_end =None ,sortby =None ,filterby =None ,**kw ):
        if "account.move" not in request .env .registry .models or not hasattr (self ,"_prepare_my_invoices_values"):
            raise NotFound()
        values =self ._prepare_my_invoices_values (
        page ,date_begin ,date_end ,sortby ,filterby ,url ="/workspace/invoices"
        )
        pager =portal_pager (**values ["pager"])
        invoices =values ["invoices"](pager ["offset"])
        request .session ["my_invoices_history"]=[entry ["invoice"].id for entry in invoices ][:100 ]
        return self ._workspace_render (
        "website.workspace_invoices",
        "workspace_invoices",
        _ ("Invoices & Bills"),
        invoice_entries =invoices ,
        pager =pager ,
        filterby =values ["filterby"],
        searchbar_filters =values ["searchbar_filters"],
        overdue_invoice_count =values ["overdue_invoice_count"],
        )

    @http .route (["/workspace/invoices/<int:invoice_id>"],type ="http",auth ="user",website =False ,methods =["GET","POST"],csrf =True )
    def workspace_invoice_detail (self ,invoice_id ,report_type =None ,download =False ,**kw ):
        if "account.move" not in request .env .registry .models:
            raise NotFound()
        try :
            invoice =self ._document_check_access ("account.move",invoice_id )
        except (AccessError ,MissingError ):
            raise NotFound()
        if report_type in ("html","pdf","text"):
            if report_type in ("html","pdf")and invoice .state =="posted":
                branded_url =self ._kornte_portal_document_url (
                invoice ,download =(report_type =="pdf"and download ),
                )
                if branded_url :
                    return request .redirect (branded_url )
            partner_report =False 
            if "invoice_template_pdf_report_id"in invoice .partner_id ._fields :
                partner_report =invoice .partner_id .invoice_template_pdf_report_id 
            report_ref =partner_report .report_name if partner_report and partner_report .report_name else "account.account_invoices"
            return self ._show_report (
            model =invoice ,
            report_type =report_type ,
            report_ref =report_ref ,
            download =download ,
            )

        error =False 
        if request .httprequest .method =="POST":
            body =(kw .get ("message_body")or "").strip ()
            if body :
                try :
                    author =request .env .user .partner_id 
                    invoice .sudo ().with_user (SUPERUSER_ID ).with_context (
                    mail_create_nosubscribe =True ,
                    mail_auto_subscribe_no_notify =True ,
                    mail_notify_force_send =False ,
                    ).message_post (
                    body =body ,
                    author_id =author .id ,
                    message_type ="comment",
                    subtype_xmlid ="mail.mt_comment",
                    partner_ids =[],
                    )
                    return request .redirect ("/workspace/invoices/%s?msg_sent=1"%invoice .id )
                except Exception :
                    _logger .exception ("Unable to post message on invoice %s",invoice_id )
                    error =_ ("Your message could not be sent. Please try again.")
            else :
                error =_ ("Please enter a message before sending.")

        invoice_messages =invoice .sudo ().message_ids .filtered (
        lambda m :m .message_type in ("comment","email")and not m .subtype_id .internal 
        ).sorted ("date")

        return self ._workspace_render (
        "website.workspace_invoice_detail",
        "workspace_invoices",
        invoice .name ,
        invoice =invoice ,
        invoice_messages =invoice_messages ,
        branded_preview_url =self ._kornte_portal_document_url (invoice ),
        branded_download_url =self ._kornte_portal_document_url (invoice ,download =True ),
        error =error ,
        )
