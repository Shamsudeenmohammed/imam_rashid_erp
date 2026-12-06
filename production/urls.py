from django.urls import path

from .views import (
    PrintJobCreateView,
    PrintJobDetailView,
    PrintJobListView,
    PrintJobTransitionView,
    PrintJobUpdateView,
)

app_name = "production"

urlpatterns = [
    path("jobs/", PrintJobListView.as_view(), name="job_list"),
    path("jobs/add/", PrintJobCreateView.as_view(), name="job_create"),
    path("jobs/<int:pk>/", PrintJobDetailView.as_view(), name="job_detail"),
    path("jobs/<int:pk>/edit/", PrintJobUpdateView.as_view(), name="job_update"),
    path("jobs/<int:pk>/transition/", PrintJobTransitionView.as_view(), name="job_transition"),
]
