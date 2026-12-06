from django.db.models.deletion import ProtectedError
from django.test import TestCase

from organizations.models import Branch, Organization


class ProtectedDeleteMixinTests(TestCase):
    """``ProtectedDeleteMixin`` forbids hard deletion.

    Tested on unsaved instances on purpose: the guard raises before the model
    ever touches the database, which keeps the test independent of migrations.
    """

    def test_delete_raises_protected_error_before_database(self):
        for instance in (
            Organization(name="Unsaved", currency="GHS"),
            Branch(name="Unsaved", code="X-0"),
        ):
            with self.assertRaises(ProtectedError):
                instance.delete()

    def test_guard_message_is_instructive(self):
        org = Organization(name="Unsaved", currency="GHS")
        with self.assertRaises(ProtectedError) as ctx:
            org.delete()
        self.assertIn("deactivate", str(ctx.exception))