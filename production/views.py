from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, HttpResponseRedirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, UpdateView

from audit.utils import model_snapshot, record_audit
from core.mixins import PermRequiredMixin
from core.views import ERPContextMixin, ERPListView
from organizations.access import user_branches
from organizations.models import Organization

from .forms import ProductionMaterialFormSet, PrintJobForm
from .models import JOB_STATUS, PrintJob
from .services import transition

__all__ = [
    "PrintJobListView",
    "PrintJobCreateView",
    "PrintJobUpdateView",
    "PrintJobDetailView",
    "PrintJobTransitionView",
]


def scoped_queryset_for(user, model):
    qs = model._default_manager.all()
    if hasattr(model, "branch"):
        qs = qs.filter(branch__in=user_branches(user))
    return qs


def get_scoped(request, model, pk):
    obj = scoped_queryset_for(request.user, model).filter(pk=pk).first()
    if obj is None:
        raise Http404
    return obj


def _assign_doc_defaults(form, prefix, model):
    org = Organization.objects.filter(is_active=True).first()
    if org is None:
        raise ValidationError("Create an organization before creating jobs.")
    from core.services import next_document_number

    form.instance.organization = org
    if not form.instance.number:
        form.instance.number = next_document_number(prefix, model)


class PrintJobCreateView(ERPContextMixin, PermRequiredMixin, CreateView):
    model = PrintJob
    form_class = PrintJobForm
    formset_class = ProductionMaterialFormSet
    template_name = "erp/document_form.html"
    permission_required = "production.add_printjob"
    section = "production"
    page_title = "New print job"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context["lines_formset"] = self.formset_class(
                self.request.POST, self.request.FILES
            )
        else:
            context["lines_formset"] = self.formset_class()
        return context

    def form_valid(self, form):
        formset = self.get_context_data()["lines_formset"]
        if not formset.is_valid():
            return self.form_invalid(form)
        _assign_doc_defaults(form, "PJ", self.model)
        with transaction.atomic():
            obj = form.save()
            formset.instance = obj
            formset.save()
            record_audit(
                "create",
                model="production.PrintJob",
                object_id=obj.pk,
                object_repr=str(obj),
                new=model_snapshot(obj),
                organization=obj.organization,
                branch=obj.branch,
                message=f"Print job {obj.number} created.",
            )
        messages.success(self.request, f"Print job {obj.number} created.")
        return HttpResponseRedirect(reverse("production:job_detail", args=[obj.pk]))


class PrintJobUpdateView(ERPContextMixin, PermRequiredMixin, UpdateView):
    model = PrintJob
    form_class = PrintJobForm
    formset_class = ProductionMaterialFormSet
    template_name = "erp/document_form.html"
    permission_required = "production.change_printjob"
    section = "production"
    page_title = "Edit print job"

    def get_queryset(self):
        return scoped_queryset_for(self.request.user, self.model)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context["lines_formset"] = self.formset_class(
                self.request.POST, self.request.FILES, instance=self.object
            )
        else:
            context["lines_formset"] = self.formset_class(instance=self.object)
        return context

    def form_valid(self, form):
        formset = self.get_context_data()["lines_formset"]
        if not formset.is_valid():
            return self.form_invalid(form)
        previous = model_snapshot(self.object)
        with transaction.atomic():
            obj = form.save()
            formset.instance = obj
            formset.save()
            record_audit(
                "update",
                model="production.PrintJob",
                object_id=obj.pk,
                object_repr=str(obj),
                previous=previous,
                new=model_snapshot(obj),
                organization=obj.organization,
                branch=obj.branch,
                message=f"Print job {obj.number} updated.",
            )
        messages.success(self.request, f"Print job {obj.number} updated.")
        return HttpResponseRedirect(reverse("production:job_detail", args=[obj.pk]))


class PrintJobListView(ERPListView):
    model = PrintJob
    template_name = "erp/list.html"
    paginate_by = 20
    permission_required = "production.view_printjob"
    section = "production"
    search_fields = ("number", "customer__name", "product__name")
    select_related_fields = ("customer", "branch", "assigned_machine", "product")
    add_url_name = "production:job_create"
    columns = [
        {"label": "Number", "key": "number"},
        {"label": "Customer", "key": "customer.name"},
        {"label": "Product", "key": "product.name"},
        {"label": "Machine", "key": "assigned_machine.name"},
        {"label": "Qty", "key": "quantity"},
        {"label": "Status", "key": "status_label", "badge": True},
    ]


class PrintJobDetailView(ERPContextMixin, PermRequiredMixin, View):
    permission_required = "production.view_printjob"
    section = "production"

    def get(self, request, pk):
        job = get_scoped(request, PrintJob, pk)
        from django.shortcuts import render

        # Get allowed transitions for the current status
        from .services import ALLOWED_TRANSITIONS

        allowed = ALLOWED_TRANSITIONS.get(job.status, set())
        return render(
            request,
            "production/job_detail.html",
            {
                "job": job,
                "materials": job.materials.select_related("product").all(),
                "allowed_transitions": allowed,
                "section": self.section,
            },
        )


class PrintJobTransitionView(PermRequiredMixin, View):
    permission_required = "production.change_printjob"

    def post(self, request, pk):
        job = get_scoped(request, PrintJob, pk)
        new_status = request.POST.get("status", "").upper()
        redirect_to = reverse("production:job_detail", args=[job.pk])
        try:
            transition(job, new_status, user=request.user)
            messages.success(
                request,
                f"Job {job.number} moved to {dict(JOB_STATUS).get(new_status, new_status)}.",
            )
        except (ValidationError, ValueError) as exc:
            msg = exc.message if hasattr(exc, "message") else str(exc)
            messages.error(request, msg)
        return HttpResponseRedirect(redirect_to)
