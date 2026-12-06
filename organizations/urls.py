from django.urls import path

from .views import (
    BranchAccessCreateView,
    BranchAccessToggleView,
    BranchAccessUpdateView,
    BranchCreateView,
    BranchDetailView,
    BranchListView,
    BranchSelectView,
    BranchUpdateView,
    OrganizationDetailView,
    OrganizationUpdateView,
)

app_name = "organizations"

urlpatterns = [
    path("", OrganizationDetailView.as_view(), name="org_detail"),
    path("edit/", OrganizationUpdateView.as_view(), name="org_update"),
    path("branches/", BranchListView.as_view(), name="branch_list"),
    path("branches/add/", BranchCreateView.as_view(), name="branch_create"),
    path("branches/<int:pk>/", BranchDetailView.as_view(), name="branch_detail"),
    path("branches/<int:pk>/edit/", BranchUpdateView.as_view(), name="branch_update"),
    path("branches/<int:pk>/access/add/", BranchAccessCreateView.as_view(), name="branch_access_add"),
    path("access/<int:pk>/edit/", BranchAccessUpdateView.as_view(), name="branch_access_update"),
    path("access/<int:pk>/toggle/", BranchAccessToggleView.as_view(), name="branch_access_toggle"),
    path("branch/select/<int:branch_id>/", BranchSelectView.as_view(), name="select_branch"),
]