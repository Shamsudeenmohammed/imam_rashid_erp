from django import forms

from core.forms import BranchScopedFormMixin

from .models import MaintenanceRecord, Machine

__all__ = ["MachineForm", "MaintenanceRecordForm"]


class MachineForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = Machine
        fields = [
            "branch",
            "name",
            "code",
            "model",
            "machine_type",
            "status",
            "purchase_date",
            "notes",
            "is_active",
        ]
        widgets = {"purchase_date": forms.DateInput(attrs={"type": "date"})}


class MaintenanceRecordForm(BranchScopedFormMixin, forms.ModelForm):
    class Meta:
        model = MaintenanceRecord
        fields = ["machine", "date", "type", "description", "cost", "note"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }
    branch_fields = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["machine"].queryset = Machine.objects.filter(
            is_active=True
        ).order_by("name")
