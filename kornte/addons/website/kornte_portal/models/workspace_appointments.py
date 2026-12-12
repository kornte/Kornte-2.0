# -*- coding: utf-8 -*-
"""Appointments on the account page, when the Appointment app is installed.

This contribution lives here, not in the Appointment app. A class that inherits
``portal.workspace.registry`` can only be defined by a module that is *loaded in this registry*:
Appointment may sit on a database where this app is absent - or present but not installable, which
is what happens to every module whose manifest kornte refuses - and a class defined over there cannot
know that. Guarding it with a scan of this module's folder is not enough, because the folder is on
the addons path whether or not the module is loaded, so the guard answers "yes" and the import of
the whole Appointment module then dies with::

    TypeError: Model 'portal.workspace.registry' does not exist in registry.

which takes the server down at start-up, not just one page.

Here the model is one of ours, so the class is always safe to define, and every contribution is
guarded at run time instead: the methods return the untouched base result when
``appointment.booking`` is not in the registry. The Appointment app keeps its own portal pages and
its own controllers; nobody has to install this app to use it.
"""

from kornte import _ ,api ,fields ,models 


class PortalWorkspaceRegistryAppointments (models .AbstractModel ):
    _inherit ="portal.workspace.registry"

    @api .model 
    def _appointments_available (self ):
        """True when the Appointment app is installed in *this* registry."""
        return "appointment.booking"in self .env .registry .models 

    @api .model 
    def _appointment_domain (self ,partner ):
        commercial =partner .commercial_partner_id 
        return [("partner_id","child_of",commercial .id )]

    @api .model 
    def _extension_navigation (self ,partner ):
        sections =list (super ()._extension_navigation (partner )or [])
        if not self ._appointments_available ():
            return sections 
        if any (section .get ("key")=="appointments"for section in sections ):
            return sections 
        sections .append ({
        "key":"appointments",
        "name":_ ("Appointments"),
        "icon":"fa-calendar-check-o",
        "sequence":30 ,
        "items":[
        {
        "key":"workspace_appointments",
        "name":_ ("My Appointments"),
        "url":"/workspace/appointments",
        "icon":"fa-calendar",
        "sequence":10 ,
        },
        {
        "key":"workspace_appointments_book",
        "name":_ ("Book Appointment"),
        "url":"/workspace/appointments/book",
        "icon":"fa-calendar-plus-o",
        "sequence":20 ,
        },
        ],
        })
        return sections 

    @api .model 
    def _extension_dashboard (self ,partner ):
        widgets =list (super ()._extension_dashboard (partner )or [])
        if not self ._appointments_available ():
            return widgets 
        Booking =self .env ["appointment.booking"].sudo ()
        domain =self ._appointment_domain (partner )
        now =fields .Datetime .now ()
        total =Booking .search_count (domain )
        upcoming =Booking .search_count (
        domain +[("start_datetime",">=",now ),("state","not in",["cancelled","done","no_show"])]
        )
        widgets .append ({
        "key":"appointments",
        "title":_ ("Appointments"),
        "value":total ,
        "subtitle":_ ("%s upcoming")%upcoming ,
        "url":"/workspace/appointments",
        "span":1 ,
        "sequence":30 ,
        })
        return widgets 

    @api .model 
    def _extension_quick_actions (self ,partner ):
        actions =list (super ()._extension_quick_actions (partner )or [])
        if not self ._appointments_available ():
            return actions 
        actions .append ({
        "key":"book_appointment",
        "name":_ ("Appointment"),
        "url":"/workspace/appointments/book",
        "icon":"fa-calendar-plus-o",
        "sequence":30 ,
        })
        return actions 
