from .utils import set_audit_context

__all__ = ["AuditContextMiddleware"]


class AuditContextMiddleware:
    """Captures the current request/user/IP for audit logging.

    Must be positioned after ``django.contrib.auth`` middleware so
    ``request.user`` is populated.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user if getattr(request.user, "is_authenticated", False) else None
        set_audit_context(user=user, ip=request.META.get("REMOTE_ADDR"), request=request)
        try:
            return self.get_response(request)
        finally:
            set_audit_context(user=None, ip=None, request=None)