from django.contrib import messages
from django.db import transaction
from django.urls import reverse
from django.views.generic import FormView

from audit.utils import record_audit

from core.mixins import PermRequiredMixin
from core.views import (
    ERPCreateView,
    ERPDetailView,
    ERPListView,
    ERPUpdateView,
    audit_object,
)

from .forms import AdjustmentForm, TransferForm, WarehouseForm
from .models import MOVEMENT_TYPES, StockMovement, Warehouse
from .services import adjust_stock, get_balance, transfer_stock

__all__ = [
    "WarehouseListView",
    "WarehouseCreateView",
    "WarehouseDetailView",
    "WarehouseUpdateView",
    "StockMovementListView",
    "AdjustmentView",
    "TransferView",
]


class WarehouseListView(ERPListView):
    model = Warehouse
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "inventory.view_warehouse"
    section = "inventory"
    branch_field = "branch"
    search_fields = ("name", "code", "branch__name")
    select_related_fields = ("branch",)
    columns = [
        {"label": "Name", "key": "name"},
        {"label": "Code", "key": "code"},
        {"label": "Branch", "key": "branch.name"},
        {"label": "Default", "key": "is_default"},
        {"label": "Active", "key": "is_active"},
    ]
    add_url_name = "inventory:warehouse_create"


class WarehouseCreateView(ERPCreateView):
    model = Warehouse
    template_name = "erp/form.html"
    form_class = WarehouseForm
    form_has_request = True
    permission_required = "inventory.add_warehouse"
    section = "inventory"
    branch_field = "branch"
    audit_model = "inventory.Warehouse"
    success_url_name = "inventory:warehouse_detail"
    page_title = "Add warehouse"

    def form_valid(self, form):
        with transaction.atomic():
            self._clear_default_for(form)
            obj = form.save()
            audit_object(
                "create", obj=obj, model=self.audit_model,
                message=f"Warehouse '{obj}' created.",
            )
        messages.success(self.request, f"Warehouse '{obj}' created.")
        return super().form_valid(form)

    def _clear_default_for(self, form):
        branch = form.instance.branch or getattr(form.cleaned_data, "branch", None)
        if form.cleaned_data.get("is_default") and branch is not None:
            branch.warehouses.filter(is_default=True).update(is_default=False)


class WarehouseDetailView(ERPDetailView):
    model = Warehouse
    template_name = "inventory/warehouse_detail.html"
    context_object_name = "warehouse"
    permission_required = "inventory.view_warehouse"
    section = "inventory"
    branch_field = "branch"
    select_related_fields = ("branch",)
    detail_fields = [
        ("Name", "name"),
        ("Code", "code"),
        ("Branch", "branch.name"),
        ("Default", "is_default"),
        ("Active", "is_active"),
    ]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        warehouse = self.object
        # Balance per product currently held in this warehouse.
        from catalog.models import Product

        product_ids = (
            warehouse.movements.order_by()
            .values_list("product", flat=True)
            .distinct()[:100]
        )
        balances = []
        for product in Product.objects.filter(pk__in=list(product_ids)).order_by("name"):
            balances.append(
                {"product": product, "balance": get_balance(product, warehouse=warehouse)}
            )
        context["balances"] = balances
        context["recent_movements"] = warehouse.movements.select_related("product", "user")[:20]
        return context


class WarehouseUpdateView(ERPUpdateView):
    model = Warehouse
    template_name = "erp/form.html"
    form_class = WarehouseForm
    form_has_request = True
    permission_required = "inventory.change_warehouse"
    section = "inventory"
    branch_field = "branch"
    audit_model = "inventory.Warehouse"
    success_url_name = "inventory:warehouse_detail"
    page_title = "Edit warehouse"

    def form_valid(self, form):
        previous_default = self.get_object().is_default
        with transaction.atomic():
            if form.cleaned_data.get("is_default") and not previous_default:
                branch = form.instance.branch
                branch.warehouses.filter(is_default=True).update(is_default=False)
            obj = form.save()
            audit_object(
                "update", obj=obj, model=self.audit_model,
                message=f"Warehouse '{obj}' updated.",
            )
        messages.success(self.request, f"Warehouse '{obj}' updated.")
        return super().form_valid(form)


class StockMovementListView(ERPListView):
    model = StockMovement
    template_name = "inventory/movement_list.html"
    paginate_by = 25
    permission_required = "inventory.view_stockmovement"
    section = "inventory"
    branch_field = "warehouse__branch"
    columns = [
        {"label": "Date", "key": "created_at"},
        {"label": "Product", "key": "product.name"},
        {"label": "Warehouse", "key": "warehouse.name"},
        {"label": "Type", "key": "type_label", "badge": True},
        {"label": "Qty", "key": "quantity"},
        {"label": "Net", "key": "net_quantity"},
        {"label": "Note", "key": "note"},
    ]

    def get_queryset(self):
        qs = super().get_queryset()
        qs = qs.select_related("product", "warehouse", "user")
        params = self.request.GET
        product = params.get("product", "").strip()
        warehouse = params.get("warehouse", "").strip()
        movement_type = params.get("movement_type", "").strip()
        date_from = params.get("date_from", "").strip()
        date_to = params.get("date_to", "").strip()
        if product:
            qs = qs.filter(product_id=product)
        if warehouse:
            qs = qs.filter(warehouse_id=warehouse)
        if movement_type:
            qs = qs.filter(movement_type=movement_type)
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from catalog.models import Product

        context["movement_types"] = MOVEMENT_TYPES
        context["filter_products"] = Product.objects.filter(is_active=True).order_by("name")[:500]
        from organizations.access import user_branches
        branches = user_branches(self.request.user)
        context["filter_warehouses"] = Warehouse.objects.filter(
            branch__in=branches
        ).order_by("branch__name", "name")
        context.update(
            {
                "f_product": self.request.GET.get("product", ""),
                "f_warehouse": self.request.GET.get("warehouse", ""),
                "f_movement_type": self.request.GET.get("movement_type", ""),
                "f_date_from": self.request.GET.get("date_from", ""),
                "f_date_to": self.request.GET.get("date_to", ""),
            }
        )
        return context


class AdjustmentView(PermRequiredMixin, FormView):
    template_name = "inventory/adjustment_form.html"
    form_class = AdjustmentForm
    permission_required = "inventory.add_stockmovement"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        data = form.cleaned_data
        try:
            with transaction.atomic():
                movement = adjust_stock(
                    product=data["product"],
                    warehouse=data["warehouse"],
                    movement_type=data["movement_type"],
                    quantity=data["quantity"],
                    note=data["note"],
                    user=self.request.user,
                )
            audit_object(
                "adjust",
                obj=movement,
                message=f"{data['movement_type'].replace('_',' ').title()} "
                f"{data['quantity']} of '{data['product']}' at '{data['warehouse']}'.",
                new={
                    "movement_type": data["movement_type"],
                    "quantity": str(data["quantity"]),
                    "note": data["note"],
                },
            )
            messages.success(self.request, "Stock adjustment posted.")
            return super().form_valid(form)
        except Exception as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)

    def get_success_url(self):
        return reverse("inventory:movement_list")


class TransferView(PermRequiredMixin, FormView):
    template_name = "inventory/transfer_form.html"
    form_class = TransferForm
    permission_required = "inventory.add_stockmovement"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        data = form.cleaned_data
        try:
            with transaction.atomic():
                group = transfer_stock(
                    product=data["product"],
                    warehouse_from=data["from_warehouse"],
                    warehouse_to=data["to_warehouse"],
                    quantity=data["quantity"],
                    note=data["note"],
                    user=self.request.user,
                )
            record_audit(
                "transfer",
                model="inventory.StockMovement",
                object_id=group,
                object_repr=f"{data['product']} {data['quantity']}",
                new={
                    "from": str(data["from_warehouse"]),
                    "to": str(data["to_warehouse"]),
                    "quantity": str(data["quantity"]),
                },
                organization=data["from_warehouse"].branch.organization,
                branch=data["from_warehouse"].branch,
                message=f"Transferred {data['quantity']} of '{data['product']}' from "
                f"'{data['from_warehouse']}' to '{data['to_warehouse']}'.",
            )
            messages.success(self.request, "Stock transfer completed.")
            return super().form_valid(form)
        except Exception as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)

    def get_success_url(self):
        return reverse("inventory:movement_list")