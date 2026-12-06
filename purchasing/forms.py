from django import forms
from django.forms import inlineformset_factory

from core.forms import BranchScopedFormMixin

from .models import GoodsReceipt, GoodsReceiptLine, PurchaseOrder, PurchaseOrderLine

__all__ = [
    "PurchaseOrderForm",
    "PurchaseOrderLineForm",
    "PurchaseOrderLineFormSet",
    "GoodsReceiptForm",
    "GoodsReceiptLineForm",
    "GoodsReceiptLineFormSet",
]


class PurchaseOrderForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = PurchaseOrder
        fields = ["supplier", "branch", "date", "notes"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["supplier"].queryset = self.fields["supplier"].queryset.filter(
            is_active=True, kind__in=["SUPPLIER", "BOTH"]
        ).order_by("name")


class PurchaseOrderLineForm(forms.ModelForm):
    class Meta:
        model = PurchaseOrderLine
        fields = ["product", "description", "quantity", "unit_cost"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select form-select-sm")
            elif isinstance(field.widget, (forms.TextInput, forms.NumberInput)):
                field.widget.attrs.setdefault("class", "form-control form-control-sm")
        self.fields["product"].queryset = self.fields["product"].queryset.filter(
            is_active=True
        ).order_by("name")

    def clean(self):
        cleaned = super().clean()
        product = cleaned.get("product")
        if product is not None:
            if not cleaned.get("description"):
                cleaned["description"] = product.name
            if cleaned.get("unit_cost") in (None, "", 0):
                cleaned["unit_cost"] = product.cost_price
        return cleaned


PurchaseOrderLineFormSet = inlineformset_factory(
    PurchaseOrder, PurchaseOrderLine,
    form=PurchaseOrderLineForm, extra=2, can_delete=True,
)


class GoodsReceiptForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = GoodsReceipt
        fields = ["purchase_order", "branch", "received_at", "note"]
        widgets = {"received_at": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["purchase_order"].queryset = PurchaseOrder.objects.filter(
            status__in=["CONFIRMED", "PARTIALLY_RECEIVED"]
        ).order_by("-date")


class GoodsReceiptLineForm(forms.ModelForm):
    class Meta:
        model = GoodsReceiptLine
        fields = ["product", "quantity_received", "unit_cost"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select form-select-sm")
            elif isinstance(field.widget, (forms.TextInput, forms.NumberInput)):
                field.widget.attrs.setdefault("class", "form-control form-control-sm")
        self.fields["product"].queryset = self.fields["product"].queryset.filter(
            is_active=True
        ).order_by("name")


GoodsReceiptLineFormSet = inlineformset_factory(
    GoodsReceipt, GoodsReceiptLine,
    form=GoodsReceiptLineForm, extra=2, can_delete=True,
)
