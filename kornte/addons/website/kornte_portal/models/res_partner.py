from kornte import fields ,models 


class ResPartner (models .Model ):
    _inherit ="res.partner"

    workspace_cover_image =fields .Binary (string ="Workspace Cover",attachment =True )
    workspace_cover_filename =fields .Char ()
    workspace_title =fields .Char (string ="Professional Title")
    workspace_bio =fields .Text (string ="Biography")
    workspace_signature =fields .Binary (string ="Digital Signature",attachment =True )
    workspace_signature_filename =fields .Char ()
    workspace_directory_visible =fields .Boolean (default =True )
    workspace_notify_email =fields .Boolean (default =True )
    workspace_notify_sms =fields .Boolean (default =False )
    workspace_notify_whatsapp =fields .Boolean (default =False )
    workspace_theme =fields .Selection (
    [("system","System"),("light","Light"),("dark","Dark")],
    string ="Workspace Theme",
    default ="system",
    )
    workspace_accent =fields .Selection (
    [("indigo","Indigo"),("blue","Blue"),("emerald","Emerald"),
    ("violet","Violet"),("rose","Rose"),("amber","Amber")],
    string ="Workspace Accent",
    default ="indigo",
    )

