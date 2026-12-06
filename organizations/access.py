from django.core.exceptions import PermissionDenied

from .models import Branch

__all__ = [
    "is_super_or_owner",
    "user_branches",
    "user_can_access_branch",
    "require_branch_access",
    "default_user_branch",
]


def is_super_or_owner(user):
    return bool(user and user.is_authenticated and (user.is_superuser or user.is_account_owner))


def user_branches(user):
    """Branches the user is authorized to operate in.

    Superusers and the account owner see every active branch.
    """
    if is_super_or_owner(user):
        return Branch.objects.filter(is_active=True).order_by("name")
    return (
        Branch.objects.filter(
            accesses__user=user, accesses__is_active=True, is_active=True
        )
        .distinct()
        .order_by("name")
    )


def user_can_access_branch(user, branch):
    if is_super_or_owner(user):
        return True
    if not user or not user.is_authenticated:
        return False
    return branch.accesses.filter(user=user, is_active=True).exists()


def _really_can_access(user, branch):
    return user_can_access_branch(user, branch) and branch.is_active


def require_branch_access(user, branch, *, view=None):
    """Raises PermissionDenied unless the user may operate on ``branch``."""
    if _really_can_access(user, branch):
        return
    raise PermissionDenied(
        f"You are not authorized to access branch '{branch}'"
        + (f" ({view})" if view else "")
    )


def default_user_branch(user):
    """The user's primary branch, falling back to any accessible branch."""
    for branch in user_branches(user):
        return branch
    return None