from django.contrib import admin

from .models import StockMovement, Warehouse


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "branch", "is_default", "is_active")
    list_filter = ("is_default", "is_active", "branch")
    search_fields = ("name", "code")
    readonly_fields = ("created_at", "updated_at")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "warehouse", "product", "movement_type", "quantity",
        "unit_value", "balance_after", "reference_type", "reference_id",
        "user", "created_at",
    )
    list_filter = ("movement_type", "warehouse")
    search_fields = ("product__name", "note", "reference_type", "reference_id")
    readonly_fields = (
        "warehouse", "product", "movement_type", "quantity",
        "unit_value", "balance_after", "reference_type", "reference_id",
        "transfer_group", "note", "user", "created_at", "updated_at",
    )
