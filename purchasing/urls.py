from django.urls import path

from .views import (
    GoodsReceiptCreateView,
    GoodsReceiptDetailView,
    GoodsReceiptListView,
    GoodsReceiptStatusView,
    PurchaseOrderCreateView,
    PurchaseOrderDetailView,
    PurchaseOrderListView,
    PurchaseOrderStatusView,
    PurchaseOrderUpdateView,
)

app_name = "purchasing"

urlpatterns = [
    path("orders/", PurchaseOrderListView.as_view(), name="po_list"),
    path("orders/add/", PurchaseOrderCreateView.as_view(), name="po_create"),
    path("orders/<int:pk>/", PurchaseOrderDetailView.as_view(), name="po_detail"),
    path("orders/<int:pk>/edit/", PurchaseOrderUpdateView.as_view(), name="po_update"),
    path(
        "orders/<int:pk>/action/<str:action>/",
        PurchaseOrderStatusView.as_view(),
        name="po_action",
    ),
    path("receipts/", GoodsReceiptListView.as_view(), name="receipt_list"),
    path("receipts/add/", GoodsReceiptCreateView.as_view(), name="receipt_create"),
    path("receipts/<int:pk>/", GoodsReceiptDetailView.as_view(), name="receipt_detail"),
    path(
        "receipts/<int:pk>/action/<str:action>/",
        GoodsReceiptStatusView.as_view(),
        name="receipt_action",
    ),
]
