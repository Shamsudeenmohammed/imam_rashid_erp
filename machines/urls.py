from django.urls import path

from .views import (
    MaintenanceRecordCompleteView,
    MaintenanceRecordCreateView,
    MaintenanceRecordListView,
    MachineCreateView,
    MachineDetailView,
    MachineListView,
    MachineStatusView,
    MachineUpdateView,
)

app_name = "machines"

urlpatterns = [
    path("", MachineListView.as_view(), name="machine_list"),
    path("add/", MachineCreateView.as_view(), name="machine_create"),
    path("<int:pk>/", MachineDetailView.as_view(), name="machine_detail"),
    path("<int:pk>/edit/", MachineUpdateView.as_view(), name="machine_update"),
    path("<int:pk>/status/", MachineStatusView.as_view(), name="machine_status"),
    path("maintenance/", MaintenanceRecordListView.as_view(), name="maintenance_list"),
    path("maintenance/add/", MaintenanceRecordCreateView.as_view(), name="maintenance_create"),
    path(
        "maintenance/<int:pk>/complete/",
        MaintenanceRecordCompleteView.as_view(),
        name="maintenance_complete",
    ),
]
