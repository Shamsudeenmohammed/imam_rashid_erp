from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Sum, Count, Q
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.generic import CreateView, DetailView, FormView, ListView, UpdateView

from audit.models import AuditLog
from audit.utils import model_snapshot, record_audit
from core.mixins import PermRequiredMixin
from organizations.access import user_branches
from organizations.models import Organization

from .forms import RoleForm, UserCreateForm, UserPasswordForm, UserUpdateForm
from .models import Role, User

__all__ = [
    "DashboardView",
    "UserListView",
    "UserDetailView",
    "UserCreateView",
    "UserUpdateView",
    "UserPasswordView",
    "RoleListView",
    "RoleCreateView",
    "RoleUpdateView",
]


class DashboardView(LoginRequiredMixin, ListView):
    template_name = "dashboard.html"
    context_object_name = "audit_recent"

    def dispatch(self, request, *args, **kwargs):
        # Shopper accounts get their own storefront area; they hold no ERP
        # permissions and shouldn't land inside the business dashboard.
        if request.user.is_authenticated and getattr(request.user, "is_customer", False):
            return redirect("storefront:account_home")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        if self.request.user.has_perm("audit.can_view_audit_logs"):
            return AuditLog.objects.select_related("user", "branch").order_by("-created_at")[:10]
        return AuditLog.objects.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        request = self.request
        branches = user_branches(request.user)
        context["org"] = Organization.objects.filter(is_active=True).first()
        context["branch_count"] = branches.count()
        context["can_manage_users"] = request.user.has_perm("accounts.can_manage_users")
        context["can_manage_branches"] = request.user.has_perm("accounts.can_manage_branches")
        context["can_view_audit"] = request.user.has_perm("audit.can_view_audit_logs")

        if request.user.has_perm("accounts.can_manage_users"):
            context["user_count"] = User.objects.filter(is_active=True).count()
            context["role_count"] = Role.objects.filter(is_active=True).count()
            context["users_overview"] = User.objects.filter(is_active=True).order_by("username")[:6]
        context["has_branch_access"] = bool(branches)

        # --- Real business data for the dashboard ---
        today = timezone.localdate()
        month_start = today.replace(day=1)

        if request.user.has_perm("partners.view_partner"):
            from partners.models import Partner
            context["partner_count"] = Partner.objects.filter(is_active=True).count()

        if request.user.has_perm("catalog.view_product"):
            from catalog.models import Product
            context["product_count"] = Product.objects.filter(is_active=True).count()

        if request.user.has_perm("sales.view_quotation"):
            from sales.models import Quotation, SalesOrder, Invoice
            context["quotation_count"] = Quotation.objects.filter(
                status__in=["DRAFT", "SENT"]
            ).count()
            context["open_orders"] = SalesOrder.objects.filter(
                status__in=["DRAFT", "CONFIRMED"]
            ).count()
            context["overdue_invoices"] = Invoice.objects.filter(
                status__in=["CONFIRMED", "PARTIALLY_PAID"],
                due_date__lt=today,
            ).count()
            context["recent_invoices"] = Invoice.objects.select_related(
                "partner"
            ).order_by("-created_at")[:5]

        if request.user.has_perm("purchasing.view_purchaseorder"):
            from purchasing.models import PurchaseOrder
            context["open_pos"] = PurchaseOrder.objects.filter(
                status__in=["CONFIRMED", "PARTIALLY_RECEIVED"]
            ).count()

        if request.user.has_perm("production.view_printjob"):
            from production.models import PrintJob
            context["active_jobs"] = PrintJob.objects.exclude(
                status__in=["COMPLETED", "CANCELLED"]
            ).count()
            context["recent_jobs"] = PrintJob.objects.select_related(
                "customer"
            ).order_by("-created_at")[:5]

        if request.user.has_perm("machines.view_machine"):
            from machines.models import Machine
            context["machine_count"] = Machine.objects.filter(is_active=True).count()
            context["machines_down"] = Machine.objects.filter(
                status__in=["MAINTENANCE", "BREAKDOWN"]
            ).count()

        return context


class UserListView(PermRequiredMixin, ListView):
    template_name = "accounts/user_list.html"
    context_object_name = "users"
    paginate_by = 20
    permission_required = "accounts.can_manage_users"

    def get_queryset(self):
        from django.db.models import Q

        qs = User.objects.select_related("organization").order_by("-is_active", "username")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(username__icontains=q)
                | Q(first_name__icontains=q)
                | Q(last_name__icontains=q)
                | Q(email__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "")
        return context


class UserDetailView(PermRequiredMixin, DetailView):
    template_name = "accounts/user_detail.html"
    context_object_name = "user"
    permission_required = "accounts.can_manage_users"

    def get_queryset(self):
        return User.objects.select_related("organization")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.object
        context["accesses"] = user.branch_accesses.select_related("branch").prefetch_related(
            "roles"
        ).order_by("branch__name")
        context["audit_entries"] = AuditLog.objects.filter(user=user).order_by("-created_at")[:10]
        return context


class UserCreateView(PermRequiredMixin, CreateView):
    template_name = "accounts/user_form.html"
    form_class = UserCreateForm
    permission_required = "accounts.can_manage_users"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def form_valid(self, form):
        with transaction.atomic():
            user = form.save()
            organization = Organization.objects.filter(is_active=True).first()
            if organization:
                user.organization = organization
                user.save(update_fields=["organization", "updated_at"])
            record_audit(
                "create",
                model="accounts.User",
                object_id=user.pk,
                object_repr=str(user),
                new=model_snapshot(user),
                organization=user.organization,
                message=f"User account created for '{user.username}'.",
            )
        messages.success(self.request, f"User '{user.username}' created.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("accounts:user_detail", args=[self.object.pk])


class UserUpdateView(PermRequiredMixin, UpdateView):
    template_name = "accounts/user_form.html"
    form_class = UserUpdateForm
    permission_required = "accounts.can_manage_users"

    def get_queryset(self):
        return User.objects.all()

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_object(self, queryset=None):
        user = super().get_object(queryset)
        return user

    def form_valid(self, form):
        user = self.get_object()
        previous = model_snapshot(user)
        with transaction.atomic():
            user = form.save()
            action = "update"
            if bool(previous.get("is_active")) != bool(user.is_active):
                action = "activate" if user.is_active else "deactivate"
            record_audit(
                action,
                model="accounts.User",
                object_id=user.pk,
                object_repr=str(user),
                previous=previous,
                new=model_snapshot(user),
                organization=user.organization,
                message=f"User account '{user.username}' updated.",
            )
        messages.success(self.request, f"User '{user.username}' updated.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("accounts:user_detail", args=[self.object.pk])


class UserPasswordView(PermRequiredMixin, FormView):
    template_name = "accounts/user_password.html"
    form_class = UserPasswordForm
    permission_required = "accounts.can_manage_users"

    def get_user(self):
        user = User.objects.filter(pk=self.kwargs["pk"]).first()
        if user is None:
            raise Http404
        return user

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.get_user()
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["target_user"] = self.get_user()
        return context

    def form_valid(self, form):
        target = self.get_user()
        form.save()
        record_audit(
            "password_change",
            model="accounts.User",
            object_id=target.pk,
            object_repr=str(target),
            message=f"Password for '{target.username}' was reset.",
        )
        messages.success(self.request, f"Password for '{target.username}' changed.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("accounts:user_detail", args=[self.get_user().pk])


class RoleListView(PermRequiredMixin, ListView):
    template_name = "accounts/role_list.html"
    context_object_name = "roles"
    permission_required = "accounts.can_manage_roles"

    def get_queryset(self):
        return Role.objects.prefetch_related("permissions").order_by("name")


class RolePermissionContextMixin:
    """Builds grouped permission checkboxes for role forms."""

    def get_permission_groups(self, form):
        grouped = {}
        for permission in form.fields["permissions"].queryset:
            grouped.setdefault(permission.content_type.app_label, []).append(permission)
        return [
            {"app": app, "permissions": perms}
            for app, perms in sorted(grouped.items())
        ]

    def get_selected_perms(self, form):
        if form.is_bound:
            return {int(pk) for pk in form.data.getlist("permissions") if pk.isdigit()}
        return {p.pk for p in form.instance.permissions.all()} if form.instance.pk else set()


class RoleCreateView(PermRequiredMixin, RolePermissionContextMixin, CreateView):
    template_name = "accounts/role_form.html"
    form_class = RoleForm
    permission_required = "accounts.can_manage_roles"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = context.get("form")
        context["permission_groups"] = self.get_permission_groups(form)
        context["selected_perms"] = self.get_selected_perms(form)
        return context

    def form_valid(self, form):
        with transaction.atomic():
            role = form.save()
            record_audit(
                "create",
                model="accounts.Role",
                object_id=role.pk,
                object_repr=role.name,
                new=model_snapshot(role),
                message=f"Role '{role.name}' created.",
            )
        messages.success(self.request, f"Role '{role.name}' created.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("accounts:role_list")


class RoleUpdateView(PermRequiredMixin, RolePermissionContextMixin, UpdateView):
    template_name = "accounts/role_form.html"
    form_class = RoleForm
    permission_required = "accounts.can_manage_roles"

    def get_queryset(self):
        return Role.objects.all()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = context.get("form")
        context["permission_groups"] = self.get_permission_groups(form)
        context["selected_perms"] = self.get_selected_perms(form)
        return context

    def form_valid(self, form):
        previous = model_snapshot(self.get_object())
        with transaction.atomic():
            role = form.save()
            record_audit(
                "update",
                model="accounts.Role",
                object_id=role.pk,
                object_repr=role.name,
                previous=previous,
                new=model_snapshot(role),
                message=f"Role '{role.name}' updated.",
            )
        messages.success(self.request, f"Role '{role.name}' updated.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("accounts:role_list")