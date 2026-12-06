"""Inventory services — every stock change flows through here.

Callers wrap multi-step operations in ``transaction.atomic()``. This module
is the single source of truth for on-hand balance (derived from movements).
"""

import uuid as _uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import INCOMING_TYPES, MOVEMENT_TYPES, StockMovement, movement_sign

__all__ = [
    "get_balance",
    "record_movement",
    "adjust_stock",
    "transfer_stock",
    "default_warehouse",
]


def default_warehouse(branch):
    """The branch's default warehouse, falling back to any active one."""
    wh = branch.warehouses.filter(is_active=True, is_default=True).first()
    if wh is None:
        wh = branch.warehouses.filter(is_active=True).first()
    return wh


def get_balance(product, warehouse=None):
    """On-hand balance = sum of signed movements (never a stored quantity)."""
    movements = product.stock_movements.all()
    if warehouse is not None:
        movements = movements.filter(warehouse=warehouse)
    total = Decimal("0")
    for movement_type, quantity in movements.values_list("movement_type", "quantity"):
        total += quantity * movement_sign(movement_type)
    return total


def record_movement(
    *,
    product,
    warehouse,
    movement_type,
    quantity,
    unit_value=None,
    reference=None,
    reference_type="",
    reference_id="",
    transfer_group="",
    note="",
    user=None,
    prevent_negative=False,
):
    """Create one ledger entry and return it (already persisted).

    ``prevent_negative`` guards outgoing stock, raising ValidationError before
    the balance would go below zero.
    """
    if quantity is None or quantity <= 0:
        raise ValidationError("Movement quantity must be a positive number.")

    net = Decimal(quantity) * movement_sign(movement_type)

    if prevent_negative and net < 0:
        balance = get_balance(product, warehouse)
        if balance + net < 0:
            raise ValidationError(
                f"Not enough stock in '{warehouse}' for '{product}' "
                f"(on hand: {balance})."
            )

    current = get_balance(product, warehouse)

    if reference is not None:
        reference_type = f"{reference._meta.app_label}.{reference.__class__.__name__}"
        reference_id = str(reference.pk)

    return StockMovement.objects.create(
        warehouse=warehouse,
        product=product,
        movement_type=movement_type,
        quantity=Decimal(quantity),
        unit_value=unit_value,
        balance_after=current + net,
        reference_type=reference_type,
        reference_id=reference_id,
        transfer_group=transfer_group,
        note=note,
        user=user,
    )


def adjust_stock(
    *,
    product,
    warehouse,
    movement_type,
    quantity,
    note="",
    user=None,
    reference=None,
):
    """Post an adjustment/open/return style movement."""
    valid = {code for code, _ in MOVEMENT_TYPES}
    if movement_type not in valid:
        raise ValidationError(f"Unknown movement type: {movement_type}")
    return record_movement(
        product=product,
        warehouse=warehouse,
        movement_type=movement_type,
        quantity=quantity,
        note=note,
        user=user,
        reference=reference,
        prevent_negative=(movement_type not in INCOMING_TYPES),
    )


def transfer_stock(
    *, product, warehouse_from, warehouse_to, quantity, note="", user=None
):
    """Move stock between warehouses — two ledger legs in one transaction."""
    if warehouse_from.pk == warehouse_to.pk:
        raise ValidationError("Source and destination warehouse must differ.")
    if warehouse_from.branch_id != warehouse_to.branch_id:
        raise ValidationError("Transfers are allowed within the same branch only.")
    group = str(_uuid.uuid4())
    with transaction.atomic():
        record_movement(
            product=product,
            warehouse=warehouse_from,
            movement_type="TRANSFER_OUT",
            quantity=quantity,
            note=note,
            user=user,
            transfer_group=group,
            prevent_negative=True,
        )
        record_movement(
            product=product,
            warehouse=warehouse_to,
            movement_type="TRANSFER_IN",
            quantity=quantity,
            note=note,
            user=user,
            transfer_group=group,
        )
    return group