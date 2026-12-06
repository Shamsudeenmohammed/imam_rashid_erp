from django.contrib import admin

from .models import (
    GoodsReceipt,
    GoodsReceiptLine,
    PurchaseOrder,
    PurchaseOrderLine,
)


class PurchaseOrderLineInline(admin.TabularInline):
    model = PurchaseOrderLine
    extra = 1


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ("number", "supplier", "branch", "date", "status")
    list_filter = ("status", "branch")
    search_fields = ("number", "supplier__name")
    inlines = [PurchaseOrderLineInline]
    readonly_fields = ("created_at", "updated_at")


class GoodsReceiptLineInline(admin.TabularInline):
    model = GoodsReceiptLine
    extra = 1


@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(admin.ModelAdmin):
    list_display = ("number", "purchase_order", "branch", "received_at", "status")
    list_filter = ("status", "branch")
    search_fields = ("number",)
    inlines = [GoodsReceiptLineInline]
    readonly_fields = ("created_at", "updated_at")
