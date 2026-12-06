from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Read-only audit trail. Records must never be edited or deleted."""

    list_display = (
        "created_at",
        "action",
        "model",
        "object_repr",
        "user",
        "branch",
        "ip_address",
    )
    list_filter = ("action", "model", "branch", "user")
    search_fields = (
        "model",
        "object_id",
        "object_repr",
        "message",
        "user__username",
    )
    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
        "user",
        "organization",
        "branch",
        "action",
        "model",
        "object_id",
        "object_repr",
        "previous",
        "new",
        "message",
        "ip_address",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_export_permission(self, request):
        return False