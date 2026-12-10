from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import ActiveModel, BaseModel, ProtectedDeleteMixin

__all__ = ["Organization", "Branch", "BranchAccess"]


class Organization(ProtectedDeleteMixin, BaseModel, ActiveModel):
    """The legal/business entity   e.g. YADA TECH X SMT.

    One organization owns all branches, warehouses, employees and documents.
    The architecture keeps it a normal (non row-sharded) table so the business
    can grow without a redesign; access control happens at the branch level.

    The organization is never deleted   it is deactivated. Every record in the
    ERP hangs off it, so hard deletion would destroy the whole history.
    """

    class Meta:
        ordering = ("name",)
        verbose_name = "organization"
        verbose_name_plural = "organizations"
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    default_tax_rate__gte=Decimal("0"),
                    default_tax_rate__lte=Decimal("100"),
                ),
                name="org_default_tax_rate_range",
            ),
        ]

    delete_guard_message = (
        "The organization cannot be deleted   deactivate it instead."
    )

    name = models.CharField(max_length=200)
    registration_number = models.CharField(
        "registration / TIN number", max_length=100, blank=True
    )
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    logo = models.ImageField(upload_to="organizations/logos/", blank=True)
    currency = models.CharField(
        max_length=3,
        default="GHS",
        help_text="ISO 4217 currency code for all monetary values.",
    )
    tax_number = models.CharField(max_length=50, blank=True)
    default_tax_rate = models.DecimalField(
        "default tax rate (%)",
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    def __str__(self):
        return self.name


class Branch(ProtectedDeleteMixin, BaseModel, ActiveModel):
    """A physical location / printing press within the organization.

    Branches are deactivated, never deleted: operational history, inventory and
    audit entries all belong to a branch.
    """

    class Meta:
        ordering = ("name",)
        verbose_name = "branch"
        verbose_name_plural = "branches"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "code"), name="uniq_org_branch_code"
            )
        ]

    delete_guard_message = (
        "Branches cannot be deleted   deactivate them instead."
    )

    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="branches",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=20, help_text="Short unique code, e.g. NOR-01.")
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_branches",
        verbose_name="branch manager",
    )

    def __str__(self):
        return f"{self.name} ({self.code})"


class BranchAccess(BaseModel):
    """Grants a user access to a branch together with their roles there."""

    class Meta:
        verbose_name = "branch access"
        verbose_name_plural = "branch accesses"
        constraints = [
            models.UniqueConstraint(
                fields=("user", "branch"), name="uniq_user_branch_access"
            ),
            models.UniqueConstraint(
                fields=("user",),
                condition=Q(is_primary=True),
                name="uniq_user_primary_branch",
                violation_error_message="A user can only have one primary branch.",
            ),
        ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="branch_accesses",
    )
    branch = models.ForeignKey(
        Branch,
        on_delete=models.CASCADE,
        related_name="accesses",
    )
    roles = models.ManyToManyField(
        "accounts.Role",
        blank=True,
        related_name="branch_accesses",
        verbose_name="roles at this branch",
    )
    is_primary = models.BooleanField(
        default=False,
        help_text="The user's default branch, used by dashboards and reports.",
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user} @ {self.branch}"