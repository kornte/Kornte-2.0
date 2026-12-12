from kornte import _ ,fields ,http 
from kornte .http import request 
from werkzeug.exceptions import NotFound

from kornte .addons .website .kornte_portal .controllers .workspace import PartnerWorkspace 
from kornte .addons .portal .controllers .portal import pager as portal_pager 


class LoyaltyWorkspace (PartnerWorkspace ):
    def _card_domain (self ):
        return [
        ("partner_id","=",request .env .user .partner_id .id ),
        ("program_id.active","=",True ),
        ("program_id.program_type","in",("loyalty","ewallet")),
        "|",
        ("expiration_date",">=",fields .Date .today ()),
        ("expiration_date","=",False ),
        ]

    @http .route (["/workspace/loyalty"],type ="http",auth ="user",website =False )
    def workspace_loyalty (self ,**kw ):
        if "loyalty.card" not in request .env .registry .models:
            raise NotFound()
        cards =request .env ["loyalty.card"].sudo ().search (self ._card_domain (),order ="expiration_date, id desc")
        return self ._workspace_render (
        "website.workspace_loyalty_cards",
        "workspace_loyalty",
        _ ("Loyalty & Wallets"),
        loyalty_cards =cards ,
        )

    @http .route ([
    "/workspace/loyalty/<int:card_id>/history",
    "/workspace/loyalty/<int:card_id>/history/page/<int:page>",
    ],type ="http",auth ="user",website =False )
    def workspace_loyalty_history (self ,card_id ,page =1 ,**kw ):
        if not all (name in request .env .registry .models for name in ("loyalty.card","loyalty.history")):
            raise NotFound()
        card =request .env ["loyalty.card"].sudo ().search (self ._card_domain ()+[("id","=",card_id )],limit =1 )
        if not card :
            raise NotFound()
        History =request .env ["loyalty.history"].sudo ()
        domain =[("card_id","=",card .id ),("card_id.partner_id","=",request .env .user .partner_id .id )]
        count =History .search_count (domain )
        url ="/workspace/loyalty/%s/history"%card .id 
        pager =portal_pager (url =url ,total =count ,page =page ,step =self ._items_per_page )
        lines =History .search (domain ,order ="create_date desc",limit =self ._items_per_page ,offset =pager ["offset"])
        return self ._workspace_render (
        "website.workspace_loyalty_history",
        "workspace_loyalty",
        card .program_id .name ,
        loyalty_card =card ,
        history_lines =lines ,
        pager =pager ,
        )
