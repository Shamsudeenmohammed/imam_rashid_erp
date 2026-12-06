"""Reusable CRUD views for the ERP modules.

Every list/detail/create/update view below is branch-scoped, permission-gated
and audit-trailed by default. Views subclass these and declare only their
module-specific bits (columns, fields, numbering, business actions).
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from audit.utils import model_snapshot, record_audit
from core.mixins import PermRequiredMixin
from organizations.access import user_branches

__all__ = [
    "ERPCreateView",
    "ERPDetailView",
    "ERPListView",
    "ERPUpdateView",
    "audit_object",
    "can_access_branch",
]


def can_access_branch(user, branch):
    owner = any([user.is_superuser, getattr(user, "is_account_owner", False)])
    if owner:
        return True
    return branch is None or branch in user_branches(user)


def audit_object(action, *, obj, model=None, message="", previous=None, new=None, user=None):
    """Audit an object, deriving organization/branch from the object itself."""
    org = getattr(obj, "organization", None)
    branch = getattr(obj, "branch", None)
    if org is None and branch is not None:
        org = getattr(branch, "organization", None)
    record_audit(
        action,
        model=model or f"{obj._meta.app_label}.{obj._meta.model_name}",
        object_id=obj.pk,
        object_repr=str(obj),
        previous=previous,
        new=new if new is not None else model_snapshot(obj),
        organization=org,
        branch=branch,
        message=message,
        user=user,
    )


class ScopeMixin:
    """Restrict querysets to the branches the user may operate in.

    Set ``branch_field`` (default None) on models without a Branch FK
    (partners/catalog are organization-wide, so they are not scoped).
    """

    branch_field = None

    def scoped_queryset(self, qs):
        if not self.branch_field:
            return qs
        branches = user_branches(self.request.user)
        return qs.filter(**{f"{self.branch_field}__in": branches})


class ERPContextMixin:
    section = ""
    page_title = ""
    page_subtitle = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("section", self.section or "")
        context.setdefault("page_title", self.page_title or self._default_title())
        context.setdefault("page_subtitle", self.page_subtitle or "")
        return context

    def _default_title(self):
        model = getattr(self, "model", None)
        if model is None:
            return ""
        return str(model._meta.verbose_name_plural).title()


class ERPListView(ScopeMixin, ERPContextMixin, PermRequiredMixin, ListView):
    paginate_by = 20
    search_fields = ()
    columns = ()
    base_ordering = ()
    add_url_name = ""
    select_related_fields = ()
    prefetch_fields = ()

    def get_queryset(self):
        qs = self.model._default_manager.all()
        qs = self.scoped_queryset(qs)
        if self.select_related_fields:
            qs = qs.select_related(*self.select_related_fields)
        if self.prefetch_fields:
            qs = qs.prefetch_related(*self.prefetch_fields)
        if self.search_fields:
            q = self.request.GET.get("q", "").strip()
            if q:
                condition = Q()
                for field in self.search_fields:
                    condition |= Q(**{f"{field}__icontains": q})
                qs = qs.filter(condition)
        ordering = self.base_ordering or self.model._meta.ordering or ("-pk",)
        return qs.order_by(*ordering)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "")
        context["columns"] = self.columns
        context["show_search"] = bool(self.search_fields)
        context["add_url_name"] = self.add_url_name
        return context


class ERPDetailView(ScopeMixin, ERPContextMixin, PermRequiredMixin, DetailView):
    detail_fields = ()
    sections = ()
    select_related_fields = ()
    prefetch_fields = ()

    def get_queryset(self):
        qs = self.scoped_queryset(self.model._default_manager.all())
        if self.select_related_fields:
            qs = qs.select_related(*self.select_related_fields)
        if self.prefetch_fields:
            qs = qs.prefetch_related(*self.prefetch_fields)
        return qs

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if not can_access_branch(self.request.user, getattr(obj, "branch", None)):
            raise PermissionDenied
        return obj

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["detail_fields"] = self.detail_fields
        context["sections"] = self.sections
        return context


def _obj_branch_access(user, obj):
    branch = getattr(obj, "branch", None)
    if branch is None:
        return True
    owner = any([user.is_superuser, getattr(user, "is_account_owner", False)])
    if owner:
        return True
    return branch in user_branches(user)


class ERPCreateView(ScopeMixin, ERPContextMixin, PermRequiredMixin, CreateView):
    form_class = None
    audit_model = ""
    audit_message = ""
    success_url_name = ""
    form_has_request = False

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.form_has_request:
            kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        with transaction.atomic():
            obj = form.save()
            if not _obj_branch_access(self.request.user, obj):
                raise PermissionDenied
            audit_object(
                "create",
                obj=obj,
                model=self.audit_model,
                message=self.audit_message or f"{str(obj)} created.",
            )
        messages.success(self.request, self.audit_message or f"{str(obj)} created.")
        return super().form_valid(form)

    def get_success_url(self):
        if self.success_url_name and self.object is not None:
            from django.urls import reverse, NoReverseMatch
            try:
                return reverse(self.success_url_name, args=[self.object.pk])
            except NoReverseMatch:
                return reverse(self.success_url_name)
        return super().get_success_url()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["is_create"] = True
        return context


class ERPUpdateView(ScopeMixin, ERPContextMixin, PermRequiredMixin, UpdateView):
    form_class = None
    audit_model = ""
    audit_message = ""
    success_url_name = ""
    form_has_request = False

    def get_queryset(self):
        return self.scoped_queryset(self.model._default_manager.all())

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.form_has_request:
            kwargs["request"] = self.request
        return kwargs

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if not _obj_branch_access(self.request.user, obj):
            raise PermissionDenied
        return obj

    def form_valid(self, form):
        obj = self.get_object()
        previous = model_snapshot(obj)
        with transaction.atomic():
            obj = form.save()
            if not _obj_branch_access(self.request.user, obj):
                raise PermissionDenied
            audit_object(
                "update",
                obj=obj,
                model=self.audit_model,
                previous=previous,
                message=self.audit_message or f"{str(obj)} updated.",
            )
        messages.success(self.request, self.audit_message or f"{str(obj)} updated.")
        return super().form_valid(form)

    def get_success_url(self):
        if self.success_url_name and self.object is not None:
            from django.urls import reverse, NoReverseMatch
            try:
                return reverse(self.success_url_name, args=[self.object.pk])
            except NoReverseMatch:
                return reverse(self.success_url_name)
        return super().get_success_url()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["is_create"] = False
        return context