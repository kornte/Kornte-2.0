from kornte import _ ,http 
from kornte .http import request 
from werkzeug.exceptions import NotFound

from kornte .addons .website .kornte_portal .controllers .workspace import PartnerWorkspace 


class PaymentWorkspace (PartnerWorkspace ):
    @http .route (["/workspace/payment-methods"],type ="http",auth ="user",website =False ,methods =["GET"])
    def workspace_payment_methods (self ,**kw ):
        if not all (name in request .env .registry .models for name in ("payment.provider","payment.method","payment.token")) or not hasattr (self ,"_get_extra_payment_form_values"):
            raise NotFound()
        from kornte.addons.payment import utils as payment_utils
        partner =request .env .user .partner_id 
        availability_report ={}
        providers =request .env ["payment.provider"].sudo ()._get_compatible_providers (
        request .env .company .id ,
        partner .id ,
        0.0 ,
        force_tokenization =True ,
        is_validation =True ,
        report =availability_report ,
        **kw ,
        )
        payment_methods =request .env ["payment.method"].sudo ()._get_compatible_payment_methods (
        providers .ids ,
        partner .id ,
        force_tokenization =True ,
        report =availability_report ,
        )
        tokens =request .env ["payment.token"].sudo ()._get_available_tokens (
        None ,partner .id ,is_validation =True 
        )
        payment_context ={
        "mode":"validation",
        "allow_token_selection":False ,
        "allow_token_deletion":True ,
        "reference_prefix":payment_utils .singularize_reference_prefix (prefix ="V"),
        "partner_id":partner .id ,
        "providers_sudo":providers ,
        "payment_methods_sudo":payment_methods ,
        "tokens_sudo":tokens ,
        "availability_report":availability_report ,
        "transaction_route":"/payment/transaction",
        "landing_route":"/workspace/payment-methods",
        "access_token":payment_utils .generate_access_token (partner .id ,None ,None ),
        }
        return self ._workspace_render (
        "website.workspace_payment_methods",
        "workspace_payment_methods",
        _ ("Payment Methods"),
        **payment_context ,
        **self ._get_extra_payment_form_values (**kw ),
        )

    @http .route (["/workspace/payment-methods/<int:token_id>/archive"],type ="http",auth ="user",website =False ,methods =["POST"],csrf =True )
    def workspace_archive_token (self ,token_id ,**post ):
        if "payment.token" not in request .env .registry .models:
            raise NotFound()
        partner =request .env .user .partner_id .commercial_partner_id 
        token =request .env ["payment.token"].sudo ().search ([
        ("id","=",token_id ),
        ("partner_id.commercial_partner_id","=",partner .id ),
        ],limit =1 )
        if not token :
            raise NotFound()
        token .active =False 
        return request .redirect ("/workspace/payment-methods?updated=1")
