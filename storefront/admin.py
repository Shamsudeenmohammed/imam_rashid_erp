from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import (
    ContactMessage,
    NewsletterSubscriber,
    OnlineOrder,
    OnlineOrderItem,
    StoreProfile,
)
from .services import sync_paid_order_to_erp


@admin.register(StoreProfile)
class StoreProfileAdmin(admin.ModelAdmin):
    list_display = (
        "display_brand", "organization", "phone", "email",
        "delivery_fee", "is_active",
    )
    list_filter = ("is_active", "organization")
    search_fields = ("brand_name", "phone", "email", "organization__name")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        (
            "Brand & hero",
            {
                "fields": (
                    "organization", "branch", "is_active", "brand_name",
                    "tagline", "announcement", "hero_eyebrow", "hero_title",
                    "hero_subtitle", "hero_image",
                )
            },
        ),
        (
            "About page",
            {
                "fields": (
                    "about_title", "about_lead", "about_body", "mission",
                    "vision", "about_image", "years_experience",
                    "projects_delivered", "happy_clients",
                )
            },
        ),
        (
            "Contact details",
            {
                "fields": (
                    "phone", "whatsapp", "email", "address",
                    "business_hours", "map_url",
                )
            },
        ),
        (
            "Social links",
            {
                "fields": (
                    "instagram_url", "facebook_url", "x_url", "tiktok_url",
                )
            },
        ),
        (
            "Commerce",
            {
                "fields": (
                    "delivery_fee", "free_delivery_threshold",
                    "created_at", "updated_at",
                )
            },
        ),
    )

    def has_add_permission(self, request):
        return not StoreProfile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class OnlineOrderItemInline(admin.TabularInline):
    model = OnlineOrderItem
    extra = 0
    can_delete = False
    fields = ("name", "sku", "quantity", "unit", "unit_price")
    readonly_fields = ("name", "sku", "quantity", "unit", "unit_price")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(OnlineOrder)
class OnlineOrderAdmin(admin.ModelAdmin):
    list_display = (
        "reference", "customer_name", "customer", "total", "status",
        "fulfilment_status", "delivery_method", "created_at",
    )
    list_filter = (
        "status", "fulfilment_status", "delivery_method", "created_at",
    )
    list_select_related = ("customer",)
    search_fields = (
        "reference", "customer_name", "email", "phone",
        "paystack_reference", "invoice__number", "customer__email",
    )
    date_hierarchy = "created_at"
    inlines = [OnlineOrderItemInline]
    readonly_fields = (
        "reference", "subtotal", "delivery_fee", "total", "paystack_reference",
        "payment_channel", "paid_at", "partner", "sales_order", "invoice",
        "payment", "erp_note", "created_at", "updated_at",
    )
    fieldsets = (
        (
            "Order",
            {
                "fields": (
                    "reference", "status", "fulfilment_status",
                    "organization", "branch", "created_at",
                )
            },
        ),
        (
            "Customer",
            {
                "fields": (
                    "customer", "customer_name", "email", "phone",
                    "delivery_method", "address", "city", "notes",
                )
            },
        ),
        (
            "Totals",
            {"fields": ("subtotal", "delivery_fee", "total")},
        ),
        (
            "Payment",
            {
                "fields": (
                    "paystack_reference", "payment_channel", "paid_at",
                    "partner", "sales_order", "invoice", "payment",
                    "erp_note", "updated_at",
                )
            },
        ),
    )
    actions = (
        "mark_processing",
        "mark_ready",
        "mark_completed",
        "sync_to_erp",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Mark selected orders as in production")
    def mark_processing(self, request, queryset):
        updated = queryset.exclude(fulfilment_status="COMPLETED").update(
            fulfilment_status="PROCESSING"
        )
        self.message_user(request, f"{updated} order(s) marked in production.")

    @admin.action(description="Mark selected orders ready for pickup / dispatch")
    def mark_ready(self, request, queryset):
        updated = queryset.exclude(fulfilment_status="COMPLETED").update(
            fulfilment_status="READY"
        )
        self.message_user(request, f"{updated} order(s) marked ready.")

    @admin.action(description="Mark selected orders completed")
    def mark_completed(self, request, queryset):
        updated = queryset.update(fulfilment_status="COMPLETED")
        self.message_user(request, f"{updated} order(s) marked completed.")

    @admin.action(description="Post paid orders to the ERP ledger")
    def sync_to_erp(self, request, queryset):
        posted = 0
        failed = 0
        for order in queryset:
            if order.status != "PAID" or order.invoice_id:
                continue
            try:
                sync_paid_order_to_erp(order)
                posted += 1
            except ValidationError as exc:
                failed += 1
                self.message_user(
                    request,
                    f"{order.reference}: {exc.messages[0] if exc.messages else exc}",
                    level=messages.ERROR,
                )
            except Exception as exc:  # pragma: no cover - defensive
                failed += 1
                self.message_user(
                    request,
                    f"{order.reference}: {exc}",
                    level=messages.ERROR,
                )
        if posted:
            self.message_user(request, f"{posted} order(s) posted to the ERP.")
        if failed:
            self.message_user(
                request,
                f"{failed} order(s) still need attention.",
                level=messages.WARNING,
            )


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("created_at", "updated_at")
    actions = ("mark_read", "mark_unread")

    def has_add_permission(self, request):
        return False

    @admin.action(description="Mark selected messages as read")
    def mark_read(self, request, queryset):
        updated = queryset.update(is_read=True)
        self.message_user(request, f"{updated} message(s) marked read.")

    @admin.action(description="Mark selected messages as unread")
    def mark_unread(self, request, queryset):
        updated = queryset.update(is_read=False)
        self.message_user(request, f"{updated} message(s) marked unread.")


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "is_active", "created_at")
    list_filter = ("is_active", "created_at")
    search_fields = ("email",)
    readonly_fields = ("created_at", "updated_at")
    actions = ("activate", "deactivate")

    @admin.action(description="Activate selected subscribers")
    def activate(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} subscriber(s) activated.")

    @admin.action(description="Deactivate selected subscribers")
    def deactivate(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} subscriber(s) deactivated.")
