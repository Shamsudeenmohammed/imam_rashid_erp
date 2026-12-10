from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver

from audit.models import AuditLog
from audit.utils import current_ip

__all__ = []


@receiver(user_logged_in)
def _audit_login(sender, request, user, **kwargs):
    if getattr(user, "is_customer", False):
        return  # shopper accounts are not ERP activity
    org = getattr(user, "organization", None)
    branch = user.primary_branch.branch if getattr(user, "primary_branch", None) else None
    AuditLog.objects.create(
        user=user,
        organization=org,
        branch=branch,
        action="login",
        model="accounts.User",
        object_id=user.pk,
        object_repr=str(user),
        message=f"User '{user.username}' signed in.",
        ip_address=current_ip(),
    )


@receiver(user_logged_out)
def _audit_logout(sender, request, user, **kwargs):
    if user is None:
        return
    if getattr(user, "is_customer", False):
        return  # shopper accounts are not ERP activity
    org = getattr(user, "organization", None)
    branch = user.primary_branch.branch if getattr(user, "primary_branch", None) else None
    AuditLog.objects.create(
        user=user,
        organization=org,
        branch=branch,
        action="logout",
        model="accounts.User",
        object_id=user.pk,
        object_repr=str(user),
        message=f"User '{user.username}' signed out.",
        ip_address=current_ip(),
    )