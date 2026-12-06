from django import forms

from core.forms import BootstrapFormMixin

from .models import Branch, BranchAccess, Organization

__all__ = ["OrganizationForm", "BranchForm", "BranchAccessForm"]


class OrganizationForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Organization
        fields = [
            "name",
            "registration_number",
            "phone",
            "email",
            "address",
            "logo",
            "currency",
            "tax_number",
            "default_tax_rate",
            "is_active",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()


class BranchForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Branch
        fields = ["organization", "name", "code", "address", "phone", "manager", "is_active"]

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        if self.request and self.request.user.is_superuser:
            return
        if "organization" in self.fields:
            self.fields["organization"].queryset = Organization.objects.filter(is_active=True)

    def clean_manager(self):
        manager = self.cleaned_data.get("manager")
        if manager is None:
            return manager
        if manager.is_superuser or manager.is_account_owner:
            return manager
        organization = self.cleaned_data.get("organization") or getattr(
            self.instance, "organization", None
        )
        if (
            organization is not None
            and manager.organization_id is not None
            and manager.organization_id != organization.pk
        ):
            raise forms.ValidationError("The manager must belong to this organization.")
        return manager


class BranchAccessForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = BranchAccess
        fields = ["user", "branch", "roles", "is_primary", "is_active"]

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        self.fields["roles"].queryset = self.fields["roles"].queryset.filter(is_active=True)
        instance = self.instance
        if instance is not None and instance.pk is not None:
            self.fields["user"].disabled = True
            self.fields["branch"].disabled = True
        elif self.request and self.request.user.is_authenticated:
            # Least privilege: a user can only grant access to branches they
            # themselves may operate in. Server-side, mirrored by the view.
            from .access import user_branches

            self.fields["branch"].queryset = user_branches(self.request.user)