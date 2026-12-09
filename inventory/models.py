from django.conf import settings
from django.db import models

from core.models import ActiveModel, BaseModel, ProtectedDeleteMixin

MOVEMENT_TYPES = [
    ("OPENING_BALANCE", "Opening balance"),
    ("PURCHASE", "Purchase receipt"),
    ("SALE", "Sale"),
    ("PRODUCTION_CONSUMPTION", "Production consumption"),
    ("PRODUCTION_OUTPUT", "Production output"),
    ("TRANSFER_IN", "Transfer in"),
    ("TRANSFER_OUT", "Transfer out"),
    ("ADJUSTMENT_IN", "Adjustment in"),
    ("ADJUSTMENT_OUT", "Adjustment out"),
    ("RETURN_IN", "Return in"),
    ("RETURN_OUT", "Return out"),
    ("WASTE", "Waste / scrap"),
    ("DAMAGE", "Damage"),
]

INCOMING_TYPES = {
    "OPENING_BALANCE",
    "PURCHASE",
    "PRODUCTION_OUTPUT",
    "TRANSFER_IN",
    "ADJUSTMENT_IN",
    "RETURN_IN",
}

OUTGOING_TYPES = {
    "SALE",
    "PRODUCTION_CONSUMPTION",
    "TRANSFER_OUT",
    "ADJUSTMENT_OUT",
    "RETURN_OUT",
    "WASTE",
    "DAMAGE",
}


def movement_sign(movement_type):
    """+1 for movements that add stock, -1 for movements that remove it."""
    if movement_type in OUTGOING_TYPES:
        return -1
    return 1


__all__ = ["Warehouse", "StockMovement", "MOVEMENT_TYPES"]


class Warehouse(BaseModel, ActiveModel):
    """A stock location within a branch (e.g. main store, production store)."""

    class Meta:
        ordering = ("branch__name", "name")
        verbose_name = "warehouse"
        verbose_name_plural = "warehouses"
        constraints = [
            models.UniqueConstraint(
                fields=("branch", "code"), name="uniq_branch_warehouse_code"
            )
        ]

    branch = models.ForeignKey(
        "organizations.Branch",
        on_delete=models.PROTECT,
        related_name="warehouses",
    )
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20)
    is_default = models.BooleanField(
        default=False,
        help_text="Receiving and sales post to the default warehouse unless stated.",
    )

    def __str__(self):
        return f"{self.name} ({self.code})"


class StockMovement(BaseModel, ProtectedDeleteMixin):
    """The single source of truth for every stock change.

    On-hand balance is derived by summing movements   it is never edited
    directly. Correction movements (ADJUSTMENT_IN/OUT, RETURN_*) are used
    instead of deleting history.

    ``quantity`` is always a positive magnitude; the sign comes from the
    movement type (``movement_sign``).
    """

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "stock movement"
        verbose_name_plural = "stock movements"
        indexes = [
            models.Index(fields=["warehouse", "product"]),
            models.Index(fields=["reference_type", "reference_id"]),
            models.Index(fields=["movement_type"]),
        ]

    delete_guard_message = (
        "Stock movements are permanent ledger entries and cannot be deleted. "
        "Post a reversal or adjustment instead."
    )

    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="movements",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )
    movement_type = models.CharField(
        max_length=30, choices=MOVEMENT_TYPES, db_index=True
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_value = models.DecimalField(
        "unit value", max_digits=14, decimal_places=2, null=True, blank=True
    )
    balance_after = models.DecimalField(
        "balance after movement", max_digits=14, decimal_places=3, null=True, blank=True
    )
    reference_type = models.CharField(max_length=60, blank=True)
    reference_id = models.CharField(max_length=60, blank=True)
    transfer_group = models.CharField(
        max_length=40, blank=True,
        help_text="Links the TRANSFER_OUT and TRANSFER_IN legs of one transfer.",
    )
    note = models.TextField(blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    def __str__(self):
        direction = "+" if self.net_quantity > 0 else "-"
        return f"{self.product} {direction}{self.quantity} @ {self.warehouse}"

    @property
    def net_quantity(self):
        return self.quantity * movement_sign(self.movement_type)

    def type_label(self):
        return dict(MOVEMENT_TYPES).get(self.movement_type, self.movement_type)