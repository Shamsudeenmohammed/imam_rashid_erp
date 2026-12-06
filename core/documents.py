"""Helpers for documents that carry an inline set of line items
(quotations, orders, invoices, purchase orders, goods receipts, print jobs).

Both mixins bind a Django inline formset to the document header, save header +
lines inside one transaction and audit the whole change once.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseRedirect

from core.views import audit_object, can_access_branch

__all__ = ["LineDocumentCreateMixin", "LineDocumentUpdateMixin", "count_lines"]


def count_lines(formset):
    """Number of kept (non-empty, non-deleted) lines in a formset."""
    total = 0
    for form in formset.forms:
        if not form.cleaned_data or form.cleaned_data.get("DELETE"):
            continue
        values = {k: v for k, v in form.cleaned_data.items() if k not in ("id", "DELETE")}
        if any(v not in (None, "", 0) for v in values.values()):
            total += 1
    return total


def _formset_for(view, instance):
    kwargs = {}
    if view.request.method == "POST":
        kwargs.update(data=view.request.POST, files=view.request.FILES)
    return view.formset_class(instance=instance, **kwargs)


class LineDocumentCreateMixin:
    formset_class = None
    form_has_request = False
    require_lines = True

    def prep_instance(self, form):
        """Hook: assign number/organization/etc. before the header is saved."""

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.form_has_request:
            kwargs["request"] = self.request
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("lines_formset", _formset_for(self, self.model()))
        return context

    def form_valid(self, form):
        formset = self.get_context_data()["lines_formset"]
        if formset.is_valid() and (not self.require_lines or count_lines(formset) > 0):
            self.prep_instance(form)
            with transaction.atomic():
                obj = form.save()
                if not can_access_branch(self.request.user, getattr(obj, "branch", None)):
                    raise PermissionDenied
                formset.instance = obj
                formset.save()
                audit_object(
                    "create",
                    obj=obj,
                    model=self.audit_model,
                    message=self.audit_message or f"{obj} created.",
                )
            messages.success(self.request, self.audit_message or f"{obj} created.")
            return HttpResponseRedirect(self.get_success_url())
        return self.form_invalid(form)

    def get_success_url(self):
        from django.urls import reverse

        return reverse(self.success_url_name, args=[self.object.pk]) if self.object else reverse(self.success_url_name)


class LineDocumentUpdateMixin:
    formset_class = None
    form_has_request = False
    require_lines = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.form_has_request:
            kwargs["request"] = self.request
        return kwargs

    def get_queryset(self):
        return self.scoped_queryset(self.model._default_manager.all())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("lines_formset", _formset_for(self, self.object))
        return context

    def form_valid(self, form):
        formset = self.get_context_data()["lines_formset"]
        if not formset.is_valid() or (self.require_lines and count_lines(formset) == 0):
            return self.form_invalid(form)
        old = self.object
        with transaction.atomic():
            obj = form.save()
            if not can_access_branch(self.request.user, getattr(obj, "branch", None)):
                raise PermissionDenied
            formset.instance = obj
            formset.save()
            audit_object(
                "update",
                obj=obj,
                model=self.audit_model,
                message=self.audit_message or f"{obj} updated.",
            )
        messages.success(self.request, self.audit_message or f"{obj} updated.")
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        from django.urls import reverse

        return reverse(self.success_url_name, args=[self.object.pk])