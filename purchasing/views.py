from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponseRedirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, UpdateView

from audit.utils import record_audit
from core.documents import LineDocumentCreateMixin, LineDocumentUpdateMixin
from core.mixins import PermRequiredMixin
from core.views import ERPContextMixin, ERPListView
from organizations.access import user_branches
from organizations.models import Organization

from .forms import (
    GoodsReceiptForm,
    GoodsReceiptLineFormSet,
    PurchaseOrderForm,
    PurchaseOrderLineFormSet,
)
from .models import GoodsReceipt, PurchaseOrder
from .services import cancel_receipt, confirm_receipt

__all__ = [
    "PurchaseOrderListView",
    "PurchaseOrderCreateView",
    "PurchaseOrderUpdateView",
    "PurchaseOrderDetailView",
    "PurchaseOrderStatusView",
    "GoodsReceiptListView",
    "GoodsReceiptCreateView",
    "GoodsReceiptDetailView",
    "GoodsReceiptStatusView",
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


class DocumentMixin:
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


class PurchaseOrderCreateView(
    DocumentMixin, LineDocumentCreateMixin, ERPContextMixin, PermRequiredMixin, CreateView
):
    model = PurchaseOrder
    form_class = PurchaseOrderForm
    formset_class = PurchaseOrderLineFormSet
    prefix = "PO"
    permission_required = "purchasing.add_purchaseorder"
    section = "purchasing"
    audit_model = "purchasing.PurchaseOrder"
    success_url_name = "purchasing:po_detail"
    page_title = "New purchase order"
    audit_message = "Purchase order created."


class PurchaseOrderUpdateView(
    DocumentMixin, LineDocumentUpdateMixin, ERPContextMixin, PermRequiredMixin, UpdateView
):
    model = PurchaseOrder
    form_class = PurchaseOrderForm
    formset_class = PurchaseOrderLineFormSet
    prefix = "PO"
    permission_required = "purchasing.change_purchaseorder"
    section = "purchasing"
    audit_model = "purchasing.PurchaseOrder"
    success_url_name = "purchasing:po_detail"
    page_title = "Edit purchase order"
    audit_message = "Purchase order updated."


class PurchaseOrderListView(ERPListView):
    model = PurchaseOrder
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "purchasing.view_purchaseorder"
    section = "purchasing"
    search_fields = ("number", "supplier__name")
    select_related_fields = ("supplier", "branch")
    add_url_name = "purchasing:po_create"
    columns = [
        {"label": "Number", "key": "number"},
        {"label": "Supplier", "key": "supplier.name"},
        {"label": "Branch", "key": "branch.name"},
        {"label": "Date", "key": "date"},
        {"label": "Status", "key": "status_label", "badge": True},
        {"label": "Total", "key": "total", "money": True},
    ]


class PurchaseOrderDetailView(ERPContextMixin, PermRequiredMixin, View):
    permission_required = "purchasing.view_purchaseorder"
    section = "purchasing"

    def get(self, request, pk):
        po = get_scoped(request, PurchaseOrder, pk)
        from django.shortcuts import render

        return render(
            request,
            "purchasing/po_detail.html",
            {
                "po": po,
                "lines": po.lines.select_related("product").all(),
                "total": po.total,
                "receipts": po.receipts.all(),
                "section": self.section,
            },
        )


class PurchaseOrderStatusView(PermRequiredMixin, View):
    permission_required = "purchasing.change_purchaseorder"

    def post(self, request, pk, action):
        po = get_scoped(request, PurchaseOrder, pk)
        redirect_to = reverse("purchasing:po_detail", args=[po.pk])
        if action == "cancel":
            if po.status not in ("CONFIRMED", "PARTIALLY_RECEIVED"):
                messages.error(request, "Only open purchase orders can be cancelled.")
            else:
                previous = po.status
                po.status = "CANCELLED"
                po.save(update_fields=["status", "updated_at"])
                record_audit(
                    "transition",
                    model="purchasing.PurchaseOrder",
                    object_id=po.pk,
                    object_repr=po.number,
                    previous={"status": previous},
                    new={"status": "CANCELLED"},
                    organization=po.organization,
                    branch=po.branch,
                    message=f"Purchase order {po.number} cancelled.",
                )
                messages.success(request, f"Purchase order {po.number} cancelled.")
        else:
            messages.error(request, "Unknown action.")
        return HttpResponseRedirect(redirect_to)


class GoodsReceiptListView(ERPListView):
    model = GoodsReceipt
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "purchasing.view_goodsreceipt"
    section = "purchasing"
    search_fields = ("number", "purchase_order__number")
    select_related_fields = ("purchase_order", "branch")
    add_url_name = "purchasing:receipt_create"
    columns = [
        {"label": "Number", "key": "number"},
        {"label": "PO", "key": "purchase_order.number"},
        {"label": "Branch", "key": "branch.name"},
        {"label": "Received", "key": "received_at"},
        {"label": "Status", "key": "status_label", "badge": True},
    ]


class GoodsReceiptCreateView(
    DocumentMixin, LineDocumentCreateMixin, ERPContextMixin, PermRequiredMixin, CreateView
):
    model = GoodsReceipt
    form_class = GoodsReceiptForm
    formset_class = GoodsReceiptLineFormSet
    prefix = "GR"
    permission_required = "purchasing.add_goodsreceipt"
    section = "purchasing"
    audit_model = "purchasing.GoodsReceipt"
    success_url_name = "purchasing:receipt_detail"
    page_title = "New goods receipt"
    audit_message = "Goods receipt created."


class GoodsReceiptDetailView(ERPContextMixin, PermRequiredMixin, View):
    permission_required = "purchasing.view_goodsreceipt"
    section = "purchasing"

    def get(self, request, pk):
        receipt = get_scoped(request, GoodsReceipt, pk)
        from django.shortcuts import render

        return render(
            request,
            "purchasing/receipt_detail.html",
            {
                "receipt": receipt,
                "lines": receipt.lines.select_related("product").all(),
                "section": self.section,
            },
        )


class GoodsReceiptStatusView(PermRequiredMixin, View):
    permission_required = "purchasing.change_goodsreceipt"

    def post(self, request, pk, action):
        receipt = get_scoped(request, GoodsReceipt, pk)
        redirect_to = reverse("purchasing:receipt_detail", args=[receipt.pk])
        try:
            if action == "confirm":
                confirm_receipt(receipt, user=request.user)
                messages.success(request, f"Receipt {receipt.number} confirmed; stock posted.")
            elif action == "cancel":
                cancel_receipt(receipt, user=request.user)
                messages.success(request, f"Receipt {receipt.number} cancelled; stock returned.")
            else:
                messages.error(request, "Unknown action.")
        except ValidationError as exc:
            messages.error(request, exc.message if hasattr(exc, "message") else str(exc))
        return HttpResponseRedirect(redirect_to)
