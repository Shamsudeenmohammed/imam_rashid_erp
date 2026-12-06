from django.test import TestCase

from organizations.models import Organization

from .models import AuditLog
from .utils import model_snapshot, record_audit


class RecordAuditTests(TestCase):
    def test_record_audit_creates_entry(self):
        record_audit(
            "approve",
            model="organizations.Organization",
            object_id=1,
            object_repr="Org",
            message="Approved.",
        )
        entry = AuditLog.objects.latest("created_at")
        self.assertEqual(entry.action, "approve")
        self.assertEqual(entry.object_repr, "Org")
        self.assertEqual(entry.message, "Approved.")

    def test_record_audit_captures_explicit_context(self):
        org = Organization.objects.create(name="Org", currency="GHS")
        record_audit(
            "update",
            model="organizations.Organization",
            object_id=org.pk,
            object_repr=org.name,
            organization=org,
        )
        entry = AuditLog.objects.latest("created_at")
        self.assertEqual(entry.organization_id, org.pk)

    def test_actions_registry_remains_stable(self):
        actions = AuditLog.actions()
        for expected in ("create", "update", "approve", "cancel", "deactivate", "activate"):
            self.assertIn(expected, actions)


class ModelSnapshotTests(TestCase):
    def test_model_snapshot_serializes_fk_to_pk(self):
        org = Organization.objects.create(name="Org", currency="GHS")
        snapshot = model_snapshot(org)
        self.assertEqual(snapshot["name"], "Org")
        self.assertEqual(snapshot["currency"], "GHS")

    def test_model_snapshot_returns_dict(self):
        org = Organization.objects.create(name="Org", currency="GHS")
        self.assertIsInstance(model_snapshot(org), dict)