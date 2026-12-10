from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import Permission

__all__ = ["RoleBackend", "EmailBackend"]


class EmailBackend(ModelBackend):
    """Authenticate a user by email address (case-insensitive).

    Runs alongside Django's username ``ModelBackend``: staff keep logging in
    with their username, while customers sign in with the email address they
    registered.  If several accounts share one email address, an exact
    username match wins; otherwise no account is picked arbitrarily.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or password is None:
            return None
        email = str(username).strip().lower()
        if not email:
            return None

        UserModel = get_user_model()
        try:
            user = UserModel.objects.get(email__iexact=email)
        except UserModel.DoesNotExist:
            return None
        except UserModel.MultipleObjectsReturned:
            user = UserModel.objects.filter(username__iexact=email).first()
            if user is None:
                return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None


class RoleBackend(ModelBackend):
    """Resolves permissions from a user's active roles (via BranchAccess).

    ``ModelBackend`` still runs first so superusers keep their implicit
    permissions. This backend only adds permissions granted through roles and
    the special account-owner rule.

    Results are resolved with a single joined query and cached on the user
    instance for the lifetime of the request (mirroring ``ModelBackend``),
    which keeps repeated ``has_perm()`` checks   sidebar rendering, mixins,
    template ``perms`` lookups   from repeating the same queries.
    """

    def get_user_permissions(self, user_obj, obj=None):
        if obj is not None or not user_obj.is_active:
            return set()
        cache = getattr(user_obj, "_erp_perm_cache", None)
        if cache is not None:
            return cache
        permissions = {
            f"{app_label}.{codename}"
            for app_label, codename in (
                Permission.objects.filter(
                    roles__in=user_obj.active_roles
                ).values_list("content_type__app_label", "codename")
            )
        }
        setattr(user_obj, "_erp_perm_cache", permissions)
        return permissions

    def get_all_permissions(self, user_obj, obj=None):
        if not user_obj.is_active:
            return set()
        return self.get_user_permissions(user_obj, obj=obj)

    def has_perm(self, user_obj, perm, obj=None):
        if not user_obj.is_active:
            return False
        if user_obj.is_superuser or user_obj.is_account_owner:
            return True
        return perm in self.get_all_permissions(user_obj, obj=obj)

    def has_module_perms(self, user_obj, app_label):
        if not user_obj.is_active:
            return False
        if user_obj.is_superuser or user_obj.is_account_owner:
            return True
        return any(perm.startswith(f"{app_label}.") for perm in self.get_all_permissions(user_obj))