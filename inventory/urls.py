from django.urls import path

from .views import (
    AdjustmentView,
    StockMovementListView,
    TransferView,
    WarehouseCreateView,
    WarehouseDetailView,
    WarehouseListView,
    WarehouseUpdateView,
)

app_name = "inventory"

urlpatterns = [
    path("warehouses/", WarehouseListView.as_view(), name="warehouse_list"),
    path("warehouses/add/", WarehouseCreateView.as_view(), name="warehouse_create"),
    path("warehouses/<int:pk>/", WarehouseDetailView.as_view(), name="warehouse_detail"),
    path("warehouses/<int:pk>/edit/", WarehouseUpdateView.as_view(), name="warehouse_update"),
    path("movements/", StockMovementListView.as_view(), name="movement_list"),
    path("adjust/", AdjustmentView.as_view(), name="adjust"),
    path("transfer/", TransferView.as_view(), name="transfer"),
]