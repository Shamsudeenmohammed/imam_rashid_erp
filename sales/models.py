from django.conf import settings
from django.db import models
from django.db.models import F, Sum

from core.models import BaseModel, ProtectedDeleteMixin

QUOTATION_STATUS = [
    ("DRAFT", "Draft"),
    ("SENT", "Sent"),
    ("ACCEPTED", "Accepted"),
    ("EXPIRED", "Expired"),
    ("CANCELLED", "Cancelled"),
]

ORDER_STATUS = [
    ("DRAFT", "Draft"),
    ("CONFIRMED", "Confirmed"),
    ("COMPLETED", "Completed"),
    ("CANCELLED", "Cancelled"),
]

INVOICE_STATUS = [
    ("DRAFT", "Draft"),
    ("CONFIRMED", "Confirmed"),
    ("PARTIALLY_PAID", "Partially paid"),
    ("PAID", "Paid"),
    ("OVERDUE", "Overdue"),
    ("CANCELLED", "Cancelled"),
]

PAYMENT_METHOD = [
    ("CASH", "Cash"),
    ("MOBILE_MONEY", "Mobile money"),
    ("BANK_TRANSFER", "Bank transfer"),
    ("CHEQUE", "Cheque"),
    ("CARD", "Card"),
]

__all__ = [
    "Quotation",
    "QuotationLine",
    "SalesOrder",
    "SalesOrderLine",
    "Invoice",
    "InvoiceLine",
    "Payment",
    "QUOTATION_STATUS",
    "ORDER_STATUS",
    "INVOICE_STATUS",
    "PAYMENT_METHOD",
]


class Quotation(BaseModel):
    """Customer price quotation; the first step of a sale."""

    class Meta:
        ordering = ("-date", "number")
        verbose_name = "quotation"
        verbose_name_plural = "quotations"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "number"), name="uniq_org_quotation_number"
            )
        ]

    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="quotations"
    )
    number = models.CharField(max_length=30)
    partner = models.ForeignKey(
        "partners.Partner", on_delete=models.PROTECT, related_name="quotations"
    )
    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="quotations"
    )
    date = models.DateField()
    valid_until = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=15, choices=QUOTATION_STATUS, default="DRAFT"
    )
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.number

    def status_label(self):
        return dict(QUOTATION_STATUS).get(self.status, self.status)

    @property
    def total(self):
        return (
            self.lines.aggregate(t=Sum(F("quantity") * F("unit_price")))["t"] or 0
        )


class QuotationLine(BaseModel):
    quotation = models.ForeignKey(
        Quotation, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )
    description = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)


class SalesOrder(BaseModel):
    """A confirmed instruction to sell; confirmation deducts stock."""

    class Meta:
        ordering = ("-date", "number")
        verbose_name = "sales order"
        verbose_name_plural = "sales orders"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "number"), name="uniq_org_order_number"
            )
        ]

    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="sales_orders"
    )
    number = models.CharField(max_length=30)
    quotation = models.ForeignKey(
        Quotation, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders"
    )
    partner = models.ForeignKey(
        "partners.Partner", on_delete=models.PROTECT, related_name="sales_orders"
    )
    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="sales_orders"
    )
    date = models.DateField()
    status = models.CharField(max_length=15, choices=ORDER_STATUS, default="DRAFT")
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.number

    def status_label(self):
        return dict(ORDER_STATUS).get(self.status, self.status)

    @property
    def total(self):
        return (
            self.lines.aggregate(t=Sum(F("quantity") * F("unit_price")))["t"] or 0
        )


class SalesOrderLine(BaseModel):
    order = models.ForeignKey(SalesOrder, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )
    description = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)


class Invoice(BaseModel):
    """Bill for a sale. ``total`` and ``paid_amount`` are derived by the
    services, never edited directly; status follows from them."""

    class Meta:
        ordering = ("-date", "number")
        verbose_name = "invoice"
        verbose_name_plural = "invoices"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "number"), name="uniq_org_invoice_number"
            )
        ]

    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="invoices"
    )
    number = models.CharField(max_length=30)
    sales_order = models.ForeignKey(
        SalesOrder, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="invoices",
    )
    partner = models.ForeignKey(
        "partners.Partner", on_delete=models.PROTECT, related_name="invoices"
    )
    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="invoices"
    )
    date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=15, choices=INVOICE_STATUS, default="DRAFT")
    total = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, editable=False
    )
    paid_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, editable=False
    )
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.number

    def status_label(self):
        return dict(INVOICE_STATUS).get(self.status, self.status)

    @property
    def outstanding(self):
        return self.total - self.paid_amount

    @property
    def is_overdue(self):
        from django.utils import timezone
        return (
            self.status in ("CONFIRMED", "PARTIALLY_PAID")
            and self.due_date
            and self.due_date < timezone.localdate()
        )


class InvoiceLine(BaseModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )
    description = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)

    @property
    def line_total(self):
        return self.quantity * self.unit_price


class Payment(BaseModel, ProtectedDeleteMixin):
    """Money received against an invoice. Payments never delete; reverse with
    a negative adjustment or a new payment row once cancelled invoices exist."""

    class Meta:
        ordering = ("-date", "number")
        verbose_name = "payment"
        verbose_name_plural = "payments"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "number"), name="uniq_org_payment_number"
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="payment_amount_positive"
            ),
        ]

    delete_guard_message = (
        "Payments are financial history and cannot be deleted. Post a correction instead."
    )

    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="payments"
    )
    number = models.CharField(max_length=30)
    invoice = models.ForeignKey(
        Invoice, on_delete=models.PROTECT, related_name="payments"
    )
    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="payments"
    )
    date = models.DateField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=15, choices=PAYMENT_METHOD, default="CASH")
    reference = models.CharField(max_length=100, blank=True)
    note = models.TextField(blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+" ,
    )

    def __str__(self):
        return f"{self.number} ({self.amount})"

    def method_label(self):
        return dict(PAYMENT_METHOD).get(self.method, self.method)