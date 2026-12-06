from django import forms
from django.forms import inlineformset_factory

from core.forms import BranchScopedFormMixin

from .models import Payment, Quotation, QuotationLine, SalesOrder, SalesOrderLine

__all__ = [
    "QuotationForm",
    "QuotationLineForm",
    "QuotationLineFormSet",
    "SalesOrderForm",
    "SalesOrderLineForm",
    "SalesOrderLineFormSet",
    "PaymentForm",
]


class QuotationForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = Quotation
        fields = ["partner", "branch", "date", "valid_until", "notes"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "valid_until": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["partner"].queryset = self.fields["partner"].queryset.filter(
            is_active=True
        ).order_by("name")


class QuotationLineForm(forms.ModelForm):
    class Meta:
        model = QuotationLine
        fields = ["product", "description", "quantity", "unit_price"]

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
        self.fields["unit_price"].widget.attrs.setdefault("placeholder", "0.00")
        self.fields["quantity"].widget.attrs.setdefault("placeholder", "1")

    def clean(self):
        cleaned = super().clean()
        product = cleaned.get("product")
        if product is not None:
            # Auto-suggest a description and price from the master data when
            # the line leaves them blank.
            description = cleaned.get("description")
            if not description:
                cleaned["description"] = product.name
            unit_price = cleaned.get("unit_price")
            if unit_price in (None, "", 0):
                cleaned["unit_price"] = product.selling_price
        return cleaned


QuotationLineFormSet = inlineformset_factory(
    Quotation,
    QuotationLine,
    form=QuotationLineForm,
    extra=2,
    can_delete=True,
)


class SalesOrderForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = SalesOrder
        fields = ["quotation", "partner", "branch", "date", "notes"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["partner"].queryset = self.fields["partner"].queryset.filter(
            is_active=True, kind__in=["CUSTOMER", "BOTH"]
        ).order_by("name")
        self.fields["quotation"].queryset = Quotation.objects.filter(
            status__in=["SENT", "ACCEPTED"]
        ).order_by("-date")


class SalesOrderLineForm(forms.ModelForm):
    class Meta:
        model = SalesOrderLine
        fields = ["product", "description", "quantity", "unit_price"]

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
            if cleaned.get("unit_price") in (None, "", 0):
                cleaned["unit_price"] = product.selling_price
        return cleaned


SalesOrderLineFormSet = inlineformset_factory(
    SalesOrder,
    SalesOrderLine,
    form=SalesOrderLineForm,
    extra=2,
    can_delete=True,
)


class PaymentForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["date", "amount", "method", "reference", "note"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"})}

    branch_fields = ("__none__",)

    def __init__(self, *args, **kwargs):
        self.invoice = kwargs.pop("invoice", None)
        super().__init__(*args, **kwargs)
        self.fields["amount"].widget.attrs.setdefault("placeholder", "0.00")
        if self.invoice is not None:
            self.fields["amount"].help_text = (
                f"Outstanding balance: {self.invoice.outstanding:,.2f}"
            )