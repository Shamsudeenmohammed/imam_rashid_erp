from django.db import models
from django.db.models import F, Sum

from core.models import BaseModel

PO_STATUS = [
    ("DRAFT", "Draft"),
    ("CONFIRMED", "Confirmed"),
    ("PARTIALLY_RECEIVED", "Partially received"),
    ("RECEIVED", "Received"),
    ("CANCELLED", "Cancelled"),
]

RECEIPT_STATUS = [
    ("DRAFT", "Draft"),
    ("CONFIRMED", "Confirmed"),
    ("CANCELLED", "Cancelled"),
]

__all__ = [
    "PurchaseOrder",
    "PurchaseOrderLine",
    "GoodsReceipt",
    "GoodsReceiptLine",
    "PO_STATUS",
]


class PurchaseOrder(BaseModel):
    """A purchase order. Stock only increases at goods receipt, never on
    PO creation."""

    class Meta:
        ordering = ("-date", "number")
        verbose_name = "purchase order"
        verbose_name_plural = "purchase orders"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "number"), name="uniq_org_po_number"
            )
        ]

    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="purchase_orders"
    )
    number = models.CharField(max_length=30)
    supplier = models.ForeignKey(
        "partners.Partner",
        on_delete=models.PROTECT,
        related_name="purchase_orders",
        limit_choices_to={"kind__in": ["SUPPLIER", "BOTH"]},
    )
    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="purchase_orders"
    )
    date = models.DateField()
    status = models.CharField(max_length=20, choices=PO_STATUS, default="DRAFT")
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.number

    def status_label(self):
        return dict(PO_STATUS).get(self.status, self.status)

    @property
    def total(self):
        return (
            self.lines.aggregate(t=Sum(F("quantity") * F("unit_cost")))["t"] or 0
        )

    @property
    def is_fully_received(self):
        """All lines fully received with no excess."""
        for line in self.lines.filter(quantity__gt=0):
            if line.received_quantity < line.quantity:
                return False
        return self.lines.exists()


class PurchaseOrderLine(BaseModel):
    order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )
    description = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)
    received_quantity = models.DecimalField(
        "received quantity", max_digits=14, decimal_places=3, default=0
    )

    @property
    def line_cost(self):
        return self.quantity * self.unit_cost

    @property
    def remaining_to_receive(self):
        return self.quantity - self.received_quantity


class GoodsReceipt(BaseModel):
    """A goods receipt posts incoming stock as PURCHASE movements."""

    class Meta:
        ordering = ("-received_at", "number")
        verbose_name = "goods receipt"
        verbose_name_plural = "goods receipts"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "number"), name="uniq_org_receipt_number"
            )
        ]

    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="goods_receipts"
    )
    number = models.CharField(max_length=30)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="receipts"
    )
    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="goods_receipts"
    )
    received_at = models.DateField()
    status = models.CharField(max_length=15, choices=RECEIPT_STATUS, default="DRAFT")
    note = models.TextField(blank=True)

    def __str__(self):
        return self.number

    def status_label(self):
        return dict(RECEIPT_STATUS).get(self.status, self.status)


class GoodsReceiptLine(BaseModel):
    receipt = models.ForeignKey(
        GoodsReceipt, on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="+"
    )
    quantity_received = models.DecimalField(max_digits=14, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2)

    @property
    def line_cost(self):
        return self.quantity_received * self.unit_cost