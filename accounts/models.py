from django.contrib.auth.models import AbstractUser, Permission
from django.db import models
from django.db.models.deletion import ProtectedError

from core.models import BaseModel, ProtectedDeleteMixin

__all__ = ["User", "Role"]


class User(BaseModel, AbstractUser):
    """Custom user for the ERP.

    Extends Django's AbstractUser so that ``createsuperuser`` and the admin
    keep working, while adding ERP-specific contact and organization info.
    """

    class AccountType(models.TextChoices):
        STAFF = "STAFF", "Staff"
        CUSTOMER = "CUSTOMER", "Customer"

    account_type = models.CharField(
        max_length=10,
        choices=AccountType.choices,
        default=AccountType.STAFF,
        help_text=(
            "Customers can order from the storefront and see their own "
            "orders. Staff accounts are for running the business."
        ),
    )
    phone = models.CharField("phone number", max_length=30, blank=True)
    job_title = models.CharField(max_length=150, blank=True)
    default_address = models.TextField(
        "default delivery address",
        blank=True,
        help_text="Used to prefill checkout. Never required.",
    )
    default_city = models.CharField(max_length=100, blank=True)
    marketing_opt_in = models.BooleanField(
        default=False,
        help_text="Customer agreed to receive occasional useful updates.",
    )
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
        verbose_name="organization",
    )
    is_account_owner = models.BooleanField(
        default=False,
        help_text="Marks the business owner. The owner may operate anywhere in the system.",
    )

    class Meta(AbstractUser.Meta):
        ordering = ("username",)
        verbose_name = "user"
        verbose_name_plural = "users"

    def __str__(self):
        return self.get_username()

    def delete(self, *args, **kwargs):
        """Users with activity history are deactivated, never deleted.

        Deleting a user would cascade away their branch accesses and null out
        audit entries, destroying the historical record. Users who have never
        acted in the system (no logins logged, no branch access, not the
        account owner) may still be cleaned up.
        """
        if self.is_account_owner:
            raise ProtectedError(
                "The account owner cannot be deleted. Deactivate the account instead.",
                [self],
            )
        if self.audit_logs.exists() or self.branch_accesses.exists():
            raise ProtectedError(
                "This user has activity history and cannot be deleted. Deactivate the account instead.",
                [self],
            )
        return super().delete(*args, **kwargs)

    @property
    def display_name(self):
        full = self.get_full_name()
        return full or self.get_username()

    @property
    def is_customer(self):
        """True for shopper accounts rather than business staff."""
        return self.account_type == self.AccountType.CUSTOMER

    @property
    def active_roles(self):
        """Roles granted through active branch accesses.

        A role only counts while the user is active, the access is active and
        the member's branch is active.
        """
        return (
            Role.objects.filter(
                branch_accesses__user=self,
                branch_accesses__is_active=True,
                branch_accesses__branch__is_active=True,
                is_active=True,
            )
            .distinct()
            .order_by("name")
        )

    @property
    def primary_branch(self):
        return self.branch_accesses.filter(
            is_active=True, branch__is_active=True, is_primary=True
        ).select_related("branch").first()

    def accessible_branches(self):
        from organizations.models import Branch

        if self.is_superuser:
            return Branch.objects.filter(is_active=True)
        return Branch.objects.filter(
            accesses__user=self, accesses__is_active=True, is_active=True
        ).distinct()

    def can_access_branch(self, branch):
        if self.is_superuser:
            return True
        return self.branch_accesses.filter(
            branch=branch, is_active=True, branch__is_active=True
        ).exists()


class Role(ProtectedDeleteMixin, BaseModel):
    """A named collection of Django permissions.

    Roles are assigned to a user per-branch through
    ``organizations.BranchAccess``. Permissions are enforced in views, URLs
    and APIs   never by hiding buttons alone.
    """

    class Meta:
        ordering = ("name",)
        verbose_name = "role"
        verbose_name_plural = "roles"
        permissions = [
            ("can_manage_organization", "Can manage organization settings"),
            ("can_manage_branches", "Can manage branches"),
            ("can_manage_users", "Can manage users and their access"),
            ("can_manage_roles", "Can manage roles and permissions"),
        ]

    delete_guard_message = (
        "Roles cannot be deleted   branch accesses depend on them. Deactivate the role instead."
    )

    name = models.CharField(max_length=100)
    code = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    permissions = models.ManyToManyField(
        Permission,
        blank=True,
        related_name="roles",
        verbose_name="permissions",
    )
    is_system = models.BooleanField(
        default=False,
        help_text="System roles are seeded by the ERP and cannot be deleted.",
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    @property
    def permission_count(self):
        return self.permissions.count()