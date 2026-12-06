from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import FormView

from audit.utils import model_snapshot, record_audit
from core.mixins import PermRequiredMixin
from core.views import ERPContextMixin, ERPListView, ERPCreateView, ERPUpdateView
from organizations.access import user_branches

from .forms import MaintenanceRecordForm, MachineForm
from .models import MaintenanceRecord, Machine
from .services import complete_maintenance, open_maintenance, set_machine_status

__all__ = [
    "MachineListView",
    "MachineCreateView",
    "MachineDetailView",
    "MachineUpdateView",
    "MachineStatusView",
    "MaintenanceRecordListView",
    "MaintenanceRecordCreateView",
    "MaintenanceRecordCompleteView",
]


class MachineListView(ERPListView):
    model = Machine
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "machines.view_machine"
    section = "machines"
    branch_field = "branch"
    search_fields = ("name", "code", "model")
    select_related_fields = ("branch",)
    columns = [
        {"label": "Name", "key": "name"},
        {"label": "Code", "key": "code"},
        {"label": "Branch", "key": "branch.name"},
        {"label": "Type", "key": "type_label"},
        {"label": "Status", "key": "status_label", "badge": True},
        {"label": "Active", "key": "is_active"},
    ]
    add_url_name = "machines:machine_create"


class MachineCreateView(ERPCreateView):
    model = Machine
    template_name = "erp/form.html"
    form_class = MachineForm
    form_has_request = True
    permission_required = "machines.add_machine"
    section = "machines"
    branch_field = "branch"
    audit_model = "machines.Machine"
    success_url_name = "machines:machine_detail"
    page_title = "Add machine"
    audit_message = "Machine added."


class MachineUpdateView(ERPUpdateView):
    model = Machine
    template_name = "erp/form.html"
    form_class = MachineForm
    form_has_request = True
    permission_required = "machines.change_machine"
    section = "machines"
    branch_field = "branch"
    audit_model = "machines.Machine"
    success_url_name = "machines:machine_detail"
    page_title = "Edit machine"
    audit_message = "Machine updated."


class MachineDetailView(ERPContextMixin, PermRequiredMixin, View):
    permission_required = "machines.view_machine"
    section = "machines"

    def get(self, request, pk):
        branches = user_branches(request.user)
        machine = Machine.objects.filter(pk=pk, branch__in=branches).select_related("branch").first()
        if machine is None:
            raise Http404
        maintenance = machine.maintenance_records.select_related("machine")[:20]
        jobs = machine.print_jobs.select_related("customer").exclude(status__in=["CANCELLED", "COMPLETED"])[:10]
        return render(
            request,
            "machines/machine_detail.html",
            {
                "machine": machine,
                "maintenance": maintenance,
                "current_jobs": jobs,
                "section": self.section,
            },
        )


class MachineStatusView(PermRequiredMixin, View):
    permission_required = "machines.change_machine"

    def post(self, request, pk):
        branches = user_branches(request.user)
        machine = Machine.objects.filter(pk=pk, branch__in=branches).first()
        if machine is None:
            raise Http404
        new_status = request.POST.get("status", "").upper()
        try:
            set_machine_status(machine, new_status, user=request.user)
            messages.success(request, f"Machine {machine.name} set to {machine.status_label()}.")
        except (ValidationError, ValueError) as exc:
            msg = exc.message if hasattr(exc, "message") else str(exc)
            messages.error(request, msg)
        return HttpResponseRedirect(reverse("machines:machine_detail", args=[machine.pk]))


class MaintenanceRecordListView(ERPListView):
    model = MaintenanceRecord
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "machines.view_maintenancerecord"
    section = "machines"
    search_fields = ("machine__name", "description")
    select_related_fields = ("machine",)
    columns = [
        {"label": "Machine", "key": "machine.name"},
        {"label": "Date", "key": "date"},
        {"label": "Type", "key": "type"},
        {"label": "Status", "key": "status_label", "badge": True},
        {"label": "Cost", "key": "cost", "money": True},
    ]
    add_url_name = "machines:maintenance_create"


class MaintenanceRecordCreateView(ERPCreateView):
    model = MaintenanceRecord
    template_name = "erp/form.html"
    form_class = MaintenanceRecordForm
    form_has_request = True
    permission_required = "machines.add_maintenancerecord"
    section = "machines"
    audit_model = "machines.MaintenanceRecord"
    success_url_name = "machines:maintenance_list"
    page_title = "Open maintenance"
    audit_message = "Maintenance record created."


class MaintenanceRecordCompleteView(PermRequiredMixin, View):
    permission_required = "machines.change_maintenancerecord"

    def post(self, request, pk):
        branches = user_branches(request.user)
        record = MaintenanceRecord.objects.filter(
            pk=pk, machine__branch__in=branches
        ).select_related("machine").first()
        if record is None:
            raise Http404
        cost_str = request.POST.get("cost", "").strip()
        cost = None
        if cost_str:
            from decimal import Decimal, InvalidOperation
            try:
                cost = Decimal(cost_str)
            except InvalidOperation:
                messages.error(request, "Invalid cost value.")
                return HttpResponseRedirect(reverse("machines:maintenance_list"))
        try:
            complete_maintenance(record, cost=cost, user=request.user)
            messages.success(request, f"Maintenance for {record.machine} completed.")
        except (ValidationError, ValueError) as exc:
            msg = exc.message if hasattr(exc, "message") else str(exc)
            messages.error(request, msg)
        return HttpResponseRedirect(reverse("machines:maintenance_list"))
