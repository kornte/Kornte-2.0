from kornte import _ ,api ,fields ,models 


class PartnerWorkspaceCommunication (models .Model ):
    _name ="partner.workspace.communication"
    _description ="Kornte Portal Conversation"
    _inherit =["mail.thread","mail.activity.mixin"]
    _order ="write_date desc, id desc"

    name =fields .Char (string ="Subject",required =True ,tracking =True )
    partner_id =fields .Many2one ("res.partner",string ="Partner",required =True ,index =True ,ondelete ="cascade",tracking =True )
    state =fields .Selection (
    [("open","Open"),("waiting","Awaiting your reply"),("closed","Closed")],
    default ="open",required =True ,tracking =True ,
    )
    last_message_date =fields .Datetime (string ="Last message",compute ="_compute_last_message_date",store =True )

    @api .depends ("message_ids.date")
    def _compute_last_message_date (self ):
        for record in self :
            dates =record .message_ids .mapped ("date")
            record .last_message_date =max (dates )if dates else record .write_date 

    def action_reopen (self ):
        self .write ({"state":"open"})

    def action_close (self ):
        self .write ({"state":"closed"})
