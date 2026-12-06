"""Minimal Paystack client using only the Python standard library.

The redirect checkout flow is used:

1. ``initialize_transaction`` returns an authorization URL.
2. Paystack redirects the customer back to our callback URL.
3. ``verify_transaction`` confirms the charge server-side before an order is
   marked paid.  A signed webhook provides the same confirmation if the
   customer closes the browser before returning.
"""

import hashlib
import hmac
import json
import logging
import secrets
import urllib.error
import urllib.request
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings

__all__ = [
    "PaystackError",
    "is_configured",
    "demo_mode",
    "amount_to_subunit",
    "generate_reference",
    "initialize_transaction",
    "verify_transaction",
    "verify_webhook_signature",
]

logger = logging.getLogger(__name__)

REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class PaystackError(Exception):
    """Raised when Paystack rejects a request or cannot be reached."""


def is_configured():
    return bool(getattr(settings, "PAYSTACK_SECRET_KEY", ""))


def demo_mode():
    """Allow a local demo checkout only when no key exists and DEBUG is on."""
    return bool(
        getattr(settings, "DEBUG", False)
        and getattr(settings, "STOREFRONT_DEMO_PAYMENTS", False)
        and not is_configured()
    )


def amount_to_subunit(amount):
    """Convert GHS (or any decimal currency) to the integer Paystack expects."""
    value = Decimal(amount) * Decimal("100")
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def generate_reference(prefix="WEB"):
    """Generate a short, unambiguous reference for a payment attempt."""
    token = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(10))
    return f"{prefix}-{token}"


def _request(method, path, payload=None):
    secret = getattr(settings, "PAYSTACK_SECRET_KEY", "")
    if not secret:
        raise PaystackError(
            "Paystack is not configured yet. Add PAYSTACK_SECRET_KEY to your environment."
        )

    base_url = getattr(settings, "PAYSTACK_BASE_URL", "https://api.paystack.co").rstrip("/")
    url = f"{base_url}{path}"
    data = None
    headers = {
        "Authorization": f"Bearer {secret}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "YadaStorefront/1.0",
    }
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            raw_body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raw_body = exc.read().decode("utf-8", errors="replace")
        message = f"Paystack returned HTTP {exc.code}."
        try:
            parsed = json.loads(raw_body)
            message = parsed.get("message") or message
        except (TypeError, ValueError):
            pass
        logger.warning("Paystack HTTP error: %s %s", exc.code, raw_body[:500])
        raise PaystackError(message) from exc
    except urllib.error.URLError as exc:
        logger.warning("Paystack network error: %s", exc)
        raise PaystackError(
            "We could not reach Paystack. Please check your connection and try again."
        ) from exc

    try:
        parsed = json.loads(raw_body)
    except (TypeError, ValueError) as exc:
        logger.warning("Paystack returned non-JSON: %s", raw_body[:500])
        raise PaystackError("Paystack returned an unexpected response.") from exc

    if not parsed.get("status"):
        raise PaystackError(parsed.get("message") or "Paystack rejected the request.")
    return parsed.get("data") or {}


def initialize_transaction(
    *,
    email,
    amount,
    reference,
    callback_url,
    metadata=None,
    currency=None,
):
    """Create a Paystack transaction and return its data (with authorization_url)."""
    payload = {
        "email": email,
        "amount": int(amount),
        "reference": reference,
        "callback_url": callback_url,
        "metadata": metadata or {},
    }
    if currency:
        payload["currency"] = currency
    return _request("POST", "/transaction/initialize", payload)


def verify_transaction(reference):
    """Verify a transaction server-side and return Paystack's data object."""
    return _request("GET", f"/transaction/verify/{reference}")


def verify_webhook_signature(raw_body, signature):
    secret = getattr(settings, "PAYSTACK_SECRET_KEY", "")
    if not secret or not signature:
        return False
    expected = hmac.new(
        secret.encode("utf-8"), raw_body, hashlib.sha512
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
