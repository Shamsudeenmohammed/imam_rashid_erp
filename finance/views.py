from django.contrib import messages
from django.db import transaction
from django.http import HttpResponseRedirect
from django.urls import reverse

from audit.utils import model_snapshot, record_audit
from core.mixins import PermRequiredMixin
from core.views import ERPContextMixin, ERPListView, ERPCreateView, ERPUpdateView
from organizations.access import user_branches

from .forms import ExpenseForm
from .models import EXPENSE_CATEGORY, Expense

__all__ = [
    "ExpenseListView",
    "ExpenseCreateView",
    "ExpenseUpdateView",
]


class ExpenseListView(ERPListView):
    model = Expense
    template_name = "erp/list.html"
    paginate_by = 25
    permission_required = "finance.view_expense"
    section = "finance"
    branch_field = "branch"
    search_fields = ("paid_to", "receipt_ref", "notes")
    select_related_fields = ("branch", "recorded_by")
    columns = [
        {"label": "Date", "key": "date"},
        {"label": "Category", "key": "category"},
        {"label": "Amount", "key": "amount", "money": True},
        {"label": "Paid to", "key": "paid_to"},
        {"label": "Receipt", "key": "receipt_ref"},
        {"label": "Recorded by", "key": "recorded_by.username"},
    ]
    add_url_name = "finance:expense_create"

    def get_queryset(self):
        qs = super().get_queryset()
        category = self.request.GET.get("category", "").strip()
        if category:
            qs = qs.filter(category=category)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["expense_categories"] = EXPENSE_CATEGORY
        context["f_category"] = self.request.GET.get("category", "")
        return context


class ExpenseCreateView(ERPCreateView):
    model = Expense
    template_name = "erp/form.html"
    form_class = ExpenseForm
    form_has_request = True
    permission_required = "finance.add_expense"
    section = "finance"
    branch_field = "branch"
    audit_model = "finance.Expense"
    success_url_name = "finance:expense_list"
    page_title = "Record expense"
    audit_message = "Expense recorded."

    def form_valid(self, form):
        with transaction.atomic():
            obj = form.save(commit=False)
            obj.recorded_by = self.request.user
            obj.save()
            self.object = obj
            record_audit(
                "create",
                model="finance.Expense",
                object_id=obj.pk,
                object_repr=str(obj),
                new=model_snapshot(obj),
                organization=obj.branch.organization,
                branch=obj.branch,
                message=f"Expense of {obj.amount} recorded.",
            )
        messages.success(self.request, f"Expense of {obj.amount} recorded.")
        return HttpResponseRedirect(self.get_success_url())


class ExpenseUpdateView(ERPUpdateView):
    model = Expense
    template_name = "erp/form.html"
    form_class = ExpenseForm
    form_has_request = True
    permission_required = "finance.change_expense"
    section = "finance"
    branch_field = "branch"
    audit_model = "finance.Expense"
    success_url_name = "finance:expense_list"
    page_title = "Edit expense"
    audit_message = "Expense updated."
