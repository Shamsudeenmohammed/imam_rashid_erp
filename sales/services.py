"""Sales business rules: quotations, orders, invoices and payments.

Multi-step operations run inside ``transaction.atomic()``. The only paths that
change stock are ``confirm_order`` (deduct) and ``cancel_order`` (return).
"""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from audit.utils import record_audit
from core.services import next_document_number
from inventory.services import default_warehouse, record_movement

from .models import (
    Invoice,
    InvoiceLine,
    Payment,
    SalesOrder,
    SalesOrderLine,
)

__all__ = [
    "create_order_from_quotation",
    "confirm_order",
    "cancel_order",
    "create_invoice_from_order",
    "record_payment",
]


def _order_from_lines(order, lines):
    for line in lines:
        description = line.description or (line.product.name if line.product else "")
        SalesOrderLine.objects.create(
            order=order,
            product=line.product,
            description=description,
            quantity=line.quantity,
            unit_price=line.unit_price,
        )


def create_order_from_quotation(quotation, *, user=None):
    """Accept a quotation and produce a confirmed sales order (stock deducted)."""
    if quotation.status not in ("SENT", "ACCEPTED"):
        raise ValidationError("Only sent or accepted quotations can be ordered.")

    with transaction.atomic():
        order = SalesOrder.objects.create(
            organization=quotation.organization,
            number=next_document_number("SO", SalesOrder),
            quotation=quotation,
            partner=quotation.partner,
            branch=quotation.branch,
            date=timezone.localdate(),
            status="DRAFT",
        )
        _order_from_lines(order, quotation.lines.all())
        quotation.status = "ACCEPTED"
        quotation.save(update_fields=["status", "updated_at"])

        confirm_order(order, user=user)
        invoice = create_invoice_from_order(order, user=user)

    record_audit(
        "create",
        model="sales.SalesOrder",
        object_id=order.pk,
        object_repr=order.number,
        new={"number": order.number, "status": order.status},
        organization=order.organization,
        branch=order.branch,
        message=f"Order {order.number} created from quotation {quotation.number}.",
    )
    return order, invoice


def confirm_order(order, *, user=None):
    """Confirm a draft order: deduct stock for physical products."""
    if order.status != "DRAFT":
        raise ValidationError(f"Only draft orders can be confirmed (currently: {order.status}).")

    with transaction.atomic():
        warehouse = default_warehouse(order.branch)
        if warehouse is None:
            raise ValidationError(
                "No active warehouse exists for this branch. Create one before confirming sales."
            )

        for line in order.lines.select_related("product"):
            product = line.product
            if product is not None and product.tracks_stock:
                record_movement(
                    product=product,
                    warehouse=warehouse,
                    movement_type="SALE",
                    quantity=line.quantity,
                    unit_value=product.cost_price,
                    reference=order,
                    user=user,
                    note=f"Sale {order.number}",
                    prevent_negative=True,
                )
        order.status = "CONFIRMED"
        order.save(update_fields=["status", "updated_at"])

    return order


def cancel_order(order, *, user=None):
    """Cancel a confirmed order and return the deducted stock."""
    if order.status != "CONFIRMED":
        raise ValidationError("Only confirmed orders can be cancelled.")

    with transaction.atomic():
        warehouse = default_warehouse(order.branch)
        for line in order.lines.select_related("product"):
            product = line.product
            if product is not None and product.tracks_stock and warehouse is not None:
                record_movement(
                    product=product,
                    warehouse=warehouse,
                    movement_type="RETURN_IN",
                    quantity=line.quantity,
                    unit_value=product.cost_price,
                    reference=order,
                    user=user,
                    note=f"Return after cancelling {order.number}",
                )
        order.status = "CANCELLED"
        order.save(update_fields=["status", "updated_at"])
        order.invoices.filter(status="CONFIRMED").update(status="CANCELLED")

    record_audit(
        "cancel",
        model="sales.SalesOrder",
        object_id=order.pk,
        object_repr=order.number,
        new={"status": "CANCELLED"},
        organization=order.organization,
        branch=order.branch,
        message=f"Order {order.number} cancelled; stock returned.",
    )
    return order


def create_invoice_from_order(order, *, user=None):
    """Materialise an invoice from a confirmed order (idempotent)."""
    if order.status != "CONFIRMED":
        raise ValidationError("Only confirmed orders can be invoiced.")

    existing = (
        order.invoices.exclude(status="CANCELLED").order_by("-created_at").first()
    )
    if existing:
        return existing

    with transaction.atomic():
        invoice = Invoice.objects.create(
            organization=order.organization,
            number=next_document_number("INV", Invoice),
            sales_order=order,
            partner=order.partner,
            branch=order.branch,
            date=timezone.localdate(),
            due_date=timezone.localdate(),
            status="CONFIRMED",
        )
        total = Decimal("0")
        for line in order.lines.all():
            total += line.quantity * line.unit_price
            InvoiceLine.objects.create(
                invoice=invoice,
                product=line.product,
                description=line.description,
                quantity=line.quantity,
                unit_price=line.unit_price,
            )
        invoice.total = total
        invoice.save(update_fields=["total", "updated_at"])

    record_audit(
        "create",
        model="sales.Invoice",
        object_id=invoice.pk,
        object_repr=invoice.number,
        new={"number": invoice.number, "total": str(invoice.total)},
        organization=invoice.organization,
        branch=invoice.branch,
        message=f"Invoice {invoice.number} issued for order {order.number}.",
    )
    return invoice


def _refresh_invoice_status(invoice):
    paid = (
        invoice.payments.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    )
    invoice.paid_amount = paid
    if paid >= invoice.total and invoice.total > 0:
        invoice.status = "PAID"
    elif paid > 0:
        invoice.status = "PARTIALLY_PAID"
    else:
        invoice.status = "CONFIRMED"
    invoice.save(update_fields=["paid_amount", "status", "updated_at"])


def record_payment(*, invoice, amount, method, date, branch=None, reference="", note="", user=None):
    """Record money received; never allows overpayment and keeps the invoice
    status consistent with its payments."""
    amount = Decimal(amount)
    if amount <= 0:
        raise ValidationError("Payment amount must be positive.")

    with transaction.atomic():
        if invoice.status in ("CANCELLED", "PAID"):
            raise ValidationError(f"Cannot record a payment against a {invoice.status.lower()} invoice.")
        paid_so_far = (
            invoice.payments.aggregate(s=Sum("amount"))["s"] or Decimal("0")
        )
        outstanding = invoice.total - paid_so_far
        if amount > outstanding:
            raise ValidationError(
                f"Amount exceeds the outstanding balance ({outstanding})."
            )

        payment = Payment.objects.create(
            organization=invoice.organization,
            number=next_document_number("PAY", Payment),
            invoice=invoice,
            branch=branch or invoice.branch,
            date=date,
            amount=amount,
            method=method,
            reference=reference,
            note=note,
            received_by=user,
        )
        _refresh_invoice_status(invoice)

    record_audit(
        "create",
        model="sales.Payment",
        object_id=payment.pk,
        object_repr=payment.number,
        new={"number": payment.number, "amount": str(amount), "method": method},
        organization=invoice.organization,
        branch=invoice.branch,
        message=f"Payment {payment.number} of {amount} recorded against {invoice.number}.",
    )
    return payment