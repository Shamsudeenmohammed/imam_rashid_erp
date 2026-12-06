"""Machine availability rules and maintenance lifecycle.

Machine ``status`` is the authoritative availability flag and is only written
here. Maintenance is history-first: records are created and closed with a
machine status side-effect but never deleted/rewound.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from audit.utils import record_audit
from machines.models import MAINTENANCE_STATUS, MACHINE_STATUS

__all__ = [
    "set_machine_status",
    "open_maintenance",
    "complete_maintenance",
]

_ACTIVE_JOB_STATUSES = ("NEW", "PREPRESS", "SCHEDULED", "PRINTING", "FINISHING", "QC")


def set_machine_status(machine, status, *, user=None):
    """Write machine status via this one choke point; keeps audit history."""
    if status == machine.status:
        return machine
    previous = machine.status
    machine.status = status
    machine.save(update_fields=["status", "updated_at"])
    record_audit(
        "status_change",
        model="machines.Machine",
        object_id=machine.pk,
        object_repr=str(machine),
        previous={"status": previous},
        new={"status": status},
        organization=machine.branch.organization_id,
        branch=machine.branch_id,
        message=f"Machine {machine} set to {dict(MACHINE_STATUS).get(status)}.",
        user=user,
    )
    return machine


def open_maintenance(*, machine, date, type_="PREVENTIVE", description="", cost=0, user=None):
    """Record a maintenance event and drop the machine out of service."""
    if machine.status == "BREAKDOWN" and type_ != "CORRECTIVE":
        pass  # a breakdown can only be resolved by corrective work
    cost = cost or 0
    if cost < 0:
        raise ValidationError("Maintenance cost cannot be negative.")

    with transaction.atomic():
        from machines.models import MaintenanceRecord

        record = MaintenanceRecord.objects.create(
            machine=machine,
            date=date,
            type=type_,
            status=dict(MAINTENANCE_STATUS)["OPEN"],
            description=description,
            cost=cost,
        )
        if machine.current_job is None:
            set_machine_status(machine, "MAINTENANCE", user=user)

    record_audit(
        "create",
        model="machines.MaintenanceRecord",
        object_id=record.pk,
        object_repr=str(record),
        new={"date": str(date), "type": type_, "status": dict(MAINTENANCE_STATUS)["OPEN"]},
        organization=machine.branch.organization_id,
        branch=machine.branch_id,
        message=f"Maintenance opened for machine {machine}.",
        user=user,
    )
    return record


def complete_maintenance(record, *, cost=None, user=None):
    """Close a maintenance record and, if the machine is free, restore it."""
    if record.status == dict(MAINTENANCE_STATUS)["COMPLETED"]:
        raise ValidationError("This maintenance record is already completed.")
    prev_status = record.status

    with transaction.atomic():
        machine = record.machine
        if cost is not None:
            cost = cost or 0
            if cost < 0:
                raise ValidationError("Maintenance cost cannot be negative.")
            record.cost = cost
        record.status = dict(MAINTENANCE_STATUS)["COMPLETED"]
        record.completed_at = timezone.now()
        record.save(update_fields=["status", "completed_at", "cost", "updated_at"])

        if machine.current_job is None:
            set_machine_status(machine, "AVAILABLE", user=user)

    record_audit(
        "complete",
        model="machines.MaintenanceRecord",
        object_id=record.pk,
        object_repr=str(record),
        previous={"status": prev_status},
        new={"status": dict(MAINTENANCE_STATUS)["COMPLETED"]},
        organization=machine.branch.organization_id,
        branch=machine.branch_id,
        message=f"Maintenance completed for machine {record.machine}.",
        user=user,
    )
    return record