from django import forms

from core.forms import BootstrapFormMixin

from .models import Partner

__all__ = ["PartnerForm"]


class PartnerForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Partner
        fields = [
            "kind",
            "name",
            "code",
            "branch",
            "contact_person",
            "phone",
            "email",
            "address",
            "tax_id",
            "credit_limit",
            "notes",
            "is_active",
        ]
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)
        self.apply_bootstrap_classes()
        if self.request and self.request.user.is_authenticated:
            from organizations.access import user_branches

            branches = user_branches(self.request.user)
            self.fields["branch"].queryset = branches

    def clean_credit_limit(self):
        value = self.cleaned_data.get("credit_limit") or 0
        if value < 0:
            raise forms.ValidationError("Credit limit cannot be negative.")
        return value