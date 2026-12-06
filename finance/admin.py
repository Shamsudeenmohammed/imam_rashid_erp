from django.contrib import admin

from .models import Expense


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("date", "category", "amount", "paid_to", "branch", "recorded_by")
    list_filter = ("category", "branch")
    search_fields = ("paid_to", "receipt_ref", "notes")
    readonly_fields = ("created_at", "updated_at")
