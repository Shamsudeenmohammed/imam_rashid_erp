from django.db import models
from django.db.models import Q

from core.models import ActiveModel, BaseModel, ProtectedDeleteMixin

MACHINE_STATUS = [
    ("AVAILABLE", "Available"),
    ("RUNNING", "Running"),
    ("MAINTENANCE", "Maintenance"),
    ("BREAKDOWN", "Breakdown"),
]

MACHINE_TYPE = [
    ("PRINTER", "Printer"),
    ("DIGITAL_PRESS", "Digital press"),
    ("LARGE_FORMAT", "Large-format printer"),
    ("PHOTOCOPIER", "Photocopier"),
    ("CUTTER", "Cutter"),
    ("BINDER", "Binding machine"),
    ("LAMINATOR", "Laminator"),
    ("OTHER", "Other"),
]

MAINTENANCE_TYPE = [
    ("PREVENTIVE", "Preventive"),
    ("CORRECTIVE", "Corrective"),
]

MAINTENANCE_STATUS = [
    ("OPEN", "Open"),
    ("IN_PROGRESS", "In progress"),
    ("COMPLETED", "Completed"),
]

__all__ = [
    "Machine",
    "MaintenanceRecord",
    "MaintenancePart",
    "MACHINE_STATUS",
]


class Machine(BaseModel, ActiveModel):
    """A physical machine that production jobs run on.

    Machine status is the authoritative picture of availability; production and
    maintenance services keep it consistent.
    """

    class Meta:
        ordering = ("name",)
        verbose_name = "machine"
        verbose_name_plural = "machines"
        constraints = [
            models.UniqueConstraint(
                fields=("branch", "code"), name="uniq_branch_machine_code"
            )
        ]

    branch = models.ForeignKey(
        "organizations.Branch", on_delete=models.PROTECT, related_name="machines"
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30)
    model = models.CharField(max_length=100, blank=True)
    machine_type = models.CharField(max_length=15, choices=MACHINE_TYPE, default="PRINTER")
    status = models.CharField(max_length=15, choices=MACHINE_STATUS, default="AVAILABLE")
    purchase_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.name} ({self.code})"

    def status_label(self):
        return dict(MACHINE_STATUS).get(self.status, self.status)

    def type_label(self):
        return dict(MACHINE_TYPE).get(self.machine_type, self.machine_type)

    @property
    def current_job(self):
        return self.print_jobs.exclude(status__in=["CANCELLED", "COMPLETED"]).first()

    @property
    def total_runtime_cost(self):
        return (
            self.maintenance_records.aggregate(t=models.Sum("cost"))["t"] or 0
        )


class MaintenanceRecord(BaseModel, ProtectedDeleteMixin):
    """Maintenance history. Records are never deleted."""

    class Meta:
        ordering = ("-date",)
        verbose_name = "maintenance record"
        verbose_name_plural = "maintenance records"

    delete_guard_message = (
        "Maintenance history cannot be deleted — it is an audit of machine health."
    )

    machine = models.ForeignKey(
        Machine, on_delete=models.PROTECT, related_name="maintenance_records"
    )
    date = models.DateField()
    type = models.CharField(max_length=15, choices=MAINTENANCE_TYPE, default="PREVENTIVE")
    status = models.CharField(max_length=15, choices=MAINTENANCE_STATUS, default="OPEN")
    description = models.TextField(blank=True)
    cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    completed_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True)

    def __str__(self):
        return f"{self.machine} — {self.get_type_display()}"

    def type_label(self):
        return dict(MAINTENANCE_TYPE).get(self.type, self.type)

    def status_label(self):
        return dict(MAINTENANCE_STATUS).get(self.status, self.status)


class MaintenancePart(BaseModel):
    maintenance = models.ForeignKey(
        MaintenanceRecord, on_delete=models.CASCADE, related_name="parts"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )
    description = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=1)
    unit_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    @property
    def line_cost(self):
        return self.quantity * self.unit_cost