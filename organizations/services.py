"""Reusable business services for organizations & branch access.

Views stay thin; business rules that must be applied consistently live here.
"""

from .models import BranchAccess

__all__ = ["enforce_single_primary"]


def enforce_single_primary(access: BranchAccess) -> None:
    """Guarantee at most one primary branch access per user.

    A partial database constraint (``uniq_user_primary_branch``) is the
    backstop; this service keeps the rule friendly and explicit for the
    create/update workflows that call it inside an atomic transaction.
    """
    if access.is_primary:
        BranchAccess.objects.filter(user=access.user).exclude(pk=access.pk).update(
            is_primary=False
        )
    elif not BranchAccess.objects.filter(
        user=access.user, is_primary=True
    ).exclude(pk=access.pk).exists():
        # If no other primary exists, make this one primary.
        access.is_primary = True
        access.save(update_fields=["is_primary"])