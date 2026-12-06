"""Purchasing business rules: purchase orders and goods receipts.

Stock increases only through confirmed goods receipts (``PURCHASE`` movements).
Receipts are single-entry points — the supplier, PO and branch are fixed at
creation and receiving is strictly guard-railed against over-receiving.
"""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from audit.utils import record_audit
from inventory.services import default_warehouse, record_movement

from .models import PO_STATUS, RECEIPT_STATUS

__all__ = [
    "confirm_receipt",
    "cancel_receipt",
    "received_quantity_for_po_line",
    "refresh_purchase_order_status",
]


def received_quantity_for_po_line(po_line):
    """Total quantity already received for a PO line across confirmed receipts."""
    from .models import GoodsReceiptLine

    return (
        GoodsReceiptLine.objects.filter(
            receipt__purchase_order=po_line.order,
            receipt__status=dict(RECEIPT_STATUS)["CONFIRMED"],
            product=po_line.product,
        ).aggregate(s=Sum("quantity_received"))["s"]
        or Decimal("0")
    )


def refresh_purchase_order_status(po):
    """Recompute a PO's status from received quantities (truth: the lines)."""
    for line in po.lines.all():
        line.received_quantity = received_quantity_for_po_line(line)
        line.save(update_fields=["received_quantity", "updated_at"])

    if po.is_fully_received:
        po.status = dict(PO_STATUS)["RECEIVED"]
    elif po.lines.filter(received_quantity__gt=0).exists():
        po.status = dict(PO_STATUS)["PARTIALLY_RECEIVED"]
    else:
        po.status = dict(PO_STATUS)["CONFIRMED"]
    po.save(update_fields=["status", "updated_at"])


def validate_no_over_receiving(receipt):
    """Check that every line of the receipt stays within the PO line quantity."""
    for line in receipt.lines.select_related("product"):
        po_line = receipt.purchase_order.lines.filter(product=line.product).first()
        if po_line is None:
            raise ValidationError(
                f"{line.product} is not a line of {receipt.purchase_order.number}."
            )
        already_received = received_quantity_for_po_line(po_line)
        remaining = po_line.quantity - already_received
        if remaining < 0:
            remaining = Decimal("0")
        if line.quantity_received > remaining:
            raise ValidationError(
                f"Quantity for {line.product} exceeds the remaining PO quantity "
                f"({remaining} left)."
            )


def confirm_receipt(receipt, *, user=None):
    """Confirm a draft goods receipt: post PURCHASE movements and update the PO."""
    if receipt.status != dict(RECEIPT_STATUS)["DRAFT"]:
        raise ValidationError("Only draft receipts can be confirmed.")

    if not receipt.lines.exists():
        raise ValidationError("Cannot confirm a receipt without lines.")

    warehouse = default_warehouse(receipt.branch)
    if warehouse is None:
        raise ValidationError(
            "No active warehouse exists for this branch. Create one before receiving goods."
        )

    validate_no_over_receiving(receipt)

    with transaction.atomic():
        for line in receipt.lines.select_related("product"):
            product = line.product
            if product is not None and product.tracks_stock:
                record_movement(
                    product=product,
                    warehouse=warehouse,
                    movement_type="PURCHASE",
                    quantity=line.quantity_received,
                    unit_value=line.unit_cost,
                    reference=receipt,
                    user=user,
                    note=f"Receipt {receipt.number} for {receipt.purchase_order.number}",
                )

        receipt.status = dict(RECEIPT_STATUS)["CONFIRMED"]
        receipt.save(update_fields=["status", "updated_at"])
        po = receipt.purchase_order
        refresh_purchase_order_status(po)

    record_audit(
        "confirm",
        model="purchasing.GoodsReceipt",
        object_id=receipt.pk,
        object_repr=receipt.number,
        previous={"status": dict(RECEIPT_STATUS)["DRAFT"]},
        new={"status": dict(RECEIPT_STATUS)["CONFIRMED"]},
        organization=receipt.organization,
        branch=receipt.branch,
        message=f"Receipt {receipt.number} confirmed; stock posted.",
    )
    return receipt


def cancel_receipt(receipt, *, user=None):
    """Reverse a confirmed receipt: return the stock and reopen the PO."""
    if receipt.status != dict(RECEIPT_STATUS)["CONFIRMED"]:
        raise ValidationError("Only confirmed receipts can be cancelled.")

    warehouse = default_warehouse(receipt.branch)

    with transaction.atomic():
        for line in receipt.lines.select_related("product"):
            product = line.product
            if product is not None and product.tracks_stock and warehouse is not None:
                record_movement(
                    product=product,
                    warehouse=warehouse,
                    movement_type="RETURN_OUT",
                    quantity=line.quantity_received,
                    unit_value=line.unit_cost,
                    reference=receipt,
                    user=user,
                    note=f"Return to supplier after cancelling receipt {receipt.number}",
                )
        receipt.status = dict(RECEIPT_STATUS)["CANCELLED"]
        receipt.save(update_fields=["status", "updated_at"])

        # Reflect the reversal on the PO lines and status
        refresh_purchase_order_status(receipt.purchase_order)

    record_audit(
        "cancel",
        model="purchasing.GoodsReceipt",
        object_id=receipt.pk,
        object_repr=receipt.number,
        previous={"status": dict(RECEIPT_STATUS)["CONFIRMED"]},
        new={"status": dict(RECEIPT_STATUS)["CANCELLED"]},
        organization=receipt.organization,
        branch=receipt.branch,
        message=f"Receipt {receipt.number} cancelled; stock returned.",
    )
    return receipt