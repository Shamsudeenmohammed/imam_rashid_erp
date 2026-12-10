"""Small presentation helpers for the storefront templates."""

import html
import re
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()

_SPACE_RUN = re.compile(r"[ \t]{2,}")
_TITLE_DASH = re.compile(r"\s*[—–]\s*")
_EN_DASH = re.compile(r"\s*–\s*")
_EM_DASH = re.compile(r"\s*—\s*")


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


def _unescape_text(value):
    return html.unescape(html.unescape(str(value or ""))).replace("\xa0", " ")


@register.filter(name="clean_title")
def clean_title(value):
    """Turn title dashes into a readable colon: ``Laptop: Ultrabook 14``."""
    text = _TITLE_DASH.sub(": ", _unescape_text(value))
    return _SPACE_RUN.sub(" ", text).strip()


@register.filter
def clean_copy(value):
    """Replace dash artifacts with natural punctuation and single spaces."""
    text = _unescape_text(value)
    text = re.sub(r"\A\s*[—–]\s*", "", text)
    text = re.sub(r"\s*[—–]\s*\Z", "", text)
    text = _EN_DASH.sub(" to ", text)
    text = _EM_DASH.sub(", ", text)
    text = _SPACE_RUN.sub(" ", text)
    text = text.replace(" ,", ",").replace(" .", ".")
    return text.strip()


@register.filter
def unit_label(value):
    """Friendly unit names: ``pcs`` becomes ``item``, not ``per pcs``."""
    label = str(value or "").strip()
    aliases = {
        "pc": "item",
        "pcs": "item",
        "piece": "piece",
        "pieces": "piece",
        "unit": "item",
        "units": "item",
    }
    return aliases.get(label.lower(), label)
