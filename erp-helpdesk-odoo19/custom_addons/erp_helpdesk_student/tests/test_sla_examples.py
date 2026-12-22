from datetime import datetime
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestHelpdeskSlaExamples(TransactionCase):

    def setUp(self):
        super().setUp()
        self.policy = self.env['erp.helpdesk.sla.policy'].create({
            'name': 'SLA Elapsed 60 phút',
            'version': 1,
            'priority': '2',
            'clock_type': 'elapsed',
            'target_minutes': 60,
            'warning_percent': 80,
            'tz': 'UTC',
            'pause_states': 'waiting',
        })
        self.ticket = self.env['erp.helpdesk.ticket'].create({
            'name': 'Ticket test SLA EXAMPLES.md',
            'sla_policy_id': self.policy.id,
            'sla_received_at': datetime(2026, 12, 15, 9, 0, 0),
        })

    def test_01_examples_in_time_and_breached_snapshots(self):
        """Fixture EXAMPLES.md: v1 quá hạn (09:00 -> 10:01), sau đó v2 trong hạn (09:00 -> 09:30)."""
        # v1: Ngoại lệ quá hạn (61 phút > 60 phút)