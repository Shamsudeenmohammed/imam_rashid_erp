from django.conf import settings
from django.db import models

from core.models import BaseModel

JOB_STATUS = [
    ("NEW", "New"),
    ("PREPRESS", "Prepress"),
    ("SCHEDULED", "Scheduled"),
    ("PRINTING", "Printing"),
    ("FINISHING", "Finishing"),
    ("QC", "Quality control"),
    ("COMPLETED", "Completed"),
    ("CANCELLED", "Cancelled"),
]

__all__ = ["PrintJob", "ProductionMaterial", "JOB_STATUS"]


class PrintJob(BaseModel):
    """A print/production job, traceable from customer order to delivery.

    Materials are consumed when the job enters PRINTING; the finished product
    is posted as PRODUCTION_OUTPUT when the job is COMPLETED.
    """

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "print job"
        verbose_name_plural = "print jobs"
        constraints = [
            models.UniqueConstraint(
                fields=("organization", "number"), name="uniq_org_job_number"
            )
        ]

    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="print_jobs"
    )
    number = models.CharField(max_length=30)
    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="print_jobs"
    )
    customer = models.ForeignKey(
        "partners.Partner",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="print_jobs",
    )
    sales_order = models.ForeignKey(
        "sales.SalesOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="print_jobs",
    )
    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="finished product",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=1)
    specifications = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=JOB_STATUS, default="NEW")
    assigned_machine = models.ForeignKey(
        "machines.Machine",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="print_jobs",
    )
    estimated_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=0
    )
    actual_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.number

    def status_label(self):
        return dict(JOB_STATUS).get(self.status, self.status)

    def materials_total_cost(self):
        total = 0
        for material in self.materials.select_related("product"):
            if material.product:
                total += material.quantity * material.product.cost_price
        return total


class ProductionMaterial(BaseModel):
    """Material consumed while producing a job (posted on PRINTING start)."""

    class Meta:
        verbose_name = "production material"
        verbose_name_plural = "production materials"

    print_job = models.ForeignKey(
        PrintJob, on_delete=models.CASCADE, related_name="materials"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="+"
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    note = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"{self.product} x {self.quantity}"