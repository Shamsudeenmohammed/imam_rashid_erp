from django import forms
from django.forms import inlineformset_factory

from core.forms import BranchScopedFormMixin

from .models import PrintJob, ProductionMaterial

__all__ = [
    "PrintJobForm",
    "ProductionMaterialForm",
    "ProductionMaterialFormSet",
]


class PrintJobForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = PrintJob
        fields = [
            "customer",
            "product",
            "branch",
            "quantity",
            "specifications",
            "assigned_machine",
            "estimated_cost",
            "notes",
        ]
        widgets = {"specifications": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from partners.models import Partner
        from machines.models import Machine

        self.fields["customer"].queryset = Partner.objects.filter(
            is_active=True, kind__in=["CUSTOMER", "BOTH"]
        ).order_by("name")
        self.fields["assigned_machine"].queryset = Machine.objects.filter(
            is_active=True, status__in=["AVAILABLE", "RUNNING"]
        ).order_by("name")
        from catalog.models import Product

        self.fields["product"].queryset = Product.objects.filter(
            is_active=True
        ).order_by("name")


class ProductionMaterialForm(forms.ModelForm):
    class Meta:
        model = ProductionMaterial
        fields = ["product", "quantity", "note"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select form-select-sm")
            elif isinstance(field.widget, (forms.TextInput, forms.NumberInput)):
                field.widget.attrs.setdefault("class", "form-control form-control-sm")
        from catalog.models import Product

        self.fields["product"].queryset = Product.objects.filter(
            is_active=True
        ).order_by("name")


ProductionMaterialFormSet = inlineformset_factory(
    PrintJob, ProductionMaterial,
    form=ProductionMaterialForm, extra=2, can_delete=True,
)
