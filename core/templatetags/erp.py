"""Template helpers shared by the ERP UI: attribute lookup, status badges,
money formatting and form field rendering."""
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()

__all__ = ["get_attr", "badge", "money"]


@register.filter
def get_attr(obj, name):
    """Resolve ``object.attr`` (or dotted ``a.b.c``) including zero-arg
    methods and properties; returns ``""`` when nothing resolves."""
    if obj is None:
        return ""
    value = obj
    for part in str(name).split("."):
        if part == "":
            continue
        if isinstance(value, dict):
            value = value.get(part)
            continue
        try:
            value = getattr(value, part)
        except AttributeError:
            try:
                value = value[part]
            except (KeyError, TypeError):
                return ""
        if callable(value):
            try:
                value = value()
            except TypeError:
                return ""
    return value if value is not None else ""


_BADGE_CLASS = {
    "DRAFT": "badge-soft-secondary",
    "SENT": "badge-soft-primary",
    "ACCEPTED": "badge-soft-success",
    "EXPIRED": "badge-soft-dark",
    "CANCELLED": "badge-soft-danger",
    "CONFIRMED": "badge-soft-primary",
    "COMPLETED": "badge-soft-success",
    "PAID": "badge-soft-success",
    "PARTIALLY_PAID": "badge-soft-warning",
    "PARTIALLY_RECEIVED": "badge-soft-warning",
    "OVERDUE": "badge-soft-danger",
    "RECEIVED": "badge-soft-success",
    "NEW": "badge-soft-secondary",
    "PREPRESS": "badge-soft-info",
    "SCHEDULED": "badge-soft-primary",
    "PRINTING": "badge-soft-warning",
    "FINISHING": "badge-soft-info",
    "QC": "badge-soft-dark",
    "OPEN": "badge-soft-danger",
    "IN_PROGRESS": "badge-soft-warning",
    "AVAILABLE": "badge-soft-success",
    "RUNNING": "badge-soft-primary",
    "MAINTENANCE": "badge-soft-warning",
    "BREAKDOWN": "badge-soft-danger",
}


@register.filter
def badge(value):
    """Utility class for rendering a status value as a soft badge."""
    key = str(value or "").upper()
    return _BADGE_CLASS.get(key, "badge-soft-secondary")


@register.filter
def money(value, currency="GHS"):
    """Format a Decimal as currency; safe for None and non-numeric input."""
    if value is None or value == "":
        return ""
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return value
    return f"{amount:,.2f} {currency}"