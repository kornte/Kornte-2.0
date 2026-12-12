# -*- coding: utf-8 -*-
"""The clean-up the data files call by name.

A data file removes a record an earlier version created with ``<delete model="ir.ui.menu"
id="module.menu_x"/>`` - and the loader then logs ``Skipping deletion for missing XML ID`` on every
database that does not carry it, which is every fresh install. An administrator reads that line as
a problem, and it is only noise: the menu was removed *because* this version does not want it.

Written as a method call the same removal stays quiet. The method looks the record up and does
nothing when the database never had it.

The removal is also *tolerant*: a menu can be referenced from another application - a mobile
application profile opens one as its home screen, for instance - and a plain ``unlink`` then dies on
the foreign key instead of retiring the menu (``web_mobile_app_root_menu_id_fkey`` did exactly
that).  References are released first, so retiring a screen can never be blocked by an application
that merely pointed at it.
"""

import logging 

from kornte import api ,models 

_logger =logging .getLogger (__name__ )

# The application tile of the earlier versions of this app: the workspace, its messages and its
# guide used to hang from one menu of their own.
LEGACY_MENUS =(
"website.menu_kornte_portal_root",
"website.menu_kornte_portal_open",
"website.menu_kornte_portal_messages",
"website.menu_kornte_portal_guide",
)


def _release_references (env ,menus ):
    """Let every installed application stop pointing at ``menus`` before they are deleted.

    Any many2one whose target is ``ir.ui.menu`` is looked up in the registry, so this stays true
    for applications that are installed next to this one - including ones written later.  A field
    that may be empty is cleared; a *required* field cannot be cleared, and the record that exists
    only to open the menu (a launch profile, a favourite, a shortcut) is removed with it.  Every
    such removal is logged, because it deletes a record belonging to another application.
    """
    references =env ["ir.model.fields"].sudo ().search ([
    ("model","!=","ir.ui.menu"),
    ("ttype","=","many2one"),
    ("relation","=","ir.ui.menu"),
    ])
    for reference in references :
        if reference .model not in env :# the model is not loaded in this registry
            continue 
        model =env [reference .model ]
        if reference .name not in model ._fields :
            continue 
        pointing =model .sudo ().search ([(reference .name ,"in",menus .ids )])
        if not pointing :
            continue 
        if model ._fields [reference .name ].required :
            _logger .info (
            "Retiring menu(s) %s: removing %s record(s) of %s that exist to open them.",
            menus .ids ,len (pointing ),reference .model )
            pointing .unlink ()
        else :
            pointing .write ({reference .name :False })
    return True 


class IrUiMenu (models .Model ):
    _inherit ="ir.ui.menu"

    def _legacy_subtree (self ):
        """This menu and everything below it.

        ``ir.ui.menu.unlink`` promotes the children of the menus it deletes to the top level instead
        of removing them, which is right for a menu an administrator deletes by hand but wrong for a
        retired application: its screens would come back as new entries on the home screen.  The
        whole tree is therefore collected and deleted in one call.
        """
        subtree =self 
        for child in self .child_id :
            subtree |=child ._legacy_subtree ()
        return subtree 

    @api .model 
    def kornte_portal_drop_legacy_menus (self ):
        """Remove the tile menu earlier versions opened, with what hung from it, when it is there."""
        for xmlid in LEGACY_MENUS :
            menu =self .env .ref (xmlid ,raise_if_not_found =False )
            if not menu :
                continue 
            subtree =menu ._legacy_subtree ()
            _release_references (self .env ,subtree )
            subtree .unlink ()
        return True 
