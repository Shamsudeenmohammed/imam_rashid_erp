from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db.models.deletion import ProtectedError

from .models import Role, User


@admin.register(User)
class ErpUserAdmin(UserAdmin):
    list_display = (
        "username",
        "first_name",
        "last_name",
        "email",
        "phone",
        "account_type",
        "is_active",
        "is_account_owner",
    )
    list_filter = ("account_type", "is_active", "is_account_owner", "is_staff", "organization")
    search_fields = ("username", "first_name", "last_name", "email", "phone")
    fieldsets = UserAdmin.fieldsets + (
        (
            "Account type",
            {"fields": ("account_type",)},
        ),
        (
            "Contact & preferences",
            {
                "fields": (
                    "phone",
                    "job_title",
                    "organization",
                    "is_account_owner",
                    "default_address",
                    "default_city",
                    "marketing_opt_in",
                ),
            },
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Account information",
            {
                "fields": (
                    "account_type",
                    "phone",
                    "job_title",
                    "organization",
                    "is_account_owner",
                ),
            },
        ),
    )

    def has_delete_permission(self, request, obj=None):
        # Deactivation is the supported lifecycle. Users with activity history
        # or the account owner can never be removed   history would be lost.
        if obj is not None and (
            obj.is_account_owner or obj.audit_logs.exists() or obj.branch_accesses.exists()
        ):
            return False
        return super().has_delete_permission(request, obj)

    def delete_queryset(self, request, queryset):
        # The bulk delete action must respect the model-level delete guards;
        # QuerySet.delete() would otherwise bypass them.
        deleted = 0
        for obj in queryset:
            try:
                obj.delete()
                deleted += 1
            except ProtectedError:
                continue
        self.message_user(
            request,
            f"Deleted {deleted} user(s). Protected users were skipped.",
        )

    def get_readonly_fields(self, request, obj=None):
        readonly = super().get_readonly_fields(request, obj)
        if not request.user.is_superuser:
            return tuple(readonly) + ("is_account_owner", "is_superuser")
        return readonly


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "permission_count", "is_system", "is_active")
    list_filter = ("is_system", "is_active")
    search_fields = ("name", "code", "description")
    filter_horizontal = ("permissions",)

    def get_readonly_fields(self, request, obj=None):
        readonly = super().get_readonly_fields(request, obj)
        if obj and obj.is_system:
            return tuple(readonly) + ("code", "is_system")
        return readonly

    def has_delete_permission(self, request, obj=None):
        # Roles are deactivated, not deleted   history depends on them.
        return False