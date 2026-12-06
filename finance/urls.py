from django.urls import path

from .views import ExpenseCreateView, ExpenseListView, ExpenseUpdateView

app_name = "finance"

urlpatterns = [
    path("expenses/", ExpenseListView.as_view(), name="expense_list"),
    path("expenses/add/", ExpenseCreateView.as_view(), name="expense_create"),
    path("expenses/<int:pk>/edit/", ExpenseUpdateView.as_view(), name="expense_update"),
]
