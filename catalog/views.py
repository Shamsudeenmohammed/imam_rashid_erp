from django.db.models import Count

from organizations.models import Organization

from core.views import ERPCreateView, ERPDetailView, ERPListView, ERPUpdateView

from .forms import CategoryForm, ProductForm
from .models import Category, Product

__all__ = [
    "CategoryListView",
    "CategoryCreateView",
    "CategoryDetailView",
    "CategoryUpdateView",
    "ProductListView",
    "ProductCreateView",
    "ProductDetailView",
    "ProductUpdateView",
]


def _assign_org(form):
    org = Organization.objects.filter(is_active=True).first()
    if org is None:
        raise Organization.DoesNotExist("Create an organization before adding catalog data.")
    form.instance.organization = org
    return form


class CategoryListView(ERPListView):
    model = Category
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "catalog.view_category"
    section = "catalog"
    search_fields = ("name", "description")
    columns = [
        {"label": "Name", "key": "name"},
        {"label": "Description", "key": "description"},
        {"label": "Products", "key": "product_count"},
        {"label": "Active", "key": "is_active"},
    ]
    add_url_name = "catalog:category_create"

    def get_queryset(self):
        return super().get_queryset().annotate(product_count=Count("products"))


class CategoryCreateView(ERPCreateView):
    model = Category
    template_name = "erp/form.html"
    form_class = CategoryForm
    form_has_request = True
    permission_required = "catalog.add_category"
    section = "catalog"
    audit_model = "catalog.Category"
    success_url_name = "catalog:category_detail"
    page_title = "Add category"

    def form_valid(self, form):
        _assign_org(form)
        return super().form_valid(form)


class CategoryDetailView(ERPDetailView):
    model = Category
    template_name = "catalog/category_detail.html"
    context_object_name = "category"
    permission_required = "catalog.view_category"
    section = "catalog"
    detail_fields = [
        ("Name", "name"),
        ("Description", "description"),
        ("Active", "is_active"),
    ]
    prefetch_fields = ("products",)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["products"] = self.object.products.filter(is_active=True)[:50]
        return context


class CategoryUpdateView(ERPUpdateView):
    model = Category
    template_name = "erp/form.html"
    form_class = CategoryForm
    form_has_request = True
    permission_required = "catalog.change_category"
    section = "catalog"
    audit_model = "catalog.Category"
    success_url_name = "catalog:category_detail"
    page_title = "Edit category"


class ProductListView(ERPListView):
    model = Product
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "catalog.view_product"
    section = "catalog"
    search_fields = ("name", "code", "category__name")
    select_related_fields = ("category",)
    columns = [
        {"label": "Name", "key": "name"},
        {"label": "Code", "key": "code"},
        {"label": "Category", "key": "category.name"},
        {"label": "Type", "key": "kind_label", "badge": True},
        {"label": "Unit", "key": "unit"},
        {"label": "Cost", "key": "cost_price", "money": True},
        {"label": "Selling", "key": "selling_price", "money": True},
        {"label": "Reorder", "key": "reorder_level"},
        {"label": "Online", "key": "show_in_store"},
    ]
    add_url_name = "catalog:product_create"


class ProductCreateView(ERPCreateView):
    model = Product
    template_name = "erp/form.html"
    form_class = ProductForm
    form_has_request = True
    permission_required = "catalog.add_product"
    section = "catalog"
    audit_model = "catalog.Product"
    success_url_name = "catalog:product_detail"
    page_title = "Add product"

    def form_valid(self, form):
        _assign_org(form)
        return super().form_valid(form)


class ProductDetailView(ERPDetailView):
    model = Product
    template_name = "catalog/product_detail.html"
    context_object_name = "product"
    permission_required = "catalog.view_product"
    section = "catalog"
    select_related_fields = ("organization", "category")
    detail_fields = [
        ("Code", "code"),
        ("Category", "category.name"),
        ("Type", "kind_label"),
        ("Unit", "unit"),
        ("Cost price", "cost_price"),
        ("Selling price", "selling_price"),
        ("Compare-at price", "compare_at_price"),
        ("Reorder level", "reorder_level"),
        ("Tracks stock", "tracks_stock"),
        ("Featured online", "is_featured"),
        ("Published online", "show_in_store"),
        ("Active", "is_active"),
    ]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.object
        warehouse_balances = []
        if product.tracks_stock:
            from inventory.services import get_balance
            from organizations.access import user_branches

            for branch in user_branches(self.request.user):
                for wh in branch.warehouses.filter(is_active=True):
                    warehouse_balances.append(
                        {"warehouse": wh, "balance": get_balance(product, warehouse=wh)}
                    )
        context["warehouse_balances"] = warehouse_balances
        return context


class ProductUpdateView(ERPUpdateView):
    model = Product
    template_name = "erp/form.html"
    form_class = ProductForm
    form_has_request = True
    permission_required = "catalog.change_product"
    section = "catalog"
    audit_model = "catalog.Product"
    success_url_name = "catalog:product_detail"
    page_title = "Edit product"