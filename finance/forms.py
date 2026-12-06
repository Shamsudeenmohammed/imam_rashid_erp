from django import forms

from core.forms import BranchScopedFormMixin

from .models import Expense

__all__ = ["ExpenseForm"]


class ExpenseForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["branch", "date", "category", "amount", "paid_to", "receipt_ref", "notes"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)

    def clean_amount(self):
        amount = self.cleaned_data.get("amount")
        if amount is not None and amount <= 0:
            raise forms.ValidationError("Amount must be positive.")
        return amount
