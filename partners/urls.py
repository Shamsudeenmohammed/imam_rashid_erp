from django.urls import path

from .views import (
    PartnerCreateView,
    PartnerDetailView,
    PartnerListView,
    PartnerUpdateView,
)

app_name = "partners"

urlpatterns = [
    path("", PartnerListView.as_view(), name="partner_list"),
    path("add/", PartnerCreateView.as_view(), name="partner_create"),
    path("<int:pk>/", PartnerDetailView.as_view(), name="partner_detail"),
    path("<int:pk>/edit/", PartnerUpdateView.as_view(), name="partner_update"),
]