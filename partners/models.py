from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import ActiveModel, BaseModel

PARTNER_KIND = [
    ("CUSTOMER", "Customer"),
    ("SUPPLIER", "Supplier"),
    ("BOTH", "Customer & supplier"),
]

__all__ = ["Partner", "PARTNER_KIND"]


class Partner(BaseModel, ActiveModel):
    """A customer, supplier, or both.

    One record holds both faces of a business contact — never two models for
    the same entity. Balances are NOT stored: they are derived from invoices,
    payments and purchase orders (single source of truth).
    """

    class Meta:
        ordering = ("name",)
        verbose_name = "partner"
        verbose_name_plural = "partners"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"),
                condition=~Q(code=""),
                name="uniq_org_partner_code",
            ),
            models.CheckConstraint(
                condition=Q(credit_limit__gte=0), name="partner_credit_limit_nonneg"
            ),
        ]

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.PROTECT,
        related_name="partners",
    )
    kind = models.CharField(max_length=12, choices=PARTNER_KIND, default="CUSTOMER")
    name = models.CharField(max_length=200)
    code = models.CharField(
        "partner code", max_length=30, blank=True,
        help_text="Optional short unique code, e.g. CUST-001.",
    )
    branch = models.ForeignKey(
        "organizations.Branch",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="partners",
        verbose_name="home branch",
    )
    contact_person = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    tax_id = models.CharField("tax / TIN number", max_length=50, blank=True)
    credit_limit = models.DecimalField(
        "credit limit", max_digits=14, decimal_places=2, default=0
    )
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.name

    def kind_label(self):
        return dict(PARTNER_KIND).get(self.kind, self.kind)

    @property
    def is_customer(self):
        return self.kind in ("CUSTOMER", "BOTH")

    @property
    def is_supplier(self):
        return self.kind in ("SUPPLIER", "BOTH")

    @property
    def outstanding_receivable(self):
        """Customer side: total invoiced - total paid (calls aggregate FKs)."""
        from django.db.models import Sum

        invoiced = (
            self.invoices.exclude(status="CANCELLED").aggregate(
                t=Sum("total")
            )["t"]
            or 0
        )
        paid = (
            self.payments.aggregate(t=Sum("amount"))["t"] or 0
        )
        return invoiced - paid

    @property
    def outstanding_payable(self):
        """Supplier side: total purchased - total paid to them."""
        from django.db.models import Sum

        purchased = (
            self.purchase_orders.exclude(status="CANCELLED").aggregate(
                t=Sum("total")
            )["t"]
            or 0
        )
        paid = (
            self.payments.aggregate(t=Sum("amount"))["t"] or 0
        )
        return purchased - paid