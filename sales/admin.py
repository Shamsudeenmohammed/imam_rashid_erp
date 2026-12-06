from django.contrib import admin

from .models import (
    Invoice,
    InvoiceLine,
    Payment,
    Quotation,
    QuotationLine,
    SalesOrder,
    SalesOrderLine,
)


class QuotationLineInline(admin.TabularInline):
    model = QuotationLine
    extra = 1


@admin.register(Quotation)
class QuotationAdmin(admin.ModelAdmin):
    list_display = ("number", "partner", "branch", "date", "valid_until", "status")
    list_filter = ("status", "branch")
    search_fields = ("number", "partner__name")
    inlines = [QuotationLineInline]
    readonly_fields = ("created_at", "updated_at")


class SalesOrderLineInline(admin.TabularInline):
    model = SalesOrderLine
    extra = 1


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = ("number", "partner", "branch", "date", "status")
    list_filter = ("status", "branch")
    search_fields = ("number", "partner__name")
    inlines = [SalesOrderLineInline]
    readonly_fields = ("created_at", "updated_at")


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 1


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
        "number", "partner", "branch", "date", "due_date",
        "status", "total", "paid_amount",
    )
    list_filter = ("status", "branch")
    search_fields = ("number", "partner__name")
    inlines = [InvoiceLineInline]
    readonly_fields = ("total", "paid_amount", "created_at", "updated_at")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "number", "invoice", "branch", "date", "amount",
        "method", "reference", "received_by",
    )
    list_filter = ("method", "branch")
    search_fields = ("number", "reference", "invoice__number")
    readonly_fields = ("created_at", "updated_at")
