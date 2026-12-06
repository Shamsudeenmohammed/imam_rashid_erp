from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponseRedirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, FormView, UpdateView

from audit.utils import record_audit
from core.documents import LineDocumentCreateMixin, LineDocumentUpdateMixin
from core.mixins import PermRequiredMixin
from core.views import ERPContextMixin, ERPListView
from organizations.access import user_branches
from organizations.models import Organization

from .forms import (
    PaymentForm,
    QuotationForm,
    QuotationLineFormSet,
    SalesOrderForm,
    SalesOrderLineFormSet,
)
from .models import INVOICE_STATUS, Invoice, Quotation, SalesOrder
from .services import (
    cancel_order,
    confirm_order,
    create_invoice_from_order,
    create_order_from_quotation,
    record_payment,
)

__all__ = [
    "QuotationListView",
    "QuotationCreateView",
    "QuotationUpdateView",
    "QuotationDetailView",
    "QuotationStatusView",
    "QuotationToOrderView",
    "SalesOrderListView",
    "SalesOrderCreateView",
    "SalesOrderDetailView",
    "SalesOrderStatusView",
    "InvoiceListView",
    "InvoiceDetailView",
    "InvoicePaymentView",
]


def scoped_queryset_for(user, model):
    qs = model._default_manager.all()
    if hasattr(model, "branch"):
        qs = qs.filter(branch__in=user_branches(user))
    return qs


def get_scoped(request, model, pk):
    obj = scoped_queryset_for(request.user, model).filter(pk=pk).first()
    if obj is None:
        raise Http404
    return obj


def transition_document(obj, new_status, request):
    previous = obj.status
    obj.status = new_status
    obj.save(update_fields=["status", "updated_at"])
    record_audit(
        "transition",
        model=f"{obj._meta.app_label}.{obj._meta.model_name}",
        object_id=obj.pk,
        object_repr=str(obj),
        previous={"status": previous},
        new={"status": new_status},
        organization=getattr(obj, "organization", None),
        branch=getattr(obj, "branch", None),
        message=f"{obj} moved to {new_status.replace('_', ' ').title()}.",
    )


class DocumentMixin:
    """Shared plumbing for sales documents: branch scoping, numbering + org
    assignment, permissions and success-redirects."""

    model = None
    form_class = None
    formset_class = None
    prefix = ""
    form_has_request = True
    permission_required = ""
    success_url_name = ""
    audit_model = ""
    audit_message = ""
    section = ""
    template_name = "erp/document_form.html"

    def get_queryset(self):
        return scoped_queryset_for(self.request.user, self.model)

    def prep_instance(self, form):
        org = Organization.objects.filter(is_active=True).first()
        if org is None:
            raise ValidationError("Create an organization before creating documents.")
        from core.services import next_document_number

        form.instance.organization = org
        if not form.instance.number:
            form.instance.number = next_document_number(self.prefix, self.model)

    def get_success_url(self):
        if getattr(self, "object", None) is not None:
            return reverse(self.success_url_name, args=[self.object.pk])
        return reverse(self.success_url_name)


class QuotationCreateView(
    DocumentMixin, LineDocumentCreateMixin, ERPContextMixin, PermRequiredMixin, CreateView
):
    model = Quotation
    form_class = QuotationForm
    formset_class = QuotationLineFormSet
    prefix = "QT"
    permission_required = "sales.add_quotation"
    section = "sales"
    audit_model = "sales.Quotation"
    success_url_name = "sales:quotation_detail"
    page_title = "New quotation"
    audit_message = "Quotation created."


class QuotationUpdateView(
    DocumentMixin, LineDocumentUpdateMixin, ERPContextMixin, PermRequiredMixin, UpdateView
):
    model = Quotation
    form_class = QuotationForm
    formset_class = QuotationLineFormSet
    prefix = "QT"
    permission_required = "sales.change_quotation"
    section = "sales"
    audit_model = "sales.Quotation"
    success_url_name = "sales:quotation_detail"
    page_title = "Edit quotation"
    audit_message = "Quotation updated."


class QuotationDetailView(ERPContextMixin, PermRequiredMixin, View):
    permission_required = "sales.view_quotation"
    section = "sales"

    def get(self, request, pk):
        quotation = get_scoped(request, Quotation, pk)
        return self.render(request, quotation)

    def render(self, request, quotation):
        from django.shortcuts import render

        return render(
            request,
            "sales/quotation_detail.html",
            {
                "quotation": quotation,
                "lines": quotation.lines.select_related("product").all(),
                "total": quotation.total,
                "section": self.section,
                "orders": quotation.orders.all(),
            },
        )


class QuotationListView(ERPListView):
    model = Quotation
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "sales.view_quotation"
    section = "sales"
    search_fields = ("number", "partner__name")
    select_related_fields = ("partner", "branch")
    add_url_name = "sales:quotation_create"
    columns = [
        {"label": "Number", "key": "number"},
        {"label": "Customer", "key": "partner.name"},
        {"label": "Branch", "key": "branch.name"},
        {"label": "Date", "key": "date"},
        {"label": "Status", "key": "status_label", "badge": True},
        {"label": "Total", "key": "total", "money": True},
    ]


class QuotationStatusView(PermRequiredMixin, View):
    permission_required = "sales.change_quotation"

    def post(self, request, pk, action):
        quotation = get_scoped(request, Quotation, pk)
        allowed = {
            "send": "SENT",
            "expire": "EXPIRED",
            "cancel": "CANCELLED",
        }
        if action not in allowed:
            messages.error(request, "Unknown action.")
        elif quotation.status in ("SENT", "ACCEPTED") and action == "send":
            messages.error(request, "This quotation has already been sent.")
        else:
            transition_document(quotation, allowed[action], request)
            messages.success(request, f"{quotation} marked as {allowed[action].title()}.")
        next_url = request.POST.get("next") or reverse("sales:quotation_detail", args=[quotation.pk])
        return HttpResponseRedirect(next_url)


class QuotationToOrderView(PermRequiredMixin, View):
    permission_required = "sales.add_salesorder"

    def post(self, request, pk):
        quotation = get_scoped(request, Quotation, pk)
        try:
            order, invoice = create_order_from_quotation(quotation, user=request.user)
            messages.success(
                request,
                f"Order {order.number} created from {quotation.number}; invoice {invoice.number} issued.",
            )
            return HttpResponseRedirect(reverse("sales:order_detail", args=[order.pk]))
        except ValidationError as exc:
            messages.error(request, exc.message if hasattr(exc, "message") else str(exc))
            return HttpResponseRedirect(reverse("sales:quotation_detail", args=[quotation.pk]))


class SalesOrderListView(ERPListView):
    model = SalesOrder
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "sales.view_salesorder"
    section = "sales"
    search_fields = ("number", "partner__name")
    select_related_fields = ("partner", "branch")
    add_url_name = "sales:order_create"
    columns = [
        {"label": "Number", "key": "number"},
        {"label": "Customer", "key": "partner.name"},
        {"label": "Branch", "key": "branch.name"},
        {"label": "Date", "key": "date"},
        {"label": "Status", "key": "status_label", "badge": True},
        {"label": "Total", "key": "total", "money": True},
    ]


class SalesOrderCreateView(
    DocumentMixin, LineDocumentCreateMixin, ERPContextMixin, PermRequiredMixin, CreateView
):
    model = SalesOrder
    form_class = SalesOrderForm
    formset_class = SalesOrderLineFormSet
    prefix = "SO"
    permission_required = "sales.add_salesorder"
    section = "sales"
    audit_model = "sales.SalesOrder"
    success_url_name = "sales:order_detail"
    page_title = "New sales order"
    audit_message = "Sales order created."


class SalesOrderDetailView(ERPContextMixin, PermRequiredMixin, View):
    permission_required = "sales.view_salesorder"
    section = "sales"

    def get(self, request, pk):
        order = get_scoped(request, SalesOrder, pk)
        return self.render(request, order)

    def render(self, request, order):
        from django.shortcuts import render

        return render(
            request,
            "sales/order_detail.html",
            {
                "order": order,
                "lines": order.lines.select_related("product").all(),
                "total": order.total,
                "invoices": order.invoices.select_related("partner").all(),
                "print_jobs": order.print_jobs.all(),
                "section": self.section,
            },
        )


class SalesOrderStatusView(PermRequiredMixin, View):
    permission_required = "sales.change_salesorder"

    def post(self, request, pk, action):
        order = get_scoped(request, SalesOrder, pk)
        redirect_to = reverse("sales:order_detail", args=[order.pk])
        try:
            if action == "confirm":
                confirm_order(order, user=request.user)
                invoice = create_invoice_from_order(order, user=request.user)
                messages.success(
                    request,
                    f"Order {order.number} confirmed; invoice {invoice.number} issued.",
                )
            elif action == "cancel":
                cancel_order(order, user=request.user)
                messages.success(request, f"Order {order.number} cancelled; stock returned.")
            elif action == "complete":
                if order.status != "CONFIRMED":
                    raise ValidationError("Only confirmed orders can be completed.")
                transition_document(order, "COMPLETED", request)
                messages.success(request, f"Order {order.number} completed.")
            else:
                messages.error(request, "Unknown action.")
        except ValidationError as exc:
            messages.error(request, exc.message if hasattr(exc, "message") else str(exc))
        return HttpResponseRedirect(redirect_to)


class InvoiceListView(ERPListView):
    model = Invoice
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "sales.view_invoice"
    section = "sales"
    search_fields = ("number", "partner__name")
    select_related_fields = ("partner", "branch")
    columns = [
        {"label": "Number", "key": "number"},
        {"label": "Customer", "key": "partner.name"},
        {"label": "Date", "key": "date"},
        {"label": "Status", "key": "status_label", "badge": True},
        {"label": "Total", "key": "total", "money": True},
        {"label": "Paid", "key": "paid_amount", "money": True},
        {"label": "Outstanding", "key": "outstanding", "money": True},
    ]

    def get_queryset(self):
        qs = super().get_queryset()
        status = self.request.GET.get("status", "").strip()
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["invoice_statuses"] = INVOICE_STATUS
        context["f_status"] = self.request.GET.get("status", "")
        return context


class InvoiceDetailView(ERPContextMixin, PermRequiredMixin, View):
    permission_required = "sales.view_invoice"
    section = "sales"

    def get(self, request, pk):
        invoice = get_scoped(request, Invoice, pk)
        from django.shortcuts import render

        return render(
            request,
            "sales/invoice_detail.html",
            {
                "invoice": invoice,
                "lines": invoice.lines.select_related("product").all(),
                "payments": invoice.payments.select_related("received_by").all(),
                "section": self.section,
            },
        )


class InvoicePaymentView(ERPContextMixin, PermRequiredMixin, FormView):
    template_name = "sales/invoice_payment.html"
    form_class = PaymentForm
    permission_required = "sales.add_payment"
    section = "sales"
    page_title = "Record payment"

    def get_invoice(self):
        return get_scoped(self.request, Invoice, self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["invoice"] = self.get_invoice()
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        kwargs["invoice"] = self.get_invoice()
        return kwargs

    def form_valid(self, form):
        invoice = self.get_invoice()
        data = form.cleaned_data
        try:
            payment = record_payment(
                invoice=invoice,
                amount=data["amount"],
                method=data["method"],
                date=data["date"],
                reference=data["reference"],
                note=data["note"],
                user=self.request.user,
            )
            messages.success(
                self.request, f"Payment {payment.number} of {payment.amount:,.2f} recorded."
            )
            return HttpResponseRedirect(reverse("sales:invoice_detail", args=[invoice.pk]))
        except ValidationError as exc:
            form.add_error(None, exc.message if hasattr(exc, "message") else str(exc))
            return self.form_invalid(form)