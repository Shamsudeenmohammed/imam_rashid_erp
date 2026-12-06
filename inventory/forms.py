from django import forms
from django.core.exceptions import ValidationError

from core.forms import BootstrapFormMixin

from .models import Warehouse

__all__ = ["WarehouseForm", "AdjustmentForm", "TransferForm"]


class BranchScopedFormMixin:
    """Scopes branch/machine/category style fields to the acting user's access."""

    branch_fields = ("branch",)

    def scope_branches(self):
        from organizations.access import user_branches

        branches = user_branches(self.request.user)
        for name in self.branch_fields:
            if name in self.fields:
                self.fields[name].queryset = branches


class WarehouseForm(BootstrapFormMixin, BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = Warehouse
        fields = ["branch", "name", "code", "is_default"]

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        if self.request:
            self.scope_branches()


class AdjustmentForm(BootstrapFormMixin, forms.Form):
    """Manual stock adjustment / opening balance entry."""

    product = forms.ModelChoiceField(queryset=None, label="Product")
    warehouse = forms.ModelChoiceField(queryset=None, label="Warehouse")
    movement_type = forms.ChoiceField(
        choices=[
            ("OPENING_BALANCE", "Opening balance"),
            ("ADJUSTMENT_IN", "Stock increase (adjustment in)"),
            ("ADJUSTMENT_OUT", "Stock decrease (adjustment out)"),
            ("WASTE", "Waste / scrap"),
            ("DAMAGE", "Damage"),
        ],
        label="Adjustment type",
    )
    quantity = forms.DecimalField(max_digits=14, decimal_places=3)
    note = forms.CharField(
        max_length=200, required=False, label="Reason / reference"
    )

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        if self.request:
            from catalog.models import Product
            from organizations.access import user_branches

            branches = user_branches(self.request.user)
            self.fields["product"].queryset = Product.objects.filter(
                is_active=True
            ).order_by("name")
            self.fields["warehouse"].queryset = Warehouse.objects.filter(
                branch__in=branches, is_active=True
            ).order_by("branch__name", "name")

    def clean_quantity(self):
        quantity = self.cleaned_data.get("quantity")
        if quantity is not None and quantity <= 0:
            raise ValidationError("Quantity must be positive.")
        return quantity


class TransferForm(BootstrapFormMixin, forms.Form):
    """Move stock between two warehouses in one atomic transfer."""

    product = forms.ModelChoiceField(queryset=None, label="Product")
    from_warehouse = forms.ModelChoiceField(
        queryset=None, label="From warehouse"
    )
    to_warehouse = forms.ModelChoiceField(
        queryset=None, label="To warehouse"
    )
    quantity = forms.DecimalField(max_digits=14, decimal_places=3)
    note = forms.CharField(max_length=200, required=False)

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        if self.request:
            from catalog.models import Product
            from organizations.access import user_branches

            branches = user_branches(self.request.user)
            self.fields["product"].queryset = Product.objects.filter(
                is_active=True
            ).order_by("name")
            warehouses = Warehouse.objects.filter(
                branch__in=branches, is_active=True
            ).order_by("branch__name", "name")
            self.fields["from_warehouse"].queryset = warehouses
            self.fields["to_warehouse"].queryset = warehouses

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("from_warehouse") == cleaned.get("to_warehouse"):
            raise ValidationError("From and to warehouses must differ.")
        quantity = cleaned.get("quantity")
        if quantity is not None and quantity <= 0:
            raise ValidationError("Quantity must be positive.")
        return cleaned