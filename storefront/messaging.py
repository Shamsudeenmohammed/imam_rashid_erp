"""Outbound customer notifications through the SailUp API.

The storefront uses SailUp for transactional and promotional email plus SMS.
The HTTP client intentionally uses only the Python standard library, matching the
approach used for Paystack so no additional runtime dependency is required.
"""

import json
import logging
import urllib.error
import urllib.request
from django.conf import settings

__all__ = [
    "SailUpError",
    "send_email",
    "send_sms",
    "notify_contact",
    "notify_newsletter",
    "notify_order_paid",
    "notify_order_failed",
]

logger = logging.getLogger(__name__)


class SailUpError(Exception):
    """Raised when SailUp rejects a request or cannot be reached."""


def _request(method, path, payload=None):
    api_key = getattr(settings, "SAILUP_API_KEY", "")
    if not api_key:
        raise SailUpError("SailUp is not configured. Add SAILUP_API_KEY to your environment.")

    base_url = getattr(settings, "SAILUP_BASE_URL", "https://api.sailup.io/v1").rstrip("/")
    url = f"{base_url}{path}"
    data = None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            raw_body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raw_body = exc.read().decode("utf-8", errors="replace")
        message = f"SailUp returned HTTP {exc.code}."
        try:
            parsed = json.loads(raw_body)
            message = parsed.get("error") or parsed.get("message") or message
        except (TypeError, ValueError):
            pass
        logger.warning("SailUp HTTP error: %s %s", exc.code, raw_body[:500])
        raise SailUpError(message) from exc
    except urllib.error.URLError as exc:
        logger.warning("SailUp network error: %s", exc)
        raise SailUpError("We could not reach SailUp. Please try again later.") from exc

    try:
        parsed = json.loads(raw_body)
    except (TypeError, ValueError) as exc:
        logger.warning("SailUp returned non-JSON: %s", raw_body[:500])
        raise SailUpError("SailUp returned an unexpected response.") from exc

    if not isinstance(parsed, dict):
        raise SailUpError("SailUp returned an unexpected response.")
    return parsed


def send_email(
    *,
    to,
    subject,
    html,
    text=None,
    reply_to=None,
    type="transactional",
    from_email=None,
):
    """Send one transactional or promotional email through SailUp."""
    if not to:
        raise SailUpError("An email recipient is required.")
    payload = {
        "from": from_email or getattr(settings, "SAILUP_EMAIL_FROM", ""),
        "to": to,
        "subject": subject,
        "html": html,
        "type": type,
    }
    if text:
        payload["text"] = text
    if reply_to:
        payload["reply_to"] = reply_to
    return _request("POST", "/emails/", payload)


def send_sms(*, to, body, sender=None):
    """Send one SMS through SailUp."""
    if not to:
        raise SailUpError("An SMS recipient is required.")
    payload = {
        "from": sender or getattr(settings, "SAILUP_SMS_FROM", ""),
        "to": [to],
        "body": body,
    }
    return _request("POST", "/sms/", payload)


def notify_contact(message, *, to_email=None, to_phone=None, from_email=None):
    """Notify the studio by email and SMS after a public contact message."""
    recipient_email = to_email or getattr(settings, "DEFAULT_FROM_EMAIL", "")
    subject = f"New storefront enquiry   {message.subject}"
    text = (
        f"{message.name} sent a new storefront enquiry.\n\n"
        f"Subject: {message.subject}\n\n{message.message}\n\n"
        f"Reply to: {message.email}"
    )
    html = f"""
      <p><strong>{message.name}</strong> sent a new storefront enquiry.</p>
      <p><strong>Subject:</strong> {message.subject}</p>
      <p>{message.message}</p>
      <p><strong>Reply to:</strong> {message.email}</p>
    """
    send_email(
        to=recipient_email,
        subject=subject,
        html=html,
        text=text,
        reply_to=message.email,
        type="transactional",
        from_email=from_email,
    )
    if to_phone:
        send_sms(
            to=to_phone,
            body=f"{message.name}: {message.subject}. {message.message}",
            sender=getattr(settings, "SAILUP_SMS_FROM", ""),
        )


def notify_newsletter(email):
    """Send a promotional newsletter email through SailUp."""
    subject = "You're on the YADA TECH X SMT list"
    text = "Thanks for subscribing to the YADA TECH X SMT newsletter."
    html = f"<p>Thanks for subscribing to the YADA TECH X SMT newsletter.</p>"
    return send_email(
        to=email,
        subject=subject,
        html=html,
        text=text,
        type="promotional",
    )


def notify_order_paid(order, *, from_email=None):
    """Send a paid-order confirmation by email and SMS through SailUp."""
    subject = f"Payment confirmed   {order.reference}"
    text = (
        f"Hi {order.customer_name},\n\n"
        f"We received your payment for order {order.reference}. "
        f"Total: {order.total}.\n\n"
        f"Thank you for shopping with YADA TECH X SMT."
    )
    html = f"""
      <p>Hi {order.customer_name},</p>
      <p>We received your payment for order <strong>{order.reference}</strong>.</p>
      <p>Total: {order.total}</p>
      <p>Thank you for shopping with YADA TECH X SMT.</p>
    """
    send_email(
        to=order.email,
        subject=subject,
        html=html,
        text=text,
        type="transactional",
        from_email=from_email,
    )
    send_sms(
        to=order.phone,
        body=f"Payment received for order {order.reference}. Total GHS {order.total}.",
        sender=getattr(settings, "SAILUP_SMS_FROM", ""),
    )


def notify_order_failed(order, reason=""):
    """Send a failed-payment notification through SailUp."""
    subject = f"Payment update   {order.reference}"
    text = f"Hi {order.customer_name}, your order {order.reference} did not complete."
    if reason:
        text += f" Reason: {reason}"
    html = f"<p>Hi {order.customer_name}, your order <strong>{order.reference}</strong> did not complete.</p>"
    send_email(
        to=order.email,
        subject=subject,
        html=html,
        text=text,
        type="transactional",
    )
    send_sms(
        to=order.phone,
        body=f"Payment did not complete for order {order.reference}.",
        sender=getattr(settings, "SAILUP_SMS_FROM", ""),
    )
