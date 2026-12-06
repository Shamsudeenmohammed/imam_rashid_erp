from django.contrib import admin

from .models import Partner


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = (
        "name", "kind", "code", "branch", "contact_person",
        "phone", "email", "credit_limit", "is_active",
    )
    list_filter = ("kind", "is_active", "branch")
    search_fields = ("name", "code", "contact_person", "phone", "email")
    readonly_fields = ("created_at", "updated_at")
