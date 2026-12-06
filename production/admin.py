from django.contrib import admin

from .models import PrintJob, ProductionMaterial


class ProductionMaterialInline(admin.TabularInline):
    model = ProductionMaterial
    extra = 1


@admin.register(PrintJob)
class PrintJobAdmin(admin.ModelAdmin):
    list_display = (
        "number", "branch", "customer", "product", "quantity",
        "status", "assigned_machine", "estimated_cost", "actual_cost",
        "started_at", "completed_at",
    )
    list_filter = ("status", "branch")
    search_fields = ("number", "customer__name")
    inlines = [ProductionMaterialInline]
    readonly_fields = ("created_at", "updated_at")
