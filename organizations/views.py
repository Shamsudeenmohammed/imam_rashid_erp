from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import Http404, HttpResponseRedirect
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import CreateView, DetailView, ListView, UpdateView, View

from audit.utils import model_snapshot, record_audit
from core.mixins import PermRequiredMixin

from .access import require_branch_access, user_branches
from .forms import BranchAccessForm, BranchForm, OrganizationForm
from .models import Branch, BranchAccess, Organization
from .services import enforce_single_primary

__all__ = [
    "OrganizationDetailView",
    "OrganizationUpdateView",
    "BranchListView",
    "BranchDetailView",
    "BranchCreateView",
    "BranchUpdateView",
    "BranchAccessCreateView",
    "BranchAccessUpdateView",
    "BranchAccessToggleView",
    "BranchSelectView",
]


class OrganizationDetailView(PermRequiredMixin, DetailView):
    template_name = "organizations/org_detail.html"
    context_object_name = "org"
    permission_required = "organizations.view_organization"

    def get_object(self, queryset=None):
        org = Organization.objects.filter(is_active=True).first()
        if org is None:
            raise Http404
        return org


class OrganizationUpdateView(PermRequiredMixin, UpdateView):
    template_name = "organizations/org_form.html"
    form_class = OrganizationForm
    permission_required = "accounts.can_manage_organization"

    def get_object(self, queryset=None):
        org = Organization.objects.filter(is_active=True).first()
        if org is None:
            raise Http404
        return org

    def form_valid(self, form):
        previous = model_snapshot(self.get_object())
        with transaction.atomic():
            org = form.save()
            record_audit(
                "update",
                model="organizations.Organization",
                object_id=org.pk,
                object_repr=org.name,
                previous=previous,
                new=model_snapshot(org),
                organization=org,
                message="Organization settings updated.",
            )
        messages.success(self.request, "Organization settings saved.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("organizations:org_detail")


class BranchListView(PermRequiredMixin, ListView):
    template_name = "organizations/branch_list.html"
    context_object_name = "branches"
    paginate_by = 20
    permission_required = "organizations.view_branch"

    def get_queryset(self):
        branches = user_branches(self.request.user)
        return branches.select_related("organization", "manager")


class BranchDetailView(PermRequiredMixin, DetailView):
    template_name = "organizations/branch_detail.html"
    context_object_name = "branch"
    permission_required = "organizations.view_branch"

    def get_queryset(self):
        return Branch.objects.select_related("organization", "manager")

    def get_object(self, queryset=None):
        branch = super().get_object(queryset)
        require_branch_access(self.request.user, branch)
        return branch

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["accesses"] = (
            self.object.accesses.select_related("user")
            .prefetch_related("roles")
            .order_by("user__username")
        )
        return context


class BranchCreateView(PermRequiredMixin, CreateView):
    template_name = "organizations/branch_form.html"
    form_class = BranchForm
    permission_required = "accounts.can_manage_branches"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        with transaction.atomic():
            branch = form.save()
            record_audit(
                "create",
                model="organizations.Branch",
                object_id=branch.pk,
                object_repr=str(branch),
                new=model_snapshot(branch),
                organization=branch.organization,
                branch=branch,
                message=f"Branch '{branch.name}' created.",
            )
        messages.success(self.request, f"Branch '{branch.name}' created.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("organizations:branch_detail", args=[self.object.pk])


class BranchUpdateView(PermRequiredMixin, UpdateView):
    template_name = "organizations/branch_form.html"
    form_class = BranchForm
    permission_required = "accounts.can_manage_branches"

    def get_queryset(self):
        return Branch.objects.all()

    def get_object(self, queryset=None):
        branch = super().get_object(queryset)
        require_branch_access(self.request.user, branch)
        return branch

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        previous = model_snapshot(self.get_object())
        with transaction.atomic():
            branch = form.save()
            record_audit(
                "update",
                model="organizations.Branch",
                object_id=branch.pk,
                object_repr=str(branch),
                previous=previous,
                new=model_snapshot(branch),
                organization=branch.organization,
                branch=branch,
                message=f"Branch '{branch.name}' updated.",
            )
        messages.success(self.request, f"Branch '{branch.name}' updated.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("organizations:branch_detail", args=[self.object.pk])


class BranchAccessCreateView(PermRequiredMixin, CreateView):
    template_name = "organizations/branch_access_form.html"
    form_class = BranchAccessForm
    permission_required = "accounts.can_manage_users"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        branch = form.cleaned_data.get("branch")
        require_branch_access(self.request.user, branch)
        with transaction.atomic():
            access = form.save()
            enforce_single_primary(access)
            record_audit(
                "access_granted",
                model="organizations.BranchAccess",
                object_id=access.pk,
                object_repr=str(access),
                new=model_snapshot(access),
                organization=access.branch.organization,
                branch=access.branch,
                message=f"Granted '{access.branch}' access to '{access.user}'.",
            )
        messages.success(self.request, f"Access granted for {access.user} at {access.branch}.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("organizations:branch_detail", args=[self.object.branch_id])


class BranchAccessUpdateView(PermRequiredMixin, UpdateView):
    template_name = "organizations/branch_access_form.html"
    form_class = BranchAccessForm
    permission_required = "accounts.can_manage_users"

    def get_queryset(self):
        return BranchAccess.objects.select_related("user", "branch")

    def get_object(self, queryset=None):
        access = super().get_object(queryset)
        require_branch_access(self.request.user, access.branch)
        return access

    def form_valid(self, form):
        previous = model_snapshot(self.get_object())
        with transaction.atomic():
            access = form.save()
            enforce_single_primary(access)
            record_audit(
                "update",
                model="organizations.BranchAccess",
                object_id=access.pk,
                object_repr=str(access),
                previous=previous,
                new=model_snapshot(access),
                organization=access.branch.organization,
                branch=access.branch,
                message=f"Branch access for '{access.user}' updated.",
            )
        messages.success(self.request, "Branch access updated.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("organizations:branch_detail", args=[self.object.branch_id])


class BranchAccessToggleView(PermRequiredMixin, View):
    permission_required = "accounts.can_manage_users"

    def post(self, request, pk, *args, **kwargs):
        access = BranchAccess.objects.select_related("user", "branch").filter(pk=pk).first()
        if access is None:
            raise Http404
        require_branch_access(request.user, access.branch)
        with transaction.atomic():
            access.is_active = not access.is_active
            access.save(update_fields=["is_active", "updated_at"])
            record_audit(
                "access_granted" if access.is_active else "access_revoked",
                model="organizations.BranchAccess",
                object_id=access.pk,
                object_repr=str(access),
                new={"is_active": access.is_active},
                organization=access.branch.organization,
                branch=access.branch,
                message=f"{'Granted' if access.is_active else 'Revoked'} access for '{access.user}' at '{access.branch}'.",
            )
        return HttpResponseRedirect(
            reverse("organizations:branch_detail", args=[access.branch_id])
        )


class BranchSelectView(LoginRequiredMixin, View):
    """Sets the user's active branch for the current session."""

    def post(self, request, branch_id, *args, **kwargs):
        from .access import user_can_access_branch

        branch = Branch.objects.filter(pk=branch_id, is_active=True).first()
        if branch is None:
            raise Http404
        if not user_can_access_branch(request.user, branch):
            messages.error(request, "You are not authorized for that branch.")
            return HttpResponseRedirect(reverse("accounts:dashboard"))
        request.session["current_branch_id"] = branch.pk
        messages.success(request, f"Active branch set to {branch}.")
        next_url = request.POST.get("next")
        if not next_url or not url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            next_url = reverse("accounts:dashboard")
        return HttpResponseRedirect(next_url)