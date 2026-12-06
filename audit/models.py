import uuid

from django.conf import settings
from django.db import models

from core.models import BaseModel

__all__ = ["AuditLog"]


class AuditLog(BaseModel):
    """Immutable-style audit trail for sensitive business actions.

    Entries are only created through ``audit.utils.record_audit``. The admin
    exposes them read-only; records are never edited or deleted.
    """

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "audit log"
        verbose_name_plural = "audit logs"
        permissions = [
            ("can_view_audit_logs", "Can view audit logs"),
        ]
        indexes = [
            models.Index(fields=["model", "object_id"]),
            models.Index(fields=["action"]),
        ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    branch = models.ForeignKey(
        "organizations.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=50, db_index=True)
    model = models.CharField(max_length=150, db_index=True)
    object_id = models.CharField(max_length=100, blank=True)
    object_repr = models.CharField(max_length=255, blank=True)
    previous = models.JSONField(default=dict, blank=True)
    new = models.JSONField(default=dict, blank=True)
    message = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    def __str__(self):
        return f"{self.action} {self.model}#{self.object_id} by {self.user}"

    @classmethod
    def actions(cls):
        return {
            "create": "Create",
            "update": "Update",
            "delete": "Delete (soft)",
            "deactivate": "Deactivate",
            "activate": "Activate",
            "login": "Login",
            "logout": "Logout",
            "password_change": "Password change",
            "access_granted": "Access granted",
            "access_revoked": "Access revoked",
            "approve": "Approval",
            "cancel": "Cancellation",
        }