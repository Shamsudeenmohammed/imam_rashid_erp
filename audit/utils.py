import threading
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

__all__ = [
    "set_audit_context",
    "current_audit_user",
    "current_ip",
    "record_audit",
    "model_snapshot",
]

_context = threading.local()


def set_audit_context(*, user=None, ip=None, request=None):
    _context.user = user
    _context.ip = ip
    _context.request = request


def current_audit_user():
    user = getattr(_context, "user", None)
    if user is not None:
        return user if not user.is_anonymous else None
    request = getattr(_context, "request", None)
    if request is not None and getattr(request.user, "is_authenticated", False):
        return request.user
    return None


def current_ip():
    ip = getattr(_context, "ip", None)
    if ip:
        return ip
    request = getattr(_context, "request", None)
    if request is not None:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.META.get("REMOTE_ADDR")
    return None


def _jsonable(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (date, datetime, time, Decimal, UUID)):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "pk"):
        return value.pk
    return str(value)


def model_snapshot(instance, fields=None):
    """Serializable dict of an instance's concrete field values (FKs -> pk)."""
    snapshot = {}
    for field in fields or instance._meta.concrete_fields:
        try:
            snapshot[field.name] = _jsonable(field.value_from_object(instance))
        except Exception:
            continue
    return snapshot


def record_audit(
    action,
    *,
    model="",
    object_id="",
    object_repr="",
    previous=None,
    new=None,
    message="",
    organization=None,
    branch=None,
    user=None,
):
    """Persist an audit entry using the current request context.

    Sensitive actions should call this after the change is committed so the
    entry reflects the final state.
    """
    from .models import AuditLog

    AuditLog.objects.create(
        user=user or current_audit_user(),
        organization=organization,
        branch=branch,
        action=action,
        model=model or "",
        object_id=str(object_id or ""),
        object_repr=object_repr or "",
        previous=previous or {},
        new=new or {},
        message=message,
        ip_address=current_ip(),
    )