from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import BaseModel

EXPENSE_CATEGORY = [
    ("STATIONERY", "Stationery & consumables"),
    ("UTILITIES", "Utilities"),
    ("RENT", "Rent"),
    ("SALARIES", "Salaries & wages"),
    ("TRANSPORT", "Transport"),
    ("MAINTENANCE", "Maintenance"),
    ("MARKETING", "Marketing"),
    ("OTHER", "Other"),
]

__all__ = ["Expense", "EXPENSE_CATEGORY"]


class Expense(BaseModel):
    """A recorded business expense. Amounts are Decimal and strictly positive."""

    class Meta:
        ordering = ("-date",)
        verbose_name = "expense"
        verbose_name_plural = "expenses"
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0), name="expense_amount_positive"
            )
        ]

    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="expenses"
    )
    date = models.DateField()
    category = models.CharField(
        max_length=20, choices=EXPENSE_CATEGORY, default="OTHER"
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    paid_to = models.CharField(max_length=200, blank=True)
    receipt_ref = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    def __str__(self):
        return f"{self.date}   {self.amount}"

    def category_label(self):
        return dict(EXPENSE_CATEGORY).get(self.category, self.category)