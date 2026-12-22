from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class HelpdeskSkill(models.Model):
    _name = "erp.helpdesk.skill"
    _description = "Helpdesk Skill"
    _order = "name"

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)


class ResUsers(models.Model):
    _inherit = "res.users"

    helpdesk_skill_ids = fields.Many2many(
        "erp.helpdesk.skill", "erp_helpdesk_user_skill_rel",
        "user_id", "skill_id", string="Helpdesk Skills"
    )
    helpdesk_max_open_tickets = fields.Integer(
        string="Maximum Open Helpdesk Tickets", default=5,
        help="Maximum number of new/in-progress tickets assigned to this user."
    )

    def _helpdesk_open_ticket_count(self):
        self.ensure_one()
        return self.env["erp.helpdesk.ticket"].search_count([
            ("assigned_user_id", "=", self.id),
            ("state", "in", ["new", "in_progress"]),
        ])


class HelpdeskTicket(models.Model):
    _inherit = "erp.helpdesk.ticket"

    support_group_id = fields.Many2one(
        "res.groups", string="Support Group",
        domain=[("users", "!=", False)],
    )
    required_skill_ids = fields.Many2many(
        "erp.helpdesk.skill", "erp_helpdesk_ticket_skill_rel",
        "ticket_id", "skill_id", string="Required Skills"
    )
    assigned_user_id = fields.Many2one(
        "res.users", string="Assigned To", index=True,
        domain=[("share", "=", False)],
    )
    ownership_version = fields.Integer(default=0, readonly=True, copy=False)
    assignment_history_ids = fields.One2many(
        "erp.helpdesk.assignment.history", "ticket_id",
        string="Assignment History", readonly=True
    )

    def action_open_assignment_wizard(self):
        self.ensure_one()
        if not self.env.user.has_group("erp_helpdesk_student.group_helpdesk_manager"):
            raise AccessError(_("Only Helpdesk Managers can assign tickets."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Assign Ticket"),
            "res_model": "erp.helpdesk.assignment.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_ticket_id": self.id, "default_expected_version": self.ownership_version},
        }

    def _assignment_eligible(self, user):
        self.ensure_one()
        if not user or user.share or not user.active:
            return False, _("Select an active internal user.")
        if self.support_group_id and user not in self.support_group_id.users:
            return False, _("The selected user is not a member of the support group.")
        missing = self.required_skill_ids - user.helpdesk_skill_ids
        if missing:
            return False, _("Missing required skills: %s") % ", ".join(missing.mapped("name"))
        if user._helpdesk_open_ticket_count() >= user.helpdesk_max_open_tickets:
            return False, _("The selected user has reached their open-ticket capacity.")
        return True, False

    def action_assign_to(self, user_id, reason, expected_version, force=False):
        """Assign atomically; a stale wizard cannot overwrite a newer assignment."""
        self.ensure_one()
        if not self.env.user.has_group("erp_helpdesk_student.group_helpdesk_manager"):
            raise AccessError(_("Only Helpdesk Managers can assign or reassign tickets."))
        reason = (reason or "").strip()
        if not reason:
            raise ValidationError(_("Please enter an assignment reason."))

        # Serialize competing assignments to this ticket.
        self.env.cr.execute(
            'SELECT id FROM erp_helpdesk_ticket WHERE id = %s FOR UPDATE', [self.id]
        )
        self.invalidate_recordset(["assigned_user_id", "ownership_version", "support_group_id", "required_skill_ids", "state"])
        if self.ownership_version != expected_version:
            raise UserError(_("This ticket was assigned by someone else. Close this window and reopen it."))
        if self.state == "closed":
            raise UserError(_("A closed ticket cannot be assigned."))

        target = self.env["res.users"].browse(user_id).exists()
        if not target:
            raise ValidationError(_("Choose a valid assignee."))
        ok, error = self._assignment_eligible(target)
        if not ok and not force:
            raise UserError(error)
        if force and not self.env.user.has_group("erp_helpdesk_student.group_helpdesk_manager"):
            raise AccessError(_("You are not allowed to override assignment rules."))

        previous = self.assigned_user_id
        self.write({"assigned_user_id": target.id, "ownership_version": self.ownership_version + 1})
        self.env["erp.helpdesk.assignment.history"].create({
            "ticket_id": self.id,
            "previous_user_id": previous.id or False,
            "new_user_id": target.id,
            "changed_by_id": self.env.user.id,
            "reason": reason,
            "was_overridden": bool(force and not ok),
            "ownership_version": self.ownership_version,
        })
        return True


class HelpdeskAssignmentHistory(models.Model):
    _name = "erp.helpdesk.assignment.history"
    _description = "Helpdesk Assignment History"
    _order = "create_date desc, id desc"

    ticket_id = fields.Many2one("erp.helpdesk.ticket", required=True, ondelete="cascade", index=True)
    previous_user_id = fields.Many2one("res.users", string="Previous Assignee", readonly=True)
    new_user_id = fields.Many2one("res.users", string="New Assignee", required=True, readonly=True)
    changed_by_id = fields.Many2one("res.users", string="Changed By", required=True, readonly=True)
    changed_at = fields.Datetime(string="Changed At", default=fields.Datetime.now, required=True, readonly=True)
    reason = fields.Text(required=True, readonly=True)
    was_overridden = fields.Boolean(readonly=True)
    ownership_version = fields.Integer(readonly=True)
