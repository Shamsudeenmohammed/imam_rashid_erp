from django.urls import path

from .views import (
    InvoiceDetailView,
    InvoiceListView,
    InvoicePaymentView,
    QuotationCreateView,
    QuotationDetailView,
    QuotationListView,
    QuotationStatusView,
    QuotationToOrderView,
    QuotationUpdateView,
    SalesOrderCreateView,
    SalesOrderDetailView,
    SalesOrderListView,
    SalesOrderStatusView,
)

app_name = "sales"

urlpatterns = [
    path("quotations/", QuotationListView.as_view(), name="quotation_list"),
    path("quotations/add/", QuotationCreateView.as_view(), name="quotation_create"),
    path("quotations/<int:pk>/", QuotationDetailView.as_view(), name="quotation_detail"),
    path("quotations/<int:pk>/edit/", QuotationUpdateView.as_view(), name="quotation_update"),
    path(
        "quotations/<int:pk>/action/<str:action>/",
        QuotationStatusView.as_view(),
        name="quotation_action",
    ),
    path(
        "quotations/<int:pk>/to-order/",
        QuotationToOrderView.as_view(),
        name="quotation_to_order",
    ),
    path("orders/", SalesOrderListView.as_view(), name="order_list"),
    path("orders/add/", SalesOrderCreateView.as_view(), name="order_create"),
    path("orders/<int:pk>/", SalesOrderDetailView.as_view(), name="order_detail"),
    path(
        "orders/<int:pk>/action/<str:action>/",
        SalesOrderStatusView.as_view(),
        name="order_action",
    ),
    path("invoices/", InvoiceListView.as_view(), name="invoice_list"),
    path("invoices/<int:pk>/", InvoiceDetailView.as_view(), name="invoice_detail"),
    path("invoices/<int:pk>/pay/", InvoicePaymentView.as_view(), name="invoice_payment"),
]