from django import forms

from core.forms import BootstrapFormMixin

from .models import Category, Product

__all__ = ["CategoryForm", "ProductForm"]


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "description", "image", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()


class ProductForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "category",
            "kind",
            "name",
            "code",
            "description",
            "image",
            "unit",
            "cost_price",
            "selling_price",
            "compare_at_price",
            "reorder_level",
            "badge",
            "notes",
            "is_featured",
            "show_in_store",
            "is_active",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        self.fields["category"].queryset = Category.objects.filter(is_active=True)

    def clean_reorder_level(self):
        value = self.cleaned_data.get("reorder_level") or 0
        if value < 0:
            raise forms.ValidationError("Reorder level cannot be negative.")
        return value

    def clean(self):
        cleaned = super().clean()
        selling = cleaned.get("selling_price")
        compare = cleaned.get("compare_at_price")
        if compare is not None and selling is not None and compare < selling:
            self.add_error(
                "compare_at_price",
                "The compare-at price should be higher than the selling price.",
            )
        return cleaned