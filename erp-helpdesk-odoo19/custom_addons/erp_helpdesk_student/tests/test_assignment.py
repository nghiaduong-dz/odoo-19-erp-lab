from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase


class TestHelpdeskAssignment(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager_group = cls.env.ref("erp_helpdesk_student.group_helpdesk_manager")
        cls.skill = cls.env["erp.helpdesk.skill"].create({"name": "Networking"})
        cls.agent = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Assignment Agent", "login": "assignment-agent-test",
            "groups_id": [(6, 0, [cls.env.ref("base.group_user").id])],
            "helpdesk_skill_ids": [(4, cls.skill.id)],
            "helpdesk_max_open_tickets": 2,
        })
        cls.manager = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Assignment Manager", "login": "assignment-manager-test",
            "groups_id": [(6, 0, [cls.env.ref("base.group_user").id, cls.manager_group.id])],
        })
        cls.ticket = cls.env["erp.helpdesk.ticket"].create({
            "name": "Test assignment", "required_skill_ids": [(4, cls.skill.id)],
        })

    def test_assign_creates_history(self):
        self.ticket.with_user(self.manager).action_assign_to(
            self.agent.id, "Agent has the required networking skill", 0
        )
        self.assertEqual(self.ticket.assigned_user_id, self.agent)
        self.assertEqual(len(self.ticket.assignment_history_ids), 1)
        self.assertEqual(self.ticket.assignment_history_ids.reason, "Agent has the required networking skill")

    def test_stale_version_is_rejected(self):
        self.ticket.with_user(self.manager).action_assign_to(self.agent.id, "First assignment", 0)
        with self.assertRaises(UserError):
            self.ticket.with_user(self.manager).action_assign_to(self.agent.id, "Stale assignment", 0)
