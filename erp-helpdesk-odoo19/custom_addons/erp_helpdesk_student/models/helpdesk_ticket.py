from odoo import fields, models


class ErpHelpdeskTicket(models.Model):
    _name = "erp.helpdesk.ticket"
    _description = "Helpdesk Ticket"

    name = fields.Char(required=True)
    state = fields.Selection(
        [("new", "New"), ("in_progress", "In Progress"), ("closed", "Closed")],
        default="new",
    )
