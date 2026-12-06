from django.urls import path

from .views import (
    DashboardView,
    RoleCreateView,
    RoleListView,
    RoleUpdateView,
    UserCreateView,
    UserDetailView,
    UserListView,
    UserPasswordView,
    UserUpdateView,
)

app_name = "accounts"

urlpatterns = [
    path("", DashboardView.as_view(), name="dashboard"),
    path("users/", UserListView.as_view(), name="user_list"),
    path("users/add/", UserCreateView.as_view(), name="user_create"),
    path("users/<int:pk>/", UserDetailView.as_view(), name="user_detail"),
    path("users/<int:pk>/edit/", UserUpdateView.as_view(), name="user_update"),
    path("users/<int:pk>/password/", UserPasswordView.as_view(), name="user_password"),
    path("roles/", RoleListView.as_view(), name="role_list"),
    path("roles/add/", RoleCreateView.as_view(), name="role_create"),
    path("roles/<int:pk>/edit/", RoleUpdateView.as_view(), name="role_update"),
]