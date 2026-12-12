import json 

from kornte import _ ,http 
from kornte .http import request 
from werkzeug.exceptions import NotFound

from kornte .addons .website .kornte_portal .controllers .workspace import PartnerWorkspace 
from kornte .addons .portal .controllers .portal import pager as portal_pager 


class EventWorkspace (PartnerWorkspace ):
    def _registration_domain (self ):
        partner =request .env .user .partner_id 
        domain =[("partner_id","=",partner .id )]
        if partner .email :
            domain =["|",("partner_id","=",partner .id ),("email","=ilike",partner .email )]
        return domain 

    @http .route (["/workspace/events","/workspace/events/page/<int:page>"],type ="http",auth ="user",website =False )
    def workspace_events (self ,page =1 ,**kw ):
        if "event.registration" not in request .env .registry .models:
            raise NotFound()
        Registration =request .env ["event.registration"].sudo ()
        domain =self ._registration_domain ()
        count =Registration .search_count (domain )
        pager =portal_pager (url ="/workspace/events",total =count ,page =page ,step =20 )
        registrations =Registration .search (
        domain ,
        order ="event_id desc, id desc",
        limit =20 ,
        offset =pager ["offset"],
        )
        ticket_urls ={
        registration .id :"/event/%s/my_tickets?registration_ids=%s&tickets_hash=%s"
        %(
        registration .event_id .id ,
        json .dumps (registration .ids ),
        registration .event_id ._get_tickets_access_hash (registration .ids ),
        )
        for registration in registrations 
        }
        return self ._workspace_render (
        "website.workspace_events",
        "workspace_events",
        _ ("My Event Registrations"),
        registrations =registrations ,
        ticket_urls =ticket_urls ,
        pager =pager ,
        )
