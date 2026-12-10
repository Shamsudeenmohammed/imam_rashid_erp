"""Storefront-specific data.

The public catalogue is served straight from :class:`catalog.Product` so the
ERP stays the single source of truth.  This app adds only the things the ERP
does not need: editable store content, guest orders, contact messages and
newsletter subscribers.

A paid online order is deliberately stored here *and* pushed into the sales
ledger (partner -> sales order -> invoice -> payment).  Keeping the online
order record means a customer can always see a receipt even if an ERP record
needs manual attention later.
"""

import re
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import BaseModel

__all__ = [
    "StoreProfile",
    "OnlineOrder",
    "OnlineOrderItem",
    "ContactMessage",
    "NewsletterSubscriber",
    "PAYMENT_STATUS",
    "FULFILMENT_STATUS",
    "DELIVERY_METHODS",
]

PAYMENT_STATUS = [
    ("PENDING", "Awaiting payment"),
    ("PAID", "Paid"),
    ("FAILED", "Payment failed"),
    ("CANCELLED", "Cancelled"),
]

FULFILMENT_STATUS = [
    ("NEW", "New order"),
    ("PROCESSING", "In progress"),
    ("READY", "Ready for pickup / dispatch"),
    ("COMPLETED", "Completed"),
    ("CANCELLED", "Cancelled"),
]

DELIVERY_METHODS = [
    ("PICKUP", "Pick up from our office"),
    ("DELIVERY", "Deliver to my address"),
]


class StoreProfile(BaseModel):
    """Editable content and contact details for the public storefront.

    There is one profile per organization.  Sensible defaults are baked into
    the fields so the store looks complete before an administrator edits it.
    """

    organization = models.OneToOneField(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="store_profile",
    )
    branch = models.ForeignKey(
        "organizations.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Branch that fulfils online orders by default.",
    )
    is_active = models.BooleanField(default=True)

    # Brand & hero -------------------------------------------------------
    brand_name = models.CharField(
        max_length=200,
        blank=True,
        help_text="Leave blank to use the organization name.",
    )
    tagline = models.CharField(
        max_length=120, blank=True, default="Software, security, print & IT"
    )
    announcement = models.CharField(
        max_length=200,
        blank=True,
        default="Software, CCTV, custom printing & IT gadgets · Nationwide delivery",
    )
    hero_eyebrow = models.CharField(
        max_length=120, blank=True, default="Digital & IT services in Northern"
    )
    hero_title = models.CharField(
        max_length=200, blank=True, default="Technology that works for your business."
    )
    hero_subtitle = models.TextField(
        blank=True,
        default=(
            "We build software, install CCTV systems, print custom T-shirts and "
            "supply reliable laptops and IT accessories — all from one team you "
            "can call."
        ),
    )
    hero_image = models.ImageField(
        upload_to="storefront/hero/",
        blank=True,
        help_text="Optional hero image. Leave blank for the built-in technology collage.",
    )

    # About --------------------------------------------------------------
    about_title = models.CharField(
        max_length=200, blank=True, default="We make technology practical."
    )
    about_lead = models.TextField(
        blank=True,
        default=(
            "We are a digital and IT services company helping businesses run "
            "better, stay secure and look professional — online and on the ground."
        ),
    )
    about_body = models.TextField(
        blank=True,
        default=(
            "We started with a simple belief: technology should solve real "
            "problems, not create new ones. Today our team develops software, "
            "installs and maintains CCTV systems, prints custom apparel and "
            "supplies the laptops and accessories businesses rely on every day.\n\n"
            "You deal directly with the people doing the work. We start by "
            "understanding what you need, explain the options in plain language, "
            "and stay available after delivery. Whether it is a new website, a "
            "camera system for your shop, branded T-shirts for your team or a "
            "batch of laptops, every job gets the same care."
        ),
    )
    mission = models.TextField(
        blank=True,
        default=(
            "To give businesses one reliable partner for the software, security, "
            "printing and IT equipment they need to grow."
        ),
    )
    vision = models.TextField(
        blank=True,
        default=(
            "To be the digital and IT partner businesses in Ghana trust first — "
            "known for practical solutions, honest advice and dependable support."
        ),
    )
    about_image = models.ImageField(
        upload_to="storefront/about/",
        blank=True,
        help_text="Optional image for the about page.",
    )
    years_experience = models.PositiveSmallIntegerField(default=10)
    projects_delivered = models.PositiveIntegerField(default=500)
    happy_clients = models.PositiveIntegerField(default=300)

    # Contact ------------------------------------------------------------
    phone = models.CharField(max_length=30, blank=True)
    whatsapp = models.CharField(
        max_length=30,
        blank=True,
        help_text="WhatsApp number, ideally with country code (e.g. 233...).",
    )
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    business_hours = models.TextField(
        blank=True,
        default="Mon – Fri: 8:00am – 6:00pm\nSaturday: 9:00am – 3:00pm",
    )
    map_url = models.URLField(
        blank=True,
        help_text="Optional Google Maps link. Leave blank to generate one from the address.",
    )

    # Social -------------------------------------------------------------
    instagram_url = models.URLField(blank=True)
    facebook_url = models.URLField(blank=True)
    x_url = models.URLField("X / Twitter URL", blank=True)
    tiktok_url = models.URLField(blank=True)

    # Commerce -----------------------------------------------------------
    delivery_fee = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("25.00"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Flat delivery fee in the organization currency.",
    )
    free_delivery_threshold = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("500.00"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Subtotal above which delivery is free. Set to 0 to disable.",
    )

    class Meta:
        verbose_name = "storefront profile"
        verbose_name_plural = "storefront profile"

    def __str__(self):
        return self.display_brand

    @classmethod
    def load(cls):
        """Return the active profile, or a default unsaved instance."""
        profile = (
            cls.objects.select_related("organization", "branch")
            .filter(is_active=True)
            .first()
        )
        if profile is not None:
            return profile
        from organizations.models import Organization

        organization = Organization.objects.filter(is_active=True).first()
        return cls(organization=organization) if organization else cls()

    # Display helpers ----------------------------------------------------
    @property
    def display_brand(self):
        if self.brand_name:
            return self.brand_name
        if self.organization_id and self.organization:
            return self.organization.name
        return "YADA TECH × SMT"

    @property
    def display_phone(self):
        if self.phone:
            return self.phone
        if self.organization_id and self.organization:
            return self.organization.phone
        return ""

    @property
    def display_email(self):
        if self.email:
            return self.email
        if self.organization_id and self.organization:
            return self.organization.email
        return ""

    @property
    def display_address(self):
        if self.address:
            return self.address
        if self.organization_id and self.organization:
            return self.organization.address
        return ""

    @property
    def display_currency(self):
        if self.organization_id and self.organization:
            return self.organization.currency
        return "GHS"

    @property
    def whatsapp_url(self):
        number = re.sub(r"\D", "", self.whatsapp or self.display_phone)
        if not number:
            return ""
        if number.startswith("0") and len(number) == 10:
            number = "233" + number[1:]
        return f"https://wa.me/{number}"

    @property
    def maps_url(self):
        if self.map_url:
            return self.map_url
        address = self.display_address
        if not address:
            return ""
        from urllib.parse import quote_plus

        return f"https://www.google.com/maps/search/?api=1&query={quote_plus(address)}"

    def delivery_fee_for(self, subtotal):
        """Return the delivery fee for a given cart subtotal."""
        subtotal = Decimal(subtotal)
        if self.free_delivery_threshold and subtotal >= self.free_delivery_threshold:
            return Decimal("0")
        return self.delivery_fee

    def free_delivery_remaining(self, subtotal):
        subtotal = Decimal(subtotal)
        if not self.free_delivery_threshold:
            return Decimal("0")
        remaining = self.free_delivery_threshold - subtotal
        return remaining if remaining > 0 else Decimal("0")

    @property
    def social_links(self):
        links = [
            ("Instagram", self.instagram_url, "bi-instagram"),
            ("Facebook", self.facebook_url, "bi-facebook"),
            ("X", self.x_url, "bi-twitter-x"),
            ("TikTok", self.tiktok_url, "bi-tiktok"),
        ]
        return [link for link in links if link[1]]


class OnlineOrder(BaseModel):
    """A guest checkout, kept independently of the ERP sales ledger."""

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "online order"
        verbose_name_plural = "online orders"
        indexes = [
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["email"]),
            models.Index(fields=["customer", "-created_at"]),
        ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="online_orders",
    )
    branch = models.ForeignKey(
        "organizations.Branch",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="online_orders",
    )
    reference = models.CharField(max_length=32, unique=True)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customer_orders",
        help_text="Customer account that placed this order, when signed in.",
    )
    customer_name = models.CharField(max_length=200)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    delivery_method = models.CharField(
        max_length=10, choices=DELIVERY_METHODS, default="DELIVERY"
    )
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)

    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    status = models.CharField(
        max_length=12, choices=PAYMENT_STATUS, default="PENDING"
    )
    fulfilment_status = models.CharField(
        max_length=12, choices=FULFILMENT_STATUS, default="NEW"
    )
    paystack_reference = models.CharField(max_length=100, blank=True)
    payment_channel = models.CharField(max_length=40, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    # Links to the ERP records created after a successful payment.
    partner = models.ForeignKey(
        "partners.Partner",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="online_orders",
    )
    sales_order = models.ForeignKey(
        "sales.SalesOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="online_orders",
    )
    invoice = models.ForeignKey(
        "sales.Invoice",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="online_orders",
    )
    payment = models.ForeignKey(
        "sales.Payment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="online_orders",
    )
    erp_note = models.TextField(
        blank=True,
        help_text="Automatically populated if the order needs manual ERP attention.",
    )

    def __str__(self):
        return f"{self.reference}   {self.customer_name}"

    @property
    def is_paid(self):
        return self.status == "PAID"

    @property
    def can_retry_payment(self):
        return self.status in ("PENDING", "FAILED")

    @property
    def currency(self):
        if self.organization_id and self.organization:
            return self.organization.currency
        return "GHS"

    @property
    def item_count(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def delivery_address(self):
        parts = [self.address.strip(), self.city.strip()]
        return ", ".join(part for part in parts if part)

    def status_label(self):
        return dict(PAYMENT_STATUS).get(self.status, self.status)

    def fulfilment_label(self):
        return dict(FULFILMENT_STATUS).get(self.fulfilment_status, self.fulfilment_status)

    def delivery_label(self):
        return dict(DELIVERY_METHODS).get(self.delivery_method, self.delivery_method)

    def mark_paid(self, *, reference="", channel=""):
        self.status = "PAID"
        self.paid_at = timezone.now()
        if reference:
            self.paystack_reference = reference
        if channel:
            self.payment_channel = channel
        self.save(
            update_fields=[
                "status",
                "paid_at",
                "paystack_reference",
                "payment_channel",
                "updated_at",
            ]
        )
        return self


class OnlineOrderItem(BaseModel):
    """Snapshot of a cart line at checkout time."""

    class Meta:
        ordering = ("id",)

    order = models.ForeignKey(
        OnlineOrder, on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=50, blank=True)
    unit = models.CharField(max_length=20, default="pcs")
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.quantity} × {self.name}"

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class ContactMessage(BaseModel):
    """Message sent through the public contact form."""

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "contact message"
        verbose_name_plural = "contact messages"

    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.subject}   {self.name}"


class NewsletterSubscriber(BaseModel):
    """Email captured from the storefront footer."""

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "newsletter subscriber"
        verbose_name_plural = "newsletter subscribers"

    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.email
