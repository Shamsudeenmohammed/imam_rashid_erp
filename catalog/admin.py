from django.contrib import admin

from .models import Category, Product, ProductImage


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "organization", "is_active")
    list_filter = ("is_active", "organization")
    search_fields = ("name",)
    fields = ("organization", "name", "description", "image", "is_active")


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ("image", "alt_text", "sort_order")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name", "code", "category", "kind", "unit",
        "cost_price", "selling_price", "is_featured", "show_in_store", "is_active",
    )
    list_filter = (
        "kind", "is_active", "is_featured", "show_in_store", "category",
    )
    search_fields = ("name", "code", "description")
    list_editable = ("is_featured", "show_in_store", "is_active")
    readonly_fields = ("slug", "created_at", "updated_at")
    inlines = [ProductImageInline]
    fields = (
        "organization",
        "category",
        "kind",
        "name",
        "slug",
        "code",
        "description",
        "image",
        "unit",
        "cost_price",
        "selling_price",
        "compare_at_price",
        "reorder_level",
        "badge",
        "notes",
        "is_featured",
        "show_in_store",
        "is_active",
        "created_at",
        "updated_at",
    )
