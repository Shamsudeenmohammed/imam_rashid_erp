from django.contrib import admin

from .models import Machine, MaintenancePart, MaintenanceRecord


class MaintenancePartInline(admin.TabularInline):
    model = MaintenancePart
    extra = 1


@admin.register(Machine)
class MachineAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "branch", "status", "machine_type", "is_active")
    list_filter = ("status", "machine_type", "is_active", "branch")
    search_fields = ("name", "code")
    readonly_fields = ("created_at", "updated_at")


@admin.register(MaintenanceRecord)
class MaintenanceRecordAdmin(admin.ModelAdmin):
    list_display = ("machine", "date", "type", "status", "cost", "completed_at")
    list_filter = ("type", "status")
    search_fields = ("machine__name", "description", "note")
    inlines = [MaintenancePartInline]
    readonly_fields = ("created_at", "updated_at")
