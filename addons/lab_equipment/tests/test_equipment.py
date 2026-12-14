from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, new_test_user


class TestEquipment(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Equipment = cls.env['lab.equipment']
        cls.category = cls.env.ref('lab_equipment.category_computer')
        cls.internal_user = new_test_user(
            cls.env,
            login='equipment_test_internal',
            groups='base.group_user',
        )
        cls.portal_user = new_test_user(
            cls.env,
            login='equipment_test_portal',
            groups='base.group_portal',
        )

    def _create_equipment(self, **overrides):
        vals = {
            'name': 'Test Laptop',
            'code': 'TEST-EQ-001',
            'category_id': self.category.id,
            'quantity': 3,
            'unit_price': 12000000,
        }
        vals.update(overrides)
        return self.Equipment.create(vals)

    def test_total_value(self):
        equipment = self._create_equipment()
        self.assertEqual(equipment.total_value, 36000000)
        equipment.quantity = 2
        self.assertEqual(equipment.total_value, 24000000)

    def test_state_buttons(self):
        equipment = self._create_equipment()
        equipment.action_start_use()
        self.assertEqual(equipment.state, 'in_use')
        equipment.action_maintenance()
        self.assertEqual(equipment.state, 'maintenance')
        equipment.action_available()
        self.assertEqual(equipment.state, 'available')

    def test_internal_cannot_delete(self):
        equipment = self._create_equipment()
        as_internal = equipment.with_user(self.internal_user)
        self.assertEqual(as_internal.name, 'Test Laptop')
        with self.assertRaises(AccessError):
            as_internal.unlink()

    def test_portal_cannot_read(self):
        equipment = self._create_equipment()
        with self.assertRaises(AccessError):
            equipment.with_user(self.portal_user).read(['name'])
