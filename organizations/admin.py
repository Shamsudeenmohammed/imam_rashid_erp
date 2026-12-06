from django.contrib import admin

from .models import Branch, BranchAccess, Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "registration_number", "currency", "is_active")
    search_fields = ("name", "registration_number", "email")
    list_filter = ("is_active",)

    def has_add_permission(self, request):
        # The ERP is configured for a single organization; seeding uses init_erp.
        return False

    def has_delete_permission(self, request, obj=None):
        # Organizations are soft-disabled, never deleted — every record hangs off them.
        return False


class BranchAccessInline(admin.TabularInline):
    model = BranchAccess
    extra = 0
    autocomplete_fields = ("user",)
    filter_horizontal = ("roles",)
    can_delete = False


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "organization", "manager", "is_active")
    search_fields = ("name", "code", "address")
    list_filter = ("is_active", "organization")
    autocomplete_fields = ("manager",)
    inlines = [BranchAccessInline]

    def has_delete_permission(self, request, obj=None):
        # Branches are deactivated, never deleted — stock and history belong to them.
        return False


@admin.register(BranchAccess)
class BranchAccessAdmin(admin.ModelAdmin):
    list_display = ("user", "branch", "is_primary", "is_active")
    list_filter = ("is_active", "is_primary", "branch")
    search_fields = ("user__username", "user__first_name", "branch__name")
    filter_horizontal = ("roles",)

    def has_delete_permission(self, request, obj=None):
        # Use the grant/revoke toggle instead; deleting destroys history.
        return False