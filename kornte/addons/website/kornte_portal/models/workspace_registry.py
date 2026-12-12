import logging 

from kornte import _ ,api ,models ,tools 

_logger =logging .getLogger (__name__ )


class PortalWorkspaceRegistry (models .AbstractModel ):
    _name ="portal.workspace.registry"
    _description ="Kornte Portal Extension Registry"

    # The account page is role aware: it shows the roles the signed-in user carries and it can
    # hide a section or a link that does not serve a role (`roles` on the section or the item).
    # The roles are read from the record: the user's portal-facing groups, and the customer and
    # supplier flags of the partner.  No application is named here, so any vertical that ships
    # its own portal group - suppliers, members, resellers, students, patients - is picked up as
    # it is installed.
    ROLE_ICONS =(
    (("member","membership"),"fa-id-card-o"),
    (("supplier","vendor","tender","purchase"),"fa-truck"),
    (("reseller","dealer","distributor","agent","partner"),"fa-handshake-o"),
    (("support","service","desk","helpdesk"),"fa-life-ring"),
    (("student","pupil","learner","parent","guardian","trainee"),"fa-graduation-cap"),
    (("patient","clinic","health"),"fa-heartbeat"),
    (("guest","tenant","landlord","resident","booking","stay"),"fa-bed"),
    (("borrower","loan","credit"),"fa-money"),
    (("portal",),"fa-user-circle"),
    )

    @api .model 
    def _base_navigation (self ,partner ):
        account_items =[
        {"key":"workspace_profile","name":_ ("Profile"),"url":"/workspace/profile","icon":"fa-user","description":_ ("Your name, photo and contact details."),"sequence":20 },
        {"key":"portal_account","name":_ ("Contact and billing"),"url":"/my/account","icon":"fa-address-card-o","description":_ ("Edit your account and billing details."),"sequence":25 },
        {"key":"workspace_addresses","name":_ ("Addresses"),"url":"/my/addresses","icon":"fa-map-marker","description":_ ("The addresses your documents are sent to."),"sequence":30 },
        {"key":"workspace_security","name":_ ("Security"),"url":"/my/security","icon":"fa-shield","description":_ ("Password, two-step verification and connected devices."),"sequence":40 },
        {"key":"workspace_preferences","name":_ ("Preferences"),"url":"/workspace/preferences","icon":"fa-sliders","description":_ ("Notifications, language and the appearance of your account."),"sequence":50 },
        {"key":"workspace_website","name":_ ("Website"),"url":"/","icon":"fa-globe","description":_ ("Back to the public site."),"sequence":60 },
        ]
        if self .env .user .has_group ("base.group_user"):
            account_items .append (
            {"key":"workspace_backend","name":_ ("Back Office"),"url":"/kornte","icon":"fa-th-large","roles":["internal"],"description":_ ("Open the management back end."),"sequence":70 }
            )
        sections = [
        {
        "key":"dashboard",
        "name":_ ("Overview"),
        "icon":"fa-dashboard",
        "sequence":0 ,
        "items":[
        {"key":"workspace_home","name":_ ("Overview"),"url":"/my","icon":"fa-home","description":_ ("Your account at a glance."),"sequence":0 },
        ],
        },
        {
        "key":"my_account",
        "name":_ ("Account settings"),
        "icon":"fa-user-circle",
        "sequence":900 ,
        "items":account_items ,
        },
        ]
        # Kornte v6.0.0: Redundant top-level "Messages" portal workspace removed;
        # contextual record chatter (invoices, orders, projects, tasks, tickets)
        # remains intact without duplicating messaging navigation.

        # Dynamic Employee Self-Service navigation (strictly visible only when
        # the signed-in user maps to an active hr.employee record).
        if self ._has_active_employee ():
            emp_items =[
            {"key":"employee_home","name":_ ("Employee Hub"),"url":"/workspace/employee","icon":"fa-id-badge","description":_ ("Your work, leave, attendance and HR tools."),"sequence":5 },
            {"key":"employee_profile","name":_ ("My HR Profile"),"url":"/workspace/employee/profile","icon":"fa-user-o","description":_ ("Employment info, emergency contact and personal details."),"sequence":10 },
            ]
            if self ._model_available ("hr.leave"):
                emp_items .append ({"key":"employee_leave","name":_ ("Leave & Time Off"),"url":"/workspace/employee/leave","icon":"fa-calendar-check-o","description":_ ("Balances and time-off requests."),"sequence":20 })
            if self ._model_available ("hr.attendance"):
                emp_items .append ({"key":"employee_attendance","name":_ ("Attendance & Shifts"),"url":"/workspace/employee/attendance","icon":"fa-clock-o","description":_ ("Check-ins, schedule and correction requests."),"sequence":30 })
            if self ._model_available ("hr.expense"):
                emp_items .append ({"key":"employee_expenses","name":_ ("Expenses"),"url":"/workspace/employee/expenses","icon":"fa-credit-card","description":_ ("Submit and track expense claims."),"sequence":40 })
            if self ._model_available ("hr.payslip"):
                emp_items .append ({"key":"employee_payslips","name":_ ("Payslips"),"url":"/workspace/employee/payslips","icon":"fa-file-text-o","description":_ ("Download pay statements."),"sequence":50 })
            emp_items .append ({"key":"employee_announcements","name":_ ("Announcements & Docs"),"url":"/workspace/employee/announcements","icon":"fa-bullhorn","description":_ ("Company notices and policies."),"sequence":60 })
            sections .append ({
            "key":"employee_self_service",
            "name":_ ("Employee Self-Service"),
            "icon":"fa-briefcase",
            "sequence":15 ,
            "items":emp_items ,
            })
        return sections

    @api .model
    def _has_active_employee (self ):
        user =self .env .user
        if not user or user ._is_public () or not self ._model_available ("hr.employee"):
            return False
        try :
            return bool (self .env ["hr.employee"].sudo ().search_count ([
            ("user_id","=",user .id ),
            ("active","=",True ),
            ("company_id","in",user .company_ids .ids ),
            ]))
        except Exception :
            return False

    @api .model 
    def _extension_navigation (self ,partner ):
        return []

    @api .model 
    def _safe_contributions (self ,method_name ,partner ):
        try :
            result =getattr (self ,method_name )(partner )
            return result if isinstance (result ,(list ,tuple ))else []
        except Exception :
            _logger .exception ("Kornte Portal contribution failed: %s",method_name )
            return []

    @api .model 
    def _model_available (self ,model_name ):
        """Return whether the model behind an optional destination exists.

        ``model_name`` is one name or a tuple of candidates, tried in order: an
        application of the suite may be installed next to the application it
        was rebuilt from (the service desk answers to ``service.desk.ticket``
        and to the ``helpdesk.ticket`` of earlier installs), and only the first
        name that exists may be used - asking for one that does not exist on
        this database would raise.

        The core workspace must remain installable on its own.  Optional
        business applications are therefore detected at runtime instead of
        being added to this module's manifest dependencies.
        """
        for candidate in ((model_name ,)if isinstance (model_name ,str )else model_name ):
            try :
                self .env [candidate ]
                return candidate 
            except KeyError :
                continue 
        return False 

    @api .model 
    def _portal_group_modules (self ):
        """The applications whose portal groups the signed-in user carries.

        A vertical opens itself to an outside partner with a group that implies
        ``base.group_portal`` - a guest group, a member group, a supplier account group.
        Holding that group is the strongest statement of "this part of the business is
        mine", so it is what decides whether the vertical belongs on the account page,
        even when the vertical's own models are not readable by the portal user (its
        pages go through the vertical's controllers, not through the ORM).
        """
        granting =self ._portal_role_group_ids ()
        if not granting :
            return frozenset ()
        groups =self .env .user .sudo ().group_ids .filtered (lambda group :group .id in granting )
        if not groups :
            return frozenset ()
        rows =self .env ["ir.model.data"].sudo ().search_read (
        [("model","=","res.groups"),("res_id","in",groups .ids )],["module"]
        )
        return frozenset (row ["module"]for row in rows if row .get ("module"))

    @api .model 
    def _installed_app_navigation (self ,partner ):
        """Expose native portal destinations without depending on those apps.

        Each entry carries the application that owns it (``owner``, empty for the native
        portal pages).  A destination is kept when the user may read its model - the
        normal case - or when the user carries a portal group of the owning vertical, so a
        running vertical shows up on the account page of exactly the accounts it serves.
        """
        definitions =(
        ("account.move","","billing",_ ("Billing & Payments"),"fa-credit-card","/my/invoices",_ ("Invoices & Bills"),_ ("Your invoices, credit notes and payment status.")),
        ("documents.document","documents","documents",_ ("Work"),"fa-folder-open","/my/documents",_ ("My Documents"),_ ("Files the team has shared with your account.")),
        (("service.desk.ticket","helpdesk.ticket"),"helpdesk","helpdesk",_ ("Services"),"fa-life-ring","/my/service-desk",_ ("Support Tickets"),_ ("Ask a question and follow the answer.")),
        ("project.project","","projects_native",_ ("Work"),"fa-briefcase","/workspace/projects",_ ("My Projects"),_ ("The projects you take part in, with their tasks.")),
        ("event.registration","","events_native",_ ("Services"),"fa-calendar","/workspace/events",_ ("My Registrations"),_ ("Events and conferences you registered for.")),
        ("sale.order","","orders",_ ("Billing & Payments"),"fa-shopping-bag","/my/orders",_ ("Order History"),_ ("Confirmed orders and their delivery.")),
        ("sale.order","","quotations",_ ("Billing & Payments"),"fa-file-text-o","/my/quotes",_ ("Quotations"),_ ("Review quotations and available actions.")),
        ("sale.subscription","subscription","subscriptions_native",_ ("Services"),"fa-refresh","/my/subscriptions",_ ("My Subscriptions"),_ ("Recurring services, their next invoice and their period.")),
        # Business verticals: each entry appears only once its own application is installed
        # and only for an account the vertical concerns, so the page grows with the suite.
        ("kornte.school.student","kornte_school","kornte_school",_ ("School"),"fa-graduation-cap","/my/kornte_school/students",_ ("My Students"),_ ("Attendance, report cards and school fees.")),
        ("kornte.stay.reservation","kornte_hotel","kornte_hotel",_ ("Stays"),"fa-bed","/my/kornte_hotel/reservations",_ ("My Reservations"),_ ("Bookings, folios and their balance.")),
        ("membership.member","memberships","membership_vertical",_ ("Membership"),"fa-id-card-o","/workspace/membership",_ ("Membership"),_ ("Your membership, its renewals and its documents.")),
        ("rental.order","rental","rentals_native",_ ("Services"),"fa-cube","/my/rentals",_ ("My Rentals"),_ ("Equipment you rent and its return dates.")),
        ("crm.lead","crm_enterprise","reseller_vertical",_ ("Reseller"),"fa-handshake-o","/workspace/leads",_ ("Reseller Desk"),_ ("The leads and opportunities that carry your name.")),
        ("planning.slot","planning","planning_native",_ ("Work"),"fa-calendar-check-o","/my/planning",_ ("My Schedule"),_ ("Your published shifts, the open shifts you can claim and your time off.")),
        ("kornte.approval.request","approvals","approvals_native",_ ("Services"),"fa-check-square-o","/my/approvals",_ ("My Approvals"),_ ("Requests waiting for you and the ones you filed.")),
        )
        vertical_modules =self ._portal_group_modules ()
        sections =[]
        for model_name ,owner ,key ,name ,icon ,url ,item_name ,description in definitions :
            available =self ._model_available (model_name )
            if not available :
                continue
            # CRM partner assignment is optional; do not offer an unusable link.
            if key == "reseller_vertical" and "partner_assigned_id" not in self .env [available ]._fields :
                continue
            has_vertical_record =False 
            if owner =="rental"and available =="rental.order":
            # Portal customers have no generic ORM read ACL on rental orders; show the
            # destination only when their commercial entity actually has a rental.
                has_vertical_record =bool (self .env [available ].sudo ().search_count ([
                ("partner_id","child_of",partner .commercial_partner_id .id ),
                ]))
            if not (self .env [available ].has_access ("read")or (owner and owner in vertical_modules )or has_vertical_record ):
                continue 
            item_key ="account_orders"if key =="orders"else key +"_home"
            sections .append ({"key":key ,"name":name ,"icon":icon ,"sequence":30 ,"items":[{"key":item_key ,"name":item_name ,"url":url ,"icon":icon ,"description":description ,"sequence":10 }]})
        return sections 

    @api .model 
    def get_navigation (self ,partner ):
    # Base navigation first, then dedicated extension registries, then generic fallback navigation
        sections =list (self ._base_navigation (partner )or [])
        sections +=list (self ._safe_contributions ("_extension_navigation",partner ))
        sections +=self ._installed_app_navigation (partner )
        umbrella_map ={
        "billing":("billing_payments",_ ("Billing & Payments"),"fa-credit-card",30 ),
        "billing_payments":("billing_payments",_ ("Billing & Payments"),"fa-credit-card",30 ),
        "finance":("billing_payments",_ ("Billing & Payments"),"fa-credit-card",30 ),
        "payments":("billing_payments",_ ("Billing & Payments"),"fa-credit-card",30 ),
        "loyalty":("billing_payments",_ ("Billing & Payments"),"fa-credit-card",30 ),
        "orders":("billing_payments",_ ("Billing & Payments"),"fa-credit-card",30 ),
        "quotations":("billing_payments",_ ("Billing & Payments"),"fa-credit-card",30 ),

        "appointments":("services",_ ("Services"),"fa-th-large",40 ),
        "events":("services",_ ("Services"),"fa-calendar",40 ),
        "events_native":("services",_ ("Services"),"fa-calendar",40 ),
        "rentals":("services",_ ("Services"),"fa-th-large",40 ),
        "subscriptions":("services",_ ("Services"),"fa-refresh",40 ),
        "subscriptions_native":("services",_ ("Services"),"fa-refresh",40 ),
        "helpdesk":("services",_ ("Services"),"fa-life-ring",40 ),

        "planning":("work",_ ("Work"),"fa-briefcase",50 ),
        "planning_native":("work",_ ("Work"),"fa-briefcase",50 ),
        "projects":("work",_ ("Work"),"fa-briefcase",50 ),
        "projects_native":("work",_ ("Work"),"fa-briefcase",50 ),
        "approvals":("work",_ ("Work"),"fa-briefcase",50 ),
        "documents":("work",_ ("Work"),"fa-folder-open",50 ),
        "appraisals":("work",_ ("Work"),"fa-briefcase",50 ),
        "referrals":("work",_ ("Work"),"fa-briefcase",50 ),

        "reseller":("business",_ ("Business"),"fa-building-o",60 ),
        "vendor_workspace":("business",_ ("Business"),"fa-building-o",60 ),

        "membership":("membership",_ ("Membership"),"fa-id-card-o",20 ),
        "membership_apply":("membership",_ ("Membership"),"fa-id-card-o",20 ),
        "membership_learning":("membership",_ ("Membership"),"fa-id-card-o",20 ),
        "membership_events":("membership",_ ("Membership"),"fa-id-card-o",20 ),
        "membership_certification":("membership",_ ("Membership"),"fa-id-card-o",20 ),
        "membership_accreditation":("membership",_ ("Membership"),"fa-id-card-o",20 ),
        "membership_research":("membership",_ ("Membership"),"fa-id-card-o",20 ),
        "membership_mobile":("membership",_ ("Membership"),"fa-id-card-o",20 ),

        "my_account":("my_account",_ ("Account settings"),"fa-user-circle",900 ),
        "partner_account":("my_account",_ ("Account settings"),"fa-user-circle",900 ),
        }
        merged ={}
        valid_types =(str ,int ,float )
        seen_global_urls =set ()
        seen_global_keys =set ()
        role_keys ={role ["key"]for role in self .get_roles (partner )}
        for section in sorted ((x for x in sections if isinstance (x ,dict )),key =lambda x :(x .get ("sequence",100 ),str (x .get ("name","")))):
            key =section .get ("key")
            name =section .get ("name")
            if not isinstance (key ,str )or not key or not isinstance (name ,valid_types ):
                continue 
            if not self ._roles_allowed (section ,role_keys ):
                continue 
            normalized_key ,normalized_name ,normalized_icon ,normalized_sequence =umbrella_map .get (
            key ,
            (key ,name ,section .get ("icon")or "fa-folder-o",section .get ("sequence",100 )),
            )
            target =merged .setdefault (normalized_key ,{
            "key":normalized_key ,
            "name":normalized_name ,
            "icon":normalized_icon ,
            "sequence":normalized_sequence ,
            "items":[],
            "_seen_items":set (),
            "_seen_urls":set (),
            })
            raw_items =section .get ("items")if isinstance (section .get ("items"),(list ,tuple ))else []
            for item in sorted ((x for x in raw_items if isinstance (x ,dict )),key =lambda x :(x .get ("sequence",100 ),str (x .get ("name","")))):
                item_key ,url ,item_name =item .get ("key"),item .get ("url"),item .get ("name")
                item_label =str (item_name ).strip ().casefold ()if isinstance (item_name ,valid_types )else ""
                section_label =str (normalized_name ).strip ().casefold ()
                is_redundant_heading =(item_label ==section_label )and normalized_key not in ("dashboard",)
                if (
                isinstance (item_key ,str )and item_key and item_key not in seen_global_keys 
                and isinstance (url ,str )and url .startswith ("/")and not url .startswith ("//")
                and url not in seen_global_urls 
                and isinstance (item_name ,valid_types )
                and not is_redundant_heading 
                and self ._roles_allowed (item ,role_keys )
                ):
                    seen_global_keys .add (item_key )
                    seen_global_urls .add (url )
                    target ["_seen_items"].add (item_key )
                    target ["_seen_urls"].add (url )
                    target ["items"].append (dict (item ))
        clean =[]
        for section in sorted (merged .values (),key =lambda x :x .get ("sequence",100 )):
            if not section ["items"]:
                continue 
            section ["items"].sort (key =lambda x :x .get ("sequence",100 ))
            section ["active"]=any (item .get ("key")==self .env .context .get ("workspace_page_key")for item in section ["items"])
            # The shell uses this for the two high-frequency destinations.  It
            # avoids turning a single link into an unnecessary empty accordion.
            section ["direct"]=section ["key"]in ("dashboard",)and len (section ["items"])==1 
            section .pop ("_seen_items",None )
            section .pop ("_seen_urls",None )
            clean .append (section )
        return clean 

    @api .model 
    def _extension_dashboard (self ,partner ):
        return []

    @api .model 
    def get_dashboard (self ,partner ):
        widgets =self ._safe_contributions ("_extension_dashboard",partner )
        return sorted (
        [w for w in widgets if isinstance (w ,dict )and w .get ("key")and w .get ("title")],
        key =lambda x :x .get ("sequence",100 ),
        )

    @api .model 
    def _extension_quick_actions (self ,partner ):
        return []

    @api .model 
    def get_quick_actions (self ,partner ):
        actions =self ._safe_contributions ("_extension_quick_actions",partner )
        return sorted (
        [a for a in actions if isinstance (a ,dict )and a .get ("key")and a .get ("name")and isinstance (a .get ("url"),str )and a ["url"].startswith ("/")],
        key =lambda x :x .get ("sequence",100 ),
        )

        # ------------------------------------------------------------------ roles
    @api .model 
    def _roles_allowed (self ,contribution ,role_keys ):
        """A section or a link may say which roles it serves; without that it is always kept.

        The test is additive on purpose: an application that knows nothing about roles keeps
        behaving exactly as before, and one that describes its audience - a supplier area, a
        member area - is hidden from the accounts it does not concern.
        """
        required =contribution .get ("roles")
        if not required or not isinstance (required ,(list ,tuple )):
            return True 
        return bool ({str (role )for role in required }&set (role_keys ))

    @api .model 
    @tools .ormcache ()
    def _portal_role_group_ids (self ):
        """The ids of the groups that grant portal access, directly or through implication.

        A business application that opens itself to an outside partner - a supplier portal, a
        member area, a reseller back office - does it with a group that implies
        ``base.group_portal``.  Those groups are the roles of the account page, whatever the
        application is called, and the list is computed once and cached.
        """
        portal =self .env .ref ("base.group_portal",raise_if_not_found =False )
        if not portal :
            return frozenset ()
        rows =self .env ["res.groups"].sudo ().search_read ([],["implied_ids"])
        implied ={row ["id"]:tuple (row ["implied_ids"])for row in rows }
        portal_id =portal .id 
        granting =set ()
        for group_id in implied :
            stack ,seen =[group_id ],set ()
            while stack :
                current =stack .pop ()
                if current in seen :
                    continue 
                seen .add (current )
                if current ==portal_id :
                    granting .add (group_id )
                    break 
                stack .extend (implied .get (current ,()))
        granting .discard (portal_id )
        return frozenset (granting )

    @api .model 
    def _role_icon (self ,label ):
        lowered =(label or "").casefold ()
        for keywords ,icon in self .ROLE_ICONS :
            if any (keyword in lowered for keyword in keywords ):
                return icon 
        return "fa-user-o"

    @api .model 
    def get_roles (self ,partner ):
        """The roles the signed-in user carries, in display order.

        ``kind`` separates the roles every account has (``base``), the role of an employee
        (``internal``) and the roles a business vertical grants (``vertical``), so a page can
        present the three differently.
        """
        user =self .env .user 
        roles ,seen =[],set ()

        def add (key ,name ,icon ,kind ,sequence ):
            if not key or key in seen :
                return 
            seen .add (key )
            roles .append ({"key":key ,"name":name ,"icon":icon ,"kind":kind ,"sequence":sequence })

        if user .has_group ("base.group_user"):
            add ("internal",_ ("Team member"),"fa-briefcase","internal",10 )
        elif user .has_group ("base.group_portal"):
            add ("portal",_ ("Portal user"),"fa-user-circle","base",10 )
        if (partner .customer_rank or 0 )>0 :
            add ("customer",_ ("Customer"),"fa-shopping-cart","base",20 )
        if (partner .supplier_rank or 0 )>0 :
            add ("vendor",_ ("Supplier"),"fa-truck","base",25 )
        granting =self ._portal_role_group_ids ()
        if granting :
            groups =user .sudo ().group_ids .filtered (lambda group :group .id in granting )
            for group in groups .sorted (lambda group :(group .sequence ,group .name or "")):
                add ("group_%s"%group .id ,group .name ,self ._role_icon (group .name ),"vertical",40 +(group .sequence or 0 ))
        return sorted (roles ,key =lambda role :role ["sequence"])[:8 ]

    @api .model 
    def get_account_identity (self ,partner ):
        """Who the account page is talking to, and in which capacity."""
        roles =self .get_roles (partner )
        company =partner .commercial_partner_id 
        labels =[]
        for role in roles :
            if role ["name"]and role ["name"]not in labels :
                labels .append (role ["name"])
        since =company .create_date .date ()if company .create_date else False 
        return {
        "name":partner .name or "",
        "email":partner .email or "",
        "company":company .name or "",
        "since":since ,
        "roles":roles ,
        "role_labels":labels ,
        "subtitle":" · ".join (labels )or _ ("Signed-in account"),
        }

    @api .model 
    def get_account_page (self ,partner ):
        """Everything the premium account page shows, in one view model.

        The navigation is the same one the workspace sidebar uses, so an application that adds
        itself to the workspace adds itself to the account page at the same time.
        """
        identity =self .get_account_identity (partner )
        since =identity ["since"]
        company =partner .commercial_partner_id 
        meta =[
        {"key":"account","label":_ ("Account"),"value":company .name or "","icon":"fa-building-o"},
        {"key":"email","label":_ ("Email"),"value":partner .email or "","icon":"fa-envelope-o"},
        {"key":"phone","label":_ ("Phone"),"value":partner .phone or "","icon":"fa-phone"},
        {"key":"since","label":_ ("With us since"),"value":since .strftime ("%B %Y")if since else "","icon":"fa-calendar-check-o"},
        {"key":"lang","label":_ ("Language"),"value":partner .lang or "","icon":"fa-language"},
        {"key":"tz","label":_ ("Time zone"),"value":partner .tz or "","icon":"fa-clock-o"},
        ]
        return {
        "account_identity":identity ,
        "account_roles":identity ["roles"],
        "account_meta":[item for item in meta if item ["value"]],
        "account_sections":[
        section 
        for section in self .with_context (workspace_page_key ="account_home").get_navigation (partner )
        if section .get ("key")!="dashboard"
        ],
        "account_widgets":self .get_dashboard (partner ),
        "account_quick_actions":self .get_quick_actions (partner ),
        }
