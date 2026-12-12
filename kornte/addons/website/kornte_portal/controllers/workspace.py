import base64 
import binascii 
import logging 
import re 

from kornte import SUPERUSER_ID ,_ ,http 
from kornte .exceptions import AccessDenied ,UserError 
from kornte .http import request 
from kornte .tools .misc import format_datetime as _format_datetime_tool 
from kornte .addons .portal .controllers .portal import CustomerPortal 

_logger =logging .getLogger (__name__ )

MAX_IMAGE_SIZE =5 *1024 *1024 
ALLOWED_IMAGE_TYPES ={"image/jpeg","image/png","image/webp"}


def _group_by (recordset ,model_field ,id_field ):
    """Yield (model_name, [res_id, ...]) pairs grouped from a recordset."""
    groups ={}
    for rec in recordset :
        model =rec [model_field ]
        res_id =rec [id_field ]
        groups .setdefault (model ,[]).append (res_id )
    return groups .items ()


class PartnerWorkspace (CustomerPortal ):
    """Authenticated Kornte Portal frontend.

    The workspace deliberately renders its own root document. It does not call
    ``website.layout``, ``portal.portal_layout`` or ``web.frontend_layout``.
    It reuses the platform's frontend asset bundle and authentication while keeping
    workspace layout responsibilities local to this module.
    """

    def _safe_partner_value (self ,partner ,field_name ,default =False ):
        if field_name not in partner ._fields :
            return default 
        value =partner [field_name ]
        return value if value not in (None ,False )else default 

    def _selection_options (self ,record ,field_name ):
        field =record ._fields .get (field_name )
        if not field or not getattr (field ,"selection",None ):
            return []
        selection =field .selection 
        if callable (selection ):
            selection =selection (record .env )
        return list (selection or [])

    def _profile_view_model (self ,partner ):
        country =self ._safe_partner_value (partner ,"country_id",False )
        return {
        "name":self ._safe_partner_value (partner ,"name",""),
        "email":self ._safe_partner_value (partner ,"email",""),
        "phone":self ._safe_partner_value (partner ,"phone",""),
        "mobile":self ._safe_partner_value (partner ,"mobile",""),
        "street":self ._safe_partner_value (partner ,"street",""),
        "street2":self ._safe_partner_value (partner ,"street2",""),
        "city":self ._safe_partner_value (partner ,"city",""),
        "zip":self ._safe_partner_value (partner ,"zip",""),
        "country_name":country .name if country else "",
        "title":self ._safe_partner_value (partner ,"workspace_title",""),
        "bio":self ._safe_partner_value (partner ,"workspace_bio",""),
        "directory_visible":bool (self ._safe_partner_value (partner ,"workspace_directory_visible",False )),
        "notify_email":bool (self ._safe_partner_value (partner ,"workspace_notify_email",False )),
        "notify_sms":bool (self ._safe_partner_value (partner ,"workspace_notify_sms",False )),
        "notify_whatsapp":bool (self ._safe_partner_value (partner ,"workspace_notify_whatsapp",False )),
        "theme":self ._safe_partner_value (partner ,"workspace_theme","system"),
        "accent":self ._safe_partner_value (partner ,"workspace_accent","indigo"),
        "theme_options":self ._selection_options (partner ,"workspace_theme"),
        "accent_options":self ._selection_options (partner ,"workspace_accent"),
        "avatar_128":self ._safe_partner_value (partner ,"avatar_128",False ),
        "avatar_256":self ._safe_partner_value (partner ,"avatar_256",False ),
        }

    def _workspace_brand (self ):
        company =request .env .company 
        website =False 
        if "website"in request .env :
            try :
                website =request .env ["website"].sudo ().get_current_website ()
            except Exception :
                _logger .debug ("No active website could be resolved for Kornte Portal",exc_info =True )

        company_name =company .name or _ ("My Workspace")
        website_name =website .name if website and website .name else company_name 
        favicon_url ="/web/image/res.company/%s/favicon"%company .id if "favicon"in company ._fields else "/web/static/img/favicon.ico"
        logo_url ="/web/image/res.company/%s/logo"%company .id 
        website_url ="/"
        edit_website_url ="%s%s"%(website_url ,"&enable_editor=1"if "?"in website_url else "?enable_editor=1")
        return {
        "name":website_name ,
        "company_name":company_name ,
        "logo_url":logo_url ,
        "favicon_url":favicon_url ,
        "website_url":website_url ,
        "edit_website_url":edit_website_url ,
        "backend_url":"/kornte",
        }


    def _read_workspace_parameter (self ,name ,default =None ):
        company =request .env .company 
        params =request .env ["ir.config_parameter"].sudo ()
        value =params .get_param (f"user_portal.company_{company .id }.{name }")
        return default if value in (None ,"")else value 

    def _workspace_values (self ,page_key ="workspace_home",**extra ):
        partner =request .env .user .partner_id 
        registry =request .env ["portal.workspace.registry"]
        profile =self ._profile_view_model (partner )
        lang =request .env .lang or request .env .context .get ("lang")or "en_US"

        def format_datetime (dt ,dt_format ="medium",tz =False ):
            """Wrap kornte's format_datetime for use inside QWeb templates."""
            if not dt :
                return ""
            try :
                return _format_datetime_tool (request .env ,dt ,dt_format =dt_format ,lang_code =lang )
            except Exception :
                try :
                    return dt .strftime ("%Y-%m-%d %H:%M")
                except Exception :
                    return str (dt )

        values ={
        "partner":partner ,
        "workspace_profile":profile ,
        "workspace_navigation":registry .with_context (workspace_page_key =page_key ).get_navigation (partner ),
        "workspace_widgets":registry .get_dashboard (partner ),
        "workspace_quick_actions":registry .get_quick_actions (partner ),
        "workspace_page_key":page_key ,
        "page_name":page_key ,
        # The shell prints the page title in its top bar; a page that sets none leaves the bar
        # to the user chip alone.
        "workspace_title":"",
        "workspace_is_public":False,
        "workspace_is_internal":request .env .user .has_group ("base.group_user"),
        "workspace_can_edit_website":request .env .user .has_group ("website.group_website_designer")or request .env .user .has_group ("website.group_website_restricted_editor"),
        "workspace_company":request .env .company ,
        "workspace_brand":self ._workspace_brand (),
        "workspace_privacy_policy_url":self ._read_workspace_parameter ("workspace_privacy_policy_url","/privacy-policy"),
        "workspace_terms_conditions_url":self ._read_workspace_parameter ("workspace_terms_conditions_url","/terms-conditions"),
        # QWeb does not treat an absent variable as false.  Every shared
        # workspace template may display an error banner, so provide a
        # harmless default on successful GET requests and redirects.
        "error":False ,
        # Date formatting helper — portal's format_datetime is not
        # auto-injected outside portal layouts, so we provide it here.
        "format_datetime":format_datetime ,
        }
        values .update (extra )
        return values 

    def _workspace_render (self ,template ,page_key ,workspace_title ,**values ):
        """Render an installed application's page inside the shared workspace."""
        return request .render (
        template ,
        self ._workspace_values (
        page_key ,
        workspace_title =workspace_title ,
        **values ,
        ),
        )

    def _redirect_with_query (self ,target ):
        query =request .httprequest .query_string .decode ()
        return request .redirect (target +(("?"+query )if query else ""),code =302 )

    # The role-aware user portal is the primary account dashboard. Native
    # document/account routes remain available and use the same shared shell.
    @http .route (["/my","/my/home"],type ="http",auth ="user",website =True )
    def home (self ,**kw ):
        partner =request .env .user .partner_id
        registry =request .env ["portal.workspace.registry"]
        return request .render (
        "website.account_home",
        self ._workspace_values ("account_home",**registry .get_account_page (partner )),
        )

    @http .route (["/workspace"],type ="http",auth ="user",website =False )
    def workspace_root (self ,**kw ):
        return request .redirect ("/my")

    def _workspace_conversations (self ):
        partner =request .env .user .partner_id .commercial_partner_id 
        return request .env ["partner.workspace.communication"].sudo ().search ([
        ("partner_id","child_of",partner .id ),
        ],order ="last_message_date desc, id desc")

    def _post_workspace_message (self ,conversation ,body ):
        """Post a workspace message with an explicit technical identity.

        A portal user is allowed to create a conversation, but the platform's chatter
        internals can attempt operations which are restricted to internal
        users.  Posting the message as the service user while explicitly
        retaining the signed-in partner as author keeps the conversation in
        normal backend chatter without exposing Portal or raising a 500 page.
        """
        author =request .env .user .partner_id 
        try :
            conversation =conversation .sudo ().with_user (SUPERUSER_ID ).with_context (
            mail_create_nosubscribe =True ,
            mail_auto_subscribe_no_notify =True ,
            mail_notify_force_send =False ,
            )
            conversation .message_post (
            body =body ,
            author_id =author .id ,
            message_type ="comment",
            subtype_xmlid ="mail.mt_comment",
            partner_ids =[],
            )
            return True 
        except Exception :
            _logger .exception ("Unable to post a Kornte Portal message")
            return False 

    @staticmethod 
    def _portal_document_label (message ):
        """Return a human label; never fall back to an ORM model or temporary ID."""
        label =(message .record_name or "").strip ()
        if (
        not label 
        or "NewId_"in label 
        or re .fullmatch (r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+",label )
        ):
            return _ ("Related record")
        return label 

    def _partner_document_messages (self ):
        """Return recent mail.message records visible to the current partner.

        Fetches comment/email messages on documents (account.move, sale.order,
        helpdesk.ticket, project.task, etc.) where the partner is either a
        follower or the author.  Results are returned newest-first up to 100
        entries so the messages page loads quickly.
        """
        partner =request .env .user .partner_id 
        commercial =partner .commercial_partner_id 
        partner_ids =(partner |commercial ).ids 

        # mail.followers: documents this partner is following
        Follower =request .env ["mail.followers"].sudo ()
        followers =Follower .search ([
        ("res_model","!=","partner.workspace.communication"),
        ("partner_id","in",partner_ids ),
        ])

        # Collect (model, res_id) pairs from follower records
        domain_clauses =[]
        for model ,res_ids in _group_by (followers ,"res_model","res_id"):
            domain_clauses .append (("&",("model","=",model ),("res_id","in",res_ids )))

        if not domain_clauses :
        # Fallback: messages authored by the partner on any document
            domain_clauses =[("author_id","in",partner_ids )]

            # Build OR domain across all (model, res_id) pairs
        msg_domain =[
        ("message_type","in",("comment","email")),
        ("subtype_id.internal","=",False ),
        ]
        if len (domain_clauses )==1 :
            msg_domain +=list (domain_clauses [0 ])if isinstance (domain_clauses [0 ],(list ,tuple ))else [domain_clauses [0 ]]
        else :
            or_domain =["|"]*(len (domain_clauses )-1 )
            for clause in domain_clauses :
                if isinstance (clause ,(list ,tuple )):
                    or_domain +=list (clause )
                else :
                    or_domain .append (clause )
            msg_domain +=or_domain 

        try :
            messages =request .env ["mail.message"].sudo ().search (
            msg_domain ,
            order ="date desc",
            limit =100 ,
            )
        except Exception :
            _logger .exception ("Unable to fetch partner document messages")
            messages =request .env ["mail.message"].sudo ().browse ()

        return messages 

    @http .route (["/workspace/discuss","/workspace/messages"],type ="http",auth ="user",website =False ,methods =["GET"])
    def workspace_messages (self ,**kw ):
        """Legacy standalone messages hub retired in v6.0.0.
        All historical mail.message records remain preserved inside contextual
        record chatter (invoices, orders, projects, tasks, tickets).
        """
        return request .redirect ("/my",code =302 )

    @http .route (["/workspace/messages/<int:conversation_id>"],type ="http",auth ="user",website =False ,methods =["GET","POST"],csrf =True )
    def workspace_message_detail (self ,conversation_id ,**post ):
    # Legacy detail route: redirect to the messages hub
        return request .redirect ("/my",code =302 )

    @http .route (["/my/profile"],type ="http",auth ="user",website =False )
    def legacy_profile_redirect (self ,**kw ):
        return self ._redirect_with_query ("/workspace/profile")

    @http .route (["/workspace/profile"],type ="http",auth ="user",website =False ,methods =["GET","POST"],csrf =True )
    def workspace_profile (self ,**post ):
        partner =request .env .user .partner_id 
        error =False 
        if request .httprequest .method =="POST":
            try :
                vals ={}
                submitted ={
                "name":(post .get ("name")or self ._safe_partner_value (partner ,"name","")).strip (),
                "workspace_title":(post .get ("workspace_title")or "").strip (),
                "workspace_bio":(post .get ("workspace_bio")or "").strip (),
                "phone":(post .get ("phone")or "").strip (),
                "mobile":(post .get ("mobile")or "").strip (),
                "workspace_directory_visible":post .get ("workspace_directory_visible")=="on",
                "workspace_notify_email":post .get ("workspace_notify_email")=="on",
                "workspace_notify_sms":post .get ("workspace_notify_sms")=="on",
                "workspace_notify_whatsapp":post .get ("workspace_notify_whatsapp")=="on",
                }
                if not submitted ["name"]:
                    raise UserError (_ ("Name is required."))
                vals .update ({key :value for key ,value in submitted .items ()if key in partner ._fields })
                camera_used =self ._consume_image ("avatar_camera",vals ,partner ,"image_1920",None )
                if not camera_used :
                    self ._consume_image ("avatar",vals ,partner ,"image_1920",None )
                self ._consume_image ("cover",vals ,partner ,"workspace_cover_image","workspace_cover_filename")
                self ._consume_image ("signature",vals ,partner ,"workspace_signature","workspace_signature_filename")
                drawn_signature =(post .get ("drawn_signature")or "").strip ()
                if drawn_signature and "workspace_signature"in partner ._fields :
                    vals ["workspace_signature"]=self ._decode_data_image (drawn_signature )
                    if "workspace_signature_filename"in partner ._fields :
                        vals ["workspace_signature_filename"]="drawn-signature.png"
                if post .get ("remove_avatar")=="1"and "image_1920"in partner ._fields :
                    vals ["image_1920"]=False 
                if post .get ("remove_cover")=="1":
                    if "workspace_cover_image"in partner ._fields :
                        vals ["workspace_cover_image"]=False 
                    if "workspace_cover_filename"in partner ._fields :
                        vals ["workspace_cover_filename"]=False 
                if post .get ("remove_signature")=="1":
                    if "workspace_signature"in partner ._fields :
                        vals ["workspace_signature"]=False 
                    if "workspace_signature_filename"in partner ._fields :
                        vals ["workspace_signature_filename"]=False 
                if vals :
                    partner .sudo ().write (vals )
                return request .redirect ("/workspace/profile?updated=1")
            except (UserError ,ValueError ,binascii .Error )as exc :
                error =str (exc )
            except Exception :
                _logger .exception ("Unable to update Kornte Portal profile")
                error =_ ("The profile could not be updated. Please try again.")
        return request .render ("website.workspace_profile",self ._workspace_values ("workspace_profile",error =error ))

    def _consume_image (self ,upload_key ,vals ,partner ,binary_field ,filename_field ):
        if binary_field not in partner ._fields :
            return False 
        upload =request .httprequest .files .get (upload_key )
        if not upload or not upload .filename :
            return False 
        raw =upload .read (MAX_IMAGE_SIZE +1 )
        if len (raw )>MAX_IMAGE_SIZE :
            raise UserError (_ ("Images must be 5 MB or smaller."))
        if upload .mimetype not in ALLOWED_IMAGE_TYPES :
            raise UserError (_ ("Only JPG, PNG and WebP images are accepted."))
        vals [binary_field ]=base64 .b64encode (raw )
        if filename_field and filename_field in partner ._fields :
            vals [filename_field ]=upload .filename 
        return True 

    def _decode_data_image (self ,data_url ):
        if not data_url .startswith ("data:image/png;base64,"):
            raise UserError (_ ("The drawn signature format is invalid."))
        raw =base64 .b64decode (data_url .split (",",1 )[1 ],validate =True )
        if not raw or len (raw )>MAX_IMAGE_SIZE :
            raise UserError (_ ("The drawn signature is invalid or too large."))
        return base64 .b64encode (raw )

    @http .route (["/my/preferences"],type ="http",auth ="user",website =False )
    def legacy_preferences_redirect (self ,**kw ):
        return self ._redirect_with_query ("/workspace/preferences")

    @http .route (["/workspace/preferences"],type ="http",auth ="user",website =False ,methods =["GET","POST"],csrf =True )
    def workspace_preferences (self ,**post ):
        partner =request .env .user .partner_id 
        if request .httprequest .method =="POST":
            vals ={}
            theme =post .get ("workspace_theme")
            accent =post .get ("workspace_accent")
            allowed_theme =dict (self ._selection_options (partner ,"workspace_theme"))
            allowed_accent =dict (self ._selection_options (partner ,"workspace_accent"))
            if theme in allowed_theme and "workspace_theme"in partner ._fields :
                vals ["workspace_theme"]=theme 
            if accent in allowed_accent and "workspace_accent"in partner ._fields :
                vals ["workspace_accent"]=accent 
            if vals :
                partner .sudo ().write (vals )
            return request .redirect ("/workspace/preferences?updated=1")
        return request .render (
        "website.workspace_preferences",
        self ._workspace_values ("workspace_preferences"),
        )

    @http .route (["/workspace/addresses"],type ="http",auth ="user",website =False ,methods =["GET","POST"],csrf =True )
    def workspace_addresses (self ,**post ):
        partner =request .env .user .partner_id 
        error =False 
        if request .httprequest .method =="POST":
            try :
                allowed =("street","street2","city","zip")
                vals ={name :(post .get (name )or "").strip ()for name in allowed if name in partner ._fields }
                if vals :
                    partner .sudo ().write (vals )
                return request .redirect ("/workspace/addresses?updated=1")
            except Exception :
                _logger .exception ("Unable to update Kornte Portal address")
                error =_ ("The address could not be updated. Please try again.")
        return request .render ("website.workspace_addresses",self ._workspace_values ("workspace_addresses",error =error ))

    @http .route (["/workspace/legal/privacy"],type ="http",auth ="user",website =False )
    def workspace_privacy_policy (self ,**kw ):
        return request .render (
        "website.workspace_legal_page",
        self ._workspace_values (
        "workspace_privacy_policy",
        legal_title =_ ("Privacy Policy"),
        legal_url =self ._read_workspace_parameter ("workspace_privacy_policy_url","/privacy-policy"),
        ),
        )

    @http .route (["/workspace/legal/terms"],type ="http",auth ="user",website =False )
    def workspace_terms_conditions (self ,**kw ):
        return request .render (
        "website.workspace_legal_page",
        self ._workspace_values (
        "workspace_terms_conditions",
        legal_title =_ ("Terms & Conditions"),
        legal_url =self ._read_workspace_parameter ("workspace_terms_conditions_url","/terms-conditions"),
        ),
        )

    @http .route (["/workspace/security"],type ="http",auth ="user",website =False ,methods =["GET","POST"],csrf =True )
    def workspace_security (self ,**post ):
        error =False 
        success =False 
        if request .httprequest .method =="POST":
            old_password =post .get ("old_password")or ""
            new_password =post .get ("new_password")or ""
            confirm_password =post .get ("confirm_password")or ""
            try :
                if len (new_password )<8 :
                    raise UserError (_ ("The new password must contain at least eight characters."))
                if new_password !=confirm_password :
                    raise UserError (_ ("The new passwords do not match."))
                request .env .user .change_password (old_password ,new_password )
                success =True 
            except (AccessDenied ,UserError )as exc :
                error =str (exc )or _ ("The current password is incorrect.")
            except Exception :
                _logger .exception ("Unable to change Kornte Portal password")
                error =_ ("The password could not be changed. Please try again.")
        return request .render (
        "website.workspace_security",
        self ._workspace_values ("workspace_security",error =error ,success =success ),
        )
