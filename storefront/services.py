"""Storefront business rules.

The important job here is turning a paid online order into ERP records without
ever leaving the customer in the dark.  Payment confirmation and ERP posting
are separated: the order is marked paid first, then the sales ledger is written
inside a savepoint.  If the ledger write fails (for example, no warehouse has
been created yet), the paid order is still recorded and an ``erp_note`` tells
staff exactly what to finish manually.
"""

import logging
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from audit.utils import record_audit
from core.services import next_document_number
from partners.models import Partner
from sales.models import Invoice, InvoiceLine, SalesOrder, SalesOrderLine
from sales.services import confirm_order, create_invoice_from_order, record_payment

from .models import OnlineOrder, OnlineOrderItem, StoreProfile
from .messaging import notify_order_failed, notify_order_paid
from .paystack import amount_to_subunit, generate_reference

__all__ = [
    "create_online_order",
    "mark_order_paid",
    "mark_order_failed",
    "sync_paid_order_to_erp",
    "find_order_by_paystack_reference",
    "order_payment_reference",
]

logger = logging.getLogger(__name__)


def _store_organization(profile):
    if profile is not None and profile.organization_id:
        return profile.organization
    from organizations.models import Organization

    return Organization.objects.filter(is_active=True).first()


def _store_branch(profile, organization):
    if profile is not None and profile.branch_id:
        return profile.branch
    if organization is not None:
        return organization.branches.filter(is_active=True).first()
    return None


def order_payment_reference(order):
    """A unique Paystack reference for one payment attempt.

    Retrying a failed payment must not reuse a reference, so a short token is
    appended to the human-friendly order reference.  The order reference is
    also stored in Paystack metadata to map every attempt back to the order.
    """
    token = generate_reference(prefix=order.reference)[-10:]
    return f"{order.reference}-{token}"


def create_online_order(*, cart, data, profile=None, customer=None):
    """Create an unpaid online order from the current cart and checkout data.

    ``customer`` links the order to a signed-in customer account.  Guest
    checkouts still work; their details stay on the order itself.
    """
    lines = cart.lines
    if not lines:
        raise ValidationError("Your cart is empty.")

    if customer is not None and not getattr(customer, "is_authenticated", False):
        customer = None

    for line in lines:
        if not line.product.is_active or not line.product.show_in_store:
            raise ValidationError(
                f"'{line.product.name}' is no longer available. Please review your cart."
            )
        if line.unit_price is None or line.unit_price <= 0:
            raise ValidationError(
                f"'{line.product.name}' needs a custom quote. Please contact us."
            )

    subtotal = sum((line.line_total for line in lines), Decimal("0"))
    delivery_method = data.get("delivery_method", "DELIVERY")
    if delivery_method == "DELIVERY":
        delivery_fee = profile.delivery_fee_for(subtotal) if profile else Decimal("0")
    else:
        delivery_fee = Decimal("0")
    total = subtotal + delivery_fee
    if total <= 0:
        raise ValidationError("Your order total must be greater than zero.")

    organization = _store_organization(profile)
    branch = _store_branch(profile, organization)

    reference = None
    for _ in range(10):
        candidate = generate_reference()
        if not OnlineOrder.objects.filter(reference=candidate).exists():
            reference = candidate
            break
    if reference is None:
        raise ValidationError("Could not create an order reference. Please try again.")

    with transaction.atomic():
        order = OnlineOrder.objects.create(
            organization=organization,
            branch=branch,
            reference=reference,
            customer=customer,
            customer_name=data["customer_name"].strip(),
            email=data["email"].strip().lower(),
            phone=data["phone"].strip(),
            delivery_method=delivery_method,
            address=data.get("address", "").strip(),
            city=data.get("city", "").strip(),
            notes=data.get("notes", "").strip(),
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total=total,
            status="PENDING",
        )
        for line in lines:
            OnlineOrderItem.objects.create(
                order=order,
                product=line.product,
                name=line.product.name,
                sku=line.product.code,
                unit=line.product.unit,
                unit_price=line.unit_price,
                quantity=line.quantity,
            )
    return order


def find_order_by_paystack_reference(reference, metadata=None):
    """Resolve a Paystack transaction to an online order.

    The latest attempt is stored on the order; metadata makes older attempts
    (for example after a retry) resolvable as well.
    """
    if reference:
        order = OnlineOrder.objects.filter(paystack_reference=reference).first()
        if order is not None:
            return order
        order = OnlineOrder.objects.filter(reference=reference).first()
        if order is not None:
            return order
    if isinstance(metadata, dict):
        order_reference = metadata.get("order_reference")
        if order_reference:
            return OnlineOrder.objects.filter(reference=order_reference).first()
    return None


def mark_order_paid(order, *, reference="", channel="", source="callback"):
    """Mark a paid order and post it to the ERP exactly once.

    The ERP write is idempotent: an order that already has an invoice is not
    posted twice, which makes callback + webhook races harmless.
    """
    with transaction.atomic():
        order = OnlineOrder.objects.select_for_update().get(pk=order.pk)
        if order.status == "PAID":
            return order

        order.status = "PAID"
        order.paid_at = timezone.now()
        if reference:
            order.paystack_reference = reference
        if channel:
            order.payment_channel = channel
        order.save(
            update_fields=[
                "status",
                "paid_at",
                "paystack_reference",
                "payment_channel",
                "updated_at",
            ]
        )

        try:
            with transaction.atomic():
                _post_paid_order_to_erp(order)
        except Exception as exc:  # pragma: no cover - defensive path
            logger.exception("Could not post online order %s to the ERP", order.reference)
            order.erp_note = (
                "Payment received, but the ERP records need attention: "
                f"{exc}"
            )
            order.save(update_fields=["erp_note", "updated_at"])

    record_audit(
        "approve",
        model="storefront.OnlineOrder",
        object_id=order.pk,
        object_repr=order.reference,
        new={"status": "PAID", "total": str(order.total), "source": source},
        organization=order.organization,
        branch=order.branch,
        message=f"Online order {order.reference} paid via Paystack.",
    )

    try:
        notify_order_paid(order)
    except Exception as exc:
        logger.warning("SailUp paid-order notification failed for %s: %s", order.reference, exc)

    return order


def mark_order_failed(order, reason=""):
    if order.status == "PAID":
        return order
    order.status = "FAILED"
    order.save(update_fields=["status", "updated_at"])

    try:
        notify_order_failed(order, reason=reason)
    except Exception as exc:
        logger.warning("SailUp failed-order notification failed for %s: %s", order.reference, exc)

    return order


def sync_paid_order_to_erp(order):
    """Public retry hook for staff (used by the admin action)."""
    if order.status != "PAID":
        raise ValidationError("Only paid orders can be posted to the ERP.")
    with transaction.atomic():
        _post_paid_order_to_erp(order)
    return order


def _post_paid_order_to_erp(order):
    """Create/find the partner, sales order, invoice and payment."""
    if order.invoice_id:
        return order

    organization = order.organization or _store_organization(None)
    branch = order.branch or _store_branch(None, organization)
    if organization is None or branch is None:
        raise ValidationError(
            "No active organization/branch is available for the online order."
        )

    partner = (
        Partner.objects.filter(
            organization=organization, email__iexact=order.email
        ).first()
    )
    if partner is None:
        partner = Partner.objects.create(
            organization=organization,
            kind="CUSTOMER",
            name=order.customer_name,
            email=order.email,
            phone=order.phone,
            address=order.delivery_address,
            branch=branch,
            notes=f"Created from online order {order.reference}.",
        )
    elif partner.kind == "SUPPLIER":
        partner.kind = "BOTH"
        partner.save(update_fields=["kind", "updated_at"])

    sales_order = SalesOrder.objects.create(
        organization=organization,
        number=next_document_number("SO", SalesOrder),
        partner=partner,
        branch=branch,
        date=timezone.localdate(),
        status="DRAFT",
        notes=f"Online order {order.reference}.",
    )
    for item in order.items.select_related("product"):
        SalesOrderLine.objects.create(
            order=sales_order,
            product=item.product,
            description=item.name,
            quantity=item.quantity,
            unit_price=item.unit_price,
        )
    if order.delivery_fee > 0:
        SalesOrderLine.objects.create(
            order=sales_order,
            product=None,
            description="Delivery fee",
            quantity=1,
            unit_price=order.delivery_fee,
        )

    stock_note = ""
    try:
        confirm_order(sales_order)
        invoice = create_invoice_from_order(sales_order)
    except ValidationError as exc:
        # The catalogue can be sold before a warehouse is configured. Keep the
        # order and invoice intact, but flag it for manual stock allocation.
        stock_note = str(exc)
        invoice = _create_manual_invoice(order, sales_order, partner, branch)

    payment = record_payment(
        invoice=invoice,
        amount=order.total,
        method="CARD",
        date=timezone.localdate(),
        branch=branch,
        reference=order.paystack_reference or order.reference,
        note=f"Online payment for {order.reference} via Paystack.",
    )

    order.partner = partner
    order.sales_order = sales_order
    order.invoice = invoice
    order.payment = payment
    if stock_note:
        order.erp_note = (
            "Invoice issued and paid. Stock was not allocated automatically: "
            f"{stock_note}"
        )
    order.save(
        update_fields=[
            "partner",
            "sales_order",
            "invoice",
            "payment",
            "erp_note",
            "updated_at",
        ]
    )
    return order


def _create_manual_invoice(order, sales_order, partner, branch):
    """Fallback invoice when stock cannot be deducted automatically."""
    invoice = Invoice.objects.create(
        organization=sales_order.organization,
        number=next_document_number("INV", Invoice),
        sales_order=sales_order,
        partner=partner,
        branch=branch,
        date=timezone.localdate(),
        due_date=timezone.localdate(),
        status="CONFIRMED",
        notes=(
            f"Online order {order.reference}. Created without automatic stock "
            "allocation; confirm the sales order when stock is available."
        ),
    )
    total = Decimal("0")
    for line in sales_order.lines.select_related("product"):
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
        message=(
            f"Online invoice {invoice.number} issued for order {order.reference}."
        ),
    )
    return invoice
