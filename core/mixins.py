from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied

__all__ = ["PermRequiredMixin"]


class PermRequiredMixin(PermissionRequiredMixin):
    """PermissionRequiredMixin that raises 403 (not login redirect) for
    authenticated users who lack the required permission."""

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied
        return super().handle_no_permission()