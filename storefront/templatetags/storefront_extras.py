"""Small presentation helpers for the storefront templates."""

from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def money(value, currency=""):
    """Format a decimal as ``GHS 1,250.00`` without losing trailing zeros."""
    if value is None or value == "":
        return ""
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return value
    formatted = f"{amount:,.2f}"
    return f"{currency} {formatted}".strip()


@register.filter
def initials(value):
    words = str(value or "").split()
    return "".join(word[0] for word in words[:2]).upper() or "YS"
