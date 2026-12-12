from kornte import _ ,http 
from kornte .http import request 
from werkzeug.exceptions import NotFound

from kornte .addons .website .kornte_portal .controllers .workspace import PartnerWorkspace 
from kornte .addons .portal .controllers .portal import pager as portal_pager 


class ResellerWorkspace (PartnerWorkspace ):
    def _workspace_lead_list (self ,lead_type ,page ,template ,page_key ,title ):
        if "crm.lead" not in request .env .registry .models or "partner_assigned_id" not in request .env ["crm.lead"]._fields :
            raise NotFound()
        Lead =request .env ["crm.lead"]
        domain =[("partner_assigned_id","child_of",request .env .user .commercial_partner_id .id ),("type","=",lead_type )]
        count =Lead .search_count (domain )
        base_url ="/workspace/leads"if lead_type =="lead"else "/workspace/opportunities"
        pager =portal_pager (url =base_url ,total =count ,page =page ,step =self ._items_per_page )
        records =Lead .search (domain ,order ="create_date desc, id desc",limit =self ._items_per_page ,offset =pager ["offset"])
        return self ._workspace_render (template ,page_key ,title ,records =records ,pager =pager )

    @http .route (["/workspace/leads","/workspace/leads/page/<int:page>"],type ="http",auth ="user",website =False )
    def workspace_leads (self ,page =1 ,**kw ):
        return self ._workspace_lead_list ("lead",page ,"website.workspace_leads","workspace_leads",_ ("Assigned Leads"))

    @http .route (["/workspace/opportunities","/workspace/opportunities/page/<int:page>"],type ="http",auth ="user",website =False )
    def workspace_opportunities (self ,page =1 ,**kw ):
        return self ._workspace_lead_list ("opportunity",page ,"website.workspace_opportunities","workspace_opportunities",_ ("Opportunities"))

    def _workspace_record (self ,record_id ,lead_type ):
        record =request .env ["crm.lead"].search ([
        ("id","=",record_id ),
        ("partner_assigned_id","child_of",request .env .user .commercial_partner_id .id ),
        ("type","=",lead_type ),
        ],limit =1 )
        return record 

    @http .route (["/workspace/leads/<int:lead_id>"],type ="http",auth ="user",website =False )
    def workspace_lead_detail (self ,lead_id ,**kw ):
        if "crm.lead" not in request .env .registry .models or "partner_assigned_id" not in request .env ["crm.lead"]._fields:
            raise NotFound()
        lead =self ._workspace_record (lead_id ,"lead")
        if not lead :
            raise NotFound()
        return self ._workspace_render ("website.workspace_record","workspace_leads",lead .name ,record =lead )

    @http .route (["/workspace/opportunities/<int:opportunity_id>"],type ="http",auth ="user",website =False )
    def workspace_opportunity_detail (self ,opportunity_id ,**kw ):
        if "crm.lead" not in request .env .registry .models or "partner_assigned_id" not in request .env ["crm.lead"]._fields:
            raise NotFound()
        opportunity =self ._workspace_record (opportunity_id ,"opportunity")
        if not opportunity :
            raise NotFound()
        return self ._workspace_render ("website.workspace_record","workspace_opportunities",opportunity .name ,record =opportunity )
