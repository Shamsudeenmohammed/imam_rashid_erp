"""Production business rules: print job lifecycle and materials consumption.

Jobs follow a strict, branching workflow. Material consumption happens on
``PRINTING``; finished goods are posted on ``COMPLETED``. At every transition
the stock ledger and the assigned machine stay consistent.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from audit.utils import record_audit
from inventory.services import default_warehouse, record_movement
from production.models import JOB_STATUS, PrintJob

from machines.services import set_machine_status

__all__ = ["transition"]

ALLOWED_TRANSITIONS = {
    "NEW": {"PREPRESS", "SCHEDULED", "CANCELLED"},
    "PREPRESS": {"SCHEDULED", "PRINTING", "CANCELLED"},
    "SCHEDULED": {"PRINTING", "CANCELLED"},
    "PRINTING": {"FINISHING", "CANCELLED"},
    "FINISHING": {"QC", "CANCELLED"},
    "QC": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}


def transition(job, new_status, *, user=None):
    """Move a job to ``new_status`` along the allowed workflow."""
    if new_status == job.status:
        return job
    prev_status = job.status
    if new_status not in ALLOWED_TRANSITIONS.get(job.status, set()):
        raise ValidationError(
            f"Cannot move job {job.number} from {job.get_status_display()} "
            f"to {dict(JOB_STATUS).get(new_status, new_status)}."
        )

    with transaction.atomic():
        machine = job.assigned_machine

        if new_status == "PRINTING":
            warehouse = default_warehouse(job.branch)
            if warehouse is None:
                raise ValidationError(
                    "No active warehouse exists for this branch; cannot consume materials."
                )
            for material in job.materials.select_related("product"):
                product = material.product
                if product is not None and product.tracks_stock:
                    record_movement(
                        product=product,
                        warehouse=warehouse,
                        movement_type="CONSUMPTION",
                        quantity=material.quantity,
                        unit_value=product.cost_price,
                        reference=job,
                        user=user,
                        note=f"Consumed for job {job.number}",
                        prevent_negative=True,
                    )
            job.started_at = job.started_at or timezone.now()
            job.actual_cost = job.materials_total_cost()

        elif new_status == "COMPLETED":
            if job.product is not None:
                warehouse = default_warehouse(job.branch)
                if warehouse is None:
                    raise ValidationError(
                        "No active warehouse exists for this branch; cannot post finished goods."
                    )
                if job.product.tracks_stock:
                    record_movement(
                        product=job.product,
                        warehouse=warehouse,
                        movement_type="PRODUCTION_OUTPUT",
                        quantity=job.quantity,
                        unit_value=job.product.cost_price,
                        reference=job,
                        user=user,
                        note=f"Job {job.number} finished goods",
                    )
            job.completed_at = timezone.now()
            job.actual_cost = job.materials_total_cost()

        job.status = new_status
        job.save(update_fields=["status", "started_at", "completed_at", "actual_cost", "updated_at"])

        if machine is not None:
            if new_status == "PRINTING" and machine.status != "RUNNING":
                set_machine_status(machine, "RUNNING", user=user)
            if new_status in ("COMPLETED", "CANCELLED") and machine.current_job is None:
                set_machine_status(machine, "AVAILABLE", user=user)

    record_audit(
        "transition",
        model="production.PrintJob",
        object_id=job.pk,
        object_repr=job.number,
        previous={"status": prev_status},
        new={"status": new_status},
        organization=job.organization,
        branch=job.branch,
        message=f"Job {job.number} moved to {dict(JOB_STATUS).get(new_status)}.",
    )
    return job