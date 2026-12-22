from odoo import fields, models


class HelpdeskAssignmentWizard(models.TransientModel):
    _name = "erp.helpdesk.assignment.wizard"
    _description = "Assign Helpdesk Ticket"

    ticket_id = fields.Many2one("erp.helpdesk.ticket", required=True, readonly=True)
    user_id = fields.Many2one("res.users", string="Assign To", required=True, domain=[("share", "=", False)])
    reason = fields.Text(required=True)
    force = fields.Boolean(string="Override skill/capacity checks")
    expected_version = fields.Integer(required=True, readonly=True)

    def action_confirm(self):
        self.ensure_one()
        self.ticket_id.action_assign_to(
            self.user_id.id, self.reason, self.expected_version, self.force
        )
        return {"type": "ir.actions.act_window_close"}
